import re
from collections.abc import Callable, Iterable, Iterator
from typing import Any
from pydantic import BaseModel, ValidationError
from pydantic_core import PydanticUndefined
from rich.console import Console
from pycli.core.command import Command, CommandInfo, Example, Model
from pycli.core.default import RouterDefaultCommand, RouterInfo
from pycli.field import Field
from pycli.core.hooks import (
    GlobalHook,
    HookFunc,
    build_global_options,
    help_hook as default_help_hook,
    matches_target,
)
from pycli.utils.models import (
    create_model_from_func,
    unwrap_annotation,
    callable_name,
)
from pycli.utils.parsing import all_flags
from pycli.utils.render import prog, render_unknown_error
from pycli.constants import HELP_HOOK, PATH_SEPARATOR


class Router:
    """A group of commands, sub-routers and hooks.

    Routers form a tree: `parent.include_router(child)` makes `child`'s commands reachable as
    `<parent> <child> <command>`. Hooks registered on a router apply to its commands and to
    every router below it.
    """

    def __init__(
        self,
        name: str,
        description: str | None = None,
        *,
        console: Console | None = None,
        error_console: Console | None = None,
        default_command: Callable[[RouterInfo], Command] = RouterDefaultCommand,
        help_hook: HookFunc | None = default_help_hook,
        disable_hooks: Iterable[str] = (),
    ) -> None:
        """
        Args:
            default_command: Builds the command that runs when the router is called without a
                command (e.g. `app files`). The default shows the router's help.
            help_hook: Hook behind --help / -h for this router's commands. It hides the parent's
                help for this subtree. None: don't add one, keep whatever the parent has.
            disable_hooks: Names of hooks that don't apply anywhere in this router's subtree.
        """
        _check_name(name, "Router")

        self.name = name
        self.description = description

        self._cmds: dict[str, CommandInfo] = {}
        self._routers: dict[str, Router] = {}
        self._hooks: dict[str, GlobalHook] = {}
        self._disabled_hooks = frozenset(disable_hooks)
        self._parent: Router | None = None

        self._console = console
        self._error_console = error_console

        if help_hook is not None and HELP_HOOK not in self._disabled_hooks:

            self.add_hook(
                help_hook,
                HELP_HOOK,
                description="Displays help for the command.",
                aliases=["-h"],
            )

        # Not registered as a command: hooks don't apply to it.
        self._default_cmd = self.create_command(
            default_command(self), 
            "default", 
            strict=True
        )

    # ------------------------------------------------------------ tree

    @property
    def parent(self) -> "Router | None":
        return self._parent

    def get_root(self) -> "Router":

        if self._parent is None:
            return self

        return self._parent.get_root()

    def set_parent(self, parent: "Router") -> None:
        """Attach this router under `parent`. Normally called by `parent.include_router(self)`."""

        if self._parent is not None:

            raise ValueError(
                f"Router '{self.name}' is already included in router '{self._parent.name}'."
            )

        node: Router | None = parent

        while node is not None:

            if node is self:
                raise ValueError(
                    f"Router '{self.name}' can't be included in itself or below itself."
                )

            node = node._parent

        self._parent = parent

    def include_router(self, router: "Router") -> None:

        if router.name in self._cmds or router.name in self._routers:
            raise ValueError(
                f"'{router.name}' is already a command or router in '{self.name}'."
            )

        router.set_parent(self)
        self._routers[router.name] = router

        try:

            for owner, cmd in router.walk_commands():
                owner._check_command_hooks(cmd)

        except ValueError:
            del self._routers[router.name]
            router._parent = None
            raise

    def create_router(
        self,
        name: str,
        description: str | None = None,
        *,
        default_command: Callable[[RouterInfo], Command] = RouterDefaultCommand,
        help_hook: HookFunc | None = default_help_hook,
        disable_hooks: Iterable[str] = (),
    ) -> "Router":
        """Create a router and include it here."""

        router = Router(
            name,
            description,
            default_command=default_command,
            help_hook=help_hook,
            disable_hooks=disable_hooks,
        )

        self.include_router(router)

        return router

    def routers(self) -> "dict[str, Router]":
        return self._routers.copy()

    def path(self) -> list[str]:
        """Router names from the root down to this router (the root itself is not included)."""

        if self._parent is None:
            return []
        
        return [*self._parent.path(), self.name]

    def display_prog(self) -> str:
        """How to invoke this router on the command line, e.g. 'python3 app.py files'."""
        return " ".join([prog(), *self.path()])

    def walk_commands(self) -> "Iterator[tuple[Router, CommandInfo]]":
        """Every command in this subtree, with the router that owns it."""

        for cmd in self._cmds.values():
            yield self, cmd

        for router in self._routers.values():
            yield from router.walk_commands()

    def walk_routers(self) -> "Iterator[Router]":

        yield self

        for router in self._routers.values():
            yield from router.walk_routers()

    # ------------------------------------------------------------ consoles

    @property
    def console(self) -> Console:

        if self._console is not None:
            return self._console
        
        if self._parent is not None:
            return self._parent.console
        
        self._console = Console()

        return self._console

    @property
    def error_console(self) -> Console:

        if self._error_console is not None:
            return self._error_console
        
        if self._parent is not None:
            return self._parent.error_console
        
        self._error_console = Console(stderr=True)

        return self._error_console

    def set_console(self, console: Console | None) -> None:
        """Override the console for this subtree. None: use the parent's again."""
        self._console = console

    def set_error_console(self, console: Console | None) -> None:
        self._error_console = console

    # ------------------------------------------------------------ commands

    def create_command(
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
            model_name = f"{name.capitalize()}Config"
            py_model = create_model_from_func(model_name, cmd)
            model = Model(py_model, spread=True)

        examples = list(examples or [])

        for i, example in enumerate(examples):

            try:
                model.pydantic_model.model_validate(example.args)
            except ValidationError as e:
                raise ValueError(
                    f"Example #{i} of command '{name}' is invalid:\n{e}"
                ) from e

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

        name = name if name is not None else callable_name(cmd)
        _check_name(name, "Command")

        if name in self._cmds or name in self._routers:
            raise ValueError(
                f"'{name}' is already a command or router in '{self.name}'."
            )

        info = self.create_command(
            cmd=cmd,
            name=name,
            description=description,
            examples=examples,
            model=model,
            disable_hooks=disable_hooks,
            strict=strict,
        )

        self._check_command_hooks(info)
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

    def hooks(self) -> dict[str, GlobalHook]:
        return self._hooks.copy()

    def clear_commands(self) -> None:
        self._cmds = {}

    def clear_hooks(self) -> None:
        self._hooks = {}

    def clear(self) -> None:
        self.clear_commands()
        self.clear_hooks()

    def get_command(self, name: str) -> CommandInfo:
        """Look up a command by name, or by path for nested ones ('files::ls')."""
        *router_names, cmd_name = name.split(PATH_SEPARATOR)

        router = self

        for router_name in router_names:

            if router_name not in router._routers:
                raise KeyError(f"Unknown command '{name}'.")

            router = router._routers[router_name]

        try:
            return router._cmds[cmd_name]
        except KeyError:
            raise KeyError(f"Unknown command '{name}'.") from None

    def get_hook(self, name : str) -> GlobalHook | None:

        for _, hook in self.all_hooks():

            if hook.name == name:
                return hook
    
        return None


    def get_default_command(self) -> CommandInfo:
        return self._default_cmd

    def resolve_command(
        self, argv: list[str]
    ) -> "tuple[Router, CommandInfo, list[str]] | None":
        """Find the command named at the start of argv.

        Returns the router that owns it, the command and the remaining arguments,
        or None (after printing an error) if no such command exists.
        """
        if not argv or argv[0].startswith("-"):
            return self, self._default_cmd, argv

        head, rest = argv[0], argv[1:]

        if head in self._routers:
            return self._routers[head].resolve_command(rest)

        if head in self._cmds:
            return self, self._cmds[head], rest

        self.error_console.print(
            render_unknown_error(
                "command", " ".join([*self.path(), head]), self.display_prog()
            )
        )

        return None

    # ------------------------------------------------------------ hooks

    def create_hook(
        self,
        func: HookFunc,
        name: str,
        annotation: Any = bool,
        default: Any = PydanticUndefined,
        *,
        include: Iterable[str | re.Pattern[str]] | None = None,
        aliases: list[str] | None = None,
        **field_kwargs: Any,
    ) -> GlobalHook:
        """
        buils a hook without registering it
        """

        if default is PydanticUndefined:
            base_type = unwrap_annotation(annotation)
            default = False if base_type is bool else None

        hook = GlobalHook(
            name=name,
            func=func,
            annotation=annotation,
            field=Field(default, aliases=aliases, **field_kwargs),
            include=None if include is None else frozenset(include),
        )

        return hook

    def add_hook(
        self,
        func: HookFunc,
        name: str,
        annotation: Any = bool,
        default: Any = PydanticUndefined,
        *,
        include: Iterable[str | re.Pattern[str]] | None = None,
        aliases: list[str] | None = None,
        **field_kwargs: Any,
    ) -> None:
        """Register a flag that applies to every command in this router and the routers below it.

        Args:
            func: The hook, `(req, call_next) -> int | None` (see cli.hooks).
            name: Field name of the flag; `dry_run` becomes `--dry-run`. A hook with the same
                name on a router further down replaces this one for that router's subtree.
            annotation: Type of the flag's value. Defaults to bool (an on/off flag).
            default: Shown in help. Defaults to False for bool flags, None otherwise.
            include: The only commands this hook applies to, relative to this router
                ('ls', 'files::ls'). None (default) means all. Commands can still opt out
                with disable_hooks.
            aliases, **field_kwargs: Same as cli.field.Field (description, pattern, ...).
        """
        if not name.isidentifier() or name.startswith("_"):

            raise ValueError(
                f"Hook name '{name}' must be a valid identifier not starting with '_'."
            )

        if name in self._hooks:
            raise ValueError(
                f"Global hook '{name}' already exists in router '{self.name}'."
            )

        hook = self.create_hook(
            func=func,
            name=name,
            annotation=annotation,
            default=default,
            include=include,
            aliases=aliases,
            **field_kwargs,
        )

        hook_flags = all_flags(name, hook.field)

        for other in self._hooks.values():

            clash = hook_flags & all_flags(other.name, other.field)

            if clash:

                raise ValueError(
                    f"Global hook '{name}' uses {_fmt(clash)}, already used by global hook "
                    f"'{other.name}' in router '{self.name}'."
                )

        self._hooks[name] = hook

        try:

            for owner, cmd in self.walk_commands():
                owner._check_command_hooks(cmd)

        except ValueError:
            del self._hooks[name]
            raise

    def register_hook(
        self,
        name: str,
        annotation: Any = bool,
        default: Any = PydanticUndefined,
        *,
        include: Iterable[str | re.Pattern[str]] | None = None,
        aliases: list[str] | None = None,
        **field_kwargs: Any,
    ) -> Callable[[HookFunc], HookFunc]:
        """Decorator form of add_hook."""

        def wrapper(func: HookFunc) -> HookFunc:

            self.add_hook(
                func,
                name,
                annotation,
                default,
                include=include,
                aliases=aliases,
                **field_kwargs,
            )

            return func

        return wrapper

    def all_hooks(self) -> "list[tuple[Router, GlobalHook]]":
        """Hooks in effect at this router, with the router that registered each one.

        Parents' hooks come first (they run first). A hook here with the same name as a parent's
        replaces it in place, keeping its position (so every router's --help still runs first).
        This router's disable_hooks removes parents' hooks for this subtree.
        """
        inherited = self._parent.all_hooks() if self._parent is not None else []
        hooks: list[tuple[Router, GlobalHook]] = []

        for owner, hook in inherited:

            if hook.name in self._disabled_hooks:
                continue

            if hook.name in self._hooks:
                hooks.append((self, self._hooks[hook.name]))
            else:
                hooks.append((owner, hook))

        replaced = { hook.name for _, hook in hooks }

        hooks.extend(
            (self, hook) 
            for hook in self._hooks.values() 
            if hook.name not in replaced
        )

        return hooks

    def hooks_for(self, cmd: CommandInfo) -> list[GlobalHook]:
        """Hooks that apply to one of this router's own commands, in the order they run."""
        return [
            hook
            for owner, hook in self.all_hooks()
            if hook.applies_to(cmd, self._relative_id(owner, cmd.name))
        ]

    def global_options(self) -> type[BaseModel]:
        """Flags of the hooks that apply to every command here (for the router's help page).

        Hooks limited with `include` are shown on their commands' help pages instead.
        """
        return build_global_options(
            [hook for _, hook in self.all_hooks() if hook.include is None]
        )

    # ------------------------------------------------------------ checks

    def check(self) -> None:
        """Validate the whole subtree. Raises ValueError listing every problem found."""
        problems: list[str] = []

        for router in self.walk_routers():
            known = router._known_hook_names()
            inherited = router._parent._known_hook_names() if router._parent else set()

            problems += [
                f"router '{router._display_id()}' disables unknown global hook '{name}'"
                for name in sorted(
                    router._disabled_hooks - inherited - set(router._hooks)
                )
            ]
            problems += [
                f"command '{router._command_id(cmd.name)}' disables unknown global hook '{name}'"
                for cmd in router._cmds.values()
                for name in sorted(cmd.disabled_hooks - known)
            ]
            command_ids = router._relative_command_ids()
            problems += [
                f"global hook '{hook.name}' in router '{router._display_id()}' "
                f"includes {_describe_target(target)}, which matches no command"
                for hook in router._hooks.values()
                for target in (hook.include or ())
                if not any(
                    matches_target(target, command_id) for command_id in command_ids
                )
            ]

        for owner, cmd in self.walk_commands():
            try:
                owner._check_command_hooks(cmd)
            except ValueError as e:
                problems.append(str(e))

        if problems:
            raise ValueError("Invalid CLI setup:\n  - " + "\n  - ".join(problems))

    def _check_command_hooks(self, cmd: CommandInfo) -> None:
        """No two hooks, and no hook and field, may claim the same flag for this command."""
        hooks = self.hooks_for(cmd)
        cmd_id = self._command_id(cmd.name)

        for i, hook in enumerate(hooks):

            hook_flags = all_flags(hook.name, hook.field)

            for other in hooks[:i]:

                clash = hook_flags & all_flags(other.name, other.field)

                if clash:
                    raise ValueError(
                        f"Command '{cmd_id}': global hooks '{other.name}' and '{hook.name}' "
                        f"both use {_fmt(clash)}."
                    )

            for field_name, field_info in cmd.pydantic_model.model_fields.items():

                clash = hook_flags & all_flags(field_name, field_info)

                if clash:
                    raise ValueError(
                        f"Command '{cmd_id}': field '{field_name}' uses {_fmt(clash)}, which "
                        f"belongs to global hook '{hook.name}'. Rename the field, or pass "
                        f"disable_hooks=['{hook.name}'] to the command."
                    )

    # ------------------------------------------------------------ helpers

    def _relative_command_ids(self) -> list[str]:
        """Paths of every command in this subtree, relative to this router."""
        return [
            owner._relative_id(self, cmd.name) for owner, cmd in self.walk_commands()
        ]

    def _relative_id(self, owner: "Router", cmd_name: str) -> str:
        """Id of one of this router's commands as seen from `owner` (an ancestor or self)."""
        below_owner = self.path()[len(owner.path()) :]
        return PATH_SEPARATOR.join([*below_owner, cmd_name])

    def _command_id(self, cmd_name: str) -> str:
        return PATH_SEPARATOR.join([*self.path(), cmd_name])

    def _display_id(self) -> str:
        return PATH_SEPARATOR.join(self.path()) or self.name

    def _has_command(self, command_id: str) -> bool:

        try:
            self.get_command(command_id)
        except KeyError:
            return False

        return True

    def _known_hook_names(self) -> set[str]:
        """Names of every hook registered on this router or above it."""

        names = set(self._hooks)

        if self._parent is not None:
            names |= self._parent._known_hook_names()

        return names


def _check_name(name: str, kind: str) -> None:

    if (
        not name
        or PATH_SEPARATOR in name
        or name.startswith("-")
        or any(c.isspace() for c in name)
    ):
        raise ValueError(
            f"{kind} name '{name}' is invalid: it can't be empty, start with '-', "
            f"or contain spaces or '{PATH_SEPARATOR}'."
        )


def _describe_target(target: "str | re.Pattern[str]") -> str:
    return f"'{target}'" if isinstance(target, str) else f"pattern r'{target.pattern}'"


def _fmt(flags: set[str]) -> str:
    return ", ".join(f"'{flag}'" for flag in sorted(flags))
