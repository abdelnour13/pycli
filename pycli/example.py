from dataclasses import dataclass
from typing import Dict, Any, List
from pycli.utils import flatten_dict, argname_from_fieldname

@dataclass(frozen=True)
class Example:
    args : Dict[str, Any]
    description : str

    def format(self, prog : str, cmd : str) -> List[object]:

        printables = []
        
        printables.append(f"  [dim]# {self.description}[/dim]")

        printables.append(f"[cyan]   python3 {prog} {cmd}[/cyan]")

        for key, value in flatten_dict(self.args).items():

            if value is not None:
                printables[-1] += f" [cyan]{f'{argname_from_fieldname(key)}={value}'}[/cyan]"

        return printables