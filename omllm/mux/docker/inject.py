from omcore import inject as inj

from .runner import ContainerManager
from .runner import DockerCli
from .runner import SubprocessDockerCli


##


def bind_docker() -> inj.Elements:
    return inj.as_elements(
        inj.bind(SubprocessDockerCli, singleton=True),
        inj.bind(DockerCli, to_key=SubprocessDockerCli),
        inj.bind(ContainerManager, singleton=True),
    )
