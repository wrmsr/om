# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import Injector
from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..control.inject import ControlBootstrapConfig
from ..control.inject import bind_control
from ..platforms.inject import bind_platforms
from ..resources.inject import bind_resources
from ..runtime.inject import bind_runtime
from ..selfupdate.inject import bind_self_update


##


def bind_app(bootstrap: ControlBootstrapConfig) -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        bind_platforms(),
        bind_resources(),
        bind_runtime(),
        bind_self_update(),
        bind_control(bootstrap),
    ]
    return inj.as_bindings(*bindings)


def create_app_injector(bootstrap: ControlBootstrapConfig) -> Injector:
    return inj.create_injector(bind_app(bootstrap))
