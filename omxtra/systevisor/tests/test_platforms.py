# ruff: noqa: LOG001 PTH100 PTH118 PTH123 PT009 UP006 UP007 UP045
import dataclasses as dc
import logging
import os
import os.path
import plistlib
import socket
import tempfile
import typing as ta
import unittest

from ..configs.models import ManagerConfig
from ..configs.models import ManagerLogConfig
from ..platforms.runtime import ManagerLogging
from ..platforms.runtime import ManagerRuntime
from ..platforms.runtime import PidFileManager
from ..platforms.runtime import PlatformError
from ..platforms.runtime import ProcessBootstrap
from ..platforms.runtime import ProcessBootstrapState
from ..platforms.runtime import ServiceNotifier
from ..platforms.runtime import SystemdServiceNotifier
from ..platforms.services import ServiceTemplateConfig
from ..platforms.services import render_launchd_plist
from ..platforms.services import render_systemd_service


class StubProcessBootstrap(ProcessBootstrap):
    def __init__(self) -> None:
        self.config: ta.Optional[ManagerConfig] = None

    def bootstrap(self, config: ManagerConfig) -> ProcessBootstrapState:
        self.config = config
        return ProcessBootstrapState(
            pid=123,
            is_pid_one=False,
            subreaper_enabled=False,
            systemd_notify=False,
            launchd_job=False,
        )


class StubServiceNotifier(ServiceNotifier):
    def __init__(self) -> None:
        self.messages: ta.List[str] = []

    def notify(self, message: str) -> bool:
        self.messages.append(message)
        return True


class TestPlatforms(unittest.TestCase):
    def test_pidfile_is_locked_and_replacement_is_not_unlinked(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'systevisor.pid')
            first = PidFileManager()
            second = PidFileManager()
            first.acquire(path)
            self.addCleanup(first.close)

            with self.assertRaises(PlatformError):
                second.acquire(path)

            moved_path = os.path.join(temp_dir, 'original.pid')
            os.rename(path, moved_path)
            with open(path, 'w') as replacement_file:
                replacement_file.write('replacement\n')
            first.close()

            with open(path) as replacement_file:
                self.assertEqual(replacement_file.read(), 'replacement\n')

    def test_manager_logging_owns_only_its_handlers_and_reconfigures(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'manager.log')
            target = logging.Logger('systevisor-platform-test')
            unrelated = logging.NullHandler()
            target.addHandler(unrelated)
            manager_logging = ManagerLogging(target)
            self.addCleanup(manager_logging.close)
            manager_logging.configure(ManagerLogConfig(
                level='INFO',
                stderr=False,
                file=path,
                max_bytes=1024,
                backups=1,
            ))
            target.info('first-message')
            for handler in target.handlers:
                handler.flush()

            manager_logging.configure(ManagerLogConfig(level='ERROR', stderr=False))

            self.assertIn(unrelated, target.handlers)
            self.assertEqual(target.level, logging.ERROR)
            with open(path) as log_file:
                self.assertIn('first-message', log_file.read())

    def test_manager_runtime_reloads_only_live_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            bootstrap = StubProcessBootstrap()
            notifier = StubServiceNotifier()
            logging_manager = ManagerLogging(logging.Logger('systevisor-runtime-test'))
            pid_file_manager = PidFileManager()
            runtime = ManagerRuntime(bootstrap, logging_manager, pid_file_manager, notifier)
            config = ManagerConfig(
                process_title=None,
                pid_file=os.path.join(temp_dir, 'systevisor.pid'),
                log=ManagerLogConfig(stderr=False),
            )
            runtime.setup(config)
            self.addCleanup(runtime.close)
            runtime.ready()

            changed = dc.replace(
                config,
                strip_ansi=True,
                log=ManagerLogConfig(level='DEBUG', stderr=False),
            )
            runtime.prepare(changed).commit()

            assert runtime.state is not None
            self.assertEqual(runtime.state.config, changed)
            self.assertTrue(runtime.state.ready)
            self.assertTrue(any(message.startswith('READY=1') for message in notifier.messages))
            with self.assertRaises(PlatformError):
                runtime.prepare(dc.replace(changed, pid_file=os.path.join(temp_dir, 'other.pid')))

    def test_systemd_notifier_uses_notify_socket_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'notify.sock')
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as server:
                server.bind(path)
                server.settimeout(2.)
                notifier = SystemdServiceNotifier(path)

                self.assertTrue(notifier.notify('READY=1\nSTATUS=ready'))
                self.assertEqual(server.recv(4096), b'READY=1\nSTATUS=ready')

    def test_service_templates_are_direct_exec_and_opaque(self) -> None:
        config = ServiceTemplateConfig(
            executable='/opt/systevisor/systevisor.py',
            config_paths=('/etc/systevisor/config %.yml',),
            identifier='com.example.systevisor',
            recursive=True,
        )

        systemd = render_systemd_service(config)
        self.assertIn('Type=notify', systemd)
        # Only the manager is signalled to stop, but nothing it leaves behind is left running.
        self.assertIn('KillMode=mixed', systemd)
        self.assertNotIn('TimeoutStopSec', systemd)
        self.assertIn(
            'TimeoutStopSec=150',
            render_systemd_service(dc.replace(config, stop_timeout_secs=150.)),
        )
        self.assertIn('config %%.yml', systemd)
        plist = plistlib.loads(render_launchd_plist(config).encode('utf-8'))
        self.assertEqual(plist['Label'], 'com.example.systevisor')
        self.assertEqual(plist['ProgramArguments'][0], '/opt/systevisor/systevisor.py')
        self.assertIn('/etc/systevisor/config %.yml', plist['ProgramArguments'])

        # Escapes '$' -> '$$' in systemd ExecStart, formats large TimeoutStopSec without scientific notation,
        # rejects newline injection in identifier, and emits launchd ExitTimeOut.
        dollar_cfg = ServiceTemplateConfig(
            executable='/opt/systevisor/systevisor.py',
            config_paths=('/etc/app/$HOME/cfg.yml',),
            identifier='my.svc',
            stop_timeout_secs=1_000_000.,
        )
        sd_dollar = render_systemd_service(dollar_cfg)
        self.assertIn('/etc/app/$$HOME/cfg.yml', sd_dollar)
        self.assertIn('TimeoutStopSec=1000000', sd_dollar)
        self.assertNotIn('1e+', sd_dollar)
        plist_timeout = plistlib.loads(render_launchd_plist(dollar_cfg).encode('utf-8'))
        self.assertEqual(plist_timeout['ExitTimeOut'], 1_000_000)

        with self.assertRaises(ValueError):
            render_systemd_service(dc.replace(config, identifier='bad\nExecStart=/bin/sh'))

    def test_pidfile_rejects_symlink_and_empty_notify_socket_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            target = os.path.join(temp_dir, 'real.txt')
            with open(target, 'w', encoding='utf-8') as fh:
                fh.write('keep')
            link = os.path.join(temp_dir, 'link.pid')
            os.symlink(target, link)
            mgr = PidFileManager()
            with self.assertRaises(PlatformError):
                mgr.acquire(link)
            with open(target, encoding='utf-8') as fh:
                self.assertEqual(fh.read(), 'keep')

        self.assertFalse(SystemdServiceNotifier('').notify('READY=1'))

    def test_manager_logging_rollback_does_not_create_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = os.path.join(temp_dir, 'rolled-back.log')
            logger = logging.getLogger('systevisor.test.platform.rollback')
            logger.propagate = False
            mgr = ManagerLogging(logger)
            change = mgr.prepare(ManagerLogConfig(file=log_path, stderr=False))
            change.rollback()
            self.assertFalse(os.path.exists(log_path))
            mgr.close()
