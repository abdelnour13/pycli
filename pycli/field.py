from typing import Any, Sequence
from pydantic.fields import FieldInfo
from pydantic_core import PydanticUndefined
from pycli.constants import ALIASES_KEY

def Field(
    default: Any = PydanticUndefined,
    *,
    aliases: Sequence[str] | None = None,
    **kwargs: Any,
) -> Any:
    """pydantic.Field with an extra `aliases` argument for additional command-line flags.

    Example:
        verbose: bool = Field(False, description="Show more output.", aliases=["-v"])
    """
    if aliases:
        
        for alias in aliases:
            if not alias.startswith("-"):
                raise ValueError(f"Alias '{alias}' must start with '-' (e.g. '-v' or '--verb').")

        extra = kwargs.get("json_schema_extra")

        if callable(extra):
            raise TypeError("'aliases' can't be combined with a callable json_schema_extra.")

        kwargs["json_schema_extra"] = {**(extra or {}), ALIASES_KEY: list(aliases)}

    return FieldInfo(**{ "default": default, **kwargs })