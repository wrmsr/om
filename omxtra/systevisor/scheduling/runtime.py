# @om-lite
# ruff: noqa: UP006 UP007 UP037 UP045
import dataclasses as dc
import enum
import hashlib
import math
import os.path
import typing as ta

from omcore.io.fdio.handlers import FdioHandler
from omcore.io.fdio.manager import FdioManager
from omcore.logs.modules import get_module_logger

from ..configs.models import ScheduleConcurrencyPolicy
from ..configs.models import ScheduleConfig
from ..configs.models import ScheduleMissedPolicy
from ..configs.participants import ConfigParticipant
from ..configs.participants import ConfigPreparedChange
from ..configs.snapshots import ConfigSnapshot
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..runtime.events import EventBus
from ..utils.clocks import Clock
from ..utils.cron import CronError
from ..utils.cron import CronExpression
from ..utils.cron import parse_cron
from .sink import ScheduleTriggerSink
from .store import SchedulePersistentState
from .store import ScheduleStateStore


##


_SCHEDULER_LOG = get_module_logger(globals())

_SCHEDULER_WALL_RECHECK_SECS = 60.

# Past this many missed occurrences they stop being counted one by one: the backlog is known to be at least this deep,
# and what to fire is worked out from the present instead of by walking up to it.
_SCHEDULER_MAX_DUE_COUNT = 1000

# The wall clock moving backwards by no more than this is waited out, so nothing fires twice. Anything larger is taken
# to be a correction and schedules carry on from the new time. Vixie cron draws the same line in the same place.
_SCHEDULER_CLOCK_STEP_TOLERANCE_SECS = 3. * 60. * 60.


class ScheduleEventKind(enum.Enum):
    FIRED = 'fired'
    SKIPPED = 'skipped'


@dc.dataclass(frozen=True)
class ScheduleEvent:
    kind: ScheduleEventKind
    schedule_name: str
    scheduled_wall_time: float
    operation_id: ta.Optional[str] = None
    reason: ta.Optional[str] = None


@dc.dataclass()
class ScheduleState:
    name: str
    config: ScheduleConfig
    fingerprint: str
    last_due_wall_time: float
    next_due_wall_time: float
    last_fired_wall_time: ta.Optional[float] = None
    last_operation_id: ta.Optional[str] = None
    fire_count: int = 0
    skip_count: int = 0

    def persistent(self) -> SchedulePersistentState:
        return SchedulePersistentState(
            fingerprint=self.fingerprint,
            last_due_wall_time=self.last_due_wall_time,
            last_fired_wall_time=self.last_fired_wall_time,
            fire_count=self.fire_count,
            skip_count=self.skip_count,
        )


def schedule_fingerprint(config: ScheduleConfig) -> str:
    action = config.action
    source = '|'.join((
        config.cron,
        config.timezone,
        config.missed.value,
        str(config.max_catch_up),
        config.concurrency.value,
        action.kind.value,
        action.target_kind.value if action.target_kind is not None else '',
        action.target or '',
    ))
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


class PreparedSchedulerChange(ConfigPreparedChange):
    def __init__(
            self,
            scheduler: 'Scheduler',
            states: ta.Mapping[str, ScheduleState],
            crons: ta.Mapping[str, CronExpression],
            state_path: ta.Optional[str],
            load_error: ta.Optional[str] = None,
    ) -> None:
        super().__init__()

        self._scheduler = scheduler
        self._states = states
        self._crons = crons
        self._state_path = state_path
        self._load_error = load_error
        self._finished = False

    def commit(self) -> None:
        if self._finished:
            raise RuntimeError('scheduler change is already finished')
        self._scheduler._commit(self._states, self._crons, self._state_path, self._load_error)  # noqa: SLF001
        self._finished = True

    def rollback(self) -> None:
        self._finished = True


class Scheduler(FdioHandler, ConfigParticipant, HandoffParticipant):
    def __init__(
            self,
            trigger_sink: ScheduleTriggerSink,
            operations_clock: Clock,
            fdio_manager: FdioManager,
            event_bus: EventBus,
            state_store: ScheduleStateStore,
            *,
            wall_recheck_secs: float = _SCHEDULER_WALL_RECHECK_SECS,
    ) -> None:
        super().__init__()

        self._trigger_sink = trigger_sink
        self._clock = operations_clock
        self._event_bus = event_bus
        self._state_store = state_store
        self._wall_recheck_secs = wall_recheck_secs
        self._states: ta.Dict[str, ScheduleState] = {}
        self._crons: ta.Dict[str, CronExpression] = {}
        self._state_path: ta.Optional[str] = None
        self._state_directory_override: ta.Optional[str] = None
        self._recheck_deadline: ta.Optional[float] = None
        self._quiesced = False
        self._handoff_persisted: ta.Optional[ta.Mapping[str, SchedulePersistentState]] = None
        self._closed = False
        fdio_manager.register(self)

    @property
    def config_order(self) -> int:
        return 60

    @property
    def handoff_section(self) -> str:
        return 'scheduler'

    @property
    def handoff_order(self) -> int:
        return 85

    @property
    def handoff_critical(self) -> bool:
        return False

    @property
    def states(self) -> ta.Mapping[str, ScheduleState]:
        return self._states

    def fd(self) -> int:
        return -1

    def set_state_directory_override(self, state_directory: ta.Optional[str]) -> None:
        if self._states:
            raise RuntimeError('scheduler state directory override must be set before configuration')
        self._state_directory_override = state_directory

    @property
    def closed(self) -> bool:
        return self._closed

    def _persistent_states(self) -> ta.Mapping[str, SchedulePersistentState]:
        return {name: state.persistent() for name, state in self._states.items()}

    def _next_after_safe(self, cron: CronExpression, wall_time: float, baseline: float) -> ta.Tuple[float, float]:
        try:
            return wall_time, cron.next_after(wall_time)
        except CronError:
            return baseline, cron.next_after(baseline)

    def prepare(self, snapshot: ConfigSnapshot) -> ConfigPreparedChange:
        state_directory = (
            self._state_directory_override
            if self._state_directory_override is not None else
            snapshot.config.manager.state_directory
        )
        state_path = os.path.join(state_directory, 'schedules.json') if state_directory is not None else None
        persisted: ta.Mapping[str, SchedulePersistentState] = {}
        load_error: ta.Optional[str] = None
        if self._states:
            persisted = self._persistent_states()
        elif self._handoff_persisted is not None:
            persisted = self._handoff_persisted
        elif state_path is not None:
            try:
                persisted = self._state_store.load(state_path)
            except Exception as exc:  # noqa: BLE001
                # What the schedules last did is worth keeping but not worth refusing to start every unit over. They
                # begin again from now, and the state that could not be read is set aside when this is committed.
                load_error = f'{type(exc).__name__}: {exc}'
        now = self._clock.wall_time()
        baseline = math.floor(now / 60.) * 60.
        states: ta.Dict[str, ScheduleState] = {}
        crons: ta.Dict[str, CronExpression] = {}
        for name, config in snapshot.config.schedules.items():
            if not config.enabled:
                continue
            cron = parse_cron(config.cron)
            fingerprint = schedule_fingerprint(config)
            previous = persisted.get(name)
            if previous is None or previous.fingerprint != fingerprint:
                previous = SchedulePersistentState(fingerprint, baseline)
            elif (
                    not math.isfinite(previous.last_due_wall_time) or
                    previous.last_due_wall_time - now > _SCHEDULER_CLOCK_STEP_TOLERANCE_SECS
            ):
                # Recorded under a clock that has since been set back: resuming it would silence the schedule until
                # the present caught up with that record.
                previous = dc.replace(previous, last_due_wall_time=baseline)
            last_due, next_due = self._next_after_safe(cron, previous.last_due_wall_time, baseline)
            current = self._states.get(name)
            states[name] = ScheduleState(
                name=name,
                config=config,
                fingerprint=fingerprint,
                last_due_wall_time=last_due,
                next_due_wall_time=next_due,
                last_fired_wall_time=previous.last_fired_wall_time,
                last_operation_id=(
                    current.last_operation_id
                    if current is not None and current.fingerprint == fingerprint else
                    None
                ),
                fire_count=previous.fire_count,
                skip_count=previous.skip_count,
            )
            crons[name] = cron
        return PreparedSchedulerChange(self, states, crons, state_path, load_error)

    def _commit(
            self,
            states: ta.Mapping[str, ScheduleState],
            crons: ta.Mapping[str, CronExpression],
            state_path: ta.Optional[str],
            load_error: ta.Optional[str] = None,
    ) -> None:
        self._states = dict(states)
        self._crons = dict(crons)
        self._state_path = state_path
        self._handoff_persisted = None
        self._recheck_deadline = (
            self._clock.monotonic() + self._wall_recheck_secs
            if self._states else
            None
        )
        if load_error is not None and state_path is not None:
            discarded_path = self._state_store.discard(state_path)
            _SCHEDULER_LOG.warning(
                'Systevisor schedule state at %s could not be loaded and was discarded: %s',
                state_path,
                load_error,
            )
            self._event_bus.publish('schedule.state_discarded', {
                'path': state_path,
                'discarded_path': discarded_path,
                'message': load_error,
            }, self._clock.monotonic())
        self._persist()

    def _persist(self) -> None:
        if self._state_path is not None:
            try:
                self._state_store.save(self._state_path, self._persistent_states())
            except OSError as exc:
                self._event_bus.publish('schedule.persistence_failed', {
                    'path': self._state_path,
                    'message': str(exc),
                }, self._clock.monotonic())

    def next_deadline(self) -> ta.Optional[float]:
        if self._closed or self._quiesced or not self._states:
            return None
        monotonic = self._clock.monotonic()
        wall_time = self._clock.wall_time()
        # Anchor the wall-clock recheck deadline so FdioManager.poll()'s second next_deadline() check after poll()
        # sees deadline <= now and invokes on_timeout() even when due_at is still in the future after a backward jump.
        if self._recheck_deadline is None:
            self._recheck_deadline = monotonic + self._wall_recheck_secs
        due_at = min(state.next_due_wall_time for state in self._states.values())
        return min(
            monotonic + max(0., due_at - wall_time),
            self._recheck_deadline,
        )

    def _operation_active(self, state: ScheduleState) -> bool:
        if state.last_operation_id is None:
            return False
        return self._trigger_sink.is_operation_pending(state.last_operation_id)

    def _publish(
            self,
            kind: ScheduleEventKind,
            state: ScheduleState,
            scheduled_wall_time: float,
            *,
            operation_id: ta.Optional[str] = None,
            reason: ta.Optional[str] = None,
    ) -> None:
        self._event_bus.publish('schedule', ScheduleEvent(
            kind=kind,
            schedule_name=state.name,
            scheduled_wall_time=scheduled_wall_time,
            operation_id=operation_id,
            reason=reason,
        ), self._clock.monotonic())

    def _run_state(self, state: ScheduleState, now: float) -> bool:
        cron = self._crons[state.name]

        behind = state.last_due_wall_time - now
        if behind > _SCHEDULER_CLOCK_STEP_TOLERANCE_SECS:
            previous_last_due = state.last_due_wall_time
            state.last_due_wall_time = math.floor(now / 60.) * 60.
            state.next_due_wall_time = cron.next_after(state.last_due_wall_time)
            self._event_bus.publish('schedule.clock_stepped', {
                'schedule_name': state.name,
                'previous_last_due_wall_time': previous_last_due,
                'next_due_wall_time': state.next_due_wall_time,
            }, self._clock.monotonic())
            return True
        if state.next_due_wall_time > now:
            return False

        # Something is due, so the latest occurrence and the one after it follow from the present alone. Only the
        # count of what was missed needs the occurrences in between, and that is given up on once it is deep enough.
        latest_due = cron.previous_at_or_before(now)
        due_count = 0
        cursor = state.next_due_wall_time
        while cursor <= now and due_count < _SCHEDULER_MAX_DUE_COUNT:
            due_count += 1
            cursor = cron.next_after(cursor)
        counted_all = cursor > now

        latest_is_current = now - latest_due < 60.
        selected: ta.List[float]
        if due_count == 1 and latest_is_current:
            selected = [latest_due]
        elif state.config.missed is ScheduleMissedPolicy.SKIP:
            selected = [latest_due] if latest_is_current else []
        elif state.config.missed is ScheduleMissedPolicy.LATEST:
            selected = [latest_due]
        else:
            # The most recent ones, in order: a bound on catching up should not mean replaying the oldest of the
            # backlog while leaving out the occurrence that is actually due now.
            selected = []
            cursor = latest_due
            while len(selected) < min(state.config.max_catch_up, due_count):
                selected.append(cursor)
                cursor = cron.previous_at_or_before(cursor - 60.)
            selected.reverse()

        fired_count = 0
        for scheduled_wall_time in selected:
            if (
                    state.config.concurrency is ScheduleConcurrencyPolicy.SKIP and
                    self._operation_active(state)
            ):
                self._publish(
                    ScheduleEventKind.SKIPPED,
                    state,
                    scheduled_wall_time,
                    reason='previous operation is still pending',
                )
                continue
            operation_id = self._trigger_sink.trigger_schedule_action(state.config.action)
            state.last_operation_id = operation_id
            state.last_fired_wall_time = scheduled_wall_time
            state.fire_count += 1
            fired_count += 1
            self._publish(
                ScheduleEventKind.FIRED,
                state,
                scheduled_wall_time,
                operation_id=operation_id,
            )
        state.skip_count += due_count - fired_count
        missed_policy_skips = due_count - len(selected)
        if missed_policy_skips:
            self._publish(
                ScheduleEventKind.SKIPPED,
                state,
                latest_due,
                reason=(
                    f'missed-run policy skipped {"" if counted_all else "at least "}'
                    f'{missed_policy_skips} occurrence(s)'
                ),
            )
        state.last_due_wall_time = latest_due
        state.next_due_wall_time = cron.next_after(now)
        return True

    def on_timeout(self) -> None:
        if self._closed or self._quiesced:
            return
        self._recheck_deadline = self._clock.monotonic() + self._wall_recheck_secs
        now = self._clock.wall_time()
        changed = False
        for state in self._states.values():
            changed = self._run_state(state, now) or changed
        if changed:
            self._persist()

    def on_error(self, exc: ta.Optional[BaseException] = None) -> None:
        _SCHEDULER_LOG.exception('Systevisor scheduler handler error', exc_info=exc)

    def handoff_quiesce(self) -> None:
        self._quiesced = True

    def handoff_unquiesce(self) -> None:
        self._quiesced = False
        if self._states:
            self._recheck_deadline = self._clock.monotonic() + self._wall_recheck_secs

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        if not self._states:
            return None
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=False,
            data={
                'schedules': {
                    name: {
                        'fingerprint': state.fingerprint,
                        'last_due_wall_time': state.last_due_wall_time,
                        'last_fired_wall_time': state.last_fired_wall_time,
                        'fire_count': state.fire_count,
                        'skip_count': state.skip_count,
                    }
                    for name, state in sorted(self._states.items())
                },
            },
        )

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            return
        raw_schedules = section.data.get('schedules')
        if not isinstance(raw_schedules, ta.Mapping):
            return
        restored: ta.Dict[str, SchedulePersistentState] = {}
        for name, item in raw_schedules.items():
            if not isinstance(name, str) or not isinstance(item, ta.Mapping):
                continue
            try:
                last_due = float(item['last_due_wall_time'])
                if not math.isfinite(last_due):
                    continue
                raw_fired = item.get('last_fired_wall_time')
                last_fired = None if raw_fired is None else float(raw_fired)
                if last_fired is not None and not math.isfinite(last_fired):
                    last_fired = None
                restored[name] = SchedulePersistentState(
                    fingerprint=str(item['fingerprint']),
                    last_due_wall_time=last_due,
                    last_fired_wall_time=last_fired,
                    fire_count=max(0, int(item.get('fire_count', 0))),
                    skip_count=max(0, int(item.get('skip_count', 0))),
                )
            except (KeyError, TypeError, ValueError):
                continue
        self._handoff_persisted = restored

    def close(self) -> None:
        self._closed = True
        self._recheck_deadline = None
        self._states.clear()
        self._crons.clear()
