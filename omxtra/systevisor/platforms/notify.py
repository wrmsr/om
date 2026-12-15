# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import os
import socket
import typing as ta

from omcore.lite.abstract import Abstract
from omcore.logs.modules import get_module_logger


##


_NOTIFY_LOG = get_module_logger(globals())


class ServiceNotifier(Abstract):
    @abc.abstractmethod
    def notify(self, message: str) -> bool:
        raise NotImplementedError


class SystemdServiceNotifier(ServiceNotifier):
    def __init__(self, notify_socket: ta.Optional[str] = None) -> None:
        super().__init__()

        raw = notify_socket if notify_socket is not None else os.environ.get('NOTIFY_SOCKET')
        self._notify_socket: ta.Optional[str] = raw or None

    def notify(self, message: str) -> bool:
        if not self._notify_socket:
            return False
        address = self._notify_socket
        if address.startswith('@'):
            address = '\x00' + address[1:]
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notifier_socket:
                notifier_socket.setblocking(False)
                notifier_socket.connect(address)
                notifier_socket.sendall(message.encode('utf-8'))
        except OSError as exc:
            _NOTIFY_LOG.warning('Systevisor systemd notify failed: %s', exc)
            return False
        return True
