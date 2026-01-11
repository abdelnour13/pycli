import pytest
import sys
import os
sys.path.append('.')
from pathlib import Path
import tempfile
from pycli import Cli, Group
from unittest.mock import MagicMock

################################# TestFileSystemRelated #################################

class TestFileSysRelated:

    def test_get_files_regex(self):

        with tempfile.TemporaryDirectory() as root_dir:

            root_dir = Path(root_dir)
            cmd_example = root_dir / "cmd_train.py"
            utils = root_dir / "utils.py"
            data = root_dir / "cmd_data.txt"
            
            cmd_example.write_text("")
            utils.write_text("")
            data.write_text("")

            cli = Cli(name="test")

            files = cli._get_files(str(root_dir), pattern_or_predicate=r'(.+)/cmd_(.+)\.py')

            assert str(cmd_example) in files, f"{str(cmd_example)} doesn't exist in {', '.join(files)}"
            assert str(utils) not in files, f"{str(utils)} exists in {', '.join(files)}"
            assert str(data) not in files, f"{str(data)} exists in {', '.join(files)}"

    def test_get_files_predicate(self):

        with tempfile.TemporaryDirectory() as root_dir:

            root_dir = Path(root_dir)
            cmd_example = root_dir / "cmd_train.py"
            utils = root_dir / "utils.py"
            data = root_dir / "cmd_data.txt"
            
            cmd_example.write_text("")
            utils.write_text("")
            data.write_text("")

            cli = Cli(name="test")

            predicate = lambda x : os.path.basename(x).startswith('cmd_') and os.path.basename(x).endswith('.py')

            files = cli._get_files(str(root_dir), pattern_or_predicate=predicate)

            assert str(cmd_example) in files, f"{str(cmd_example)} doesn't exist in {', '.join(files)}"
            assert str(utils) not in files, f"{str(utils)} exists in {', '.join(files)}"
            assert str(data) not in files, f"{str(data)} exists in {', '.join(files)}"


################################# TestAddGroup #################################

def command(arg0 : int , arg1 : bool, arg2 : str):
    pass

class Command:

    def __init__(self, arg0 : int, arg1 : bool, arg2 : str):
        pass

    def __call__(self):
        pass

def cmd(arg0 : int, arg1 : float):
    pass


class TestAddGroup:

    def test_add_group(self):

        cli = Cli(name="my-cli")
        grp = Group()

        cli.add_command(command)

        grp.add_command(Command)
        grp.add_command(cmd)

        cli.add_group(group=grp)

        assert command.__name__ in cli.commands(), f"Command '{command.__name__}' doesn't exist in the cli when it should."
        assert Command.__name__ in cli.commands(), f"Command '{Command.__name__}' doesn't exist in the cli when it should."
        assert cmd.__name__ in cli.commands(), f"Command '{cmd.__name__}' doesn't exist in the cli when it should."

    def test_add_fails(self):

        cli = Cli(name="my-cli")
        grp = Group()

        cli.add_command(command, "cmd")

        grp.add_command(Command, "cmd")

        with pytest.raises(ValueError):
            cli.add_group(group=grp)

################################# TestRun #################################

class TestRun:

    def test_try_display_cli_help(self):

        cli = Cli(name="my-cli")
        cli.add_command(command)

        cli.error = MagicMock()
        object.__setattr__(cli.default_cmd, 'execute', MagicMock()) # Because the dataclasses are frozen

        cli.run(argv=["test.py","--help"])

        assert cli.error.call_count == 0, f"Method 'error' should not be called but it is called {cli.error.call_count} times."
        assert cli.default_cmd.execute.call_count == 1, f"Method 'execute' should not called once but it was called {cli.default_cmd.execute.call_count} times."

    def test_try_display_cli_version(self):

        cli = Cli(name="my-cli")

        cli.error = MagicMock()
        object.__setattr__(cli.default_cmd, 'execute', MagicMock()) # Because the dataclasses are frozen

        cli.run(argv=["test.py","--version"])

        assert cli.error.call_count == 0, f"Method 'error' should not be called but it is called {cli.error.call_count} times."
        assert cli.default_cmd.execute.call_count == 1, f"Method 'execute' should not called once but it was called {cli.default_cmd.execute.call_count} times."

    def test_execute_unknown_command(self):

        cli = Cli(name="my-cli")
        cli.add_command(command)

        cli.error = MagicMock()
        object.__setattr__(cli.default_cmd, 'execute', MagicMock()) # Because the dataclasses are frozen

        cli.run(argv=["test.py","unknown"])

        assert cli.error.call_count == 1, f"Method error should be called once but it is called {cli.error.call_count} times."
        assert cli.default_cmd.execute.call_count == 0, f"Method 'execute' should not be executed but it was called {cli.default_cmd.execute.call_count} times."

    def test_execute_unknown_flag(self):

        cli = Cli(name="my-cli")
        cli.add_command(command)

        cli.error = MagicMock()
        object.__setattr__(cli.default_cmd, 'execute', MagicMock()) # Because the dataclasses are frozen

        cli.run(argv=["test.py","--unknown"])

        assert cli.error.call_count == 1, f"Method error should be called once but it is called {cli.error.call_count} times."
        assert cli.default_cmd.execute.call_count == 0, f"Method 'execute' should not be executed but it was called {cli.default_cmd.execute.call_count} times."

    def test_known_command_correct_args(self):

        cli = Cli(name="my-cli")
        cli.add_command(command, name="cmd")

        cli.error = MagicMock()
        cmd = cli.get_command("cmd")
        object.__setattr__(cmd, 'execute', MagicMock()) # Because the dataclasses are frozen

        cli.run(argv=["test.py","cmd","--arg0", "5", "--arg1", "--arg2", "hello"])

        assert cli.error.call_count == 0, f"Method error should not be called but it is called {cli.error.call_count} times."
        assert cmd.execute.call_count == 1, f"Method 'execute' should be called once but it was called {cli.default_cmd.execute.call_count} times."

    def test_known_command_incorrect_args(self):

        cli = Cli(name="my-cli")
        cli.add_command(command, name="cmd")

        cli.error = MagicMock()
        cmd = cli.get_command("cmd")
        object.__setattr__(cmd, 'execute', MagicMock()) # Because the dataclasses are frozen

        cli.run(argv=["test.py","cmd","--arg0", "not-valid-number", "--arg1", "--arg2", "hello"])

        assert cli.error.call_count == 0, f"Method error should not be called but it is called {cli.error.call_count} times."
        assert cmd.execute.call_count == 1, f"Method 'execute' should be called once but it was called {cli.default_cmd.execute.call_count} times."