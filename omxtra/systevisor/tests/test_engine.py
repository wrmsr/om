# ruff: noqa: PT009 UP006 UP007 UP045
import typing as ta
import unittest

from omcore.lite.marshal import OBJ_MARSHALER_MANAGER

from ..configs.models import Config
from ..configs.models import DependenciesConfig
from ..configs.models import DependencyCondition
from ..configs.models import DependencyFollow
from ..configs.models import ExecConfig
from ..configs.models import RequirementConfig
from ..configs.models import RestartConfig
from ..configs.models import RestartMode
from ..configs.models import SignalScope
from ..configs.models import StopConfig
from ..configs.models import UnitConfig
from ..configs.models import UnitKind
from ..configs.models import UnitSignalsConfig
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import build_config_snapshot
from ..core.effects import ApplyLiveConfigEffect
from ..core.effects import ScheduleDeadlineEffect
from ..core.effects import SignalProcessEffect
from ..core.effects import SpawnProcessEffect
from ..core.events import EventKind
from ..core.inputs import ApplySnapshotCommand
from ..core.inputs import ForwardSignalCommand
from ..core.inputs import ProcessExitedFact
from ..core.inputs import RestartInstanceCommand
from ..core.inputs import SetInstanceDesiredCommand
from ..core.inputs import SetUnitDesiredCommand
from ..core.inputs import ShutdownCommand
from ..core.inputs import SpawnSucceededFact
from ..core.state import EngineState
from ..core.states import DeadlineKind
from ..core.states import DesiredOrigin
from ..core.states import DesiredState
from ..core.states import ProcessState
from ..core.states import SignalReason
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.identities import UnitName
from .fakes import EngineHarness


def _test_engine_snapshot(**units: UnitConfig) -> ConfigSnapshot:
    return build_config_snapshot(Config(units=units), (), ())


def _test_engine_unit(
        argv: str,
        *,
        start_secs: float = 0.,
        start_retries: int = 3,
        restart_mode: RestartMode = RestartMode.UNEXPECTED,
        dependencies: DependenciesConfig = DependenciesConfig(),
        stop: StopConfig = StopConfig(),
        signals: UnitSignalsConfig = UnitSignalsConfig(),
        priority: int = 999,
) -> UnitConfig:
    return UnitConfig(
        exec=ExecConfig(argv=(argv,)),
        restart=RestartConfig(
            mode=restart_mode,
            start_secs=start_secs,
            start_retries=start_retries,
            backoff_initial_secs=1.,
            backoff_multiplier=2.,
            backoff_max_secs=60.,
        ),
        dependencies=dependencies,
        stop=stop,
        signals=signals,
        priority=priority,
    )


def _test_engine_effects(output: object, effect_type: object) -> list:
    return [effect for effect in output.effects if isinstance(effect, effect_type)]  # type: ignore


class TestEngine(unittest.TestCase):
    def test_manager_signal_forwarding_is_rewritten_by_run_identity(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit(
                'worker',
                signals=UnitSignalsConfig(
                    forward={'USR1': 'HUP'},
                    scope=SignalScope.PROCESS,
                ),
            ),
        )))
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.submit(ForwardSignalCommand('SIGUSR1'))

        forwarded = _test_engine_effects(output, SignalProcessEffect)
        self.assertEqual(len(forwarded), 1)
        self.assertEqual(
            (forwarded[0].run_id, forwarded[0].signal, forwarded[0].reason),
            (spawn.run_id, 'HUP', SignalReason.FORWARD),
        )
        self.assertIn(EventKind.SIGNAL_FORWARDED, {event.kind for event in output.events})

    def test_dependency_start_is_lock_step(self) -> None:
        harness = EngineHarness()
        snapshot = _test_engine_snapshot(
            database=_test_engine_unit('database', start_secs=2., priority=10),
            web=_test_engine_unit(
                'web',
                dependencies=DependenciesConfig(
                    requires={'database': RequirementConfig(condition=DependencyCondition.RUNNING)},
                ),
                priority=20,
            ),
        )

        applied = harness.submit(ApplySnapshotCommand(snapshot))
        spawns = _test_engine_effects(applied, SpawnProcessEffect)
        self.assertEqual([effect.instance_id for effect in spawns], [InstanceId('database:0')])
        self.assertEqual(
            harness.engine.state.instances[InstanceId('web:0')].blocked_reason,
            'database:running',
        )

        spawned = harness.succeed_spawn(spawns[0])
        deadlines = _test_engine_effects(spawned, ScheduleDeadlineEffect)
        self.assertEqual(len(deadlines), 1)
        self.assertEqual(deadlines[0].kind, DeadlineKind.START_STABLE)
        self.assertEqual(_test_engine_effects(spawned, SpawnProcessEffect), [])

        outputs = harness.advance_to(2.)
        self.assertEqual(len(outputs), 1)
        web_spawns = _test_engine_effects(outputs[0], SpawnProcessEffect)
        self.assertEqual([effect.instance_id for effect in web_spawns], [InstanceId('web:0')])
        self.assertEqual(
            harness.engine.state.instances[InstanceId('database:0')].process_state,
            ProcessState.RUNNING,
        )

    def test_early_exit_backoff_reaches_fatal_without_sleep(self) -> None:
        harness = EngineHarness()
        snapshot = _test_engine_snapshot(
            worker=_test_engine_unit('worker', start_secs=10., start_retries=2),
        )
        output = harness.submit(ApplySnapshotCommand(snapshot))

        expected_deadlines = (1., 3.)
        for attempt, expected_deadline in enumerate(expected_deadlines):
            spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
            harness.succeed_spawn(spawn)
            output = harness.exit_spawn(spawn, 0)
            instance = harness.engine.state.instances[InstanceId('worker:0')]
            self.assertEqual(instance.process_state, ProcessState.BACKOFF)
            backoff = next(
                effect
                for effect in _test_engine_effects(output, ScheduleDeadlineEffect)
                if effect.kind is DeadlineKind.BACKOFF
            )
            self.assertEqual(backoff.deadline_at, expected_deadline)
            output = harness.advance_to(expected_deadline)[0]
            self.assertEqual(attempt + 1, instance.start_failures)

        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)
        output = harness.exit_spawn(spawn, 0)
        self.assertEqual(
            harness.engine.state.instances[InstanceId('worker:0')].process_state,
            ProcessState.FATAL,
        )
        self.assertEqual(_test_engine_effects(output, ScheduleDeadlineEffect), [])

    def test_running_exits_are_restarted_on_a_backoff_which_a_stable_run_resets(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker', restart_mode=RestartMode.ALWAYS),
        )))
        instance = harness.engine.state.instances[InstanceId('worker:0')]

        def run_for(uptime: float) -> ta.Optional[float]:
            # Returns how long the engine waits before respawning a run which exits after the given uptime.
            nonlocal output
            spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
            harness.succeed_spawn(spawn)
            self.assertEqual(instance.process_state, ProcessState.RUNNING)
            harness.advance_to(harness.now + uptime)
            exited_at = harness.now
            output = harness.exit_spawn(spawn, 1)
            if _test_engine_effects(output, SpawnProcessEffect):
                return 0.
            self.assertEqual(instance.process_state, ProcessState.BACKOFF)
            backoff = next(
                effect
                for effect in _test_engine_effects(output, ScheduleDeadlineEffect)
                if effect.kind is DeadlineKind.BACKOFF
            )
            output = harness.advance_to(backoff.deadline_at)[-1]
            return backoff.deadline_at - exited_at

        # The first exit restarts at once; a unit which keeps dying young then waits longer each time, up to the cap,
        # without ever being given up on.
        self.assertEqual(
            [run_for(.5) for _ in range(9)],
            [0., 1., 2., 4., 8., 16., 32., 60., 60.],
        )
        self.assertEqual(instance.start_failures, 0)

        # A run which lasted is forgiven its history.
        self.assertEqual(run_for(60.), 0.)
        self.assertEqual(run_for(.5), 1.)

        # So is one the operator restarts by hand.
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)
        harness.submit(RestartInstanceCommand(instance.instance_id))
        output = harness.exit_spawn(spawn, -15)
        self.assertEqual(run_for(.5), 0.)

    def test_restart_backoff_is_cancelled_by_a_stop(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker', restart_mode=RestartMode.ALWAYS),
        )))
        instance = harness.engine.state.instances[InstanceId('worker:0')]
        for _ in range(2):
            spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
            harness.succeed_spawn(spawn)
            output = harness.exit_spawn(spawn, 1)
        self.assertEqual(instance.process_state, ProcessState.BACKOFF)

        harness.submit(SetInstanceDesiredCommand(instance.instance_id, False))
        self.assertEqual(instance.process_state, ProcessState.STOPPED)
        self.assertEqual(
            [output for output in harness.advance_to(120.) if output.effects],
            [],
        )

    def test_expected_running_exit_does_not_restart(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            oneshot=_test_engine_unit('oneshot', restart_mode=RestartMode.UNEXPECTED),
        )))
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.exit_spawn(spawn, 0)

        instance = harness.engine.state.instances[InstanceId('oneshot:0')]
        self.assertEqual(instance.process_state, ProcessState.EXITED)
        self.assertTrue(instance.completed_successfully)
        self.assertEqual(_test_engine_effects(output, SpawnProcessEffect), [])

    def test_live_change_does_not_restart_but_exec_change_does(self) -> None:
        harness = EngineHarness()
        initial = _test_engine_unit('worker')
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(worker=initial)))
        first_spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(first_spawn)

        live = UnitConfig(
            exec=initial.exec,
            restart=initial.restart,
            priority=100,
        )
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(worker=live)))
        self.assertEqual(len(_test_engine_effects(output, ApplyLiveConfigEffect)), 1)
        self.assertEqual(_test_engine_effects(output, SignalProcessEffect), [])

        replacement = UnitConfig(
            exec=ExecConfig(argv=('replacement',)),
            restart=initial.restart,
            priority=100,
        )
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(worker=replacement)))
        signals = _test_engine_effects(output, SignalProcessEffect)
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0].run_id, first_spawn.run_id)
        self.assertEqual(signals[0].reason, SignalReason.RESTART)

        output = harness.exit_spawn(first_spawn, 0)
        second_spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        self.assertNotEqual(first_spawn.run_id, second_spawn.run_id)
        self.assertEqual(second_spawn.spec.unit.exec.argv, ('replacement',))

    def test_removed_instance_is_stopped_then_forgotten(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker'),
        )))
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot()))
        self.assertEqual(len(_test_engine_effects(output, SignalProcessEffect)), 1)
        self.assertIn(InstanceId('worker:0'), harness.engine.state.instances)

        output = harness.exit_spawn(spawn, 0)
        self.assertNotIn(InstanceId('worker:0'), harness.engine.state.instances)
        self.assertIn(EventKind.INSTANCE_REMOVED, {event.kind for event in output.events})

    def test_stop_escalation_uses_run_identity_and_configured_scope(self) -> None:
        harness = EngineHarness()
        stop = StopConfig(
            signal='INT',
            timeout_secs=5.,
            kill_signal='KILL',
            scope=SignalScope.PROCESS,
            kill_scope=SignalScope.SESSION,
        )
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker', stop=stop),
        )))
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.submit(SetInstanceDesiredCommand(spawn.instance_id, False))
        first_signal = _test_engine_effects(output, SignalProcessEffect)[0]
        self.assertEqual((first_signal.run_id, first_signal.signal, first_signal.scope), (
            spawn.run_id,
            'INT',
            SignalScope.PROCESS,
        ))

        outputs = harness.advance_to(5.)
        final_signal = _test_engine_effects(outputs[0], SignalProcessEffect)[0]
        self.assertEqual((final_signal.run_id, final_signal.signal, final_signal.reason), (
            spawn.run_id,
            'KILL',
            SignalReason.ESCALATE,
        ))
        self.assertEqual(final_signal.scope, SignalScope.SESSION)

    def test_stale_run_fact_cannot_mutate_replacement(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker'),
        )))
        first_spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(first_spawn)
        output = harness.submit(RestartInstanceCommand(first_spawn.instance_id))
        self.assertEqual(len(_test_engine_effects(output, SignalProcessEffect)), 1)
        output = harness.exit_spawn(first_spawn, 0)
        second_spawn = _test_engine_effects(output, SpawnProcessEffect)[0]

        output = harness.submit(ProcessExitedFact(first_spawn.run_id, 1))

        instance = harness.engine.state.instances[first_spawn.instance_id]
        self.assertEqual(instance.run_id, second_spawn.run_id)
        self.assertEqual(instance.process_state, ProcessState.STARTING)
        self.assertEqual(output.events[-1].kind, EventKind.STALE_FACT_IGNORED)

    def test_shutdown_stops_in_reverse_priority_and_rejects_start(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            low=_test_engine_unit('low', priority=10),
            high=_test_engine_unit('high', priority=20),
        )))
        spawns = _test_engine_effects(output, SpawnProcessEffect)
        for spawn in spawns:
            harness.succeed_spawn(spawn)
        priorities_by_run = {
            instance.run_id: instance.desired_spec.unit.priority
            for instance in harness.engine.state.instances.values()
        }

        output = harness.submit(ShutdownCommand())
        signals = _test_engine_effects(output, SignalProcessEffect)
        self.assertEqual(
            [priorities_by_run[signal.run_id] for signal in signals],
            [20, 10],
        )
        rejected = harness.submit(SetInstanceDesiredCommand(InstanceId('low:0'), True))
        self.assertEqual(rejected.events[-1].kind, EventKind.COMMAND_REJECTED)

    def _start_all(
            self,
            harness: EngineHarness,
            snapshot: ConfigSnapshot,
    ) -> ta.Mapping[str, ta.Any]:
        spawns: ta.Dict[str, ta.Any] = {}
        outputs = [harness.submit(ApplySnapshotCommand(snapshot))]
        while outputs:
            for spawn in _test_engine_effects(outputs.pop(), SpawnProcessEffect):
                spawns[spawn.instance_id] = spawn
                outputs.append(harness.succeed_spawn(spawn))
        self.assertEqual(
            {instance.process_state for instance in harness.engine.state.instances.values()},
            {ProcessState.RUNNING},
        )
        return spawns

    def test_stops_are_ordered_as_the_reverse_of_starts(self) -> None:
        harness = EngineHarness()
        spawns = self._start_all(harness, _test_engine_snapshot(
            database=_test_engine_unit('database'),
            cache=_test_engine_unit('cache', dependencies=DependenciesConfig(before=('web',))),
            web=UnitConfig(
                exec=ExecConfig(argv=('web',)),
                replicas=2,
                restart=RestartConfig(start_secs=0.),
                dependencies=DependenciesConfig(
                    requires={'database': RequirementConfig(condition=DependencyCondition.RUNNING)},
                ),
            ),
            worker=_test_engine_unit('worker', dependencies=DependenciesConfig(wants=('web',))),
            unrelated=_test_engine_unit('unrelated'),
        ))
        instances = harness.engine.state.instances

        def signalled(output: ta.Any) -> ta.AbstractSet[str]:
            return {
                next(instance_id for instance_id, spawn in spawns.items() if spawn.run_id == effect.run_id)
                for effect in _test_engine_effects(output, SignalProcessEffect)
            }

        # Only what nothing else depends on goes first; everything else is still serving its dependents.
        output = harness.submit(ShutdownCommand())
        self.assertEqual(signalled(output), {'worker:0', 'unrelated:0'})
        self.assertEqual(instances[InstanceId('web:0')].blocked_reason, 'worker:stopping')
        self.assertEqual(instances[InstanceId('database:0')].blocked_reason, 'web:stopping')
        self.assertEqual(signalled(harness.exit_spawn(spawns['unrelated:0'], 0)), set())

        output = harness.exit_spawn(spawns['worker:0'], 0)
        self.assertEqual(signalled(output), {'web:0', 'web:1'})
        self.assertIsNone(instances[InstanceId('web:0')].blocked_reason)

        # Every replica of a dependent has to be gone, and then both of its dependencies are free at once.
        self.assertEqual(signalled(harness.exit_spawn(spawns['web:1'], 0)), set())
        output = harness.exit_spawn(spawns['web:0'], 0)
        self.assertEqual(signalled(output), {'database:0', 'cache:0'})
        self.assertIsNone(instances[InstanceId('database:0')].blocked_reason)

    def test_stopping_only_a_dependency_does_not_wait_on_dependents_that_stay_up(self) -> None:
        harness = EngineHarness()
        spawns = self._start_all(harness, _test_engine_snapshot(
            database=_test_engine_unit('database'),
            web=_test_engine_unit('web', dependencies=DependenciesConfig(
                requires={'database': RequirementConfig(condition=DependencyCondition.RUNNING)},
            )),
        ))

        output = harness.submit(SetUnitDesiredCommand(UnitName('database'), False))

        self.assertEqual(
            [effect.run_id for effect in _test_engine_effects(output, SignalProcessEffect)],
            [spawns['database:0'].run_id],
        )
        web = harness.engine.state.instances[InstanceId('web:0')]
        self.assertEqual(web.process_state, ProcessState.RUNNING)
        self.assertIsNone(web.blocked_reason)

    def test_stop_ordering_loop_cannot_hang_a_shutdown(self) -> None:
        # Not reachable through validation, which the engine is not allowed to rely on to terminate.
        harness = EngineHarness()
        self._start_all(harness, _test_engine_snapshot(
            first=_test_engine_unit('first'),
            second=_test_engine_unit('second'),
            third=_test_engine_unit('third'),
        ))
        harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            first=_test_engine_unit('first', dependencies=DependenciesConfig(wants=('second',))),
            second=_test_engine_unit('second', dependencies=DependenciesConfig(after=('first',))),
            third=_test_engine_unit('third', dependencies=DependenciesConfig(after=('first',))),
        )))

        output = harness.submit(ShutdownCommand())

        # The leaf goes first as usual; the two which only wait on each other go together once it has.
        self.assertEqual(len(_test_engine_effects(output, SignalProcessEffect)), 1)
        third = harness.engine.state.instances[InstanceId('third:0')]
        self.assertEqual(third.process_state, ProcessState.STOPPING)
        assert third.run_id is not None
        output = harness.submit(ProcessExitedFact(third.run_id, 0))
        self.assertEqual(len(_test_engine_effects(output, SignalProcessEffect)), 2)

    def _signalled(self, spawns: ta.Mapping[str, ta.Any], output: ta.Any) -> ta.AbstractSet[str]:
        return {
            next(instance_id for instance_id, spawn in spawns.items() if spawn.run_id == effect.run_id)
            for effect in _test_engine_effects(output, SignalProcessEffect)
        }

    def _respawned(self, harness: EngineHarness, spawns: ta.Dict[str, ta.Any], output: ta.Any) -> ta.Any:
        # Confirms whatever the engine just asked to have spawned, and returns the output of the last confirmation.
        for spawn in _test_engine_effects(output, SpawnProcessEffect):
            spawns[spawn.instance_id] = spawn
            output = self._respawned(harness, spawns, harness.succeed_spawn(spawn))
        return output

    def _following_snapshot(self, *follow: DependencyFollow, **units: UnitConfig) -> ta.Any:
        return _test_engine_snapshot(
            database=_test_engine_unit('database'),
            web=_test_engine_unit('web', dependencies=DependenciesConfig(requires={
                'database': RequirementConfig(
                    condition=DependencyCondition.RUNNING,
                    follow=follow,
                ),
            })),
            bystander=_test_engine_unit('bystander', dependencies=DependenciesConfig(requires={
                'database': RequirementConfig(condition=DependencyCondition.RUNNING),
            })),
            **units,
        )

    def test_follower_goes_down_with_a_requirement_stopped_on_purpose_and_returns_with_it(self) -> None:
        harness = EngineHarness()
        spawns = dict(self._start_all(harness, self._following_snapshot(
            DependencyFollow.STOP,
            frontend=_test_engine_unit('frontend', dependencies=DependenciesConfig(requires={
                'web': RequirementConfig(
                    condition=DependencyCondition.RUNNING,
                    follow=(DependencyFollow.STOP,),
                ),
            })),
        )))
        instances = harness.engine.state.instances
        web = instances[InstanceId('web:0')]
        frontend = instances[InstanceId('frontend:0')]
        bystander = instances[InstanceId('bystander:0')]
        bystander_run_id = bystander.run_id

        # The whole chain that follows is held, and stops from its far end; what merely requires it carries on.
        output = harness.submit(SetUnitDesiredCommand(UnitName('database'), False))
        self.assertEqual(self._signalled(spawns, output), {'frontend:0'})
        self.assertEqual(
            (web.desired_state, web.desired_origin, web.blocked_reason),
            (DesiredState.INACTIVE, DesiredOrigin.FOLLOW, 'frontend:stopping'),
        )
        self.assertEqual(frontend.blocked_reason, 'web:stopped')
        self.assertEqual(self._signalled(spawns, harness.exit_spawn(spawns['frontend:0'], 0)), {'web:0'})
        self.assertEqual(web.blocked_reason, 'database:stopped')
        self.assertEqual(self._signalled(spawns, harness.exit_spawn(spawns['web:0'], 0)), {'database:0'})
        harness.exit_spawn(spawns['database:0'], 0)
        self.assertEqual(bystander.desired_state, DesiredState.ACTIVE)
        self.assertEqual(bystander.process_state, ProcessState.RUNNING)

        # Wanting the requirement again is all it takes: the followers return to what they were configured to be.
        output = harness.submit(SetUnitDesiredCommand(UnitName('database'), True))
        self.assertEqual((web.desired_state, web.desired_origin), (
            DesiredState.ACTIVE,
            DesiredOrigin.CONFIG,
        ))
        self._respawned(harness, spawns, output)
        self.assertEqual(
            {instance.process_state for instance in instances.values()},
            {ProcessState.RUNNING},
        )
        self.assertIsNone(web.blocked_reason)
        self.assertEqual(bystander.run_id, bystander_run_id)

    def test_held_follower_keeps_what_the_operator_last_asked_of_it(self) -> None:
        harness = EngineHarness()
        snapshot = _test_engine_snapshot(
            database=_test_engine_unit('database'),
            web=UnitConfig(
                exec=ExecConfig(argv=('web',)),
                autostart=False,
                restart=RestartConfig(start_secs=0.),
                dependencies=DependenciesConfig(requires={
                    'database': RequirementConfig(
                        condition=DependencyCondition.RUNNING,
                        follow=(DependencyFollow.STOP,),
                    ),
                }),
            ),
        )
        spawns: ta.Dict[str, ta.Any] = {}
        self._respawned(harness, spawns, harness.submit(ApplySnapshotCommand(snapshot)))
        web = harness.engine.state.instances[InstanceId('web:0')]
        self._respawned(harness, spawns, harness.submit(SetInstanceDesiredCommand(web.instance_id, True)))
        self.assertEqual(web.process_state, ProcessState.RUNNING)

        # Started by hand, and not by anything in the configuration: being held must not forget that.
        harness.submit(SetUnitDesiredCommand(UnitName('database'), False))
        harness.exit_spawn(spawns['web:0'], 0)
        harness.exit_spawn(spawns['database:0'], 0)
        self.assertEqual(web.desired_origin, DesiredOrigin.FOLLOW)
        self._respawned(
            harness,
            spawns,
            harness.submit(SetUnitDesiredCommand(UnitName('database'), True)),
        )
        self.assertEqual(web.process_state, ProcessState.RUNNING)
        self.assertEqual(web.desired_origin, DesiredOrigin.MANUAL)

        # Stopped by hand while held, it stays stopped when the hold ends.
        harness.submit(SetUnitDesiredCommand(UnitName('database'), False))
        harness.exit_spawn(spawns['web:0'], 0)
        harness.exit_spawn(spawns['database:0'], 0)
        harness.submit(SetInstanceDesiredCommand(web.instance_id, False))
        self._respawned(
            harness,
            spawns,
            harness.submit(SetUnitDesiredCommand(UnitName('database'), True)),
        )
        self.assertEqual(web.process_state, ProcessState.STOPPED)
        self.assertEqual(web.desired_origin, DesiredOrigin.MANUAL)

    def test_follower_restarts_with_its_requirement(self) -> None:
        harness = EngineHarness()
        spawns = dict(self._start_all(harness, self._following_snapshot(DependencyFollow.RESTART)))
        instances = harness.engine.state.instances
        before = {instance_id: spawn.run_id for instance_id, spawn in spawns.items()}

        output = harness.submit(RestartInstanceCommand(InstanceId('database:0')))
        self.assertIn(EventKind.RESTART_FOLLOWED, {event.kind for event in output.events})
        self.assertEqual(self._signalled(spawns, output), {'web:0'})
        output = harness.exit_spawn(spawns['web:0'], 0)
        self.assertEqual(self._signalled(spawns, output), {'database:0'})
        self.assertEqual(_test_engine_effects(output, SpawnProcessEffect), [])
        self._respawned(harness, spawns, harness.exit_spawn(spawns['database:0'], 0))

        self.assertEqual(
            {instance.process_state for instance in instances.values()},
            {ProcessState.RUNNING},
        )
        after = {instance_id: spawn.run_id for instance_id, spawn in spawns.items()}
        self.assertNotEqual(after['database:0'], before['database:0'])
        self.assertNotEqual(after['web:0'], before['web:0'])
        self.assertEqual(after['bystander:0'], before['bystander:0'])

        # A restart-required change to the requirement's configuration is a restart like any other.
        changed = self._following_snapshot(DependencyFollow.RESTART)
        changed = _test_engine_snapshot(**{
            **changed.config.units,
            'database': _test_engine_unit('database-v2'),
        })
        output = harness.submit(ApplySnapshotCommand(changed))
        self.assertEqual(self._signalled(spawns, output), {'web:0'})

    def test_rerun_of_a_completed_requirement_waits_for_its_follower_to_stop(self) -> None:
        harness = EngineHarness()
        spawns: ta.Dict[str, ta.Any] = {}
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            migrate=_test_engine_unit('migrate'),
            web=_test_engine_unit('web', dependencies=DependenciesConfig(requires={
                'migrate': RequirementConfig(
                    condition=DependencyCondition.COMPLETED,
                    follow=(DependencyFollow.RESTART,),
                ),
            })),
        )))
        self._respawned(harness, spawns, output)
        self._respawned(harness, spawns, harness.exit_spawn(spawns['migrate:0'], 0))
        migrate = harness.engine.state.instances[InstanceId('migrate:0')]
        web = harness.engine.state.instances[InstanceId('web:0')]
        self.assertEqual(web.process_state, ProcessState.RUNNING)
        first_web_run_id = web.run_id

        # The requirement has nothing running to stop, so nothing would otherwise order it behind its follower.
        output = harness.submit(RestartInstanceCommand(migrate.instance_id))
        self.assertEqual(self._signalled(spawns, output), {'web:0'})
        self.assertEqual(_test_engine_effects(output, SpawnProcessEffect), [])
        self.assertEqual(migrate.blocked_reason, 'web:restarting')

        output = harness.exit_spawn(spawns['web:0'], 0)
        self.assertEqual(
            [spawn.instance_id for spawn in _test_engine_effects(output, SpawnProcessEffect)],
            ['migrate:0'],
        )
        self._respawned(harness, spawns, output)
        self.assertEqual(web.blocked_reason, 'migrate:completed')
        self._respawned(harness, spawns, harness.exit_spawn(spawns['migrate:0'], 0))
        self.assertEqual(web.process_state, ProcessState.RUNNING)
        self.assertNotEqual(web.run_id, first_web_run_id)

    def test_follower_is_held_while_a_requirement_has_failed(self) -> None:
        harness = EngineHarness()
        snapshot = self._following_snapshot(DependencyFollow.FAILURE)
        snapshot = _test_engine_snapshot(**{
            **snapshot.config.units,
            'database': _test_engine_unit('database', restart_mode=RestartMode.NEVER),
        })
        spawns = dict(self._start_all(harness, snapshot))
        instances = harness.engine.state.instances
        web = instances[InstanceId('web:0')]
        bystander = instances[InstanceId('bystander:0')]

        # Gone, and not coming back by itself.
        output = harness.exit_spawn(spawns['database:0'], 1)
        self.assertEqual(self._signalled(spawns, output), {'web:0'})
        self.assertEqual(
            (web.desired_state, web.desired_origin, web.blocked_reason),
            (DesiredState.INACTIVE, DesiredOrigin.FOLLOW, 'database:failed'),
        )
        self.assertEqual(bystander.process_state, ProcessState.RUNNING)
        harness.exit_spawn(spawns['web:0'], 0)
        self.assertEqual(web.process_state, ProcessState.STOPPED)

        self._respawned(
            harness,
            spawns,
            harness.submit(RestartInstanceCommand(InstanceId('database:0'))),
        )
        self.assertEqual(web.process_state, ProcessState.RUNNING)
        self.assertEqual(web.desired_origin, DesiredOrigin.CONFIG)

    def test_requirement_that_restarts_itself_is_not_a_failure_and_is_not_followed(self) -> None:
        harness = EngineHarness()
        spawns = dict(self._start_all(harness, self._following_snapshot(
            DependencyFollow.STOP,
            DependencyFollow.RESTART,
            DependencyFollow.FAILURE,
        )))
        web = harness.engine.state.instances[InstanceId('web:0')]

        # A crash its own restart policy recovers from is neither a stop, a restart on purpose, nor gone for good.
        output = harness.exit_spawn(spawns['database:0'], 1)
        self.assertEqual(self._signalled(spawns, output), set())
        self.assertEqual(web.process_state, ProcessState.RUNNING)
        self.assertEqual(web.desired_origin, DesiredOrigin.CONFIG)
        self.assertFalse(web.restart_requested)

    def test_unknown_and_duplicate_facts_are_observable(self) -> None:
        harness = EngineHarness()
        output = harness.submit(SpawnSucceededFact(RunId(999)))
        self.assertEqual(output.events[-1].kind, EventKind.STALE_FACT_IGNORED)

    def test_identical_snapshot_is_process_noop(self) -> None:
        harness = EngineHarness()
        snapshot = _test_engine_snapshot(worker=_test_engine_unit('worker'))
        harness.submit(ApplySnapshotCommand(snapshot))

        output = harness.submit(ApplySnapshotCommand(snapshot))

        self.assertEqual(output.effects, ())
        self.assertEqual(output.events[-1].kind, EventKind.CONFIG_UNCHANGED)
        self.assertEqual(harness.engine.state.config_generation, 1)

    def test_after_does_not_activate_or_wait_for_inactive_unit(self) -> None:
        harness = EngineHarness()
        inactive = UnitConfig(
            exec=ExecConfig(argv=('inactive',)),
            autostart=False,
            restart=RestartConfig(start_secs=0.),
        )
        active = _test_engine_unit(
            'active',
            dependencies=DependenciesConfig(after=('inactive',)),
        )

        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            inactive=inactive,
            active=active,
        )))

        spawns = _test_engine_effects(output, SpawnProcessEffect)
        self.assertEqual([effect.instance_id for effect in spawns], [InstanceId('active:0')])

    def test_engine_state_roundtrips_while_deadline_is_armed(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker', start_secs=4.),
        )))
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        restored: EngineState = OBJ_MARSHALER_MANAGER.roundtrip_obj(
            harness.engine.state,
            EngineState,
        )

        self.assertEqual(restored, harness.engine.state)
        instance = restored.instances[InstanceId('worker:0')]
        self.assertEqual(instance.deadline_at, 4.)

    def test_engine_rejects_monotonic_time_reversal(self) -> None:
        harness = EngineHarness()
        harness.advance_to(2.)
        harness.submit(SpawnSucceededFact(RunId(999)))
        with self.assertRaises(ValueError):
            harness.engine.step(SpawnSucceededFact(RunId(1)), 1.)

    def test_completed_dependency_starts_after_successful_exit(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            migrate=_test_engine_unit('migrate'),
            web=_test_engine_unit(
                'web',
                dependencies=DependenciesConfig(
                    requires={
                        'migrate': RequirementConfig(condition=DependencyCondition.COMPLETED),
                    },
                ),
            ),
        )))
        migration = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(migration)

        output = harness.exit_spawn(migration, 0)

        spawns = _test_engine_effects(output, SpawnProcessEffect)
        self.assertEqual([effect.instance_id for effect in spawns], [InstanceId('web:0')])

    def test_identical_input_trace_is_deterministic(self) -> None:
        snapshot = _test_engine_snapshot(
            worker=_test_engine_unit('worker', start_secs=1.),
        )

        def run_trace() -> tuple:
            harness = EngineHarness()
            first = harness.submit(ApplySnapshotCommand(snapshot))
            spawn = _test_engine_effects(first, SpawnProcessEffect)[0]
            second = harness.succeed_spawn(spawn)
            third = harness.advance_to(1.)[0]
            return first, second, third, harness.engine.state

        self.assertEqual(run_trace(), run_trace())

    def test_reload_stop_scope_change_stops_old_run_with_applied_scope(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=UnitConfig(
                exec=ExecConfig(argv=('worker',)),
                restart=RestartConfig(start_secs=0.),
                stop=StopConfig(scope=SignalScope.PROCESS, timeout_secs=2.),
            ),
        )))
        first_spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(first_spawn)

        reloaded = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=UnitConfig(
                exec=ExecConfig(argv=('worker',)),
                restart=RestartConfig(start_secs=0.),
                stop=StopConfig(scope=SignalScope.SESSION, kill_scope=SignalScope.SESSION, timeout_secs=2.),
            ),
        )))
        stop_signals = _test_engine_effects(reloaded, SignalProcessEffect)
        self.assertEqual(len(stop_signals), 1)
        self.assertEqual(stop_signals[0].scope, SignalScope.PROCESS)

        # Escalation must also use the applied scope of the live run, not the new spec's SESSION.
        escalated = harness.advance_to(2.)
        esc_signals = [e for out in escalated for e in _test_engine_effects(out, SignalProcessEffect)]
        self.assertEqual(len(esc_signals), 1)
        self.assertEqual(esc_signals[0].scope, SignalScope.PROCESS)

        # Once the old run exits, the replacement spawns under the new SESSION spec.
        respawn_out = harness.exit_spawn(first_spawn, -9)
        second_spawn = _test_engine_effects(respawn_out, SpawnProcessEffect)[0]
        self.assertEqual(second_spawn.spec.unit.stop.scope, SignalScope.SESSION)

    def test_oneshot_fast_exit_zero_completes_even_with_default_start_secs(self) -> None:
        harness = EngineHarness()
        output = harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            migrate=UnitConfig(
                exec=ExecConfig(argv=('migrate',)),
                kind=UnitKind.ONESHOT,
                restart=RestartConfig(mode=RestartMode.NEVER, start_secs=1.),
            ),
        )))
        spawn = _test_engine_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)
        harness.exit_spawn(spawn, 0)
        inst = harness.engine.state.instances[InstanceId('migrate:0')]
        self.assertEqual(inst.process_state, ProcessState.EXITED)
        self.assertTrue(inst.completed_successfully)
        self.assertEqual(inst.start_failures, 0)

    def test_removed_unit_prunes_desired_override(self) -> None:
        harness = EngineHarness()
        harness.submit(ApplySnapshotCommand(_test_engine_snapshot(
            worker=_test_engine_unit('worker'),
        )))
        harness.submit(SetUnitDesiredCommand(UnitName('worker'), False))
        self.assertIn(UnitName('worker'), harness.engine.state.unit_desired_overrides)
        harness.submit(ApplySnapshotCommand(_test_engine_snapshot()))
        self.assertNotIn(UnitName('worker'), harness.engine.state.unit_desired_overrides)
