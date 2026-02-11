import sys
import re
import os
from importlib import util
from typing import Optional, List, Union, Dict, Any, Generator
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from pycli.field import Field
from pycli.command import format_flag, CommandInfo
from pycli.command_store import CommandStore, Group
from pycli.helper_types import Predicate
from itertools import chain
from dataclasses import dataclass
from pycli.format_utils import format_string, format_usage
from pycli.utils import args2dict, unflatten_dict, get_annotation_representation, chunkify_string

@dataclass
class Request:
    prog : Optional[str] = None
    name : Optional[str] = None
    argv : Optional[List[str]] = None
    cmd  : Optional[CommandInfo] = None
    args_dict : Optional[Dict[str, Any]] = None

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

        self.default_cmd = self.create_cmd(
            self.default, 
            "default", 
            add_help=False, 
            strict=True,
            add_save_to=False,
            add_from_conf=False
        )

        self.console = Console()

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

            header.append("\n")

            for chunk in chunkify_string(self.description, 88):
                header.append(Text(chunk, style="yellow"))
        
        printables.append(Panel(header, border_style="cyan", padding=(1, 2)))
        printables.append("")

        ### Commands
        if len(self._cmds) > 0:
            
            printables.append("[bold green]COMMANDS[/bold green]\n")

            for cmd_name, cmd_info in self._cmds.items():
                    
                if cmd_info.description is not None:
                    printables.extend(format_string(cmd_info.description, "  # ", "dim"))

                printables.extend(format_usage(' '.join(cmd_info.usage[1:])))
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
                    printables.append("")

        return printables
    
    def prog(self):
        return os.path.basename(sys.argv[0])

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
        prog : str,
        name : str = None, 
        error_type : Optional[str] = None,
        cmd : Optional[str] = None
    ) -> None:
        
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

    def _resolve_command(self, req : Request) ->  Generator[bool, None, None]:

        req.argv = req.argv if req.argv is not None else sys.argv
        req.prog = req.argv[0]
        req.argv = req.argv[1:] # Ignore program name

        if len(req.argv) == 0:
            print("No command or flag specified")
            yield False

        # Get command name
        if req.name is None:
            req.name = req.argv[0]
            req.argv = req.argv[1:]

        # Get the command to run
        if req.name not in self._cmds:
            req.cmd = self.default_cmd
        else:
            req.cmd = self.get_command(req.name)
        
        yield True
    
    def _parse_args(self, req : Request) -> Generator[bool, None, None]:
        
        cmd_name = None if req.cmd is self.default_cmd else req.name
        error_type = None if req.cmd is self.default_cmd else "option"
        cmd_args = [req.name, *req.argv] if req.cmd is self.default_cmd else req.argv
        
        args_dict, unk_args = args2dict(
            cls=req.cmd.pydantic_model,
            args=cmd_args,
            return_unknown_args=True
        )

        if (
            len(unk_args) > 0 and 
            req.cmd.strict
        ):
            self.error(req.prog, unk_args[0], error_type=error_type, cmd=cmd_name)
            yield False
        
        req.args_dict = unflatten_dict(args_dict)

        yield True
    
    def _execute_command(self, req: Request) -> Generator[bool, None, None]:

        req.cmd.execute(
            prog=req.prog,
            console=self.console,
            **req.args_dict
        )

        yield True

    def run(self, 
        name : Optional[str] = None,
        argv : Optional[List[str]] = None
    ) -> None:
        
        req = Request(
            name=name,
            argv=argv
        )

        for should_continue in chain(
            self._resolve_command(req),
            self._parse_args(req),
            self._execute_command(req)
        ):
            if not should_continue:
                break

    def __call__(self) -> None:
        self.run()