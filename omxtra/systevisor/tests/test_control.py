# ruff: noqa: PT009 UP006 UP007 UP045
import errno
import json
import os
import os.path
import socket
import tempfile
import threading
import time
import typing as ta
import unittest

from omcore.http.pipelines.requests import FullIoPipelineHttpRequest
from omcore.io.fdio.manager import FdioManager
from omcore.io.fdio.pollers import SelectFdioPoller
from omcore.io.pipelines.core import IoPipeline
from omcore.io.pipelines.drivers.fdio.sockets import IoPipelineDriverSocketFdioHandler

from ..configs.compiling import DefaultConfigCompiler
from ..configs.diagnostics import ConfigDiagnosticStage
from ..configs.models import ApiConfig
from ..configs.models import Config
from ..configs.models import DependencyCondition
from ..configs.models import ExecConfig
from ..configs.models import RequirementConfig
from ..configs.models import UnitConfig
from ..configs.snapshots import build_config_snapshot
from ..control.api import ApiApplication
from ..control.api import ApiRequest
from ..control.api import ApiResponse
from ..control.api import ApiStreamResponse
from ..control.client import ApiClient
from ..control.client import ApiClientIoPipelineHandler
from ..control.client import ApiEndpoint
from ..control.configs import ConfigController
from ..control.http import HttpConnectionIoPipelineHandler
from ..control.http import HttpListenerFdioHandler
from ..control.http import HttpServer
from ..control.jsoncodec import JsonCodec
from ..control.operations import OperationStatus
from ..control.operations import OperationStore
from ..control.plane import ControlPlane
from ..control.service import ControlService
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.states import ProcessState
from ..resources.cgroups import CgroupManager
from ..resources.cgroups import SystemCgroupFs
from ..resources.runtime import ResourceObserver
from ..resources.sampling import SystemProcessResourceSampler
from ..resources.sockets import InheritedSocketRegistry
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.events import EventBus
from ..runtime.health import FdioHealthProbeRunner
from ..runtime.logs import LogManager
from ..runtime.logs import LogStream
from ..runtime.processes import ProcessManager
from ..scheduling.runtime import Scheduler
from ..scheduling.store import JsonScheduleStateStore
from ..selfupdate.models import SelfUpdatePhase
from ..selfupdate.models import SelfUpdateState
from ..utils.clocks import SystemClock
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .utils import true_bin


class ControlTestSelfUpdateManager:
    @property
    def state(self) -> SelfUpdateState:
        return SelfUpdateState(
            state_schema_version=1,
            phase=SelfUpdatePhase.IDLE,
            operation_id=None,
            source_path=None,
            source_sha256=None,
            requested_at=None,
            probe_run_id=None,
            deadline_at=None,
            message=None,
        )


class ControlTestFixture:
    def __init__(self, root: str) -> None:
        super().__init__()

        self.root = root
        self.config_path = os.path.join(root, 'systevisor.json')
        self.state_directory = os.path.join(root, 'state')
        with open(self.config_path, 'w') as handle:
            handle.write(json.dumps({
                'manager': {'state_directory': self.state_directory},
                'api': {'event_backlog': 32, 'stream_queue_bytes': 4096},
                'units': {
                    'idle': {
                        'exec': {'argv': [true_bin()]},
                        'autostart': False,
                        'kind': 'oneshot',
                        'restart': {'start_secs': 0},
                    },
                    'failing': {
                        'exec': {'argv': ['/bin/sh', '-c', 'exit 3']},
                        'autostart': False,
                        'kind': 'oneshot',
                        'restart': {'start_secs': 0},
                    },
                },
                'collections': {
                    'stack': {'units': ['idle']},
                },
                'schedules': {
                    'annual': {
                        'cron': '0 0 1 1 *',
                        'action': {'kind': 'restart', 'target_kind': 'unit', 'target': 'idle'},
                    },
                },
            }))
        self.poller = SelectFdioPoller()
        self.fdio_manager = FdioManager(self.poller)
        self.clock = SystemClock()
        self.event_bus = EventBus()
        self.process_manager = ProcessManager()
        self.log_manager = LogManager(self.event_bus, self.clock)
        self.health_probe_runner = FdioHealthProbeRunner(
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
            self.health_probe_runner,
        )
        self.codec = JsonCodec()
        self.config_controller = ConfigController(
            DefaultConfigCompiler(),
            self.coordinator,
            self.clock,
            self.codec,
            (str(self.config_path),),
        )
        self.operations = OperationStore(self.event_bus, self.clock)
        self.control = ControlService(
            self.coordinator,
            self.config_controller,
            self.operations,
        )
        self.scheduler = Scheduler(
            self.control,
            self.clock,
            self.fdio_manager,
            self.event_bus,
            JsonScheduleStateStore(),
        )
        self.config_controller.add_participant(self.scheduler)
        self.resource_observer = ResourceObserver(
            self.process_manager,
            SystemProcessResourceSampler(),
            CgroupManager(SystemCgroupFs()),
            InheritedSocketRegistry(environment={}, consume_environment=False),
            self.clock,
            self.fdio_manager,
            self.event_bus,
        )
        self.config_controller.add_participant(self.resource_observer)
        self.application = ApiApplication(
            self.control,
            self.config_controller,
            self.event_bus,
            self.log_manager,
            self.codec,
            self.scheduler,
            self.resource_observer,
            ta.cast(ta.Any, ControlTestSelfUpdateManager()),
        )

    def close(self) -> None:
        self.resource_observer.close()
        self.scheduler.close()
        self.control.close()
        self.config_controller.close()
        self.coordinator.close()
        self.poller.close()


class TestControl(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fixture = ControlTestFixture(self.temp_dir.name)

    def tearDown(self) -> None:
        self.fixture.close()
        self.temp_dir.cleanup()

    def test_transactional_reload_retains_active_snapshot_and_persists_diagnostics(self) -> None:
        initial = self.fixture.config_controller.reload(initial=True)
        self.assertTrue(initial.attempt.applied)
        assert initial.snapshot is not None
        active_digest = initial.snapshot.digest

        with open(self.fixture.config_path, 'w') as handle:
            handle.write('{broken json')
        rejected = self.fixture.config_controller.reload('bad-reload')

        self.assertFalse(rejected.attempt.valid)
        self.assertFalse(rejected.attempt.applied)
        active = self.fixture.config_controller.active_snapshot
        self.assertIsNotNone(active)
        assert active is not None
        self.assertEqual(active.digest, active_digest)
        with open(os.path.join(self.fixture.state_directory, 'config-status.json')) as handle:
            status = json.loads(handle.read())
        self.assertFalse(status['valid'])
        self.assertEqual(status['request_id'], 'bad-reload')
        self.assertEqual(status['diagnostics'][0]['stage'], 'parse')

    def test_runtime_prepare_failure_rejects_snapshot_before_process_reconciliation(self) -> None:
        occupied_path = os.path.join(self.fixture.root, 'occupied.sock')
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as occupied_socket:
            occupied_socket.bind(occupied_path)
            occupied_socket.listen(1)
            with open(self.fixture.config_path, 'w') as handle:
                handle.write(json.dumps({
                    'api': {'unix_socket': occupied_path},
                    'units': {
                        'would-start': {
                            'exec': {'argv': [true_bin()]},
                        },
                    },
                }))
            server = HttpServer(self.fixture.fdio_manager, self.fixture.application)
            control_plane = ControlPlane(server)
            self.fixture.config_controller.add_participant(control_plane)
            self.addCleanup(control_plane.close)

            result = self.fixture.config_controller.reload(initial=True)

        self.assertFalse(result.attempt.applied)
        self.assertEqual(result.attempt.diagnostics[0].stage, ConfigDiagnosticStage.PREPARE)
        self.assertIsNone(self.fixture.coordinator.engine.state.snapshot)
        self.assertFalse(self.fixture.process_manager.has_processes())

    def test_control_rejection_is_a_completed_operation(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        operation = self.fixture.control.set_unit('missing', True)

        self.assertIs(operation.status, OperationStatus.REJECTED)
        self.assertIn('unknown unit', operation.message or '')
        self.assertTrue(any(event.topic == 'operation.completed' for event in self.fixture.event_bus.journal()))

    def test_oneshot_start_operation_completes_from_observed_exit(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        operation = self.fixture.control.set_unit('idle', True)
        deadline = time.monotonic() + 5.
        while operation.status is OperationStatus.PENDING and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.5)

        self.assertIs(operation.status, OperationStatus.SUCCEEDED)
        self.assertFalse(self.fixture.process_manager.has_processes())

    def test_start_whose_run_dies_is_failed_rather_than_left_pending(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        operation = self.fixture.control.set_unit('failing', True)
        deadline = time.monotonic() + 5.
        while operation.status is OperationStatus.PENDING and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.5)

        # The unit's restart policy is already retrying it, so its state alone would never show the failure.
        self.assertIs(operation.status, OperationStatus.FAILED)
        self.assertEqual(operation.message, 'failing:0 exited with status 3 before the operation completed')
        instance = self.fixture.coordinator.engine.state.instances[InstanceId('failing:0')]
        self.assertIsNot(instance.process_state, ProcessState.FATAL)

        self.fixture.control.set_unit('failing', False)
        while self.fixture.process_manager.has_processes() and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.5)
        self.assertFalse(self.fixture.process_manager.has_processes())

    def test_collection_operation_waits_for_ready_and_is_visible_in_api(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        operation = self.fixture.control.set_collection('stack', True)
        deadline = time.monotonic() + 5.
        while operation.status is OperationStatus.PENDING and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.5)

        self.assertIs(operation.status, OperationStatus.SUCCEEDED)
        response = self.fixture.application.handle(ApiRequest('GET', '/v1/collections'))
        self.assertIsInstance(response, ApiResponse)
        assert isinstance(response, ApiResponse)
        body = json.loads(response.body)
        self.assertEqual(body['collections'][0]['name'], 'stack')
        self.assertEqual(body['collections'][0]['status'], 'ready')

    def test_json_api_and_event_follow_stream(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        root = self.fixture.application.handle(ApiRequest('GET', '/'))
        self.assertIsInstance(root, ApiResponse)
        assert isinstance(root, ApiResponse)
        self.assertEqual(root.status, 200)
        root_body = json.loads(root.body)
        self.assertEqual(root_body['api_version'], 1)

        schedules = self.fixture.application.handle(ApiRequest('GET', '/v1/schedules'))
        self.assertIsInstance(schedules, ApiResponse)
        assert isinstance(schedules, ApiResponse)
        self.assertEqual(json.loads(schedules.body)['schedules'][0]['name'], 'annual')

        resources = self.fixture.application.handle(ApiRequest('GET', '/v1/resources'))
        self.assertIsInstance(resources, ApiResponse)
        assert isinstance(resources, ApiResponse)
        self.assertEqual(json.loads(resources.body), {'cgroups': [], 'inherited_sockets': [], 'runs': []})

        response = self.fixture.application.handle(ApiRequest(
            'GET',
            '/v1/events?after=0&follow=true&topic=test',
        ))
        self.assertIsInstance(response, ApiStreamResponse)
        assert isinstance(response, ApiStreamResponse)
        received: ta.List[bytes] = []
        subscription = response.stream.subscribe(received.append)
        self.fixture.event_bus.publish('ignored', {}, self.fixture.clock.monotonic())
        self.fixture.event_bus.publish(
            'test',
            {'state': ProcessState.RUNNING},
            self.fixture.clock.monotonic(),
        )
        subscription.close()

        self.assertEqual(len(received), 1)
        self.assertEqual(json.loads(received[0])['payload']['state'], 'running')

    def test_log_back_buffer_and_follow_are_independent_of_event_emission(self) -> None:
        config = Config(units={
            'log': UnitConfig(
                exec=ExecConfig(argv=(true_bin(),)),
                autostart=False,
            ),
        })
        snapshot = build_config_snapshot(config, (), ())
        effect = SpawnProcessEffect(
            RunId(7),
            InstanceId('log:0'),
            snapshot.instances[InstanceId('log:0')],
        )
        read_fd, write_fd = os.pipe()
        handlers = self.fixture.log_manager.register_process(effect, read_fd, None)
        self.addCleanup(os.close, write_fd)
        self.addCleanup(handlers[0].close)
        self.fixture.log_manager.append(RunId(7), LogStream.STDOUT, b'old')

        response = self.fixture.application.handle(ApiRequest(
            'GET',
            '/v1/logs/7/stdout?offset=0&follow=true',
        ))
        self.assertIsInstance(response, ApiStreamResponse)
        assert isinstance(response, ApiStreamResponse)
        initial = json.loads(response.stream.initial()[0])
        self.assertEqual(initial['data_base64'], 'b2xk')

        received: ta.List[bytes] = []
        subscription = response.stream.subscribe(received.append)
        self.fixture.log_manager.append(RunId(7), LogStream.STDOUT, b'new')
        subscription.close()
        self.assertEqual(json.loads(received[0])['data_base64'], 'bmV3')
        self.assertFalse(any(event.topic == 'process.log' for event in self.fixture.event_bus.journal()))

    def test_http_pipeline_streams_incrementally_over_a_socket(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        server_socket, peer_socket = socket.socketpair()
        self.addCleanup(server_socket.close)
        self.addCleanup(peer_socket.close)
        peer_socket.settimeout(1.)
        driver = IoPipelineDriverSocketFdioHandler(
            server_socket,
            '',
            HttpConnectionIoPipelineHandler.build_pipeline_spec(
                self.fixture.application,
                4096,
            ),
        )
        self.addCleanup(driver.close)
        driver.next(read=False)

        after_sequence = self.fixture.event_bus.next_sequence - 1
        peer_socket.sendall(
            (
                f'GET /v1/events?after={after_sequence}&follow=true&topic=wire HTTP/1.1\r\n'
                'Host: localhost\r\nConnection: close\r\n\r\n'
            ).encode(),
        )
        driver.on_readable()
        head = peer_socket.recv(65536)
        self.assertIn(b'HTTP/1.1 200 OK', head)
        self.assertIn(b'Transfer-Encoding: chunked', head)

        _, failures = self.fixture.event_bus.publish('wire', {'value': 42}, self.fixture.clock.monotonic())
        self.assertEqual(failures, ())
        driver.next(read=False)
        body = peer_socket.recv(65536)
        self.assertIn(b'"topic":"wire"', body)
        self.assertIn(b'"value":42', body)

    def test_api_client_pipeline_encodes_request_and_decodes_chunked_response(self) -> None:
        handler = ApiClientIoPipelineHandler(
            FullIoPipelineHttpRequest.simple('localhost', '/v1/state'),
        )
        pipeline = IoPipeline(ApiClient._pipeline_spec(handler))  # noqa: SLF001
        pipeline.feed_initial_input()
        request_bytes = b''.join(
            bytes(item)
            for item in pipeline.output.drain()
            if isinstance(item, (bytes, bytearray, memoryview))
        )
        self.assertIn(b'GET /v1/state HTTP/1.1', request_bytes)

        pipeline.feed_in(
            b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n'
            b'7\r\n{"x":1}\r\n0\r\n\r\n',
        )
        self.assertTrue(handler.complete)
        self.assertEqual(handler.status, 200)
        self.assertEqual(b''.join(handler.body_parts), b'{"x":1}')

    def test_unix_socket_server_runs_on_the_shared_fdio_manager(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        socket_path = os.path.join(self.fixture.root, 'api.sock')
        server = HttpServer(self.fixture.fdio_manager, self.fixture.application)
        server.start(ApiConfig(unix_socket=socket_path, unix_socket_mode=0o620))
        self.addCleanup(server.close)

        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client_socket:
            client_socket.settimeout(1.)
            client_socket.connect(socket_path)
            client_socket.sendall(b'GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n')
            client_socket.setblocking(False)
            response = bytearray()
            deadline = time.monotonic() + 5.
            while time.monotonic() < deadline:
                self.fixture.fdio_manager.poll(timeout=.1)
                try:
                    data = client_socket.recv(65536)
                except BlockingIOError:
                    continue
                if not data:
                    break
                response.extend(data)
            else:
                self.fail('timed out waiting for Unix-socket HTTP response')

        self.assertIn(b'HTTP/1.1 200 OK', response)
        self.assertIn(b'"name":"systevisor"', response)
        self.assertEqual(os.stat(socket_path).st_mode & 0o777, 0o620)
        server.close()
        self.assertFalse(os.path.exists(socket_path))

    def _roundtrip(self, socket_path: str, request: bytes) -> bytes:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client_socket:
            client_socket.settimeout(1.)
            client_socket.connect(socket_path)
            client_socket.sendall(request)
            client_socket.setblocking(False)
            response = bytearray()
            deadline = time.monotonic() + 5.
            while time.monotonic() < deadline:
                self.fixture.fdio_manager.poll(timeout=.1)
                try:
                    data = client_socket.recv(65536)
                except BlockingIOError:
                    continue
                if not data:
                    return bytes(response)
                response.extend(data)
        raise AssertionError('timed out waiting for Unix-socket HTTP response')

    def test_peer_disconnects_are_contained_to_their_connection(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        socket_path = os.path.join(self.fixture.root, 'api.sock')
        server = HttpServer(self.fixture.fdio_manager, self.fixture.application)
        server.start(ApiConfig(unix_socket=socket_path))
        self.addCleanup(server.close)

        # A request abandoned halfway is answered with an error that can no longer be delivered.
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as abandoned_socket:
            abandoned_socket.connect(socket_path)
            abandoned_socket.sendall(b'GET /\r\n')
            self.fixture.fdio_manager.poll(timeout=1.)
        self.assertIn(b'HTTP/1.1 200 OK', self._roundtrip(socket_path, b'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n'))

        # A follower that goes away is owed the end of its stream, and then whatever is published next.
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as follower_socket:
            follower_socket.settimeout(5.)
            follower_socket.connect(socket_path)
            follower_socket.sendall(b'GET /v1/events?follow=true HTTP/1.1\r\nHost: localhost\r\n\r\n')
            follower_socket.setblocking(False)
            deadline = time.monotonic() + 5.
            while time.monotonic() < deadline:
                self.fixture.fdio_manager.poll(timeout=.1)
                try:
                    if follower_socket.recv(65536):
                        break
                except BlockingIOError:
                    continue
            else:
                self.fail('timed out waiting for the event stream to begin')
        self.fixture.event_bus.publish('test.after_disconnect', {'ok': True}, self.fixture.clock.monotonic())
        self.assertIn(b'HTTP/1.1 200 OK', self._roundtrip(socket_path, b'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n'))

    def test_listener_pauses_instead_of_spinning_when_accept_is_exhausted(self) -> None:
        class ExhaustedSocket(socket.socket):
            def accept(self) -> ta.Any:
                raise OSError(errno.EMFILE, os.strerror(errno.EMFILE))

        listener_socket = ExhaustedSocket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener_socket.bind(os.path.join(self.fixture.root, 'exhausted.sock'))
        accepted: ta.List[ta.Any] = []
        listener = HttpListenerFdioHandler(listener_socket, lambda sock, address: accepted.append(sock))
        self.addCleanup(listener.close)
        self.assertTrue(listener.readable())

        listener.on_readable()

        self.assertEqual(accepted, [])
        self.assertFalse(listener.readable())
        self.assertIsNotNone(listener.next_deadline())
        listener.on_timeout()
        self.assertTrue(listener.readable())
        self.assertIsNone(listener.next_deadline())

    def test_http_server_reconfigures_listener_set_without_dropping_retained_socket(self) -> None:
        first_path = os.path.join(self.fixture.root, 'first.sock')
        second_path = os.path.join(self.fixture.root, 'second.sock')
        server = HttpServer(self.fixture.fdio_manager, self.fixture.application)
        self.addCleanup(server.close)
        server.start(ApiConfig(unix_socket=first_path, unix_socket_mode=0o600))
        first_inode = os.stat(first_path).st_ino

        server.reconfigure(ApiConfig(unix_socket=first_path, unix_socket_mode=0o660))
        self.assertEqual(os.stat(first_path).st_ino, first_inode)
        self.assertEqual(os.stat(first_path).st_mode & 0o777, 0o660)

        server.reconfigure(ApiConfig(unix_socket=second_path))
        self.assertFalse(os.path.exists(first_path))
        self.assertTrue(os.path.exists(second_path))

        server.reconfigure(ApiConfig())
        self.assertFalse(os.path.exists(second_path))

    def test_http_server_never_unlinks_a_non_socket_collision(self) -> None:
        collision_path = os.path.join(self.fixture.root, 'not-a-socket')
        with open(collision_path, 'w') as handle:
            handle.write('keep me')
        server = HttpServer(self.fixture.fdio_manager, self.fixture.application)
        self.addCleanup(server.close)

        with self.assertRaises(OSError):
            server.start(ApiConfig(unix_socket=collision_path))

        with open(collision_path) as handle:
            self.assertEqual(handle.read(), 'keep me')

    def test_restart_unknown_unit_is_rejected_immediately(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        op = self.fixture.control.restart_unit('does-not-exist')
        self.assertIs(op.status, OperationStatus.REJECTED)
        self.assertIn('unknown unit', op.message or '')

    def test_collection_start_degraded_without_stop_together_fails_instead_of_hanging(self) -> None:
        with open(self.fixture.config_path, 'w') as handle:
            handle.write(json.dumps({
                'units': {
                    'bad': {
                        'exec': {'argv': ['/bin/sh', '-c', 'exit 1']},
                        'autostart': False,
                        'restart': {'mode': 'never', 'start_secs': 0, 'start_retries': 0},
                    },
                    'good': {
                        'exec': {'argv': ['/bin/sleep', '60']},
                        'autostart': False,
                        'restart': {'mode': 'never', 'start_secs': 0},
                    },
                },
                'collections': {
                    'mixed': {'units': ['bad', 'good'], 'stop_together': False},
                },
            }))
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        op = self.fixture.control.set_collection('mixed', True)
        deadline = time.monotonic() + 5.
        while op.status is OperationStatus.PENDING and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.1)
        self.assertIs(op.status, OperationStatus.FAILED)
        # Clean up good worker.
        self.fixture.control.set_collection('mixed', False)
        while self.fixture.process_manager.has_processes() and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.1)

    def test_restart_of_never_restart_service_exiting_before_readiness_fails(self) -> None:
        with open(self.fixture.config_path, 'w') as handle:
            handle.write(json.dumps({
                'units': {
                    'ephemeral': {
                        'exec': {'argv': ['/bin/sh', '-c', 'sleep 0.05; exit 0']},
                        'autostart': False,
                        'restart': {'mode': 'never', 'start_secs': 0},
                        'health': [{
                            'name': 'ready',
                            'role': 'readiness',
                            'kind': 'command',
                            'argv': ['/bin/sh', '-c', 'exit 1'],
                            'interval_secs': 10.,
                            'timeout_secs': 1.,
                        }],
                    },
                },
            }))
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        op = self.fixture.control.restart_instance('ephemeral:0')
        deadline = time.monotonic() + 5.
        while op.status is OperationStatus.PENDING and time.monotonic() < deadline:
            self.fixture.coordinator.poll(timeout=.1)
        self.assertIs(op.status, OperationStatus.FAILED)

    def test_http_ipv6_listener_and_client_host_brackets(self) -> None:
        # Probe whether IPv6 loopback is enabled in this container/host.
        try:
            probe = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            try:
                probe.bind(('::1', 0))
                port = probe.getsockname()[1]
            finally:
                probe.close()
        except OSError:
            self.skipTest('IPv6 loopback unavailable')

        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)
        server = HttpServer(self.fixture.fdio_manager, self.fixture.application)
        server.start(ApiConfig(tcp_host='::1', tcp_port=port))
        self.addCleanup(server.close)

        client = ApiClient(ApiEndpoint(host='::1', port=port), self.fixture.codec, timeout_secs=5.)
        req = client._make_request('GET', '/', None)  # noqa: SLF001
        self.assertEqual(req.head.headers.single.get('host'), f'[::1]:{port}')

        result_box: ta.List[ta.Tuple[int, ta.Any]] = []
        error_box: ta.List[BaseException] = []

        def worker() -> None:
            try:
                result_box.append(client.request_json('GET', '/'))
            except BaseException as exc:  # noqa: BLE001
                error_box.append(exc)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        deadline = time.monotonic() + 5.
        while thread.is_alive() and time.monotonic() < deadline:
            self.fixture.fdio_manager.poll(timeout=.05)
        thread.join(timeout=2.)
        self.assertEqual(error_box, [])
        self.assertEqual(len(result_box), 1)
        self.assertEqual(result_box[0][0], 200)
        self.assertEqual(result_box[0][1]['name'], 'systevisor')

    def test_api_error_paths_and_jsoncodec_requirement_normalization(self) -> None:
        self.assertTrue(self.fixture.config_controller.reload(initial=True).attempt.applied)

        bad_json = self.fixture.application.handle(ApiRequest('POST', '/v1/_self_update', body=b'{not-json'))
        self.assertIsInstance(bad_json, ApiResponse)
        assert isinstance(bad_json, ApiResponse)
        self.assertEqual(bad_json.status, 400)

        bad_body = self.fixture.application.handle(ApiRequest('POST', '/v1/_self_update', body=b'[1,2,3]'))
        assert isinstance(bad_body, ApiResponse)
        self.assertEqual(bad_body.status, 400)

        bad_query = self.fixture.application.handle(ApiRequest('GET', '/v1/events?after=-5'))
        assert isinstance(bad_query, ApiResponse)
        self.assertEqual(bad_query.status, 400)

        bad_bool = self.fixture.application.handle(ApiRequest('GET', '/v1/events?follow=maybe'))
        assert isinstance(bad_bool, ApiResponse)
        self.assertEqual(bad_bool.status, 400)

        not_found = self.fixture.application.handle(ApiRequest('GET', '/v1/operations/op-missing'))
        assert isinstance(not_found, ApiResponse)
        self.assertEqual(not_found.status, 404)

        wrong_method = self.fixture.application.handle(ApiRequest('DELETE', '/v1/units'))
        assert isinstance(wrong_method, ApiResponse)
        self.assertEqual(wrong_method.status, 405)

        # JsonCodec shares ConfigObjMarshalerInstaller so RequirementConfig uses the canonical wire representation.
        marshaled_req = self.fixture.codec.to_obj(
            RequirementConfig(condition=DependencyCondition.READY),
            RequirementConfig,
        )
        self.assertEqual(marshaled_req, 'ready')
