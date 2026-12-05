from dataclasses import dataclass
from typing import Any
from pydantic import BaseModel
from cli.types import Command

@dataclass(frozen=True)
class Example:
    args: dict[str, Any]
    description: str


@dataclass(frozen=True)
class Model:
    pydantic_model: type[BaseModel]
    spread: bool = True


@dataclass(frozen=True)
class CommandInfo:
    name: str
    cmd: Command
    model: Model
    description: str | None = None
    examples: tuple[Example, ...] = ()
    strict: bool = True
    disabled_hooks: frozenset[str] = frozenset()

    @property
    def pydantic_model(self) -> type[BaseModel]:
        return self.model.pydantic_model