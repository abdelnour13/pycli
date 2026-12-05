from argparse import SUPPRESS, ArgumentParser, BooleanOptionalAction
from collections.abc import Sequence
from typing import Any
from pydantic import BaseModel
from pydantic.fields import FieldInfo
from cli.field import ALIASES_KEY
from cli.utils.models import unwrap_annotation
from cli.constants import SEQUENCE_TYPES

def argname_from_fieldname(field_name: str) -> str:
    return "--" + field_name.replace("_", "-")


def field_flags(field_name: str, field_info: FieldInfo) -> list[str]:
    """All command-line flags for a field: --field-name plus any aliases (e.g. -h).

    Used by both the parser and the help output, so they can't disagree.
    """
    flags = [argname_from_fieldname(field_name)]

    extra = field_info.json_schema_extra

    if isinstance(extra, dict):  # can also be None or a callable

        aliases = extra.get(ALIASES_KEY) or []
        
        if isinstance(aliases, SEQUENCE_TYPES):
            flags.extend(str(alias) for alias in aliases)

    return flags


def all_flags(field_name: str, field_info: FieldInfo) -> set[str]:
    """Every flag a field claims on the command line, including --no-<name>."""
    flags = set(field_flags(field_name, field_info))

    if is_negatable(field_info):
        flags.add("--no-" + argname_from_fieldname(field_name)[2:])
        
    return flags


def is_negatable(field_info: FieldInfo) -> bool:
    """Bool fields get a --no-<name> flag unless they default to False.

    `verbose: bool = True` -> --verbose / --no-verbose
    `dry_run: bool = False` -> --dry-run only
    Required and `bool | None` fields get both.
    """
    return unwrap_annotation(field_info.annotation) is bool and field_info.default is not False


def create_argparser_from_model(
    model: type[BaseModel],
    parser: ArgumentParser | None = None,
) -> ArgumentParser:
    
    if parser is None:
        parser = ArgumentParser(add_help=False, allow_abbrev=False)

    for field_name, field_info in model.model_fields.items():
        
        flags = field_flags(field_name, field_info)
        base_type = unwrap_annotation(field_info.annotation)

        if base_type is bool:
            action = BooleanOptionalAction if is_negatable(field_info) else "store_true"
            parser.add_argument(*flags, action=action, default=SUPPRESS, dest=field_name)
        elif base_type in SEQUENCE_TYPES:
            parser.add_argument(*flags, nargs="*", default=SUPPRESS, dest=field_name)
        else:
            parser.add_argument(*flags, default=SUPPRESS, dest=field_name)

    return parser


def parse_known_args(
    models: Sequence[type[BaseModel]], 
    argv: Sequence[str]
) -> tuple[dict[str, Any], list[str]]:
    """Parse argv against the fields of one or more models.

    Returns the values that were given (keyed by field name) and the arguments nobody claimed.
    """
    parser = ArgumentParser(add_help=False, allow_abbrev=False)

    for model in models:
        create_argparser_from_model(model, parser)

    namespace, unknown = parser.parse_known_args(list(argv))
    return dict(vars(namespace)), unknown