# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import ctypes
import dataclasses as dc
import grp
import os
import pwd
import resource
import sys
import typing as ta

from omcore.lite.abstract import Abstract
from omcore.os.setproctitle import setproctitle

from ..configs.models import ManagerConfig
from .pidfile import PlatformError


##


_PLATFORM_PR_SET_CHILD_SUBREAPER = 36


@dc.dataclass(frozen=True)
class ProcessBootstrapState:
    pid: int
    is_pid_one: bool
    subreaper_enabled: bool
    systemd_notify: bool
    launchd_job: bool


class ProcessBootstrap(Abstract):
    @abc.abstractmethod
    def bootstrap(self, config: ManagerConfig) -> ProcessBootstrapState:
        raise NotImplementedError

    def notify_ready(self) -> None:
        pass

    def notify_failed(self, message: str = '') -> None:
        pass


def _platform_raise_resource_limit(resource_id: int, minimum: int, name: str) -> None:
    if minimum <= 0:
        return
    soft, hard = resource.getrlimit(resource_id)
    if soft == resource.RLIM_INFINITY or soft >= minimum:
        return
    target_hard = hard
    if hard != resource.RLIM_INFINITY and hard < minimum:
        if os.geteuid() == 0:
            target_hard = minimum
        else:
            raise PlatformError(
                f'{name} hard limit {hard} is below configured minimum {minimum}',
            )
    try:
        resource.setrlimit(resource_id, (minimum, target_hard))
    except (OSError, ValueError) as exc:
        raise PlatformError(f'could not raise {name} soft limit to {minimum}: {exc}') from exc


def _platform_enable_subreaper() -> bool:
    if not sys.platform.startswith('linux'):
        return False
    if os.getpid() == 1:  # type: ignore[unreachable,unused-ignore]
        return True
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = getattr(libc, 'prctl', None)
    if prctl is None:
        raise PlatformError('libc does not expose prctl for child-subreaper setup')
    prctl.argtypes = [
        ctypes.c_int,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_ulong,
    ]
    prctl.restype = ctypes.c_int
    ctypes.set_errno(0)
    if prctl(_PLATFORM_PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
        error_number = ctypes.get_errno()
        raise PlatformError(
            f'could not enable child subreaper: {os.strerror(error_number)}',
        )
    return True


def _platform_daemonize() -> int:
    read_fd, write_fd = os.pipe()
    os.set_inheritable(read_fd, False)
    os.set_inheritable(write_fd, False)
    first_pid = os.fork()
    if first_pid != 0:
        os.close(write_fd)
        chunks: ta.List[bytes] = []
        try:
            while True:
                chunk = os.read(read_fd, 4096)
                if not chunk:
                    break
                chunks.append(chunk)
        finally:
            os.close(read_fd)
        msg = b''.join(chunks)
        if msg == b'OK\n':
            os._exit(0)
        if msg:
            try:
                os.write(2, msg)
            except OSError:
                pass
        os._exit(2)

    os.close(read_fd)
    os.setsid()
    second_pid = os.fork()
    if second_pid != 0:
        os.close(write_fd)
        os._exit(0)

    null_read_fd = os.open(os.devnull, os.O_RDONLY)
    null_write_fd = os.open(os.devnull, os.O_WRONLY)
    try:
        if null_read_fd != 0:
            os.dup2(null_read_fd, 0)
        os.set_inheritable(0, True)
        if null_write_fd != 1:
            os.dup2(null_write_fd, 1)
        os.set_inheritable(1, True)
        if null_write_fd != 2:
            os.dup2(null_write_fd, 2)
        os.set_inheritable(2, True)
    finally:
        if null_read_fd > 2:
            os.close(null_read_fd)
        if null_write_fd > 2:
            os.close(null_write_fd)
    return write_fd


def _platform_drop_manager_identity(config: ManagerConfig) -> None:
    passwd_entry: ta.Any = None
    if config.user is not None:
        try:
            passwd_entry = pwd.getpwnam(config.user)
        except KeyError as exc:
            raise PlatformError(f'unknown manager user: {config.user!r}') from exc

    if config.group is not None:
        try:
            gid: ta.Optional[int] = grp.getgrnam(config.group).gr_gid
        except KeyError as exc:
            raise PlatformError(f'unknown manager group: {config.group!r}') from exc
    else:
        gid = passwd_entry.pw_gid if passwd_entry is not None else None
    uid = passwd_entry.pw_uid if passwd_entry is not None else None

    effective_uid = os.geteuid()
    if effective_uid != 0:
        if uid is not None and uid != effective_uid:
            raise PlatformError(f'cannot switch manager uid from {effective_uid} to {uid}')
        if gid is not None and gid != os.getegid():
            raise PlatformError(f'cannot switch manager gid from {os.getegid()} to {gid}')
        return

    if passwd_entry is not None:
        os.initgroups(passwd_entry.pw_name, ta.cast(int, gid))
    elif gid is not None:
        # Clear root supplementary groups when dropping group without switching user.
        os.setgroups([gid])
    if gid is not None:
        os.setgid(gid)
    if uid is not None:
        os.setuid(uid)


def platform_set_process_title(title: str) -> None:
    # Avoid invoking Darwin setproctitle which can load CoreFoundation/LaunchServices before os.fork() and trigger
    # macOS Objective-C fork-safety aborts in child processes.
    sys_platform: ta.Any = sys.platform
    if sys_platform == 'darwin':
        return
    setproctitle(title)


def _platform_detect_launchd_job() -> bool:
    xpc = os.environ.get('XPC_SERVICE_NAME')
    if xpc and xpc != '0':
        return True
    return bool(os.environ.get('LAUNCH_JOBKEY_LABEL'))


class PosixProcessBootstrap(ProcessBootstrap):
    def __init__(self) -> None:
        super().__init__()

        self._readiness_fd: ta.Optional[int] = None

    def _signal_parent(self, payload: bytes) -> None:
        fd = self._readiness_fd
        if fd is None:
            return
        self._readiness_fd = None
        try:
            if payload:
                offset = 0
                while offset < len(payload):
                    offset += os.write(fd, payload[offset:])
        except OSError:
            pass
        finally:
            try:
                os.close(fd)
            except OSError:
                pass

    def notify_ready(self) -> None:
        self._signal_parent(b'OK\n')

    def notify_failed(self, message: str = '') -> None:
        text = f'daemon startup failed: {message}\n' if message else ''
        self._signal_parent(text.encode('utf-8', errors='replace'))

    def bootstrap(self, config: ManagerConfig) -> ProcessBootstrapState:
        if not config.foreground:
            self._readiness_fd = _platform_daemonize()

        try:
            if config.working_directory is not None:
                try:
                    os.chdir(config.working_directory)
                except OSError as exc:
                    raise PlatformError(
                        f'could not change manager working directory to {config.working_directory!r}: {exc}',
                    ) from exc
            os.umask(config.umask)

            if hasattr(resource, 'RLIMIT_NOFILE'):
                _platform_raise_resource_limit(resource.RLIMIT_NOFILE, config.min_fds, 'RLIMIT_NOFILE')
            if hasattr(resource, 'RLIMIT_NPROC'):
                _platform_raise_resource_limit(resource.RLIMIT_NPROC, config.min_procs, 'RLIMIT_NPROC')

            subreaper_enabled = config.subreaper and _platform_enable_subreaper()
            _platform_drop_manager_identity(config)
            if config.process_title is not None:
                platform_set_process_title(config.process_title)
        except BaseException as exc:
            self.notify_failed(f'{type(exc).__name__}: {exc}')
            raise

        return ProcessBootstrapState(
            pid=os.getpid(),
            is_pid_one=os.getpid() == 1,
            subreaper_enabled=subreaper_enabled,
            systemd_notify=bool(os.environ.get('NOTIFY_SOCKET')),
            launchd_job=_platform_detect_launchd_job(),
        )
