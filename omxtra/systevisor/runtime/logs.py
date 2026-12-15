# @om-lite
# ruff: noqa: UP006 UP007 UP037 UP045
import dataclasses as dc
import os
import os.path
import re
import typing as ta

from ..configs.models import ManagerConfig
from ..configs.models import OutputConfig
from ..configs.models import OutputMode
from ..configs.snapshots import ConfigSnapshot
from ..core.effects import ApplyLiveConfigEffect
from ..core.effects import SpawnProcessEffect
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..utils.clocks import Clock
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.io import atomic_write_bytes
from .events import EventBus
from .log_ring import ByteRingBuffer
from .log_ring import LogChannelInfo
from .log_ring import LogChannelState
from .log_ring import LogChunkEvent
from .log_ring import LogRead
from .log_ring import LogStream
from .log_ring import ProcessOutputFdioHandler
from .log_ring import strip_ansi_bytes
from .log_sinks import ChildSyslogWriter
from .log_sinks import FdLogSink
from .log_sinks import LogSink
from .log_sinks import PosixChildSyslogWriter
from .log_sinks import RotatingFileLogSink
from .log_sinks import SyslogLogSink


__all__ = (
    'ByteRingBuffer',
    'ChildSyslogWriter',
    'FdLogSink',
    'LogChannel',
    'LogChannelInfo',
    'LogChannelState',
    'LogChunkEvent',
    'LogManager',
    'LogRead',
    'LogSink',
    'LogStream',
    'LogSubscription',
    'PosixChildSyslogWriter',
    'ProcessOutputFdioHandler',
    'RotatingFileLogSink',
    'SyslogLogSink',
)


##


_LOGS_AUTO_FILE_RE = re.compile(
    r'^systevisor-child-[A-Za-z0-9_.:-]+-[0-9]+-(?:stdout|stderr)\.log(?:\.[1-9][0-9]*)?$',
)


class LogSubscription:
    def __init__(self, manager: 'LogManager', subscription_id: int) -> None:
        super().__init__()

        self._manager = manager
        self._subscription_id = subscription_id
        self._closed = False

    def close(self) -> None:
        if not self._closed:
            self._manager.unsubscribe(self._subscription_id)
            self._closed = True


@dc.dataclass()
class LogChannel:
    run_id: RunId
    instance_id: InstanceId
    stream: LogStream
    config: OutputConfig
    ring: ByteRingBuffer
    sinks: ta.List[LogSink] = dc.field(default_factory=list)
    retired: bool = False
    output_open: bool = False
    created_at: float = 0.
    last_activity_at: ta.Optional[float] = None


class LogManager(HandoffParticipant):
    def __init__(
            self,
            event_bus: EventBus,
            clock: Clock,
            syslog_writer: ta.Optional[ChildSyslogWriter] = None,
            *,
            default_strip_ansi: bool = False,
            retained_runs: int = 2,
    ) -> None:
        super().__init__()

        if retained_runs < 0:
            raise ValueError(retained_runs)
        self._event_bus = event_bus
        self._clock = clock
        self._syslog_writer = syslog_writer
        self._default_strip_ansi = default_strip_ansi
        self._retained_runs = retained_runs
        self._child_log_directory: ta.Optional[str] = None
        self._cleanup_auto_logs = False
        self._channels: ta.Dict[ta.Tuple[RunId, LogStream], LogChannel] = {}
        self._subscriptions: ta.Dict[
            int,
            ta.Tuple[
                ta.Optional[RunId],
                ta.Optional[LogStream],
                ta.Callable[[LogChunkEvent], None],
            ],
        ] = {}
        self._next_subscription_id = 1

    @property
    def handoff_section(self) -> str:
        return 'logs'

    @property
    def handoff_order(self) -> int:
        return 70

    @property
    def handoff_critical(self) -> bool:
        return False

    def _auto_file(
            self,
            run_id: RunId,
            instance_id: InstanceId,
            stream: LogStream,
            config: OutputConfig,
    ) -> ta.Optional[str]:
        if config.mode is not OutputMode.FILE or config.file is not None:
            return None
        if self._child_log_directory is None:
            raise ValueError('automatic file output requires a child log directory')
        return os.path.join(
            self._child_log_directory,
            f'systevisor-child-{instance_id}-{int(run_id)}-{stream.value}.log',
        )

    def _make_sinks(
            self,
            run_id: RunId,
            instance_id: InstanceId,
            stream: LogStream,
            config: OutputConfig,
            *,
            reopen: bool = False,
    ) -> ta.List[LogSink]:
        sinks: ta.List[LogSink] = []
        if config.mode is OutputMode.FILE:
            file = config.file
            if file is None:
                file = self._auto_file(run_id, instance_id, stream, config)
            sinks.append(RotatingFileLogSink(dc.replace(
                config,
                file=file,
                append=True if reopen else config.append,
            )))
        elif config.mode is OutputMode.STDOUT:
            sinks.append(FdLogSink(1 if stream is LogStream.STDOUT else 2))
        if config.syslog:
            if self._syslog_writer is None:
                raise RuntimeError('syslog output is not configured')
            sinks.append(SyslogLogSink(self._syslog_writer, instance_id, run_id, stream))
        return sinks

    def configure_manager(self, config: ManagerConfig, *, cleanup: bool) -> None:
        directory = config.child_log_directory
        if directory is not None:
            os.makedirs(directory, mode=0o755, exist_ok=True)
            if not os.path.isdir(directory):
                raise NotADirectoryError(directory)
            directory = os.path.realpath(directory)
        if self._channels and directory != self._child_log_directory:
            raise RuntimeError('child log directory cannot change while log channels exist')
        self._child_log_directory = directory
        self._cleanup_auto_logs = config.cleanup_auto_logs
        if cleanup and config.cleanup_auto_logs and directory is not None:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if _LOGS_AUTO_FILE_RE.fullmatch(entry.name) and entry.is_file(follow_symlinks=False):
                        os.unlink(entry.path)

    def set_default_strip_ansi(self, enabled: bool) -> None:
        self._default_strip_ansi = enabled

    def set_retained_runs(self, retained_runs: int) -> None:
        if retained_runs < 0:
            raise ValueError(retained_runs)
        self._retained_runs = retained_runs
        self._evict()

    def _output_handler(
            self,
            run_id: RunId,
            stream: LogStream,
            fd: int,
    ) -> ProcessOutputFdioHandler:
        def handle_data(data: bytes) -> None:
            self.append(run_id, stream, data)

        def handle_closed() -> None:
            channel = self._channels.get((run_id, stream))
            if channel is not None:
                channel.output_open = False
                self._settle(run_id)

        return ProcessOutputFdioHandler(fd, run_id, stream, handle_data, handle_closed)

    def _settle(self, run_id: RunId) -> None:
        for (channel_run_id, _), channel in self._channels.items():
            if channel_run_id == run_id and channel.retired and not channel.output_open:
                for sink in channel.sinks:
                    sink.close()
                channel.sinks = []
        self._evict()

    def _evict(self) -> None:
        settled: ta.Dict[InstanceId, ta.Set[RunId]] = {}
        unsettled: ta.Set[RunId] = set()
        for (run_id, _), channel in self._channels.items():
            if channel.retired and not channel.output_open:
                settled.setdefault(channel.instance_id, set()).add(run_id)
            else:
                unsettled.add(run_id)

        evicted: ta.Set[RunId] = set()
        for run_ids in settled.values():
            ordered = sorted(run_ids - unsettled)
            evicted.update(ordered[:max(0, len(ordered) - self._retained_runs)])

        for key in [key for key in self._channels if key[0] in evicted]:
            channel = self._channels.pop(key)
            if self._cleanup_auto_logs:
                self._remove_auto_files(channel)

    def _remove_auto_files(self, channel: LogChannel) -> None:
        path = self._auto_file(channel.run_id, channel.instance_id, channel.stream, channel.config)
        if path is None:
            return
        for candidate in (path, *(f'{path}.{index}' for index in range(1, channel.config.backups + 1))):
            try:
                os.unlink(candidate)
            except FileNotFoundError:
                pass
            except OSError as exc:
                self._event_bus.publish('log.cleanup_error', {
                    'run_id': channel.run_id,
                    'stream': channel.stream.value,
                    'message': str(exc),
                }, self._clock.monotonic())

    def register_process(
            self,
            effect: SpawnProcessEffect,
            stdout_fd: ta.Optional[int],
            stderr_fd: ta.Optional[int],
    ) -> ta.Sequence[ProcessOutputFdioHandler]:
        channels: ta.List[ta.Tuple[LogChannel, int]] = []
        for stream, output_config, fd in (
                (LogStream.STDOUT, effect.spec.unit.stdio.stdout, stdout_fd),
                (LogStream.STDERR, effect.spec.unit.stdio.stderr, stderr_fd),
        ):
            if fd is None:
                continue
            channels.append((LogChannel(
                run_id=effect.run_id,
                instance_id=effect.instance_id,
                stream=stream,
                config=output_config,
                ring=ByteRingBuffer(output_config.back_buffer_bytes),
                sinks=self._make_sinks(effect.run_id, effect.instance_id, stream, output_config),
                output_open=True,
                created_at=self._clock.monotonic(),
            ), fd))

        handlers: ta.List[ProcessOutputFdioHandler] = []
        for channel, fd in channels:
            self._channels[(channel.run_id, channel.stream)] = channel
            handlers.append(self._output_handler(channel.run_id, channel.stream, fd))
        return tuple(handlers)

    def has_channel(self, run_id: RunId, stream: LogStream) -> bool:
        return (run_id, stream) in self._channels

    def ensure_channel_for_rehydrated_output(
            self,
            run_id: RunId,
            instance_id: InstanceId,
            stream: LogStream,
            config: OutputConfig,
            *,
            retired: bool = False,
    ) -> None:
        key = (run_id, stream)
        if key in self._channels:
            return
        self._channels[key] = LogChannel(
            run_id=run_id,
            instance_id=instance_id,
            stream=stream,
            config=config,
            ring=ByteRingBuffer(config.back_buffer_bytes),
            sinks=[] if retired else self._make_sinks(run_id, instance_id, stream, config, reopen=True),
            retired=retired,
            created_at=self._clock.monotonic(),
        )

    def attach_rehydrated_output(
            self,
            run_id: RunId,
            stream: LogStream,
            fd: int,
    ) -> ProcessOutputFdioHandler:
        channel = self._channels.get((run_id, stream))
        if channel is None:
            raise RuntimeError(f'cannot attach output without a log channel: {run_id}:{stream.value}')
        if channel.retired and not channel.sinks:
            channel.sinks = self._make_sinks(run_id, channel.instance_id, stream, channel.config, reopen=True)
        channel.output_open = True
        return self._output_handler(run_id, stream, fd)

    def append(self, run_id: RunId, stream: LogStream, data: bytes) -> None:
        channel = self._channels.get((run_id, stream))
        if channel is None:
            return
        channel.last_activity_at = self._clock.monotonic()
        strip_ansi = channel.config.strip_ansi
        should_strip_ansi = strip_ansi if strip_ansi is not None else self._default_strip_ansi
        if should_strip_ansi:
            data = strip_ansi_bytes(data)
        start_offset, end_offset = channel.ring.append(data)

        retained_sinks: ta.List[LogSink] = []
        for sink in channel.sinks:
            try:
                sink.write(data)
            except Exception as exc:  # noqa: BLE001
                sink.close()
                self._event_bus.publish('log.sink_error', {
                    'run_id': run_id,
                    'stream': stream.value,
                    'message': str(exc),
                }, self._clock.monotonic())
            else:
                retained_sinks.append(sink)
        channel.sinks = retained_sinks

        chunk_event = LogChunkEvent(
            run_id=run_id,
            instance_id=channel.instance_id,
            stream=stream,
            start_offset=start_offset,
            end_offset=end_offset,
            data=data,
        )
        for subscription_id, (selected_run_id, selected_stream, callback) in tuple(self._subscriptions.items()):
            if selected_run_id is not None and selected_run_id != run_id:
                continue
            if selected_stream is not None and selected_stream is not stream:
                continue
            try:
                callback(chunk_event)
            except Exception as exc:  # noqa: BLE001
                self._subscriptions.pop(subscription_id, None)
                self._event_bus.publish('log.subscriber_error', {
                    'subscription_id': subscription_id,
                    'message': str(exc),
                }, self._clock.monotonic())

        if channel.config.emit_events:
            self._event_bus.publish('process.log', chunk_event, self._clock.monotonic())

    def subscribe(
            self,
            callback: ta.Callable[[LogChunkEvent], None],
            *,
            run_id: ta.Optional[RunId] = None,
            stream: ta.Optional[LogStream] = None,
    ) -> LogSubscription:
        subscription_id = self._next_subscription_id
        self._next_subscription_id += 1
        self._subscriptions[subscription_id] = (run_id, stream, callback)
        return LogSubscription(self, subscription_id)

    def unsubscribe(self, subscription_id: int) -> None:
        self._subscriptions.pop(subscription_id, None)

    def channels(self) -> ta.Sequence[LogChannelInfo]:
        return tuple(
            LogChannelInfo(
                run_id=channel.run_id,
                instance_id=channel.instance_id,
                stream=channel.stream,
                start_offset=channel.ring.start_offset,
                end_offset=channel.ring.end_offset,
                retired=channel.retired,
            )
            for _, channel in sorted(
                self._channels.items(),
                key=lambda item: (item[0][0], item[0][1].value),
            )
        )

    def snapshot_states(self) -> ta.Sequence[LogChannelState]:
        states: ta.List[LogChannelState] = []
        for _, channel in sorted(
                self._channels.items(),
                key=lambda item: (item[0][0], item[0][1].value),
        ):
            data, end_offset = channel.ring.snapshot()
            states.append(LogChannelState(
                state_schema_version=1,
                run_id=channel.run_id,
                instance_id=channel.instance_id,
                stream=channel.stream,
                config=channel.config,
                data=data,
                end_offset=end_offset,
                retired=channel.retired,
                created_at=channel.created_at,
                last_activity_at=channel.last_activity_at,
            ))
        return tuple(states)

    def rehydrate(self, states: ta.Iterable[LogChannelState]) -> None:
        if self._channels or self._subscriptions:
            raise RuntimeError('log manager can only be rehydrated before use')
        for state in states:
            if state.state_schema_version != 1:
                raise ValueError(f'unsupported log channel schema: {state.state_schema_version}')
            key = (state.run_id, state.stream)
            if key in self._channels:
                raise ValueError(f'duplicate log channel: {state.run_id}:{state.stream.value}')
            ring = ByteRingBuffer(state.config.back_buffer_bytes)
            ring.rehydrate(state.data, state.end_offset)
            self._channels[key] = LogChannel(
                run_id=state.run_id,
                instance_id=state.instance_id,
                stream=state.stream,
                config=state.config,
                ring=ring,
                sinks=[] if state.retired else self._make_sinks(
                    state.run_id,
                    state.instance_id,
                    state.stream,
                    state.config,
                    reopen=True,
                ),
                retired=state.retired,
                created_at=state.created_at,
                last_activity_at=state.last_activity_at,
            )

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        # Write raw ring buffer bytes to a binary sidecar file (never base64 inside manifest JSON!) so large
        # back_buffer_bytes never blow up manifest size limits.
        entries: ta.List[ta.Dict[str, ta.Any]] = []
        sidecar_chunks: ta.List[bytes] = []
        sidecar_offset = 0
        for _, channel in sorted(self._channels.items(), key=lambda item: (item[0][0], item[0][1].value)):
            data, end_offset = channel.ring.snapshot()
            data_len = len(data)
            if not ctx.probe and data_len:
                sidecar_chunks.append(data)
            entries.append({
                'run_id': int(channel.run_id),
                'instance_id': str(channel.instance_id),
                'stream': channel.stream.value,
                'retired': channel.retired,
                'end_offset': end_offset,
                'sidecar_offset': sidecar_offset,
                'sidecar_length': data_len,
                'back_buffer_bytes': channel.config.back_buffer_bytes,
                'mode': channel.config.mode.value,
                'file': channel.config.file,
                'append': channel.config.append,
                'max_bytes': channel.config.max_bytes,
                'backups': channel.config.backups,
                'emit_events': channel.config.emit_events,
                'syslog': channel.config.syslog,
                'strip_ansi': channel.config.strip_ansi,
            })
            sidecar_offset += data_len

        sidecar_name: ta.Optional[str] = None
        if not ctx.probe and sidecar_chunks:
            sidecar_name = 'logs.bin'
            try:
                atomic_write_bytes(ctx.sidecar_path(sidecar_name), b''.join(sidecar_chunks), mode=0o600)
            except OSError:
                sidecar_name = None

        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=False,
            data={'sidecar': sidecar_name, 'channels': entries},
        )

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        if snapshot is not None:
            self.configure_manager(snapshot.config.manager, cleanup=False)
        if section is None:
            return
        raw_channels = section.data.get('channels')
        if not isinstance(raw_channels, ta.Sequence) or isinstance(raw_channels, (str, bytes)):
            return
        sidecar_bytes = b''
        sidecar_name = section.data.get('sidecar')
        if isinstance(sidecar_name, str) and sidecar_name:
            try:
                with open(ctx.sidecar_path(sidecar_name), 'rb') as handle:
                    sidecar_bytes = handle.read()
            except OSError:
                sidecar_bytes = b''

        now = self._clock.monotonic()
        for item in raw_channels:
            if not isinstance(item, ta.Mapping):
                continue
            try:
                run_id = RunId(int(item['run_id']))
                instance_id = InstanceId(str(item['instance_id']))
                stream = LogStream(str(item['stream']))
                mode = OutputMode(str(item.get('mode', OutputMode.CAPTURE.value)))
                config = OutputConfig(
                    mode=mode,
                    file=None if item.get('file') is None else str(item['file']),
                    append=bool(item.get('append', True)),
                    max_bytes=int(item.get('max_bytes', 50 * 1024 * 1024)),
                    backups=int(item.get('backups', 10)),
                    back_buffer_bytes=int(item.get('back_buffer_bytes', 1024 * 1024)),
                    emit_events=bool(item.get('emit_events', False)),
                    syslog=bool(item.get('syslog', False)),
                    strip_ansi=None if item.get('strip_ansi') is None else bool(item['strip_ansi']),
                )
                retired = bool(item.get('retired', False))
                end_offset = max(0, int(item.get('end_offset', 0)))
                s_off = max(0, int(item.get('sidecar_offset', 0)))
                s_len = max(0, int(item.get('sidecar_length', 0)))
            except (KeyError, TypeError, ValueError):
                continue

            ring = ByteRingBuffer(config.back_buffer_bytes)
            if sidecar_bytes and s_off + s_len <= len(sidecar_bytes) and s_len <= config.back_buffer_bytes:
                chunk = sidecar_bytes[s_off:s_off + s_len]
                if end_offset >= len(chunk):
                    ring.rehydrate(chunk, end_offset)
            elif end_offset > 0:
                ring.rehydrate(b'', end_offset)

            key = (run_id, stream)
            if key in self._channels:
                continue
            self._channels[key] = LogChannel(
                run_id=run_id,
                instance_id=instance_id,
                stream=stream,
                config=config,
                ring=ring,
                sinks=[] if retired else self._make_sinks(run_id, instance_id, stream, config, reopen=True),
                retired=retired,
                created_at=now,
                last_activity_at=now if end_offset > 0 else None,
            )

    def read(
            self,
            run_id: RunId,
            stream: LogStream,
            offset: int,
            max_bytes: ta.Optional[int] = None,
    ) -> LogRead:
        return self._channels[(run_id, stream)].ring.read(offset, max_bytes)

    def last_activity_at(
            self,
            run_id: RunId,
            stream: LogStream,
    ) -> ta.Optional[float]:
        channel = self._channels.get((run_id, stream))
        if channel is None:
            return None
        return channel.last_activity_at if channel.last_activity_at is not None else channel.created_at

    def update_process(self, effect: ApplyLiveConfigEffect) -> None:
        for stream, output_config in (
                (LogStream.STDOUT, effect.spec.unit.stdio.stdout),
                (LogStream.STDERR, effect.spec.unit.stdio.stderr),
        ):
            channel = self._channels.get((effect.run_id, stream))
            if channel is None or channel.config == output_config:
                continue
            old_config = channel.config
            channel.ring.resize(output_config.back_buffer_bytes)
            for sink in channel.sinks:
                sink.close()
            # Keep appending when reloading settings on the same output file so append=False does not truncate a
            # running process's live log file on reload.
            same_file = (
                old_config.mode is OutputMode.FILE and
                output_config.mode is OutputMode.FILE and
                old_config.file == output_config.file
            )
            channel.sinks = self._make_sinks(
                effect.run_id,
                effect.instance_id,
                stream,
                output_config,
                reopen=same_file,
            )
            channel.config = output_config

    def retire_process(self, run_id: RunId) -> None:
        for (channel_run_id, _), channel in self._channels.items():
            if channel_run_id == run_id:
                channel.retired = True
        self._settle(run_id)

    def close(self) -> None:
        self._subscriptions.clear()
        for channel in self._channels.values():
            for sink in channel.sinks:
                sink.close()
            channel.sinks.clear()
