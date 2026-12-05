import inspect
from typing import Annotated, Any, Callable, get_args, get_origin, Type
from pydantic import BaseModel, create_model
from cli.constants import UNION_ORIGINS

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


def callable_name(func: Callable[..., Any]) -> str:
    return getattr(func, "__qualname__", None) or type(func).__qualname__

def create_model_from_func(
    name: str, 
    func: Callable[..., Any]
) -> Type[BaseModel]:

    """Build a pydantic model whose fields mirror the parameters of `func`."""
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

        default = ... if param.default is param.empty else param.default
        fields[param.name] = (param.annotation, default)

    return create_model(name, **fields)