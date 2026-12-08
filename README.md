# PyCli

Build command-line tools from plain, type-annotated Python functions.

PyCli reads your function signatures, turns every parameter into a flag, validates the input with
[pydantic](https://docs.pydantic.dev/), and renders clean help pages and error messages with
[rich](https://github.com/Textualize/rich).

![CLI help page](examples/images/basic_cli_help.png)

- **Commands from functions:** parameters become flags; types, defaults and descriptions come from the signature.
- **Real validation:** every value goes through pydantic, so you get type conversion, constraints and custom validators for free.
- **Your own models:** pass a pydantic model when a command needs validators that span several fields.
- **Global hooks:** add flags such as `--timing` or `--dry-run` that wrap every command, like middleware.
- **Routers:** group commands into nested sub-commands (`ops db migrations up`).
- **Readable output:** help pages, usage lines, examples and validation errors, all formatted for the terminal.

## Contents

- [Installation](#installation)
- [Quick start](#quick-start)
- [Typed arguments and validation](#typed-arguments-and-validation)
- [Bool flags](#bool-flags)
- [Using your own pydantic model](#using-your-own-pydantic-model)
- [Custom types](#custom-types)
- [Global hooks](#global-hooks)
- [Routers](#routers)
- [Errors and exit codes](#errors-and-exit-codes)
- [Testing your CLI](#testing-your-cli)

## Installation

PyCli needs Python 3.10 or later. Its dependencies are `pydantic` (2.7 or later) and `rich`.

From a clone of the repository:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .                 # add ".[dev]" for pytest and mypy
```

`-e` installs the package in editable mode, so changes to the source take effect without reinstalling.

## Quick start

Create a `Cli`, register functions as commands, and call it:

```python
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


if __name__ == "__main__":
    cli()
```

![Running greet](examples/images/basic_run.png)

Each command gets its own help page, built from the signature, the `Field` descriptions and the examples:

![greet --help](examples/images/basic_command_help.png)

A few things to note:

- **Flag names** come from parameter names: `dry_run` becomes `--dry-run`.
- **`Field`** is pydantic's `Field` with one addition, `aliases`, for extra flags such as `-s`.
- **Parameters without a default are required.**
- **Examples are validated when the command is registered,** so they can't go out of date silently.

## Typed arguments and validation

Annotations and `Field` constraints are enforced before your function runs, and values arrive already converted to the right type:

```python
from typing import Literal

@cli.register_command(description="Deploy a service.")
def deploy(
    service: str = Field(description="Name of the service to deploy."),
    env: Literal["dev", "staging", "prod"] = Field("dev", description="Target environment.", aliases=["-e"]),
    replicas: int = Field(1, ge=1, le=20, description="Number of instances (1-20)."),
    tags: list[str] = Field([], description="Labels attached to the deployment."),
) -> None:
    print(f"Deploying {service} to {env} with {replicas} replica(s), tags: {', '.join(tags) or 'none'}")
```

![deploy --help](examples/images/validation_help.png)

List parameters take several values after one flag (`--tags web blue`):

![A successful deploy](examples/images/validation_run.png)

When input is invalid, every problem is reported at once and the command doesn't run:

![Validation errors](examples/images/validation_error.png)

## Bool flags

A `bool` parameter becomes a flag. Whether it also gets a `--no-...` form depends on its default:

| Parameter | Flags | When the flag isn't given |
|---|---|---|
| `dry_run: bool` or `dry_run: bool = False` | `--dry-run` | `False` |
| `verify: bool = True` | `--verify`, `--no-verify` | `True` |
| `compress: bool \| None` | `--compress`, `--no-compress` | `None` |

```python
@cli.register_command(description="Copy changed files to a destination folder.")
def sync(
    source: str = Field(description="Folder to copy from."),
    dest: str = Field(description="Folder to copy to."),
    dry_run: bool = Field(description="Only show what would change."),
    verify: bool = Field(True, description="Check every file after copying."),
    compress: bool | None = Field(description="Force compression on or off (default: automatic)."),
) -> None:
    ...
```

![sync --help](examples/images/bool_flags_help.png)

![Running sync](examples/images/bool_flags_run.png)

## Using your own pydantic model

When a command needs field validators, computed values or settings shared with other code, describe its arguments with your own model. With `spread=False`, the command receives the validated model instance instead of separate arguments:

```python
from pydantic import BaseModel, computed_field, field_validator

from pycli.core.command import Model


class ServerConfig(BaseModel):
    host: str = Field("127.0.0.1", description="Address to bind to.")
    port: int = Field(8000, description="Port to listen on (1024-65535).", aliases=["-p"])
    workers: int = Field(1, ge=1, description="Number of worker processes.", aliases=["-w"])

    @field_validator("port")
    @classmethod
    def unprivileged_port(cls, port: int) -> int:
        if not 1024 <= port <= 65535:
            raise ValueError("use a port between 1024 and 65535")
        return port

    @computed_field
    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"


@cli.register_command(description="Start the server.", model=Model(ServerConfig, spread=False))
def serve(config: ServerConfig) -> None:
    print(f"Serving on {config.url} with {config.workers} worker(s)")
```

![Running serve](examples/images/custom_model_run.png)

Your validators' messages show up in the error table:

![A validator rejecting port 80](examples/images/custom_model_error.png)

With `spread=True` (the default), the model's fields, and its computed fields, are passed to the function as keyword arguments instead.

## Custom types

PyCli only splits the command line; converting each value is pydantic's job. Every value reaches pydantic as a string, so any type pydantic can build from a string works, including your own, through a `BeforeValidator`:

```python
from typing import Annotated

from pydantic import BaseModel, BeforeValidator


class Address(BaseModel):
    host: str
    port: int


def parse_address(value: object) -> object:
    """'10.0.0.1:5432' -> Address(host='10.0.0.1', port=5432). Dicts pass through unchanged."""
    if not isinstance(value, str):
        return value
    host, sep, port = value.rpartition(":")
    if not sep or not port.isdigit():
        raise ValueError(f"expected HOST:PORT, got '{value}'")
    ...  # check the host and the port range
    return {"host": host, "port": int(port)}


AddressArg = Annotated[Address, BeforeValidator(parse_address)]


@cli.register_command(description="Connect to a primary database and its replicas.")
def connect(
    primary: AddressArg = Field(description="Primary server, as HOST:PORT."),
    replicas: list[AddressArg] = Field([], description="Read replicas, as HOST:PORT."),
) -> None:
    ...
```

![Running connect](examples/images/custom_types_run.png)

![An invalid address](examples/images/custom_types_error.png)

For a nested model with no custom parser, pydantic's `Json[...]` type accepts a JSON string: `conf: Json[DbConfig]` takes `--conf '{"url": "...", "pool": 5}'`.

Two things to keep in mind:

- **Validators must raise `ValueError`** (or `AssertionError`), not `ValidationError`. pydantic turns it into a proper error entry.
- **Models with `strict=True` don't work with command-line input,** because strict mode rejects `"3"` for an `int`.

## Global hooks

A global hook is a flag that every command accepts, with code that runs around the command, like middleware. `--help` is itself a built-in hook.

```python
import time

from pycli.core.hooks import CallNext, Request


@pycli.register_hook("timing", description="Print how long the command took.", aliases=["-t"])
def timing(req: Request, call_next: CallNext) -> int:
    start = time.perf_counter()
    code = call_next(req)                       # run the command (and any inner hooks)
    req.console.print(f"[dim]{req.cmd.name} finished in {time.perf_counter() - start:.2f}s[/dim]")
    return code


@pycli.register_hook("dry_run", description="Show what would happen, change nothing.", include=["restore", "prune"])
def dry_run(req: Request, call_next: CallNext) -> int:
    req.console.print(f"[yellow]dry run:[/yellow] would run '{req.cmd.name}' with {req.args}")
    return 0                                    # don't call call_next: the command never runs
```

Hook flags appear on each command's help page, under *Global options*:

![restore --help](examples/images/hooks_help.png)

![--timing wraps the command](examples/images/hooks_timing.png)

![--dry-run stops the command](examples/images/hooks_dry_run.png)

### How hooks work

- **When a hook runs:** only when its flag is given. Hooks run in registration order, outermost first.
- **What a hook can do:**
  - stop the run by returning without calling `call_next`, as `--help` and `--dry-run` do;
  - change the run by calling `call_next(dataclasses.replace(req, ...))`;
  - wrap the run by doing work before and after `call_next`, as `--timing` does.
- **What a hook receives:** a `Request`, with these attributes:
  - `cmd`: the command
  - `args`: the parsed arguments, not yet validated; this is a copy
  - `value`: the hook's own flag value, validated
  - `prog`: how the command was invoked
  - `console` and `error_console`
- **Return value:** an `int` exit code. Anything else counts as 0.
- **Typed hooks:** `register_hook(name, annotation=bool, default=..., aliases=..., include=..., **Field options)`. Non-bool hooks work too, for example `pycli.register_hook("log_level", Literal["debug", "info"], "info")`.

### Choosing which commands a hook applies to

- **`include`** limits a hook to some commands. It takes exact names, or compiled regular expressions that must match the whole path: `include=["restore", re.compile(r"db::.*")]`.
- **`disable_hooks`** on a command opts it out: `@cli.register_command(disable_hooks=["timing"])`.
- **Help:** `Cli(..., help_hook=my_help)` replaces the built-in `--help` hook, and `help_hook=None` removes it.

A hook's flags must not clash with a command's own flags. Clashes are reported when the command or the hook is registered, and the message tells you how to fix it.

## Routers

Routers group commands into sub-commands. A router holds commands, other routers and its own hooks, and `include_router` attaches it under a parent:

```python
from pycli.core.router import Router

migrations = Router("migrations", description="Schema migrations.")


@migrations.register_command(description="Apply pending migrations.")
def up(steps: int = Field(1, description="How many migrations to apply.")) -> None:
    print(f"Applied {steps} migration(s)")


db = Router("db", description="Database commands.")


@db.register_hook("print_sql", description="Print the SQL instead of running it.")
def print_sql(req: Request, call_next: CallNext) -> int:
    ...


@db.register_command(description="Copy the database to a file.")
def dump(output: str = Field(description="File to write.", aliases=["-o"])) -> None:
    ...


db.include_router(migrations)

cli = Cli("ops", description="Operations toolbox for the team.", version="2.1.0")
pycli.include_router(db)
```

Running the CLI with no arguments shows its groups:

![ops](examples/images/router_cli_help.png)

Running a group shows its commands, its sub-groups, and the hooks in effect there:

![ops db](examples/images/router_group_help.png)

Commands are addressed by their full path, and their help shows it too:

![ops db migrations up --help](examples/images/router_command_help.png)

![ops db migrations up --steps 2](examples/images/router_run.png)

### Routers and hooks

- **Where a hook applies:** a hook registered on a router applies to that router's commands and every router below it. `--print-sql` above works for `db dump` and `db migrations up`, not for `cache clear`.
- **Same-name hooks:** a router's hook replaces a parent's hook with the same name, in the same position. That's how each router can have its own `--help`.
- **Opting out:** `Router(..., disable_hooks=["timing"])` removes an inherited hook from the router's whole subtree.
- **`include` paths** are relative to the router that registered the hook. From the `Cli`, use `"db::migrations::up"`; from `db`, use `"migrations::up"`.

### Organising a project

Define each router in its own module, and include them all in one place:

```
src/
├── routes/
│   ├── db.py          # router = Router("db", ...)
│   └── cache.py       # router = Router("cache", ...)
└── main.py            # cli = Cli(...); pycli.include_router(db.router); ...
```

Run it with `python3 -m src.main`.

## Errors and exit codes

`cli()` exits with the code returned by `pycli.run()`:

| Situation | Exit code |
|---|---|
| Success (or `--help`) | `0`, or the `int` your command returns |
| Unknown command or option | `2` |
| Invalid arguments or hook values | `2` |
| Your command raises an exception | `1` (Python traceback) |

![Unknown command](examples/images/router_unknown_command.png)

![Unknown option](examples/images/router_unknown_option.png)

Unknown options are only an error for strict commands, which is the default. A command registered with `strict=False` ignores them.

On the first run, `pycli.check()` validates the whole setup. It reports, for example, `include` entries that match no command, and `disable_hooks` names that don't exist. You can call it in a test to catch setup mistakes early.

## Testing your CLI

`pycli.run()` takes the arguments directly and returns the exit code instead of exiting, which makes commands easy to test:

```python
def test_greet(capsys) -> None:
    assert pycli.run(argv=["greet", "--name", "Ada", "--times", "2"]) == 0
    assert capsys.readouterr().out == "Hello, Ada!\nHello, Ada!\n"


def test_nested_command() -> None:
    assert pycli.run("db::migrations::up", ["--steps", "2"]) == 0


def test_setup() -> None:
    pycli.check()      # raises ValueError listing every setup problem
```

To mock a command, keep its signature. PyCli builds the command's flags from the signature, so a plain `MagicMock`, whose signature is `(*args, **kwargs)`, is rejected:

```python
from unittest.mock import create_autospec

mock = create_autospec(greet, side_effect=greet)
pycli.add_command(mock, "greet")
pycli.run(argv=["greet", "--name", "Ada"])
mock.assert_called_once_with(name="Ada", times=1, shout=False)
```