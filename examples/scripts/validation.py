"""Arguments are typed: values are converted and checked before the command runs."""
from typing import Literal

from pycli.core.cli import Cli
from pycli.field import Field

cli = Cli("deployer", description="Deploy services to your environments.", version="1.0.0")


@cli.register_command(description="Deploy a service.")
def deploy(
    service: str = Field(description="Name of the service to deploy."),
    env: Literal["dev", "staging", "prod"] = Field("dev", description="Target environment.", aliases=["-e"]),
    replicas: int = Field(1, ge=1, le=20, description="Number of instances (1-20)."),
    tags: list[str] = Field([], description="Labels attached to the deployment."),
) -> None:
    print(f"Deploying {service} to {env} with {replicas} replica(s), tags: {', '.join(tags) or 'none'}")


if __name__ == "__main__":
    cli()