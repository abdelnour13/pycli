from collections.abc import Iterable
from typing import Any, Callable, Type, Protocol
from pydantic import BaseModel, ValidationError
from pydantic_core import PydanticUndefined
from cli.core.command import Command, CommandInfo, Example, Model
from cli.field import Field
from cli.core.hooks import GlobalHook, HookFunc, build_global_options
from cli.utils.models import create_model_from_func, unwrap_annotation
from cli.utils.parsing import all_flags

class CommandStore:

    def __init__(self) -> None:
        self._cmds: dict[str, CommandInfo] = {}
        self._hooks: dict[str, GlobalHook] = {}

    # ------------------------------------------------------------ commands

    def create_cmd(
        self,
        cmd: Command,
        name: str,
        *,
        description: str | None = None,
        examples: list[Example] | None = None,
        model: Model | None = None,
        disable_hooks: Iterable[str] = (),
        strict: bool = True,
    ) -> CommandInfo:
        
        """Build a CommandInfo without registering it."""

        if model is None:
            model = Model(create_model_from_func(f"{name.capitalize()}Config", cmd), spread=True)

        examples = list(examples or [])

        for i, example in enumerate(examples):
            try:
                model.pydantic_model.model_validate(example.args)
            except ValidationError as e:
                raise ValueError(f"Example #{i} of command '{name}' is invalid:\n{e}") from e

        return CommandInfo(
            name=name,
            cmd=cmd,
            model=model,
            description=description,
            examples=tuple(examples),
            strict=strict,
            disabled_hooks=frozenset(disable_hooks),
        )

    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        *,
        description: str | None = None,
        examples: list[Example] | None = None,
        model: Model | None = None,
        disable_hooks: Iterable[str] = (),
        strict: bool = True,
    ) -> None:

        name = name if name is not None else cmd.__name__

        if name in self._cmds:
            raise ValueError(f"Command '{name}' already exists.")

        info = self.create_cmd(
            cmd,
            name,
            description=description,
            examples=examples,
            model=model,
            disable_hooks=disable_hooks,
            strict=strict,
        )

        for hook in self.hooks_for(info):
            self._check_hook_vs_command(hook, info)

        self._cmds[name] = info

    def register_command(
        self,
        name: str | None = None,
        *,
        description: str | None = None,
        examples: list[Example] | None = None,
        model: Model | None = None,
        disable_hooks: Iterable[str] = (),
        strict: bool = True,
    ) -> Callable[[Command], Command]:

        def wrapper(cmd: Command) -> Command:
            self.add_command(
                cmd,
                name,
                description=description,
                examples=examples,
                model=model,
                    disable_hooks=disable_hooks,
                strict=strict,
            )
            return cmd

        return wrapper

    def commands(self) -> dict[str, CommandInfo]:
        return self._cmds.copy()

    def get_command(self, name: str) -> CommandInfo:
        try:
            return self._cmds[name]
        except KeyError:
            raise KeyError(f"Unknown command '{name}'.") from None

    # ------------------------------------------------------------ global hooks

    def add_global_hook(
        self,
        func: HookFunc,
        name: str,
        annotation: Any = bool,
        default: Any = PydanticUndefined,
        *,
        include: Iterable[str] | None = None,
        aliases: list[str] | None = None,
        **field_kwargs: Any,
    ) -> None:
        """Register a flag that applies to every command (see cli.hooks for how hooks work).

        Args:
            func: The hook, `(req, call_next) -> int | None`.
            name: Field name of the flag; `dry_run` becomes `--dry-run`.
            annotation: Type of the flag's value. Defaults to bool (an on/off flag).
            default: Shown in help. Defaults to False for bool flags, None otherwise.
            include: Names of the only commands this hook applies to. None (default) means all.
                A command can still opt out with disable_hooks.
            aliases, **field_kwargs: Same as cli.field.Field (description, pattern, ...).
        """
        if not name.isidentifier() or name.startswith("_"):
            raise ValueError(f"Hook name '{name}' must be a valid identifier not starting with '_'.")

        if name in self._hooks:
            raise ValueError(f"Global hook '{name}' already exists.")

        if default is PydanticUndefined:
            default = False if unwrap_annotation(annotation) is bool else None

        hook = GlobalHook(
            name=name,
            func=func,
            annotation=annotation,
            field=Field(default, aliases=aliases, **field_kwargs),
            include=None if include is None else frozenset(include),
        )
        hook_flags = all_flags(name, hook.field)
        for other in self._hooks.values():
            clash = hook_flags & all_flags(other.name, other.field)
            if clash:
                raise ValueError(
                    f"Global hook '{name}' uses {_fmt(clash)}, already used by global hook '{other.name}'."
                )

        for cmd in self._cmds.values():
            if hook.applies_to(cmd):
                self._check_hook_vs_command(hook, cmd)

        self._hooks[name] = hook

    def global_hook(
        self,
        name: str,
        annotation: Any = bool,
        default: Any = PydanticUndefined,
        *,
        include: Iterable[str] | None = None,
        aliases: list[str] | None = None,
        **field_kwargs: Any,
    ) -> Callable[[HookFunc], HookFunc]:
        """Decorator form of add_global_hook."""

        def wrapper(func: HookFunc) -> HookFunc:
            self.add_global_hook(
                func, name, annotation, default, include=include, aliases=aliases, **field_kwargs
            )
            return func

        return wrapper

    def hooks_for(self, cmd: CommandInfo) -> list[GlobalHook]:
        """Hooks that apply to a command, in registration order."""
        return [hook for hook in self._hooks.values() if hook.applies_to(cmd)]

    def global_options(self) -> type[BaseModel]:
        """Flags of the hooks that apply to every command (for the CLI help page).

        Hooks limited with `include` are shown on their commands' help pages instead.
        """
        return build_global_options([hook for hook in self._hooks.values() if hook.include is None])

    # ------------------------------------------------------------ checks

    def check(self) -> None:
        """Validate the whole setup. Raises ValueError listing every problem found."""

        problems = [
            f"command '{cmd.name}' disables unknown global hook '{name}'"
            for cmd in self._cmds.values()
            for name in sorted(cmd.disabled_hooks)
            if name not in self._hooks
        ]

        problems += [
            f"global hook '{hook.name}' includes unknown command '{name}'"
            for hook in self._hooks.values()
            for name in sorted(hook.include or ())
            if name not in self._cmds
        ]

        if problems:
            raise ValueError("Invalid CLI setup:\n  - " + "\n  - ".join(problems))

    @staticmethod
    def _check_hook_vs_command(hook: GlobalHook, cmd: CommandInfo) -> None:

        hook_flags = all_flags(hook.name, hook.field)

        for field_name, field_info in cmd.pydantic_model.model_fields.items():

            clash = hook_flags & all_flags(field_name, field_info)

            if clash:

                raise ValueError(
                    f"Command '{cmd.name}': field '{field_name}' uses {_fmt(clash)}, which belongs to "
                    f"global hook '{hook.name}'. Rename the field, or pass "
                    f"disable_hooks=['{hook.name}'] to the command."
                )


def _fmt(flags: set[str]) -> str:
    return ", ".join(f"'{flag}'" for flag in sorted(flags))

class CommandMetaclassProtocol(Protocol):

    store : CommandStore = None

    @classmethod
    def register_command(
        cls,
        name: str | None = None,
        *,
        description: str | None = None,
        examples: list[Example] | None = None,
        model: Model | None = None,
        disable_hooks: Iterable[str] = (),
        strict: bool = True,
    ) -> Callable[[Command], Command]:
        ...

    @classmethod
    def global_hook(
        cls,
        name: str,
        annotation: Any = bool,
        default: Any = PydanticUndefined,
        *,
        include: Iterable[str] | None = None,
        aliases: list[str] | None = None,
        **field_kwargs: Any,
    ) -> Callable[[HookFunc], HookFunc]:
        ...

def command(cls : Type) -> Type[CommandMetaclassProtocol]:

    class _return(cls):

        store = CommandStore()

        @classmethod
        def register_command(
            cls,
            name: str | None = None,
            *,
            description: str | None = None,
            examples: list[Example] | None = None,
            model: Model | None = None,
            disable_hooks: Iterable[str] = (),
            strict: bool = True,
        ) -> Callable[[Command], Command]:
            return cls.store.register_command(name, description, examples, model, disable_hooks, strict)
    
        @classmethod
        def global_hook(
            cls,
            name: str,
            annotation: Any = bool,
            default: Any = PydanticUndefined,
            *,
            include: Iterable[str] | None = None,
            aliases: list[str] | None = None,
            **field_kwargs: Any,
        ) -> Callable[[HookFunc], HookFunc]:
            return cls.store.global_hook(name, annotation, default, include, aliases, **field_kwargs)

    return _return