from cli import Cli, Example

cli = Cli(
    name="test",
    description="PyCli Test",
    version="1.0.0"
)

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
    name : str,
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