import sys
from typing import Union, List, Optional
from pydantic import ValidationError
from pydantic.fields import FieldInfo, _Unset
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from pycli.example import Example
from pycli.utils import argname_from_fieldname

def format_examples(examples : List[Example], prog : str, cmd : str) -> List[object]:

    printables = []

    printables.append("[bold green]EXAMPLES[/bold green]\n")
    
    for example in examples:
        printables.extend(example.format(prog, cmd))

    return printables

def format_flag(field_name : str, field_info : FieldInfo) -> None:

    aliases = [argname_from_fieldname(field_name)]

    if (
        field_info.json_schema_extra is not None and
        field_info.json_schema_extra is not _Unset and 
        "aliases" in field_info.json_schema_extra
    ):
        aliases.extend(field_info.json_schema_extra["aliases"])

    return ' '.join(aliases)

def format_error(
    error: Union[ValidationError, Exception],
    cmd_name : Optional[str],
    prog : Optional[str] = None,
    title: str = "Validation Error",
    show_input: bool = False,
) -> List[object]:
    """
    Format and display a Pydantic validation error in a readable way.
    
    Args:
        error: The ValidationError or generic Exception to format
        title: Title for the error panel
        show_input: Whether to show the input values that caused the error
    """
    printables = []
    
    ### Non validation error
    if not isinstance(error, ValidationError):

        printables.append(Panel(
            f"[bold red]{type(error).__name__}:[/bold red] {str(error)}",
            title=f"[bold red]✗ {title}[/bold red]",
            border_style="red",
            padding=(1, 2)
        ))

        return
    
    # Header
    error_count = error.error_count()
    header = Text()
    header.append(f"Found {error_count} validation error{'s' if error_count > 1 else ''}", 
                  style="bold red")
    
    printables.append(Panel(header, title=f"[bold red]✗ {title}[/bold red]", 
                       border_style="red", padding=(1, 2)))
    printables.append("")
    
    # Create table for errors
    table = Table(show_header=True, box=None, padding=(0, 1))
    table.add_column("Field", style="cyan", width=25)
    table.add_column("Error", style="red")
    table.add_column("Type", style="yellow", width=20)
    
    for err in error.errors():

        # Format the field location
        field_path = " → ".join(str(loc) for loc in err['loc'])
        
        # Get error message
        msg = err['msg']
        
        # Get error type
        error_type = err['type']
        
        # Add input value if requested
        if show_input and 'input' in err:
            input_val = err['input']
            if input_val is not None:
                msg += f"\n[dim]Got: {repr(input_val)}[/dim]"
        
        table.add_row(field_path, msg, error_type)
    
    printables.extend([table, ""])
    
    # Optional: Show suggested fix
    prog = prog or sys.argv[1]

    if cmd_name is None:
        printables.append(f"[dim]💡 see 'python3 {prog} --help' for more details.\n")
    else:
        printables.append(f"[dim]💡 see 'python3 {prog} {cmd_name} --help' for more details.\n")
    
    return printables