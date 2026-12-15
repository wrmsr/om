# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import typing as ta

from omcore.lite.marshal import ObjMarshalerManager
from omcore.lite.marshal import new_obj_marshaler_manager


##


@dc.dataclass(frozen=True)
class ObjMarshalerInstaller:
    fn: ta.Callable[[ObjMarshalerManager], None]


ObjMarshalerInstallers = ta.NewType('ObjMarshalerInstallers', ta.Sequence[ObjMarshalerInstaller])


def build_obj_marshaler_manager(installers: ta.Iterable[ObjMarshalerInstaller]) -> ObjMarshalerManager:
    manager = new_obj_marshaler_manager()
    for installer in installers:
        installer.fn(manager)
    return manager
