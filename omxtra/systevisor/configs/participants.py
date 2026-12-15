# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import typing as ta

from omcore.lite.abstract import Abstract

from .snapshots import ConfigSnapshot


##


class ConfigPreparedChange(Abstract):
    @abc.abstractmethod
    def commit(self) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def rollback(self) -> None:
        raise NotImplementedError


class ConfigParticipant(Abstract):
    @property
    def config_order(self) -> int:
        return 50

    @abc.abstractmethod
    def prepare(self, snapshot: ConfigSnapshot) -> ConfigPreparedChange:
        raise NotImplementedError


ConfigParticipants = ta.NewType('ConfigParticipants', ta.Sequence[ConfigParticipant])


class ConfigParticipantsProvider:
    def __init__(self, fn: ta.Callable[[], ConfigParticipants]) -> None:
        super().__init__()

        self._fn = fn

    def __call__(self) -> ConfigParticipants:
        return self._fn()
