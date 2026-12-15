# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import hashlib
import os
import os.path
import typing as ta

from ..configs.models import CgroupConfig
from ..configs.snapshots import ConfigSnapshot
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..runtime.processes import ChildContext
from ..runtime.processes import ChildModifier
from ..runtime.processes import ProcessManager
from ..runtime.processes import manager_incarnation
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .cgroups_fs import CGROUP_INCARNATION_RE
from .cgroups_fs import CgroupCounters
from .cgroups_fs import CgroupError
from .cgroups_fs import CgroupFs
from .cgroups_fs import CgroupPreparedRun
from .cgroups_fs import CgroupRunState
from .cgroups_fs import CgroupRunStatus
from .cgroups_fs import CgroupSweep
from .cgroups_fs import SystemCgroupFs


__all__ = (
    'CgroupCounters',
    'CgroupError',
    'CgroupFs',
    'CgroupManager',
    'CgroupPreparedRun',
    'CgroupRunState',
    'CgroupRunStatus',
    'CgroupSweep',
    'SystemCgroupFs',
)


##


_CGROUP_MAX_RETAINED_REMOVED = 256


def _cgroup_run_name(context: ChildContext, incarnation: str) -> str:
    identity_digest = hashlib.sha256(str(context.instance_id).encode('utf-8')).hexdigest()[:16]
    return f'sv-{incarnation}-{int(context.run_id)}-{identity_digest}'


class CgroupManager(ChildModifier, HandoffParticipant):
    def __init__(
            self,
            cgroup_fs: CgroupFs,
            *,
            incarnation: ta.Optional[str] = None,
            process_manager: ta.Optional[ProcessManager] = None,
    ) -> None:
        super().__init__()

        if incarnation is not None and not CGROUP_INCARNATION_RE.fullmatch(incarnation):
            raise ValueError(incarnation)
        self._cgroup_fs = cgroup_fs
        self._incarnation = incarnation
        self._process_manager = process_manager
        self._active_root: ta.Optional[str] = None
        self._candidate_root: ta.Optional[str] = None
        self._candidate_validated = False
        self._swept_root: ta.Optional[str] = None
        self._pending_sweep: ta.Optional[CgroupSweep] = None
        self._has_candidate = False
        self._prepared: ta.Dict[RunId, CgroupPreparedRun] = {}
        self._states: ta.Dict[RunId, CgroupRunState] = {}
        self._wake_callback: ta.Optional[ta.Callable[[], None]] = None

    @property
    def modifier_order(self) -> int:
        return 10

    @property
    def handoff_section(self) -> str:
        return 'cgroups'

    @property
    def handoff_order(self) -> int:
        return 60

    @property
    def states(self) -> ta.Mapping[RunId, CgroupRunState]:
        return self._states

    def set_wake_callback(self, callback: ta.Callable[[], None]) -> None:
        self._wake_callback = callback

    def needs_sweep(self) -> bool:
        return any(state.status in {
            CgroupRunStatus.RETIRED_POPULATED,
            CgroupRunStatus.CLEANUP_FAILED,
        } for state in self._states.values())

    def prepare_config(self, snapshot: ConfigSnapshot) -> None:
        if self._has_candidate:
            raise CgroupError('a cgroup configuration candidate is already prepared')
        root = snapshot.config.manager.cgroups.root
        configs = tuple(
            unit.resources.cgroup
            for unit in snapshot.config.units.values()
            if unit.resources.cgroup.enabled
        )
        if configs:
            if root is None:
                raise CgroupError('cgroup-enabled units require a delegated root')
            self._cgroup_fs.validate_root(root, configs)
        self._candidate_root = root
        self._candidate_validated = bool(configs)
        self._has_candidate = True

    def commit_config(self) -> None:
        if not self._has_candidate:
            raise CgroupError('no cgroup configuration candidate is prepared')
        self._active_root = self._candidate_root
        if self._candidate_validated and self._active_root is not None and self._active_root != self._swept_root:
            self._swept_root = self._active_root
            self._pending_sweep = self._cgroup_fs.sweep_stale(self._active_root, f'sv-{self._get_incarnation()}-')
        self._candidate_root = None
        self._candidate_validated = False
        self._has_candidate = False

    def rollback_config(self) -> None:
        self._candidate_root = None
        self._candidate_validated = False
        self._has_candidate = False

    def take_sweep(self) -> ta.Optional[CgroupSweep]:
        sweep = self._pending_sweep
        self._pending_sweep = None
        return sweep

    def _get_incarnation(self) -> str:
        if self._incarnation is None:
            self._incarnation = manager_incarnation()
        return self._incarnation

    def _run_name(self, context: ChildContext) -> str:
        return _cgroup_run_name(context, self._get_incarnation())

    def _root(self) -> ta.Optional[str]:
        return self._candidate_root if self._has_candidate else self._active_root

    def _bound_removed_states(self) -> None:
        removed_ids = sorted(
            run_id
            for run_id, state in self._states.items()
            if state.status is CgroupRunStatus.REMOVED
        )
        excess = len(removed_ids) - _CGROUP_MAX_RETAINED_REMOVED
        if excess > 0:
            for run_id in removed_ids[:excess]:
                self._states.pop(run_id, None)

    def parent_prepare(self, context: ChildContext) -> None:
        config = context.spec.unit.resources.cgroup
        if context.run_id <= 0 or not config.enabled:
            return
        root = self._root()
        if root is None:
            raise CgroupError('cgroup configuration is not active')
        prepared = self._cgroup_fs.create_run(root, self._run_name(context), config)
        self._prepared[context.run_id] = prepared
        self._states[context.run_id] = CgroupRunState(
            state_schema_version=2,
            run_id=context.run_id,
            instance_id=context.instance_id,
            path=prepared.path,
            config=config,
            status=CgroupRunStatus.PREPARED,
        )

    def preserved_fds(self, context: ChildContext) -> ta.Sequence[int]:
        prepared = self._prepared.get(context.run_id)
        return (prepared.procs_fd,) if prepared is not None else ()

    def before_identity(self, context: ChildContext) -> None:
        prepared = self._prepared.get(context.run_id)
        if prepared is None:
            return
        try:
            os.write(prepared.procs_fd, b'0\n')
        finally:
            os.close(prepared.procs_fd)

    def parent_spawned(self, context: ChildContext, pid: int) -> None:
        prepared = self._prepared.pop(context.run_id, None)
        if prepared is None:
            return
        self._cgroup_fs.finish_spawn(prepared)
        state = self._states[context.run_id]
        self._states[context.run_id] = dc.replace(
            state,
            status=CgroupRunStatus.ACTIVE,
            pid=pid,
        )

    def parent_spawn_failed(self, context: ChildContext) -> None:
        prepared = self._prepared.pop(context.run_id, None)
        if prepared is None:
            return
        removed = self._cgroup_fs.abort_run(prepared)
        if removed:
            self._states.pop(context.run_id, None)
        elif context.run_id in self._states:
            self._states[context.run_id] = dc.replace(
                self._states[context.run_id],
                status=CgroupRunStatus.RETIRED_POPULATED,
            )
            if self._wake_callback is not None:
                self._wake_callback()

    def _retire(self, run_id: RunId) -> None:
        state = self._states.get(run_id)
        if state is None or state.status is CgroupRunStatus.REMOVED:
            return
        try:
            removed, populated = self._cgroup_fs.retire_run(state.path)
        except (OSError, CgroupError) as exc:
            self._states[run_id] = dc.replace(
                state,
                status=CgroupRunStatus.CLEANUP_FAILED,
                cleanup_error=f'{type(exc).__name__}: {exc}',
            )
            return
        self._states[run_id] = dc.replace(
            state,
            status=(
                CgroupRunStatus.REMOVED if removed else
                CgroupRunStatus.RETIRED_POPULATED if populated else
                CgroupRunStatus.CLEANUP_FAILED
            ),
            cleanup_error=None,
        )
        if removed:
            self._bound_removed_states()

    def parent_retired(self, context: ChildContext) -> None:
        self._retire(context.run_id)
        if self.needs_sweep() and self._wake_callback is not None:
            self._wake_callback()

    def sweep(self) -> None:
        for run_id, state in tuple(self._states.items()):
            if state.status in {
                    CgroupRunStatus.RETIRED_POPULATED,
                    CgroupRunStatus.CLEANUP_FAILED,
            }:
                self._retire(run_id)

    def sample(self, run_id: RunId) -> ta.Optional[CgroupCounters]:
        state = self._states.get(run_id)
        if state is None or state.status is CgroupRunStatus.REMOVED:
            return None
        return self._cgroup_fs.sample(state.path)

    def prune(self, retained_run_ids: ta.AbstractSet[RunId]) -> None:
        for run_id, state in tuple(self._states.items()):
            if state.status is CgroupRunStatus.REMOVED and run_id not in retained_run_ids:
                del self._states[run_id]

    def rehydrate(
            self,
            states: ta.Iterable[CgroupRunState],
            contexts: ta.Mapping[RunId, ChildContext],
    ) -> None:
        if self._states or self._prepared:
            raise CgroupError('cgroup manager can only be rehydrated before use')
        restored: ta.Dict[RunId, CgroupRunState] = {}
        for state in states:
            if state.state_schema_version != 2:
                raise CgroupError(f'unsupported cgroup run schema: {state.state_schema_version}')
            if state.run_id in restored:
                raise CgroupError(f'duplicate cgroup run: {state.run_id}')
            context = contexts.get(state.run_id)
            if state.status is CgroupRunStatus.ACTIVE:
                if context is None:
                    raise CgroupError(f'active cgroup has no owned process: {state.run_id}')
                if self._active_root is None:
                    raise CgroupError('active cgroup has no configured delegated root')
                expected_path = os.path.join(self._active_root, self._run_name(context))
                if os.path.abspath(state.path) != os.path.abspath(expected_path):
                    raise CgroupError(f'cgroup path changed for run {state.run_id}')
                if state.config != context.spec.unit.resources.cgroup or state.pid is None:
                    raise CgroupError(f'cgroup configuration changed for run {state.run_id}')
            restored[state.run_id] = state
        self._states = restored
        if self.needs_sweep() and self._wake_callback is not None:
            self._wake_callback()

    # --- HandoffParticipant ---

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        entries: ta.List[ta.Dict[str, ta.Any]] = []
        for state in sorted(self._states.values(), key=lambda item: int(item.run_id)):
            if state.status is CgroupRunStatus.REMOVED:
                continue
            entries.append({
                'run_id': int(state.run_id),
                'instance_id': str(state.instance_id),
                'path': state.path,
                'status': state.status.value,
                'pid': state.pid,
                'cleanup_error': state.cleanup_error,
                'config': {
                    'enabled': state.config.enabled,
                    'cpu_weight': state.config.cpu_weight,
                    'cpu_quota_usec': state.config.cpu_quota_usec,
                    'cpu_period_usec': state.config.cpu_period_usec,
                    'memory_low_bytes': state.config.memory_low_bytes,
                    'memory_high_bytes': state.config.memory_high_bytes,
                    'memory_max_bytes': state.config.memory_max_bytes,
                    'pids_max': state.config.pids_max,
                },
            })
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={
                'active_root': self._active_root,
                'runs': entries,
            },
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            return
        runs = section.data.get('runs')
        if runs is None:
            return
        if not isinstance(runs, ta.Sequence) or isinstance(runs, (str, bytes)):
            raise HandoffSectionError('cgroups handoff runs must be a list')
        for item in runs:
            if not isinstance(item, ta.Mapping):
                raise HandoffSectionError('cgroup handoff entry must be a mapping')
            if not isinstance(item.get('run_id'), int) or not isinstance(item.get('path'), str):
                raise HandoffSectionError('invalid cgroup handoff run entry')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        if snapshot is not None:
            self._active_root = snapshot.config.manager.cgroups.root
        if section is None:
            return
        if self._active_root is None and isinstance(section.data.get('active_root'), str):
            self._active_root = section.data['active_root']
        raw_runs = section.data.get('runs') or ()
        states: ta.List[CgroupRunState] = []
        for item in raw_runs:
            raw_cfg = item.get('config') or {}
            cfg = CgroupConfig(
                enabled=bool(raw_cfg.get('enabled', True)),
                cpu_weight=raw_cfg.get('cpu_weight'),
                cpu_quota_usec=raw_cfg.get('cpu_quota_usec'),
                cpu_period_usec=int(raw_cfg.get('cpu_period_usec', 100_000)),
                memory_low_bytes=raw_cfg.get('memory_low_bytes'),
                memory_high_bytes=raw_cfg.get('memory_high_bytes'),
                memory_max_bytes=raw_cfg.get('memory_max_bytes'),
                pids_max=raw_cfg.get('pids_max'),
            )
            states.append(CgroupRunState(
                state_schema_version=2,
                run_id=RunId(int(item['run_id'])),
                instance_id=InstanceId(str(item['instance_id'])),
                path=str(item['path']),
                config=cfg,
                status=CgroupRunStatus(str(item['status'])),
                pid=None if item.get('pid') is None else int(item['pid']),
                cleanup_error=None if item.get('cleanup_error') is None else str(item['cleanup_error']),
            ))
        contexts = ctx.shared.get('child_contexts')
        if contexts is None:
            contexts = self._process_manager.child_contexts() if self._process_manager is not None else {}
        self.rehydrate(states, contexts)
