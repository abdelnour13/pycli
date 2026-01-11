# Pycli

[Pycli](https://github.com/abdelnour13/pycli) is a python package that facilitates building cli-tools.

The [Pycli](https://github.com/abdelnour13/pycli) library is built around [pydantic](https://docs.pydantic.dev/latest/) allowing for flexible argument validation and transformation, [Pycli](https://github.com/abdelnour13/pycli) also offers a pretty default `--help` flag on both the CLI and Command level as well as pretty formatting for validation errors built using [rich](https://github.com/Textualize/rich).

# Installation

Install with pip or any other python package manager

```bash
python -m pip install pycli
```

# Basic Usage

The basic usage envolves instantiating a `Cli` object and use the available method `register_command` to add it to the cli and calling `.run` method in a `__name__ == __main__` block.

```python
from pycli import Cli

cli = Cli(
    name="file-tools", 
    version="1.0.0", 
    description="A CLI tool that contains various file utilities all in one place"
)


@cli.register_command(
    name="stats",
    description="Displays statistics about a given file if exists."
)
def stats(filename : str):
    print(f"File {filename} : size : 10.59Kb.")


if __name__ == '__main__':
    cli.run()
```

A `help` flag will be available at the CLI level as well as at the individual command level : 

<img src="./images/cli-help.png" />
<img src="./images/command-help.png" />

A `version` flag will also be available at the CLI's level :

<img src="./images/cli-version.png" />

# Unknown commands / flags handling

[Pycli](https://github.com/abdelnour13/pycli) also comes with nice formatted error for when the user attempts to execute an unknown command or use an undefined flag :

<img src="./images/unknown-command.png" />
<br />
<img src="./images/unknown-option.png" />

# Validation Errors

[Pycli](https://github.com/abdelnour13/pycli) generates a `pydantic` model from the function's signature used to validate the input arguments, any error are formatted and displayed :

<img src="./images/validation-errors.png" /><br /><br />

# Examples

You can add usage examples to be displayed when the `help` flag is used on the command level or the CLI level. On the CLI level the first example from each command is displayed.

```python
from pycli import Cli, Example

cli = ... # Create CLI instance

@cli.register_command(
    name="stats",
    description="Displays statistics about a given file if exists.",
    examples=[
        Example(
            args = { "filename" : "data.csv" },
            description="Display statistics for the file 'data.csv'."
        )
    ]
)
def stats(filename : str):
    ...

# Rest of the code

```

The output for the CLI and command level :

<img src="./images/cli-help-examples.png" />
<img src="./images/cmd-help-examples.png" />

# Class based commands

The `register_command` decorator can also be used for classes, all the arguments have to be passed through the contructor and the `__call__` method must be defined with no parameters : 

```python
from pycli import Cli, Example

cli = Cli(...)

@cli.register_command(
    name="stats",
    description="Displays statistics about a given file if exists.",
)
class StatsCommand:

    def __init__(self, filename : str):
        self.filename = filename

    def __call__(self):
        print(f"File {self.filename} : size : 10.59Kb.")


if __name__ == '__main__':
    cli.run()
```

# Nested Flags

[Pycli](https://github.com/abdelnour13/pycli) supports highly structured inputs by defining an argument as being another [pydantic](https://docs.pydantic.dev/latest/) class :

```python
cli = Cli(...)

class ModelConfig(BaseModel):
    act : str
    num_layers : int

@cli.register_command(
    name="stats",
    description="Displays statistics about a given file if exists.",
    examples=[
        Example(
            args = { 
                "epochs" : 5,
                "lr" : 0.001,
                "model_conf" : {
                    "act" : "relu",
                    "num_layers" : 3
                }
            },
            description="Display statistics for the file 'data.csv'."
        )
    ]
)
def train(epochs : int, lr : float, model_conf : ModelConfig):
    ...

if __name__ == '__main__':
    cli.run()
```

<img src="./images/cmd-help-nested.png" />

# Scan a directory

For a CLI that supports a large number of commands it is convenient to define them in several files and have them registered automatically :

```text
project
├── commands
│   └── stats_cmd.py
├── instance.py
├── main.py
```

- instance.py :

``` python
from pycli import Cli

cli = Cli(
    name="ml-tools", 
    description="A CLI tool that contains various Machine Learning models all in one place",
    version="1.0.0"
)
```

- main.py :

```python
from instance import cli

if __name__ == '__main__':
    cli.scan_dir("commands", pattern_or_predicate="(.+)_cmd.py")
    cli.run()
```

- commands/stats.py :

```python
from instance import cli

@cli.register_command(
    name="stats",
    description="Displays statistics about a given file if exists."
)
def stats(filename : str):
    print(f"File {filename} : size : 10.59Kb.")
```

# Groups

Another way to structure your commands is by using groups : 

- main.py :

```python
from pycli import Cli
from commands.file_tools import group as ft_grp

cli = Cli(
    name="ml-tools", 
    description="A CLI tool that contains various Machine Learning models all in one place",
    version="1.0.0"
)


if __name__ == '__main__':
    cli.add_group(ft_grp)
    cli.run()
```

- commands/file_tools.py :

```python
from pycli import Group

group = Group()

@group.register_command(
    name="stats",
    description="Displays statistics about a given file if exists."
)
def stats(filename : str):
    print(f"File {filename} : size : 10.59Kb.")
```