import re
import inspect
from typing import List, Dict, Any, TypeVar, Callable, Type, Optional, get_args, get_origin, Union, Tuple, Annotated
from pydantic import BaseModel, create_model, Field
from argparse import ArgumentParser, SUPPRESS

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
    
def get_annotation_representation(type_ : Type) -> str:

    if get_origin(type_) == Annotated:
        type_ = get_args(type_)[0]
    
    return str(type_) \
        .strip('<>') \
        .replace('class', '') \
        .strip("' ") \
        .split('.')[-1]

def argname_from_fieldname(field_name : str, prefix : Optional[str] = None) -> str:
    
    field_name = re.sub("_","-", field_name)

    ### Assume prefix have "--"
    ### This is to handle nested flags
    if prefix:
        return '.'.join([prefix, field_name])
    
    return f"--{field_name}"

def create_argparser_from_model(
    cls : Type[BaseModel], 
    parser : Optional[ArgumentParser] = None,
    prefix : Optional[str] = None
) -> ArgumentParser:

    if parser is None:
        parser = ArgumentParser(add_help=False)

    for field_name, field_info in cls.model_fields.items():

        field_name = argname_from_fieldname(field_name, prefix)

        type_ = get_original_type_from_annotation(field_info.annotation)

        if issubclass(
            type_,
            BaseModel
        ):
            create_argparser_from_model(
                type_,
                parser,
                prefix=field_name
            )
        else:

            if type_ in (tuple, list):
                parser.add_argument(field_name, default=SUPPRESS, nargs="*")
            elif type_ == bool:
                parser.add_argument(field_name, action='store_true')
            else:
                parser.add_argument(field_name, default=SUPPRESS)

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
    add_help : bool = False
) -> Type[BaseModel]:
    
    fields = {}

    for arg_name, arg_info in inspect.signature(func).parameters.items():

        if arg_name in ['self', 'return']:
            continue

        if add_help and arg_name == 'help':
            raise ValueError(f"can't have a custom flag 'help' when add_help is True.")

        if arg_info.annotation is inspect._empty:
            raise ValueError(f"No annotation is specified for parameter {arg_name}.")
        
        if arg_info.default is inspect._empty:
            fields[arg_name] = (arg_info.annotation,...)
            continue

        fields[arg_name] = (arg_info.annotation, arg_info.default)

    if add_help:
        fields['help'] = (bool, Field(default=False, description="Displays help for the command."))

    return create_model(name, **fields)

def usage_from_model(
    model : Type[BaseModel], 
    cmd_name : str,
    prog : Optional[str],
    prefix : Optional[str] = None,
    repr : Optional[List[str]] = None
) -> List[str]:

    if repr is None:
        repr = [f"python3 {prog}", cmd_name]

    for field_name, field_info in model.model_fields.items():

        field_name = argname_from_fieldname(field_name, prefix)

        type_ = get_original_type_from_annotation(field_info.annotation)

        if issubclass(
            type_,
            BaseModel
        ):
            usage_from_model(
                model=type_,
                cmd_name=cmd_name,
                prog=prog,
                prefix=field_name,
                repr=repr
            )
        elif type_ == bool:
            repr.append(f'[{field_name}]')
        else:

            arg_repr = ' '.join([field_name, field_name.strip('-').upper()])

            if field_info.is_required():
                repr.append(arg_repr)
            else:
                repr.append(f'[{arg_repr}]')


    return repr