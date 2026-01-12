import sys
import re
import os
from importlib import util
from typing import Optional, List, Union, Tuple, Dict, Any
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from pycli.field import Field
from pycli.command import format_flag, CommandInfo
from pycli.command_store import CommandStore, Group
from pycli.helper_types import Predicate
from pycli.utils import (
    args2dict, 
    unflatten_dict, 
    get_annotation_representation,
)


class Cli(CommandStore):

    def __init__(self, 
        name : str,
        description : Optional[str] = None,
        version : str = '1.0.0'
    ) -> None:
        super().__init__()

        self.name = name
        self.description = description
        self.version = version

        self.default_cmd = self.create_cmd(self.default, "default", add_help=False, strict=True)
        self.console = Console()

        self.__args : Optional[List[str]] = None

    def prog(self) -> str:

        if self.__args is None:
            raise Exception(f"{self.__args} is None.")
        
        return self.__args[0]

    def _get_files(self,
        root : str, 
        pattern_or_predicate : Union[str, Predicate]
    ) -> List[str]:

        matches = []

        predicate = (
            pattern_or_predicate 
            if callable(pattern_or_predicate) 
            else (lambda x : re.fullmatch(pattern_or_predicate, x) is not None)
        )
        
        for root, _, files in os.walk(root):

            for file in files:

                fullpath = os.path.join(root, file)

                if predicate(fullpath):
                    matches.append(fullpath)

        return matches
    
    def scan_dir(self, 
        root : str, 
        pattern_or_predicate : Union[str, Predicate]
    ) -> None:

        files = self._get_files(root, pattern_or_predicate)

        for file in files:

            spec = util.spec_from_file_location(
                name=os.path.splitext(os.path.basename(file))[0],
                location=file
            )

            module = util.module_from_spec(spec)
            
            spec.loader.exec_module(module)
    
    def add_group(self, group : Group) -> None:

        for name, cmd in group.commands().items():

            if name in self._cmds:
                raise ValueError(f"Command {name} already exists.")

            self._cmds[name] = cmd

    def format(self) -> List[object]:

        printables = []

        ### Header
        header = Text()
        header.append(self.name, style="bold cyan")

        if self.version:
            header.append(f" v{self.version}", style="dim")

        if self.description:
            header.append(f"\n{self.description}", style="yellow")
        
        printables.append(Panel(header, border_style="cyan", padding=(1, 2)))
        printables.append("")

        ### Commands
        if len(self._cmds) > 0:
            
            printables.append("[bold green]COMMANDS[/bold green]\n")

            cmd_table = Table(show_header=False, box=None, padding=(0, 2))
            cmd_table.add_column(style="cyan", width=50)
            cmd_table.add_column(style="white")

            for cmd_name, cmd_info in self._cmds.items():
                cmd_table.add_row(' '.join(cmd_info.usage[1:]), cmd_info.description)
                
            printables.append(cmd_table)
            printables.append("")

        ### Flags
        if len(self.default_cmd.pydantic_model.model_fields) > 0:

            printables.append("[bold green]OPTIONS[/bold green]\n")

            arg_table = Table(show_header=False, box=None, padding=(0, 2))

            arg_table.add_column(style="magenta", width=20)
            arg_table.add_column(style="yellow")
            arg_table.add_column(style="white")
                    
            for arg_name, arg_info in self.default_cmd.pydantic_model.model_fields.items():

                type_name = Text(get_annotation_representation(arg_info.annotation))
                
                arg_table.add_row(
                    format_flag(arg_name, arg_info), 
                    type_name, 
                    arg_info.description
                )
                    
            printables.append(arg_table)
            printables.append("")

        ### Examples
        if len([cmd for cmd in self._cmds.values() if len(cmd.examples) > 0]) > 0:

            printables.append("[bold green]EXAMPLES[/bold green]\n")
            
            for cmd in self._cmds.values():

                if len(cmd.examples) > 0:
                    printables.extend(cmd.examples[0].format(self.prog(), cmd.name))

        return printables

    def display_help(self) -> None:
        self.console.print(*self.format(), sep="\n")

    def display_version(self):
        self.console.print(f"[dim]{self.name} version {self.version}[/dim]")

    def default(self, 
        version : bool = Field(description="Displays the CLI's version.", aliases=["-v"]), 
        help : bool = Field(description="Displays help about the CLI.", aliases=["-h"]),
    ) -> None:
        
        if version:
            self.display_version()
            return
        
        if help:
            self.display_help()
            return

    def error(self,
        name : str = None, 
        error_type : Optional[str] = None,
        cmd : Optional[str] = None
    ) -> None:
        
        prog = self.prog()

        error_type = error_type if error_type is not None else (
            "option" if name.startswith("-")
            else "command"
        )

        name = name.partition("=")[0]
        
        # Format the error message
        error_text = Text()
        error_text.append("Unknown ", style="bold red")
        error_text.append(error_type, style="bold red")
        error_text.append(": ", style="bold red")
        error_text.append(name, style="bold yellow")
        
        # Format the help hint
        help_prog = prog if (error_type == 'command' or cmd is None) else f"{prog} {cmd}"
        help_text = Text()
        help_text.append("\n💡 Run ", style="dim")
        help_text.append(f"python3 {help_prog} --help", style="cyan")
        help_text.append(" for more details.", style="dim")
        
        # Combine message
        full_message = Text.assemble(error_text, help_text)
        
        # Display error panel
        self.console.print(Panel(
            full_message,
            title="[bold red]✗ Error[/bold red]",
            border_style="red",
            padding=(1, 2)
        ))

        # Exit
        sys.exit(0)

    def _resolve_command(self, 
        name : Optional[str] = None, 
        argv : Optional[List[str]] = None
    ) -> Tuple[str, List[str], CommandInfo]:
        
        argv = argv if argv is not None else sys.argv
        self.__args = argv
        argv = argv[1:] # Ignore prog name

        # Get command name
        if name is None:
            name = argv[0]
            argv = argv[1:]

        # Get the command to run
        if name not in self._cmds:
            return name, argv, self.default_cmd
        
        return name, argv, self.get_command(name)
    
    def _handle_unk_command(self, 
        name : str,
        argv : List[str],
        cmd : CommandInfo
    ) -> Dict[str, Any]:
        
        cmd_name = None if cmd is self.default_cmd else cmd.name
        error_type = None if cmd is self.default_cmd else "option"
        cmd_args = [name, *argv] if cmd is self.default_cmd else argv
        
        args_dict, unk_args = args2dict(
            cls=cmd.pydantic_model,
            args=cmd_args,
            return_unknown_args=True
        )

        if (
            len(unk_args) > 0 and 
            cmd.strict
        ):
            self.error(unk_args[0], error_type=error_type, cmd=cmd_name)

        return unflatten_dict(args_dict)
            
    def run(self, 
        name : Optional[str] = None,
        argv : Optional[List[str]] = None
    ) -> None:

        name, argv, cmd = self._resolve_command(name, argv)  
        args_dict = self._handle_unk_command(name, argv, cmd)     

        ### Execute The Command
        cmd.execute(
            prog=self.prog(),
            console=self.console,
            **args_dict
        )

    def __call__(self) -> None:
        self.run()