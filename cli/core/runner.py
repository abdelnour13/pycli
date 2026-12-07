from dataclasses import replace
from typing import Any, List, Tuple
from pydantic import ValidationError
from cli.core.hooks import GlobalHook, Request
from cli.utils.render import render_validation_error
from cli.constants import HELP_HOOK

EXIT_OK = 0
EXIT_USAGE_ERROR = 2

def to_exit_code(result: Any) -> int:
    """Commands and hooks may return an int exit code; anything else counts as success."""
    if isinstance(result, int) and not isinstance(result, bool):
        return result
    
    return EXIT_OK


def execute_command(
    req: Request, 
    hooks: List[Tuple[GlobalHook, Any]]
) -> int:
    """Run the given hooks in order around the command, then return the exit code.

    `hooks` are the hooks whose flag was given, each with its validated value.
    """

    def call(index: int, current: Request) -> int:

        if index == len(hooks):
            return _validate_and_run(current)

        hook, value = hooks[index]
        hook_req = replace(current, value=value, args=dict(current.args))

        return to_exit_code(
            hook.func(
                hook_req, 
                lambda nxt: call(index + 1, nxt)
            )
        )

    return call(0, req)

def _validate_and_run(req: Request) -> int:

    cmd = req.cmd

    try:
        instance = cmd.pydantic_model.model_validate(req.args)
    except ValidationError as e:

        has_help = HELP_HOOK in req.global_options.model_fields

        req.error_console.print(
            render_validation_error(
                e, 
                cmd.name if has_help else None, 
                req.prog,
                title="Configuration Error", 
                show_input=True,
            )
        )
        
        return EXIT_USAGE_ERROR

    if not cmd.model.spread:
        return to_exit_code(cmd.cmd(instance))

    model_cls = type(instance)
    names = [*model_cls.model_fields, *model_cls.model_computed_fields]
    
    values = {
        name: getattr(instance, name) 
        for name in names
    }

    # cmd_instance = cmd.cmd(**values)
    return to_exit_code(cmd.cmd(**values))