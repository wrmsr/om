# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from .spi import HandoffParticipant
from .spi import HandoffParticipants


##


class HandoffParticipantsProvider:
    def __init__(self, fn: ta.Callable[[], HandoffParticipants]) -> None:
        super().__init__()

        self._fn = fn

    def __call__(self) -> HandoffParticipants:
        return self._fn()


def _handoff_inject_provide_participants(participants: HandoffParticipants) -> HandoffParticipants:
    return participants


def bind_handoff() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind_array(HandoffParticipant),
        inj.bind_array_type(HandoffParticipant, HandoffParticipants),
        inj.bind_factory(_handoff_inject_provide_participants, HandoffParticipantsProvider),
    ]
    return inj.as_bindings(*bindings)
