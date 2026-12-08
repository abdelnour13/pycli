import re
from dataclasses import dataclass
from typing import Any, Callable, Type, Dict, List, FrozenSet
from pydantic import BaseModel, create_model
from pydantic.fields import FieldInfo
from rich.console import Console
from pycli.core.command import CommandInfo
from pycli.utils.render import render_help
from pycli.types import CommandReturn

@dataclass(frozen=True)
class Request:
    cmd: CommandInfo
    """The command being run. Frozen: use dataclasses.replace to pass a changed copy on."""
    args: Dict[str, Any]
    """The command's arguments as parsed, not yet validated. Hook flags are not included."""
    prog: str
    console: Console
    error_console: Console
    global_options: Type[BaseModel]
    """Model holding the flags of every hook that applies to this command (used by --help)."""
    value: Any = None
    """The value of the current hook's own flag."""


CallNext = Callable[[Request], CommandReturn]
HookFunc = Callable[[Request, CallNext], CommandReturn]

@dataclass(frozen=True)
class GlobalHook:
    name: str
    func: HookFunc
    annotation: Any
    field: FieldInfo
    include: "frozenset[str | re.Pattern[str]] | None" = None
    """Commands the hook is limited to: exact paths, or compiled patterns matched against the
    whole path. None means every command."""

    def applies_to(self, cmd: CommandInfo, command_id: str) -> bool:
        """Whether this hook runs for `cmd`.

        `command_id` is the command's path relative to the router that owns the hook
        ('ls', 'files::ls'), the same form `include` uses.
        """
        if self.name in cmd.disabled_hooks:
            return False
        
        if self.include is None:
            return True
        
        return any(matches_target(target, command_id) for target in self.include)


def matches_target(target: "str | re.Pattern[str]", command_id: str) -> bool:

    if isinstance(target, str):
        return target == command_id
    
    return target.fullmatch(command_id) is not None

def build_global_options(hooks: List[GlobalHook]) -> Type[BaseModel]:

    fields = {
        hook.name: (hook.annotation, hook.field) 
        for hook in hooks
    }
    
    return create_model("GlobalOptions", **fields)


def help_hook(req: Request, call_next: CallNext) -> int:
    """Built-in --help / -h: show the command's help instead of running it."""
    req.console.print(render_help(req.cmd, req.prog, req.global_options))
    return 0