# ruff: noqa: PT009 UP006 UP007 UP045
import unittest

from omcore.lite.marshal import OBJ_MARSHALER_MANAGER

from ..configs.models import Config
from ..configs.models import DependenciesConfig
from ..configs.models import DependencyCondition
from ..configs.models import ExecConfig
from ..configs.models import HealthProbeConfig
from ..configs.models import HealthRecovery
from ..configs.models import HealthRole
from ..configs.models import RequirementConfig
from ..configs.models import RestartConfig
from ..configs.models import UnitConfig
from ..configs.snapshots import build_config_snapshot
from ..core.effects import RunHealthProbeEffect
from ..core.effects import SignalProcessEffect
from ..core.effects import SpawnProcessEffect
from ..core.events import EventKind
from ..core.inputs import ApplySnapshotCommand
from ..core.inputs import HealthProbeResultFact
from ..core.state import EngineState
from ..core.states import HealthStatus
from ..core.states import ProcessState
from ..core.states import SignalReason
from ..utils.identities import InstanceId
from .fakes import EngineHarness


def _test_health_unit(
        argv: str,
        *,
        health: tuple = (),
        start_secs: float = 0.,
        dependencies: DependenciesConfig = DependenciesConfig(),
) -> UnitConfig:
    return UnitConfig(
        exec=ExecConfig(argv=(argv,)),
        restart=RestartConfig(start_secs=start_secs),
        dependencies=dependencies,
        health=health,
    )


def _test_health_apply(
        harness: EngineHarness,
        **units: UnitConfig,
) -> object:
    snapshot = build_config_snapshot(Config(units=units), (), ())
    return harness.submit(ApplySnapshotCommand(snapshot))


def _test_health_effects(output: object, effect_type: object) -> list:
    return [effect for effect in output.effects if isinstance(effect, effect_type)]  # type: ignore


class TestHealthEngine(unittest.TestCase):
    def test_startup_requires_stability_and_all_probes(self) -> None:
        harness = EngineHarness()
        output = _test_health_apply(
            harness,
            worker=_test_health_unit(
                'worker',
                start_secs=2.,
                health=(HealthProbeConfig(
                    name='boot',
                    role=HealthRole.STARTUP,
                ),),
            ),
        )
        spawn = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.advance_to(0.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        harness.health_result(check, True)
        instance = harness.engine.state.instances[InstanceId('worker:0')]
        self.assertEqual(instance.process_state, ProcessState.STARTING)

        harness.advance_to(2.)
        self.assertEqual(instance.process_state, ProcessState.RUNNING)
        self.assertTrue(instance.ready)

    def test_readiness_thresholds_drive_dependency_without_sleep(self) -> None:
        harness = EngineHarness()
        output = _test_health_apply(
            harness,
            database=_test_health_unit(
                'database',
                health=(HealthProbeConfig(
                    name='accepting',
                    role=HealthRole.READINESS,
                    interval_secs=5.,
                    success_threshold=2,
                    failure_threshold=2,
                ),),
            ),
            web=_test_health_unit(
                'web',
                dependencies=DependenciesConfig(
                    requires={'database': RequirementConfig(condition=DependencyCondition.READY)},
                ),
            ),
        )
        database_spawn = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(database_spawn)
        instance = harness.engine.state.instances[InstanceId('database:0')]
        self.assertFalse(instance.ready)

        output = harness.advance_to(0.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        harness.health_result(check, True)
        self.assertFalse(instance.ready)

        output = harness.advance_to(5.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        output = harness.health_result(check, True)
        self.assertTrue(instance.ready)
        web_spawns = _test_health_effects(output, SpawnProcessEffect)
        self.assertEqual([effect.instance_id for effect in web_spawns], [InstanceId('web:0')])

        output = harness.advance_to(10.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        harness.health_result(check, False)
        self.assertTrue(instance.ready)
        output = harness.advance_to(15.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        output = harness.health_result(check, False)
        self.assertFalse(instance.ready)
        self.assertIn(EventKind.READINESS_CHANGED, {event.kind for event in output.events})

    def test_liveness_recovery_requests_owned_restart(self) -> None:
        harness = EngineHarness()
        output = _test_health_apply(
            harness,
            worker=_test_health_unit(
                'worker',
                health=(HealthProbeConfig(
                    name='alive',
                    role=HealthRole.LIVENESS,
                    interval_secs=1.,
                    failure_threshold=2,
                    recovery=HealthRecovery.RESTART,
                ),),
            ),
        )
        spawn = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.advance_to(0.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        output = harness.health_result(check, False)
        self.assertEqual(_test_health_effects(output, SignalProcessEffect), [])

        output = harness.advance_to(1.)[0]
        check = _test_health_effects(output, RunHealthProbeEffect)[0]
        output = harness.health_result(check, False)
        signals = _test_health_effects(output, SignalProcessEffect)
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0].reason, SignalReason.RESTART)

    def test_live_probe_change_rejects_old_result(self) -> None:
        harness = EngineHarness()
        first_probe = HealthProbeConfig(
            name='ready',
            role=HealthRole.READINESS,
        )
        output = _test_health_apply(
            harness,
            worker=_test_health_unit('worker', health=(first_probe,)),
        )
        spawn = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)
        output = harness.advance_to(0.)[0]
        old_check = _test_health_effects(output, RunHealthProbeEffect)[0]

        _test_health_apply(
            harness,
            worker=_test_health_unit(
                'worker',
                health=(HealthProbeConfig(
                    name='ready',
                    role=HealthRole.READINESS,
                    interval_secs=20.,
                ),),
            ),
        )
        output = harness.health_result(old_check, True)

        instance = harness.engine.state.instances[InstanceId('worker:0')]
        self.assertFalse(instance.ready)
        self.assertEqual(instance.health['ready'].status, HealthStatus.UNKNOWN)
        self.assertEqual(output.events[-1].kind, EventKind.STALE_FACT_IGNORED)

    def test_health_state_roundtrips_with_pending_probe(self) -> None:
        harness = EngineHarness()
        output = _test_health_apply(
            harness,
            worker=_test_health_unit(
                'worker',
                health=(HealthProbeConfig(
                    name='ready',
                    role=HealthRole.READINESS,
                ),),
            ),
        )
        spawn = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)
        harness.advance_to(0.)

        restored: EngineState = OBJ_MARSHALER_MANAGER.roundtrip_obj(
            harness.engine.state,
            EngineState,
        )

        self.assertEqual(restored, harness.engine.state)
        self.assertIsNotNone(restored.instances[spawn.instance_id].health['ready'].in_flight_check_id)

    def test_startup_probe_recovery_restart_respects_start_retries_and_backoff(self) -> None:
        harness = EngineHarness()
        output = _test_health_apply(
            harness,
            worker=UnitConfig(
                exec=ExecConfig(argv=('worker',)),
                restart=RestartConfig(start_secs=0., start_retries=1, backoff_initial_secs=2., backoff_max_secs=10.),
                health=(HealthProbeConfig(
                    name='boot',
                    role=HealthRole.STARTUP,
                    interval_secs=1.,
                    failure_threshold=1,
                    recovery=HealthRecovery.RESTART,
                ),),
            ),
        )
        spawn1 = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn1)
        checks = [e for out in harness.advance_to(0.) for e in _test_health_effects(out, RunHealthProbeEffect)]
        harness.submit(HealthProbeResultFact(spawn1.run_id, checks[0].check_id, False, 'not ready'))
        harness.exit_spawn(spawn1, 0)
        inst = harness.engine.state.instances[spawn1.instance_id]
        self.assertEqual(inst.process_state, ProcessState.BACKOFF)
        self.assertEqual(inst.start_failures, 1)

        # Second startup probe failure exhausts start_retries=1 -> FATAL.
        respawns = [e for out in harness.advance_to(2.) for e in _test_health_effects(out, SpawnProcessEffect)]
        self.assertEqual(len(respawns), 1)
        spawn2 = respawns[0]
        harness.succeed_spawn(spawn2)
        checks2 = [e for out in harness.advance_to(2.) for e in _test_health_effects(out, RunHealthProbeEffect)]
        harness.submit(HealthProbeResultFact(spawn2.run_id, checks2[0].check_id, False, 'still bad'))
        harness.exit_spawn(spawn2, 0)
        self.assertEqual(inst.process_state, ProcessState.FATAL)

    def test_liveness_probe_recovery_restart_backs_off_instead_of_spinning(self) -> None:
        harness = EngineHarness()
        output = _test_health_apply(
            harness,
            worker=UnitConfig(
                exec=ExecConfig(argv=('worker',)),
                restart=RestartConfig(start_secs=0., backoff_initial_secs=3., backoff_max_secs=30.),
                health=(HealthProbeConfig(
                    name='alive',
                    role=HealthRole.LIVENESS,
                    interval_secs=1.,
                    failure_threshold=1,
                    recovery=HealthRecovery.RESTART,
                ),),
            ),
        )
        spawn1 = _test_health_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn1)
        checks1 = [e for out in harness.advance_to(0.) for e in _test_health_effects(out, RunHealthProbeEffect)]
        harness.submit(HealthProbeResultFact(spawn1.run_id, checks1[0].check_id, False, 'unhealthy'))
        out1 = harness.exit_spawn(spawn1, 0)
        # First liveness restart is immediate.
        spawn2 = _test_health_effects(out1, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn2)
        checks2 = [e for out in harness.advance_to(0.) for e in _test_health_effects(out, RunHealthProbeEffect)]
        harness.submit(HealthProbeResultFact(spawn2.run_id, checks2[0].check_id, False, 'still unhealthy'))
        harness.exit_spawn(spawn2, 0)
        # Second consecutive rapid liveness restart must enter BACKOFF instead of spinning immediately.
        inst = harness.engine.state.instances[spawn1.instance_id]
        self.assertEqual(inst.process_state, ProcessState.BACKOFF)
        self.assertEqual(inst.unstable_restarts, 2)
