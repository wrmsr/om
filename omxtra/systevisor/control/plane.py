# @om-lite
# ruff: noqa: UP006 UP007 UP045
from ..configs.participants import ConfigParticipant
from ..configs.participants import ConfigPreparedChange
from ..configs.snapshots import ConfigSnapshot
from .http import HttpServer


##


class ControlPlane(ConfigParticipant):
    def __init__(self, http_server: HttpServer) -> None:
        super().__init__()

        self._http_server = http_server

    @property
    def config_order(self) -> int:
        return 70

    def prepare(self, snapshot: ConfigSnapshot) -> ConfigPreparedChange:
        return self._http_server.prepare_reconfigure(snapshot.config.api)

    def close(self) -> None:
        self._http_server.close()
