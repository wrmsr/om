# @om-lite
# ruff: noqa: UP006 UP007 UP037 UP045
import dataclasses as dc
import os
import typing as ta

from ..configs.models import CgroupManagerConfig
from ..configs.models import ManagerConfig
from ..configs.models import ManagerLogConfig
from ..configs.models import ObservationConfig
from ..configs.models import SelfUpdateConfig
from ..configs.snapshots import ConfigSnapshot
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from .daemon import PosixProcessBootstrap
from .daemon import ProcessBootstrap
from .daemon import ProcessBootstrapState
from .daemon import platform_set_process_title
from .logging import ManagerLogging
from .logging import PreparedManagerLogging
from .notify import ServiceNotifier
from .notify import SystemdServiceNotifier
from .pidfile import PidFileManager
from .pidfile import PidFileState
from .pidfile import PlatformError


__all__ = (
    'ManagerLogging',
    'ManagerRuntime',
    'ManagerRuntimeState',
    'PidFileManager',
    'PidFileState',
    'PlatformError',
    'PosixProcessBootstrap',
    'PreparedManagerLogging',
    'PreparedManagerRuntimeChange',
    'ProcessBootstrap',
    'ProcessBootstrapState',
    'ServiceNotifier',
    'SystemdServiceNotifier',
)


##


@dc.dataclass(frozen=True)
class ManagerRuntimeState:
    bootstrap: ProcessBootstrapState
    config: ManagerConfig
    pid_file: ta.Optional[PidFileState]
    ready: bool = False
    stopping: bool = False


class PreparedManagerRuntimeChange:
    def __init__(
            self,
            owner: 'ManagerRuntime',
            config: ManagerConfig,
            logging_change: ta.Optional[PreparedManagerLogging],
    ) -> None:
        super().__init__()

        self._owner = owner
        self._config = config
        self._logging_change = logging_change
        self._finished = False

    def commit(self) -> None:
        if self._finished:
            raise PlatformError('manager runtime change is already finished')
        if self._logging_change is not None:
            self._logging_change.commit()
        self._owner._commit_config(self._config)  # noqa: SLF001
        self._finished = True

    def rollback(self) -> None:
        if self._finished:
            return
        if self._logging_change is not None:
            self._logging_change.rollback()
        self._finished = True


class ManagerRuntime(HandoffParticipant):
    def __init__(
            self,
            bootstrap: ProcessBootstrap,
            logging_manager: ManagerLogging,
            pid_file_manager: PidFileManager,
            notifier: ServiceNotifier,
    ) -> None:
        super().__init__()

        self._bootstrap = bootstrap
        self._logging_manager = logging_manager
        self._pid_file_manager = pid_file_manager
        self._notifier = notifier
        self._state: ta.Optional[ManagerRuntimeState] = None

    @property
    def handoff_section(self) -> str:
        return 'platform'

    @property
    def handoff_order(self) -> int:
        return 15

    @property
    def state(self) -> ta.Optional[ManagerRuntimeState]:
        return self._state

    @property
    def pid_file_fd(self) -> ta.Optional[int]:
        return self._pid_file_manager.fd

    def setup(self, config: ManagerConfig) -> ManagerRuntimeState:
        if self._state is not None:
            raise PlatformError('manager runtime is already set up')
        bootstrap_state = self._bootstrap.bootstrap(config)
        try:
            self._logging_manager.configure(config.log)
            pid_file = self._pid_file_manager.acquire(config.pid_file) if config.pid_file is not None else None
        except BaseException as exc:
            self._bootstrap.notify_failed(f'{type(exc).__name__}: {exc}')
            self._logging_manager.close()
            raise
        self._state = ManagerRuntimeState(
            bootstrap=bootstrap_state,
            config=config,
            pid_file=pid_file,
        )
        self._notifier.notify(f'STATUS={config.identifier} is starting')
        return self._state

    def rehydrate(
            self,
            state: ManagerRuntimeState,
            pid_file_fd: ta.Optional[int],
    ) -> ManagerRuntimeState:
        if self._state is not None:
            raise PlatformError('manager runtime can only be rehydrated before setup')
        if state.bootstrap.pid != os.getpid() or state.bootstrap.is_pid_one != (os.getpid() == 1):
            raise PlatformError('manager bootstrap identity changed across exec')
        if (state.pid_file is None) != (pid_file_fd is None):
            raise PlatformError('pidfile state and descriptor do not match')
        self._logging_manager.configure(state.config.log)
        try:
            if state.pid_file is not None:
                self._pid_file_manager.rehydrate(state.pid_file, ta.cast(int, pid_file_fd))
        except BaseException:
            self._logging_manager.close()
            raise
        if state.config.process_title is not None:
            platform_set_process_title(state.config.process_title)
        self._state = dc.replace(state, ready=False, stopping=False)
        self._notifier.notify(f'STATUS={state.config.identifier} resumed after self-update')
        return self._state

    # --- HandoffParticipant ---

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        state = self._state
        if state is None:
            return None
        pid_file_data: ta.Optional[ta.Dict[str, ta.Any]] = None
        if state.pid_file is not None and self._pid_file_manager.fd is not None:
            fd_key = 'pidfile'
            ctx.fds.register(fd_key, self._pid_file_manager.fd, kind='pidfile', meta={'path': state.pid_file.path})
            pid_file_data = {
                'fd_key': fd_key,
                'path': state.pid_file.path,
                'pid': state.pid_file.pid,
                'device': state.pid_file.device,
                'inode': state.pid_file.inode,
            }
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={
                'bootstrap': {
                    'pid': state.bootstrap.pid,
                    'is_pid_one': state.bootstrap.is_pid_one,
                    'subreaper_enabled': state.bootstrap.subreaper_enabled,
                    'systemd_notify': state.bootstrap.systemd_notify,
                    'launchd_job': state.bootstrap.launchd_job,
                },
                'pid_file': pid_file_data,
            },
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            raise HandoffSectionError('missing platform handoff section')
        bootstrap = section.data.get('bootstrap')
        if not isinstance(bootstrap, ta.Mapping) or not isinstance(bootstrap.get('pid'), int):
            raise HandoffSectionError('invalid platform bootstrap handoff section')
        pid_file = section.data.get('pid_file')
        if pid_file is not None:
            if not isinstance(pid_file, ta.Mapping):
                raise HandoffSectionError('invalid platform pid_file handoff section')
            ctx.fds.require(str(pid_file.get('fd_key', 'pidfile')), kind='pidfile')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        if section is None:
            raise HandoffSectionError('missing platform handoff section')
        raw_boot = section.data['bootstrap']
        bootstrap = ProcessBootstrapState(
            pid=int(raw_boot['pid']),
            is_pid_one=bool(raw_boot.get('is_pid_one', False)),
            subreaper_enabled=bool(raw_boot.get('subreaper_enabled', False)),
            systemd_notify=bool(raw_boot.get('systemd_notify', False)),
            launchd_job=bool(raw_boot.get('launchd_job', False)),
        )
        raw_pf = section.data.get('pid_file')
        pid_file_state: ta.Optional[PidFileState] = None
        pid_file_fd: ta.Optional[int] = None
        if raw_pf is not None:
            pid_file_fd = ctx.fds.require(str(raw_pf.get('fd_key', 'pidfile')), kind='pidfile').fd
            pid_file_state = PidFileState(
                path=str(raw_pf['path']),
                pid=int(raw_pf['pid']),
                device=int(raw_pf['device']),
                inode=int(raw_pf['inode']),
            )
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        manager_cfg = snapshot.config.manager if snapshot is not None else ManagerConfig()
        self.rehydrate(
            ManagerRuntimeState(
                bootstrap=bootstrap,
                config=manager_cfg,
                pid_file=pid_file_state,
            ),
            pid_file_fd,
        )

    @staticmethod
    def _immutable_config(config: ManagerConfig) -> ManagerConfig:
        # Fields that can safely change live during reload are normalized out before comparing bootstrap invariants.
        return dc.replace(
            config,
            log=ManagerLogConfig(),
            observation=ObservationConfig(),
            self_update=SelfUpdateConfig(),
            cgroups=CgroupManagerConfig(),
            reap_unknown_children=False,
            process_title=None,
            strip_ansi=False,
            retained_child_log_runs=0,
        )

    def prepare(self, config: ManagerConfig) -> PreparedManagerRuntimeChange:
        state = self._state
        if state is None:
            raise PlatformError('manager runtime is not set up')
        if self._immutable_config(config) != self._immutable_config(state.config):
            raise PlatformError('manager bootstrap fields cannot change during live reload')
        if config.process_title is not None and '\x00' in config.process_title:
            raise PlatformError('manager process title may not contain NUL')
        logging_change = self._logging_manager.prepare(config.log) if config.log != state.config.log else None
        return PreparedManagerRuntimeChange(self, config, logging_change)

    def _commit_config(self, config: ManagerConfig) -> None:
        state = self._state
        if state is None:
            raise PlatformError('manager runtime is not set up')
        if config.process_title != state.config.process_title:
            platform_set_process_title(config.process_title or config.identifier)
        self._state = dc.replace(state, config=config)
        self._notifier.notify(f'STATUS={config.identifier} configuration applied')

    def ready(self) -> None:
        state = self._state
        if state is None:
            raise PlatformError('manager runtime is not set up')
        if state.ready:
            return
        self._notifier.notify(f'READY=1\nSTATUS={state.config.identifier} is ready\nMAINPID={state.bootstrap.pid}')
        self._bootstrap.notify_ready()
        self._state = dc.replace(state, ready=True)

    def stopping(self) -> None:
        state = self._state
        if state is None or state.stopping:
            return
        self._notifier.notify(f'STOPPING=1\nSTATUS={state.config.identifier} is stopping')
        self._state = dc.replace(state, stopping=True)

    def close(self) -> None:
        try:
            self._bootstrap.notify_failed('manager closed before becoming ready')
            self.stopping()
        finally:
            try:
                self._pid_file_manager.close()
            finally:
                self._logging_manager.close()
                self._state = None
