from typing import Callable, TypeAlias, Union, Type

Command : TypeAlias = Union[Callable[...,None], Type[Callable]]
Predicate : TypeAlias = Callable[[str], bool]