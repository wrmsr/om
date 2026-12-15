# @om-lite
# ruff: noqa: UP006 UP007 UP045
import ctypes
import errno
import fcntl
import grp
import os
import pwd
import resource
import signal
import typing as ta

from ..configs.models import IdentityConfig
from ..configs.models import OutputMode
from ..configs.models import SignalScope
from ..configs.models import StdinMode
from ..configs.snapshots import DesiredInstanceSpec
from ..core.effects import SpawnProcessEffect
from ..utils.io import close_fds_except
from ..utils.io import read_proc_bytes
from .proc_spec import ChildContext
from .proc_spec import ChildModifier
from .proc_spec import PreparedProcess
from .proc_spec import PreparedProcessFds
from .proc_spec import ProcessOwnershipError
from .proc_spec import ProcessSpawnError
from .proc_spec import ResolvedIdentity


##


PROC_SPAWN_MANAGED_OUTPUT_MODES = frozenset({
    OutputMode.CAPTURE,
    OutputMode.FILE,
    OutputMode.STDOUT,
})

PROC_SPAWN_EXEC_ERROR_LIMIT = 16 * 1024

_PROC_SPAWN_LIBC: ta.Optional[ctypes.CDLL] = None


def proc_spawn_libc() -> ctypes.CDLL:
    global _PROC_SPAWN_LIBC
    if _PROC_SPAWN_LIBC is None:
        _PROC_SPAWN_LIBC = ctypes.CDLL(None, use_errno=True)
    return _PROC_SPAWN_LIBC


def proc_spawn_set_cloexec(fd: int, cloexec: bool) -> None:
    flags = fcntl.fcntl(fd, fcntl.F_GETFD)
    if cloexec:
        flags |= fcntl.FD_CLOEXEC
    else:
        flags &= ~fcntl.FD_CLOEXEC
    fcntl.fcntl(fd, fcntl.F_SETFD, flags)


def proc_spawn_make_pipe(*, parent_nonblocking: bool) -> ta.Tuple[int, int]:
    read_fd, write_fd = os.pipe()
    proc_spawn_set_cloexec(read_fd, True)
    proc_spawn_set_cloexec(write_fd, True)
    if parent_nonblocking:
        os.set_blocking(read_fd, False)
    return read_fd, write_fd


def proc_spawn_close_quietly(fd: ta.Optional[int]) -> None:
    if fd is None:
        return
    try:
        os.close(fd)
    except OSError:
        pass


def proc_spawn_read_birth_identity(pid: int) -> ta.Optional[str]:
    """Read Linux starttime field from /proc/<pid>/stat in binary mode so non-UTF-8 comm never crashes."""

    path = f'/proc/{pid}/stat'
    try:
        raw = read_proc_bytes(path)
    except OSError:
        return None
    close_paren = raw.rfind(b')')
    if close_paren < 0:
        return None
    fields_after_command = raw[close_paren + 2:].split()
    if len(fields_after_command) <= 19:
        return None
    try:
        return fields_after_command[19].decode('ascii')
    except UnicodeDecodeError:
        return None


def manager_incarnation() -> str:
    """
    Names this manager process for as long as it lives. A pid alone is reused - it is always 1 in a container - but
    together with the start time it is not, and both survive the manager exec'ing a new image of itself.
    """

    pid = os.getpid()
    return f'{pid}.{proc_spawn_read_birth_identity(pid) or 0}'


def proc_spawn_read_pidfd_pid(fd: int) -> ta.Optional[int]:
    try:
        raw = read_proc_bytes(f'/proc/self/fdinfo/{fd}')
    except OSError:
        return None
    for line in raw.splitlines():
        key, separator, value = line.partition(b':')
        if separator and key == b'Pid':
            try:
                return int(value.strip())
            except ValueError:
                return None
    return None


def proc_spawn_pidfd_open(pid: int) -> ta.Optional[int]:
    pidfd_open = getattr(os, 'pidfd_open', None)
    if pidfd_open is not None:
        try:
            return ta.cast(int, pidfd_open(pid, 0))
        except OSError:
            return None

    libc = proc_spawn_libc()
    libc_pidfd_open = getattr(libc, 'pidfd_open', None)
    if libc_pidfd_open is None:
        return None
    libc_pidfd_open.argtypes = [ctypes.c_int, ctypes.c_uint]
    libc_pidfd_open.restype = ctypes.c_int
    ctypes.set_errno(0)
    result = libc_pidfd_open(pid, 0)
    if result >= 0:
        return ta.cast(int, result)
    error_number = ctypes.get_errno()
    if error_number in {errno.ENOSYS, errno.EINVAL, errno.EPERM, errno.ESRCH}:
        return None
    return None


def proc_spawn_resolve_identity(config: IdentityConfig) -> ResolvedIdentity:
    passwd_entry: ta.Any = None
    if config.user is not None:
        try:
            passwd_entry = pwd.getpwnam(config.user)
        except KeyError as exc:
            raise ProcessSpawnError(f'unknown user: {config.user!r}') from exc
    elif config.uid is not None:
        try:
            passwd_entry = pwd.getpwuid(config.uid)
        except KeyError:
            passwd_entry = None

    uid = config.uid if config.uid is not None else (passwd_entry.pw_uid if passwd_entry is not None else None)
    user_name = passwd_entry.pw_name if passwd_entry is not None else config.user
    home = passwd_entry.pw_dir if passwd_entry is not None else None

    if config.group is not None:
        try:
            gid = grp.getgrnam(config.group).gr_gid
        except KeyError as exc:
            raise ProcessSpawnError(f'unknown group: {config.group!r}') from exc
    elif config.gid is not None:
        gid = config.gid
    elif passwd_entry is not None:
        gid = passwd_entry.pw_gid
    else:
        gid = None

    groups: ta.Optional[ta.Sequence[int]] = None
    if config.supplementary_groups:
        resolved_groups: ta.List[int] = []
        for group_name in config.supplementary_groups:
            try:
                resolved_groups.append(grp.getgrnam(group_name).gr_gid)
            except KeyError as exc:
                raise ProcessSpawnError(f'unknown supplementary group: {group_name!r}') from exc
        groups = tuple(dict.fromkeys(resolved_groups))
    elif config.init_groups and user_name is not None and gid is not None:
        groups = tuple(os.getgrouplist(user_name, gid))
    elif gid is not None and uid is None and os.geteuid() == 0:
        # Dropping group alone as root without clearing supplementary groups would retain root's group list.
        groups = (gid,)

    effective_uid = os.geteuid()
    if uid is not None and effective_uid != 0 and uid != effective_uid:
        raise ProcessSpawnError(f'cannot switch from uid {effective_uid} to uid {uid}')
    effective_gid = os.getegid()
    if gid is not None and effective_uid != 0 and gid != effective_gid:
        raise ProcessSpawnError(f'cannot switch from gid {effective_gid} to gid {gid}')

    return ResolvedIdentity(uid=uid, gid=gid, groups=groups, user_name=user_name, home=home)


def proc_spawn_max_fd() -> int:
    soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
    limit = soft_limit if soft_limit != resource.RLIM_INFINITY else hard_limit
    if limit == resource.RLIM_INFINITY:
        limit = 1024 * 1024
    return int(limit)


def _proc_spawn_open_input(spec: DesiredInstanceSpec) -> ta.Optional[int]:
    input_config = spec.unit.stdio.stdin
    if input_config.mode is StdinMode.INHERIT:
        return None
    if input_config.mode is StdinMode.DEVNULL:
        return os.open(os.devnull, os.O_RDONLY)
    if input_config.mode is StdinMode.FILE and input_config.file is not None:
        return os.open(input_config.file, os.O_RDONLY)
    raise ProcessSpawnError(f'invalid stdin config: {input_config!r}')


def _proc_spawn_open_output(mode: OutputMode) -> ta.Tuple[ta.Optional[int], ta.Optional[int]]:
    if mode in PROC_SPAWN_MANAGED_OUTPUT_MODES:
        parent_fd, child_fd = proc_spawn_make_pipe(parent_nonblocking=True)
        return child_fd, parent_fd
    if mode is OutputMode.INHERIT:
        return None, None
    if mode is OutputMode.DEVNULL:
        return os.open(os.devnull, os.O_WRONLY), None
    raise ProcessSpawnError(f'invalid output mode: {mode!r}')


def _proc_spawn_prepare_fds(spec: DesiredInstanceSpec) -> PreparedProcessFds:
    created: ta.List[int] = []
    try:
        stdin_child_fd = _proc_spawn_open_input(spec)
        if stdin_child_fd is not None:
            created.append(stdin_child_fd)

        stdout_child_fd, stdout_parent_fd = _proc_spawn_open_output(spec.unit.stdio.stdout.mode)
        created.extend(fd for fd in (stdout_child_fd, stdout_parent_fd) if fd is not None)

        if spec.unit.stdio.redirect_stderr:
            stderr_child_fd = None
            stderr_parent_fd = None
        else:
            stderr_child_fd, stderr_parent_fd = _proc_spawn_open_output(spec.unit.stdio.stderr.mode)
            created.extend(fd for fd in (stderr_child_fd, stderr_parent_fd) if fd is not None)

        exec_error_parent_fd, exec_error_child_fd = proc_spawn_make_pipe(parent_nonblocking=True)
        created.extend((exec_error_parent_fd, exec_error_child_fd))
        return PreparedProcessFds(
            stdin_child_fd=stdin_child_fd,
            stdout_child_fd=stdout_child_fd,
            stdout_parent_fd=stdout_parent_fd,
            stderr_child_fd=stderr_child_fd,
            stderr_parent_fd=stderr_parent_fd,
            exec_error_parent_fd=exec_error_parent_fd,
            exec_error_child_fd=exec_error_child_fd,
        )
    except BaseException:
        for fd in created:
            proc_spawn_close_quietly(fd)
        raise


def proc_spawn_prepare(effect: SpawnProcessEffect) -> PreparedProcess:
    spec = effect.spec
    identity = proc_spawn_resolve_identity(spec.unit.identity)
    environment = dict(os.environ) if spec.unit.exec.inherit_environment else {}
    # Never leak the manager's systemd NOTIFY_SOCKET into supervised children unless explicitly configured.
    environment.pop('NOTIFY_SOCKET', None)
    environment.update(spec.unit.exec.environment)
    if spec.unit.identity.set_home and identity.home is not None:
        environment['HOME'] = identity.home
    if identity.user_name is not None:
        environment.setdefault('USER', identity.user_name)
        environment.setdefault('LOGNAME', identity.user_name)

    fds = _proc_spawn_prepare_fds(spec)
    return PreparedProcess(
        run_id=effect.run_id,
        instance_id=effect.instance_id,
        spec=spec,
        identity=identity,
        environment=environment,
        fds=fds,
        max_fd=proc_spawn_max_fd(),
        isolate_session=(
            spec.unit.stop.scope is SignalScope.SESSION or
            spec.unit.stop.kill_scope is SignalScope.SESSION or
            spec.unit.signals.scope is SignalScope.SESSION
        ),
    )


def proc_spawn_close_child_fds(prepared: PreparedProcess) -> None:
    proc_spawn_close_quietly(prepared.fds.stdin_child_fd)
    proc_spawn_close_quietly(prepared.fds.stdout_child_fd)
    proc_spawn_close_quietly(prepared.fds.stderr_child_fd)
    proc_spawn_close_quietly(prepared.fds.exec_error_child_fd)


def proc_spawn_close_parent_fds(prepared: PreparedProcess) -> None:
    proc_spawn_close_quietly(prepared.fds.stdout_parent_fd)
    proc_spawn_close_quietly(prepared.fds.stderr_parent_fd)
    proc_spawn_close_quietly(prepared.fds.exec_error_parent_fd)


def proc_spawn_child_context(prepared: PreparedProcess) -> ChildContext:
    return ChildContext(
        run_id=prepared.run_id,
        instance_id=prepared.instance_id,
        spec=prepared.spec,
        identity=prepared.identity,
        environment=prepared.environment,
    )


def proc_spawn_relocate_reserved_fds(
        prepared: PreparedProcess,
        modifiers: ta.Sequence[ChildModifier],
        context: ChildContext,
) -> None:
    reserved = {
        fd
        for modifier in modifiers
        for fd in modifier.reserved_child_fds(context)
    }
    if not reserved:
        return
    if min(reserved) < 3 or max(reserved) >= prepared.max_fd:
        raise ProcessSpawnError('child modifier reserved an invalid descriptor')
    # Also ensure stdio child FDs and exec_error_child_fd do not collide with any reserved child FD before dup2.
    above = max(reserved) + 1
    fds = prepared.fds
    if fds.exec_error_child_fd in reserved:
        duplicate = fcntl.fcntl(fds.exec_error_child_fd, fcntl.F_DUPFD_CLOEXEC, above)
        os.close(fds.exec_error_child_fd)
        fds.exec_error_child_fd = duplicate
    for attr in ('stdin_child_fd', 'stdout_child_fd', 'stderr_child_fd'):
        cur = getattr(fds, attr)
        if cur is not None and cur in reserved:
            duplicate = fcntl.fcntl(cur, fcntl.F_DUPFD_CLOEXEC, above)
            os.close(cur)
            setattr(fds, attr, duplicate)


def _proc_spawn_child_dup(source_fd: ta.Optional[int], destination_fd: int) -> None:
    if source_fd is None:
        return
    if source_fd != destination_fd:
        os.dup2(source_fd, destination_fd)
    os.set_inheritable(destination_fd, True)


def _proc_spawn_child_write_error(fd: int, exc: BaseException) -> None:
    message = f'{type(exc).__name__}: {exc}'.encode(
        'utf-8',
        'backslashreplace',
    )[:PROC_SPAWN_EXEC_ERROR_LIMIT]
    while message:
        try:
            written = os.write(fd, message)
        except OSError:
            return
        message = message[written:]


def _proc_spawn_child_reset_signals() -> None:
    signal.set_wakeup_fd(-1)
    for signal_number in signal.valid_signals():
        if signal_number in (signal.SIGKILL, signal.SIGSTOP):
            continue
        try:
            signal.signal(signal_number, signal.SIG_DFL)
        except (OSError, ValueError):
            pass
    signal.pthread_sigmask(signal.SIG_SETMASK, ())


def proc_spawn_child_main(
        prepared: PreparedProcess,
        modifiers: ta.Sequence[ChildModifier],
) -> ta.NoReturn:
    try:
        _proc_spawn_child_reset_signals()

        fds = prepared.fds
        proc_spawn_close_quietly(fds.stdout_parent_fd)
        proc_spawn_close_quietly(fds.stderr_parent_fd)
        proc_spawn_close_quietly(fds.exec_error_parent_fd)

        if prepared.isolate_session:
            os.setsid()
        if prepared.spec.unit.exec.working_directory is not None:
            os.chdir(prepared.spec.unit.exec.working_directory)
        if prepared.spec.unit.exec.umask is not None:
            os.umask(prepared.spec.unit.exec.umask)

        _proc_spawn_child_dup(fds.stdin_child_fd, 0)
        _proc_spawn_child_dup(fds.stdout_child_fd, 1)
        if prepared.spec.unit.stdio.redirect_stderr:
            os.dup2(1, 2)
            os.set_inheritable(2, True)
        else:
            _proc_spawn_child_dup(fds.stderr_child_fd, 2)

        environment = dict(prepared.environment)
        context = ChildContext(
            run_id=prepared.run_id,
            instance_id=prepared.instance_id,
            spec=prepared.spec,
            identity=prepared.identity,
            environment=environment,
        )
        for modifier in modifiers:
            for key, value in modifier.child_environment(context).items():
                previous = environment.get(key)
                if previous is not None and previous != value:
                    raise ProcessSpawnError(f'child environment collision for {key!r}')
                environment[key] = value
        preserved_fds = {fds.exec_error_child_fd}
        for modifier in modifiers:
            preserved_fds.update(modifier.preserved_fds(context))
        close_fds_except(preserved_fds, min_fd=3)

        for modifier in modifiers:
            modifier.before_identity(context)

        identity = prepared.identity
        if identity.groups is not None and os.geteuid() == 0:
            os.setgroups(identity.groups)
        if identity.gid is not None and identity.gid != os.getegid():
            os.setgid(identity.gid)
        if identity.uid is not None and identity.uid != os.geteuid():
            os.setuid(identity.uid)

        for modifier in modifiers:
            modifier.after_identity(context)

        argv = tuple(prepared.spec.unit.exec.argv)
        executable = prepared.spec.unit.exec.executable or argv[0]
        os.execvpe(executable, argv, environment)
    except BaseException as exc:  # noqa: BLE001
        _proc_spawn_child_write_error(prepared.fds.exec_error_child_fd, exc)
    os._exit(127)


def proc_spawn_wait_result_return_code(result: ta.Any) -> int:
    if result.si_code == getattr(os, 'CLD_EXITED', 1):
        return int(result.si_status)
    return -int(result.si_status)


def proc_spawn_wait_status_return_code(wait_status: int) -> int:
    if os.WIFEXITED(wait_status):
        return os.WEXITSTATUS(wait_status)
    if os.WIFSIGNALED(wait_status):
        return -os.WTERMSIG(wait_status)
    raise ProcessOwnershipError(f'unexpected final wait status: {wait_status}')
