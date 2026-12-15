# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import ctypes
import os
import sys
import typing as ta

from omcore.lite.abstract import Abstract

from ..configs.models import NamespaceConfig
from ..runtime.processes import ChildContext
from ..runtime.processes import ChildModifier


##


_NAMESPACE_CLONE_NEWNS = 0x00020000
_NAMESPACE_CLONE_NEWCGROUP = 0x02000000
_NAMESPACE_CLONE_NEWUTS = 0x04000000
_NAMESPACE_CLONE_NEWIPC = 0x08000000
_NAMESPACE_CLONE_NEWNET = 0x40000000

_NAMESPACE_MS_REC = 16384
_NAMESPACE_MS_PRIVATE = 1 << 18


class NamespaceError(Exception):
    pass


class NamespaceBackend(Abstract):
    def check_supported(self) -> None:
        pass

    @abc.abstractmethod
    def apply(self, flags: int, *, private_mounts: bool, hostname: ta.Optional[str]) -> None:
        raise NotImplementedError


class LinuxNamespaceBackend(NamespaceBackend):
    def __init__(self) -> None:
        super().__init__()

        # Load libc pre-fork so the child never invokes dlopen/ctypes setup inside a memory-capped cgroup.
        self._libc: ta.Optional[ctypes.CDLL] = (
            ctypes.CDLL(None, use_errno=True) if sys.platform == 'linux' else None
        )

    def check_supported(self) -> None:
        if sys.platform != 'linux':
            raise NamespaceError('namespace isolation is supported only on Linux')

    def apply(self, flags: int, *, private_mounts: bool, hostname: ta.Optional[str]) -> None:
        self.check_supported()
        if not flags:
            raise NamespaceError('namespace apply requires at least one clone flag')
        if private_mounts and not (flags & _NAMESPACE_CLONE_NEWNS):
            raise NamespaceError('private mounts require CLONE_NEWNS')
        if hostname is not None and not (flags & _NAMESPACE_CLONE_NEWUTS):
            raise NamespaceError('hostname requires CLONE_NEWUTS')

        libc = self._libc or ctypes.CDLL(None, use_errno=True)
        libc_unshare = getattr(libc, 'unshare', None)
        if libc_unshare is None:
            raise NamespaceError('libc does not expose unshare')
        libc_unshare.argtypes = [ctypes.c_int]
        libc_unshare.restype = ctypes.c_int
        ctypes.set_errno(0)
        if libc_unshare(flags) != 0:
            error_number = ctypes.get_errno()
            raise OSError(error_number, os.strerror(error_number), 'unshare')

        if private_mounts:
            libc_mount = getattr(libc, 'mount', None)
            if libc_mount is None:
                raise NamespaceError('libc does not expose mount')
            libc_mount.argtypes = [
                ctypes.c_char_p,
                ctypes.c_char_p,
                ctypes.c_char_p,
                ctypes.c_ulong,
                ctypes.c_void_p,
            ]
            libc_mount.restype = ctypes.c_int
            ctypes.set_errno(0)
            if libc_mount(
                    None,
                    b'/',
                    None,
                    _NAMESPACE_MS_REC | _NAMESPACE_MS_PRIVATE,
                    None,
            ) != 0:
                error_number = ctypes.get_errno()
                raise OSError(error_number, os.strerror(error_number), 'mount-private')

        if hostname is not None:
            libc_sethostname = getattr(libc, 'sethostname', None)
            if libc_sethostname is None:
                raise NamespaceError('libc does not expose sethostname')
            encoded = hostname.encode('utf-8')
            libc_sethostname.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
            libc_sethostname.restype = ctypes.c_int
            ctypes.set_errno(0)
            if libc_sethostname(encoded, len(encoded)) != 0:
                error_number = ctypes.get_errno()
                raise OSError(error_number, os.strerror(error_number), 'sethostname')


def namespace_flags(config: NamespaceConfig) -> int:
    flags = 0
    if config.mount:
        flags |= _NAMESPACE_CLONE_NEWNS
    if config.cgroup:
        flags |= _NAMESPACE_CLONE_NEWCGROUP
    if config.uts:
        flags |= _NAMESPACE_CLONE_NEWUTS
    if config.ipc:
        flags |= _NAMESPACE_CLONE_NEWIPC
    if config.network:
        flags |= _NAMESPACE_CLONE_NEWNET
    return flags


class NamespaceChildModifier(ChildModifier):
    def __init__(self, backend: NamespaceBackend) -> None:
        super().__init__()

        self._backend = backend

    @property
    def modifier_order(self) -> int:
        return 30

    def before_identity(self, context: ChildContext) -> None:
        if context.run_id <= 0:
            return
        config = context.spec.unit.resources.namespaces
        flags = namespace_flags(config)
        if flags:
            self._backend.apply(flags, private_mounts=config.mount, hostname=config.hostname)
