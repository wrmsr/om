import asyncio
import typing as ta

from omcore import marshal as msh
from omcore.formats.json import all as json
from omcore.http import asgi

from ..hub.eventlog import MuxEventLog
from ..types.events import MuxEventEnvelope
from ..types.events import ShutdownMuxEvent


##


SSE_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b'content-type', b'text/event-stream; charset=utf-8'),
    (b'cache-control', b'no-cache'),
    (b'x-accel-buffering', b'no'),
)


def encode_sse_envelope(env: MuxEventEnvelope) -> bytes:
    payload = json.dumps_compact(msh.marshal(env, MuxEventEnvelope))
    return f'id: {env.seq}\nevent: mux\ndata: {payload}\n\n'.encode()


def encode_sse_comment(text: str = 'keepalive') -> bytes:
    return f': {text}\n\n'.encode()


class MuxSseStreamer:
    def __init__(
            self,
            event_log: MuxEventLog,
            *,
            keepalive_s: float = 15.,
    ) -> None:
        super().__init__()

        self._event_log = event_log
        self._keepalive_s = keepalive_s

    async def stream(
            self,
            send: asgi.Send,
            *,
            after: int = 0,
            session_id: str | None = None,
    ) -> None:
        await send({
            'type': 'http.response.start',
            'status': 200,
            'headers': list(SSE_HEADERS),
        })

        cursor = max(0, after)
        # Flush initial comment so browsers resolve fetch() headers immediately even when idle.
        await send({
            'type': 'http.response.body',
            'body': encode_sse_comment('connected'),
            'more_body': True,
        })

        try:
            while True:
                entries = self._event_log.since(cursor, session_id=session_id)
                if entries:
                    chunks: list[bytes] = []
                    stopped = False
                    for env in entries:
                        cursor = env.seq
                        chunks.append(encode_sse_envelope(env))
                        if isinstance(env.event, ShutdownMuxEvent):
                            stopped = True
                    await send({
                        'type': 'http.response.body',
                        'body': b''.join(chunks),
                        'more_body': not stopped,
                    })
                    if stopped:
                        return
                    continue

                waiter = self._event_log.changed()
                done, _ = await asyncio.wait([waiter], timeout=self._keepalive_s)
                if not done:
                    await send({
                        'type': 'http.response.body',
                        'body': encode_sse_comment('keepalive'),
                        'more_body': True,
                    })
        except (ConnectionError, asyncio.CancelledError):
            return


def parse_after_param(raw: ta.Sequence[str] | None) -> int:
    if not raw:
        return 0
    try:
        return max(0, int(raw[0]))
    except ValueError:
        return 0
