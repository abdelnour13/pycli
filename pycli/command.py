import os
import sys
from dataclasses import dataclass
from typing import Type, Optional, List, Any
from pydantic import BaseModel
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from pydantic import ValidationError
from pycli.helper_types import Command
from pycli.utils import usage_from_model, get_annotation_representation, chunkify_string
from pycli.format_utils import format_error, format_examples, format_flag, format_usage, format_string
from pycli.example import Example
from pycli.io import write_object, read_object

@dataclass
class Model:
    pydantic_model : Type[BaseModel]
    spread : bool = True

@dataclass(frozen=True)
class CommandInfo:
    name : str
    description : Optional[str]
    cmd : Command
    model : Model
    description : Optional[str]
    examples : List[Example]
    has_help : bool
    has_save_to : bool
    has_from_conf : bool
    strict : bool

    @property
    def pydantic_model(self) -> Type[BaseModel]:
        return self.model.pydantic_model

    @property
    def usage(self) -> List[str]:

        return usage_from_model(
            self.model.pydantic_model, 
            self.name, 
            os.path.basename(sys.argv[0])
        )
    
    def format_usage(self) -> List[object]:

        printables = []
        prev = None

        for i,chunk in enumerate(chunkify_string(' '.join(self.usage), 100)):

            if prev is not None:

                if i == 1:
                    printables.append(Text(" " * 2 + f"{prev} \\", style="cyan"))
                else:
                    printables.append(Text(" " * 6 + f"{prev} \\", style="cyan"))

            prev = chunk

        if i == 0:
            printables.append(Text(" " * 2 + f"  {prev} ", style="cyan"))
        else:
            printables.append(Text(" " * 6 + f"{prev}", style="cyan"))

        return printables
    
    def format_command(self, prog : str) -> List[object]:

        printables = []

        ### Header
        header = Text()
        header.append(self.name, style="bold cyan")

        if self.description is not None:

            header.append("\n\n")
            
            for obj in format_string(self.description, "", style="yellow", postfix="\n"):
                header.append(obj)

        # if self.description is not None:
        #    header.append(f"\n{self.description}", style="yellow")
            
        header = Panel(header, border_style="cyan", padding=(1, 2))

        printables.append(header)

        ### Usage
        printables.append("[bold green]USAGE[/bold green]\n")
        printables.extend(self.format_usage())
        printables.append("")

        ### Arguments
        if len(self.model.pydantic_model.model_fields) > 0:
            
            printables.append("[bold green]ARGUMENTS[/bold green]\n")

            arg_table = Table(show_header=False, box=None, padding=(0, 2))

            arg_table.add_column(style="magenta", width=40)
            arg_table.add_column(style="yellow")
            arg_table.add_column(style="white")
                    
            for arg_name, arg_info in self.model.pydantic_model.model_fields.items():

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
        if len(self.examples) > 0:
            printables.extend(format_examples(self.examples, prog, self.name))

        return printables
    
    def display_help(self, console : Console, prog : str) -> str:
        console.print(*self.format_command(prog), sep="\n")  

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
        
        help : bool = kwargs.get('help', False)
        from_conf : Optional[str] = kwargs.get('from_conf', None)
        save_to : Optional[str] = kwargs.get('save_to', None) 
        
        ### Check For Help Flag
        if self.has_help and help:
            self.display_help(console, prog)
            return 
        
        if self.has_from_conf and from_conf is not None:
            kwargs = read_object(from_conf)

        ### Check For Validation
        try:

            instance = self.model.pydantic_model(**kwargs)
            kwargs = instance.model_dump()

            if self.has_help:
                kwargs.pop('help', None)

            if self.has_save_to:
                kwargs.pop('save_to', None)

            if self.has_from_conf:
                kwargs.pop('from_conf', None)

        except ValidationError as e:
            self.display_validation_errors(console, e, prog)
            return
        
        ### Run Command
        if self.model.spread:
            self.cmd(**kwargs) 
        else:
            self.cmd(instance)

        ### Save into config file
        if save_to is not None and self.has_save_to:
            write_object(save_to, kwargs)