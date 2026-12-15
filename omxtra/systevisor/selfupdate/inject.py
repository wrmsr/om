# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..configs.participants import ConfigParticipant
from .manager import SelfUpdateManager
from .models import PosixSelfUpdateExecBackend
from .models import SelfUpdateExecBackend


##


def bind_self_update() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind(PosixSelfUpdateExecBackend, singleton=True),
        inj.bind(SelfUpdateExecBackend, to_key=PosixSelfUpdateExecBackend),
        inj.bind(SelfUpdateManager, singleton=True),
        inj.bind(ConfigParticipant, to_key=SelfUpdateManager, array=True),
    ]
    return inj.as_bindings(*bindings)
