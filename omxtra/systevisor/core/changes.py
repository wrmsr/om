# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import typing as ta

from ..configs.models import OutputConfig
from ..configs.models import OutputMode
from ..configs.models import UnitConfig
from .states import UnitChangeKind


##


@dc.dataclass(frozen=True)
class UnitChange:
    kind: UnitChangeKind
    changed_paths: ta.Sequence[str]
    restart_paths: ta.Sequence[str]
    live_paths: ta.Sequence[str]


def _changes_output_topology(output: OutputConfig) -> str:
    if output.mode in {
            OutputMode.CAPTURE,
            OutputMode.FILE,
            OutputMode.STDOUT,
    }:
        return 'pipe'
    return output.mode.value


def classify_unit_change(old: UnitConfig, new: UnitConfig) -> UnitChange:
    restart_paths: ta.List[str] = []
    live_paths: ta.List[str] = []

    restart_candidates: ta.Sequence[ta.Tuple[str, ta.Any, ta.Any]] = (
        ('exec', old.exec, new.exec),
        ('identity', old.identity, new.identity),
        ('kind', old.kind, new.kind),
        ('stdio.stdin', old.stdio.stdin, new.stdio.stdin),
        ('stdio.redirect_stderr', old.stdio.redirect_stderr, new.stdio.redirect_stderr),
        ('stop.scope', old.stop.scope, new.stop.scope),
        ('stop.kill_scope', old.stop.kill_scope, new.stop.kill_scope),
        ('signals.scope', old.signals.scope, new.signals.scope),
        ('resources.cgroup', old.resources.cgroup, new.resources.cgroup),
        ('resources.namespaces', old.resources.namespaces, new.resources.namespaces),
        ('resources.inherited_sockets', old.resources.inherited_sockets, new.resources.inherited_sockets),
    )
    for path, old_value, new_value in restart_candidates:
        if old_value != new_value:
            restart_paths.append(path)

    for channel_name, old_output, new_output in (
            ('stdout', old.stdio.stdout, new.stdio.stdout),
            ('stderr', old.stdio.stderr, new.stdio.stderr),
    ):
        if old_output == new_output:
            continue
        path = f'stdio.{channel_name}'
        if _changes_output_topology(old_output) != _changes_output_topology(new_output):
            restart_paths.append(path)
        else:
            live_paths.append(path)

    live_candidates: ta.Sequence[ta.Tuple[str, ta.Any, ta.Any]] = (
        ('replicas', old.replicas, new.replicas),
        ('replica_start', old.replica_start, new.replica_start),
        ('autostart', old.autostart, new.autostart),
        ('priority', old.priority, new.priority),
        ('restart', old.restart, new.restart),
        ('stop.signal', old.stop.signal, new.stop.signal),
        ('stop.timeout_secs', old.stop.timeout_secs, new.stop.timeout_secs),
        ('stop.kill_signal', old.stop.kill_signal, new.stop.kill_signal),
        ('signals.forward', old.signals.forward, new.signals.forward),
        ('dependencies', old.dependencies, new.dependencies),
        ('health', old.health, new.health),
        ('resources.observe', old.resources.observe, new.resources.observe),
        ('tags', old.tags, new.tags),
    )
    for path, old_value, new_value in live_candidates:
        if old_value != new_value:
            live_paths.append(path)

    changed_paths = (*restart_paths, *live_paths)
    if restart_paths:
        kind = UnitChangeKind.RESTART
    elif live_paths:
        kind = UnitChangeKind.LIVE
    else:
        kind = UnitChangeKind.NONE
    return UnitChange(
        kind=kind,
        changed_paths=changed_paths,
        restart_paths=tuple(restart_paths),
        live_paths=tuple(live_paths),
    )
