"""Bring your own pydantic model: its validators run, and the command gets the validated object."""
from pydantic import BaseModel, computed_field, field_validator

from pycli.core.cli import Cli
from pycli.core.command import Model
from pycli.field import Field

cli = Cli("webserver", description="A tiny web server launcher.", version="1.0.0")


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


if __name__ == "__main__":
    cli()