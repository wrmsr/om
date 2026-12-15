# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..configs.participants import ConfigParticipant
from ..handoff.spi import HandoffParticipant
from .runtime import Scheduler
from .store import JsonScheduleStateStore
from .store import ScheduleStateStore


##


def bind_scheduling() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind(JsonScheduleStateStore, singleton=True),
        inj.bind(ScheduleStateStore, to_key=JsonScheduleStateStore),
        inj.bind(Scheduler, singleton=True),
        inj.bind(ConfigParticipant, to_key=Scheduler, array=True),
        inj.bind(HandoffParticipant, to_key=Scheduler, array=True),
    ]
    return inj.as_bindings(*bindings)
