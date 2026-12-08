"""A first CLI: each function becomes a command, each parameter becomes a flag."""
from pycli.core.cli import Cli
from pycli.core.command import Example
from pycli.field import Field

cli = Cli("greeter", description="A friendly command-line greeter.", version="1.0.0")


@cli.register_command(
    description="Greet someone.",
    examples=[
        Example({"name": "Ada"}, "Greet Ada once"),
        Example({"name": "Ada", "times": 3, "shout": True}, "Greet Ada three times, loudly"),
    ],
)
def greet(
    name: str = Field(description="Who to greet."),
    times: int = Field(1, description="How many times to say it."),
    shout: bool = Field(False, description="Uppercase the greeting.", aliases=["-s"]),
) -> None:
    message = f"Hello, {name}!"
    for _ in range(times):
        print(message.upper() if shout else message)


@cli.register_command(description="Say goodbye.")
def bye(name: str = Field(description="Who to say goodbye to.")) -> None:
    print(f"Goodbye, {name}!")


if __name__ == "__main__":
    cli()