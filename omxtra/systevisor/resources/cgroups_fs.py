# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import dataclasses as dc
import enum
import errno
import os
import os.path
import re
import stat
import sys
import typing as ta

from omcore.lite.abstract import Abstract

from ..configs.models import CgroupConfig
from ..utils.identities import InstanceId
from ..utils.identities import RunId


##


CGROUP_INCARNATION_RE = re.compile(r'[0-9]+\.[0-9]+')

# Also matches names from before they carried an incarnation, so those are swept too.
CGROUP_RUN_NAME_RE = re.compile(r'sv-(?:[0-9]+\.[0-9]+-)?[0-9]+-[0-9a-f]{16}')


class CgroupError(Exception):
    pass


class CgroupRunStatus(enum.Enum):
    PREPARED = 'prepared'
    ACTIVE = 'active'
    RETIRED_POPULATED = 'retired_populated'
    REMOVED = 'removed'
    CLEANUP_FAILED = 'cleanup_failed'


@dc.dataclass(frozen=True)
class CgroupPreparedRun:
    path: str
    procs_fd: int


@dc.dataclass(frozen=True)
class CgroupCounters:
    cpu_usage_usec: ta.Optional[int] = None
    cpu_user_usec: ta.Optional[int] = None
    cpu_system_usec: ta.Optional[int] = None
    cpu_throttled_usec: ta.Optional[int] = None
    cpu_nr_throttled: ta.Optional[int] = None
    memory_current_bytes: ta.Optional[int] = None
    memory_peak_bytes: ta.Optional[int] = None
    memory_swap_current_bytes: ta.Optional[int] = None
    pids_current: ta.Optional[int] = None
    io_read_bytes: ta.Optional[int] = None
    io_write_bytes: ta.Optional[int] = None
    io_read_operations: ta.Optional[int] = None
    io_write_operations: ta.Optional[int] = None
    populated: ta.Optional[bool] = None


@dc.dataclass(frozen=True)
class CgroupSweep:
    removed: ta.Sequence[str] = ()
    populated: ta.Sequence[str] = ()


@dc.dataclass(frozen=True)
class CgroupRunState:
    state_schema_version: int
    run_id: RunId
    instance_id: InstanceId
    path: str
    config: CgroupConfig
    status: CgroupRunStatus
    pid: ta.Optional[int] = None
    cleanup_error: ta.Optional[str] = None


class CgroupFs(Abstract):
    @abc.abstractmethod
    def validate_root(self, root: str, configs: ta.Iterable[CgroupConfig]) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def create_run(
            self,
            root: str,
            name: str,
            config: CgroupConfig,
    ) -> CgroupPreparedRun:
        raise NotImplementedError

    @abc.abstractmethod
    def finish_spawn(self, prepared: CgroupPreparedRun) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def abort_run(self, prepared: CgroupPreparedRun) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def retire_run(self, path: str) -> ta.Tuple[bool, bool]:
        raise NotImplementedError

    @abc.abstractmethod
    def sweep_stale(self, root: str, keep_prefix: str) -> CgroupSweep:
        raise NotImplementedError

    @abc.abstractmethod
    def sample(self, path: str) -> CgroupCounters:
        raise NotImplementedError


def _cgroup_read_text(path: str) -> str:
    with open(path, encoding='utf-8') as input_file:
        return input_file.read().strip()


def _cgroup_read_optional_int(path: str) -> ta.Optional[int]:
    try:
        value = _cgroup_read_text(path)
    except OSError:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _cgroup_read_keyed(path: str) -> ta.Mapping[str, int]:
    try:
        value = _cgroup_read_text(path)
    except OSError:
        return {}
    result: ta.Dict[str, int] = {}
    for line in value.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        try:
            result[parts[0]] = int(parts[1])
        except ValueError:
            continue
    return result


def _cgroup_write_file(path: str, value: str) -> None:
    flags = os.O_WRONLY | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags)
    try:
        data = value.encode('ascii')
        offset = 0
        while offset < len(data):
            offset += os.write(fd, data[offset:])
    finally:
        os.close(fd)


def _cgroup_is_cgroup2_mount(root: str) -> bool:
    """Check /proc/self/mounts for the longest-prefix mountpoint covering root and verify fs type is cgroup2."""

    real_root = os.path.realpath(root)
    best_mount: ta.Optional[str] = None
    best_fstype: ta.Optional[str] = None
    try:
        with open('/proc/self/mounts', encoding='utf-8') as handle:
            for line in handle:
                parts = line.split()
                if len(parts) < 3:
                    continue
                mount_point = parts[1].replace(r'\040', ' ')
                fs_type = parts[2]
                if real_root == mount_point or real_root.startswith(mount_point.rstrip('/') + '/'):
                    if best_mount is None or len(mount_point) >= len(best_mount):
                        best_mount = mount_point
                        best_fstype = fs_type
    except OSError:
        return True
    return best_fstype == 'cgroup2'


class SystemCgroupFs(CgroupFs):
    def __init__(self, *, verify_fs_type: bool = True) -> None:
        super().__init__()

        self._verify_fs_type = verify_fs_type

    def validate_root(self, root: str, configs: ta.Iterable[CgroupConfig]) -> None:
        if sys.platform != 'linux':
            raise CgroupError('cgroup v2 isolation is supported only on Linux')
        try:  # type: ignore[unreachable,unused-ignore]
            root_stat = os.stat(root, follow_symlinks=False)
        except OSError as exc:
            raise CgroupError(f'cannot inspect delegated cgroup root {root!r}: {exc}') from exc
        if not stat.S_ISDIR(root_stat.st_mode):
            raise CgroupError(f'delegated cgroup root is not a directory: {root!r}')
        if self._verify_fs_type and not _cgroup_is_cgroup2_mount(root):
            raise CgroupError(f'delegated cgroup root is not on a cgroup2 filesystem: {root!r}')
        for name in ('cgroup.controllers', 'cgroup.procs'):
            if not os.path.isfile(os.path.join(root, name)):
                raise CgroupError(f'not a delegated cgroup v2 root; missing {name}: {root!r}')
        if not os.access(root, os.W_OK | os.X_OK):
            raise CgroupError(f'delegated cgroup root is not writable: {root!r}')
        enabled_controllers = frozenset(
            _cgroup_read_text(os.path.join(root, 'cgroup.subtree_control')).split(),
        )
        required_controllers: ta.Set[str] = set()
        for config in configs:
            if config.cpu_weight is not None or config.cpu_quota_usec is not None:
                required_controllers.add('cpu')
            if any(value is not None for value in (
                    config.memory_low_bytes,
                    config.memory_high_bytes,
                    config.memory_max_bytes,
            )):
                required_controllers.add('memory')
            if config.pids_max is not None:
                required_controllers.add('pids')
        missing_controllers = required_controllers - enabled_controllers
        if missing_controllers:
            raise CgroupError(
                f'delegated cgroup root has disabled controllers: {", ".join(sorted(missing_controllers))}',
            )

    def create_run(
            self,
            root: str,
            name: str,
            config: CgroupConfig,
    ) -> CgroupPreparedRun:
        path = os.path.join(root, name)
        try:
            os.mkdir(path, 0o700)
        except OSError as exc:
            raise CgroupError(f'cannot create run cgroup {path!r}: {exc}') from exc

        procs_fd = -1
        try:
            settings: ta.List[ta.Tuple[str, str]] = []
            if config.cpu_weight is not None:
                settings.append(('cpu.weight', f'{config.cpu_weight}\n'))
            if config.cpu_quota_usec is not None:
                settings.append(('cpu.max', f'{config.cpu_quota_usec} {config.cpu_period_usec}\n'))
            for file_name, value in (
                    ('memory.low', config.memory_low_bytes),
                    ('memory.high', config.memory_high_bytes),
                    ('memory.max', config.memory_max_bytes),
                    ('pids.max', config.pids_max),
            ):
                if value is not None:
                    settings.append((file_name, f'{value}\n'))
            for file_name, setting_value in settings:
                _cgroup_write_file(os.path.join(path, file_name), setting_value)
            procs_fd = os.open(
                os.path.join(path, 'cgroup.procs'),
                os.O_WRONLY | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0),
            )
            return CgroupPreparedRun(path=path, procs_fd=procs_fd)
        except BaseException:
            if procs_fd >= 0:
                os.close(procs_fd)
            try:
                os.rmdir(path)
            except OSError:
                pass
            raise

    def finish_spawn(self, prepared: CgroupPreparedRun) -> None:
        try:
            os.close(prepared.procs_fd)
        except OSError:
            pass

    def abort_run(self, prepared: CgroupPreparedRun) -> bool:
        self.finish_spawn(prepared)
        try:
            os.rmdir(prepared.path)
        except FileNotFoundError:
            return True
        except OSError:
            return False
        return True

    def retire_run(self, path: str) -> ta.Tuple[bool, bool]:
        events = _cgroup_read_keyed(os.path.join(path, 'cgroup.events'))
        populated = bool(events.get('populated', 0))
        if populated:
            return False, True
        try:
            os.rmdir(path)
        except FileNotFoundError:
            return True, False
        except OSError as exc:
            if exc.errno in (errno.EBUSY, errno.ENOTEMPTY):
                return False, True
            raise CgroupError(f'cannot remove empty run cgroup {path!r}: {exc}') from exc
        return True, False

    def sweep_stale(self, root: str, keep_prefix: str) -> CgroupSweep:
        removed: ta.List[str] = []
        populated: ta.List[str] = []
        try:
            names = sorted(os.listdir(root))
        except OSError:
            return CgroupSweep()
        for name in names:
            if name.startswith(keep_prefix) or not CGROUP_RUN_NAME_RE.fullmatch(name):
                continue
            path = os.path.join(root, name)
            try:
                os.rmdir(path)
            except FileNotFoundError:
                continue
            except OSError as exc:
                if exc.errno in (errno.EBUSY, errno.ENOTEMPTY):
                    populated.append(path)
            else:
                removed.append(path)
        return CgroupSweep(removed=tuple(removed), populated=tuple(populated))

    def sample(self, path: str) -> CgroupCounters:
        cpu = _cgroup_read_keyed(os.path.join(path, 'cpu.stat'))
        events = _cgroup_read_keyed(os.path.join(path, 'cgroup.events'))
        io_values: ta.Dict[str, int] = {}
        try:
            io_text = _cgroup_read_text(os.path.join(path, 'io.stat'))
        except OSError:
            io_text = ''
        for line in io_text.splitlines():
            for item in line.split()[1:]:
                key, separator, raw_value = item.partition('=')
                if not separator:
                    continue
                try:
                    io_values[key] = io_values.get(key, 0) + int(raw_value)
                except ValueError:
                    continue
        return CgroupCounters(
            cpu_usage_usec=cpu.get('usage_usec'),
            cpu_user_usec=cpu.get('user_usec'),
            cpu_system_usec=cpu.get('system_usec'),
            cpu_throttled_usec=cpu.get('throttled_usec'),
            cpu_nr_throttled=cpu.get('nr_throttled'),
            memory_current_bytes=_cgroup_read_optional_int(os.path.join(path, 'memory.current')),
            memory_peak_bytes=_cgroup_read_optional_int(os.path.join(path, 'memory.peak')),
            memory_swap_current_bytes=_cgroup_read_optional_int(os.path.join(path, 'memory.swap.current')),
            pids_current=_cgroup_read_optional_int(os.path.join(path, 'pids.current')),
            io_read_bytes=io_values.get('rbytes'),
            io_write_bytes=io_values.get('wbytes'),
            io_read_operations=io_values.get('rios'),
            io_write_operations=io_values.get('wios'),
            populated=(bool(events['populated']) if 'populated' in events else None),
        )
