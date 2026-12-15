# @om-lite
# ruff: noqa: UP006 UP007 UP037 UP045
import logging
import logging.handlers
import os.path
import typing as ta

from omcore.logs.std.filters import TidLoggingFilter
from omcore.logs.std.standard import STANDARD_LOG_FORMAT_PARTS
from omcore.logs.std.standard import StandardLoggingFormatter
from omcore.os.journald import JournaldLoggingHandler

from ..configs.models import ManagerLogConfig
from .pidfile import PlatformError


##


class PreparedManagerLogging:
    def __init__(
            self,
            owner: 'ManagerLogging',
            config: ManagerLogConfig,
            handlers: ta.Sequence[logging.Handler],
            *,
            reused: ta.AbstractSet[int] = frozenset(),
    ) -> None:
        super().__init__()

        self._owner = owner
        self._config = config
        self._handlers = tuple(handlers)
        self._reused = reused
        self._finished = False

    def commit(self) -> None:
        if self._finished:
            raise PlatformError('manager logging change is already finished')
        self._owner._commit(self._config, self._handlers, self._reused)  # noqa: SLF001
        self._finished = True

    def rollback(self) -> None:
        if self._finished:
            return
        for handler in self._handlers:
            if id(handler) not in self._reused:
                handler.close()
        self._finished = True


class ManagerLogging:
    def __init__(self, target: ta.Optional[logging.Logger] = None) -> None:
        super().__init__()

        self._target = target if target is not None else logging.getLogger()
        self._handlers: ta.Sequence[logging.Handler] = ()
        self._config: ta.Optional[ManagerLogConfig] = None
        self._previous_level: ta.Optional[int] = None

    @property
    def config(self) -> ta.Optional[ManagerLogConfig]:
        return self._config

    def _existing_file_handler(self, path: str) -> ta.Optional[logging.handlers.RotatingFileHandler]:
        target_abs = os.path.abspath(path)
        for handler in self._handlers:
            if isinstance(handler, logging.handlers.RotatingFileHandler):
                if os.path.abspath(handler.baseFilename) == target_abs:
                    return handler
        return None

    def prepare(self, config: ManagerLogConfig) -> PreparedManagerLogging:
        formatter = StandardLoggingFormatter(StandardLoggingFormatter.build_log_format(STANDARD_LOG_FORMAT_PARTS))
        handlers: ta.List[logging.Handler] = []
        reused: ta.Set[int] = set()
        try:
            if config.stderr:
                handlers.append(logging.StreamHandler())
            if config.file is not None:
                existing = self._existing_file_handler(config.file)
                if existing is not None:
                    handlers.append(existing)
                    reused.add(id(existing))
                else:
                    # delay=True prevents creating an empty file on disk if the config change is rolled back.
                    handlers.append(logging.handlers.RotatingFileHandler(
                        config.file,
                        maxBytes=config.max_bytes,
                        backupCount=config.backups,
                        delay=True,
                    ))
            if config.journald:
                handlers.append(JournaldLoggingHandler())
            for handler in handlers:
                if id(handler) not in reused:
                    handler.setFormatter(formatter)
                    handler.addFilter(TidLoggingFilter())
        except BaseException:
            for handler in handlers:
                if id(handler) not in reused:
                    handler.close()
            raise
        return PreparedManagerLogging(self, config, handlers, reused=frozenset(reused))

    def configure(self, config: ManagerLogConfig) -> None:
        self.prepare(config).commit()

    def _commit(
            self,
            config: ManagerLogConfig,
            handlers: ta.Sequence[logging.Handler],
            reused: ta.AbstractSet[int],
    ) -> None:
        old_handlers = self._handlers
        if self._previous_level is None:
            self._previous_level = self._target.level
        for handler in handlers:
            if id(handler) in reused:
                if isinstance(handler, logging.handlers.RotatingFileHandler):
                    handler.maxBytes = config.max_bytes
                    handler.backupCount = config.backups
            else:
                self._target.addHandler(handler)
        self._target.setLevel(config.level.upper())
        self._handlers = tuple(handlers)
        self._config = config
        for handler in old_handlers:
            if id(handler) not in reused:
                self._target.removeHandler(handler)
                handler.close()

    def close(self) -> None:
        for handler in self._handlers:
            self._target.removeHandler(handler)
            handler.close()
        self._handlers = ()
        self._config = None
        if self._previous_level is not None:
            self._target.setLevel(self._previous_level)
            self._previous_level = None
