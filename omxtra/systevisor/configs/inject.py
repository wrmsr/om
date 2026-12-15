# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj
from omcore.lite.marshal import ObjMarshalerManager

from ..utils.marshal import ObjMarshalerInstaller
from ..utils.marshal import ObjMarshalerInstallers
from ..utils.marshal import build_obj_marshaler_manager
from .compiling import ConfigCompiler
from .compiling import DefaultConfigCompiler
from .marshal import CONFIG_MARSHALER_INSTALLER
from .participants import ConfigParticipant
from .participants import ConfigParticipants
from .participants import ConfigParticipantsProvider
from .sources import ConfigSourceLoader
from .sources import FileConfigSourceLoader


##


def _configs_inject_provide_participants(participants: ConfigParticipants) -> ConfigParticipants:
    return participants


def _configs_inject_provide_marshaler_manager(installers: ObjMarshalerInstallers) -> ObjMarshalerManager:
    return build_obj_marshaler_manager(installers)


def bind_configs() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind(FileConfigSourceLoader, singleton=True),
        inj.bind(ConfigSourceLoader, to_key=FileConfigSourceLoader),
        inj.bind(DefaultConfigCompiler, singleton=True),
        inj.bind(ConfigCompiler, to_key=DefaultConfigCompiler),
        inj.bind_array(ObjMarshalerInstaller),
        inj.bind_array_type(ObjMarshalerInstaller, ObjMarshalerInstallers),
        inj.bind(CONFIG_MARSHALER_INSTALLER, key=ObjMarshalerInstaller, array=True),
        inj.bind(_configs_inject_provide_marshaler_manager, singleton=True),
        inj.bind_array(ConfigParticipant),
        inj.bind_array_type(ConfigParticipant, ConfigParticipants),
        inj.bind_factory(_configs_inject_provide_participants, ConfigParticipantsProvider),
    ]
    return inj.as_bindings(*bindings)
