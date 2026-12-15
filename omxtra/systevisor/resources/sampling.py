# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import ctypes
import dataclasses as dc
import enum
import os
import sys
import typing as ta

from omcore.lite.abstract import Abstract

from ..runtime.processes import OwnedProcessState
from ..utils.io import read_proc_bytes


##


class ResourceSamplingError(Exception):
    pass


class ResourceIdentityError(ResourceSamplingError):
    pass


class ResourceSampleSource(enum.Enum):
    LINUX_PROCFS = 'linux_procfs'
    DARWIN_LIBPROC = 'darwin_libproc'


@dc.dataclass(frozen=True)
class ProcessResourceCounters:
    source: ResourceSampleSource
    birth_identity: ta.Optional[str]
    cpu_user_secs: ta.Optional[float] = None
    cpu_system_secs: ta.Optional[float] = None
    memory_rss_bytes: ta.Optional[int] = None
    memory_virtual_bytes: ta.Optional[int] = None
    thread_count: ta.Optional[int] = None
    minor_faults: ta.Optional[int] = None
    major_faults: ta.Optional[int] = None
    read_bytes: ta.Optional[int] = None
    write_bytes: ta.Optional[int] = None
    read_operations: ta.Optional[int] = None
    write_operations: ta.Optional[int] = None
    voluntary_context_switches: ta.Optional[int] = None
    involuntary_context_switches: ta.Optional[int] = None


class ProcessResourceSampler(Abstract):
    @abc.abstractmethod
    def sample(self, process: OwnedProcessState) -> ProcessResourceCounters:
        raise NotImplementedError


@dc.dataclass(frozen=True)
class LinuxProcStat:
    birth_identity: str
    cpu_user_ticks: int
    cpu_system_ticks: int
    rss_pages: int
    virtual_bytes: int
    thread_count: int
    minor_faults: int
    major_faults: int


def parse_linux_proc_stat(value: ta.Union[str, bytes], pid: int) -> LinuxProcStat:
    raw = value.encode('latin-1') if isinstance(value, str) else value
    close_paren = raw.rfind(b')')
    if close_paren < 0:
        raise ResourceSamplingError(f'malformed procfs stat for pid {pid}')
    fields = raw[close_paren + 2:].split()
    if len(fields) <= 21:
        raise ResourceSamplingError(f'truncated procfs stat for pid {pid}')
    try:
        return LinuxProcStat(
            birth_identity=fields[19].decode('ascii'),
            cpu_user_ticks=int(fields[11]),
            cpu_system_ticks=int(fields[12]),
            rss_pages=int(fields[21]),
            virtual_bytes=int(fields[20]),
            thread_count=int(fields[17]),
            minor_faults=int(fields[7]),
            major_faults=int(fields[9]),
        )
    except (IndexError, ValueError, UnicodeDecodeError) as exc:
        raise ResourceSamplingError(f'invalid procfs stat values for pid {pid}') from exc


def _resource_linux_proc_stat(pid: int) -> LinuxProcStat:
    try:
        raw = read_proc_bytes(f'/proc/{pid}/stat')
    except OSError as exc:
        raise ResourceSamplingError(f'cannot read procfs stat for pid {pid}: {exc}') from exc
    return parse_linux_proc_stat(raw, pid)


def _resource_linux_key_values(path: str, separator: bytes = b':') -> ta.Mapping[str, str]:
    try:
        raw = read_proc_bytes(path)
    except OSError:
        return {}
    values: ta.Dict[str, str] = {}
    for line in raw.splitlines():
        key, found, value = line.partition(separator)
        if found:
            values[key.decode('utf-8', 'replace').strip()] = value.decode('utf-8', 'replace').strip()
    return values


def _resource_optional_int(values: ta.Mapping[str, str], name: str) -> ta.Optional[int]:
    value = values.get(name)
    if value is None:
        return None
    try:
        return int(value.split()[0])
    except (IndexError, ValueError):
        return None


class LinuxProcfsResourceSampler(ProcessResourceSampler):
    def __init__(self) -> None:
        super().__init__()

        self._clock_ticks = int(os.sysconf('SC_CLK_TCK'))
        self._page_size = int(os.sysconf('SC_PAGE_SIZE'))

    def sample(self, process: OwnedProcessState) -> ProcessResourceCounters:
        first = _resource_linux_proc_stat(process.pid)
        if process.birth_identity is not None and first.birth_identity != process.birth_identity:
            raise ResourceIdentityError(
                f'pid {process.pid} birth identity changed for run {process.run_id}',
            )
        status = _resource_linux_key_values(f'/proc/{process.pid}/status')
        io_values = _resource_linux_key_values(f'/proc/{process.pid}/io')
        second = _resource_linux_proc_stat(process.pid)
        if second.birth_identity != first.birth_identity:
            raise ResourceIdentityError(
                f'pid {process.pid} changed identity while sampling run {process.run_id}',
            )
        return ProcessResourceCounters(
            source=ResourceSampleSource.LINUX_PROCFS,
            birth_identity=second.birth_identity,
            cpu_user_secs=second.cpu_user_ticks / self._clock_ticks,
            cpu_system_secs=second.cpu_system_ticks / self._clock_ticks,
            memory_rss_bytes=max(0, second.rss_pages) * self._page_size,
            memory_virtual_bytes=second.virtual_bytes,
            thread_count=second.thread_count,
            minor_faults=second.minor_faults,
            major_faults=second.major_faults,
            read_bytes=_resource_optional_int(io_values, 'read_bytes'),
            write_bytes=_resource_optional_int(io_values, 'write_bytes'),
            read_operations=_resource_optional_int(io_values, 'syscr'),
            write_operations=_resource_optional_int(io_values, 'syscw'),
            voluntary_context_switches=_resource_optional_int(status, 'voluntary_ctxt_switches'),
            involuntary_context_switches=_resource_optional_int(status, 'nonvoluntary_ctxt_switches'),
        )


class DarwinMachTimebaseInfo(ctypes.Structure):
    _fields_ = [
        ('numer', ctypes.c_uint32),
        ('denom', ctypes.c_uint32),
    ]


class DarwinProcTaskInfo(ctypes.Structure):
    _fields_ = [
        ('virtual_size', ctypes.c_uint64),
        ('resident_size', ctypes.c_uint64),
        ('total_user', ctypes.c_uint64),
        ('total_system', ctypes.c_uint64),
        ('threads_user', ctypes.c_uint64),
        ('threads_system', ctypes.c_uint64),
        ('policy', ctypes.c_int32),
        ('faults', ctypes.c_int32),
        ('pageins', ctypes.c_int32),
        ('cow_faults', ctypes.c_int32),
        ('messages_sent', ctypes.c_int32),
        ('messages_received', ctypes.c_int32),
        ('syscalls_mach', ctypes.c_int32),
        ('syscalls_unix', ctypes.c_int32),
        ('context_switches', ctypes.c_int32),
        ('thread_count', ctypes.c_int32),
        ('running_thread_count', ctypes.c_int32),
        ('priority', ctypes.c_int32),
    ]


class DarwinLibprocResourceSampler(ProcessResourceSampler):
    def __init__(self) -> None:
        super().__init__()

        self._libproc: ta.Optional[ctypes.CDLL] = None
        self._mach_tick_secs: ta.Optional[float] = None

    def _ensure_loaded(self) -> ta.Tuple[ta.Any, float]:
        if self._libproc is None:
            libproc = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
            proc_pidinfo = libproc.proc_pidinfo
            proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
            proc_pidinfo.restype = ctypes.c_int
            self._libproc = libproc

        if self._mach_tick_secs is None:
            # proc_taskinfo total_user/total_system are in Mach absolute time units (125/3 ns on Apple Silicon,
            # 1 ns on Intel); convert via mach_timebase_info rather than dividing raw ticks by 1e9.
            scale = 1. / 1_000_000_000.
            try:
                libsystem = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
                fn = libsystem.mach_timebase_info
                fn.argtypes = [ctypes.POINTER(DarwinMachTimebaseInfo)]
                fn.restype = ctypes.c_int
                info = DarwinMachTimebaseInfo()
                if fn(ctypes.byref(info)) == 0 and info.denom > 0:
                    scale = (float(info.numer) / float(info.denom)) / 1_000_000_000.
            except OSError:
                pass
            self._mach_tick_secs = scale

        return self._libproc.proc_pidinfo, self._mach_tick_secs

    def sample(self, process: OwnedProcessState) -> ProcessResourceCounters:
        if not _resource_is_darwin():
            raise ResourceSamplingError('Darwin libproc sampling is unavailable on this platform')
        proc_pidinfo, tick_secs = self._ensure_loaded()
        task_info = DarwinProcTaskInfo()
        size = ctypes.sizeof(task_info)
        ctypes.set_errno(0)
        result = proc_pidinfo(process.pid, 4, 0, ctypes.byref(task_info), size)
        if result != size:
            error_number = ctypes.get_errno()
            if error_number:
                raise ResourceSamplingError(
                    f'proc_pidinfo failed for pid {process.pid}: {os.strerror(error_number)}',
                )
            raise ResourceSamplingError(f'proc_pidinfo returned {result} bytes; expected {size}')
        return ProcessResourceCounters(
            source=ResourceSampleSource.DARWIN_LIBPROC,
            birth_identity=process.birth_identity,
            cpu_user_secs=task_info.total_user * tick_secs,
            cpu_system_secs=task_info.total_system * tick_secs,
            memory_rss_bytes=int(task_info.resident_size),
            memory_virtual_bytes=int(task_info.virtual_size),
            thread_count=int(task_info.thread_count),
            minor_faults=int(task_info.faults),
            major_faults=int(task_info.pageins),
            voluntary_context_switches=int(task_info.context_switches),
        )


class SystemProcessResourceSampler(ProcessResourceSampler):
    def __init__(self) -> None:
        super().__init__()

        self._sampler: ta.Optional[ProcessResourceSampler] = None

    def sample(self, process: OwnedProcessState) -> ProcessResourceCounters:
        if self._sampler is None:
            if sys.platform == 'linux':
                self._sampler = LinuxProcfsResourceSampler()
            elif sys.platform == 'darwin':
                self._sampler = DarwinLibprocResourceSampler()
            else:
                raise ResourceSamplingError(f'unsupported resource sampling platform: {sys.platform}')
        return self._sampler.sample(process)


def _resource_is_darwin() -> bool:
    return sys.platform == 'darwin'
