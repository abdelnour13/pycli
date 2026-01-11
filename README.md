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

<img src="./images/basic-help.png" />
<br />
<img src="./images/command-help.png" />

<br/>

A `version` flag will also be available at the CLI's level :

<img src="./images/cli-version.png" /><br /><br />


# Unknown commands / flags handling

[Pycli](https://github.com/abdelnour13/pycli) also comes with nice formatted error for when the user attempts to execute an unknown command or use an undefined flag :

<img src="./images/unknown-command.png" />
<br />
<img src="./images/unknown-option.png" />
<br /><br />

# Validation Errors

[Pycli](https://github.com/abdelnour13/pycli) generates a `pydantic` model from the function's signature used to validate the input arguments, any error are formatted and displayed :

<img src="./images/validation-errors.png" /><br /><br />

# Examples

# Nested Flags

# Class based commands

# Scan a directory

# Groups