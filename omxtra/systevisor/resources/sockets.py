# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import fcntl
import os
import socket
import stat
import typing as ta

from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..runtime.processes import ChildContext
from ..runtime.processes import ChildModifier
from ..utils.identities import RunId


##


_SOCKET_ACTIVATION_ENV_KEYS = (
    'LISTEN_PID',
    'LISTEN_FDS',
    'LISTEN_FDNAMES',
)

_SOCKET_DUPLICATE_MIN_FLOOR = 64


class SocketActivationError(Exception):
    pass


@dc.dataclass(frozen=True)
class InheritedSocket:
    state_schema_version: int
    name: str
    fd: int
    family: int
    socket_type: int


@dc.dataclass(frozen=True)
class PreparedSocketMapping:
    name: str
    source_fd: int
    child_fd: int


def _socket_inspect_fd(fd: int) -> ta.Tuple[int, int]:
    dup_fd = os.dup(fd)
    try:
        duplicate = socket.socket(fileno=dup_fd)
    except BaseException:
        os.close(dup_fd)
        raise
    try:
        return duplicate.family, duplicate.type
    finally:
        duplicate.close()


class InheritedSocketRegistry(HandoffParticipant):
    def __init__(
            self,
            environment: ta.Optional[ta.MutableMapping[str, str]] = None,
            *,
            pid: ta.Optional[int] = None,
            fd_start: int = 3,
            consume_environment: bool = True,
    ) -> None:
        super().__init__()

        self._environment = os.environ if environment is None else environment
        self._pid = os.getpid() if pid is None else pid
        self._fd_start = fd_start
        had_activation_environment = any(key in self._environment for key in _SOCKET_ACTIVATION_ENV_KEYS)
        self._sockets = self._capture()
        self._closed = False
        if consume_environment and had_activation_environment:
            for key in _SOCKET_ACTIVATION_ENV_KEYS:
                self._environment.pop(key, None)

    @property
    def handoff_section(self) -> str:
        return 'sockets'

    @property
    def handoff_order(self) -> int:
        return 20

    @property
    def sockets(self) -> ta.Mapping[str, InheritedSocket]:
        return self._sockets

    def _capture(self) -> ta.Dict[str, InheritedSocket]:
        raw_pid = self._environment.get('LISTEN_PID')
        raw_count = self._environment.get('LISTEN_FDS')
        if raw_pid is None and raw_count is None:
            return {}
        try:
            listen_pid = int(raw_pid or '')
        except ValueError as exc:
            raise SocketActivationError('invalid LISTEN_PID/LISTEN_FDS') from exc
        # Check LISTEN_PID match BEFORE parsing LISTEN_FDS per sd_listen_fds protocol.
        if listen_pid != self._pid:
            return {}
        try:
            count = int(raw_count or '')
        except ValueError as exc:
            raise SocketActivationError('invalid LISTEN_PID/LISTEN_FDS') from exc
        if count < 0 or count > 1024:
            raise SocketActivationError('LISTEN_FDS must be between 0 and 1024')
        if count == 0:
            return {}

        raw_names = self._environment.get('LISTEN_FDNAMES')
        if raw_names is None:
            names = tuple(f'fd{self._fd_start + index}' for index in range(count))
        else:
            names = tuple(raw_names.split(':'))
            if len(names) != count or any(not name for name in names):
                raise SocketActivationError('LISTEN_FDNAMES must name every inherited descriptor')
        if len(set(names)) != len(names):
            raise SocketActivationError('LISTEN_FDNAMES contains duplicate names')

        inherited: ta.Dict[str, InheritedSocket] = {}
        for index, name in enumerate(names):
            fd = self._fd_start + index
            try:
                fd_stat = os.fstat(fd)
            except OSError as exc:
                raise SocketActivationError(f'inherited socket descriptor {fd} is not open') from exc
            if not stat.S_ISSOCK(fd_stat.st_mode):
                raise SocketActivationError(f'inherited descriptor {fd} is not a socket')
            family, socket_type = _socket_inspect_fd(fd)
            flags = fcntl.fcntl(fd, fcntl.F_GETFD)
            fcntl.fcntl(fd, fcntl.F_SETFD, flags | fcntl.FD_CLOEXEC)
            inherited[name] = InheritedSocket(
                state_schema_version=1,
                name=name,
                fd=fd,
                family=family,
                socket_type=socket_type,
            )
        return inherited

    def require(self, names: ta.Iterable[str]) -> ta.Sequence[InheritedSocket]:
        required: ta.List[InheritedSocket] = []
        for name in names:
            try:
                required.append(self._sockets[name])
            except KeyError as exc:
                raise SocketActivationError(f'unknown inherited socket: {name!r}') from exc
        return tuple(required)

    def rehydrate(self, sockets: ta.Iterable[InheritedSocket]) -> None:
        if self._sockets or self._closed:
            raise SocketActivationError('socket registry can only be rehydrated before use')
        restored: ta.Dict[str, InheritedSocket] = {}
        for inherited in sockets:
            if inherited.state_schema_version != 1:
                raise SocketActivationError(
                    f'unsupported inherited socket schema: {inherited.state_schema_version}',
                )
            if not inherited.name or inherited.name in restored:
                raise SocketActivationError(f'duplicate inherited socket: {inherited.name!r}')
            try:
                fd_stat = os.fstat(inherited.fd)
            except OSError as exc:
                raise SocketActivationError(
                    f'inherited socket descriptor {inherited.fd} is not open',
                ) from exc
            if not stat.S_ISSOCK(fd_stat.st_mode):
                raise SocketActivationError(
                    f'inherited descriptor {inherited.fd} is not a socket',
                )
            family, socket_type = _socket_inspect_fd(inherited.fd)
            if family != inherited.family or socket_type != inherited.socket_type:
                raise SocketActivationError(
                    f'inherited socket identity changed: {inherited.name!r}',
                )
            flags = fcntl.fcntl(inherited.fd, fcntl.F_GETFD)
            fcntl.fcntl(inherited.fd, fcntl.F_SETFD, flags | fcntl.FD_CLOEXEC)
            restored[inherited.name] = inherited
        self._sockets = restored

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        entries: ta.List[ta.Dict[str, ta.Any]] = []
        for name, item in sorted(self._sockets.items()):
            fd_key = f'inherited_socket:{name}'
            ctx.fds.register(
                fd_key,
                item.fd,
                kind='inherited_socket',
                meta={'name': name, 'family': item.family, 'socket_type': item.socket_type},
            )
            entries.append({
                'name': name,
                'fd_key': fd_key,
                'family': item.family,
                'socket_type': item.socket_type,
            })
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={'sockets': entries},
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            return
        entries = section.data.get('sockets')
        if entries is None:
            return
        if not isinstance(entries, ta.Sequence) or isinstance(entries, (str, bytes)):
            raise HandoffSectionError('sockets handoff entries must be a list')
        for item in entries:
            if not isinstance(item, ta.Mapping):
                raise HandoffSectionError('socket handoff entry must be a mapping')
            ctx.fds.require(str(item.get('fd_key')), kind='inherited_socket')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        if section is None:
            return
        entries = section.data.get('sockets') or ()
        restored: ta.List[InheritedSocket] = []
        for item in entries:
            fd = ctx.fds.require(str(item['fd_key']), kind='inherited_socket').fd
            restored.append(InheritedSocket(
                state_schema_version=1,
                name=str(item['name']),
                fd=fd,
                family=int(item['family']),
                socket_type=int(item['socket_type']),
            ))
        if restored:
            self.rehydrate(restored)

    def close(self) -> None:
        if self._closed:
            return
        for inherited in self._sockets.values():
            try:
                os.close(inherited.fd)
            except OSError:
                pass
        self._sockets.clear()
        self._closed = True


class InheritedSocketChildModifier(ChildModifier):
    def __init__(self, registry: InheritedSocketRegistry) -> None:
        super().__init__()

        self._registry = registry
        self._prepared: ta.Dict[RunId, ta.Sequence[PreparedSocketMapping]] = {}

    @property
    def modifier_order(self) -> int:
        return 20

    def parent_prepare(self, context: ChildContext) -> None:
        names = context.spec.unit.resources.inherited_sockets
        if context.run_id <= 0 or not names:
            return
        inherited = self._registry.require(names)
        # Ensure duplicate FDs are always allocated strictly above the target child_fd range (3..3+N-1).
        duplicate_floor = max(_SOCKET_DUPLICATE_MIN_FLOOR, 3 + len(inherited) + 16)
        mappings: ta.List[PreparedSocketMapping] = []
        try:
            for index, item in enumerate(inherited):
                source_fd = fcntl.fcntl(
                    item.fd,
                    fcntl.F_DUPFD_CLOEXEC,
                    duplicate_floor,
                )
                mappings.append(PreparedSocketMapping(
                    name=item.name,
                    source_fd=source_fd,
                    child_fd=3 + index,
                ))
        except BaseException:
            for mapping in mappings:
                os.close(mapping.source_fd)
            raise
        self._prepared[context.run_id] = tuple(mappings)

    def preserved_fds(self, context: ChildContext) -> ta.Sequence[int]:
        return tuple(mapping.source_fd for mapping in self._prepared.get(context.run_id, ()))

    def reserved_child_fds(self, context: ChildContext) -> ta.Sequence[int]:
        return tuple(mapping.child_fd for mapping in self._prepared.get(context.run_id, ()))

    def child_environment(self, context: ChildContext) -> ta.Mapping[str, str]:
        mappings = self._prepared.get(context.run_id, ())
        if not mappings:
            return {}
        return {
            'LISTEN_PID': str(os.getpid()),
            'LISTEN_FDS': str(len(mappings)),
            'LISTEN_FDNAMES': ':'.join(mapping.name for mapping in mappings),
        }

    def before_identity(self, context: ChildContext) -> None:
        mappings = self._prepared.get(context.run_id, ())
        try:
            for mapping in mappings:
                os.dup2(mapping.source_fd, mapping.child_fd)
                os.set_inheritable(mapping.child_fd, True)
        finally:
            for mapping in mappings:
                try:
                    os.close(mapping.source_fd)
                except OSError:
                    pass

    def _finish(self, run_id: RunId) -> None:
        for mapping in self._prepared.pop(run_id, ()):
            try:
                os.close(mapping.source_fd)
            except OSError:
                pass

    def parent_spawned(self, context: ChildContext, pid: int) -> None:
        self._finish(context.run_id)

    def parent_spawn_failed(self, context: ChildContext) -> None:
        self._finish(context.run_id)
