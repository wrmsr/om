# @om-lite
# ruff: noqa: PYI034 SLF001 UP006 UP007 UP037 UP045
import ctypes
import dataclasses as dc
import errno
import os
import signal
import sys
import typing as ta

from ..configs.models import ExecConfig
from ..configs.models import HealthProbeKind
from ..configs.models import InputConfig
from ..configs.models import OutputConfig
from ..configs.models import OutputMode
from ..configs.models import SignalScope
from ..configs.models import StdinMode
from ..configs.models import StdioConfig
from ..configs.models import StopConfig
from ..configs.models import UnitConfig
from ..configs.models import UnitResourcesConfig
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import DesiredInstanceSpec
from ..core.effects import RunHealthProbeEffect
from ..core.effects import SignalProcessEffect
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.state import EngineState
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..utils.identities import HealthCheckId
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.identities import UnitName
from ..utils.signals import parse_signal_name
from .proc_spawn import PROC_SPAWN_EXEC_ERROR_LIMIT
from .proc_spawn import manager_incarnation
from .proc_spawn import proc_spawn_child_context
from .proc_spawn import proc_spawn_child_main
from .proc_spawn import proc_spawn_close_child_fds
from .proc_spawn import proc_spawn_close_parent_fds
from .proc_spawn import proc_spawn_close_quietly
from .proc_spawn import proc_spawn_libc
from .proc_spawn import proc_spawn_pidfd_open
from .proc_spawn import proc_spawn_prepare
from .proc_spawn import proc_spawn_read_birth_identity
from .proc_spawn import proc_spawn_read_pidfd_pid
from .proc_spawn import proc_spawn_relocate_reserved_fds
from .proc_spawn import proc_spawn_wait_result_return_code
from .proc_spawn import proc_spawn_wait_status_return_code
from .proc_spec import ChildContext
from .proc_spec import ChildModifier
from .proc_spec import ChildModifiers
from .proc_spec import ChildPidProvider
from .proc_spec import ObservedProcessExit
from .proc_spec import OwnedProcess
from .proc_spec import OwnedProcessPurpose
from .proc_spec import OwnedProcessState
from .proc_spec import OwnedProcessStatus
from .proc_spec import PreparedProcess
from .proc_spec import PreparedProcessFds
from .proc_spec import ProcessError
from .proc_spec import ProcessExecResult
from .proc_spec import ProcessOutputChannel
from .proc_spec import ProcessOwnershipError
from .proc_spec import ProcessRetirement
from .proc_spec import ProcessSignalBackend
from .proc_spec import ProcessSpawned
from .proc_spec import ProcessSpawnError
from .proc_spec import ResolvedIdentity
from .proc_spec import SignalDelivery
from .proc_spec import SignalLease
from .proc_spec import SystemChildPidProvider
from .proc_spec import UnknownProcessExit


__all__ = (
    'ChildContext',
    'ChildModifier',
    'ChildModifiers',
    'ChildPidProvider',
    'ObservedProcessExit',
    'OwnedProcess',
    'OwnedProcessPurpose',
    'OwnedProcessState',
    'OwnedProcessStatus',
    'PosixProcessSignalBackend',
    'PreparedProcess',
    'PreparedProcessFds',
    'ProcessError',
    'ProcessExecResult',
    'ProcessManager',
    'ProcessOutputChannel',
    'ProcessOwnershipError',
    'ProcessRetirement',
    'ProcessSignalBackend',
    'ProcessSpawnError',
    'ProcessSpawned',
    'ResolvedIdentity',
    'SignalDelivery',
    'SignalLease',
    'SystemChildPidProvider',
    'UnknownProcessExit',
    'close_process_retirement',
    'manager_incarnation',
)


##


def _processes_child_alive(pid: int) -> bool:
    """Non-reaping: whether a child has neither exited nor been reaped."""

    try:
        result = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        return False
    return result is None or result.si_pid == 0


def _processes_pidfd_send_signal(pidfd: int, signal_number: int) -> ta.Optional[bool]:
    """
    Send a signal via pidfd.

    Returns True if delivered, False if ESRCH (kernel proved target has exited/zombie), or None if pidfd_send_signal
    is unavailable on this kernel/platform so the caller should fall back to os.kill.
    """

    pidfd_send_signal = getattr(signal, 'pidfd_send_signal', None)
    if pidfd_send_signal is not None:
        try:
            pidfd_send_signal(pidfd, signal_number)
        except ProcessLookupError:
            return False
        except OSError as exc:
            if exc.errno == errno.ENOSYS:
                return None
            raise
        return True

    libc = proc_spawn_libc()
    libc_pidfd_send_signal = getattr(libc, 'pidfd_send_signal', None)
    if libc_pidfd_send_signal is None:
        return None
    libc_pidfd_send_signal.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint]
    libc_pidfd_send_signal.restype = ctypes.c_int
    ctypes.set_errno(0)
    result = libc_pidfd_send_signal(pidfd, signal_number, None, 0)
    if result == 0:
        return True
    error_number = ctypes.get_errno()
    if error_number == errno.ESRCH:
        return False
    if error_number == errno.ENOSYS:
        return None
    raise OSError(error_number, os.strerror(error_number))


class PosixProcessSignalBackend(ProcessSignalBackend):
    def send_process(self, lease: SignalLease, signal_number: int) -> bool:
        process = lease._process
        if process.pidfd is not None:
            pidfd_result = _processes_pidfd_send_signal(process.pidfd, signal_number)
            if pidfd_result is not None:
                # Do NOT fall back to os.kill when pidfd_send_signal returned ESRCH (False): on a zombie,
                # pidfd_send_signal accurately reports exited while os.kill(pid) spuriously succeeds.
                return pidfd_result
        try:
            os.kill(process.pid, signal_number)
        except ProcessLookupError:
            return False
        return True

    def send_session(self, lease: SignalLease, signal_number: int) -> bool:
        process = lease._process
        if process.session_id != process.pid:
            raise ProcessOwnershipError('process does not own an isolated session')
        try:
            os.killpg(process.session_id, signal_number)
        except ProcessLookupError:
            return False
        except PermissionError:
            # Darwin fails a group signal with EPERM rather than ESRCH when every member of the group is a zombie.
            sys_platform: ta.Any = sys.platform
            if sys_platform != 'darwin' or _processes_child_alive(process.pid):
                raise
            return False
        return True


class ProcessManager(HandoffParticipant):
    def __init__(
            self,
            *,
            signal_backend: ta.Optional[ProcessSignalBackend] = None,
            child_modifiers: ta.Iterable[ChildModifier] = (),
            child_pid_provider: ta.Optional[ChildPidProvider] = None,
            engine: ta.Optional[Engine] = None,
    ) -> None:
        super().__init__()

        if not all(hasattr(os, name) for name in ('waitid', 'WNOWAIT', 'P_PID', 'WEXITED', 'WNOHANG')):
            raise RuntimeError(f'systevisor requires waitid with WNOWAIT: sys.executable={sys.executable!r}')
        self._signal_backend = signal_backend or PosixProcessSignalBackend()
        self._child_modifiers = tuple(sorted(child_modifiers, key=lambda item: item.modifier_order))
        self._child_pid_provider = child_pid_provider or SystemChildPidProvider()
        self._engine = engine
        self._reap_unknown_children = False
        self._processes_by_run: ta.Dict[RunId, OwnedProcess] = {}
        self._processes_by_pid: ta.Dict[int, OwnedProcess] = {}

    @property
    def handoff_section(self) -> str:
        return 'processes'

    @property
    def handoff_order(self) -> int:
        return 50

    def set_reap_unknown_children(self, enabled: bool) -> None:
        self._reap_unknown_children = enabled

    def set_observe_resources(self, run_id: RunId, observe: bool) -> None:
        process = self._processes_by_run.get(run_id)
        if process is not None:
            process.observe_resources = observe

    def needs_wait_polling(self) -> bool:
        return self.has_processes() or self._reap_unknown_children

    def snapshot_states(self) -> ta.Sequence[OwnedProcessState]:
        return tuple(process.snapshot() for process in self._processes_by_run.values())

    def child_contexts(self) -> ta.Mapping[RunId, ChildContext]:
        return {
            process.run_id: process.child_context
            for process in self._processes_by_run.values()
            if process.child_context is not None
        }

    def get_state(self, run_id: RunId) -> ta.Optional[OwnedProcessState]:
        process = self._processes_by_run.get(run_id)
        return process.snapshot() if process is not None else None

    def has_processes(self) -> bool:
        return bool(self._processes_by_run)

    def take_output_fd(
            self,
            run_id: RunId,
            channel: ProcessOutputChannel,
    ) -> ta.Optional[int]:
        process = self._processes_by_run.get(run_id)
        if process is None:
            raise ProcessOwnershipError(f'run is not owned: {run_id}')
        if channel is ProcessOutputChannel.STDOUT:
            fd = process.stdout_fd
            process.stdout_fd = None
        elif channel is ProcessOutputChannel.STDERR:
            fd = process.stderr_fd
            process.stderr_fd = None
        else:
            raise TypeError(channel)
        return fd

    def spawn(self, effect: SpawnProcessEffect) -> ProcessSpawned:
        if effect.run_id <= 0:
            raise ProcessOwnershipError('service run identities must be positive')
        return self._spawn(effect, OwnedProcessPurpose.SERVICE, None)

    def spawn_health_command(
            self,
            effect: RunHealthProbeEffect,
    ) -> ta.Tuple[RunId, ProcessSpawned]:
        if effect.probe.kind is not HealthProbeKind.COMMAND:
            raise TypeError(effect.probe.kind)
        run_id = RunId(-int(effect.check_id))
        unit = dc.replace(
            effect.spec.unit,
            exec=dc.replace(
                effect.spec.unit.exec,
                argv=tuple(effect.probe.argv),
                executable=None,
            ),
            stdio=StdioConfig(
                stdin=InputConfig(mode=StdinMode.DEVNULL),
                stdout=OutputConfig(mode=OutputMode.DEVNULL),
                stderr=OutputConfig(mode=OutputMode.DEVNULL),
            ),
            stop=dc.replace(effect.spec.unit.stop, scope=SignalScope.SESSION),
        )
        spec = dc.replace(effect.spec, spec_digest=f'health-command:{effect.check_id}', unit=unit)
        spawn_effect = SpawnProcessEffect(
            run_id=run_id,
            instance_id=effect.instance_id,
            spec=spec,
        )
        return run_id, self._spawn(
            spawn_effect,
            OwnedProcessPurpose.HEALTH_COMMAND,
            effect.check_id,
        )

    def spawn_internal(
            self,
            run_id: RunId,
            argv: ta.Sequence[str],
            purpose: OwnedProcessPurpose,
    ) -> ProcessSpawned:
        if run_id >= 0:
            raise ProcessOwnershipError('internal run identities must be negative')
        if purpose is OwnedProcessPurpose.SERVICE:
            raise ProcessOwnershipError('internal processes cannot have service purpose')
        unit = UnitConfig(
            exec=ExecConfig(argv=tuple(argv)),
            stdio=StdioConfig(
                stdin=InputConfig(mode=StdinMode.DEVNULL),
                stdout=OutputConfig(mode=OutputMode.DEVNULL),
                stderr=OutputConfig(mode=OutputMode.DEVNULL),
            ),
            stop=StopConfig(scope=SignalScope.SESSION),
            resources=UnitResourcesConfig(observe=False),
        )
        instance_id = InstanceId('systevisor.self-update')
        spec = DesiredInstanceSpec(
            instance_id=instance_id,
            unit_name=UnitName('systevisor.self-update'),
            slot=0,
            spec_digest=f'internal:{purpose.value}:{int(run_id)}',
            unit=unit,
        )
        return self._spawn(
            SpawnProcessEffect(run_id=run_id, instance_id=instance_id, spec=spec),
            purpose,
            None,
        )

    def handoff_issues(self) -> ta.Sequence[str]:
        issues: ta.List[str] = []
        for process in self._processes_by_run.values():
            label = f'run {int(process.run_id)} pid {process.pid}'
            if process.purpose is not OwnedProcessPurpose.SERVICE:
                issues.append(f'{label} is an internal {process.purpose.value} process')
            if process.status is not OwnedProcessStatus.RUNNING:
                issues.append(f'{label} is {process.status.value}')
            if process.exec_error_fd is not None:
                issues.append(f'{label} still owns an exec handshake')
            if process.signal_lease_count:
                issues.append(f'{label} has {process.signal_lease_count} active signal lease(s)')
        return tuple(issues)

    def handoff_blockers(self) -> ta.Sequence[str]:
        return self.handoff_issues()

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        entries: ta.List[ta.Dict[str, ta.Any]] = []
        for process in sorted(self._processes_by_run.values(), key=lambda item: int(item.run_id)):
            if process.purpose is not OwnedProcessPurpose.SERVICE:
                continue
            pidfd_key: ta.Optional[str] = None
            if process.pidfd is not None:
                pidfd_key = f'pidfd:{int(process.run_id)}'
                ctx.fds.register(
                    pidfd_key,
                    process.pidfd,
                    kind='pidfd',
                    meta={'run_id': int(process.run_id), 'pid': process.pid},
                )
            entries.append({
                'run_id': int(process.run_id),
                'instance_id': str(process.instance_id),
                'pid': process.pid,
                'pidfd_key': pidfd_key,
                'session_requested': process.session_requested,
                'session_id': process.session_id,
                'birth_identity': process.birth_identity,
                'observe_resources': process.observe_resources,
            })
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={'processes': entries},
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            raise HandoffSectionError('missing processes handoff section')
        entries = section.data.get('processes')
        if not isinstance(entries, ta.Sequence) or isinstance(entries, (str, bytes)):
            raise HandoffSectionError('processes handoff entries must be a list')
        seen_runs: ta.Set[int] = set()
        seen_pids: ta.Set[int] = set()
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        for item in entries:
            if not isinstance(item, ta.Mapping):
                raise HandoffSectionError('process handoff entry must be a mapping')
            run_id = item.get('run_id')
            pid = item.get('pid')
            iid = item.get('instance_id')
            if not isinstance(run_id, int) or run_id <= 0:
                raise HandoffSectionError(f'invalid process handoff run_id: {run_id!r}')
            if not isinstance(pid, int) or pid <= 0:
                raise HandoffSectionError(f'invalid process handoff pid: {pid!r}')
            if not isinstance(iid, str) or not iid:
                raise HandoffSectionError(f'invalid process handoff instance_id: {iid!r}')
            if run_id in seen_runs or pid in seen_pids:
                raise HandoffSectionError('duplicate process identity in handoff')
            seen_runs.add(run_id)
            seen_pids.add(pid)
            pidfd_key = item.get('pidfd_key')
            if pidfd_key is not None:
                ctx.fds.require(str(pidfd_key), kind='pidfd')
            if snapshot is not None and InstanceId(iid) not in snapshot.instances:
                raise HandoffSectionError(f'live process {iid!r} is missing from candidate config')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        if section is None:
            raise HandoffSectionError('missing processes handoff section')
        engine_state: ta.Optional[EngineState] = self._engine.state if self._engine is not None else None
        if engine_state is None:
            raise HandoffSectionError('engine must be available before process rehydration')
        states: ta.List[OwnedProcessState] = []
        for item in section.data['processes']:
            pidfd_key = item.get('pidfd_key')
            pidfd = ctx.fds.require(str(pidfd_key), kind='pidfd').fd if pidfd_key is not None else None
            states.append(OwnedProcessState(
                state_schema_version=3,
                run_id=RunId(int(item['run_id'])),
                instance_id=InstanceId(str(item['instance_id'])),
                pid=int(item['pid']),
                pidfd=pidfd,
                session_requested=bool(item.get('session_requested', False)),
                session_id=None if item.get('session_id') is None else int(item['session_id']),
                birth_identity=None if item.get('birth_identity') is None else str(item['birth_identity']),
                status=OwnedProcessStatus.RUNNING,
                stdout_fd=None,
                stderr_fd=None,
                exec_error_fd=None,
                return_code=None,
                signal_lease_count=0,
                purpose=OwnedProcessPurpose.SERVICE,
                health_check_id=None,
                observe_resources=bool(item.get('observe_resources', True)),
            ))
        self.rehydrate(states, engine_state)
        ctx.shared['child_contexts'] = self.child_contexts()

    def rehydrate(
            self,
            states: ta.Iterable[OwnedProcessState],
            engine_state: EngineState,
    ) -> None:
        if self._processes_by_run or self._processes_by_pid:
            raise ProcessOwnershipError('process manager can only be rehydrated before use')
        processes: ta.List[OwnedProcess] = []
        try:
            for state in states:
                if state.state_schema_version != 3:
                    raise ProcessOwnershipError(
                        f'unsupported process state schema: {state.state_schema_version}',
                    )
                if state.run_id <= 0 or state.purpose is not OwnedProcessPurpose.SERVICE:
                    raise ProcessOwnershipError('only service processes may cross a handoff')
                if state.status is not OwnedProcessStatus.RUNNING:
                    raise ProcessOwnershipError(
                        f'run {state.run_id} is not stable: {state.status.value}',
                    )
                if state.signal_lease_count or state.exec_error_fd is not None:
                    raise ProcessOwnershipError(
                        f'run {state.run_id} has non-transferable process state',
                    )
                if state.run_id in self._processes_by_run or state.pid in self._processes_by_pid:
                    raise ProcessOwnershipError('duplicate process identity in handoff')
                instance = engine_state.instances.get(state.instance_id)
                if instance is None or instance.run_id != state.run_id:
                    raise ProcessOwnershipError(
                        f'engine does not claim handed-off run {state.run_id}',
                    )

                try:
                    wait_result = os.waitid(
                        os.P_PID,
                        state.pid,
                        os.WEXITED | os.WNOHANG | os.WNOWAIT,
                    )
                except ChildProcessError as exc:
                    raise ProcessOwnershipError(
                        f'wait ownership was lost for run {state.run_id} pid {state.pid}',
                    ) from exc
                birth_identity = proc_spawn_read_birth_identity(state.pid)
                if (
                        (wait_result is None or wait_result.si_pid == 0) and
                        state.birth_identity is not None and
                        birth_identity != state.birth_identity
                ):
                    raise ProcessOwnershipError(
                        f'birth identity changed for run {state.run_id} pid {state.pid}',
                    )
                if state.pidfd is not None:
                    try:
                        os.fstat(state.pidfd)
                    except OSError as exc:
                        raise ProcessOwnershipError(
                            f'pidfd is not open for run {state.run_id}',
                        ) from exc
                    pidfd_pid = proc_spawn_read_pidfd_pid(state.pidfd)
                    if pidfd_pid is not None and pidfd_pid != state.pid:
                        raise ProcessOwnershipError(
                            f'pidfd identity changed for run {state.run_id}',
                        )

                status: OwnedProcessStatus = state.status
                return_code = state.return_code
                if wait_result is not None and wait_result.si_pid != 0:
                    status = OwnedProcessStatus.EXIT_OBSERVED
                    return_code = proc_spawn_wait_result_return_code(wait_result)
                process = OwnedProcess(
                    run_id=state.run_id,
                    instance_id=state.instance_id,
                    pid=state.pid,
                    pidfd=state.pidfd,
                    session_requested=state.session_requested,
                    session_id=state.session_id,
                    birth_identity=state.birth_identity,
                    status=status,
                    stdout_fd=state.stdout_fd,
                    stderr_fd=state.stderr_fd,
                    exec_error_fd=None,
                    return_code=return_code,
                    purpose=state.purpose,
                    child_context=ChildContext(
                        run_id=state.run_id,
                        instance_id=state.instance_id,
                        spec=instance.applied_spec or instance.desired_spec,
                        identity=ResolvedIdentity(None, None, None, None, None),
                        environment={},
                    ),
                    observe_resources=state.observe_resources,
                )
                self._processes_by_run[state.run_id] = process
                self._processes_by_pid[state.pid] = process
                processes.append(process)
        except BaseException:
            for process in processes:
                self._processes_by_run.pop(process.run_id, None)
                self._processes_by_pid.pop(process.pid, None)
            raise

    def _spawn(
            self,
            effect: SpawnProcessEffect,
            purpose: OwnedProcessPurpose,
            health_check_id: ta.Optional[HealthCheckId],
    ) -> ProcessSpawned:
        if effect.run_id in self._processes_by_run:
            raise ProcessOwnershipError(f'run is already owned: {effect.run_id}')
        prepared = proc_spawn_prepare(effect)
        context = proc_spawn_child_context(prepared)
        prepared_modifiers: ta.List[ChildModifier] = []
        try:
            for modifier in self._child_modifiers:
                prepared_modifiers.append(modifier)
                modifier.parent_prepare(context)
            proc_spawn_relocate_reserved_fds(prepared, self._child_modifiers, context)

            previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals())
            try:
                pid = os.fork()
            except BaseException:
                signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)
                raise
            if pid != 0:
                signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)
        except BaseException:
            for modifier in reversed(prepared_modifiers):
                modifier.parent_spawn_failed(context)
            for fd in prepared.fds.all_fds():
                proc_spawn_close_quietly(fd)
            raise
        if pid == 0:
            proc_spawn_child_main(prepared, self._child_modifiers)

        proc_spawn_close_child_fds(prepared)
        pidfd: ta.Optional[int] = None
        registered = False
        try:
            pidfd = proc_spawn_pidfd_open(pid)
            birth_identity = proc_spawn_read_birth_identity(pid)
            process = OwnedProcess(
                run_id=effect.run_id,
                instance_id=effect.instance_id,
                pid=pid,
                pidfd=pidfd,
                session_requested=prepared.isolate_session,
                session_id=None,
                birth_identity=birth_identity,
                status=OwnedProcessStatus.SPAWNING,
                stdout_fd=prepared.fds.stdout_parent_fd,
                stderr_fd=prepared.fds.stderr_parent_fd,
                exec_error_fd=prepared.fds.exec_error_parent_fd,
                purpose=purpose,
                health_check_id=health_check_id,
                child_context=context,
                observe_resources=effect.spec.unit.resources.observe,
            )
            if pid in self._processes_by_pid:
                raise ProcessOwnershipError(f'pid is already owned: {pid}')
            self._processes_by_run[effect.run_id] = process
            self._processes_by_pid[pid] = process
            registered = True
            for modifier in prepared_modifiers:
                modifier.parent_spawned(context, pid)
            return ProcessSpawned(state=process.snapshot())
        except BaseException as exc:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
            if registered:
                del self._processes_by_run[effect.run_id]
                del self._processes_by_pid[pid]
            proc_spawn_close_quietly(pidfd)
            proc_spawn_close_parent_fds(prepared)
            for modifier in reversed(prepared_modifiers):
                modifier.parent_spawn_failed(context)
                modifier.parent_retired(context)
            if isinstance(exc, Exception):
                raise ProcessSpawnError(
                    f'parent setup failed after fork: {type(exc).__name__}: {exc}',
                ) from exc
            raise

    def poll_exec_result(self, run_id: RunId) -> ta.Optional[ProcessExecResult]:
        process = self._processes_by_run.get(run_id)
        if process is None:
            raise ProcessOwnershipError(f'run is not owned: {run_id}')
        if process.exec_error_fd is None:
            return None

        reached_eof = False
        while len(process.exec_error_buffer) <= PROC_SPAWN_EXEC_ERROR_LIMIT:
            try:
                chunk = os.read(process.exec_error_fd, 4096)
            except BlockingIOError:
                break
            if not chunk:
                reached_eof = True
                break
            process.exec_error_buffer.extend(chunk)
        if not reached_eof:
            return None

        proc_spawn_close_quietly(process.exec_error_fd)
        process.exec_error_fd = None
        if process.exec_error_buffer:
            return ProcessExecResult(
                run_id=run_id,
                succeeded=False,
                message=process.exec_error_buffer.decode('utf-8', 'replace'),
            )
        if process.status is OwnedProcessStatus.SPAWNING:
            process.status = OwnedProcessStatus.RUNNING
        elif process.status is not OwnedProcessStatus.EXIT_OBSERVED:
            raise ProcessOwnershipError(
                f'exec handshake completed in invalid state {process.status.value}',
            )
        if process.session_requested:
            process.session_id = process.pid
        return ProcessExecResult(run_id=run_id, succeeded=True)

    def acquire_signal_lease(
            self,
            run_id: RunId,
            *,
            allow_observed_exit: bool = False,
    ) -> SignalLease:
        process = self._processes_by_run.get(run_id)
        if process is None:
            raise ProcessOwnershipError(f'run is not owned: {run_id}')
        allowed_statuses = {OwnedProcessStatus.SPAWNING, OwnedProcessStatus.RUNNING}
        if allow_observed_exit:
            allowed_statuses.add(OwnedProcessStatus.EXIT_OBSERVED)
        if process.status not in allowed_statuses:
            raise ProcessOwnershipError(f'run cannot be signal-locked in state {process.status.value}')
        process.signal_lease_count += 1
        return SignalLease(self, process, allow_observed_exit=allow_observed_exit)

    def _release_signal_lease(self, lease: SignalLease) -> None:
        process = lease._process
        if lease._manager is not self or self._processes_by_run.get(process.run_id) is not process:
            raise ProcessOwnershipError('signal lease does not belong to this manager')
        if process.signal_lease_count < 1:
            raise ProcessOwnershipError('signal lease count underflow')
        process.signal_lease_count -= 1

    def _validate_signal_lease(self, lease: SignalLease) -> OwnedProcess:
        process = lease._process
        if not lease.active or lease._manager is not self:
            raise ProcessOwnershipError('signal lease is not active for this manager')
        if self._processes_by_run.get(process.run_id) is not process:
            raise ProcessOwnershipError('signal lease no longer owns its run')
        if process.signal_lease_count < 1 or process.status is OwnedProcessStatus.REAPED:
            raise ProcessOwnershipError('signal lease does not pin a live wait right')
        if process.status is OwnedProcessStatus.EXIT_OBSERVED and not lease._allow_observed_exit:
            raise ProcessOwnershipError('ordinary signal lease cannot target an observed exit')
        return process

    def signal(
            self,
            run_id: RunId,
            signal_value: str,
            scope: SignalScope,
    ) -> SignalDelivery:
        signal_number = parse_signal_name(signal_value)
        with self.acquire_signal_lease(run_id) as lease:
            return self.signal_with_lease(lease, signal_number, scope)

    def signal_effect(self, effect: SignalProcessEffect) -> SignalDelivery:
        return self.signal(effect.run_id, effect.signal, effect.scope)

    def signal_with_lease(
            self,
            lease: SignalLease,
            signal_number: int,
            scope: SignalScope,
    ) -> SignalDelivery:
        process = self._validate_signal_lease(lease)
        if scope is SignalScope.PROCESS:
            delivered = self._signal_backend.send_process(lease, signal_number)
        elif scope is SignalScope.SESSION:
            delivered = self._signal_backend.send_session(lease, signal_number)
        else:
            raise TypeError(scope)
        return SignalDelivery(
            run_id=process.run_id,
            signal=signal_number,
            scope=scope,
            delivered=delivered,
        )

    def poll_exits(self) -> ta.Sequence[ObservedProcessExit]:
        observed: ta.List[ObservedProcessExit] = []
        options = os.WEXITED | os.WNOHANG | os.WNOWAIT
        for process in tuple(self._processes_by_run.values()):
            if process.status is OwnedProcessStatus.EXIT_OBSERVED:
                if not process.exit_reported and process.return_code is not None:
                    process.exit_reported = True
                    observed.append(ObservedProcessExit(
                        run_id=process.run_id,
                        instance_id=process.instance_id,
                        return_code=process.return_code,
                    ))
                continue
            if process.status is OwnedProcessStatus.REAPED or process.signal_lease_count:
                continue
            try:
                result = os.waitid(os.P_PID, process.pid, options)
            except ChildProcessError as exc:
                raise ProcessOwnershipError(
                    f'wait ownership was lost for run {process.run_id} pid {process.pid}',
                ) from exc
            if result is None or result.si_pid == 0:
                continue
            process.return_code = proc_spawn_wait_result_return_code(result)
            process.status = OwnedProcessStatus.EXIT_OBSERVED
            process.exit_reported = True
            observed.append(ObservedProcessExit(
                run_id=process.run_id,
                instance_id=process.instance_id,
                return_code=process.return_code,
            ))
        return tuple(observed)

    def poll_unknown_exits(self) -> ta.Sequence[UnknownProcessExit]:
        if not self._reap_unknown_children:
            return ()
        reaped: ta.List[UnknownProcessExit] = []
        options = os.WEXITED | os.WNOHANG | os.WNOWAIT
        for pid in tuple(dict.fromkeys(self._child_pid_provider.child_pids())):
            if pid in self._processes_by_pid:
                continue
            try:
                result = os.waitid(os.P_PID, pid, options)
            except ChildProcessError:
                continue
            if result is None or result.si_pid == 0:
                continue
            return_code = proc_spawn_wait_result_return_code(result)
            try:
                reaped_pid, wait_status = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                continue
            if reaped_pid == 0:
                continue
            if reaped_pid != pid:
                raise ProcessOwnershipError(f'unknown-child wait returned unexpected pid: {reaped_pid}')
            wait_return_code = proc_spawn_wait_status_return_code(wait_status)
            if wait_return_code != return_code:
                raise ProcessOwnershipError(
                    f'unknown-child wait status changed for pid {pid}: {return_code} != {wait_return_code}',
                )
            reaped.append(UnknownProcessExit(pid=pid, return_code=return_code))
        return tuple(reaped)

    def acknowledge_exit(self, run_id: RunId) -> ProcessRetirement:
        process = self._processes_by_run.get(run_id)
        if process is None:
            raise ProcessOwnershipError(f'run is not owned: {run_id}')
        if process.status is not OwnedProcessStatus.EXIT_OBSERVED or process.return_code is None:
            raise ProcessOwnershipError('exit has not been observed')
        if process.signal_lease_count:
            raise ProcessOwnershipError('cannot reap a signal-locked process')

        if process.session_id is not None:
            with self.acquire_signal_lease(run_id, allow_observed_exit=True) as lease:
                self.signal_with_lease(lease, signal.SIGKILL, SignalScope.SESSION)

        try:
            reaped_pid, wait_status = os.waitpid(process.pid, 0)
        except ChildProcessError as exc:
            raise ProcessOwnershipError(
                f'wait ownership was lost for run {run_id} pid {process.pid}',
            ) from exc
        if reaped_pid != process.pid:
            raise ProcessOwnershipError(f'wait returned unexpected pid: {reaped_pid}')
        wait_return_code = proc_spawn_wait_status_return_code(wait_status)
        if wait_return_code != process.return_code:
            raise ProcessOwnershipError(
                f'wait status changed for run {run_id}: {process.return_code} != {wait_return_code}',
            )

        proc_spawn_close_quietly(process.pidfd)
        process.pidfd = None
        proc_spawn_close_quietly(process.exec_error_fd)
        process.exec_error_fd = None
        process.status = OwnedProcessStatus.REAPED
        del self._processes_by_run[run_id]
        del self._processes_by_pid[process.pid]
        if process.child_context is not None:
            for modifier in reversed(self._child_modifiers):
                modifier.parent_retired(process.child_context)
        state = process.snapshot()
        return ProcessRetirement(
            state=state,
            stdout_fd=process.stdout_fd,
            stderr_fd=process.stderr_fd,
        )


def close_process_retirement(retirement: ProcessRetirement) -> None:
    proc_spawn_close_quietly(retirement.stdout_fd)
    if retirement.stderr_fd != retirement.stdout_fd:
        proc_spawn_close_quietly(retirement.stderr_fd)
