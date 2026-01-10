# Pycli

[Pycli](https://github.com/abdelnour13/pycli) is a python package that facilitates building cli-tools.

The [Pycli](https://github.com/abdelnour13/pycli) library is built around [pydanric](https://docs.pydantic.dev/latest/) allowing for flexible argument validation and transformation, [Pycli](https://github.com/abdelnour13/pycli) also offers a pretty default `--help` flag on both the CLI and Command level as well as pretty formatting for validation errors built using [rich](https://github.com/Textualize/rich).

## Installation

Install with pip or any other python package manager

```bash
python -m pip install rich
```

## Basic Usage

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

A help flag will be available at the CLI level as well as at the individual command level : 

<img src="./images/basic-help.png" />