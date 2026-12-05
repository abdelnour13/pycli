import pytest
import sys
sys.path.append('.')
from typing import Type, Optional, Union, Annotated, List, Callable, Set, Dict, Any
from pydantic import AfterValidator, Field, ValidationError
from cli.utils.models import (
    unwrap_annotation,
    callable_name,
    create_model_from_func
)

def example1():
    pass

class Example2:

    def __init__(self, name : str):
        self.name = name
        self.__qualname__ = name

    def __call__(self):
        pass

class Example3:
    pass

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
        result = unwrap_annotation(input)
        assert result == expected

    @pytest.mark.parametrize(
        argnames=["input", "expected"],
        argvalues=[
            (example1, 'example1'),
            (Example2("example2_instance"), 'example2_instance'),
            (Example3, 'Example3')
        ]
    )
    def test_callable_name(self, input : Callable, expected : str) -> None:
        result = callable_name(input)
        assert result == expected



def positive(x: float) -> float:
    if x > 0:
        return x
    raise ValueError(f"{x} is not a positive number.")

def func0(
    arg0: int,
    arg1: bool = True,
    arg2: Annotated[int, AfterValidator(positive)] = 5,
    arg3: int = Field(default=10),
    arg4: List[str] = Field()
) -> None:
    pass


class TestCreateModel:

    @pytest.mark.parametrize(
        argnames=["input", "expected"],
        argvalues=[
            (func0,  { "arg0", "arg1", "arg2", "arg3", "arg4" })
        ]
    )
    def test_fields(self, input : Callable, expected : Set[str]) -> None:
        py_model = create_model_from_func("test", input)
        field_names = set(py_model.model_fields.keys())
        assert field_names == expected

    @pytest.mark.parametrize(
        argnames=["input", "expected"],
        argvalues=[
            (
                func0,  
                { 
                    "arg0" : True,
                    'arg1' : False,
                    "arg2" : False,
                    "arg3" : False,
                    "arg4" : True
                }
            )
        ]
    )
    def test_required(self, input : Callable, expected : Dict[str, bool]) -> None:

        py_model = create_model_from_func("test", input)

        required = {
            field_name : field.is_required()
            for field_name, field in py_model.model_fields.items()
        }

        assert required == expected

    @pytest.mark.parametrize(
        argnames=["input", "expected"],
        argvalues=[
            (
                func0,  
                { 
                    "arg0" : int,
                    'arg1' : bool,
                    "arg2" : int,
                    "arg3" : int,
                    "arg4" : List[str]
                }
            )
        ]
    )
    def test_annotation(self, input : Callable, expected : Dict[str, Type]) -> None:
    
        py_model = create_model_from_func("test", input)

        required = {
            field_name : field.annotation
            for field_name, field in py_model.model_fields.items()
        }

        assert required == expected

    @pytest.mark.parametrize(
        argnames=["input", "data"],
        argvalues=[
            (
                func0,
                { "arg0" : 5, "arg4" : ['hello'] },
            ),
            (
                func0,
                { "arg0" : 5, "arg4" : ["hello"], "arg2" : 10 }
            )
        ]
    )
    def test_instance_generated(self, input : Callable, data : Dict[str, Any]) -> None:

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
                func0, 
                { "arg0" : 5 }
            ),  # Missing required arg0
            (
                func0, 
                { "arg0" : 5, "arg3": "hello", "arg4" : ['hello'] }
            ),  # Wrong type for arg2
            (
                func0, 
                 {"arg0" : 5, "arg2": -2, "arg4" : ['hello'] }
            ),  # Custom validator fails
        ]
    )
    def test_fails_instantiation_fails(self, input : Callable, data: Dict[str, Any]) -> None:

        model = create_model_from_func('test', input)

        with pytest.raises(ValidationError):
            model(**data)