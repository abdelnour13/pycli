import json
import tomllib
from pydantic_core import PydanticCustomError
from typing import Dict, Callable, TypeAlias

ParseFn : TypeAlias = Callable[[str], Dict]

def json_parser(s : str) -> Dict:

    try:
        return json.loads(s=s)
    except json.JSONDecodeError as e:

        raise PydanticCustomError(
            'invalid_json',
            'Invalid Json String : {msg}',
            { 'msg' : e.msg }
        )
    
def toml_parser(s : str) -> Dict:

    try:
        return tomllib.loads(f"config = {s}")['config']
    except json.JSONDecodeError as e:

        raise PydanticCustomError(
            'invalid_toml',
            'Invalid TOML String : {msg}',
            { 'msg' : e.msg }
        )