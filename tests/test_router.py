import pytest
import sys
sys.path.append('.')
from typing import Set
from cli.core.cli import Cli
from cli.core.router import Router
from cli.core.command import CommandInfo, Command
from cli.core.hooks import CallNext, Request, help_hook, GlobalHook, HookFunc
from cli.core.runner import EXIT_OK, EXIT_USAGE_ERROR
from pydantic import BaseModel
from unittest.mock import MagicMock, create_autospec

def command_example_1(arg0 : int, arg1 : bool = True):
    pass

def command_example_2(arg0 : int, arg1 : bool = True):
    pass

def hook_example1(req : Request, call_next : CallNext) -> int:
    return call_next(req)

def hook_example2(req : Request, call_next : CallNext) -> int:
    return call_next(req)

class TestRouterCreateCmd:

    def test_create_command(self) -> None:

        router = Router(name="test")

        cmd = router.create_cmd(
            cmd=command_example_1,
            name="example",
            strict=True
        )

        assert type(cmd) == CommandInfo
        py_model = cmd.model.pydantic_model
        assert issubclass(py_model, BaseModel)
        assert set(py_model.model_fields) == { "arg0", "arg1" }
        assert py_model.model_fields['arg0'].annotation == int
        assert py_model.model_fields['arg1'].annotation == bool
        assert py_model.model_fields['arg1'].default == True

        assert cmd.cmd is command_example_1

    def test_add_command(self) -> None:

        router = Router(name="test")
        router.create_cmd = MagicMock(wraps=router.create_cmd)

        router.add_command(
            cmd=command_example_1,
            name="example"
        )

        MagicMock.assert_called_once(router.create_cmd)
        assert set(router.commands()) == { "example" }
        cmd = router.get_command("example")
        assert type(cmd) == CommandInfo
        assert cmd.cmd is command_example_1

    def test_command_name_clash(self) -> None:

        router = Router(name="test")

        cmd_name = "example"
        router.add_command(cmd=command_example_1, name=cmd_name)

        with pytest.raises(ValueError, match=f"'{cmd_name}' is already a command or router in '{router.name}'."):
            router.add_command(cmd=command_example_1, name=cmd_name)


class TestRouterAddGlobalHook:

    def test_add_global_hook(self) -> None:

        router = Router(name="test")

        assert len(router.all_hooks()) == 1
        owner, hook = router.all_hooks()[0]
        assert type(hook) is GlobalHook
        assert owner is router
        assert hook.func is help_hook

        router.add_global_hook(hook_example1, 'test_hook1', annotation=bool)

        assert len(router.all_hooks()) == 2
        owner, hook = router.all_hooks()[1]
        assert type(hook) is GlobalHook
        assert owner is router
        assert hook.func is hook_example1

    def test_hook_name_clash(self) -> None:

        router = Router("test")

        router.add_global_hook(hook_example1, 'test_hook1', annotation=bool)

        with pytest.raises(ValueError):
            router.add_global_hook(hook_example2, 'test_hook1', annotation=int)

class TestRouterResolveCommand:

    def test_shallow(self) -> None:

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

class TestHooksScenarios:

    def test_hook_runs_shallow(self) -> None:

        cli = Cli(name="test")

        hook_example1_mock = MagicMock(wraps=hook_example1)
        command_example_1_mock = create_autospec(command_example_1, side_effect=command_example_1)

        cli.add_command(command_example_1_mock, "cmd1")
        cli.add_global_hook(hook_example1_mock, "hook1")

        ### Hook doesn't run because flag wasn't passed
        r = cli.run(name="cmd1", argv=["--arg0", "5", "--no-arg1"])
        assert r == EXIT_OK
        hook_example1_mock.assert_not_called()
        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)

        hook_example1_mock.reset_mock()
        command_example_1_mock.reset_mock()

        ### Hook runs when the flag is passed
        r = cli.run(name="cmd1", argv=["--arg0", "5", "--no-arg1", "--hook1"])
        assert r == EXIT_OK
        hook_example1_mock.assert_called_once()
        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)

    def test_hook_runs_deep(self) -> None:
    
        cli = Cli(name="test")
        router = Router('l1')

        hook_example1_mock = MagicMock(wraps=hook_example1)
        command_example_1_mock = create_autospec(command_example_1, side_effect=command_example_1)

        router.add_command(command_example_1_mock, "cmd1")
        cli.add_global_hook(hook_example1_mock, "hook1")

        cli.include_router(router)

        ### Hook doesn't run because flag wasn't passed
        r = cli.run(name="l1::cmd1", argv=["--arg0", "5", "--no-arg1"])
        assert r == EXIT_OK
        hook_example1_mock.assert_not_called()
        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)

        hook_example1_mock.reset_mock()
        command_example_1_mock.reset_mock()

        ### Hook runs when the flag is passed
        r = cli.run(name="l1::cmd1", argv=["--arg0", "5", "--no-arg1", "--hook1"])
        assert r == EXIT_OK
        hook_example1_mock.assert_called_once()
        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)

    def test_hook_override(self) -> None:
        
        cli = Cli(name="test")
        router = Router('l1')

        hook_example1_mock = MagicMock(wraps=hook_example1)
        hook_example2_mock = MagicMock(wraps=hook_example2)
        command_example_1_mock = create_autospec(command_example_1, side_effect=command_example_1)

        router.add_command(command_example_1_mock, "cmd1")
        cli.add_global_hook(hook_example1_mock, "hook1")
        router.add_global_hook(hook_example2_mock, "hook1")

        cli.include_router(router)

        ### Hook doesn't run because flag wasn't passed
        r = cli.run(name="l1::cmd1", argv=["--arg0", "5", "--no-arg1"])
        assert r == EXIT_OK
        hook_example1_mock.assert_not_called()
        hook_example2_mock.assert_not_called()
        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)

        hook_example1_mock.reset_mock()
        command_example_1_mock.reset_mock()

        ### Hook runs when the flag is passed
        r = cli.run(name="l1::cmd1", argv=["--arg0", "5", "--no-arg1", "--hook1"])
        assert r == EXIT_OK
        hook_example1_mock.assert_not_called()
        hook_example2_mock.assert_called_once()
        command_example_1_mock.assert_called_once_with(arg0=5, arg1=False)

    @pytest.mark.parametrize(
        argnames=['hook', 'command', 'includes', 'raises'],
        argvalues=[
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'command' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'hook' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'hook', 'command' },
                False
            ),
        ]
    )
    def test_hook_command_clash_shallow(
        self,
        hook : HookFunc,
        command : Command,
        includes : Set[str],
        raises : bool
    ) -> None:

        cli = Cli(name='test')

        hook_mock = MagicMock(wraps=hook)
        command_mock = create_autospec(command, side_effect=command)

        cli.add_command(command_mock, "cmd1", disable_hooks=(('arg0',) if 'command' in includes else ()))

        raised = False

        try:
            cli.add_global_hook(hook_mock, "arg0", include=(() if 'hook' in includes else None))
        except ValueError:
            raised = True

        assert raises == raised

    @pytest.mark.parametrize(
        argnames=['hook', 'command', 'includes', 'raises'],
        argvalues=[
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'command' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'hook' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'router' },
                False
            )
        ]
    )
    def test_hook_command_clash_deep1(
        self,
        hook : HookFunc,
        command : Command,
        includes : Set[str],
        raises : bool
    ) -> None:

        cli = Cli(name='test')
        router = Router(name='l1', disable_hooks=(('arg0',) if 'router' in includes else ()))

        hook_mock = MagicMock(wraps=hook)
        command_mock : MagicMock = create_autospec(command, side_effect=command)

        router.add_command(command_mock, "cmd1", disable_hooks=(('arg0',) if 'command' in includes else ()))

        cli.include_router(router)

        raised = False

        try:
            cli.add_global_hook(hook_mock, "arg0", include=(() if 'hook' in includes else None))
        except ValueError:
            raised = True

        assert raises == raised

        if raised:
            return

        cli.run(name="l1::cmd1", argv=["--arg0", '5'])
        hook_mock.assert_not_called()
        command_mock.assert_called_once_with(arg0=5, arg1=True)

    @pytest.mark.parametrize(
        argnames=['hook', 'command', 'includes', 'raises'],
        argvalues=[
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'command' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'hook' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'router' },
                False
            )
        ]
    )
    def test_hook_command_clash_deep2(
        self,
        hook : HookFunc,
        command : Command,
        includes : Set[str],
        raises : bool
    ) -> None:

        cli = Cli(name='test')
        router = Router(name='l1', disable_hooks=(('arg0',) if 'router' in includes else ()))

        hook_mock = MagicMock(wraps=hook)
        command_mock = create_autospec(command, side_effect=command)

        router.add_command(command_mock, "cmd1", disable_hooks=(('arg0',) if 'command' in includes else ()))
        cli.add_global_hook(hook_mock, "arg0", include=(() if 'hook' in includes else None))

        raised = False

        try:
            cli.include_router(router)
        except ValueError:
            raised = True

        assert raises == raised

        if raised:
            return

        cli.run(name="l1::cmd1", argv=["--arg0", '5'])
        hook_mock.assert_not_called()
        command_mock.assert_called_once_with(arg0=5, arg1=True)

    @pytest.mark.parametrize(
        argnames=['hook', 'command', 'includes', 'raises'],
        argvalues=[
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'none' },
                True
            ),
            (
                hook_example1,
                command_example_1,
                { 'command' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'hook' },
                False
            ),
            (
                hook_example1,
                command_example_1,
                { 'router' },
                False
            )
        ]
    )
    def test_hook_command_clash_deep3(
        self,
        hook : HookFunc,
        command : Command,
        includes : Set[str],
        raises : bool
    ) -> None:

        cli = Cli(name='test')

        router = Router(name='l1', disable_hooks=(('arg0',) if 'router' in includes else ()))
        cli.include_router(router)

        hook_mock = MagicMock(wraps=hook)
        command_mock = create_autospec(command, side_effect=command)

        router.add_command(command_mock, "cmd1", disable_hooks=(('arg0',) if 'command' in includes else ()))

        raised = False

        try:
           cli.add_global_hook(hook_mock, "arg0", include=(() if 'hook' in includes else None))
        except ValueError:
            raised = True

        assert raises == raised

        if raised:
            return

        cli.run(name="l1::cmd1", argv=["--arg0", '5'])
        hook_mock.assert_not_called()
        command_mock.assert_called_once_with(arg0=5, arg1=True)


# create_cmd : test generated model and cmd.cmd is func
# add_command : check .commands() output, check create_command called.
# add_command : add two commands with the same name : check an error is thrown.
# add_global_hooks : checks .all_hooks() output
# add two hooks with the same name check error thrown.
# add two commands : check resolve command output, depending on argv[0] :
    # -flag => default command
    # command exists => that command and command's owner
    # command doesn't exist => None
# create a cli, add a command and a hook, run command and check hook runned (for both when flag is and not present).
# clash between hook and a command that has the same flag
# create a cli, add a command and a hook, mark hook as disabled at the command's level, run command check hook not run.
# create a cli, add a command and a hook, mark hook as disabled at the hook's level (by making include non None array that doesn't include it), run command check hook not run.
# create a cli, add a hook, create a router, add command to router, run command, check hook run.
# create a cli, add a hook, create a router, disable hook at router level, run command check hook not run.
# two hooks , different levels and flags check both run when command run.
# create a cli, add hook1, create router add hook2 (same flag) check no conflict.
# create a cli, add a hook1, create router add hook2 (same flag), add command, run command check hook2 run and hook1 not run.

# unittest for individual methods : all_hooks, hooks_for
