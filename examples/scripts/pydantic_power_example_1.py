from cli import Cli, Example
from pydantic import BeforeValidator
from typing import Any, Annotated

cli = Cli(
    name="test",
    description="PyCli Test",
    version="1.0.0"
)

def non_empty_string(value : Any) -> str:

    if not isinstance(value, str):
        raise ValueError(f"Value '{value}' is not of type '{str}'.")

    if value.strip(' ') == '':
        raise ValueError(f"Empty Strings are not acceptable.")

    return value

NonEmptyString = Annotated[str, BeforeValidator(non_empty_string)]

@cli.register_command(
    name="greet",
    description="Greets you by your name.",
    examples= [
        Example(
            args={ "name" : "Abdelnour", "shout" : False },
            description="Disable shouting."
        )
    ]
)
def greet(
    name : NonEmptyString,
    times : int = 1,
    shout : bool = True
) -> int:

    message = f"hello {name}!"

    if shout:
        message = message.upper()

    for _ in range(times):
        print(message)

    return 0

if __name__ == '__main__':
    cli()