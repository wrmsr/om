# ruff: noqa: PT009 UP006 UP007 UP045
import typing as ta
import unittest

from omcore.lite.marshal import OBJ_MARSHALER_MANAGER

from ..configs.models import CollectionConfig
from ..configs.models import Config
from ..configs.models import DependenciesConfig
from ..configs.models import DependencyCondition
from ..configs.models import DependencyFollow
from ..configs.models import ExecConfig
from ..configs.models import RequirementConfig
from ..configs.models import RestartConfig
from ..configs.models import RestartMode
from ..configs.models import UnitConfig
from ..configs.models import UnitKind
from ..configs.snapshots import build_config_snapshot
from ..core.effects import SignalProcessEffect
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.inputs import ApplySnapshotCommand
from ..core.inputs import SetCollectionDesiredCommand
from ..core.inputs import SetUnitDesiredCommand
from ..core.state import EngineState
from ..core.states import CollectionStatus
from ..core.states import DesiredOrigin
from ..core.states import DesiredState
from ..core.states import ProcessState
from ..utils.identities import CollectionName
from ..utils.identities import InstanceId
from .fakes import EngineHarness


def _test_collection_unit(
        name: str,
        *,
        autostart: bool = False,
        restart_mode: RestartMode = RestartMode.NEVER,
) -> UnitConfig:
    return UnitConfig(
        exec=ExecConfig(argv=(name,)),
        autostart=autostart,
        restart=RestartConfig(mode=restart_mode, start_secs=0.),
    )


def _test_collection_snapshot(
        units: dict,
        collections: dict,
) -> object:
    return build_config_snapshot(
        Config(units=units, collections=collections),
        (),
        (),
    )


def _test_collection_effects(output: object, effect_type: object) -> list:
    return [effect for effect in output.effects if isinstance(effect, effect_type)]  # type: ignore


class TestCollections(unittest.TestCase):
    def test_autostart_collection_claim_reaches_ready(self) -> None:
        harness = EngineHarness()
        snapshot = _test_collection_snapshot(
            {'web': _test_collection_unit('web')},
            {'stack': CollectionConfig(units=('web',), autostart=True)},
        )

        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
        collection = harness.engine.state.collections[CollectionName('stack')]
        self.assertEqual(collection.status, CollectionStatus.STARTING)
        self.assertEqual(
            harness.engine.state.instances[spawn.instance_id].desired_origin,
            DesiredOrigin.COLLECTION,
        )

        harness.succeed_spawn(spawn)
        self.assertEqual(collection.status, CollectionStatus.READY)

    def test_manual_stop_is_a_collection_veto_and_can_be_restarted(self) -> None:
        harness = EngineHarness()
        snapshot = _test_collection_snapshot(
            {'web': _test_collection_unit('web', autostart=True)},
            {'stack': CollectionConfig(units=('web',))},
        )
        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(spawn)

        output = harness.submit(SetCollectionDesiredCommand(
            CollectionName('stack'),
            False,
        ))
        self.assertEqual(len(_test_collection_effects(output, SignalProcessEffect)), 1)
        instance = harness.engine.state.instances[spawn.instance_id]
        self.assertEqual(instance.desired_state, DesiredState.INACTIVE)
        collection = harness.engine.state.collections[CollectionName('stack')]
        self.assertEqual(collection.status, CollectionStatus.STOPPING)

        harness.exit_spawn(spawn, 0)
        self.assertEqual(collection.status, CollectionStatus.INACTIVE)
        output = harness.submit(SetCollectionDesiredCommand(
            CollectionName('stack'),
            True,
        ))
        self.assertEqual(len(_test_collection_effects(output, SpawnProcessEffect)), 1)

    def test_stop_together_latches_failure_and_stops_peers(self) -> None:
        harness = EngineHarness()
        snapshot = _test_collection_snapshot(
            {
                'database': _test_collection_unit('database'),
                'web': _test_collection_unit('web'),
            },
            {'stack': CollectionConfig(
                units=('database', 'web'),
                autostart=True,
                stop_together=True,
            )},
        )
        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        spawns = _test_collection_effects(output, SpawnProcessEffect)
        for spawn in spawns:
            harness.succeed_spawn(spawn)
        failed_spawn = next(spawn for spawn in spawns if spawn.instance_id == InstanceId('database:0'))

        output = harness.exit_spawn(failed_spawn, 1)

        collection = harness.engine.state.collections[CollectionName('stack')]
        self.assertEqual(collection.status, CollectionStatus.FAILED)
        self.assertEqual(collection.failure_instance_id, InstanceId('database:0'))
        self.assertFalse(collection.desired_active)
        signals = _test_collection_effects(output, SignalProcessEffect)
        self.assertEqual([signal.run_id for signal in signals], [
            next(spawn.run_id for spawn in spawns if spawn.instance_id == InstanceId('web:0')),
        ])
        self.assertTrue(all(
            instance.desired_state is DesiredState.INACTIVE
            for instance in harness.engine.state.instances.values()
        ))

    def test_collection_without_stop_together_becomes_degraded(self) -> None:
        harness = EngineHarness()
        snapshot = _test_collection_snapshot(
            {
                'database': _test_collection_unit('database'),
                'web': _test_collection_unit('web'),
            },
            {'stack': CollectionConfig(
                units=('database', 'web'),
                autostart=True,
                stop_together=False,
            )},
        )
        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        spawns = _test_collection_effects(output, SpawnProcessEffect)
        for spawn in spawns:
            harness.succeed_spawn(spawn)
        failed_spawn = next(spawn for spawn in spawns if spawn.instance_id == InstanceId('database:0'))

        output = harness.exit_spawn(failed_spawn, 1)

        collection = harness.engine.state.collections[CollectionName('stack')]
        self.assertEqual(collection.status, CollectionStatus.DEGRADED)
        self.assertTrue(collection.desired_active)
        self.assertEqual(_test_collection_effects(output, SignalProcessEffect), [])

    def test_startup_collection_suppresses_unselected_autostart(self) -> None:
        state = EngineState(startup_collection=CollectionName('selected'))
        harness = EngineHarness(Engine(state))
        snapshot = _test_collection_snapshot(
            {
                'selected': _test_collection_unit('selected'),
                'unrelated': _test_collection_unit('unrelated', autostart=True),
            },
            {
                'selected': CollectionConfig(units=('selected',)),
                'other': CollectionConfig(units=('unrelated',), autostart=True),
            },
        )

        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]

        spawns = _test_collection_effects(output, SpawnProcessEffect)
        self.assertEqual([spawn.instance_id for spawn in spawns], [InstanceId('selected:0')])
        self.assertTrue(harness.engine.state.collections[CollectionName('selected')].desired_active)
        self.assertFalse(harness.engine.state.collections[CollectionName('other')].desired_active)

    def test_explicit_unit_start_overrides_a_collection_stop_veto(self) -> None:
        harness = EngineHarness()
        snapshot = _test_collection_snapshot(
            {'web': _test_collection_unit('web')},
            {'stack': CollectionConfig(units=('web',))},
        )
        harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        harness.submit(SetCollectionDesiredCommand(CollectionName('stack'), False))

        output = harness.submit(SetUnitDesiredCommand('web', True))  # type: ignore[arg-type]

        self.assertEqual(len(_test_collection_effects(output, SpawnProcessEffect)), 1)

    def test_collection_stop_releases_transitive_dependency_claims(self) -> None:
        harness = EngineHarness()
        database = _test_collection_unit('database')
        web = UnitConfig(
            exec=ExecConfig(argv=('web',)),
            autostart=False,
            restart=RestartConfig(mode=RestartMode.NEVER, start_secs=0.),
            dependencies=DependenciesConfig(
                requires={'database': RequirementConfig(condition=DependencyCondition.RUNNING)},
            ),
        )
        snapshot = _test_collection_snapshot(
            {'database': database, 'web': web},
            {'stack': CollectionConfig(units=('web',), autostart=True)},
        )
        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        database_spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
        output = harness.succeed_spawn(database_spawn)
        web_spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(web_spawn)

        output = harness.submit(SetCollectionDesiredCommand(
            CollectionName('stack'),
            False,
        ))

        # The dependency claim is released at once, but the database is only stopped once nothing is using it.
        signals = _test_collection_effects(output, SignalProcessEffect)
        self.assertEqual([signal.run_id for signal in signals], [web_spawn.run_id])
        database_instance = harness.engine.state.instances[database_spawn.instance_id]
        self.assertEqual(database_instance.desired_state, DesiredState.INACTIVE)
        self.assertEqual(database_instance.process_state, ProcessState.RUNNING)

        output = harness.exit_spawn(web_spawn, 0)
        signals = _test_collection_effects(output, SignalProcessEffect)
        self.assertEqual([signal.run_id for signal in signals], [database_spawn.run_id])

    def test_claim_through_a_following_edge_does_not_keep_up_what_its_collection_stopped(self) -> None:
        def stop_the_database_collection(*follow: DependencyFollow) -> ta.Tuple[ta.Any, ta.Any, ta.Any]:
            harness = EngineHarness()
            snapshot = _test_collection_snapshot(
                {
                    'database': _test_collection_unit('database'),
                    'web': UnitConfig(
                        exec=ExecConfig(argv=('web',)),
                        restart=RestartConfig(mode=RestartMode.NEVER, start_secs=0.),
                        dependencies=DependenciesConfig(requires={
                            'database': RequirementConfig(
                                condition=DependencyCondition.RUNNING,
                                follow=follow,
                            ),
                        }),
                    ),
                },
                {'data': CollectionConfig(units=('database',), autostart=True)},
            )
            output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
            database_spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
            output = harness.succeed_spawn(database_spawn)
            web_spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
            harness.succeed_spawn(web_spawn)
            output = harness.submit(SetCollectionDesiredCommand(CollectionName('data'), False))
            return (
                harness.engine.state.instances[database_spawn.instance_id],
                harness.engine.state.instances[web_spawn.instance_id],
                _test_collection_effects(output, SignalProcessEffect),
            )

        # A unit outside the collection which simply requires the database keeps it up, as it always has.
        database, web, signals = stop_the_database_collection()
        self.assertEqual(signals, [])
        self.assertEqual(
            (database.desired_state, database.desired_origin),
            (DesiredState.ACTIVE, DesiredOrigin.DEPENDENCY),
        )

        # One which follows its stops goes down with it instead.
        database, web, signals = stop_the_database_collection(DependencyFollow.STOP)
        self.assertEqual([signal.run_id for signal in signals], [web.run_id])
        self.assertEqual(database.desired_state, DesiredState.INACTIVE)
        self.assertEqual(
            (web.desired_state, web.desired_origin, web.blocked_reason),
            (DesiredState.INACTIVE, DesiredOrigin.FOLLOW, 'database:stopped'),
        )

    def test_collection_state_roundtrips(self) -> None:
        harness = EngineHarness()
        snapshot = _test_collection_snapshot(
            {'web': _test_collection_unit('web')},
            {'stack': CollectionConfig(units=('web',), autostart=True)},
        )
        harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]

        restored: EngineState = OBJ_MARSHALER_MANAGER.roundtrip_obj(
            harness.engine.state,
            EngineState,
        )

        self.assertEqual(restored, harness.engine.state)

    def test_reactivating_collection_reruns_completed_oneshot(self) -> None:
        harness = EngineHarness()
        oneshot = UnitConfig(
            exec=ExecConfig(argv=('migrate',)),
            kind=UnitKind.ONESHOT,
            autostart=False,
            restart=RestartConfig(mode=RestartMode.NEVER, start_secs=0.),
        )
        snapshot = _test_collection_snapshot(
            {'migrate': oneshot},
            {'stack': CollectionConfig(units=('migrate',), autostart=True)},
        )
        output = harness.submit(ApplySnapshotCommand(snapshot))  # type: ignore[arg-type]
        first_spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
        harness.succeed_spawn(first_spawn)
        harness.exit_spawn(first_spawn, 0)
        harness.submit(SetCollectionDesiredCommand(CollectionName('stack'), False))

        output = harness.submit(SetCollectionDesiredCommand(CollectionName('stack'), True))

        second_spawn = _test_collection_effects(output, SpawnProcessEffect)[0]
        self.assertNotEqual(first_spawn.run_id, second_spawn.run_id)
