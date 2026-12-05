from dataclasses import dataclass
from typing import Any, Callable
from pydantic import BaseModel, create_model
from pydantic.fields import FieldInfo
from rich.console import Console
from cli.core.command import CommandInfo
from cli.utils.render import render_help
from cli.types import CommandReturn

@dataclass(frozen=True)
class Request:
    cmd: CommandInfo
    """The command being run. Frozen: use dataclasses.replace to pass a changed copy on."""
    args: dict[str, Any]
    """The command's arguments as parsed, not yet validated. Hook flags are not included."""
    prog: str
    console: Console
    error_console: Console
    global_options: type[BaseModel]
    """Model holding the flags of every hook that applies to this command (used by --help)."""
    value: Any = None
    """The value of the current hook's own flag."""


CallNext = Callable[[Request], int]
HookFunc = Callable[[Request, CallNext], CommandReturn]


@dataclass(frozen=True)
class GlobalHook:
    name: str
    func: HookFunc
    annotation: Any
    field: FieldInfo
    include: frozenset[str] | None = None
    """Commands the hook is limited to. None means every command."""

    def applies_to(self, cmd: CommandInfo, command_id: str | None = None) -> bool:
        """`command_id` is the command's path relative to the router that owns the hook."""
        if self.name in cmd.disabled_hooks:
            return False
        return self.include is None or (command_id or cmd.name) in self.include


def build_global_options(hooks: list[GlobalHook]) -> type[BaseModel]:
    fields: dict[str, Any] = {hook.name: (hook.annotation, hook.field) for hook in hooks}
    return create_model("GlobalOptions", **fields)


def help_hook(req: Request, call_next: CallNext) -> int:
    """Built-in --help / -h: show the command's help instead of running it."""
    req.console.print(render_help(req.cmd, req.prog, req.global_options))
    return 0