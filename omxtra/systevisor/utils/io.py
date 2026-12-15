# @om-lite
# ruff: noqa: UP006 UP007 UP045
import errno
import os
import resource
import tempfile
import typing as ta


##


_UTIL_IO_FALLBACK_MAX_FD = 65536


def safe_close(fd: ta.Optional[int]) -> None:
    if fd is None or fd < 0:
        return
    try:
        os.close(fd)
    except OSError as exc:
        if exc.errno != errno.EBADF:
            raise


def write_all_fd(fd: int, data: bytes) -> None:
    view = memoryview(data)
    offset = 0
    total = len(view)
    while offset < total:
        try:
            written = os.write(fd, view[offset:])
        except InterruptedError:
            continue
        if written <= 0:
            raise OSError(errno.EIO, 'short write to file descriptor')
        offset += written


def read_proc_bytes(path: str) -> bytes:
    with open(path, 'rb') as handle:
        return handle.read()


def atomic_write_bytes(
        path: str,
        data: bytes,
        *,
        mode: ta.Optional[int] = None,
        make_dirs: bool = True,
        fsync_dir: bool = True,
) -> None:
    parent = os.path.dirname(os.path.abspath(path)) or '.'
    if make_dirs:
        os.makedirs(parent, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(prefix='.systevisor-tmp-', dir=parent)
    closed = False
    try:
        if mode is not None:
            os.fchmod(fd, mode)
        write_all_fd(fd, data)
        os.fsync(fd)
        os.close(fd)
        closed = True
        os.replace(temp_path, path)
    except BaseException:
        if not closed:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise

    if fsync_dir:
        dir_fd: ta.Optional[int] = None
        try:
            dir_fd = os.open(parent, os.O_RDONLY)
            os.fsync(dir_fd)
        except OSError:
            pass
        finally:
            if dir_fd is not None:
                try:
                    os.close(dir_fd)
                except OSError:
                    pass


def atomic_write_text(
        path: str,
        text: str,
        *,
        mode: ta.Optional[int] = None,
        make_dirs: bool = True,
        fsync_dir: bool = True,
) -> None:
    atomic_write_bytes(
        path,
        text.encode('utf-8'),
        mode=mode,
        make_dirs=make_dirs,
        fsync_dir=fsync_dir,
    )


def _util_io_list_open_fds() -> ta.Optional[ta.List[int]]:
    for proc_dir in ('/proc/self/fd', '/dev/fd'):
        try:
            entries = os.listdir(proc_dir)
        except OSError:
            continue
        fds: ta.List[int] = []
        for entry in entries:
            if entry.isdigit():
                fds.append(int(entry))
        return fds
    return None


def close_fds_except(keep_fds: ta.AbstractSet[int], *, min_fd: int = 3) -> None:
    """
    Close all open file descriptors >= min_fd except those in keep_fds.

    Uses /proc/self/fd or /dev/fd when available so containers with huge RLIMIT_NOFILE (e.g. 2^30) do not hang
    iterating over a billion descriptors in os.closerange.
    """

    open_fds = _util_io_list_open_fds()
    if open_fds is not None:
        for fd in open_fds:
            if fd >= min_fd and fd not in keep_fds:
                try:
                    os.close(fd)
                except OSError:
                    pass
        return

    try:
        soft, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
    except OSError:
        max_fd = _UTIL_IO_FALLBACK_MAX_FD
    else:
        if soft <= 0 or soft == resource.RLIM_INFINITY or soft > _UTIL_IO_FALLBACK_MAX_FD:
            max_fd = _UTIL_IO_FALLBACK_MAX_FD
        else:
            max_fd = int(soft)

    upper = max(max_fd, max(keep_fds, default=min_fd) + 1)
    cursor = min_fd
    for keep_fd in sorted(fd for fd in keep_fds if fd >= min_fd):
        if cursor < keep_fd:
            os.closerange(cursor, keep_fd)
        cursor = keep_fd + 1
    if cursor < upper:
        os.closerange(cursor, upper)
