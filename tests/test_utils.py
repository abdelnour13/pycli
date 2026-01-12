import pytest
import sys
sys.path.append('.')
from typing import Annotated, Optional, Union
from pydantic import AfterValidator, ValidationError, BaseModel
from typing import Callable, Any, Dict, List, Type
from pycli.utils import (
    create_model_from_func,
    args2dict,
    get_original_type_from_annotation,
    get_annotation_representation,
    argname_from_fieldname,
    unflatten_dict,
    usage_from_model,
    flatten_dict
)

########################## TestAnntationTools ##########################

class TestAnnotationUtils:

    @pytest.mark.parametrize(
        argnames="annotation, expected",
        argvalues=[
            (str, str),
            (bool, bool),
            (Optional[int], int),
            (List[int], list),
            (Union[str, None], str),
            (Annotated[float, ()], float),
            (Annotated[Optional[float], ()], float),
            (Optional[Annotated[float, ()]], float),
        ]
    )
    def test_get_original_type_from_annotation(self, annotation: Type, expected: Type) -> None:
        result = get_original_type_from_annotation(annotation)
        assert result == expected, f"Found type {result} when {expected} is expected."

    @pytest.mark.parametrize(
        argnames="annotation, expected",
        argvalues=[
            (str, 'str'),
            (Optional[str], 'Optional[str]'),
            (List[int], 'List[int]'),
            (Annotated[str, ()], 'str'),
            (Annotated[Optional[int], ()], 'Optional[int]'), 
            (Union[int, None], 'Optional[int]'),    
            (List[Annotated[int, ()]], 'List[int]'),
        ]
    )
    def test_get_annotation_representation(self, annotation: Type, expected: str) -> None:
        result = get_annotation_representation(annotation)
        assert result == expected, f"Found annotation representation {result} when {expected} is expected."

############################## TestFlattenDict #############################

class TestFlattenDict:

    @pytest.mark.parametrize(
        "input, expected",
        [
            (
                {},
                {}
            ),
            (
                {
                    "a" : "a",
                    "b" : "b"
                },
                {
                    "a" : "a",
                    "b" : "b"
                }
            ),
            (
                {
                    "a" : "a",
                    "b" : {
                        "c" : "c",
                        "d" : "d"
                    },
                    "e" : "e"
                },
                {
                    "a" : "a",
                    "b.c" : "c",
                    "b.d" : "d",
                    "e" : "e"
                }
            ),
            (
                {
                    "a" : "a",
                    "b" : {
                        "c" : "c",
                        "d" : "d",
                        "k" : {
                            "l" : "l",
                            "m" : "m"
                        }
                    },
                    "e" : "e"
                },
                {
                    "a" : "a",
                    "b.c" : "c",
                    "b.d" : "d",
                    "b.k.l" : "l",
                    "b.k.m" : "m",
                    "e" : "e"
                }
            )
        ]
    )
    def test_flatten_dict(self, input : Dict[str, Any], expected : Dict[str, Any]):
        r = flatten_dict(input_dict=input)
        assert r == expected, f"Expected flattened dictionary to be {expected}, found {r}."

########################## TestArgnameFromFieldName ###########################

class TestArgnameFromFieldName:

    @pytest.mark.parametrize(
        argnames="field_name, expected",
        argvalues=[
            ('name', '--name'),
            ('name_name', '--name-name'),
            ('prefix.name_name', '--prefix.name-name'),
            ('cfg.first_second', '--cfg.first-second'),  # extra coverage
            ('simple', '--simple'),                       # empty prefix
        ]
    )
    def test_argname_from_fieldname(self, field_name: str, expected: str):
        result = argname_from_fieldname(field_name)
        assert result == expected, f"Found argument name {result} when it should be {expected}"

########################### TestCreateModelFromFunc ###########################

def positive(x: float) -> float:
    if x > 0:
        return x
    raise ValueError(f"{x} is not a positive number.")

def func0(
    arg0: int,
    arg1: float = 1.0,
    arg2: Annotated[int, AfterValidator(positive)] = 5
) -> None:
    pass

class TestCreateModelFromFunc:

    @pytest.mark.parametrize(
        "f",
        [func0]
    )
    def test_fields_exist(self, f: Callable[..., Any]) -> None:
        model = create_model_from_func('Config', f)
        for i in range(3):
            assert f'arg{i}' in model.model_fields, f"Argument arg{i} is not a field of the generated model."

    @pytest.mark.parametrize(
        "f",
        [func0]
    )
    def test_annotations_correct(self, f: Callable[..., Any]) -> None:
        model = create_model_from_func('Config', f)
        assert model.model_fields['arg0'].annotation == int, f"arg0 annotation is {model.model_fields['arg0'].annotation} when {int} is expected"
        assert model.model_fields['arg1'].annotation == float, f"arg1 annotation is {model.model_fields['arg1'].annotation} when {float} is expected"
        assert model.model_fields['arg2'].annotation == int, f"arg2 annotation is {model.model_fields['arg2'].annotation} when {int} is expected"

    @pytest.mark.parametrize(
        "f",
        [func0]
    )
    def test_required(self, f: Callable[..., Any]) -> None:
        model = create_model_from_func('Config', f)
        assert model.model_fields['arg0'].is_required(), "arg0 is not a required field when it should be."
        assert not model.model_fields['arg1'].is_required(), "arg1 is a required field when it should not be."
        assert not model.model_fields['arg2'].is_required(), "arg2 is a required field when it should not be."

    @pytest.mark.parametrize(
        "f, data",
        [
            (func0, {"arg0": 5}),
            (func0, {"arg0": 5, "arg1": 5.0}),
            (func0, {"arg0": 5, "arg2": 6}),
        ]
    )
    def test_instance_generated(self, f: Callable[..., Any], data: Dict[str, Any]) -> None:
        model = create_model_from_func('Config', f)
        try:
            model(**data)
        except ValidationError as e:
            pytest.fail(reason=f"A ValidationError was raised when creating an instance: {e}")
            raise e

    @pytest.mark.parametrize(
        "f, data",
        [
            (func0, {"arg1": 5.0, "arg2": 6}),  # Missing required arg0
            (func0, {"arg0": 5, "arg2": "hello"}),  # Wrong type for arg2
            (func0, {"arg0": 5, "arg2": -2}),  # Custom validator fails
        ]
    )
    def test_fails_instantiation_fails(self, f: Callable[..., Any], data: Dict[str, Any]) -> None:
        model = create_model_from_func('Config', f)
        with pytest.raises(ValidationError):
            model(**data)

    @pytest.mark.parametrize(
        "f",
        [func0]
    )
    def test_add_help_field(self, f: Callable[..., Any]) -> None:
        # Check that help field is added
        model = create_model_from_func('Config', f, add_help=True)
        assert 'help' in model.model_fields, "'help' field not added when add_help=True"
        assert model.model_fields['help'].annotation == bool, "'help' field type is not bool"
        # Check default value of help
        instance = model(arg0=1, arg2=3)
        assert instance.help is False, "'help' default value should be False"

    @pytest.mark.parametrize(
        "f",
        [func0]
    )
    def test_add_save_to_field(self, f: Callable[..., Any]) -> None:
        # Check that save_to field is added
        model = create_model_from_func('Config', f, add_save_to=True)
        assert 'save_to' in model.model_fields, "'save_to' field not added when add_save_to=True"
        assert model.model_fields['save_to'].annotation == Optional[str], "'save_to' field type is not Optional[str]"
        # Check default value of save_to
        instance = model(arg0=1, arg2=3)
        assert instance.save_to is None, "'save_to' default value should be False"


######################### TestUnfluttenDict #########################

class TestUnflattenDict:

    @pytest.mark.parametrize(
        argnames="dict_, expected",
        argvalues=[
            # simple flat dict
            (
                {"name1": "value1", "name2": "value2"},
                {"name1": "value1", "name2": "value2"}
            ),
            # nested dicts with multiple levels
            (
                {
                    "name1": "value1",
                    "name2": "value2",
                    "name3.name1": "value3",
                    "name3.name2": "value4",
                    "name3.name4.name5": "value5"
                },
                {
                    "name1": "value1",
                    "name2": "value2",
                    "name3": {
                        "name1": "value3",
                        "name2": "value4",
                        "name4": {
                            "name5": "value5"
                        }
                    }
                }
            ),
            # edge case: empty dict
            (
                {},
                {}
            ),
            # keys with multiple dots at the same level
            (
                {
                    "a.b.c": 1,
                    "a.b.d": 2,
                    "a.e": 3
                },
                {
                    "a": {
                        "b": {
                            "c": 1,
                            "d": 2
                        },
                        "e": 3
                    }
                }
            )
        ]
    )
    def test_unflatten_dict(self, dict_: Dict[str, Any], expected: Dict[str, Any]):
        result = unflatten_dict(dict_)
        assert result == expected, f"Unflattened dictionary {result} when {expected} is expected."

########################### TestParseArgs ###########################

class Config1(BaseModel):
    arg0: int = 5
    arg1: float
    arg2: bool

class Config2(Config1):
    arg3: List[int]

class Config3(BaseModel):
    arg3: str
    nested_nested: Config1

class TestArgs2Dict:

    @pytest.mark.parametrize(
        "cls, args, expected",
        [
            (
                Config1,
                ["--arg0", "5", "--arg1", "2.7"],
                {
                    "arg0": "5",
                    "arg1": "2.7",
                    "arg2": False
                }
            ),
            (
                Config1,
                ["--arg1", "1.5"],  
                {
                    "arg1": "1.5",
                    "arg2": False
                }
            )
        ]
    )
    def test_simple(self, cls: Type[BaseModel], args: List[str], expected: Dict[str, Any]):
        result = args2dict(cls, args)
        assert result == expected, f"Expected {expected} found: {result}"

    @pytest.mark.parametrize(
        "cls, args, expected",
        [
            (
                Config2,
                ["--arg0", "5", "--arg1", "2.7", "--arg2", "--arg3", "35", "40", "9"],
                {
                    "arg0": "5",
                    "arg1": "2.7",
                    "arg2": True,
                    "arg3": ["35", "40", "9"]
                }
            )
        ]
    )
    def test_arrays(self, cls: Type[BaseModel], args: List[str], expected: Dict[str, Any]):
        result = args2dict(cls, args)
        assert result == expected, f"Expected {expected} found: {result}"

    @pytest.mark.parametrize(
        "cls, args, expected",
        [
            (
                Config1,
                ["--arg0", "5", "--arg1", "2.7", "--arg4"],
                ["--arg4"]
            )
        ]
    )
    def test_unknown_args(self, cls: Type[BaseModel], args: List[str], expected: List[str]):
        returns = args2dict(cls, args, return_unknown_args=True)
        assert isinstance(returns, tuple), f"Unexpected return type: {type(returns)}"
        assert len(returns) == 2, f"Expected 2 returns but got {len(returns)}"
        _, unk_args = returns
        assert unk_args == expected, f"Unknown arguments: {unk_args} when expected: {expected}"

    @pytest.mark.parametrize(
        "cls, args, expected",
        [
            (
                Config3,
                ["--arg3", "hello", "--nested-nested.arg0", "1", "--nested-nested.arg1", "2.7"],
                {
                    "arg3": "hello",
                    "nested_nested.arg0": "1",
                    "nested_nested.arg1": "2.7",
                    "nested_nested.arg2": False
                }
            )
        ]
    )
    def test_nested(self, cls: Type[BaseModel], args: List[str], expected: Dict[str, Any]):
        result = args2dict(cls, args)
        assert result == expected, f"Expected {expected} found: {result}"   

    
########################### TestUsageFromModel ###########################

class ConfigEmpty(BaseModel):
    pass

class TestUsageFromModel:

    @pytest.mark.parametrize(
        "model, expected",
        [
            (
                Config1,
                ['python3 test.py', 'test', '[--arg0 ARG0]', '--arg1 ARG1', '[--arg2]']
            ),
            (
                Config2,
                ['python3 test.py', 'test', '[--arg0 ARG0]', '--arg1 ARG1', '[--arg2]', '--arg3 ARG3']
            ),
            (
                Config3,
                [
                    'python3 test.py', 'test', '--arg3 ARG3',
                    '[--nested-nested.arg0 NESTED-NESTED.ARG0]',
                    '--nested-nested.arg1 NESTED-NESTED.ARG1',
                    '[--nested-nested.arg2]'
                ]
            ),
            (
                ConfigEmpty,
                ['python3 test.py', 'test']
            )
        ]
    )
    def test_(self, model : Type[BaseModel], expected : List[str]):
        
        r = usage_from_model(
            model=model,
            cmd_name='test',
            prog='test.py',
            repr=None
        )

        assert r == expected, f"Found usage : {r} when expected {expected}."