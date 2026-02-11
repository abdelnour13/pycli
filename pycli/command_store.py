import inspect
from typing import Optional, Dict, List, Callable, Type
from pydantic import BaseModel
from pycli.command import CommandInfo, Example, Model
from pycli.helper_types import Command
from pycli.utils import create_model_from_func, update_model
from dataclasses import dataclass

class CommandStore:

    def __init__(self) -> None:
        self._cmds : Dict[str, CommandInfo] = dict()

    def create_cmd(self,
        cmd : Command, 
        name : str,
        description : Optional[str] = None,
        examples : Optional[List[Example]] = None,
        model : Optional[Model] = None,
        add_help : bool = True,
        add_save_to : bool = True,
        add_from_conf : bool = True,
        strict : bool = True
    ) -> CommandInfo:
        
        is_class = inspect.isclass(cmd)
                
        ### Create Model

        if model is None:

            spread = True

            pydantic_model = create_model_from_func(
                f'{name.capitalize()}Config', 
                cmd.__init__ if is_class else cmd, 
                add_help=add_help,
                add_save_to=add_save_to,
                add_from_conf=add_from_conf
            )

        else:

            spread = model.spread

            pydantic_model = update_model(
                model.pydantic_model,
                add_help=add_help,
                add_save_to=add_save_to,
                add_from_conf=add_from_conf
            )

        examples = examples or []

        ### Validate All Examples
        for example in examples:
            pydantic_model(**example.args)

        if is_class:

            cls = cmd

            def __new_cmd__(*args, **kwargs) -> None:
                cls(*args, **kwargs)()

            cmd = __new_cmd__
        
        return CommandInfo(
            name=name,
            cmd=cmd,
            model=Model(pydantic_model, spread=spread),
            description=description,
            examples=examples,
            strict=strict,
            has_help=add_help,
            has_save_to=add_save_to,
            has_from_conf=add_from_conf
        )

    def add_command(self,
        cmd : Command, 
        name : Optional[str] = None,
        description : Optional[str] = None,
        examples : Optional[List[Example]] = None,
        model : Optional[Model] = None,
        add_help : bool = True,
        add_save_to : bool = True,
        add_from_conf : bool = True,
        strict : bool = True,
    ) -> None:
        
        name = name if name is not None else cmd.__name__
        
        if name in self._cmds:
            raise ValueError(f"Command {name} already exists.")

        self._cmds[name] = self.create_cmd(
            cmd, 
            name, 
            description, 
            examples, 
            model,
            add_help, 
            add_save_to, 
            add_from_conf, 
            strict
        )

    def register_command(self, 
        name : Optional[str] = None,
        description : Optional[str] = None,
        examples : Optional[List[Example]] = None,
        model : Optional[Model] = None,
        add_help : bool = True,
        add_save_to : bool = True,
        add_from_conf : bool = True,
        strict : bool = True,
    ) -> Callable[[Command], Command]:
        
        def __wrap__(cmd : Command) -> Command:

            self.add_command(
                cmd, 
                name, 
                description, 
                examples, 
                model,
                add_help, 
                add_save_to, 
                add_from_conf,
                strict
            )

            return cmd
        
        return __wrap__
    
    def commands(self) -> Dict[str, CommandInfo]:
        return self._cmds.copy()
    
    def get_command(self, name : str) -> CommandInfo:
        return self._cmds[name]
    

class Group(CommandStore):

    def __init__(self, 
        add_help : Optional[bool] = None, 
        strict : Optional[bool] = None
    ) -> None:
        super().__init__()
        self.add_help = add_help
        self.strict = strict

    def create_cmd(self, 
        cmd : Command, 
        name : str , 
        description : Optional[str] = None, 
        examples : Optional[List[Example]] = None, 
        model : Optional[Model] = None,
        add_help : bool = True, 
        add_save_to : bool = True,
        add_from_conf : bool = True,
        strict : bool = True
    ) -> CommandInfo:
        
        add_help = add_help if self.add_help is None else self.add_help
        strict = strict if self.strict is None else self.strict

        return super().create_cmd(
            cmd, 
            name, 
            description, 
            examples, 
            model,
            add_help, 
            add_save_to, 
            add_from_conf, 
            strict
        )