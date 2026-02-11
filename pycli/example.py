from dataclasses import dataclass
from typing import Dict, Any, List
from pycli.utils import flatten_dict, argname_from_fieldname
from pycli.format_utils import format_string, format_usage
from rich.text import Text


@dataclass(frozen=True)
class Example:
    args : Dict[str, Any]
    description : str

    def format(self, prog : str, cmd : str) -> List[object]:

        ### Description
        printables = [*format_string(f"{self.description}", "  # ", "dim")]

        ### Arguments
        command = ' '.join([
            "python3", prog, cmd, 
            *[
                f'{argname_from_fieldname(key)}={value}' if not isinstance(value, bool)
                else (argname_from_fieldname(key) if value else '')
                for key, value in flatten_dict(self.args).items()
            ]
        ])

        printables.extend(format_usage(command))

        return printables