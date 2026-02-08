import sys
sys.path.append('..')
from pycli import Cli, Parsable, json_parser, toml_parser
from pydantic import BaseModel

class ModelConfig(BaseModel):
    act : str
    num_layers : int

cli = Cli(
    name="file-tools",
    version="1.0.0",
    description="A collection of useful file processing utilities.",
)

@cli.register_command(
    name="train",
    description="Train the model.",
    add_from_conf=False,
    add_save_to=False
)
def train(
    epochs : int,
    lr : float,
    model_conf : Parsable[ModelConfig, toml_parser]
) -> None:
    
    print(lr)
    print(epochs)
    print(model_conf)

if __name__ == '__main__':
    cli.run()