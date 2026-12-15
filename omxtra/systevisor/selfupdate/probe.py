# @om-lite
# ruff: noqa: UP006 UP007 UP045
import os.path
import typing as ta

from omcore.logs.modules import get_module_logger

from ..handoff.spi import HANDOFF_PROTOCOL_VERSION
from ..handoff.spi import HandoffEnvelope
from ..handoff.spi import HandoffFdTable
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSectionError
from .envelope import load_handoff_envelope
from .envelope import probe_result_to_obj
from .envelope import self_update_source_sha256
from .envelope import write_handoff_json
from .models import SelfUpdateError
from .models import SelfUpdateProbeResult


##


_SELF_UPDATE_PROBE_LOG = get_module_logger(globals())


def ordered_handoff_participants(
        participants: ta.Iterable[HandoffParticipant],
) -> ta.Tuple[HandoffParticipant, ...]:
    ordered = sorted(participants, key=lambda item: (item.handoff_order, item.handoff_section))
    seen: ta.Set[str] = set()
    for participant in ordered:
        name = participant.handoff_section
        if name in seen:
            raise SelfUpdateError(f'duplicate handoff participant section: {name!r}')
        seen.add(name)
    return tuple(ordered)


def validate_handoff_envelope(
        envelope: HandoffEnvelope,
        participants: ta.Iterable[HandoffParticipant],
        *,
        probe: bool = True,
) -> HandoffRestoreContext:
    ordered = ordered_handoff_participants(participants)
    by_name = {participant.handoff_section: participant for participant in ordered}

    for section_name, section in sorted(envelope.sections.items()):
        if section_name not in by_name:
            if section.critical:
                raise HandoffSectionError(f'unknown critical handoff section: {section_name!r}')
            _SELF_UPDATE_PROBE_LOG.warning(
                'Ignoring unknown non-critical handoff section %r (v%s)',
                section_name,
                section.version,
            )

    ctx = HandoffRestoreContext(
        envelope=envelope,
        fds=HandoffFdTable(envelope.fds),
        probe=probe,
    )
    for participant in ordered:
        p_section = envelope.sections.get(participant.handoff_section)
        critical = participant.handoff_critical or (p_section is not None and p_section.critical)
        if critical:
            participant.handoff_validate(p_section, ctx)
        else:
            try:
                participant.handoff_validate(p_section, ctx)
            except Exception as exc:  # noqa: BLE001
                _SELF_UPDATE_PROBE_LOG.warning(
                    'Ignoring non-critical handoff validation warning for %r: %s: %s',
                    participant.handoff_section,
                    type(exc).__name__,
                    exc,
                )
    return ctx


def run_self_update_probe(
        request_path: str,
        result_path: str,
        current_source_path: str,
        participants_factory: ta.Callable[[HandoffEnvelope], ta.Iterable[HandoffParticipant]],
        *,
        parse_argv: ta.Optional[ta.Callable[[ta.Sequence[str]], ta.Any]] = None,
) -> int:
    """
    Executed in the candidate image via `_self-update-probe`. Validates candidate digest, CLI resume argument
    compatibility, unknown critical sections, and every subsystem's HandoffParticipant.handoff_validate() without
    mutating any live system resources.
    """

    target_digest = ''
    try:
        envelope = load_handoff_envelope(request_path)
        current_source = os.path.realpath(current_source_path)
        if current_source != envelope.target_image:
            raise SelfUpdateError(
                f'candidate source path mismatch: {current_source!r} != {envelope.target_image!r}',
            )
        target_digest = self_update_source_sha256(current_source)
        if target_digest != envelope.target_digest:
            raise SelfUpdateError('candidate source digest mismatch')
        if envelope.resume_argv and parse_argv is not None:
            # The running image is about to exec this one with these arguments; an image that cannot even parse them
            # would die before its own rollback handler can run.
            try:
                parse_argv(envelope.resume_argv)
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                raise SelfUpdateError(
                    f'candidate does not accept the resume command line {list(envelope.resume_argv)!r}',
                ) from exc
        participants = participants_factory(envelope)
        validate_handoff_envelope(envelope, participants, probe=True)
        result = SelfUpdateProbeResult(
            protocol_version=HANDOFF_PROTOCOL_VERSION,
            accepted=True,
            target_digest=target_digest,
        )
        exit_code = 0
    except Exception as exc:  # noqa: BLE001
        result = SelfUpdateProbeResult(
            protocol_version=HANDOFF_PROTOCOL_VERSION,
            accepted=False,
            target_digest=target_digest,
            message=f'{type(exc).__name__}: {exc}',
        )
        exit_code = 2
    try:
        write_handoff_json(result_path, probe_result_to_obj(result))
    except OSError:
        return 2
    return exit_code
