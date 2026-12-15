# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..handoff.spi import HandoffParticipant
from .daemon import PosixProcessBootstrap
from .daemon import ProcessBootstrap
from .logging import ManagerLogging
from .notify import ServiceNotifier
from .notify import SystemdServiceNotifier
from .pidfile import PidFileManager
from .runtime import ManagerRuntime


##


def _platforms_inject_provide_logging() -> ManagerLogging:
    return ManagerLogging()


def _platforms_inject_provide_notifier() -> SystemdServiceNotifier:
    return SystemdServiceNotifier()


def bind_platforms() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind(PosixProcessBootstrap, singleton=True),
        inj.bind(ProcessBootstrap, to_key=PosixProcessBootstrap),
        inj.bind(_platforms_inject_provide_logging, singleton=True),
        inj.bind(PidFileManager, singleton=True),
        inj.bind(_platforms_inject_provide_notifier, singleton=True),
        inj.bind(ServiceNotifier, to_key=SystemdServiceNotifier),
        inj.bind(ManagerRuntime, singleton=True),
        inj.bind(HandoffParticipant, to_key=ManagerRuntime, array=True),
    ]
    return inj.as_bindings(*bindings)
