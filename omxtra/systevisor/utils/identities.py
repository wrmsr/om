# @om-lite
# ruff: noqa: UP006 UP007 UP045
import re
import typing as ta


UnitName = ta.NewType('UnitName', str)
CollectionName = ta.NewType('CollectionName', str)
InstanceId = ta.NewType('InstanceId', str)
RunId = ta.NewType('RunId', int)
HealthCheckId = ta.NewType('HealthCheckId', int)


##


_IDENTITIES_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')


def is_valid_name(value: str) -> bool:
    return bool(_IDENTITIES_NAME_RE.fullmatch(value))


def has_nul(value: str) -> bool:
    return '\x00' in value


def make_instance_id(unit_name: str, slot: int) -> InstanceId:
    if not is_valid_name(unit_name):
        raise ValueError(unit_name)
    if slot < 0:
        raise ValueError(slot)
    return InstanceId(f'{unit_name}:{slot}')
