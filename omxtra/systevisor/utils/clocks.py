# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import time

from omcore.lite.abstract import Abstract


##


class Clock(Abstract):
    @abc.abstractmethod
    def monotonic(self) -> float:
        raise NotImplementedError

    @abc.abstractmethod
    def wall_time(self) -> float:
        raise NotImplementedError


class SystemClock(Clock):
    def monotonic(self) -> float:
        return time.monotonic()

    def wall_time(self) -> float:
        return time.time()
