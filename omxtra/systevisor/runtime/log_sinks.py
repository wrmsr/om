# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import os
import syslog
import typing as ta

from omcore.lite.abstract import Abstract

from ..configs.models import OutputConfig
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .log_ring import LogStream


##


class LogSink(Abstract):
    @abc.abstractmethod
    def write(self, data: bytes) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class ChildSyslogWriter(Abstract):
    @abc.abstractmethod
    def write(
            self,
            instance_id: InstanceId,
            run_id: RunId,
            stream: LogStream,
            data: bytes,
    ) -> None:
        raise NotImplementedError


class PosixChildSyslogWriter(ChildSyslogWriter):
    def write(
            self,
            instance_id: InstanceId,
            run_id: RunId,
            stream: LogStream,
            data: bytes,
    ) -> None:
        priority = syslog.LOG_INFO if stream is LogStream.STDOUT else syslog.LOG_ERR
        text = data.decode('utf-8', errors='replace').replace('\x00', r'\x00')
        syslog.syslog(priority, f'systevisor[{instance_id} run={int(run_id)} {stream.value}]: {text}')


class SyslogLogSink(LogSink):
    def __init__(
            self,
            writer: ChildSyslogWriter,
            instance_id: InstanceId,
            run_id: RunId,
            stream: LogStream,
    ) -> None:
        super().__init__()

        self._writer = writer
        self._instance_id = instance_id
        self._run_id = run_id
        self._stream = stream

    def write(self, data: bytes) -> None:
        self._writer.write(self._instance_id, self._run_id, self._stream, data)


class FdLogSink(LogSink):
    def __init__(self, fd: int) -> None:
        super().__init__()

        self._fd = fd

    def write(self, data: bytes) -> None:
        remaining = data
        while remaining:
            written = os.write(self._fd, remaining)
            remaining = remaining[written:]


class RotatingFileLogSink(LogSink):
    def __init__(self, config: OutputConfig) -> None:
        super().__init__()

        if config.file is None:
            raise ValueError('file output requires a path')
        self._path = config.file
        self._append = config.append
        self._max_bytes = config.max_bytes
        self._backups = config.backups
        self._fd: ta.Optional[int] = None
        self._size = 0
        self._opened_once = False

    def _open(self) -> None:
        if self._fd is not None:
            return
        flags = os.O_CREAT | os.O_WRONLY
        if self._append or self._opened_once:
            flags |= os.O_APPEND
        else:
            flags |= os.O_TRUNC
        self._fd = os.open(self._path, flags, 0o644)
        self._size = os.fstat(self._fd).st_size
        self._opened_once = True

    def _rotate(self) -> None:
        self.close()
        if self._backups < 1:
            self._fd = os.open(self._path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o644)
            self._size = 0
            self._opened_once = True
            return
        last_path = f'{self._path}.{self._backups}'
        try:
            os.unlink(last_path)
        except FileNotFoundError:
            pass
        for index in range(self._backups - 1, 0, -1):
            source = f'{self._path}.{index}'
            destination = f'{self._path}.{index + 1}'
            try:
                os.replace(source, destination)
            except FileNotFoundError:
                pass
        try:
            os.replace(self._path, f'{self._path}.1')
        except FileNotFoundError:
            pass
        self._open()

    def write(self, data: bytes) -> None:
        self._open()
        if self._max_bytes > 0 and self._size > 0 and self._size + len(data) > self._max_bytes:
            self._rotate()
        if self._fd is None:
            raise RuntimeError('log sink failed to open')
        remaining = data
        while remaining:
            written = os.write(self._fd, remaining)
            remaining = remaining[written:]
            self._size += written

    def close(self) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
