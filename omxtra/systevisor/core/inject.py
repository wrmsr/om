# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..handoff.spi import HandoffParticipant
from .engine import Engine


##


def bind_core() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind(Engine, singleton=True),
        inj.bind(HandoffParticipant, to_key=Engine, array=True),
    ]
    return inj.as_bindings(*bindings)
