import json
import yaml
import os
import tomllib
from typing import Dict, Any, TypeAlias, Callable

ObjectWriter : TypeAlias = Callable[[str, Dict[str, Any]],None]
ObjectReader : TypeAlias = Callable[[str], Dict[str, Any]]

__writer_registry : Dict[str, ObjectWriter] = dict()
__reader_registry : Dict[str, ObjectReader] = dict()

###########################################
################# Writers #################
###########################################

def json_write( 
    filename : str,
    o : Dict[str, Any]
) -> None:
        
    with open(filename, 'w') as f:
        json.dump(o, f, indent=4)

def yaml_write( 
    filename : str,
    o : Dict[str, Any]
) -> None:
        
    with open(filename, 'w') as f:
        yaml.dump(o, f)

###########################################
################# Readers #################
###########################################

def json_read(filename : str) -> Dict[str, Any]:

    r = None

    with open(filename, 'r') as f:
        r = json.load(f)

    return r

def yaml_read(filename : str) -> Dict[str, Any]:

    r = None

    with open(filename, 'r') as f:
        r = yaml.safe_load(f)

    return r

def toml_read(filename : str) -> Dict[str, Any]:
    
    with open(filename, 'rb') as f:
        r = tomllib.load(f)

    return r

############################################
################# Register #################
############################################

__writer_registry['json'] = json_write
__writer_registry['yaml'] = yaml_write
__writer_registry['yml']  = yaml_write

__reader_registry['json'] = json_read
__reader_registry['yaml'] = yaml_read
__reader_registry['yml']  = yaml_read
__reader_registry['toml'] = toml_read

supported_write_extensions = list(__writer_registry.keys())
supported_read_extensions  = list(__reader_registry.keys())

##########################################################
################# Write & Read functions #################
##########################################################

def write_object(filename : str, o : Dict[str, Any]) -> None:

    extension = os.path.splitext(filename)[-1].strip(os.extsep)

    if extension not in __writer_registry:
        raise ValueError(f"Unsupported extension {extension}, supported extensions : {', '.join(__writer_registry.keys())}.")
    
    writer = __writer_registry[extension]
    writer(filename, o)

def read_object(filename : str) -> Dict[str, Any]:

    extension = os.path.splitext(filename)[-1].strip(os.extsep)

    if extension not in __reader_registry:
        raise ValueError(f"Unsupported extension {extension}, supported extensions : {', '.join(__reader_registry.keys())}.")
    
    reader = __reader_registry[extension]
    
    return reader(filename)