import types
from typing import Union

HELP_HOOK = "help"
DEFAULT_COMMAND = "default"
RENDER_WIDTH = 100
PATH_SEPARATOR = "::"
UNION_ORIGINS = {Union, types.UnionType}  # typing.Union[...] and X | Y
SEQUENCE_TYPES = (list, tuple, set, frozenset)
ALIASES_KEY = "aliases"

