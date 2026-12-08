"""How bool parameters become flags."""
from pycli.core.cli import Cli
from pycli.field import Field

cli = Cli("syncer", description="Keep folders in sync.", version="1.0.0")


@cli.register_command(description="Copy changed files to a destination folder.")
def sync(
    source: str = Field(description="Folder to copy from."),
    dest: str = Field(description="Folder to copy to."),
    dry_run: bool = Field(description="Only show what would change."),       # off unless given
    verify: bool = Field(True, description="Check every file after copying."),  # on, --no-verify turns it off
    compress: bool | None = Field(description="Force compression on or off (default: automatic)."),
) -> None:
    mode = "auto" if compress is None else ("on" if compress else "off")
    print(f"{source} -> {dest} | dry run: {dry_run} | verify: {verify} | compression: {mode}")


if __name__ == "__main__":
    cli()