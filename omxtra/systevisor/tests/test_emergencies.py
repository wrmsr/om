# ruff: noqa: PT009 UP006 UP007 UP045
import os
import select
import signal
import typing as ta
import unittest

from ..configs.models import Config
from ..configs.models import ExecConfig
from ..configs.models import RestartConfig
from ..configs.models import SignalScope
from ..configs.models import StopConfig
from ..configs.models import UnitConfig
from ..configs.snapshots import build_config_snapshot
from ..core.effects import SpawnProcessEffect
from ..runtime.emergencies import EmergencyStop
from ..runtime.processes import PosixProcessSignalBackend
from ..runtime.processes import ProcessManager
from ..runtime.processes import SignalLease
from ..utils.clocks import SystemClock
from ..utils.identities import InstanceId
from ..utils.identities import RunId


_TEST_EMERGENCY_TIMEOUT_SECS = 10.


class StubEmergencySignalBackend(PosixProcessSignalBackend):
    def __init__(self) -> None:
        self.sent: ta.List[ta.Tuple[int, str, int]] = []

    def send_process(self, lease: SignalLease, signal_number: int) -> bool:
        self.sent.append((int(lease.run_id), 'process', signal_number))
        return super().send_process(lease, signal_number)

    def send_session(self, lease: SignalLease, signal_number: int) -> bool:
        self.sent.append((int(lease.run_id), 'session', signal_number))
        return super().send_session(lease, signal_number)


def _test_emergency_effect(
        run_id: int,
        argv: ta.Sequence[str],
        stop: StopConfig,
) -> SpawnProcessEffect:
    snapshot = build_config_snapshot(Config(units={
        f'unit{run_id}': UnitConfig(
            exec=ExecConfig(argv=tuple(argv)),
            restart=RestartConfig(start_secs=0.),
            stop=stop,
        ),
    }), (), ())
    spec = snapshot.instances[InstanceId(f'unit{run_id}:0')]
    return SpawnProcessEffect(RunId(run_id), spec.instance_id, spec)


class TestEmergencyStop(unittest.TestCase):
    def _spawn_ready(
            self,
            manager: ProcessManager,
            effect: SpawnProcessEffect,
    ) -> int:
        # Each program announces itself once it is past exec and has its signal handling in place.
        state = manager.spawn(effect).state
        assert state.stdout_fd is not None
        self.addCleanup(os.close, state.stdout_fd)
        readable, _, _ = select.select([state.stdout_fd], [], [], _TEST_EMERGENCY_TIMEOUT_SECS)
        self.assertTrue(readable)
        self.assertEqual(os.read(state.stdout_fd, 4096), b'ready\n')
        self.assertIsNotNone(manager.poll_exec_result(effect.run_id))
        return state.pid

    def test_stops_every_owned_process_and_escalates_past_its_own_timeout(self) -> None:
        backend = StubEmergencySignalBackend()
        manager = ProcessManager(signal_backend=backend)
        obedient_pid = self._spawn_ready(manager, _test_emergency_effect(
            1,
            ('/bin/sh', '-c', 'echo ready; exec sleep 60'),
            StopConfig(signal='INT', timeout_secs=60.),
        ))
        stubborn_pid = self._spawn_ready(manager, _test_emergency_effect(
            2,
            ('/bin/sh', '-c', 'trap "" TERM; echo ready; while :; do sleep 60; done'),
            StopConfig(timeout_secs=.05, scope=SignalScope.SESSION),
        ))

        left = EmergencyStop(manager, SystemClock(), poll_interval_secs=.01).run()

        self.assertEqual(left, ())
        self.assertFalse(manager.has_processes())
        self.assertEqual(backend.sent, [
            (1, 'process', signal.SIGINT),
            (2, 'session', signal.SIGTERM),
            (2, 'session', signal.SIGKILL),
            # Reaping a session leader sweeps whatever is left of its session.
            (2, 'session', signal.SIGKILL),
        ])
        for pid in (obedient_pid, stubborn_pid):
            with self.assertRaises(ChildProcessError):
                os.waitpid(pid, os.WNOHANG)

    def test_nothing_owned_is_a_noop(self) -> None:
        backend = StubEmergencySignalBackend()
        manager = ProcessManager(signal_backend=backend)

        self.assertEqual(EmergencyStop(manager, SystemClock()).run(), ())
        self.assertEqual(backend.sent, [])
