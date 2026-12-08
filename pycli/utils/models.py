import inspect
from pydantic.fields import FieldInfo
from pydantic_core import PydanticUndefined
from typing import Annotated, Any, Callable, get_args, get_origin, Type
from pydantic import BaseModel, create_model
from pycli.constants import UNION_ORIGINS
from pycli.types import Command

_IGNORED_PARAMS = {"self", "cls"}


def unwrap_annotation(annotation: Any) -> Any:
    """Strip Annotated[...] and Optional/None from an annotation and return its base type.

    Generic aliases collapse to their origin (list[int] -> list).
    Real unions (int | str) are returned unchanged for the caller to handle.
    """
    origin = get_origin(annotation)

    if origin is Annotated:
        return unwrap_annotation(get_args(annotation)[0])

    if origin in UNION_ORIGINS:

        args = [a for a in get_args(annotation) if a is not type(None)]

        if len(args) == 1:
            return unwrap_annotation(args[0])
        
        return annotation

    return origin or annotation

def implicit_default(annotation: Any, default: Any) -> Any:
    """The default to give a parameter in the command's model.

    Bool parameters written without a default become flags that are off by default:
      flag: bool                        -> False
      flag: bool | None                 -> None
      flag: bool = Field(description=.) -> the same Field, with default False (or None)
    Anything else keeps its own default; parameters without one stay required (...).
    """

    if unwrap_annotation(annotation) is not bool:
        return ... if default is inspect.Parameter.empty else default

    implicit = None if allows_none(annotation) else False

    if default is inspect.Parameter.empty:
        return implicit

    if (
        isinstance(default, FieldInfo)
        and default.default is PydanticUndefined
        and default.default_factory is None
    ):
        return FieldInfo.merge_field_infos(default, default=implicit)

    return default


def allows_none(annotation: Any) -> bool:

    origin = get_origin(annotation)

    if origin is Annotated:
        return allows_none(get_args(annotation)[0])
    
    if origin in UNION_ORIGINS:
        return type(None) in get_args(annotation)
    
    return annotation is None or annotation is type(None)


def callable_name(func: Callable[..., Any]) -> str:
    return getattr(func, "__qualname__", None) or type(func).__qualname__

def ensure_supported_callable(obj: object) -> None:
    """Commands must be functions, methods or callable objects; classes aren't supported."""

    if inspect.isclass(obj):

        raise TypeError(
            f"'{obj.__qualname__}' is a class; commands must be functions or callable objects."
        )
    
    if not callable(obj):
        raise TypeError(f"{obj!r} (type '{type(obj).__name__}') is not callable.")

def create_model_from_func(
    name: str, 
    func: Command
) -> Type[BaseModel]:
    """Build a pydantic model whose fields mirror the parameters of `func`."""

    ensure_supported_callable(obj=func)

    fields: dict[str, Any] = {}
    func_name = callable_name(func)

    for param in inspect.signature(func, eval_str=True).parameters.values():
        
        if param.name in _IGNORED_PARAMS:
            continue

        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):

            raise TypeError(
                f"{func_name}: *args/**kwargs are not supported (parameter '{param.name}')."
            )

        if param.annotation is param.empty:
            raise TypeError(f"{func_name}: parameter '{param.name}' has no type annotation.")

        default = implicit_default(param.annotation, param.default)
        fields[param.name] = (param.annotation, default)

    return create_model(name, **fields)