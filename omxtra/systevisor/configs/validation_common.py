# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import ipaddress
import math
import typing as ta

from .diagnostics import ConfigDiagnostic
from .diagnostics import ConfigDiagnosticSeverity
from .diagnostics import ConfigDiagnosticStage
from .models import Config
from .sources import ConfigProvenance


##


CONFIG_VALIDATION_HEALTH_HOST_MESSAGE = (
    'health probe hosts must be an IP address or localhost: the manager has one thread, and resolving a name on it '
    'would hold up every unit for as long as the resolver took'
)


def validation_error(
        code: str,
        message: str,
        *object_path: str,
) -> ConfigDiagnostic:
    return ConfigDiagnostic(
        severity=ConfigDiagnosticSeverity.ERROR,
        stage=ConfigDiagnosticStage.VALIDATE,
        code=code,
        message=message,
        object_path=object_path,
    )


def is_finite_number(value: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def is_loopback_host(host: str) -> bool:
    # Decided from the text alone: resolving a name here would make validity depend on the resolver, so any name but
    # the conventional one counts as reachable from elsewhere, as does a wildcard or empty address.
    if host == 'localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_numeric_host(host: ta.Optional[str]) -> bool:
    if host == 'localhost':
        return True
    try:
        ipaddress.ip_address(host or '')
    except ValueError:
        return False
    return True


def build_dependency_graph(config: Config) -> ta.Dict[str, ta.Set[str]]:
    graph: ta.Dict[str, ta.Set[str]] = {unit_name: set() for unit_name in config.units}
    for unit_name, unit in config.units.items():
        dependencies = unit.dependencies
        graph[unit_name].update(dependencies.requires)
        graph[unit_name].update(dependencies.wants)
        graph[unit_name].update(dependencies.after)
        for target in dependencies.before:
            if target in graph:
                graph[target].add(unit_name)
    return graph


def find_dependency_cycles(config: Config) -> ta.Tuple[ta.Tuple[str, ...], ...]:
    """Iterative DFS cycle detection so deep dependency chains cannot hit RecursionError."""

    graph = build_dependency_graph(config)
    visiting: ta.Set[str] = set()
    visited: ta.Set[str] = set()
    cycles: ta.List[ta.Tuple[str, ...]] = []
    seen_cycles: ta.Set[ta.Tuple[str, ...]] = set()

    for root in sorted(graph):
        if root in visited:
            continue
        stack: ta.List[ta.Tuple[str, ta.Iterator[str]]] = [(root, iter(sorted(graph[root])))]
        path: ta.List[str] = [root]
        visiting.add(root)

        while stack:
            node, neighbors = stack[-1]
            try:
                neighbor = next(neighbors)
            except StopIteration:
                stack.pop()
                path.pop()
                visiting.remove(node)
                visited.add(node)
                continue

            if neighbor not in graph or neighbor in visited:
                continue
            if neighbor in visiting:
                index = path.index(neighbor)
                cycle = (*path[index:], neighbor)
                if cycle not in seen_cycles:
                    seen_cycles.add(cycle)
                    cycles.append(cycle)
                continue

            visiting.add(neighbor)
            path.append(neighbor)
            stack.append((neighbor, iter(sorted(graph[neighbor]))))

    return tuple(cycles)


def lookup_provenance(
        object_path: ta.Sequence[str],
        provenance_map: ta.Mapping[ta.Tuple[str, ...], str],
) -> ta.Optional[str]:
    if not object_path:
        return None
    key = tuple(object_path)
    # Exact match or nearest ancestor/descendant match.
    for length in range(len(key), 0, -1):
        source = provenance_map.get(key[:length])
        if source is not None:
            return source
    for prov_path, source in provenance_map.items():
        if len(prov_path) >= len(key) and prov_path[:len(key)] == key:
            return source
    return None


def attach_provenance(
        diagnostics: ta.Sequence[ConfigDiagnostic],
        provenance: ta.Sequence[ConfigProvenance],
) -> ta.Tuple[ConfigDiagnostic, ...]:
    if not diagnostics or not provenance:
        return tuple(diagnostics)
    provenance_map = {tuple(item.object_path): item.source for item in provenance}
    enriched: ta.List[ConfigDiagnostic] = []
    for diag in diagnostics:
        if diag.source is None and diag.object_path:
            source = lookup_provenance(diag.object_path, provenance_map)
            if source is not None:
                enriched.append(dc.replace(diag, source=source))
                continue
        enriched.append(diag)
    return tuple(enriched)
