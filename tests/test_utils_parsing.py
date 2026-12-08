import pytest
import sys
sys.path.append('.')
from pydantic import BaseModel
from typing import Set, Optional, List, Type, Any, Dict, Literal, Tuple
from pycli.field import Field, FieldInfo
from pycli.utils.parsing import (
    argname_from_fieldname,
    field_flags,
    is_negatable,
    all_flags,
    create_argparser_from_model,
    SUPPRESS,
    BooleanOptionalAction,
    parse_known_args
)

class Test_basic_utils:

    @pytest.mark.parametrize(
        argnames=['input', 'expected'],
        argvalues=[
            ("input_filename", "--input-filename"),
            ("config", "--config")
        ]
    )
    def test_argname_from_fieldname(self, input : str, expected : str) -> None:
        assert argname_from_fieldname(input) == expected

    @pytest.mark.parametrize(
        argnames=['name', 'info', 'expected'],
        argvalues=[
            (
                "config",
                Field(),
                ['--config']
            ),
            (
                "help",
                Field(aliases=["-h"]),
                ('--help', '-h')
            )
        ]
    )
    def test_field_flags(self, name : str, info : FieldInfo, expected : List[str]) -> None:
        assert field_flags(name, info) == expected

    @pytest.mark.parametrize(
        argnames=['annotation', 'expected'],
        argvalues=[
            (
                FieldInfo(annotation=str),
                False
            ),
            *[
                (
                    FieldInfo(annotation=bool, default=default),
                    default is not False
                )
                for default in [True, False] # default can't be ... when type is bool / Optional[bool]
            ],
            *[
                (
                    FieldInfo(annotation=Optional[bool], default=default),
                    default is not False
                )
                for default in [True, False, None]
            ],
        ]
    )
    def test_is_negatable(self, annotation : FieldInfo, expected : List[str]) -> None:
        assert is_negatable(annotation) == expected

    @pytest.mark.parametrize(
        argnames=['name', 'info', 'expected'],
        argvalues=[
            (
                "config",
                Field(annotation=str),
                { '--config' }
            ),
            (
                "help",
                Field(annotation=bool, default=False, aliases=["-h"]),
                { '--help', '-h' }
            ),
            (
                "help",
                Field(annotation=bool, default=True, aliases=["-h"]),
                { '--help', '-h', "--no-help" }
            ),
            (
                "help",
                Field(annotation=Optional[bool], default=False, aliases=["-h"]),
                { '--help', '-h' }
            ),
            (
                "help",
                Field(annotation=Optional[bool], default=True, aliases=["-h"]),
                { '--help', '-h', '--no-help' }
            ),
            (
                "help",
                Field(annotation=Optional[bool], default=None),
                { '--help', '--no-help' }
            )
        ]
    )
    def test_field_flags(self, name : str, info : FieldInfo, expected : Set[str]) -> None:
        assert all_flags(name, info) == expected

class Config(BaseModel):
    input_filename : str
    algs : List[Literal['zip', 'gzip']]
    fast : bool = Field(default=True, aliases=['-f'])

class MockArgparser:

    def __init__(self):
        self.data = []

    def add_argument(self, *names : str, **kwargs : Any) -> None:
        self.data.append({ "names" : names, **kwargs })

class Test_create_argparser_from_model:

    @pytest.mark.parametrize(
        argnames=['model', 'expected'],
        argvalues=[
            (
                Config,
                [
                    {
                        "names" : ("--input-filename",),
                        "default" : SUPPRESS,
                        "dest" : "input_filename"
                    },
                    {
                        "names" : ("--algs",),
                        "nargs" : "*",
                        "default" : SUPPRESS,
                        "dest" : "algs"
                    },
                    {
                        "names" : ("--fast", "-f"),
                        "action" : BooleanOptionalAction,
                        "default" : SUPPRESS,
                        "dest" : "fast"
                    },
                ]
            )
        ]
    )
    def test(self, model : Type[BaseModel], expected : Tuple[Dict[str, Any]]) -> None:
        parser = MockArgparser()
        parser : MockArgparser = create_argparser_from_model(model=model, parser=parser)
        assert parser.data == expected


class Config0(BaseModel):
    arg0 : int
    arg1 : bool

class Config1(BaseModel):
    arg0 : int
    arg1 : bool = True

class Config2(BaseModel):
    arg0 : int
    arg1 : Optional[bool]
    arg2 : List[str] = Field(default_factory=list)

class Test_parse_args:

    @pytest.mark.parametrize(
        argnames=['cfg', 'argv', 'expected', 'remaining'],
        argvalues=[
            (
                Config0,
                ['--arg0', '5', '--arg1'],
                { "arg0" : '5', "arg1" : True },
                []
            ),
            (
                Config0,
                ['--arg0', '5'],
                { "arg0" : '5' },
                []
            ),
            (
                Config1,
                ['--arg0', '5'],
                { "arg0" : '5' },
                []
            ),
            (
                Config1,
                ['--arg0', '5', '--no-arg1'],
                { "arg0" : '5', "arg1" : False },
                []
            ),
            (
                Config2,
                ['--arg0', '5'],
                { "arg0" : '5' },
                []
            ),
            (
                Config2,
                ['--arg0', '5', '--no-arg1', '--arg2', 'a', 'b'],
                { "arg0" : '5', "arg1" : False, "arg2" : ['a', 'b'] },
                []
            ),
            (
                Config2,
                ['--arg0', '5', '--arg1', '--arg2', 'a', 'b', '--arg3', '3.5'],
                { "arg0" : '5', "arg1" : True, "arg2" : ['a', 'b'] },
                ['--arg3', '3.5']
            )
        ]
    )
    def test(self, cfg : Type[BaseModel], argv : List[str], expected : Dict, remaining : List[str]):

        output, unk = parse_known_args(
            models=[cfg],
            argv=argv
        )

        assert unk == remaining
        assert output == expected