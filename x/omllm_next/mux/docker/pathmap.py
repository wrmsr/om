import os.path
import typing as ta

from ..types.specs import DockerMount


##


def _norm(p: str) -> str:
    n = os.path.normpath(p)
    if n != '/' and n.endswith('/'):
        n = n.rstrip('/')
    return n


def _is_under(path: str, root: str) -> bool:
    if root == '/':
        return path.startswith('/')
    return path == root or path.startswith(root + '/')


class ContainerPathMapper:
    """
    Translates between container paths and host paths using declared `DockerMount` entries.

    Longest-prefix mount wins. Returns `None` when a container path has no matching host bind mount (signaling callers
    such as the JSONL watcher to read via `docker exec` instead of direct host filesystem IO).
    """

    def __init__(self, mounts: ta.Sequence[DockerMount] = ()) -> None:
        super().__init__()

        self._mounts = tuple(
            DockerMount(
                source=_norm(m.source),
                target=_norm(m.target),
                read_only=m.read_only,
            )
            for m in mounts
        )
        self._by_target = tuple(sorted(self._mounts, key=lambda m: len(m.target), reverse=True))
        self._by_source = tuple(sorted(self._mounts, key=lambda m: len(m.source), reverse=True))

    @property
    def mounts(self) -> ta.Sequence[DockerMount]:
        return self._mounts

    def container_to_host(self, container_path: str) -> str | None:
        norm = _norm(container_path)
        for m in self._by_target:
            if _is_under(norm, m.target):
                rel = os.path.relpath(norm, m.target)
                if rel == '.':
                    return m.source
                return os.path.join(m.source, rel)
        return None

    def host_to_container(self, host_path: str) -> str | None:
        norm = _norm(host_path)
        for m in self._by_source:
            if _is_under(norm, m.source):
                rel = os.path.relpath(norm, m.source)
                if rel == '.':
                    return m.target
                return os.path.join(m.target, rel)
        return None
