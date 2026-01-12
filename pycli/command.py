import os
import sys
from dataclasses import dataclass
from typing import Type, Optional, List, Dict, Any
from pydantic import BaseModel
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from pycli.helper_types import Command
from pycli.utils import usage_from_model, get_annotation_representation, argname_from_fieldname, flatten_dict, flatten_model_fields
from pycli.format import format_error
from pydantic import ValidationError
from pydantic.fields import FieldInfo, _Unset

@dataclass(frozen=True)
class Example:
    args : Dict[str, Any]
    description : str

def format_usage(usage : List[str]) -> str:

    repr = usage[:2]

    for part in usage[2:]:
        repr.append(f"[bold]{part}[/bold]")

    return f"  [cyan]{' '.join(repr)}[/cyan]"

def format_example(example : Example, prog : str, cmd : str) -> List[object]:

    printables = []
    
    printables.append(f"  [dim]# {example.description}[/dim]")

    printables.append(f"[cyan]   python3 {prog} {cmd}[/cyan]")

    for key, value in flatten_dict(example.args).items():

        if value is not None:
            printables[-1] += f" [cyan]{f'{argname_from_fieldname(key)}={value}'}[/cyan]"

    return printables

def format_examples(examples : List[Example], prog : str, cmd : str) -> List[object]:

    printables = []

    printables.append("[bold green]EXAMPLES[/bold green]\n")
    
    for example in examples:
        printables.extend(format_example(example, prog, cmd))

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

def format_command(cmd : 'CommandInfo', prog : str) -> List[object]:

    printables = []

    ### Header
    header = Text()
    header.append(cmd.name, style="bold cyan")

    if cmd.description is not None:
        header.append(f"\n{cmd.description}", style="yellow")
        
    header = Panel(header, border_style="cyan", padding=(1, 2))

    printables.append(header)

    ### Usage
    printables.append("[bold green]USAGE[/bold green]")
    printables.append(format_usage(cmd.usage))
    printables.append("")

    ### Arguments
    if len(cmd.pydantic_model.model_fields) > 0:
        
        printables.append("[bold green]ARGUMENTS[/bold green]\n")

        arg_table = Table(show_header=False, box=None, padding=(0, 2))

        arg_table.add_column(style="magenta", width=40)
        arg_table.add_column(style="yellow")
        arg_table.add_column(style="white")
                
        for arg_name, arg_info in flatten_model_fields(cmd.pydantic_model).items():

            type_name = Text(get_annotation_representation(arg_info.annotation))
            arg_name = format_flag(arg_name, arg_info)

            arg_table.add_row(
                arg_name, 
                type_name, 
                arg_info.description
            )
            
    printables.append(arg_table)
    printables.append("")
    
    ### Examples
    if len(cmd.examples) > 0:
        printables.extend(format_examples(cmd.examples, prog, cmd.name))

    return printables

@dataclass(frozen=True)
class CommandInfo:
    name : str
    description : Optional[str]
    cmd : Command
    pydantic_model : Type[BaseModel]
    description : Optional[str]
    examples : List[Example]
    has_help : bool
    strict : bool

    @property
    def usage(self) -> List[str]:

        return usage_from_model(
            self.pydantic_model, 
            self.name, 
            os.path.basename(sys.argv[0])
        )
    
    def display_help(self, console : Console, prog : str) -> str:
        console.print(*format_command(self, prog), sep="\n")  

    def display_validation_errors(self, console : Console, error : ValidationError, prog : str):
        
        console.print(*format_error(
            error=error, 
            cmd_name=self.name,
            prog=prog,
            title="Configuration Error", 
            show_input=True
        ))

    def execute(self,
        prog : str,
        console : Console, 
        **kwargs : Any,
    ) -> None:
        
        ### Check For Help Flag
        if self.has_help and kwargs.get('help', False):
            self.display_help(console, prog)
            return
                
        ### Check For Validation
        try:

            kwargs = dict(self.pydantic_model(**kwargs))

            if self.has_help:
                kwargs.pop('help', None)

        except ValidationError as e:
            self.display_validation_errors(console, e, prog)
            return
        
        ### Run Command
        self.cmd(**kwargs)   