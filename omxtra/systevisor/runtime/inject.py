# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.io.fdio.kqueue import KqueueFdioPoller
from omcore.io.fdio.manager import FdioManager
from omcore.io.fdio.pollers import FdioPoller
from omcore.io.fdio.pollers import PollFdioPoller
from omcore.io.fdio.pollers import SelectFdioPoller
from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..core.engine import Engine
from ..core.inject import bind_core
from ..handoff.spi import HandoffEventSink
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffSubprocessRunner
from ..utils.clocks import Clock
from ..utils.clocks import SystemClock
from .coordinator import RuntimeCoordinator
from .coordinator import RuntimeHandoffSubprocessRunner
from .emergencies import EmergencyStop
from .events import EventBus
from .health import FdioHealthProbeRunner
from .health import HealthProbeRunner
from .logs import ChildSyslogWriter
from .logs import LogManager
from .logs import PosixChildSyslogWriter
from .proc_spec import ChildModifier
from .proc_spec import ChildModifiers
from .processes import ChildPidProvider
from .processes import ProcessManager
from .processes import SystemChildPidProvider


##


def _runtime_inject_provide_process_manager(
        child_pid_provider: ChildPidProvider,
        child_modifiers: ChildModifiers,
        engine: Engine,
) -> ProcessManager:
    return ProcessManager(
        child_pid_provider=child_pid_provider,
        child_modifiers=child_modifiers,
        engine=engine,
    )


def _runtime_inject_provide_event_bus() -> EventBus:
    return EventBus()


def _runtime_inject_provide_log_manager(
        event_bus: EventBus,
        clock: Clock,
        syslog_writer: ChildSyslogWriter,
) -> LogManager:
    return LogManager(event_bus, clock, syslog_writer)


def _runtime_inject_provide_emergency_stop(
        process_manager: ProcessManager,
        clock: Clock,
) -> EmergencyStop:
    return EmergencyStop(process_manager, clock)


def bind_runtime() -> InjectorBindings:
    poller_type = ta.cast(ta.Type[FdioPoller], next(filter(None, (
        KqueueFdioPoller,
        PollFdioPoller,
        SelectFdioPoller,
    ))))
    bindings: ta.List[InjectorBindingOrBindings] = [
        bind_core(),
        inj.bind(poller_type, key=FdioPoller, singleton=True),
        inj.bind(FdioManager, singleton=True),

        inj.bind(SystemClock, singleton=True),
        inj.bind(Clock, to_key=SystemClock),

        inj.bind_array(ChildModifier),
        inj.bind_array_type(ChildModifier, ChildModifiers),
        inj.bind(SystemChildPidProvider, singleton=True),
        inj.bind(ChildPidProvider, to_key=SystemChildPidProvider),
        inj.bind(_runtime_inject_provide_process_manager, singleton=True),
        inj.bind(HandoffParticipant, to_key=ProcessManager, array=True),

        inj.bind(_runtime_inject_provide_event_bus, singleton=True),
        inj.bind(HandoffEventSink, to_key=EventBus),
        inj.bind(HandoffParticipant, to_key=EventBus, array=True),

        inj.bind(PosixChildSyslogWriter, singleton=True),
        inj.bind(ChildSyslogWriter, to_key=PosixChildSyslogWriter),
        inj.bind(_runtime_inject_provide_log_manager, singleton=True),
        inj.bind(HandoffParticipant, to_key=LogManager, array=True),

        inj.bind(FdioHealthProbeRunner, singleton=True),
        inj.bind(HealthProbeRunner, to_key=FdioHealthProbeRunner),
        inj.bind(HandoffParticipant, to_key=FdioHealthProbeRunner, array=True),

        inj.bind(RuntimeCoordinator, singleton=True),
        inj.bind(HandoffParticipant, to_key=RuntimeCoordinator, array=True),
        inj.bind(RuntimeHandoffSubprocessRunner, singleton=True),
        inj.bind(HandoffSubprocessRunner, to_key=RuntimeHandoffSubprocessRunner),

        inj.bind(_runtime_inject_provide_emergency_stop, singleton=True),
    ]
    return inj.as_bindings(*bindings)
