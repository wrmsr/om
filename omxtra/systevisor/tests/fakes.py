# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..core.effects import EngineEffect
from ..core.effects import RunHealthProbeEffect
from ..core.effects import ScheduleDeadlineEffect
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.events import EngineOutput
from ..core.events import Event
from ..core.inputs import DeadlineReachedFact
from ..core.inputs import EngineInput
from ..core.inputs import HealthProbeResultFact
from ..core.inputs import ProcessExitedFact
from ..core.inputs import SpawnFailedFact
from ..core.inputs import SpawnSucceededFact
from ..utils.clocks import Clock


class FakeClock(Clock):
    def __init__(self, monotonic: float = 0., wall_time: float = 0.) -> None:
        self._monotonic = monotonic
        self._wall_time = wall_time

    def monotonic(self) -> float:
        return self._monotonic

    def wall_time(self) -> float:
        return self._wall_time

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError(seconds)
        self._monotonic += seconds
        self._wall_time += seconds

    def set_wall_time(self, wall_time: float) -> None:
        # A step of the wall clock alone, which the monotonic clock does not see.
        self._wall_time = wall_time


class EngineHarness:
    def __init__(self, engine: ta.Optional[Engine] = None) -> None:
        self.engine = engine if engine is not None else Engine()
        self.now = 0.
        self.effects: ta.List[EngineEffect] = []
        self.events: ta.List[Event] = []
        self.deadlines: ta.Dict[int, ScheduleDeadlineEffect] = {}

    def submit(self, engine_input: EngineInput) -> EngineOutput:
        output = self.engine.step(engine_input, self.now)
        self.effects.extend(output.effects)
        self.events.extend(output.events)
        for effect in output.effects:
            if isinstance(effect, ScheduleDeadlineEffect):
                self.deadlines[effect.deadline_id] = effect
        return output

    def advance_to(self, now: float) -> ta.Sequence[EngineOutput]:
        if now < self.now:
            raise ValueError(now)
        outputs: ta.List[EngineOutput] = []
        while True:
            due = sorted(
                (effect for effect in self.deadlines.values() if effect.deadline_at <= now),
                key=lambda effect: (effect.deadline_at, effect.deadline_id),
            )
            if not due:
                break
            effect = due[0]
            del self.deadlines[effect.deadline_id]
            self.now = effect.deadline_at
            outputs.append(self.submit(DeadlineReachedFact(effect.deadline_id)))
        self.now = now
        return tuple(outputs)

    def succeed_spawn(self, effect: SpawnProcessEffect) -> EngineOutput:
        return self.submit(SpawnSucceededFact(effect.run_id))

    def fail_spawn(
            self,
            effect: SpawnProcessEffect,
            message: str = 'injected failure',
    ) -> EngineOutput:
        return self.submit(SpawnFailedFact(effect.run_id, message))

    def exit_spawn(self, effect: SpawnProcessEffect, return_code: int) -> EngineOutput:
        return self.submit(ProcessExitedFact(effect.run_id, return_code))

    def health_result(
            self,
            effect: RunHealthProbeEffect,
            success: bool,
            message: ta.Optional[str] = None,
    ) -> EngineOutput:
        return self.submit(HealthProbeResultFact(
            check_id=effect.check_id,
            run_id=effect.run_id,
            success=success,
            message=message,
        ))
