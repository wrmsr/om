# @om-lite
# ruff: noqa: UP006 UP007 UP045
from ..configs.participants import ConfigParticipant
from ..configs.participants import ConfigPreparedChange
from ..configs.snapshots import ConfigSnapshot
from ..platforms.runtime import ManagerRuntime
from ..platforms.runtime import PreparedManagerRuntimeChange


##


class ManagerConfigPreparedChange(ConfigPreparedChange):
    def __init__(self, change: PreparedManagerRuntimeChange) -> None:
        super().__init__()

        self._change = change

    def commit(self) -> None:
        self._change.commit()

    def rollback(self) -> None:
        self._change.rollback()


class ManagerConfigParticipant(ConfigParticipant):
    def __init__(self, manager_runtime: ManagerRuntime) -> None:
        super().__init__()

        self._manager_runtime = manager_runtime

    @property
    def config_order(self) -> int:
        return 10

    def prepare(self, snapshot: ConfigSnapshot) -> ConfigPreparedChange:
        return ManagerConfigPreparedChange(self._manager_runtime.prepare(snapshot.config.manager))
