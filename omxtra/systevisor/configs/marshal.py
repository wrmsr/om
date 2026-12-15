# @om-lite
# ruff: noqa: UP006 UP007 UP045
import enum
import typing as ta

from omcore.lite.marshal import ObjMarshalContext
from omcore.lite.marshal import ObjMarshaler
from omcore.lite.marshal import ObjMarshalerManager
from omcore.lite.marshal import new_obj_marshaler_manager

from ..utils.marshal import ObjMarshalerInstaller
from .models import DependencyCondition
from .models import DependencyFollow
from .models import HealthProbeKind
from .models import HealthRecovery
from .models import HealthRole
from .models import OutputMode
from .models import RequirementConfig
from .models import RestartMode
from .models import ScheduleActionKind
from .models import ScheduleConcurrencyPolicy
from .models import ScheduleMissedPolicy
from .models import ScheduleTargetKind
from .models import SignalScope
from .models import StdinMode
from .models import UnitKind


ConfigEnum = ta.TypeVar('ConfigEnum', bound=enum.Enum)


##


class ConfigEnumObjMarshaler(ObjMarshaler):
    def __init__(self, enum_type: ta.Type[ConfigEnum]) -> None:
        super().__init__()

        self._enum_type = enum_type

    def marshal(self, value: ta.Any, context: ObjMarshalContext) -> ta.Any:
        return value.value

    def unmarshal(self, value: ta.Any, context: ObjMarshalContext) -> ta.Any:
        if not isinstance(value, str):
            raise TypeError(value)
        try:
            return self._enum_type(value)
        except ValueError:
            try:
                return self._enum_type.__members__[value.upper()]
            except KeyError as exc:
                raise ValueError(f'invalid {self._enum_type.__name__}: {value!r}') from exc


class ConfigRequirementObjMarshaler(ObjMarshaler):
    """
    A requirement is written either as its bare condition or, to say more, as an object. The bare form stays the
    canonical one whenever it says everything, so a config that follows nothing marshals - and digests - as it did
    before requirements could carry anything else.
    """

    def marshal(self, value: ta.Any, context: ObjMarshalContext) -> ta.Any:
        condition = context.manager.marshal_obj(value.condition, DependencyCondition)
        if not value.follow:
            return condition
        return {
            'condition': condition,
            'follow': [context.manager.marshal_obj(item, DependencyFollow) for item in value.follow],
        }

    def unmarshal(self, value: ta.Any, context: ObjMarshalContext) -> ta.Any:
        if isinstance(value, str):
            value = {'condition': value}
        if not isinstance(value, ta.Mapping):
            raise TypeError(value)
        unknown = sorted(set(value) - {'condition', 'follow'})
        if unknown:
            raise ValueError(f'unknown requirement field(s): {", ".join(map(str, unknown))}')
        if 'condition' not in value:
            raise ValueError('a requirement needs a condition')
        raw_follow = value.get('follow', ())
        if isinstance(raw_follow, str) or not isinstance(raw_follow, ta.Sequence):
            raise TypeError(raw_follow)
        follow: ta.Set[DependencyFollow] = {
            context.manager.unmarshal_obj(item, DependencyFollow)
            for item in raw_follow
        }
        return RequirementConfig(
            condition=context.manager.unmarshal_obj(value['condition'], DependencyCondition),
            follow=tuple(item for item in DependencyFollow if item in follow),
        )


_CONFIG_ENUM_TYPES = (
    DependencyCondition,
    DependencyFollow,
    HealthProbeKind,
    HealthRecovery,
    HealthRole,
    OutputMode,
    RestartMode,
    ScheduleActionKind,
    ScheduleConcurrencyPolicy,
    ScheduleMissedPolicy,
    ScheduleTargetKind,
    SignalScope,
    StdinMode,
    UnitKind,
)


def install_config_marshalers(manager: ObjMarshalerManager) -> None:
    for enum_type in _CONFIG_ENUM_TYPES:
        manager.set_obj_marshaler(enum_type, ConfigEnumObjMarshaler(enum_type))
    manager.set_obj_marshaler(RequirementConfig, ConfigRequirementObjMarshaler())


def build_config_marshaler_manager() -> ObjMarshalerManager:
    manager = new_obj_marshaler_manager()
    install_config_marshalers(manager)
    return manager


CONFIG_MARSHALER_INSTALLER = ObjMarshalerInstaller(install_config_marshalers)

_CONFIG_OBJ_MARSHALER_MANAGER: ObjMarshalerManager = build_config_marshaler_manager()


def marshal_config_obj(value: ta.Any, value_type: ta.Any = None) -> ta.Any:
    return _CONFIG_OBJ_MARSHALER_MANAGER.marshal_obj(value, value_type)


def unmarshal_config_obj(value: ta.Any, value_type: ta.Type[ConfigEnum]) -> ConfigEnum:
    return _CONFIG_OBJ_MARSHALER_MANAGER.unmarshal_obj(value, value_type)


def unmarshal_config(value: ta.Any, value_type: ta.Type[ta.Any]) -> ta.Any:
    return _CONFIG_OBJ_MARSHALER_MANAGER.unmarshal_obj(value, value_type)
