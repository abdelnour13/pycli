import json
import yaml
import os
from typing import Dict, Any, TypeAlias, Callable

FileWriter : TypeAlias = Callable[[str, Dict[str, Any]],None]

__writer_registry : Dict[str, FileWriter] = dict()

def json_write( 
    filename : str,
    o : Dict[str, Any]
) -> None:
        
    with open(filename, 'w') as f:
        json.dump(o, f)

def yaml_write( 
    filename : str,
    o : Dict[str, Any]
) -> None:
        
    with open(filename, 'w') as f:
        yaml.dump(o, f)

__writer_registry['json'] = json_write
__writer_registry['yaml'] = yaml_write
__writer_registry['yml']  = yaml_write

supported_write_extensions = list(__writer_registry.keys())

def write_object(filename : str, o : Dict[str, Any]) -> None:

    extension = os.path.splitext(filename)[-1].strip(os.extsep)

    if extension not in __writer_registry:
        raise ValueError(f"Unsupported extension {extension}, supported extensions : {', '.join(__writer_registry.keys())}.")
    
    writer = __writer_registry[extension]
    writer(filename, o)
