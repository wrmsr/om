from ..docker.runner import ContainerManager
from ..docker.runner import DockerCli
from ..hub.drivers import DriverCallbacks
from ..hub.drivers import DriverFactory
from ..hub.drivers import SessionDriver
from ..types.errors import DriverError
from ..types.specs import AcpDriverConfig
from ..types.specs import SessionSpec
from ..types.specs import TuiDriverConfig
from .acp.driver import AcpSessionDriver
from .tui.driver import TuiSessionDriver


##


class StandardDriverFactory(DriverFactory):
    """Dispatches `SessionSpec` to `AcpSessionDriver` or `TuiSessionDriver` (tmux or PTY)."""

    def __init__(
            self,
            *,
            container_manager: ContainerManager | None = None,
            docker_cli: DockerCli | None = None,
    ) -> None:
        super().__init__()

        self._docker_cli = docker_cli
        self._container_manager = container_manager if container_manager is not None else ContainerManager(docker_cli)

    def create(
            self,
            session_id: str,
            spec: SessionSpec,
            callbacks: DriverCallbacks,
    ) -> SessionDriver:
        if isinstance(spec.driver, AcpDriverConfig):
            return AcpSessionDriver(
                session_id=session_id,
                spec=spec,
                callbacks=callbacks,
                container_manager=self._container_manager,
            )

        if isinstance(spec.driver, TuiDriverConfig):
            return TuiSessionDriver(
                session_id=session_id,
                spec=spec,
                callbacks=callbacks,
                container_manager=self._container_manager,
                docker_cli=self._docker_cli,
            )

        raise DriverError(f'Unsupported driver config: {type(spec.driver).__name__}')
