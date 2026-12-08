"""Everything that is shown on screen. Functions here build rich objects; they never print."""

import os
import shlex
import sys
import textwrap
from typing import Annotated, Any, Literal, get_args, get_origin
from pydantic import BaseModel, ValidationError
from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from pycli.core.command import CommandInfo, Example
from pycli.utils.models import unwrap_annotation
from pycli.utils.parsing import argname_from_fieldname, field_flags, is_negatable
from pycli.constants import RENDER_WIDTH as WIDTH, UNION_ORIGINS, SEQUENCE_TYPES


# ---------------------------------------------------------------- helpers


def prog() -> str:
    """How the user invoked the program, e.g. 'python3 main.py', 'python3 -m mycli' or 'mycli'."""

    orig_argv = getattr(sys, "orig_argv", [])  # the full interpreter command line (3.10+)

    if len(orig_argv) >= 3 and orig_argv[1] == "-m":
        return f"python3 -m {orig_argv[2]}"

    script = os.path.basename(sys.argv[0])

    if script == "__main__.py":
        package = os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0])))
        return f"python3 -m {package}"
    
    if script.endswith(".py"):
        return f"python3 {script}"
    
    return script


def _wrap_text(text: str, width: int = WIDTH) -> list[str]:
    """Wrap text to `width`, keeping the user's own line breaks."""

    lines: list[str] = []

    for paragraph in text.splitlines() or [""]:
        lines.extend(textwrap.wrap(paragraph, width) or [""])
    
    return lines


def _wrap_tokens(tokens: list[str], width: int = WIDTH) -> list[str]:
    """Join tokens into lines of at most `width`, never splitting a token."""

    lines: list[str] = []

    current = ""

    for token in tokens:

        if current and len(current) + 1 + len(token) > width:
            lines.append(current)
            current = token
        else:
            current = f"{current} {token}" if current else token

    if current:
        lines.append(current)

    return lines


def type_repr(annotation: Any) -> str:
    """Readable name for an annotation: int, list[str], int | None, Literal['a', 'b']."""
    origin = get_origin(annotation)
    args = get_args(annotation)

    if annotation is None or annotation is type(None):
        return "None"
    
    if annotation is Ellipsis:
        return "..."
    
    if isinstance(annotation, list):  # Callable[[int, str], bool] argument list
        return f"[{', '.join(type_repr(arg) for arg in annotation)}]"
    
    if origin is Annotated:
        return type_repr(args[0])
    
    if origin in UNION_ORIGINS:
        return " | ".join(type_repr(arg) for arg in args)
    
    if origin is Literal:
        return f"Literal[{', '.join(repr(arg) for arg in args)}]"
    
    if origin is not None:
        name = getattr(origin, "__name__", None) or str(origin).removeprefix("typing.")
        return f"{name}[{', '.join(type_repr(arg) for arg in args)}]" if args else name

    return getattr(annotation, "__name__", None) or str(annotation).removeprefix("typing.")


# ---------------------------------------------------------------- usage


def usage_from_model(model: type[BaseModel], cmd_name: str, prog: str) -> list[str]:
    """Usage line as tokens, e.g. ['python3 main.py', 'run', '--path PATH', '[--count COUNT]']."""
    tokens = [prog, cmd_name]

    for field_name, field_info in model.model_fields.items():

        flag = argname_from_fieldname(field_name)
        base_type = unwrap_annotation(field_info.annotation)
        metavar = field_name.upper()

        if base_type is bool:
            arg = f"{flag} | --no-{flag[2:]}" if is_negatable(field_info) else flag
        elif base_type in SEQUENCE_TYPES:
            arg = f"{flag} [{metavar} ...]"
        else:
            arg = f"{flag} {metavar}"

        if not field_info.is_required():
            tokens.append(f"[{arg}]")
        elif base_type is bool:
            tokens.append(f"({arg})")
        else:
            tokens.append(arg)

    return tokens


def render_usage(tokens: list[str], width: int = WIDTH) -> list[Text]:
    """A command line, wrapped with shell-style `\\` continuations."""

    lines = _wrap_tokens(tokens, width)
    printables = []

    for i, line in enumerate(lines):
        indent = "  " if i == 0 else "      "
        suffix = " \\" if i < len(lines) - 1 else ""
        printables.append(Text(f"{indent}{line}{suffix}", style="cyan"))

    return printables


# ---------------------------------------------------------------- examples


def _example_tokens(example: Example, model: type[BaseModel]) -> list[str]:

    tokens = []

    for key, value in example.args.items():
        
        flag = argname_from_fieldname(key)

        if isinstance(value, bool):
            if value:
                tokens.append(flag)
            elif key in model.model_fields and is_negatable(model.model_fields[key]):
                tokens.append(f"--no-{flag[2:]}")
            # False on a flag that defaults to False: nothing to type
        elif isinstance(value, (list, tuple, set, frozenset)):
            tokens.append(" ".join([flag, *(shlex.quote(str(v)) for v in value)]))
        else:
            tokens.append(f"{flag} {shlex.quote(str(value))}")

    return tokens


def render_example(example: Example, cmd: CommandInfo, prog: str) -> list[Text]:

    printables = [Text(f"  # {line}", style="dim") for line in _wrap_text(example.description)]

    printables.extend(
        render_usage([prog, cmd.name, *_example_tokens(example, cmd.pydantic_model)])
    )

    return printables


def _render_example_list(pairs: list[tuple[Example, CommandInfo]], prog: str) -> list[RenderableType]:

    printables: list[RenderableType] = [Text("EXAMPLES", style="bold green"), Text()]

    for i, (example, cmd) in enumerate(pairs):

        if i > 0:
            printables.append(Text())

        printables.extend(render_example(example, cmd, prog))

    return printables


# ---------------------------------------------------------------- help page


def _arguments_table(model: type[BaseModel], flag_width: int = 40) -> Table:

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style="magenta", width=flag_width)
    table.add_column(style="yellow")
    table.add_column(style="white")

    for field_name, field_info in model.model_fields.items():

        flags = field_flags(field_name, field_info)

        if is_negatable(field_info):
            flags.insert(1, f"--no-{flags[0][2:]}")

        table.add_row(
            Text(", ".join(flags)),
            Text(type_repr(field_info.annotation)),
            Text(field_info.description or ""),
        )

    return table


def render_help(
    cmd: CommandInfo, prog: str, global_options: type[BaseModel] | None = None
) -> Group:
    printables: list[RenderableType] = []

    # Header
    header = Text(cmd.name, style="bold cyan")
    if cmd.description:
        header.append("\n\n")
        header.append("\n".join(_wrap_text(cmd.description)), style="yellow")
    printables.append(Panel(header, border_style="cyan", padding=(1, 2)))

    # Usage
    printables.extend([Text("USAGE", style="bold green"), Text()])
    usage = usage_from_model(cmd.pydantic_model, cmd.name, prog)
    if global_options is not None:
        usage.extend(usage_from_model(global_options, "", "")[2:])
    printables.extend(render_usage(usage))
    printables.append(Text())

    # Arguments
    if cmd.pydantic_model.model_fields:
        printables.extend([Text("ARGUMENTS", style="bold green"), Text()])
        printables.append(_arguments_table(cmd.pydantic_model))
        printables.append(Text())

    # Global hooks (--help, ...)
    if global_options is not None and global_options.model_fields:
        printables.extend([Text("GLOBAL OPTIONS", style="bold green"), Text()])
        printables.append(_arguments_table(global_options))
        printables.append(Text())

    # Examples
    if cmd.examples:
        printables.extend(_render_example_list([(e, cmd) for e in cmd.examples], prog))
        printables.append(Text())

    return Group(*printables)


# ---------------------------------------------------------------- errors


def render_error(error: Exception, title: str = "Error") -> Panel:

    message = Text()
    message.append(f"{type(error).__name__}: ", style="bold red")
    message.append(str(error))

    return Panel(
        message,
        title=Text(f"✗ {title}", style="bold red"),
        border_style="red",
        padding=(1, 2),
    )


def render_validation_error(
    error: ValidationError,
    cmd_name: str | None,
    prog: str,
    title: str = "Validation Error",
    show_input: bool = False,
) -> Group:
    
    count = error.error_count()
    header = Text(f"Found {count} validation error{'s' if count > 1 else ''}", style="bold red")

    printables: list[RenderableType] = [
        Panel(header, title=Text(f"✗ {title}", style="bold red"), border_style="red", padding=(1, 2)),
        Text(),
    ]

    table = Table(show_header=True, box=None, padding=(0, 1))
    table.add_column("Field", style="cyan", width=25)
    table.add_column("Error", style="red")
    table.add_column("Type", style="yellow", width=20)

    for err in error.errors():

        field_path = " → ".join(str(loc) for loc in err["loc"])
        message = Text(err["msg"])

        if show_input and err.get("input") is not None:
            message.append(f"\nGot: {err['input']!r}", style="dim")

        table.add_row(Text(field_path), message, Text(err["type"]))

    printables.extend([table, Text()])

    target = f"{prog} {cmd_name}" if cmd_name else prog
    printables.append(Text(f"💡 see '{target} --help' for more details.", style="dim"))

    return Group(*printables)


def render_unknown_error(kind: Literal["command", "option"], name: str, help_target: str) -> Panel:
    """Error for an unknown command or option, with a hint to run `<help_target> --help`."""

    message = Text()
    message.append(f"Unknown {kind}: ", style="bold red")
    message.append(name.partition("=")[0], style="bold yellow")
    message.append("\n\n💡 Run ", style="dim")
    message.append(f"{help_target} --help", style="cyan")
    message.append(" for more details.", style="dim")

    return Panel(
        message,
        title=Text("✗ Error", style="bold red"),
        border_style="red",
        padding=(1, 2),
    )


# ---------------------------------------------------------------- CLI-level pages


def render_version(name: str, version: str) -> Text:
    return Text(f"{name} version {version}", style="dim")


def render_router_help(
    name: str,
    description: str | None,
    commands: dict[str, CommandInfo],
    routers: dict[str, str | None],
    options_model: type[BaseModel],
    prog: str,
    global_options: type[BaseModel] | None = None,
    version: str | None = None,
) -> Group:
    """Help page of the CLI or of a router.

    Args:
        commands: The router's own commands.
        routers: Its direct sub-routers, as name -> description.
        options_model: Flags of the router's default command (--help, --version, ...).
        prog: How to invoke the router, e.g. 'python3 app.py files'.
        global_options: Flags of the hooks that apply to every command here.
    """
    printables: list[RenderableType] = []

    # Header
    header = Text(name, style="bold cyan")

    if version:
        header.append(f" v{version}", style="dim")
    if description:
        header.append("\n\n")
        header.append("\n".join(_wrap_text(description, 88)), style="yellow")

    printables.extend([Panel(header, border_style="cyan", padding=(1, 2)), Text()])

    # Commands
    if commands:

        printables.extend([Text("COMMANDS", style="bold green"), Text()])

        for cmd in commands.values():

            if cmd.description:
                printables.extend(
                    Text(f"  # {line}", style="dim") for line in _wrap_text(cmd.description)
                )
            # Drop the program name: just `<command> <flags...>`
            printables.extend(render_usage(usage_from_model(cmd.pydantic_model, cmd.name, prog)[1:]))
            printables.append(Text())

    # Sub-routers
    if routers:

        printables.extend([Text("COMMAND GROUPS", style="bold green"), Text()])

        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column(style="cyan", width=20)
        table.add_column(style="white")

        for router_name, router_description in routers.items():
            table.add_row(Text(router_name), Text(router_description or ""))

        printables.extend([table, Text()])
        printables.append(Text(f"💡 Run '{prog} <group> --help' to see a group's commands.", style="dim"))
        printables.append(Text())

    # Options of the default command (--version, --help)
    if options_model.model_fields:
        printables.extend([Text("OPTIONS", style="bold green"), Text()])
        printables.extend([_arguments_table(options_model, flag_width=20), Text()])

    # Flags every command accepts
    if global_options is not None and global_options.model_fields:
        title = Text("GLOBAL OPTIONS", style="bold green")
        title.append("  (accepted by every command in this group)" if version is None
                     else "  (accepted by every command)", style="dim")
        printables.extend([title, Text()])
        printables.extend([_arguments_table(global_options, flag_width=20), Text()])

    # First example of each command
    first_examples = [(cmd.examples[0], cmd) for cmd in commands.values() if cmd.examples]
    
    if first_examples:
        printables.extend(_render_example_list(first_examples, prog))
        printables.append(Text())

    return Group(*printables)