# @om-lite
# ruff: noqa: UP006 UP007 UP045
import fcntl
import hashlib
import json
import os
import os.path
import signal
import stat
import typing as ta

from ..handoff.spi import HANDOFF_PROTOCOL_VERSION
from ..handoff.spi import HandoffEnvelope
from ..handoff.spi import HandoffFdRecord
from ..handoff.spi import HandoffSection
from ..utils.io import atomic_write_text
from .models import SelfUpdateError
from .models import SelfUpdateProbeResult


##


_SELF_UPDATE_MAX_DOCUMENT_BYTES = 64 * 1024 * 1024


def self_update_resume_argv(manifest_path: str) -> ta.Tuple[str, ...]:
    return ('_self-update-resume', '--manifest', manifest_path)


def self_update_source_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as source_file:
        while True:
            chunk = source_file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


# TODO: This is a format check and must not be mistaken for a trust check. Anything carrying these two markers is
#   accepted as a candidate, and an accepted candidate is exec'd as the manager. That is tolerable only on the terms
#   the control socket is currently deployed under: it is to be treated like the Docker daemon socket, where whoever
#   can reach it can already run code as the manager. Before that access is ever widened this needs a real mechanism -
#   a pinned digest or signature, or an allow-listed directory with ownership and mode checks.
def self_update_is_amalgamated_source(path: str) -> bool:
    try:
        with open(path, 'rb') as source_file:
            header = source_file.read(4096)
    except OSError:
        return False
    return b'# @om-generated' in header and b'# @om-amalg-output ' in header


def read_handoff_json(path: str) -> ta.Any:
    with open(path, 'rb') as handle:
        raw = handle.read(_SELF_UPDATE_MAX_DOCUMENT_BYTES + 1)
    if len(raw) > _SELF_UPDATE_MAX_DOCUMENT_BYTES:
        raise SelfUpdateError('handoff document exceeds maximum size')
    try:
        return json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SelfUpdateError(f'invalid handoff JSON: {exc}') from exc


def write_handoff_json(path: str, value: ta.Any) -> None:
    text = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(',', ':'),
        allow_nan=False,
    )
    atomic_write_text(path, text, mode=0o600, make_dirs=False, fsync_dir=True)


def stamp_fd_records(records: ta.Sequence[HandoffFdRecord]) -> ta.Tuple[HandoffFdRecord, ...]:
    seen_fds: ta.Set[int] = set()
    seen_keys: ta.Set[str] = set()
    stamped: ta.List[HandoffFdRecord] = []
    for record in records:
        if record.fd < 3:
            raise SelfUpdateError(f'cannot hand off reserved descriptor {record.fd}')
        if record.fd in seen_fds:
            raise SelfUpdateError(f'handoff descriptor is listed more than once: {record.fd}')
        if record.key in seen_keys:
            raise SelfUpdateError(f'handoff descriptor key is listed more than once: {record.key!r}')
        seen_fds.add(record.fd)
        seen_keys.add(record.key)
        try:
            fd_stat = os.fstat(record.fd)
        except OSError as exc:
            raise SelfUpdateError(f'handoff descriptor is not open: {record.key!r} (fd {record.fd})') from exc
        meta = dict(record.meta)
        meta['_dev'] = fd_stat.st_dev
        meta['_ino'] = fd_stat.st_ino
        meta['_fmt'] = stat.S_IFMT(fd_stat.st_mode)
        stamped.append(HandoffFdRecord(
            key=record.key,
            fd=record.fd,
            kind=record.kind,
            meta=meta,
        ))
    return tuple(stamped)


def validate_live_fds(records: ta.Sequence[HandoffFdRecord]) -> None:
    seen_fds: ta.Set[int] = set()
    seen_keys: ta.Set[str] = set()
    for record in records:
        if record.fd < 3:
            raise SelfUpdateError(f'handoff contains reserved descriptor {record.fd}')
        if record.fd in seen_fds:
            raise SelfUpdateError(f'handoff descriptor is listed more than once: {record.fd}')
        if record.key in seen_keys:
            raise SelfUpdateError(f'handoff descriptor key is listed more than once: {record.key!r}')
        seen_fds.add(record.fd)
        seen_keys.add(record.key)
        try:
            fd_stat = os.fstat(record.fd)
        except OSError as exc:
            raise SelfUpdateError(f'handoff descriptor is not open: {record.key!r} (fd {record.fd})') from exc
        expected_dev = record.meta.get('_dev')
        expected_ino = record.meta.get('_ino')
        expected_fmt = record.meta.get('_fmt')
        if (
                (expected_dev is not None and fd_stat.st_dev != expected_dev) or
                (expected_ino is not None and fd_stat.st_ino != expected_ino) or
                (expected_fmt is not None and stat.S_IFMT(fd_stat.st_mode) != expected_fmt)
        ):
            raise SelfUpdateError(f'handoff descriptor identity changed: {record.key!r} (fd {record.fd})')


def clear_fds_cloexec(records: ta.Sequence[HandoffFdRecord]) -> ta.Dict[int, int]:
    saved: ta.Dict[int, int] = {}
    for record in records:
        flags = fcntl.fcntl(record.fd, fcntl.F_GETFD)
        saved[record.fd] = flags
        fcntl.fcntl(record.fd, fcntl.F_SETFD, flags & ~fcntl.FD_CLOEXEC)
    return saved


def restore_saved_fd_flags(saved: ta.Mapping[int, int]) -> None:
    for fd, flags in saved.items():
        try:
            fcntl.fcntl(fd, fcntl.F_SETFD, flags)
        except OSError:
            pass


def restore_fds_cloexec(records: ta.Sequence[HandoffFdRecord]) -> None:
    for record in records:
        flags = fcntl.fcntl(record.fd, fcntl.F_GETFD)
        fcntl.fcntl(record.fd, fcntl.F_SETFD, flags | fcntl.FD_CLOEXEC)


def block_all_signals() -> ta.AbstractSet[int]:
    """
    Held from just before exec until the image on the other side has its handlers installed. A signal mask survives
    exec but handlers do not, so a signal arriving in between would otherwise meet its default disposition and kill
    the manager while it is the only thing that knows its children.
    """

    return signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals())


def unblock_all_signals() -> None:
    signal.pthread_sigmask(signal.SIG_SETMASK, ())


def envelope_to_obj(envelope: HandoffEnvelope) -> ta.Dict[str, ta.Any]:
    return {
        'protocol_version': envelope.protocol_version,
        'handoff_id': envelope.handoff_id,
        'operation_id': envelope.operation_id,
        'manager_pid': envelope.manager_pid,
        'created_at': envelope.created_at,
        'mode': envelope.mode,
        'startup_collection': envelope.startup_collection,
        'source_image': envelope.source_image,
        'source_digest': envelope.source_digest,
        'target_image': envelope.target_image,
        'target_digest': envelope.target_digest,
        'workspace_dir': envelope.workspace_dir,
        'probe': envelope.probe,
        'resume_argv': list(envelope.resume_argv),
        'fds': [
            {
                'key': record.key,
                'fd': record.fd,
                'kind': record.kind,
                'meta': dict(record.meta),
            }
            for record in envelope.fds
        ],
        'sections': {
            name: {
                'v': section.version,
                'critical': section.critical,
                'data': dict(section.data),
            }
            for name, section in sorted(envelope.sections.items())
        },
    }


def _envelope_require_str(obj: ta.Mapping[str, ta.Any], key: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str):
        raise SelfUpdateError(f'handoff field {key!r} must be a string')
    return val


def _envelope_require_int(obj: ta.Mapping[str, ta.Any], key: str) -> int:
    val = obj.get(key)
    if not isinstance(val, int) or isinstance(val, bool):
        raise SelfUpdateError(f'handoff field {key!r} must be an integer')
    return val


def envelope_from_obj(raw: ta.Any) -> HandoffEnvelope:
    """
    Forward-tolerant decoder for HandoffEnvelope.

    Strictly checks protocol_version and required structural fields, while silently ignoring unknown extra keys at the
    envelope, FD record, or section wrapper levels so minor schema additions remain compatible across N -> N+1 upgrades
    and rollbacks.
    """

    if not isinstance(raw, dict):
        raise SelfUpdateError('handoff envelope must be a JSON object')
    version = _envelope_require_int(raw, 'protocol_version')
    if version != HANDOFF_PROTOCOL_VERSION:
        raise SelfUpdateError(
            f'unsupported handoff protocol version: {version} (expected {HANDOFF_PROTOCOL_VERSION})',
        )
    mode = _envelope_require_str(raw, 'mode')
    if mode not in {'serve', 'run'}:
        raise SelfUpdateError(f'invalid handoff mode: {mode!r}')
    startup_collection = raw.get('startup_collection')
    if startup_collection is not None and not isinstance(startup_collection, str):
        raise SelfUpdateError('handoff startup_collection must be a string or null')
    if (mode == 'run') != (startup_collection is not None):
        raise SelfUpdateError('handoff mode and startup_collection do not match')

    raw_fds = raw.get('fds')
    if not isinstance(raw_fds, list):
        raise SelfUpdateError('handoff fds must be a list')
    fds: ta.List[HandoffFdRecord] = []
    for item in raw_fds:
        if not isinstance(item, dict):
            raise SelfUpdateError('handoff fd record must be an object')
        meta = item.get('meta')
        if meta is None:
            meta = {}
        elif not isinstance(meta, dict):
            raise SelfUpdateError('handoff fd meta must be an object')
        fds.append(HandoffFdRecord(
            key=_envelope_require_str(item, 'key'),
            fd=_envelope_require_int(item, 'fd'),
            kind=_envelope_require_str(item, 'kind'),
            meta=dict(meta),
        ))

    raw_sections = raw.get('sections')
    if not isinstance(raw_sections, dict):
        raise SelfUpdateError('handoff sections must be an object')
    sections: ta.Dict[str, HandoffSection] = {}
    for name, raw_sec in raw_sections.items():
        if not isinstance(name, str) or not isinstance(raw_sec, dict):
            raise SelfUpdateError(f'invalid handoff section: {name!r}')
        sec_version = _envelope_require_int(raw_sec, 'v')
        sec_critical = raw_sec.get('critical', True)
        if not isinstance(sec_critical, bool):
            raise SelfUpdateError(f'handoff section {name!r} critical flag must be a boolean')
        sec_data = raw_sec.get('data')
        if not isinstance(sec_data, dict):
            raise SelfUpdateError(f'handoff section {name!r} data must be an object')
        sections[name] = HandoffSection(
            name=name,
            version=sec_version,
            critical=sec_critical,
            data=dict(sec_data),
        )

    raw_resume_argv = raw.get('resume_argv', ())
    if not isinstance(raw_resume_argv, (list, tuple)) or not all(isinstance(arg, str) for arg in raw_resume_argv):
        raise SelfUpdateError('handoff resume_argv must be a list of strings')

    raw_created_at = raw.get('created_at', 0.)
    if not isinstance(raw_created_at, (int, float)) or isinstance(raw_created_at, bool):
        raise SelfUpdateError('handoff created_at must be a number')

    raw_probe = raw.get('probe', False)
    if not isinstance(raw_probe, bool):
        raise SelfUpdateError('handoff probe must be a boolean')

    return HandoffEnvelope(
        protocol_version=version,
        handoff_id=_envelope_require_str(raw, 'handoff_id'),
        operation_id=_envelope_require_str(raw, 'operation_id'),
        manager_pid=_envelope_require_int(raw, 'manager_pid'),
        created_at=float(raw_created_at),
        mode=mode,
        startup_collection=startup_collection,
        source_image=_envelope_require_str(raw, 'source_image'),
        source_digest=_envelope_require_str(raw, 'source_digest'),
        target_image=_envelope_require_str(raw, 'target_image'),
        target_digest=_envelope_require_str(raw, 'target_digest'),
        workspace_dir=_envelope_require_str(raw, 'workspace_dir'),
        probe=raw_probe,
        resume_argv=tuple(raw_resume_argv),
        fds=tuple(fds),
        sections=sections,
    )


def probe_result_to_obj(result: SelfUpdateProbeResult) -> ta.Dict[str, ta.Any]:
    return {
        'protocol_version': result.protocol_version,
        'accepted': result.accepted,
        'target_digest': result.target_digest,
        'message': result.message,
    }


def probe_result_from_obj(raw: ta.Any) -> SelfUpdateProbeResult:
    if not isinstance(raw, dict):
        raise SelfUpdateError('probe result must be a JSON object')
    version = _envelope_require_int(raw, 'protocol_version')
    if version != HANDOFF_PROTOCOL_VERSION:
        raise SelfUpdateError(f'unsupported probe result protocol version: {version}')
    accepted = raw.get('accepted')
    if not isinstance(accepted, bool):
        raise SelfUpdateError('probe result accepted must be a boolean')
    message = raw.get('message')
    if message is not None and not isinstance(message, str):
        raise SelfUpdateError('probe result message must be a string or null')
    return SelfUpdateProbeResult(
        protocol_version=version,
        accepted=accepted,
        target_digest=_envelope_require_str(raw, 'target_digest'),
        message=message,
    )


def load_handoff_envelope(manifest_path: str) -> HandoffEnvelope:
    return envelope_from_obj(read_handoff_json(manifest_path))


def write_handoff_envelope(manifest_path: str, envelope: HandoffEnvelope) -> None:
    write_handoff_json(manifest_path, envelope_to_obj(envelope))


def cleanup_handoff_workspace(workspace_dir: str) -> None:
    if not workspace_dir or not os.path.isdir(workspace_dir):
        return
    try:
        names = os.listdir(workspace_dir)
    except OSError:
        return
    for name in names:
        path = os.path.join(workspace_dir, name)
        try:
            if os.path.isfile(path) or os.path.islink(path):
                os.unlink(path)
        except OSError:
            pass
    try:
        os.rmdir(workspace_dir)
    except OSError:
        pass
