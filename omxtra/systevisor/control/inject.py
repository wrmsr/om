# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..configs.compiling import ConfigCompiler
from ..configs.inject import bind_configs
from ..configs.participants import ConfigParticipant
from ..configs.participants import ConfigParticipantsProvider
from ..handoff.inject import bind_handoff
from ..handoff.spi import HandoffOperationSink
from ..handoff.spi import HandoffParticipant
from ..runtime.coordinator import RuntimeCoordinator
from ..scheduling.inject import bind_scheduling
from ..scheduling.sink import ScheduleTriggerSink
from ..utils.clocks import Clock
from .api import ApiApplication
from .configs import ConfigController
from .http import HttpServer
from .jsoncodec import JsonCodec
from .manager import ManagerConfigParticipant
from .operations import OperationStore
from .plane import ControlPlane
from .service import ControlService


##


@dc.dataclass(frozen=True)
class ControlBootstrapConfig:
    paths: ta.Sequence[str]
    recursive: bool = False
    state_directory: ta.Optional[str] = None


def _control_inject_provide_config_controller(
        compiler: ConfigCompiler,
        coordinator: RuntimeCoordinator,
        clock: Clock,
        json_codec: JsonCodec,
        bootstrap: ControlBootstrapConfig,
        participants_provider: ConfigParticipantsProvider,
) -> ConfigController:
    return ConfigController(
        compiler,
        coordinator,
        clock,
        json_codec,
        bootstrap.paths,
        recursive=bootstrap.recursive,
        state_directory=bootstrap.state_directory,
        participants_provider=participants_provider,
    )


def bind_control(bootstrap: ControlBootstrapConfig) -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        bind_configs(),
        bind_handoff(),
        bind_scheduling(),
        inj.bind(bootstrap),
        inj.bind(JsonCodec, singleton=True),
        inj.bind(_control_inject_provide_config_controller, singleton=True),
        inj.bind(HandoffParticipant, to_key=ConfigController, array=True),
        inj.bind(ManagerConfigParticipant, singleton=True),
        inj.bind(ConfigParticipant, to_key=ManagerConfigParticipant, array=True),
        inj.bind(OperationStore, singleton=True),
        inj.bind(HandoffOperationSink, to_key=OperationStore),
        inj.bind(HandoffParticipant, to_key=OperationStore, array=True),
        inj.bind(ControlService, singleton=True),
        inj.bind(ScheduleTriggerSink, to_key=ControlService),
        inj.bind(ApiApplication, singleton=True),
        inj.bind(HttpServer, singleton=True),
        inj.bind(HandoffParticipant, to_key=HttpServer, array=True),
        inj.bind(ControlPlane, singleton=True),
        inj.bind(ConfigParticipant, to_key=ControlPlane, array=True),
    ]
    return inj.as_bindings(*bindings)
