# ruff: noqa: PT009 UP006 UP007 UP045
import os
import socket
import time
import typing as ta
import unittest

from omcore.http.simple.pipelines.handlers import SimpleHttpHandlerServerIoPipelineHandler
from omcore.http.simple.types import SimpleHttpHandlerRequest
from omcore.http.simple.types import SimpleHttpHandlerResponse
from omcore.io.fdio.handlers import ServerSocketFdioHandler
from omcore.io.fdio.manager import FdioManager
from omcore.io.fdio.pollers import SelectFdioPoller
from omcore.io.pipelines.drivers.fdio.sockets import IoPipelineDriverSocketFdioHandler

from ..configs.models import Config
from ..configs.models import ExecConfig
from ..configs.models import HealthProbeConfig
from ..configs.models import HealthProbeKind
from ..configs.models import HealthRole
from ..configs.models import RestartConfig
from ..configs.models import UnitConfig
from ..configs.snapshots import build_config_snapshot
from ..core.effects import RunHealthProbeEffect
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.inputs import ApplySnapshotCommand
from ..core.inputs import ShutdownCommand
from ..core.states import HealthStatus
from ..core.states import ProcessState
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.events import EventBus
from ..runtime.health import FdioHealthProbeRunner
from ..runtime.logs import LogManager
from ..runtime.logs import LogStream
from ..runtime.processes import OwnedProcessPurpose
from ..runtime.processes import ProcessManager
from ..utils.clocks import SystemClock
from ..utils.identities import HealthCheckId
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .fakes import FakeClock
from .utils import true_bin


_TEST_HEALTH_RUNTIME_TIMEOUT_SECS = 10.


class HealthRuntimeFixture:
    def __init__(self) -> None:
        self.poller = SelectFdioPoller()
        self.fdio_manager = FdioManager(self.poller)
        self.clock = SystemClock()
        self.event_bus = EventBus()
        self.process_manager = ProcessManager()
        self.log_manager = LogManager(self.event_bus, self.clock)
        self.health_runner = FdioHealthProbeRunner(
            self.process_manager,
            self.fdio_manager,
            self.clock,
            self.log_manager,
        )
        self.coordinator = RuntimeCoordinator(
            Engine(),
            self.process_manager,
            self.fdio_manager,
            self.clock,
            self.event_bus,
            self.log_manager,
            self.health_runner,
        )

    def poll_until(self, predicate: ta.Callable[[], bool]) -> None:
        deadline = time.monotonic() + _TEST_HEALTH_RUNTIME_TIMEOUT_SECS
        while time.monotonic() < deadline:
            self.coordinator.poll(timeout=.25)
            if predicate():
                return
        raise AssertionError('timed out waiting for health runtime checkpoint')

    def close(self) -> None:
        if self.process_manager.has_processes():
            self.coordinator.submit(ShutdownCommand())
            self.poll_until(lambda: not self.process_manager.has_processes())
        self.coordinator.close()
        self.poller.close()


class TestHealthRuntime(unittest.TestCase):
    def test_log_activity_uses_injected_clock_without_io_waiting(self) -> None:
        poller = SelectFdioPoller()
        self.addCleanup(poller.close)
        fdio_manager = FdioManager(poller)
        clock = FakeClock(monotonic=10.)
        event_bus = EventBus()
        process_manager = ProcessManager()
        log_manager = LogManager(event_bus, clock)
        runner = FdioHealthProbeRunner(process_manager, fdio_manager, clock, log_manager)
        self.addCleanup(runner.close)
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, write_fd)

        probe = HealthProbeConfig(
            name='churn',
            role=HealthRole.LIVENESS,
            kind=HealthProbeKind.LOG_ACTIVITY,
            channel='stdout',
            max_quiet_secs=5.,
        )
        config = Config(units={
            'worker': UnitConfig(
                exec=ExecConfig(argv=(true_bin(),)),
                health=(probe,),
            ),
        })
        spec = build_config_snapshot(config, (), ()).instances[InstanceId('worker:0')]
        spawn = SpawnProcessEffect(RunId(1), spec.instance_id, spec)
        handlers = log_manager.register_process(spawn, read_fd, None)
        self.addCleanup(handlers[0].close)
        log_manager.append(spawn.run_id, LogStream.STDOUT, b'checkpoint')
        clock.advance(4.)
        facts: ta.List[ta.Any] = []

        runner.start(RunHealthProbeEffect(
            check_id=HealthCheckId(1),
            run_id=spawn.run_id,
            instance_id=spawn.instance_id,
            probe=probe,
            spec=spec,
        ), facts.append)

        self.assertEqual(len(facts), 1)
        self.assertTrue(facts[0].success)
        self.assertEqual(facts[0].data['quiet_secs'], 4.)

    def test_command_probe_is_an_owned_child_and_gates_startup(self) -> None:
        fixture = HealthRuntimeFixture()
        self.addCleanup(fixture.close)
        probe = HealthProbeConfig(
            name='command',
            role=HealthRole.STARTUP,
            kind=HealthProbeKind.COMMAND,
            argv=(true_bin(),),
        )
        snapshot = build_config_snapshot(Config(units={
            'worker': UnitConfig(
                exec=ExecConfig(argv=('/bin/sleep', '60')),
                restart=RestartConfig(start_secs=0.),
                health=(probe,),
            ),
        }), (), ())
        fixture.coordinator.submit(ApplySnapshotCommand(snapshot))
        instance = fixture.coordinator.engine.state.instances[InstanceId('worker:0')]

        def started() -> bool:
            return instance.process_state is ProcessState.RUNNING

        saw_owned_health_command = False
        deadline = time.monotonic() + _TEST_HEALTH_RUNTIME_TIMEOUT_SECS
        while time.monotonic() < deadline and not started():
            fixture.coordinator.poll(timeout=.1)
            saw_owned_health_command = saw_owned_health_command or any(
                state.purpose is OwnedProcessPurpose.HEALTH_COMMAND
                for state in fixture.process_manager.snapshot_states()
            )
        self.assertTrue(started())
        self.assertTrue(saw_owned_health_command)
        self.assertEqual(instance.health['command'].status, HealthStatus.PASSING)
        self.assertTrue(all(state.run_id > 0 for state in fixture.process_manager.snapshot_states()))

    def test_tcp_and_pipeline_http_probes_drive_readiness(self) -> None:
        fixture = HealthRuntimeFixture()
        self.addCleanup(fixture.close)
        server_socket = socket.socket()
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('127.0.0.1', 0))
        port = ta.cast(ta.Tuple[str, int], server_socket.getsockname())[1]
        connections: ta.Set[IoPipelineDriverSocketFdioHandler] = set()

        def handle_request(request: SimpleHttpHandlerRequest) -> SimpleHttpHandlerResponse:
            return SimpleHttpHandlerResponse(status=204, data=b'')

        def connected(sock: socket.socket, address: ta.Any) -> None:
            connection = IoPipelineDriverSocketFdioHandler(
                sock,
                address,
                SimpleHttpHandlerServerIoPipelineHandler.build_standard_pipeline_spec(
                    sock,
                    address,
                    handle_request,
                ),
            )
            self.assertIsNone(connection.next())
            fixture.fdio_manager.register(connection)
            connections.add(connection)

        server = ServerSocketFdioHandler(server_socket, connected)
        fixture.fdio_manager.register(server)
        self.addCleanup(server.close)

        probes = (
            HealthProbeConfig(
                name='socket',
                role=HealthRole.READINESS,
                kind=HealthProbeKind.TCP,
                host='127.0.0.1',
                port=port,
            ),
            HealthProbeConfig(
                name='http',
                role=HealthRole.READINESS,
                kind=HealthProbeKind.HTTP,
                url=f'http://localhost:{port}/ready?full=1',
                expected_statuses=(204,),
            ),
            HealthProbeConfig(
                name='owned',
                role=HealthRole.LIVENESS,
                kind=HealthProbeKind.PROCESS,
            ),
        )
        snapshot = build_config_snapshot(Config(units={
            'web': UnitConfig(
                exec=ExecConfig(argv=('/bin/sleep', '60')),
                restart=RestartConfig(start_secs=0.),
                health=probes,
            ),
        }), (), ())
        fixture.coordinator.submit(ApplySnapshotCommand(snapshot))
        instance = fixture.coordinator.engine.state.instances[InstanceId('web:0')]
        fixture.poll_until(lambda: instance.ready)

        self.assertEqual(
            {name: health.status for name, health in instance.health.items()},
            {
                'socket': HealthStatus.PASSING,
                'http': HealthStatus.PASSING,
                'owned': HealthStatus.PASSING,
            },
        )
        for connection in connections:
            connection.close()

    def test_probe_of_a_name_fails_at_once_instead_of_resolving_it(self) -> None:
        fixture = HealthRuntimeFixture()
        self.addCleanup(fixture.close)
        lookups: ta.List[ta.Tuple[ta.Any, ...]] = []
        resolve = socket.getaddrinfo

        def recording_getaddrinfo(*args: ta.Any, **kwargs: ta.Any) -> ta.Any:
            lookups.append((args, kwargs))
            return resolve(*args, **kwargs)

        socket.getaddrinfo = recording_getaddrinfo
        self.addCleanup(setattr, socket, 'getaddrinfo', resolve)

        snapshot = build_config_snapshot(Config(units={
            'web': UnitConfig(
                exec=ExecConfig(argv=('/bin/sleep', '60')),
                restart=RestartConfig(start_secs=0.),
                health=(
                    HealthProbeConfig(
                        name='named',
                        role=HealthRole.READINESS,
                        kind=HealthProbeKind.TCP,
                        host='database.internal',
                        port=5432,
                        failure_threshold=1,
                    ),
                ),
            ),
        }), (), ())
        fixture.coordinator.submit(ApplySnapshotCommand(snapshot))
        instance = fixture.coordinator.engine.state.instances[InstanceId('web:0')]
        fixture.poll_until(lambda: instance.health['named'].status is HealthStatus.FAILING)

        # Every address the probe machinery handed to the resolver was flagged as one that needs no resolving.
        self.assertTrue(lookups)
        for _, kwargs in lookups:
            self.assertEqual(kwargs.get('flags'), socket.AI_NUMERICHOST)
