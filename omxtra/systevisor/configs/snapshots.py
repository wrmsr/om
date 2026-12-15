# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import hashlib
import json
import typing as ta

from ..utils.identities import InstanceId
from ..utils.identities import UnitName
from ..utils.identities import make_instance_id
from .marshal import marshal_config_obj
from .models import Config
from .models import UnitConfig
from .sources import ConfigProvenance


##


_CONFIG_SNAPSHOT_SCHEMA_VERSION = 1


@dc.dataclass(frozen=True)
class DesiredInstanceSpec:
    instance_id: InstanceId
    unit_name: UnitName
    slot: int
    spec_digest: str
    unit: UnitConfig


@dc.dataclass(frozen=True)
class ConfigSnapshot:
    snapshot_schema_version: int
    digest: str
    config: Config
    instances: ta.Mapping[InstanceId, DesiredInstanceSpec]
    source_paths: ta.Sequence[str]
    provenance: ta.Sequence[ConfigProvenance]
    raw_config: ta.Mapping[str, ta.Any] = dc.field(default_factory=dict)


def digest_config_object(value: ta.Any, value_type: ta.Any = None) -> str:
    marshaled = marshal_config_obj(value, value_type)
    encoded = json.dumps(
        marshaled,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        allow_nan=False,
    ).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def build_config_snapshot(
        config: Config,
        source_paths: ta.Sequence[str],
        provenance: ta.Sequence[ConfigProvenance],
        *,
        raw_config: ta.Optional[ta.Mapping[str, ta.Any]] = None,
) -> ConfigSnapshot:
    instances: ta.Dict[InstanceId, DesiredInstanceSpec] = {}
    for unit_name, unit in sorted(config.units.items()):
        spec_digest = digest_config_object(unit, UnitConfig)
        for slot in range(unit.replica_start, unit.replica_start + unit.replicas):
            instance_id = make_instance_id(unit_name, slot)
            instances[instance_id] = DesiredInstanceSpec(
                instance_id=instance_id,
                unit_name=UnitName(unit_name),
                slot=slot,
                spec_digest=spec_digest,
                unit=unit,
            )

    return ConfigSnapshot(
        snapshot_schema_version=_CONFIG_SNAPSHOT_SCHEMA_VERSION,
        digest=digest_config_object(config, Config),
        config=config,
        instances=instances,
        source_paths=tuple(source_paths),
        provenance=tuple(provenance),
        raw_config=dict(raw_config) if raw_config is not None else marshal_config_obj(config, Config),
    )
