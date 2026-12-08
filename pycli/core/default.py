from typing import Protocol
from pydantic import BaseModel
from rich.console import Console
from typing import Dict, Type
from pycli.core.command import CommandInfo
from pycli.field import Field
from pycli.utils.render import render_router_help, render_version


class RouterInfo(Protocol):
    """What a router's default command needs to know about it. `Router` matches this."""

    @property
    def name(self) -> str: ...

    @property
    def description(self) -> str | None: ...

    @property
    def console(self) -> Console: ...

    def commands(self) -> Dict[str, CommandInfo]: ...

    def routers(self) -> "Dict[str, RouterInfo]": ...

    def get_default_command(self) -> CommandInfo: ...

    def global_options(self) -> Type[BaseModel]: ...

    def display_prog(self) -> str: ...


class CliInfo(RouterInfo, Protocol):
    """RouterInfo plus the version. `Cli` matches this."""

    @property
    def version(self) -> str: ...


class RouterDefaultCommand:
    """Runs when a router is called without a command (`app files`): shows the router's help."""

    def __init__(self, router: RouterInfo) -> None:
        self.router = router

    def __call__(
        self,
        help: bool = Field(False, description="Displays help about this group.", aliases=["-h"]),
    ) -> None:
        self.display_help()

    def display_help(self) -> None:
        self.router.console.print(self._render_help(version=None))

    def _render_help(self, version: str | None) -> object:
        
        return render_router_help(
            name=self.router.name,
            description=self.router.description,
            commands=self.router.commands(),
            routers={name: r.description for name, r in self.router.routers().items()},
            options_model=self.router.get_default_command().pydantic_model,
            prog=self.router.display_prog(),
            global_options=self.router.global_options(),
            version=version,
        )


class DefaultCommand(RouterDefaultCommand):
    """Runs when the CLI is called without a command: `--version`, `--help`, or nothing at all."""

    router: CliInfo

    def __init__(self, cli: CliInfo) -> None:
        super().__init__(cli)
        self.cli = cli

    def __call__(  # type: ignore[override]
        self,
        version: bool = Field(False, description="Displays the CLI's version.", aliases=["-v"]),
        help: bool = Field(False, description="Displays help about the CLI.", aliases=["-h"]),
    ) -> None:
        
        if version:
            self.display_version()
            return

        self.display_help()

    def display_help(self) -> None:
        self.cli.console.print(self._render_help(version=self.cli.version))

    def display_version(self) -> None:
        self.cli.console.print(render_version(self.cli.name, self.cli.version))