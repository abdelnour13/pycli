import json
import tomllib
from pydantic import BeforeValidator
from pydantic_core import PydanticCustomError
from typing import Annotated, Dict, Type, Callable, Generic, TypeVar, TYPE_CHECKING, TypeAlias, Tuple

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


T = TypeVar("T")

if TYPE_CHECKING:
    Parsable = Annotated
else:
    class Parsable(Generic[T]):

        def __class_getitem__(cls, tp: Tuple[Type[T], ParseFn]):

            cls_, parser = tp

            return Annotated[
                cls_,
                BeforeValidator(parser)
            ]
        