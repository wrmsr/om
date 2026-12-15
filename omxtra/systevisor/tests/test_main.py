# ruff: noqa: PT009 S603 SLF001 UP006 UP007 UP045
import argparse
import json
import os
import os.path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from omcore.io.fdio.handlers import FdioHandler
from omcore.io.fdio.manager import FdioManager

from ..app.cli import main
from ..app.server import ServerContext
from ..app.server import report_failure
from ..app.server import supervise_loop
from ..control.inject import ControlBootstrapConfig
from ..core.states import ProcessState
from ..runtime.processes import ProcessManager
from .utils import true_bin


class FailingFdioHandler(FdioHandler):
    def fd(self) -> int:
        return -1

    @property
    def closed(self) -> bool:
        return False

    def close(self) -> None:
        pass

    def next_deadline(self) -> float:
        return time.monotonic()

    def on_timeout(self) -> None:
        raise RuntimeError('reactor handler failed')


class TestMain(unittest.TestCase):
    def test_run_executes_only_selected_oneshot_collection(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            unrelated_marker = os.path.join(temp_dir, 'unrelated-ran')
            config_path = os.path.join(temp_dir, 'systevisor.json')
            with open(config_path, 'w') as handle:
                handle.write(json.dumps({
                    'units': {
                        'selected': {
                            'exec': {'argv': [true_bin()]},
                            'kind': 'oneshot',
                            'autostart': False,
                            'restart': {'start_secs': 0},
                        },
                        'unrelated': {
                            'exec': {'argv': ['/bin/sh', '-c', f'touch {unrelated_marker}']},
                            'kind': 'oneshot',
                            'autostart': True,
                            'restart': {'start_secs': 0},
                        },
                    },
                    'collections': {
                        'selected': {'units': ['selected']},
                    },
                }))

            result = main([
                'run',
                'selected',
                '--config',
                config_path,
                '--state-directory',
                os.path.join(temp_dir, 'state'),
            ])

            self.assertEqual(result, 0)
            self.assertFalse(os.path.exists(unrelated_marker))

    def test_run_rejects_unknown_collection_without_starting_autostart_units(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            marker = os.path.join(temp_dir, 'ran')
            config_path = os.path.join(temp_dir, 'systevisor.json')
            with open(config_path, 'w') as handle:
                handle.write(json.dumps({
                    'units': {
                        'worker': {
                            'exec': {'argv': ['/bin/sh', '-c', f'touch {marker}']},
                            'autostart': True,
                        },
                    },
                    'collections': {
                        'known': {'units': ['worker']},
                    },
                }))

            result = main(['run', 'missing', '--config', config_path])

            self.assertEqual(result, 2)
            self.assertFalse(os.path.exists(marker))

    def test_runtime_failure_stops_children_before_the_manager_exits(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'systevisor.json')
            with open(config_path, 'w') as handle:
                handle.write(json.dumps({
                    'units': {
                        'worker': {
                            'exec': {'argv': ['/bin/sleep', '60']},
                            'restart': {'start_secs': 0},
                        },
                    },
                }))
            context = ServerContext(argparse.Namespace(
                config=[config_path],
                recursive=False,
                state_directory=os.path.join(temp_dir, 'state'),
            ))
            try:
                self.assertTrue(context.start(context.compile()).attempt.applied)
                coordinator = context.coordinator
                assert coordinator is not None
                deadline = time.monotonic() + 10.
                while not all(
                        instance.process_state is ProcessState.RUNNING
                        for instance in coordinator.engine.state.instances.values()
                ):
                    self.assertLess(time.monotonic(), deadline)
                    coordinator.poll(timeout=.1)
                process_manager = context._injector.provide(ProcessManager)
                pids = [state.pid for state in process_manager.snapshot_states()]
                self.assertEqual(len(pids), 1)

                context._injector.provide(FdioManager).register(FailingFdioHandler())
                with self.assertRaisesRegex(RuntimeError, 'reactor handler failed') as raised:
                    supervise_loop(context)
                self.assertEqual(report_failure(context.codec, raised.exception, supervising=True), 70)
                self.assertTrue(process_manager.has_processes())
            finally:
                context.close()

            self.assertFalse(process_manager.has_processes())
            with self.assertRaises(ChildProcessError):
                os.waitpid(pids[0], os.WNOHANG)

    def test_server_context_resolves_relative_paths_before_chdir(self) -> None:
        context = ServerContext(argparse.Namespace(
            config=['./relative.yml'],
            recursive=False,
            state_directory='./relative-state',
        ))
        self.addCleanup(context.close)
        bootstrap = context._injector.provide(ControlBootstrapConfig)
        self.assertTrue(os.path.isabs(bootstrap.paths[0]))
        self.assertTrue(os.path.isabs(bootstrap.state_directory or ''))

    def test_cli_config_check_and_service_template(self) -> None:
        artifact = os.path.join(os.path.dirname(os.path.dirname(__file__)), '_bin', 'systevisor.py')
        with tempfile.TemporaryDirectory() as temp_dir:
            good_cfg = os.path.join(temp_dir, 'good.json')
            bad_cfg = os.path.join(temp_dir, 'bad.json')
            with open(good_cfg, 'w') as handle:
                handle.write(json.dumps({'units': {'ok': {'exec': {'argv': [true_bin()]}}}}))
            with open(bad_cfg, 'w') as handle:
                handle.write(json.dumps({'units': {'bad': {'exec': {'argv': []}}}}))

            ok = subprocess.run(
                [sys.executable, artifact, 'config-check', '-c', good_cfg],
                capture_output=True,
                text=True,
                timeout=15.,
                check=False,
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertTrue(json.loads(ok.stdout)['snapshot'] is not None)

            bad = subprocess.run(
                [sys.executable, artifact, 'config-check', '-c', bad_cfg],
                capture_output=True,
                text=True,
                timeout=15.,
                check=False,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn('empty_argv', bad.stderr)

            sd = subprocess.run(
                [sys.executable, artifact, 'service-template', 'systemd', '--executable', '/opt/sv', '-c', good_cfg],
                capture_output=True,
                text=True,
                timeout=15.,
                check=False,
            )
            self.assertEqual(sd.returncode, 0, sd.stderr)
            self.assertIn('[Service]', sd.stdout)

            ld = subprocess.run(
                [sys.executable, artifact, 'service-template', 'launchd', '--executable', '/opt/sv', '-c', good_cfg],
                capture_output=True,
                text=True,
                timeout=15.,
                check=False,
            )
            self.assertEqual(ld.returncode, 0, ld.stderr)
            self.assertIn('<plist', ld.stdout)

    def test_cli_client_events_logs_and_sighup_reload(self) -> None:
        artifact = os.path.join(os.path.dirname(os.path.dirname(__file__)), '_bin', 'systevisor.py')
        with tempfile.TemporaryDirectory() as temp_dir:
            sock_path = os.path.join(temp_dir, 'ctl.sock')
            cfg_path = os.path.join(temp_dir, 'cfg.json')
            with open(cfg_path, 'w') as handle:
                json.dump({
                    'manager': {'observation': {'enabled': False}},
                    'api': {'unix_socket': sock_path},
                    'units': {
                        'greeter': {
                            'exec': {'argv': ['/bin/sh', '-c', 'printf "hello-from-cli\\n"; exec sleep 600']},
                            'restart': {'mode': 'never', 'start_secs': 0},
                        },
                    },
                }, handle)

            server = subprocess.Popen(
                [sys.executable, artifact, 'serve', '-c', cfg_path, '--state-directory', os.path.join(temp_dir, 'st')],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            def cli(*cmd: str) -> subprocess.CompletedProcess:
                return subprocess.run(
                    [sys.executable, artifact, '--endpoint', f'unix:{sock_path}', *cmd],
                    capture_output=True,
                    text=True,
                    timeout=15.,
                    check=False,
                )

            try:
                # Wait for unit running and log emitted.
                deadline = time.monotonic() + 15.
                while time.monotonic() < deadline:
                    if os.path.exists(sock_path):
                        res = cli('units')
                        if res.returncode == 0 and '"running"' in res.stdout:
                            break
                    time.sleep(.05)
                else:
                    self.fail('server never became ready')

                # 1) Non-follow logs must decode raw log bytes (not raw JSON base64).
                deadline = time.monotonic() + 10.
                log_out = ''
                while time.monotonic() < deadline:
                    lres = cli('logs', '1', 'stdout')
                    if lres.returncode == 0 and 'hello-from-cli' in lres.stdout:
                        log_out = lres.stdout
                        break
                    time.sleep(.05)
                self.assertEqual(log_out, 'hello-from-cli\n')

                # 2) Non-follow events with 0 matching events must output empty string (never "null").
                ev_empty = cli('events', '--after', '999999')
                self.assertEqual(ev_empty.returncode, 0, ev_empty.stderr)
                self.assertEqual(ev_empty.stdout, '')

                # 3) Non-follow events with multiple events must be valid NDJSON lines.
                ev_all = cli('events', '--after', '0')
                self.assertEqual(ev_all.returncode, 0, ev_all.stderr)
                lines = [json.loads(line) for line in ev_all.stdout.splitlines() if line.strip()]
                self.assertGreaterEqual(len(lines), 2)

                # 4) End-to-end SIGHUP live reload adds a second unit cleanly.
                with open(cfg_path, 'w') as handle:
                    json.dump({
                        'manager': {'observation': {'enabled': False}},
                        'api': {'unix_socket': sock_path},
                        'units': {
                            'greeter': {
                                'exec': {'argv': ['/bin/sh', '-c', 'printf "hello-from-cli\\n"; exec sleep 600']},
                                'restart': {'mode': 'never', 'start_secs': 0},
                            },
                            'second': {
                                'exec': {'argv': ['/bin/sleep', '600']},
                                'restart': {'mode': 'never', 'start_secs': 0},
                            },
                        },
                    }, handle)
                os.kill(server.pid, signal.SIGHUP)
                deadline = time.monotonic() + 10.
                while time.monotonic() < deadline:
                    ures = cli('units')
                    if ures.returncode == 0:
                        insts = {i['unit_name']: i['process_state'] for i in json.loads(ures.stdout)['instances']}
                        if insts.get('second') == 'running':
                            break
                    time.sleep(.05)
                else:
                    self.fail('SIGHUP reload did not start added unit')

                sres = cli('shutdown')
                self.assertEqual(sres.returncode, 0, sres.stderr)
                self.assertEqual(server.wait(timeout=15.), 0)
            finally:
                if server.poll() is None:
                    server.terminate()
                    try:
                        server.wait(timeout=5.)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait()
                if server.stdout is not None:
                    server.stdout.close()
                if server.stderr is not None:
                    server.stderr.close()
