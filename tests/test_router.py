import pytest
import sys
sys.path.append('.')
from itertools import product
from pytest_mock import MockFixture
from pydantic_core import PydanticUndefined
from typing import Optional
from cli.core.cli import Cli
from cli.core.router import Router
from cli.core.command import CommandInfo, Command, Model, Example
from cli.core.hooks import CallNext, Request, help_hook, GlobalHook, HookFunc
from cli.core.runner import EXIT_OK, EXIT_USAGE_ERROR
from cli.utils.models import create_model_from_func
from cli.utils.parsing import field_flags, argname_from_fieldname
from cli.field import Field
from pydantic import BaseModel
from unittest.mock import MagicMock, create_autospec, patch, call

class Test_add_command:

    def test_create_command_basic(self) -> None:
        """
        creates a command and checks that `create_model_from_func` is called exactly once with
        the correct argument and that its return value is used in the cmd_info.model.
        """

        router = Router('test')

        def cmd(arg0 : int):
            pass

        name = 'cmd'
        desc = "command description"

        with patch('cli.core.router.create_model_from_func') as create_model_from_func_mock:

            cmd_info = router.create_command(
                cmd=cmd, 
                name=name, 
                model=None,
                description=desc
            )

            create_model_from_func_mock.assert_called_once_with(f"{name.capitalize()}Config", cmd)
            assert create_model_from_func_mock.return_value is cmd_info.model.pydantic_model
            assert cmd_info.name == name
            assert cmd_info.description == desc
            assert len(cmd_info.disabled_hooks) == 0
            assert cmd_info.strict

    def test_create_command_model(self) -> None:
        """
        Tests if `create_model_from_func` is not called when the model passes its own model.
        """

        router = Router('test')

        class Config:
            arg0 : int
        
        def cmd(arg0 : int):
            pass

        name = 'cmd'
        model = Model(pydantic_model=Config, spread=False)

        with patch('cli.core.router.create_model_from_func') as create_model_from_func_mock:

            cmd_info = router.create_command(
                cmd=cmd, 
                name=name, 
                model=model,
            )

            create_model_from_func_mock.assert_not_called()

            assert cmd_info.pydantic_model is Config
            assert cmd_info.model.spread is model.spread

    def test_create_command_examples_validated(self) -> None:
        """
        Tests if the examples are validated.
        """

        router = Router('test')
        
        class Config(BaseModel):
            arg0 : int
            arg1 : float = 0.0

        Config.model_validate = MagicMock(wraps=Config.model_validate)
        
        def cmd(arg0 : int, arg1 : float = 0.0):
            pass

        name = 'cmd'
        model = Model(pydantic_model=Config, spread=False)

        examples = [
            Example(args={ "arg0" : 5 }, description="any-description"),
            Example(args={ "arg0" : 6, "arg1" : 5.0 }, description="any-description"),
        ]

        with patch('cli.core.router.create_model_from_func') as create_model_from_func_mock:

            _ = router.create_command(
                cmd=cmd, 
                name=name, 
                model=model,
                examples=examples
            )

            create_model_from_func_mock.assert_not_called()

        Config.model_validate.assert_has_calls([
            call(e.args) 
            for e in examples
        ], any_order=False)

    def test_add_command(self, mocker : MockFixture) -> None:
        """
        Test add_command base case
        """

        router = Router('test')
        create_command_spy = mocker.spy(router, 'create_command')
        _check_command_hooks_spy =  mocker.spy(router, '_check_command_hooks')
        
        def cmd(arg0 : int):
            pass

        name = 'cmd'

        with patch('cli.core.router._check_name') as _check_name_mock:

            router.add_command(
                cmd=cmd, 
                name=name, 
                model=None,
            )

            _check_name_mock.assert_called_once()
            _check_command_hooks_spy.assert_called_once()

        assert len(router.commands()) == 1
        assert name in router.commands()

        create_command_spy.assert_called_once_with(
            cmd=cmd,
            name=name,
            description=None,
            model=None,
            examples=None,
            disable_hooks=(), 
            strict=True
        )

        assert create_command_spy.spy_return is router.get_command(name=name)

    def test_add_command_conflict_on_command_name(self) -> None:

        router = Router('test')

        def cmd0(arg0 : int):
            pass

        def cmd1(arg0 : int, arg1 : bool):
            pass

        router.add_command(cmd=cmd0, name='cmd0')

        with pytest.raises(ValueError):
            router.add_command(cmd=cmd1, name='cmd0')

class Test_resolve_command:

    def test_shallow(self) -> None:

        def command_example_1(arg0 : int):
            pass

        def command_example_2(arg0 : int):
            pass
        
        router = Router('test')

        router.add_command(command_example_1, name='cmd1')
        router.add_command(command_example_2, name='cmd2')

        owner, cmd, args = router.resolve_command(argv=["--arg0"])
        assert cmd is router._default_cmd

        owner, cmd, args = router.resolve_command(argv=["cmd1", "--arg0"])
        assert cmd.name == "cmd1"

        owner, cmd, args = router.resolve_command(argv=["cmd2", "--arg0"])
        assert cmd.name == "cmd2"

        assert router.resolve_command(argv=["cmd3", "--arg0"]) is None

    def test_deep(self) -> None:

        def command_example_1(arg0 : int):
            pass

        def command_example_2(arg0 : int):
            pass
    
        router1 = Router('l1')
        router2 = Router('l2')

        router2.add_command(command_example_1, name='cmd1')
        router2.add_command(command_example_2, name='cmd2')

        router1.include_router(router2)

        owner, cmd, args = router1.resolve_command(argv=["--arg0"])
        assert owner is router1
        assert cmd is router1._default_cmd

        owner, cmd, args = router1.resolve_command(argv=["l2", "cmd1", "--arg0"])
        assert owner is router2
        assert cmd.name == "cmd1"

        owner, cmd, args = router1.resolve_command(argv=["l2", "cmd2", "--arg0"])
        assert owner is router2
        assert cmd.name == "cmd2"

        assert router1.resolve_command(argv=["cmd2", "--arg0"]) is None

    def test_command_runs(self) -> None:

        cli = Cli(name='test')

        router = Router(name='l1')

        def command_example_1(arg0 : int, arg1 : bool = True):
            pass

        def command_example_2(arg0 : int, arg1 : Optional[bool]):
            pass

        command_example_1_mock : MagicMock = create_autospec(command_example_1, side_effect=command_example_1)
        command_example_2_mock : MagicMock = create_autospec(command_example_2, side_effect=command_example_2)

        cli.add_command(command_example_1_mock, 'cmd1')
        router.add_command(command_example_2_mock, 'cmd2')

        cli.include_router(router)

        assert cli.run(name='cmd1', argv=['--arg0', '5', '--no-arg1']) == EXIT_OK
        assert cli.run(name='l1::cmd2', argv=['--arg0', '7']) == EXIT_OK

        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)
        command_example_2_mock.assert_called_once_with(arg0=7, arg1=None)

    def test_command_runs_validation_error(self) -> None:
    
        cli = Cli(name='test')

        ### Register command
        def command_example_1(arg0 : int, arg1 : bool = True):
            pass

        cmd_name = 'cmd1'
        command_example_1_mock : MagicMock = create_autospec(command_example_1, side_effect=command_example_1)
        cli.add_command(command_example_1_mock, cmd_name)

        ### Mock model_validate
        cmd_info = cli.get_command(cmd_name)
        cmd_info.model.pydantic_model.model_validate = MagicMock(wraps=cmd_info.model.pydantic_model.model_validate)

        ### Assertions
        assert cli.run(name='cmd1', argv=['--arg0', 'hello', '--no-arg1']) == EXIT_USAGE_ERROR
        cmd_info.model.pydantic_model.model_validate.assert_called_once_with({ 'arg0' : 'hello', 'arg1' : False })
        command_example_1_mock.assert_not_called()
        

class Test_add_hook:

    def test_create_hook_basic(self) -> None:

        router = Router(name='test')

        def hook(req : Request, call_next : CallNext) -> int:
            return call_next(req)

        name = "test"
        description = "A test hook"

        hook_info = router.create_hook(
            func=hook,
            name=name,
            annotation=bool,
            aliases=['-t'],
            description=description
        )

        assert hook_info.func is hook
        assert hook_info.name == name
        assert hook_info.annotation is bool
        assert field_flags(hook_info.name, hook_info.field) == [argname_from_fieldname(hook_info.name), '-t']
        assert hook_info.field.default is False
        assert hook_info.field.description == description

    def test_add_hook_basic(self, mocker : MockFixture) -> None:

        router = Router(name='test')

        def hook(req : Request, call_next : CallNext) -> int:
            return call_next(req)
        
        name = "test"
        description = "A test hook"

        create_hook_spy = mocker.spy(router, "create_hook")

        router.add_hook(
            func=hook,
            name=name,
            annotation=bool,
            aliases=['-t'],
            description=description
        )

        assert name in router._hooks
        assert len(router._hooks) == 2

        create_hook_spy.assert_called_once_with(
            func=hook,
            name=name,
            annotation=bool,
            default=PydanticUndefined,
            include=None,
            aliases=['-t'],
            description=description,
        )

        assert create_hook_spy.spy_return is router.get_hook(name=name)

    def test_add_hook_conflict_on_shared_flag_with_other_hook(self) -> None:

        router = Router(name='test')
        
        def hook0(req : Request, call_next : CallNext) -> int:
            return call_next(req)

        def hook1(req : Request, call_next : CallNext) -> int:
            return call_next(req)

        router.add_hook(func=hook0, name='test', aliases=['-t'])

        with pytest.raises(ValueError):
            router.add_hook(func=hook1, name='test')
        
        with pytest.raises(ValueError):
            router.add_hook(func=hook1, name='different', aliases=['-t'])

    def test_add_hook_conflict_on_shared_flag_with_command(self) -> None:

        router = Router(name='test')
                
        def hook(req : Request, call_next : CallNext) -> int:
            return call_next(req)

        def cmd(test : int) -> None:
            pass
        
        # 1-
        router.add_hook(func=hook, name='test', aliases=['-t'])

        with pytest.raises(ValueError):
            router.add_command(cmd=cmd, name='anyname')

        router.clear()
        assert len(router.commands()) == 0
        assert len(router.all_hooks()) == 0

        # 2-
        def cmd(different : int = Field(aliases=['-t'])) -> None:
            pass

        router.add_hook(func=hook, name='test', aliases=['-t'])
        
        with pytest.raises(ValueError):
            router.add_command(cmd=cmd, name='anyname')

    def test_add_command_conflict_on_shared_flag_with_hook(self) -> None:

        router = Router(name='test')

        def hook(req : Request, call_next : CallNext) -> int:
            return call_next(req)

        def cmd(test : int) -> None:
            pass
        
        # 1-
        router.add_command(cmd=cmd, name='anyname')

        with pytest.raises(ValueError):
            router.add_hook(func=hook, name='test', aliases=['-t'])

        router.clear()

        # 2-
        def cmd(different : int = Field(aliases=['-t'])) -> None:
            pass

        router.add_command(cmd=cmd, name='anyname')
        
        with pytest.raises(ValueError):
            router.add_hook(func=hook, name='test', aliases=['-t'])

    @pytest.mark.parametrize(
        argnames=['pos', 'include', 'raises'],
        argvalues=[
            (pos, include, include == 'none')
            for pos, include in product(
                [0, 1, 2],
                ['none', 'router', 'hook', 'command']
            )
        ]
    )
    def test_add_hook_conflict_on_shared_flag_with_command_deep(self, 
        pos : int,
        include : str,
        raises : bool
    ) -> None:

        hook_name = 'test'
        cmd_name = 'anyname'
    
        router1 = Router(name='l1')
        router2 = Router(name='l2', disable_hooks=[] if include != 'router' else [hook_name])
        raised = False

        if pos == 0:
            router1.include_router(router2)
                
        def hook(req : Request, call_next : CallNext) -> int:
            return call_next(req)

        def cmd(flag : int = Field(aliases=['-t'])) -> None:
            pass
        
        router1.add_hook(
            func=hook, 
            name=hook_name, 
            aliases=['-t'],
            include=None if include != 'hook' else []
        )

        if pos == 1:
            router1.include_router(router2)

        if pos <= 1:

            try:
                router2.add_command(cmd=cmd, name=cmd_name, disable_hooks=[] if include != 'command' else [hook_name])
            except ValueError:
                raised = True

        if pos == 2:

            router2.add_command(cmd=cmd, name=cmd_name, disable_hooks=[] if include != 'command' else [hook_name])

            try:
                router1.include_router(router2)
            except ValueError:
                raised = True

        assert raised == raises


class Test_hook_runs:

    def test_hook_runs(self) -> None:

        cli = Cli(name='cli')
        router = cli.create_router(name='router')

        def cmd0(arg0 : int, arg1 : bool):
            pass

        def cmd1(arg0 : int, arg1 : bool):
            pass

        def top_level_hook0(req : Request, call_next : CallNext):
            """to be inhereted by router"""
            return call_next(req)

        def top_level_hook1(req : Request, call_next : CallNext):
            """to be overidden by router"""
            return call_next(req)

        def hook1(req : Request, call_next : CallNext):
            """to override previous hook"""
            return call_next(req)

        def hook2(req : Request, call_next : CallNext):
            """registered directly on router"""
            return call_next(req)

        cmd0_mock : MagicMock = create_autospec(cmd0, side_effect=cmd0)
        cmd1_mock : MagicMock = create_autospec(cmd1, side_effect=cmd1)
        top_level_hook0_mock = MagicMock(wraps=top_level_hook0)
        top_level_hook1_mock = MagicMock(wraps=top_level_hook1)
        hook1_mock = MagicMock(wraps=hook1)
        hook2_mock = MagicMock(wraps=hook2)

        def clear_all_mocks():
            cmd0_mock.reset_mock()
            cmd1_mock.reset_mock()
            top_level_hook0_mock.reset_mock()
            top_level_hook1_mock.reset_mock()
            hook1_mock.reset_mock()
            hook2_mock.reset_mock()

        cli.add_command(cmd=cmd0_mock, name='cmd0')
        router.add_command(cmd=cmd1_mock, name='cmd1')

        cli.add_hook(func=top_level_hook0_mock, name='hook0')
        cli.add_hook(func=top_level_hook1_mock, name='hook1')

        router.add_hook(func=hook1_mock, name='hook1')
        router.add_hook(func=hook2_mock, name='hook2')

        assert [hook.name for hook in cli.hooks_for(cli.get_command('cmd0'))] == ['help', 'hook0', 'hook1']
        assert [hook.name for hook in router.hooks_for(router.get_command('cmd1'))] == ['help', 'hook0', 'hook1', 'hook2']

        ### Hooks not invoked
        assert cli.run(name='cmd0', argv=['--arg0', '5', '--arg1']) == EXIT_OK
        cmd0_mock.assert_called_once()
        cmd1_mock.assert_not_called()
        top_level_hook0_mock.assert_not_called()
        top_level_hook1_mock.assert_not_called()
        hook1_mock.assert_not_called()
        hook2_mock.assert_not_called()

        clear_all_mocks()

        assert cli.run(name='router::cmd1', argv=['--arg0', '5', '--arg1']) == EXIT_OK
        cmd0_mock.assert_not_called()
        cmd1_mock.assert_called_once()
        top_level_hook0_mock.assert_not_called()
        top_level_hook1_mock.assert_not_called()
        hook1_mock.assert_not_called()
        hook2_mock.assert_not_called()

        clear_all_mocks()

        ### Hooks 0 and 1 invoked
        assert cli.run(name='cmd0', argv=['--arg0', '5', '--arg1', '--hook0', '--hook1']) == EXIT_OK
        cmd0_mock.assert_called_once()
        cmd1_mock.assert_not_called()
        top_level_hook0_mock.assert_called_once()
        top_level_hook1_mock.assert_called_once()
        hook1_mock.assert_not_called()
        hook2_mock.assert_not_called()

        clear_all_mocks()

        assert cli.run(name='router::cmd1', argv=['--arg0', '5', '--arg1', '--hook0', '--hook1']) == EXIT_OK
        cmd0_mock.assert_not_called()
        cmd1_mock.assert_called_once()
        top_level_hook0_mock.assert_called_once()
        top_level_hook1_mock.assert_not_called()
        hook1_mock.assert_called_once()
        hook2_mock.assert_not_called()

        clear_all_mocks()

        ### Hook not registed
        assert cli.run(name='cmd0', argv=['--arg0', '5', '--arg1', '--hook2']) == EXIT_USAGE_ERROR

        clear_all_mocks()

        ### Hook 2 invoked
        assert cli.run(name='router::cmd1', argv=['--arg0', '5', '--arg1', '--hook0', '--hook2']) == EXIT_OK
        cmd0_mock.assert_not_called()
        cmd1_mock.assert_called_once()
        top_level_hook0_mock.assert_called_once()
        top_level_hook1_mock.assert_not_called()
        hook1_mock.assert_not_called()
        hook2_mock.assert_called_once()

    @pytest.mark.parametrize(
        argnames=['include', 'exit_code'],
        argvalues=[
            (value, EXIT_OK if value == 'none' else EXIT_USAGE_ERROR)
            for value in ['none', 'router', 'command', 'hook']
        ]
    )
    def test_hook_not_runs(self, include : str, exit_code : int) -> None:

        cli = Cli(name='cli')

        router = cli.create_router(name='router', disable_hooks=[] if include != 'router' else ['hook0'])

        def cmd0(arg0 : int, arg1 : bool):
            pass

        def top_level_hook0(req : Request, call_next : CallNext):
            """to be inhereted by router"""
            return call_next(req)

        cmd0_mock = create_autospec(spec=cmd0, side_effect=cmd0)
        top_level_hook0_mock = create_autospec(spec=top_level_hook0, side_effect=top_level_hook0)

        router.add_command(cmd=cmd0_mock, name='cmd0', disable_hooks=[] if include != 'command' else ['hook0'])
        cli.add_hook(top_level_hook0_mock, name='hook0', include=None if include != 'hook' else [])

        assert cli.run('router::cmd0', ['--arg0', '5', '--arg1', '--hook0']) == exit_code
