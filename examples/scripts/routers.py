"""Routers group commands: `ops db migrations up`."""
from pycli.core.cli import Cli
from pycli.core.hooks import CallNext, Request
from pycli.core.router import Router
from pycli.field import Field

# Usually each router lives in its own module (routes/db.py, routes/cache.py, ...).

migrations = Router("migrations", description="Schema migrations.")


@migrations.register_command(description="Apply pending migrations.")
def up(steps: int = Field(1, description="How many migrations to apply.")) -> None:
    print(f"Applied {steps} migration(s)")


@migrations.register_command(description="Show which migrations are applied.")
def status() -> None:
    print("3 applied, 1 pending")


db = Router("db", description="Database commands.")


@db.register_hook("print_sql", description="Print the SQL instead of running it.")
def print_sql(req: Request, call_next: CallNext) -> int:
    req.console.print(f"[dim]-- SQL for '{req.cmd.name}' would be printed here[/dim]")
    return 0


@db.register_command(description="Copy the database to a file.")
def dump(output: str = Field(description="File to write.", aliases=["-o"])) -> None:
    print(f"Database written to {output}")


db.include_router(migrations)

cache = Router("cache", description="Cache commands.")


@cache.register_command(description="Remove cached entries.")
def clear(prefix: str = Field("", description="Only remove keys starting with this.")) -> None:
    print(f"Cleared keys matching '{prefix}*'")


cli = Cli("ops", description="Operations toolbox for the team.", version="2.1.0")
cli.include_router(db)
cli.include_router(cache)

if __name__ == "__main__":
    cli()