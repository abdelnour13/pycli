from cli import Cli, Example, Model
from pydantic import BaseModel, model_validator, computed_field, ConfigDict

cli = Cli(
    name="test",
    description="PyCli Test",
    version="1.0.0"
)

class Logger:

    def __init__(self):
        self.level = "INFO"

    def set_level(self, level : str) -> None:
        self.level = level

    def log(self, data : str) -> None:
        print(f"[LOGGER::{self.level}] {data}")

class Config(BaseModel):

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name : str
    times : int = 1
    shout : bool = True

    @model_validator(mode='after')
    def validate(self) -> 'Config':

        if self.name.strip() == '':
            raise ValueError("'name' is empty.")

        return self

    @computed_field
    @property
    def logger(self) -> Logger:
        return Logger()

@cli.register_command(
    name="greet",
    description="Greets you by your name.",
    examples= [
        Example(
            args={ "name" : "Abdelnour", "shout" : False },
            description="Disable shouting."
        )
    ],
    model=Model(Config, spread=True)
)
def greet(
    name : str,
    times : int,
    shout : bool,
    logger : Logger
) -> int:

    message = f"hello {name}!"

    if shout:
        message = message.upper()

    for _ in range(times):
        logger.log(message)

    return 0

if __name__ == '__main__':
    cli()