from dataclasses import dataclass
from typing import Any, FrozenSet, Tuple, Type, Dict
from pydantic import BaseModel
from pycli.types import Command

@dataclass(frozen=True)
class Example:
    args: Dict[str, Any]
    description: str


@dataclass(frozen=True)
class Model:
    pydantic_model: Type[BaseModel]
    spread: bool = True


@dataclass(frozen=True)
class CommandInfo:
    name: str
    cmd: Command
    model: Model
    description: str | None = None
    examples: Tuple[Example, ...] = ()
    strict: bool = True
    disabled_hooks: FrozenSet[str] = frozenset()

    @property
    def pydantic_model(self) -> Type[BaseModel]:
        return self.model.pydantic_model