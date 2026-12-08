"""Every value arrives as a string; pydantic validators turn it into any type you need."""
from typing import Annotated

from pydantic import BaseModel, BeforeValidator

from pycli.core.cli import Cli
from pycli.field import Field


class Address(BaseModel):
    host: str
    port: int


def parse_address(value: object) -> object:
    """'10.0.0.1:5432' -> Address(host='10.0.0.1', port=5432). Dicts (e.g. from a file) pass through."""
    if not isinstance(value, str):
        return value
    host, sep, port = value.rpartition(":")
    if not sep or not port.isdigit():
        raise ValueError(f"expected HOST:PORT, got '{value}'")
    parts = host.split(".")
    if host != "localhost" and not (len(parts) == 4 and all(p.isdigit() and int(p) <= 255 for p in parts)):
        raise ValueError(f"'{host}' is not a valid IPv4 address")
    if not 0 < int(port) <= 65535:
        raise ValueError(f"'{port}' is not a valid port")
    return {"host": host, "port": int(port)}


AddressArg = Annotated[Address, BeforeValidator(parse_address)]

cli = Cli("dbtool", description="Database connection helper.", version="1.0.0")


@cli.register_command(description="Connect to a primary database and its replicas.")
def connect(
    primary: AddressArg = Field(description="Primary server, as HOST:PORT."),
    replicas: list[AddressArg] = Field([], description="Read replicas, as HOST:PORT."),
) -> None:
    print(f"Primary: {primary.host} on port {primary.port}")
    for replica in replicas:
        print(f"Replica: {replica.host} on port {replica.port}")


if __name__ == "__main__":
    cli()