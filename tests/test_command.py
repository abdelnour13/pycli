import sys
import tempfile
import json
sys.path.append('.')
from rich.console import Console
from unittest.mock import MagicMock, patch
from pycli.command_store import CommandStore

############################################# TestExecute #############################################

def command(arg0 : int, arg1 : bool):
    pass

def command2(arg0 : int, help : bool):
    pass

class TestExecute:

    def test_correct_arg(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")

        # Because the dataclass is frozen
        object.__setattr__(cmd, 'display_help', MagicMock())
        object.__setattr__(cmd, 'display_validation_errors', MagicMock())
        object.__setattr__(cmd, 'cmd', MagicMock())

        cmd.execute(
            prog="test.py",
            console=Console(),
            arg0=5,
            arg1=True
        )

        assert cmd.display_help.call_count == 0, \
            f"Method 'display_help' should not be called but it is called {cmd.display_help.call_count} times."

        assert cmd.display_validation_errors.call_count == 0, \
            f"Method 'display_validation_errors' should not be called but it is called {cmd.display_validation_errors.call_count} times."
        
        assert cmd.cmd.call_count == 1, \
            f"Method 'cmd' should be called once it is called {cmd.cmd.call_count} times."
        
    def test_incorrect_arg(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")

        object.__setattr__(cmd, 'display_help', MagicMock())
        object.__setattr__(cmd, 'display_validation_errors', MagicMock())
        object.__setattr__(cmd, 'cmd', MagicMock())

        cmd.execute(
            prog="test.py",
            console=Console(),
            arg0="not-valid-number",
            arg1=True
        )

        assert cmd.display_help.call_count == 0, \
            f"Method 'display_help' should not be called but it was called {cmd.display_help.call_count} times."

        assert cmd.display_validation_errors.call_count == 1, \
            f"Method 'display_validation_errors' should be called once but it was called {cmd.display_validation_errors.call_count} times."
        
        assert cmd.cmd.call_count == 0, \
            f"Method 'cmd' should not be called it was called {cmd.cmd.call_count} times."
        
    def test_help_when_default(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")

        object.__setattr__(cmd, 'display_help', MagicMock())
        object.__setattr__(cmd, 'display_validation_errors', MagicMock())
        object.__setattr__(cmd, 'cmd', MagicMock())

        cmd.execute(
            prog="test.py",
            console=Console(),
            help=True
        )

        assert cmd.display_help.call_count == 1, \
            f"Method 'display_help' should be called once but it was called {cmd.display_help.call_count} times."

        assert cmd.display_validation_errors.call_count == 0, \
            f"Method 'display_validation_errors' should not be called but it was called {cmd.display_validation_errors.call_count} times."
        
        assert cmd.cmd.call_count == 0, \
            f"Method 'cmd' should not be called it was called {cmd.cmd.call_count} times."
        
    def test_help_when_not_provided(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd", add_help=False)

        object.__setattr__(cmd, 'display_help', MagicMock())
        object.__setattr__(cmd, 'display_validation_errors', MagicMock())
        object.__setattr__(cmd, 'cmd', MagicMock())

        cmd.execute(
            prog="test.py",
            console=Console(),
            help=True
        )

        assert cmd.display_help.call_count == 0, \
            f"Method 'display_help' should not be called but it was called {cmd.display_help.call_count} times."

        assert cmd.display_validation_errors.call_count == 1, \
            f"Method 'display_validation_errors' should be called once but it was called {cmd.display_validation_errors.call_count} times."
        
        assert cmd.cmd.call_count == 0, \
            f"Method 'cmd' should not be called it was called {cmd.cmd.call_count} times."
        
    def test_help_when_overriden(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command2, "cmd", add_help=False)

        object.__setattr__(cmd, 'display_help', MagicMock())
        object.__setattr__(cmd, 'display_validation_errors', MagicMock())
        object.__setattr__(cmd, 'cmd', MagicMock())

        cmd.execute(
            prog="test.py",
            console=Console(),
            arg0=5,
            help=True
        )

        assert cmd.display_help.call_count == 0, \
            f"Method 'display_help' should not be called but it was called {cmd.display_help.call_count} times."

        assert cmd.display_validation_errors.call_count == 0, \
            f"Method 'display_validation_errors' should not be called but it was called {cmd.display_validation_errors.call_count} times."
        
        assert cmd.cmd.call_count == 1, \
            f"Method 'cmd' should be called once but it was called {cmd.cmd.call_count} times."
        
    def test_save_to_provided(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")

        with tempfile.NamedTemporaryFile("w", suffix='.json') as f:
            
            with patch("pycli.command.write_object") as mock_write:

                cmd.execute(
                    prog="test.py",
                    console=Console(),
                    arg0=5,
                    arg1=True,
                    save_to=f.name
                )

                assert mock_write.call_count == 1, f"write_object should be called once but it was called {mock_write.call_count} times."

    def test_from_conf_provided(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, 'cmd')

        with tempfile.NamedTemporaryFile("w", suffix='.json') as f:

            args_dict = { "arg0" : 5, "arg1" : True }
            json.dump(args_dict, f)

            with patch("pycli.command.read_object") as mock_read:

                cmd.execute(
                    prog="test.py",
                    console=Console(),
                    from_conf=f.name
                )

                assert mock_read.call_count == 1, f"read_object should be called once but it was called {mock_read.call_count} times."

    def test_save_to_not_provided(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")
            
        with patch("pycli.command.write_object") as mock_write:

            cmd.execute(
                prog="test.py",
                console=Console(),
                arg0=5,
                arg1=True,
            )

            assert mock_write.call_count == 0, f"write_object should not be called but it was called {mock_write.call_count} times."

    def test_from_conf_not_provided(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")
            
        with patch("pycli.command.read_object") as mock_read:

            cmd.execute(
                prog="test.py",
                console=Console(),
                arg0=5,
                arg1=True,
            )

            assert mock_read.call_count == 0, f"read_object should not be called but it was called {mock_read.call_count} times."

    def test_save_to_provided_wrong_extension(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")

        object.__setattr__(cmd, 'display_validation_errors', MagicMock())

        with tempfile.NamedTemporaryFile("w", suffix='.csv') as f:
        
            cmd.execute(
                prog="test.py",
                console=Console(),
                arg0=5,
                arg1=True,
                save_to=f.name
            )

            m = cmd.display_validation_errors

            assert m.call_count == 1, f"write_object should be called once but it was called {m.call_count} times."

    def test_from_conf_provided_wrong_extension(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd")

        object.__setattr__(cmd, 'display_validation_errors', MagicMock())

        with tempfile.NamedTemporaryFile("w", suffix='.csv') as f:
        
            cmd.execute(
                prog="test.py",
                console=Console(),
                from_to=f.name
            )

            m = cmd.display_validation_errors

            assert m.call_count == 1, f"write_object should be called once but it was called {m.call_count} times."

    def test_save_to_provided_but_not_defined(self):

        cmd_store = CommandStore()
        cmd = cmd_store.create_cmd(command, "cmd", add_save_to=False, strict=False)

        with tempfile.NamedTemporaryFile("w", suffix='.json') as f:
            
            with patch("pycli.command.write_object") as mock_write:

                cmd.execute(
                    prog="test.py",
                    console=Console(),
                    arg0=5,
                    arg1=True,
                    save_to=f.name
                )

                assert mock_write.call_count == 0, f"write_object should not be called but it was called {mock_write.call_count} times."