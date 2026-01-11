import pytest
import sys
sys.path.append('.')
from pydantic import ValidationError
from pycli.helper_types import Command
from pycli.command import CommandInfo, Example
from pycli.command_store import CommandStore, Group

######################## TestCreateCommand ########################

def command(arg0 : int, arg1 : str = "hello") -> None:
    pass

class Cmd:

    def __init__(self, arg0 : int, arg1 : str = "hello") -> None:
        pass

    def __call__(self, *args, **kwds):
        pass

class TestCreateCommand:

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_works(self, cmd : Command):
        
        store = CommandStore()
        cmd_info = store.create_cmd(cmd, "my_cmd")

        assert isinstance(cmd_info, CommandInfo), f"Return is not an instance of {CommandInfo}."
        assert cmd_info.pydantic_model is not None, f"pydantic_model is None."
        assert cmd_info.name == "my_cmd", f"Command Name = {cmd_info} when 'my_cmd' is expected."

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_works_with_examples(self, cmd : Command):
        
        store = CommandStore()

        try:
            store.create_cmd(cmd, "my_cmd", examples=[
                Example(args = { "arg0" : 5, "arg1" : "test" }, description="test description"),
                Example(args = { "arg0" : 7 }, description="test description")
            ])
        except ValidationError as e:
            pytest.fail(f"Examples validation fails when it should not, {e.errors()}.")

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_wirh_example_fails(self, cmd : Command):
        
        store = CommandStore()

        with pytest.raises(ValidationError):

            store.create_cmd(cmd, "my_cmd", examples=[
                Example(args = { "arg1" : "test" }, description="test description")
            ])

        with pytest.raises(ValidationError):

            store.create_cmd(cmd, "my_cmd", examples=[
                Example(args = { "arg0" : "ok", "arg1" : "test" }, description="test description"),
            ])

######################## TestAddCommand ########################

class TestAddCommand:

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_works(self, cmd : Command) -> None:
        
        store = CommandStore()
        store.add_command(cmd)
        store.add_command(cmd, "my_cmd")

        assert cmd.__name__ in store.commands(), f"Command with name {cmd.__name__} is not added."
        assert "my_cmd" in store.commands(), f"Command with name {cmd.__name__} is not added."

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_fails(self, cmd : Command) -> None:

        store = CommandStore()

        with pytest.raises(ValueError):
            store.add_command(cmd, "my_cmd")
            store.add_command(cmd, "my_cmd")

######################## TestRegisterCommand ########################

class TestRegisterCommand:

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_works(self, cmd : Command) -> None:
        
        store = CommandStore()
        store.register_command()(cmd)
        store.register_command("my_cmd")(cmd)

        assert cmd.__name__ in store.commands(), f"Command with name {cmd.__name__} is not added."
        assert "my_cmd" in store.commands(), f"Command with name {cmd.__name__} is not added."

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_fails(self, cmd : Command) -> None:

        store = CommandStore()

        with pytest.raises(ValueError):
            store.register_command("my_cmd")(cmd)
            store.register_command("my_cmd")(cmd)

############################# TestGroup ##############################

class TestGroup:

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_default(self, cmd : Command):

        group = Group()

        group.add_command(cmd, name="my-cmd", add_help=False, strict=False)

        assert "my-cmd" in group.commands(), "Command 'my-cmd' doesn't exists in default group." 
        assert not group.get_command("my-cmd").has_help, "Command 'my-cmd''s attribute 'has_help' is true when it supposed to be false."
        assert not group.get_command("my-cmd").strict, "Command 'my-cmd''s attribute 'strict' is true when it supposed to be false."

    @pytest.mark.parametrize(
        argnames="cmd",
        argvalues=[
            command,
            Cmd
        ]
    )
    def test_doverride(self, cmd : Command):

        group = Group(add_help=False, strict=False)

        group.add_command(cmd, name="my-cmd", add_help=True, strict=True)

        assert "my-cmd" in group.commands(), "Command 'my-cmd' doesn't exists in default group." 
        assert not group.get_command("my-cmd").has_help, "Command 'my-cmd''s attribute 'has_help' is true when it supposed to be false."
        assert not group.get_command("my-cmd").strict, "Command 'my-cmd''s attribute 'strict' is true when it supposed to be false."