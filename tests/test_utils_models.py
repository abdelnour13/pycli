import pytest
import sys
import inspect
sys.path.append('.')
from unittest.mock import patch
from typing import Type, Optional, Union, Annotated, List, Callable, Set, Dict, Any, TypedDict
from pydantic import AfterValidator, ValidationError
from pydantic_core import PydanticUndefined
from pycli.field import Field, FieldInfo
from pycli.constants import ALIASES_KEY
from pycli.utils.models import (
    unwrap_annotation,
    callable_name,
    create_model_from_func,
    implicit_default
)

# --------------------------------------------- Callable examples

def case_1():
    pass

class case_2:

    def __init__(self, name : str):
        self.name = name
        self.__qualname__ = name

    def __call__(self):
        pass

case_3 = case_2(name='case_3')

class TestModelUtils:

    @pytest.mark.parametrize(
        argnames=["input", "expected"],
        argvalues=[
            (None, None),
            (str, str),
            (int, int),
            (bool, bool),
            (float, float),
            (Union[int], int),
            (List[int], list),
            (Union[int, str], Union[int, str]),
            (Annotated[int, ()], int),
            (Annotated[List[str], ()], list),
            (Annotated[Union[int], ()], int),
            (Union[Annotated[int, ()]], int),
            (Optional[int], int)
        ]
    )
    def test_unwrap_annotation(self, input : Type, expected : Type) -> None:
        """
        Test `unwrap_annotation` returns the correct type.
        """
        result = unwrap_annotation(input)
        assert result == expected

    @pytest.mark.parametrize(
        argnames=["func", "name"],
        argvalues=[
            (case_1, 'case_1'),
            (case_2, 'case_2'),
            (case_3, 'case_3')
        ]
    )
    def test_callable_name(self, func : Any, name : str) -> None:
        """
        Test `callable_name` returns the correct name.
        """
        result = callable_name(func)
        assert isinstance(result, str)
        assert result == name

    @pytest.mark.parametrize(
        argnames=['annotation', 'default', 'expected'],
        argvalues=[
            *
            [
                (
                    bool,
                    default,
                    default is True
                )
                for default in [inspect.Parameter.empty, True, False]
            ],
            *
            [
                (
                    bool,
                    default,
                    default.default is True
                )
                for default in [
                    Field(), 
                    Field(default=True), 
                    Field(default=False)
                ]
            ],
            *
            [
                (
                    Optional[bool],
                    default,
                    default if isinstance(default, bool) else None
                )
                for default in [inspect.Parameter.empty, True, False, None]
            ],
            *
            [
                (
                    Optional[bool],
                    default,
                    default.default if isinstance(default.default, bool) else None
                )
                for default in [
                    Field(), 
                    Field(default=None),
                    Field(default=True), 
                    Field(default=False)
                ]
            ],
        ]
    )
    def test_implicit_default(self, annotation : Any, default : Any, expected : Any) -> None:

        r = implicit_default(annotation, default) 

        if isinstance(r, FieldInfo):
            assert r.default == expected
            return

        assert r == expected


class PyModelFieldSpec(TypedDict):
    """
    Field specification that the tests care about.
    """
    annotation : Type
    default : Any
    required : bool
    aliases : List[str]


# --------------------------------------------- Commands examples
class CommandTestCase(TypedDict):
    func : Callable
    spec : Dict[str, PyModelFieldSpec]

def success_case0():

    def positive(x: float) -> float:

        if x > 0:
            return x
        
        raise ValueError(f"{x} is not a positive number.")

    def cmd0(
        arg0: int,
        arg1: bool,
        arg2: Annotated[int, AfterValidator(positive)] = 5,
        arg3: int = Field(default=10, aliases=["-a3"]),
        arg4: List[str] = Field(),
        arg5 : Optional[bool] = Field(),
    ) -> None:
        pass
        
    spec = {
        "arg0" : PyModelFieldSpec(annotation=int, default=PydanticUndefined, required=True, aliases=[]),
        "arg1" : PyModelFieldSpec(annotation=bool, default=False, required=False, aliases=[]),
        "arg2" : PyModelFieldSpec(annotation=int, default=5, required=False, aliases=[]),
        "arg3" : PyModelFieldSpec(annotation=int, default=10, required=False, aliases=["-a3"]),
        "arg4" : PyModelFieldSpec(annotation=List[str], default=PydanticUndefined, required=True, aliases=[]),
        "arg5" : PyModelFieldSpec(annotation=Optional[bool], default=None, required=False, aliases=[]),
    }

    return CommandTestCase(func=cmd0, spec=spec)

def success_case1():

    class cmd1_cls:

        def __call__(self,
            arg0: int,
            arg1: bool = True,
        ) -> None:
            pass

    cmd1 = cmd1_cls()

    spec = {
        "arg0" : PyModelFieldSpec(annotation=int, default=PydanticUndefined, required=True, aliases=[]),
        "arg1" : PyModelFieldSpec(annotation=bool, default=True, required=False, aliases=[]),
    }

    return CommandTestCase(func=cmd1, spec=spec)

def fail_case0(*args):
    ...

def fail_case1(**kwargs):
    ...  

def fail_case2(arg):
    ...

fail_case3 = str # classes are not accepted
fail_case4 = "hello" # only callables are accepted

class TestCreateModel:

    @pytest.mark.parametrize(
        argnames=["case"],
        argvalues=[
            (success_case0(),),
            (success_case1(),)
        ]
    )
    def test_generated_model(self, case : CommandTestCase) -> None:
        """
        Test if the generated model specification matched the expected specification and that
        `ensure_supported_callable` is called once with the correct argument.
        """

        with patch('pycli.utils.models.ensure_supported_callable') as mock_ensure_supported_callable:
            py_model = create_model_from_func("test", case['func'])
            mock_ensure_supported_callable.assert_called_once_with(obj=case['func'])

        spec = {
            field_name: PyModelFieldSpec(
                annotation=field_info.annotation,
                default=field_info.default,
                required=field_info.is_required(),
                aliases=field_info.json_schema_extra.get(ALIASES_KEY, []) if isinstance(field_info.json_schema_extra, dict) else []
            )
            for field_name, field_info in py_model.model_fields.items()
        }

        assert spec == case['spec']

    @pytest.mark.parametrize(
        argnames=['func'],
        argvalues=[
            (fail_case0,),
            (fail_case1,),
            (fail_case2,),
            (fail_case3,),
            (fail_case4,),
        ]
    )
    def test_fails_at_generating_model(self, func : Callable) -> None:
        """
        Test that the functions throws an error on an invalid callable
        """

        with pytest.raises(TypeError):
            create_model_from_func("test", func)
    
    @pytest.mark.parametrize(
        argnames=["input", "data"],
        argvalues=[
            (
                success_case0()['func'],
                { "arg0" : 5, "arg4" : ['hello'] },
            ),
            (
                success_case0()['func'],
                { "arg0" : 5, "arg4" : ["hello"], "arg2" : 10 }
            )
        ]
    )
    def test_instanctiation_suceed(self, input : Callable, data : Dict[str, Any]) -> None:
        """
        Test that the generated model can generate an instance from the data without throwing an error
        """

        model = create_model_from_func("test", input)

        try:
            model(**data)
        except ValidationError as e:
            pytest.fail(reason=f"A ValidationError was raised when creating an instance: {e}")
            raise e

    @pytest.mark.parametrize(
        argnames=['input', 'data'],
        argvalues=[
            (
                success_case0()["func"], 
                { "arg0" : 5 }
            ),  # Missing required arg0
            (
                success_case0()["func"], 
                { "arg0" : 5, "arg3": "hello", "arg4" : ['hello'] }
            ),  # Wrong type for arg2
            (
                success_case0()["func"], 
                {"arg0" : 5, "arg2": -2, "arg4" : ['hello'] }
            ),  # Custom validator fails
        ]
    )
    def test_instanctiation_fails(self, input : Callable, data: Dict[str, Any]) -> None:
        """
        Test that throws an error when attempting to generate instances with invalid data
        """

        model = create_model_from_func('test', input)

        with pytest.raises(ValidationError):
            model(**data)