# @om-lite
# ruff: noqa: UP006 UP007 UP045
import os
import os.path
import signal
import sys
import typing as ta

from omcore.logs.modules import get_module_logger

from ..handoff.spi import HandoffEnvelope
from ..handoff.spi import HandoffFdTable
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSectionError
from .envelope import block_all_signals
from .envelope import clear_fds_cloexec
from .envelope import restore_fds_cloexec
from .envelope import restore_saved_fd_flags
from .envelope import self_update_resume_argv
from .envelope import self_update_source_sha256
from .envelope import validate_live_fds
from .envelope import write_handoff_envelope
from .envelope import write_handoff_json
from .models import SelfUpdateError
from .models import SelfUpdateExecBackend
from .probe import ordered_handoff_participants


##


_SELF_UPDATE_RESTORE_LOG = get_module_logger(globals())


def exec_handoff(
        envelope: HandoffEnvelope,
        manifest_path: str,
        backend: SelfUpdateExecBackend,
) -> ta.NoReturn:
    if self_update_source_sha256(envelope.target_image) != envelope.target_digest:
        raise SelfUpdateError('candidate source changed before exec')
    validate_live_fds(envelope.fds)
    write_handoff_envelope(manifest_path, envelope)
    saved_fd_flags: ta.Dict[int, int] = {}
    saved_signal_mask: ta.Optional[ta.AbstractSet[int]] = None
    try:
        saved_fd_flags = clear_fds_cloexec(envelope.fds)
        saved_signal_mask = block_all_signals()
        backend.execve(
            sys.executable,
            (
                sys.executable,
                envelope.target_image,
                *self_update_resume_argv(manifest_path),
            ),
            os.environ,
        )
    except BaseException:
        if saved_signal_mask is not None:
            signal.pthread_sigmask(signal.SIG_SETMASK, saved_signal_mask)
        restore_saved_fd_flags(saved_fd_flags)
        raise


def verify_resume_envelope(
        envelope: HandoffEnvelope,
        current_source_path: str,
        *,
        rollback: bool = False,
) -> None:
    current_source = os.path.realpath(current_source_path)
    expected_source = envelope.source_image if rollback else envelope.target_image
    expected_digest = envelope.source_digest if rollback else envelope.target_digest
    if current_source != expected_source:
        raise SelfUpdateError(
            f'resume source path mismatch: {current_source!r} != {expected_source!r}',
        )
    if self_update_source_sha256(current_source) != expected_digest:
        raise SelfUpdateError('resume source digest mismatch')
    if envelope.manager_pid != os.getpid():
        raise SelfUpdateError(
            f'handoff belongs to manager pid {envelope.manager_pid}, not {os.getpid()}',
        )
    validate_live_fds(envelope.fds)


def resume_handoff(
        envelope: HandoffEnvelope,
        participants: ta.Iterable[HandoffParticipant],
        current_source_path: str,
        *,
        rollback: bool = False,
        completion_error: ta.Optional[str] = None,
) -> HandoffRestoreContext:
    """
    Rehydrates every registered HandoffParticipant in handoff_order from a verified HandoffEnvelope.

    Unknown critical sections abort resume (triggering rollback); unknown or damaged non-critical sections log a
    warning and are skipped so optional telemetry/buffers never jeopardize live supervised children.
    """

    verify_resume_envelope(envelope, current_source_path, rollback=rollback)
    ordered = ordered_handoff_participants(participants)
    by_name = {participant.handoff_section: participant for participant in ordered}

    for section_name, section in sorted(envelope.sections.items()):
        if section_name not in by_name:
            if section.critical:
                raise HandoffSectionError(f'unknown critical handoff section: {section_name!r}')
            _SELF_UPDATE_RESTORE_LOG.warning(
                'Ignoring unknown non-critical handoff section %r (v%s) during resume',
                section_name,
                section.version,
            )

    ctx = HandoffRestoreContext(
        envelope=envelope,
        fds=HandoffFdTable(envelope.fds),
        probe=False,
        rollback=rollback,
        completion_error=completion_error,
    )

    for participant in ordered:
        p_section = envelope.sections.get(participant.handoff_section)
        critical = participant.handoff_critical or (p_section is not None and p_section.critical)
        if critical:
            participant.handoff_rehydrate(p_section, ctx)
        else:
            try:
                participant.handoff_rehydrate(p_section, ctx)
            except Exception as exc:  # noqa: BLE001
                _SELF_UPDATE_RESTORE_LOG.warning(
                    'Skipping non-critical handoff section %r during resume: %s: %s',
                    participant.handoff_section,
                    type(exc).__name__,
                    exc,
                )

    for participant in ordered:
        participant.handoff_post_resume(ctx)

    restore_fds_cloexec(envelope.fds)
    return ctx


def rollback_handoff(
        envelope: HandoffEnvelope,
        manifest_path: str,
        message: str,
) -> ta.NoReturn:
    if self_update_source_sha256(envelope.source_image) != envelope.source_digest:
        raise SelfUpdateError('previous source changed before rollback')
    workspace = os.path.dirname(os.path.abspath(manifest_path))
    error_path = os.path.join(workspace, 'resume-error.json')
    write_handoff_json(error_path, {'message': message})
    validate_live_fds(envelope.fds)
    clear_fds_cloexec(envelope.fds)
    block_all_signals()
    os.execve(
        sys.executable,
        (
            sys.executable,
            envelope.source_image,
            '_self-update-rollback',
            '--manifest',
            manifest_path,
            '--error-file',
            error_path,
        ),
        os.environ,
    )
