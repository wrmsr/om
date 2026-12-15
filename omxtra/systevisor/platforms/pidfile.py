# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import errno
import fcntl
import os
import os.path
import typing as ta


##


_PIDFILE_MAX_ACQUIRE_ATTEMPTS = 16


class PlatformError(Exception):
    pass


@dc.dataclass(frozen=True)
class PidFileState:
    path: str
    pid: int
    device: int
    inode: int


class PidFileManager:
    def __init__(self) -> None:
        super().__init__()

        self._fd: ta.Optional[int] = None
        self._state: ta.Optional[PidFileState] = None

    @property
    def state(self) -> ta.Optional[PidFileState]:
        return self._state

    @property
    def fd(self) -> ta.Optional[int]:
        return self._fd

    def acquire(self, path: str) -> PidFileState:
        if self._fd is not None:
            raise PlatformError('pidfile is already acquired')
        abs_path = os.path.abspath(path)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0)

        for _ in range(_PIDFILE_MAX_ACQUIRE_ATTEMPTS):
            try:
                fd = os.open(abs_path, flags, 0o644)
            except OSError as exc:
                if exc.errno == errno.ELOOP:
                    raise PlatformError(f'pidfile path must not be a symlink: {path!r}') from exc
                raise PlatformError(f'could not open pidfile {path!r}: {exc}') from exc

            try:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise PlatformError(f'pidfile is locked by another process: {path!r}') from exc

                fd_stat = os.fstat(fd)
                # Verify the locked descriptor is still the file linked at abs_path (closes open->unlink->flock race).
                try:
                    path_stat = os.lstat(abs_path)
                except FileNotFoundError:
                    os.close(fd)
                    continue
                if (path_stat.st_dev, path_stat.st_ino) != (fd_stat.st_dev, fd_stat.st_ino):
                    os.close(fd)
                    continue

                os.ftruncate(fd, 0)
                os.lseek(fd, 0, os.SEEK_SET)
                data = f'{os.getpid()}\n'.encode('ascii')
                offset = 0
                while offset < len(data):
                    offset += os.write(fd, data[offset:])
                os.fsync(fd)
                state = PidFileState(
                    path=abs_path,
                    pid=os.getpid(),
                    device=fd_stat.st_dev,
                    inode=fd_stat.st_ino,
                )
            except BaseException:
                os.close(fd)
                raise

            self._fd = fd
            self._state = state
            return state

        raise PlatformError(f'could not acquire stable pidfile lock after retries: {path!r}')

    def rehydrate(self, state: PidFileState, fd: int) -> None:
        if self._fd is not None or self._state is not None:
            raise PlatformError('pidfile manager can only be rehydrated before use')
        if state.pid != os.getpid():
            raise PlatformError(
                f'pidfile handoff belongs to pid {state.pid}, not current pid {os.getpid()}',
            )
        try:
            fd_stat = os.fstat(fd)
        except OSError as exc:
            raise PlatformError(f'could not validate inherited pidfile: {exc}') from exc
        if (fd_stat.st_dev, fd_stat.st_ino) != (state.device, state.inode):
            raise PlatformError('inherited pidfile identity changed')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise PlatformError('inherited pidfile lock was lost') from exc
        flags = fcntl.fcntl(fd, fcntl.F_GETFD)
        fcntl.fcntl(fd, fcntl.F_SETFD, flags | fcntl.FD_CLOEXEC)
        self._fd = fd
        self._state = state

    def close(self) -> None:
        fd = self._fd
        state = self._state
        if fd is None or state is None:
            return
        try:
            try:
                current = os.lstat(state.path)
            except FileNotFoundError:
                current = None
            if current is not None and (current.st_dev, current.st_ino) == (state.device, state.inode):
                try:
                    os.unlink(state.path)
                except FileNotFoundError:
                    pass
        finally:
            os.close(fd)
            self._fd = None
            self._state = None
