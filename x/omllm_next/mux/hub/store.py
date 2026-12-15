import abc
import os
import os.path
import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore import marshal as msh
from omcore.formats.json import all as json

from ..types.events import MuxEventEnvelope
from ..types.specs import SessionSpec


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class StoredSessionRecord(lang.Final):
    session_id: str
    spec: SessionSpec
    created_at: float
    removed: bool = False


class MuxStore(lang.Abstract):
    """Durable store for multiplexer session definitions and append-only event logs."""

    @abc.abstractmethod
    def save_session(self, record: StoredSessionRecord) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def mark_removed(self, session_id: str) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def list_sessions(self) -> ta.Sequence[StoredSessionRecord]:
        raise NotImplementedError

    @abc.abstractmethod
    def append_event(self, envelope: MuxEventEnvelope) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def load_events(self, session_id: str | None = None) -> ta.Sequence[MuxEventEnvelope]:
        raise NotImplementedError


class InMemoryMuxStore(MuxStore):
    def __init__(self) -> None:
        super().__init__()

        self._sessions: dict[str, StoredSessionRecord] = {}
        self._events: list[MuxEventEnvelope] = []

    def save_session(self, record: StoredSessionRecord) -> None:
        self._sessions[record.session_id] = record

    def mark_removed(self, session_id: str) -> None:
        if (rec := self._sessions.get(session_id)) is not None:
            self._sessions[session_id] = dc.replace(rec, removed=True)

    def list_sessions(self) -> ta.Sequence[StoredSessionRecord]:
        return [r for r in self._sessions.values() if not r.removed]

    def append_event(self, envelope: MuxEventEnvelope) -> None:
        self._events.append(envelope)

    def load_events(self, session_id: str | None = None) -> ta.Sequence[MuxEventEnvelope]:
        if session_id is None:
            return list(self._events)
        return [e for e in self._events if e.session_id == session_id]


class FsMuxStore(MuxStore):
    """
    Append-only JSONL filesystem store under `root_dir`:
      - `sessions.jsonl`: append-only session creation/removal records
      - `events.jsonl`: append-only marshaled `MuxEventEnvelope` stream
    """

    def __init__(self, root_dir: str) -> None:
        super().__init__()

        self._root_dir = root_dir
        self._sessions_path = os.path.join(root_dir, 'sessions.jsonl')
        self._events_path = os.path.join(root_dir, 'events.jsonl')
        os.makedirs(root_dir, exist_ok=True)

    @property
    def root_dir(self) -> str:
        return self._root_dir

    def _append_line(self, path: str, payload: ta.Any) -> None:
        line = json.dumps_compact(payload) + '\n'
        with open(path, 'a', encoding='utf-8') as f:
            f.write(line)

    def save_session(self, record: StoredSessionRecord) -> None:
        self._append_line(self._sessions_path, msh.marshal(record, StoredSessionRecord))

    def mark_removed(self, session_id: str) -> None:
        existing = {r.session_id: r for r in self._read_all_sessions()}
        if (rec := existing.get(session_id)) is not None:
            self._append_line(
                self._sessions_path,
                msh.marshal(dc.replace(rec, removed=True), StoredSessionRecord),
            )

    def _read_all_sessions(self) -> list[StoredSessionRecord]:
        if not os.path.exists(self._sessions_path):
            return []

        records: dict[str, StoredSessionRecord] = {}
        with open(self._sessions_path, encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                rec = msh.unmarshal(json.loads(s), StoredSessionRecord)
                records[rec.session_id] = rec
        return list(records.values())

    def list_sessions(self) -> ta.Sequence[StoredSessionRecord]:
        return [r for r in self._read_all_sessions() if not r.removed]

    def append_event(self, envelope: MuxEventEnvelope) -> None:
        # Skip noisy screen updates in durable disk log; transcript & state events are preserved.
        if envelope.event.__class__.__name__ == 'ScreenUpdatedMuxEvent':
            return
        self._append_line(self._events_path, msh.marshal(envelope, MuxEventEnvelope))

    def load_events(self, session_id: str | None = None) -> ta.Sequence[MuxEventEnvelope]:
        if not os.path.exists(self._events_path):
            return []

        out: list[MuxEventEnvelope] = []
        with open(self._events_path, encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                env = msh.unmarshal(json.loads(s), MuxEventEnvelope)
                if session_id is None or env.session_id == session_id:
                    out.append(env)
        return out
