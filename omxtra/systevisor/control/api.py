# ruff: noqa: UP006 UP007 UP045
import abc
import base64
import dataclasses as dc
import typing as ta
import urllib.parse

from omcore.lite.abstract import Abstract
from omcore.logs.modules import get_module_logger

from ..resources.runtime import ResourceObserver
from ..runtime.events import BusEvent
from ..runtime.events import EventBus
from ..runtime.events import EventSubscription
from ..runtime.logs import LogChunkEvent
from ..runtime.logs import LogManager
from ..runtime.logs import LogStream
from ..runtime.logs import LogSubscription
from ..scheduling.runtime import Scheduler
from ..selfupdate.manager import SelfUpdateManager
from ..utils.identities import RunId
from .configs import ConfigController
from .jsoncodec import JsonCodec
from .operations import OperationStatus
from .service import ControlService


##


_API_LOG = get_module_logger(globals())


@dc.dataclass(frozen=True)
class ApiRequest:
    method: str
    target: str
    headers: ta.Mapping[str, str] = dc.field(default_factory=dict)
    body: bytes = b''


@dc.dataclass(frozen=True)
class ApiResponse:
    status: int
    body: bytes
    content_type: str = 'application/json; charset=utf-8'
    headers: ta.Mapping[str, str] = dc.field(default_factory=dict)


class ApiStreamSubscription(Abstract):
    @abc.abstractmethod
    def close(self) -> None:
        raise NotImplementedError


class ApiStream(Abstract):
    content_type: str = 'application/x-ndjson; charset=utf-8'

    @abc.abstractmethod
    def initial(self) -> ta.Sequence[bytes]:
        raise NotImplementedError

    @abc.abstractmethod
    def subscribe(self, callback: ta.Callable[[bytes], None]) -> ApiStreamSubscription:
        raise NotImplementedError

    @abc.abstractmethod
    def gap(self, dropped_items: int, dropped_bytes: int) -> bytes:
        raise NotImplementedError


@dc.dataclass(frozen=True)
class ApiStreamResponse:
    status: int
    stream: ApiStream
    headers: ta.Mapping[str, str] = dc.field(default_factory=dict)


ApiResult = ta.Union[ApiResponse, ApiStreamResponse]  # om-amalg-typing-no-move


class ApiError(Exception):
    def __init__(self, status: int, error_type: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.error_type = error_type
        self.message = message


class EventApiStreamSubscription(ApiStreamSubscription):
    def __init__(self, subscription: EventSubscription) -> None:
        super().__init__()

        self._subscription = subscription

    def close(self) -> None:
        self._subscription.close()


class EventApiStream(ApiStream):
    def __init__(
            self,
            event_bus: EventBus,
            json_codec: JsonCodec,
            after_sequence: int,
            topics: ta.AbstractSet[str],
    ) -> None:
        super().__init__()

        self._event_bus = event_bus
        self._json_codec = json_codec
        self._after_sequence = after_sequence
        self._topics = frozenset(topics)

    def _matches(self, event: BusEvent) -> bool:
        return not self._topics or event.topic in self._topics

    def _encode(self, event: BusEvent) -> bytes:
        return self._json_codec.dump_line(event)

    def initial(self) -> ta.Sequence[bytes]:
        return tuple(
            self._encode(event)
            for event in self._event_bus.journal(self._after_sequence)
            if self._matches(event)
        )

    def subscribe(self, callback: ta.Callable[[bytes], None]) -> ApiStreamSubscription:
        def on_event(event: BusEvent) -> None:
            if event.sequence > self._after_sequence and self._matches(event):
                callback(self._encode(event))

        return EventApiStreamSubscription(self._event_bus.subscribe_callback(on_event))

    def gap(self, dropped_items: int, dropped_bytes: int) -> bytes:
        return self._json_codec.dump_line({
            'type': 'stream_gap',
            'dropped_items': dropped_items,
            'dropped_bytes': dropped_bytes,
        })


class LogApiStreamSubscription(ApiStreamSubscription):
    def __init__(self, subscription: LogSubscription) -> None:
        super().__init__()

        self._subscription = subscription

    def close(self) -> None:
        self._subscription.close()


class LogApiStream(ApiStream):
    def __init__(
            self,
            log_manager: LogManager,
            json_codec: JsonCodec,
            run_id: RunId,
            stream: LogStream,
            offset: int,
            max_bytes: ta.Optional[int],
    ) -> None:
        super().__init__()

        self._log_manager = log_manager
        self._json_codec = json_codec
        self._run_id = run_id
        self._stream = stream
        self._offset = offset
        self._max_bytes = max_bytes

    def _encode_chunk(
            self,
            start_offset: int,
            end_offset: int,
            data: bytes,
            *,
            gap_bytes: int = 0,
    ) -> bytes:
        return self._json_codec.dump_line({
            'type': 'log',
            'run_id': self._run_id,
            'stream': self._stream.value,
            'start_offset': start_offset,
            'end_offset': end_offset,
            'gap_bytes': gap_bytes,
            'data_base64': base64.b64encode(data).decode('ascii'),
        })

    def initial(self) -> ta.Sequence[bytes]:
        read = self._log_manager.read(self._run_id, self._stream, self._offset, self._max_bytes)
        if not read.data and not read.gap_bytes:
            return ()
        return (self._encode_chunk(
            read.start_offset,
            read.end_offset,
            read.data,
            gap_bytes=read.gap_bytes,
        ),)

    def subscribe(self, callback: ta.Callable[[bytes], None]) -> ApiStreamSubscription:
        def on_chunk(chunk: LogChunkEvent) -> None:
            callback(self._encode_chunk(chunk.start_offset, chunk.end_offset, chunk.data))

        return LogApiStreamSubscription(self._log_manager.subscribe(
            on_chunk,
            run_id=self._run_id,
            stream=self._stream,
        ))

    def gap(self, dropped_items: int, dropped_bytes: int) -> bytes:
        return self._json_codec.dump_line({
            'type': 'stream_gap',
            'run_id': self._run_id,
            'stream': self._stream.value,
            'dropped_items': dropped_items,
            'dropped_bytes': dropped_bytes,
        })


class ApiApplication:
    def __init__(
            self,
            control: ControlService,
            config_controller: ConfigController,
            event_bus: EventBus,
            log_manager: LogManager,
            json_codec: JsonCodec,
            scheduler: Scheduler,
            resource_observer: ResourceObserver,
            self_update_manager: SelfUpdateManager,
    ) -> None:
        super().__init__()

        self._control = control
        self._config_controller = config_controller
        self._event_bus = event_bus
        self._log_manager = log_manager
        self._json_codec = json_codec
        self._scheduler = scheduler
        self._resource_observer = resource_observer
        self._self_update_manager = self_update_manager

    def _json_response(self, value: ta.Any, status: int = 200) -> ApiResponse:
        return ApiResponse(status=status, body=self._json_codec.dumps(value))

    def _error_response(self, error: ApiError) -> ApiResponse:
        return self._json_response({
            'status': error.status,
            'error': {
                'type': error.error_type,
                'message': error.message,
            },
        }, error.status)

    @staticmethod
    def _query_int(
            query: ta.Mapping[str, ta.Sequence[str]],
            name: str,
            default: ta.Optional[int] = None,
    ) -> ta.Optional[int]:
        values = query.get(name)
        if not values:
            return default
        try:
            value = int(values[-1])
        except ValueError as exc:
            raise ApiError(400, 'invalid_parameter', f'{name} must be an integer') from exc
        if value < 0:
            raise ApiError(400, 'invalid_parameter', f'{name} must be non-negative')
        return value

    @staticmethod
    def _query_bool(
            query: ta.Mapping[str, ta.Sequence[str]],
            name: str,
            default: bool = False,
    ) -> bool:
        values = query.get(name)
        if not values:
            return default
        value = values[-1].lower()
        if value in ('1', 'true', 'yes'):
            return True
        if value in ('0', 'false', 'no'):
            return False
        raise ApiError(400, 'invalid_parameter', f'{name} must be a boolean')

    def _handle_events(
            self,
            query: ta.Mapping[str, ta.Sequence[str]],
    ) -> ApiResult:
        after_sequence = ta.cast(int, self._query_int(query, 'after', 0))
        topics = frozenset(query.get('topic', ()))
        stream = EventApiStream(self._event_bus, self._json_codec, after_sequence, topics)
        if self._query_bool(query, 'follow'):
            return ApiStreamResponse(status=200, stream=stream)
        return ApiResponse(
            status=200,
            body=b''.join(stream.initial()),
            content_type=stream.content_type,
        )

    def _handle_logs(
            self,
            segments: ta.Sequence[str],
            query: ta.Mapping[str, ta.Sequence[str]],
    ) -> ApiResult:
        if len(segments) != 4:
            raise ApiError(404, 'not_found', 'log channel not found')
        try:
            run_id = RunId(int(segments[2]))
        except ValueError as exc:
            raise ApiError(400, 'invalid_run_id', 'run id must be an integer') from exc
        try:
            stream_name = LogStream(segments[3])
        except ValueError as exc:
            raise ApiError(400, 'invalid_log_stream', 'log stream must be stdout or stderr') from exc
        offset = ta.cast(int, self._query_int(query, 'offset', 0))
        limit = self._query_int(query, 'limit', 64 * 1024)
        if limit is not None and limit > 8 * 1024 * 1024:
            raise ApiError(400, 'invalid_parameter', 'limit may not exceed 8388608')
        log_stream = LogApiStream(
            self._log_manager,
            self._json_codec,
            run_id,
            stream_name,
            offset,
            limit,
        )
        try:
            initial = log_stream.initial()
        except KeyError as exc:
            raise ApiError(404, 'log_not_found', 'log channel not found') from exc
        if self._query_bool(query, 'follow'):
            return ApiStreamResponse(status=200, stream=log_stream)
        return ApiResponse(
            status=200,
            body=b''.join(initial),
            content_type=log_stream.content_type,
        )

    def _dispatch(
            self,
            request: ApiRequest,
            body: ta.Mapping[str, ta.Any],
    ) -> ApiResult:
        parsed = urllib.parse.urlsplit(request.target)
        segments = tuple(urllib.parse.unquote(part) for part in parsed.path.split('/') if part)
        query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        method = request.method.upper()

        if method == 'GET' and not segments:
            state = self._control.coordinator.engine.state
            return self._json_response({
                'name': 'systevisor',
                'api_version': 1,
                'config_generation': state.config_generation,
                'shutting_down': state.shutting_down,
            })
        if method == 'GET' and segments == ('v1', 'state'):
            return self._json_response(self._control.coordinator.engine.state)
        if method == 'GET' and segments == ('v1', 'units'):
            state = self._control.coordinator.engine.state
            return self._json_response({'instances': tuple(state.instances.values())})
        if method == 'GET' and segments == ('v1', 'collections'):
            state = self._control.coordinator.engine.state
            return self._json_response({'collections': tuple(state.collections.values())})
        if method == 'GET' and segments == ('v1', 'schedules'):
            return self._json_response({'schedules': tuple(self._scheduler.states.values())})
        if method == 'GET' and segments == ('v1', 'self-update'):
            return self._json_response(self._self_update_manager.state)
        if method == 'GET' and segments == ('v1', 'resources'):
            return self._json_response({
                'runs': tuple(self._resource_observer.states.values()),
                'cgroups': tuple(self._resource_observer.cgroup_states.values()),
                'inherited_sockets': tuple(self._resource_observer.inherited_sockets.values()),
            })
        if method == 'GET' and len(segments) == 3 and segments[:2] == ('v1', 'resources'):
            try:
                run_id = RunId(int(segments[2]))
            except ValueError as exc:
                raise ApiError(400, 'invalid_run_id', 'run id must be an integer') from exc
            resource_state = self._resource_observer.states.get(run_id)
            cgroup = self._resource_observer.cgroup_states.get(run_id)
            if resource_state is None and cgroup is None:
                raise ApiError(404, 'resource_run_not_found', 'resource run not found')
            return self._json_response({'run': resource_state, 'cgroup': cgroup})
        if method == 'GET' and segments == ('v1', 'operations'):
            operations = self._control.operations.list()
            requested_statuses = frozenset(query.get('status', ()))
            if requested_statuses:
                operations = tuple(op for op in operations if op.status.value in requested_statuses)
            return self._json_response({'operations': operations})
        if method == 'GET' and len(segments) == 3 and segments[:2] == ('v1', 'operations'):
            operation = self._control.operations.get(segments[2])
            if operation is None:
                raise ApiError(404, 'operation_not_found', 'operation not found')
            return self._json_response(operation)
        if method == 'GET' and segments == ('v1', 'config'):
            snapshot = self._config_controller.active_snapshot
            return self._json_response({
                'active': snapshot,
                'last_attempt': self._config_controller.last_attempt,
                'paths': self._config_controller.paths,
                'recursive': self._config_controller.recursive,
            })
        if method == 'GET' and segments == ('v1', 'events'):
            return self._handle_events(query)
        if method == 'GET' and segments == ('v1', 'logs'):
            return self._json_response({'channels': self._log_manager.channels()})
        if method == 'GET' and len(segments) >= 2 and segments[:2] == ('v1', 'logs'):
            return self._handle_logs(segments, query)

        operation = None
        if method == 'POST' and segments == ('v1', 'config', '_check'):
            operation = self._control.check_config()
        elif method == 'POST' and segments == ('v1', 'config', '_reload'):
            operation = self._control.reload_config()
        elif method == 'POST' and segments == ('v1', '_shutdown'):
            operation = self._control.shutdown()
        elif method == 'POST' and segments == ('v1', '_self_update'):
            source = body.get('source')
            if not isinstance(source, str) or not source:
                raise ApiError(400, 'invalid_body', 'self-update requires a non-empty source path')
            operation_id = self._self_update_manager.request(source)
            operation = self._control.operations.get(operation_id)
            if operation is None:
                raise ApiError(500, 'internal_error', 'self-update operation was not recorded')
        elif method == 'POST' and len(segments) == 4 and segments[:2] == ('v1', 'units'):
            if segments[3] not in ('_start', '_stop'):
                raise ApiError(404, 'not_found', 'route not found')
            operation = self._control.set_unit(segments[2], segments[3] == '_start')
        elif method == 'POST' and len(segments) == 4 and segments[:2] == ('v1', 'collections'):
            if segments[3] not in ('_start', '_stop'):
                raise ApiError(404, 'not_found', 'route not found')
            operation = self._control.set_collection(segments[2], segments[3] == '_start')
        elif method == 'POST' and len(segments) == 4 and segments[:2] == ('v1', 'instances'):
            if segments[3] == '_restart':
                operation = self._control.restart_instance(segments[2])
            elif segments[3] in ('_start', '_stop'):
                operation = self._control.set_instance(segments[2], segments[3] == '_start')
            else:
                raise ApiError(404, 'not_found', 'route not found')
        if operation is not None:
            status = 202 if operation.status is OperationStatus.PENDING else 200
            return self._json_response({'operation': operation}, status)

        if method not in ('GET', 'POST'):
            raise ApiError(405, 'method_not_allowed', 'method not allowed')
        raise ApiError(404, 'not_found', 'route not found')

    def handle(self, request: ApiRequest) -> ApiResult:
        try:
            body: ta.Mapping[str, ta.Any] = {}
            if request.body:
                raw_body = self._json_codec.loads(request.body)
                if raw_body is not None and not isinstance(raw_body, dict):
                    raise ApiError(400, 'invalid_body', 'request JSON body must be an object')
                if raw_body is not None:
                    body = raw_body
            return self._dispatch(request, body)
        except ApiError as error:
            return self._error_response(error)
        except (UnicodeDecodeError, ValueError) as exc:
            return self._error_response(ApiError(400, 'invalid_request', str(exc)))
        except Exception:  # noqa: BLE001
            _API_LOG.exception('Unhandled Systevisor API request failure for %s', request.target)
            return self._error_response(ApiError(
                500,
                'internal_error',
                'internal server error',
            ))
