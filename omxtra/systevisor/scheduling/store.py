# @om-lite
# ruff: noqa: UP006 UP007 UP017 UP045
import abc
import dataclasses as dc
import datetime
import json
import math
import os
import os.path
import typing as ta

from omcore.lite.abstract import Abstract

from ..utils.io import atomic_write_text


##


_SCHEDULER_STATE_SCHEMA_VERSION = 1


@dc.dataclass(frozen=True)
class SchedulePersistentState:
    fingerprint: str
    last_due_wall_time: float
    last_fired_wall_time: ta.Optional[float] = None
    fire_count: int = 0
    skip_count: int = 0


def _schedule_store_valid_wall_time(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError(f'non-finite schedule wall time: {value!r}')
    try:
        dt = datetime.datetime.fromtimestamp(math.floor(value), datetime.timezone.utc)
    except (OverflowError, OSError, ValueError) as exc:
        raise ValueError(f'out-of-range schedule wall time: {value!r}') from exc
    if dt.year < 1970 or dt.year > 9990:
        raise ValueError(f'out-of-range schedule wall time year {dt.year}: {value!r}')
    return value


class ScheduleStateStore(Abstract):
    @abc.abstractmethod
    def load(self, path: str) -> ta.Mapping[str, SchedulePersistentState]:
        raise NotImplementedError

    @abc.abstractmethod
    def save(self, path: str, states: ta.Mapping[str, SchedulePersistentState]) -> None:
        raise NotImplementedError

    def discard(self, path: str) -> ta.Optional[str]:
        """Sets aside state which could not be loaded, returning where it went if it was kept."""

        return None


class JsonScheduleStateStore(ScheduleStateStore):
    def discard(self, path: str) -> ta.Optional[str]:
        discarded_path = f'{path}.damaged'
        try:
            os.replace(path, discarded_path)
        except OSError:
            return None
        return discarded_path

    def load(self, path: str) -> ta.Mapping[str, SchedulePersistentState]:
        try:
            with open(path, encoding='utf-8') as state_file:
                value = json.load(state_file)
        except FileNotFoundError:
            return {}
        if not isinstance(value, dict) or value.get('schema_version') != _SCHEDULER_STATE_SCHEMA_VERSION:
            raise ValueError('invalid schedule state schema')
        raw_states = value.get('schedules')
        if not isinstance(raw_states, dict):
            raise TypeError('invalid schedule state mapping')
        states: ta.Dict[str, SchedulePersistentState] = {}
        for name, raw_state in raw_states.items():
            if not isinstance(name, str) or not isinstance(raw_state, dict):
                raise TypeError('invalid schedule state record')
            raw_last_due = raw_state['last_due_wall_time']
            if isinstance(raw_last_due, bool) or not isinstance(raw_last_due, (int, float)):
                raise TypeError('invalid schedule last_due_wall_time')
            last_due = _schedule_store_valid_wall_time(float(raw_last_due))
            raw_last_fired = raw_state.get('last_fired_wall_time')
            if raw_last_fired is None:
                last_fired = None
            elif isinstance(raw_last_fired, bool) or not isinstance(raw_last_fired, (int, float)):
                raise TypeError('invalid schedule last_fired_wall_time')
            else:
                last_fired = _schedule_store_valid_wall_time(float(raw_last_fired))
            raw_fire_count = raw_state.get('fire_count', 0)
            raw_skip_count = raw_state.get('skip_count', 0)
            if isinstance(raw_fire_count, bool) or not isinstance(raw_fire_count, int) or raw_fire_count < 0:
                raise ValueError('invalid schedule fire_count')
            if isinstance(raw_skip_count, bool) or not isinstance(raw_skip_count, int) or raw_skip_count < 0:
                raise ValueError('invalid schedule skip_count')
            states[name] = SchedulePersistentState(
                fingerprint=str(raw_state['fingerprint']),
                last_due_wall_time=last_due,
                last_fired_wall_time=last_fired,
                fire_count=raw_fire_count,
                skip_count=raw_skip_count,
            )
        return states

    def save(self, path: str, states: ta.Mapping[str, SchedulePersistentState]) -> None:
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, mode=0o700, exist_ok=True)
        value = {
            'schema_version': _SCHEDULER_STATE_SCHEMA_VERSION,
            'schedules': {
                name: dc.asdict(state)
                for name, state in sorted(states.items())
            },
        }
        payload = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n'
        atomic_write_text(path, payload, mode=0o600, make_dirs=False, fsync_dir=True)
