import sys
from collections.abc import Callable, Iterable, Sequence
from typing import Any
from pydantic import ValidationError
from rich.console import Console
from pycli.core.command import Command, CommandInfo
from pycli.core.default import CliInfo, DefaultCommand
from pycli.core.hooks import GlobalHook, HookFunc, Request, build_global_options
from pycli.core.hooks import help_hook as default_help_hook
from pycli.utils.parsing import parse_known_args
from pycli.utils.render import render_unknown_error, render_validation_error
from pycli.core.router import PATH_SEPARATOR, Router
from pycli.core.runner import EXIT_USAGE_ERROR, execute_command
from pycli.constants import HELP_HOOK


class Cli(Router):
    """The root router: adds a version and runs commands."""

    def __init__(
        self,
        name: str,
        description: str | None = None,
        version: str = "1.0.0",
        console: Console | None = None,
        error_console: Console | None = None,
        default_command: Callable[[CliInfo], Command] = DefaultCommand,
        help_hook: HookFunc | None = default_help_hook,
        disable_hooks: Iterable[str] = (),
    ) -> None:
        """
        Args:
            default_command: Builds the command that runs when no command name is given.
                Pass a DefaultCommand subclass to customise --help/--version or add CLI-level flags.
            help_hook: The hook behind every command's --help / -h. Pass your own hook to replace it,
                or None for no per-command help.
        """
        self.version = version

        super().__init__(
            name,
            description,
            console=console or Console(),
            error_console=error_console or Console(stderr=True),
            default_command=default_command,  # type: ignore[arg-type]
            help_hook=help_hook,
            disable_hooks=disable_hooks,
        )
        
        self._checked = False

    def set_parent(self, parent: Router) -> None:
        raise ValueError("A Cli is the root of the command tree and can't be included in a router.")

    # ------------------------------------------------------------ running

    def _parse_args(
        self, 
        owner: Router, 
        cmd: CommandInfo, 
        hooks: list[GlobalHook], 
        argv: list[str]
    ) -> tuple[dict[str, Any], list[tuple[GlobalHook, Any]]] | None:
        """Split argv into the command's arguments and the global hooks that were given.

        Returns None (after printing an error) on unknown options or invalid hook values.
        """
        global_options = build_global_options(hooks)
        parsed, unknown = parse_known_args([cmd.pydantic_model, global_options], argv)
        router_prog = owner.display_prog()

        if unknown and cmd.strict:
            is_default = cmd is owner.get_default_command()
            has_help = any(hook.name == HELP_HOOK for hook in hooks)
            hint = f"{router_prog} {cmd.name}" if not is_default and has_help else router_prog
            owner.error_console.print(render_unknown_error("option", unknown[0], hint))
            return None

        hook_args = {
            hook.name: parsed.pop(hook.name) 
            for hook in hooks 
            if hook.name in parsed
        }

        try:
            validated = global_options.model_validate(hook_args)
        except ValidationError as e:
            owner.error_console.print(
                render_validation_error(
                    e, cmd.name, router_prog, title="Configuration Error", show_input=True
                )
            )
            return None

        given = [(hook, getattr(validated, hook.name)) for hook in hooks if hook.name in hook_args]
        return parsed, given

    def run(self, name: str | None = None, argv: Sequence[str] | None = None) -> int:
        """Run a command and return an exit code.

        Args:
            name: Command to run, as a path for nested ones ('files::ls').
                If None, it's taken from the start of argv.
            argv: Arguments, without the program name. Defaults to sys.argv[1:].
        """
        if not self._checked:
            self.check()
            self._checked = True

        argv = list(sys.argv[1:] if argv is None else argv)

        if name is not None:
            argv = [*name.split(PATH_SEPARATOR), *argv]

        resolved = self.resolve_command(argv)

        if resolved is None:
            return EXIT_USAGE_ERROR
        
        owner, cmd, cmd_argv = resolved

        hooks = [] if cmd is owner.get_default_command() else owner.hooks_for(cmd)

        parsed = self._parse_args(owner, cmd, hooks, cmd_argv)

        if parsed is None:
            return EXIT_USAGE_ERROR
        
        args, given_hooks = parsed

        req = Request(
            cmd=cmd,
            args=args,
            prog=owner.display_prog(),
            console=owner.console,
            error_console=owner.error_console,
            global_options=build_global_options(hooks),
        )
        
        return execute_command(req, given_hooks)

    def __call__(self) -> None:
        sys.exit(self.run())