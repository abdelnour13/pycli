"""Global hooks: flags such as --timing that work on every command."""
import time

from pycli.core.cli import Cli
from pycli.core.hooks import CallNext, Request
from pycli.field import Field

cli = Cli("backup", description="Back up and restore your data.", version="1.0.0")


@cli.register_hook("timing", description="Print how long the command took.", aliases=["-t"])
def timing(req: Request, call_next: CallNext) -> int:
    start = time.perf_counter()
    code = call_next(req)                       # run the command (and any inner hooks)
    req.console.print(f"[dim]{req.cmd.name} finished in {time.perf_counter() - start:.2f}s[/dim]")
    return code


@cli.register_hook("dry_run", description="Show what would happen, change nothing.", include=["restore", "prune"])
def dry_run(req: Request, call_next: CallNext) -> int:
    req.console.print(f"[yellow]dry run:[/yellow] would run '{req.cmd.name}' with {req.args}")
    return 0                                    # don't call call_next: the command never runs


@cli.register_command(description="Create a new snapshot.")
def create(target: str = Field(description="Where to store the snapshot.")) -> None:
    time.sleep(0.3)
    print(f"Snapshot stored in {target}")


@cli.register_command(description="Restore a snapshot.")
def restore(snapshot: int = Field(description="Snapshot id.")) -> None:
    print(f"Restored snapshot {snapshot}")


@cli.register_command(description="Delete old snapshots.")
def prune(keep: int = Field(5, description="How many recent snapshots to keep.")) -> None:
    print(f"Kept the {keep} most recent snapshots")


if __name__ == "__main__":
    cli()