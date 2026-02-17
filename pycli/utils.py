import re
import os
import sys
import inspect
from typing import List, Dict, Any, TypeVar, Callable, Type, Optional, get_args, get_origin, Union, Tuple, Annotated, Any, Generator
from pydantic import BaseModel, create_model
from pydantic.fields import FieldInfo
from argparse import ArgumentParser, SUPPRESS
from pycli.field import Field, _Unset, ALIASES_KEY
from pycli.io import supported_write_extensions, supported_read_extensions

T = TypeVar('T')

def get_original_type_from_annotation(type_ : Type) -> Type:

    ### Optional[type] / Union[type,None]
    if get_origin(type_) == Union:

        args = get_args(type_)

        if len(args) == 2 and args[1] == type(None):
            return get_original_type_from_annotation(args[0])
    
    ### Annotated[type_, somemetadata]
    elif get_origin(type_) == Annotated:
        return get_original_type_from_annotation(get_args(type_)[0])
    
    ### Regular types, use .mro()[0] to get directly the main type
    ### this also makes sure that List becomes list
    else:
        return type_.mro()[0]
    
def flatten_model_fields(
    type_ : Type[BaseModel], 
    out_ : Optional[Dict[str, FieldInfo]] = None,
    prefix : Optional[str] = None
) -> Dict[str, FieldInfo]:

    if out_ is None:
        out_ = dict()

    for field_name, field_info in type_.model_fields.items():

        og_type = get_original_type_from_annotation(field_info.annotation)

        if issubclass(og_type, BaseModel):

            if prefix is not None:
                prefix_ = '.'.join([prefix, field_name])
            else:
                prefix_ = field_name

            flatten_model_fields(og_type, out_, prefix_)

        else:

            if prefix is not None:
                field_name = '.'.join([prefix, field_name])

            out_[field_name] = field_info

    return out_

def flatten_dict(
    input_dict : Dict[str, Any], 
    out_ : Optional[Dict[str, Any]] = None,
    prefix : Optional[str] = None
) -> Dict[str, Any]:

    if out_ is None:
        out_ = dict()

    for field_name, field_value in input_dict.items():

        if isinstance(field_value, dict):

            if prefix is not None:
                prefix_ = '.'.join([prefix, field_name])
            else:
                prefix_ = field_name

            flatten_dict(field_value, out_, prefix_)

        else:

            if prefix is not None:
                field_name = '.'.join([prefix, field_name])

            out_[field_name] = field_value

    return out_

def get_model_representation(type_ : Type[BaseModel]) -> str:

    fields = [
        f'{field} : {get_annotation_representation(field_info.annotation)}'
        for field, field_info in type_.model_fields.items()
    ]

    return f'{type_.__name__} {{ {', '.join(fields)} }}'    
    
def get_annotation_representation(type_ : Type) -> str:

    if get_origin(type_) == Annotated:
        type_ = get_args(type_)[0]

    if inspect.isclass(type_) and issubclass(type_, BaseModel):
        return get_model_representation(type_)

    args = get_args(type_)

    og_type_repr = re.sub(r"\[.+\]", '',str(type_)) \
        .strip('<>') \
        .replace('class', '') \
        .strip("' ") \
        .split('.')[-1]
            
    if len(args) == 0:
        return og_type_repr
    
    if (
        get_origin(type_) == Union and
        len(args) == 2 and
        args[1] == type(None)
    ):
        args_repr = get_annotation_representation(args[0])
    else:
        args_repr = ', '.join([
            get_annotation_representation(arg) for arg in args
        ])

    return f'{og_type_repr}[{args_repr}]'

def argname_from_fieldname(field_name : str) -> str:
    return f"--{re.sub("_","-", field_name)}"

def create_argparser_from_model(
    cls : Type[BaseModel], 
    parser : Optional[ArgumentParser] = None,
) -> ArgumentParser:

    if parser is None:
        parser = ArgumentParser(add_help=False)

    for field_name, field_info in cls.model_fields.items():

        arg_name = argname_from_fieldname(field_name)
        type_ = get_original_type_from_annotation(field_info.annotation)

        arg_names = [arg_name]

        if (
            field_info.json_schema_extra is not None and 
            ALIASES_KEY in field_info.json_schema_extra and
            field_info.json_schema_extra[ALIASES_KEY] is not _Unset and 
            field_info.json_schema_extra[ALIASES_KEY] is not None
        ):
            arg_names.extend(field_info.json_schema_extra[ALIASES_KEY])

        if type_ in (tuple, list):
            parser.add_argument(*arg_names, default=SUPPRESS, nargs="*", dest=field_name)
        elif type_ == bool:
            parser.add_argument(*arg_names, action='store_true', dest=field_name)
        else:
            parser.add_argument(*arg_names, default=SUPPRESS, dest=field_name)

    return parser

def args2dict(
    cls : Type[BaseModel], 
    args : List[str],
    return_unknown_args : bool = False
) -> Dict[str, Any] | Tuple[Dict[str, Any], List[str]]:

    parser = create_argparser_from_model(cls, None)
    args, unk_args = parser.parse_known_args(args)
    args = dict(**vars(args))

    if return_unknown_args:
        return args, unk_args

    return args

def unflatten_dict(arg : Dict[str, Any]) -> Dict[str, Any]:

    unflattened = {}
    
    for key, value in arg.items():
        
        sub_keys = key.split('.')
        
        if len(sub_keys) == 1:
            unflattened[key] = value
            continue

        d = unflattened

        for sub_key in sub_keys[:-1]:
            
            if sub_key not in d:
                d[sub_key] = {}

            d = d[sub_key]

        d[sub_keys[-1]] = value

    return unflattened

def create_model_from_func(
    name : str,
    func : Callable[...,T],
    add_help : bool = False,
    add_save_to : bool = False,
    add_from_conf : bool = False
) -> Type[BaseModel]:
    
    fields = {}

    for arg_name, arg_info in inspect.signature(func).parameters.items():

        ### Ignore self & return
        if arg_name in ['self', 'return']:
            continue
        
        ### Check for special flags
        if add_help and arg_name == 'help':
            raise ValueError(f"can't have a custom flag 'help' when add_help is True.")

        if add_save_to and arg_name == 'save_to':
            raise ValueError(f"can't have a custom flag 'save_to' when add_save_to is True.")
        
        if add_from_conf and arg_name == 'from_conf':
            raise ValueError(f"can't have a custom flag 'from_conf' when add_from_conf is True.")

        ### Raise an error when no annotation
        if arg_info.annotation is inspect._empty:
            raise ValueError(f"No annotation is specified for parameter {arg_name}.")
        
        if arg_info.default is inspect._empty:
            fields[arg_name] = (arg_info.annotation,...)
            continue

        fields[arg_name] = (arg_info.annotation, arg_info.default)

    ### --help
    if add_help:
        fields['help'] = (bool, Field(default=False, description="Displays help for the command.", aliases=["-h"]))

    ### --save-to
    if add_save_to:

        fields['save_to'] = (
            Optional[str], 
            Field(
                default=None, 
                description="The path of the file to save the configuration to, created if it doesn't exist.",
                pattern=rf"(.+)\.({'|'.join(supported_write_extensions)})"
            ),
        )

    ### from-conf
    if add_from_conf:

        fields['from_conf'] = (
            Optional[str], 
            Field(
                default=None, 
                description="The path of the file load the configuration from.",
                pattern=rf"(.+)\.({'|'.join(supported_read_extensions)})"
            )
        )

    model = create_model(name, **fields)

    return model

def update_model(
    model : Type[BaseModel],
    add_help : bool = True,
    add_save_to : bool = True,
    add_from_conf : bool = True
) -> Type[BaseModel]:
    
    fields = {}
    
    ### --help
    if add_help:
        fields['help'] = (bool, Field(default=False, description="Displays help for the command.", aliases=["-h"]))

    ### --save-to
    if add_save_to:

        fields['save_to'] = (
            Optional[str], 
            Field(
                default=None, 
                description="The path of the file to save the configuration to, created if it doesn't exist.",
                pattern=rf"(.+)\.({'|'.join(supported_write_extensions)})"
            ),
        )

    ### from-conf
    if add_from_conf:

        fields['from_conf'] = (
            Optional[str], 
            Field(
                default=None, 
                description="The path of the file load the configuration from.",
                pattern=rf"(.+)\.({'|'.join(supported_read_extensions)})"
            )
        )

    model = create_model(model.__name__, **fields, __base__=model)

    return model

def usage_from_model(
    model : Type[BaseModel], 
    cmd_name : str,
    prog : Optional[str],
    repr : Optional[List[str]] = None
) -> List[str]:

    if repr is None:
        repr = [f"python3 {prog}", cmd_name]

    for field_name, field_info in model.model_fields.items():

        field_name = argname_from_fieldname(field_name)

        type_ = get_original_type_from_annotation(field_info.annotation)

        if type_ == bool:
            repr.append(f'[{field_name}]')
        else:

            arg_repr = ' '.join([field_name, field_name.strip('-').upper()])

            if field_info.is_required():
                repr.append(arg_repr)
            else:
                repr.append(f'[{arg_repr}]')


    return repr

def chunkify_string(arg : str, chunk_size : int) -> Generator[Any, None, None]:

    chunk = []
    chunk_len = 0

    for value in arg.split(sep=' '):

        chunk.append(value)
        chunk_len += len(value)

        if chunk_len >= chunk_size:
            yield ' '.join(chunk)
            chunk.clear()
            chunk_len = 0

    if chunk_len > 0:
        yield ' '.join(chunk)

def prog() -> str:
    return os.path.basename(sys.argv[0])