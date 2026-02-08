import sys
sys.path.append('..')
from pycli import Cli, Example

cli = Cli(
    name="file-tools",
    version="1.0.0",
    description="A collection of useful file processing utilities.",
)

@cli.register_command(
    name="stats",
    description="Display File / Directory statistics.",
    examples=[
        Example(
            args={ "filename" : "data.csv" },
            description="Display statistics for a file"
        )
    ]
)
def stats(filename : str) -> None:
    print(f"File {filename} : size = 10.59Kb.")

if __name__ == '__main__':
    cli.run()