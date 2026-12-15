# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..utils.cron import CronError
from ..utils.cron import parse_cron
from ..utils.identities import is_valid_name
from .diagnostics import ConfigDiagnostic
from .models import Config
from .models import ScheduleActionKind
from .models import ScheduleTargetKind
from .validation_common import find_dependency_cycles
from .validation_common import validation_error
from .validation_manager import validate_manager_and_api
from .validation_units import validate_units


##


def _validate_collections(config: Config) -> ta.List[ConfigDiagnostic]:
    errors: ta.List[ConfigDiagnostic] = []
    for collection_name, collection in config.collections.items():
        collection_path = ('collections', collection_name)
        if not is_valid_name(collection_name):
            errors.append(validation_error(
                'invalid_collection_name',
                f'invalid collection name: {collection_name!r}',
                *collection_path,
            ))
        if not collection.units:
            errors.append(validation_error(
                'empty_collection',
                'collections must contain at least one unit',
                *collection_path,
                'units',
            ))
        if len(set(collection.units)) != len(collection.units):
            errors.append(validation_error(
                'duplicate_collection_unit',
                'collection unit names must be unique',
                *collection_path,
                'units',
            ))
        for unit_name in collection.units:
            if unit_name not in config.units:
                errors.append(validation_error(
                    'unknown_collection_unit',
                    f'unknown collection unit: {unit_name!r}',
                    *collection_path,
                    'units',
                ))
    return errors


def _validate_schedules(config: Config) -> ta.List[ConfigDiagnostic]:
    errors: ta.List[ConfigDiagnostic] = []
    instance_ids = {
        f'{unit_name}:{replica}'
        for unit_name, unit in config.units.items()
        if 1 <= unit.replicas <= 10_000 and unit.replica_start >= 0
        for replica in range(unit.replica_start, unit.replica_start + unit.replicas)
    }
    for schedule_name, schedule in config.schedules.items():
        schedule_path = ('schedules', schedule_name)
        if not is_valid_name(schedule_name):
            errors.append(validation_error(
                'invalid_schedule_name',
                f'invalid schedule name: {schedule_name!r}',
                *schedule_path,
            ))
        try:
            # Parsing accepts dates that never occur, such as the 31st of February.
            parse_cron(schedule.cron).next_after(0.)
        except CronError as exc:
            errors.append(validation_error(
                'invalid_cron',
                str(exc),
                *schedule_path,
                'cron',
            ))
        if schedule.timezone != 'UTC':
            errors.append(validation_error(
                'unsupported_schedule_timezone',
                'the initial scheduler supports only UTC',
                *schedule_path,
                'timezone',
            ))
        if schedule.max_catch_up < 1:
            errors.append(validation_error(
                'invalid_schedule_catch_up',
                'schedule max_catch_up must be positive',
                *schedule_path,
                'max_catch_up',
            ))
        action = schedule.action
        if action.kind is ScheduleActionKind.SHUTDOWN:
            if action.target_kind is not None or action.target is not None:
                errors.append(validation_error(
                    'invalid_schedule_shutdown_target',
                    'shutdown schedule actions may not have a target',
                    *schedule_path,
                    'action',
                ))
            continue
        if action.target_kind is None or action.target is None:
            errors.append(validation_error(
                'missing_schedule_target',
                'non-shutdown schedule actions require target_kind and target',
                *schedule_path,
                'action',
            ))
            continue
        if (
                action.kind is ScheduleActionKind.RESTART and
                action.target_kind is ScheduleTargetKind.COLLECTION
        ):
            errors.append(validation_error(
                'unsupported_schedule_action',
                'collection restart is not supported; schedule an instance or unit restart',
                *schedule_path,
                'action',
            ))
        targets = (
            config.units if action.target_kind is ScheduleTargetKind.UNIT else
            config.collections if action.target_kind is ScheduleTargetKind.COLLECTION else
            instance_ids
        )
        if action.target not in targets:
            errors.append(validation_error(
                'unknown_schedule_target',
                f'unknown schedule target: {action.target!r}',
                *schedule_path,
                'action',
                'target',
            ))
    return errors


def validate_config(config: Config) -> ta.Sequence[ConfigDiagnostic]:
    errors: ta.List[ConfigDiagnostic] = []
    errors.extend(validate_manager_and_api(config))
    errors.extend(validate_units(config))
    errors.extend(_validate_collections(config))
    errors.extend(_validate_schedules(config))

    for cycle in find_dependency_cycles(config):
        errors.append(validation_error(
            'dependency_cycle',
            f'dependency ordering cycle: {" -> ".join(cycle)}',
            'units',
        ))

    return tuple(errors)
