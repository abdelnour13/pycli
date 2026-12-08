from typing import Callable, TypeAlias

CommandReturn : TypeAlias = int | None
Command : TypeAlias = Callable[..., CommandReturn]