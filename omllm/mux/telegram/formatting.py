import html
import typing as ta

from ..types.messages import PermissionRequest
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary
from ..types.specs import DockerExecutionTarget
from ..types.states import SessionState


##


TELEGRAM_MAX_MESSAGE_LEN = 4096


def escape_html(text: str) -> str:
    return html.escape(text, quote=False)


def split_telegram_text(text: str, *, limit: int = TELEGRAM_MAX_MESSAGE_LEN - 64) -> list[str]:
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        cut = remaining.rfind('\n', 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(remaining[:cut])
        remaining = remaining[cut:].lstrip('\n')
    if remaining:
        chunks.append(remaining)
    return chunks


def _state_tag(state: SessionState) -> str:
    return {
        SessionState.IDLE: '[IDLE]',
        SessionState.BUSY: '[BUSY]',
        SessionState.STARTING: '[START]',
        SessionState.WAITING_PERMISSION: '[APPROVAL]',
        SessionState.ERROR: '[ERROR]',
        SessionState.STOPPED: '[STOPPED]',
        SessionState.STOPPING: '[STOPPING]',
        SessionState.CREATED: '[NEW]',
    }.get(state, f'[{state.value}]')


def format_sessions_list(
        sessions: ta.Sequence[SessionSummary],
        *,
        active_session_id: str | None = None,
) -> str:
    if not sessions:
        return '<b>omllm.mux</b>: No sessions running. Use <code>/new &lt;preset&gt; [name]</code>.'

    lines = [f'<b>Sessions ({len(sessions)})</b>:']
    for s in sessions:
        star = '<b>*</b> ' if s.session_id == active_session_id else '  '
        dkr = (
            f' docker:{escape_html(s.spec.target.container)}'
            if isinstance(s.spec.target, DockerExecutionTarget)
            else ''
        )
        perms = f' ({len(s.pending_permissions)} pending approval)' if s.pending_permissions else ''
        lines.append(
            f'{star}<code>{escape_html(s.name)}</code> {_state_tag(s.state)} '
            f'[{escape_html(s.spec.harness)}/{escape_html(s.spec.driver_kind)}{dkr}]{perms}',
        )
    lines.append('\nReply to any session update, use <code>@name msg</code>, or <code>/use &lt;name&gt;</code>.')
    return '\n'.join(lines)


def format_session_status(summary: SessionSummary) -> str:
    lines = [
        f'<b>{escape_html(summary.name)}</b> {_state_tag(summary.state)}',
        f'Harness: <code>{escape_html(summary.spec.harness)}/{escape_html(summary.spec.driver_kind)}</code>',
        f'Workspace: <code>{escape_html(summary.spec.cwd)}</code>',
    ]
    if isinstance(summary.spec.target, DockerExecutionTarget):
        lines.append(
            f'Docker: <code>{escape_html(summary.spec.target.container)}</code> '
            f'({summary.spec.target.lifecycle_mode.value})',
        )
    if summary.model:
        lines.append(f'Model: <code>{escape_html(summary.model)}</code>')
    if summary.usage.input_tokens or summary.usage.output_tokens:
        lines.append(f'Tokens: {summary.usage.input_tokens} in / {summary.usage.output_tokens} out')
    if summary.attach_command:
        lines.append(f'Attach: <code>{escape_html(" ".join(summary.attach_command))}</code>')
    if summary.pending_permissions:
        lines.append(f'Pending approvals: {len(summary.pending_permissions)}')
    if summary.error:
        lines.append(f'Error: <code>{escape_html(summary.error)}</code>')
    return '\n'.join(lines)


def format_turn_notification(
        *,
        session_name: str,
        summary_text: str,
        stop_reason: str = 'end_turn',
        error: str | None = None,
) -> str:
    hdr = f'<b>[{escape_html(session_name)}]</b>'
    if error:
        return f'{hdr} Turn error ({escape_html(stop_reason)}):\n<pre>{escape_html(error[:1500])}</pre>'
    suffix = '' if stop_reason == 'end_turn' else f' ({escape_html(stop_reason)})'
    return f'{hdr} Turn complete{suffix}\n\n{escape_html(summary_text)}'


def format_permission_notification(
        *,
        session_name: str,
        request: PermissionRequest,
) -> str:
    lines = [
        f'<b>[{escape_html(session_name)}] Approval Required</b>',
        escape_html(request.title),
    ]
    if request.preview:
        lines.append(f'<pre>{escape_html(request.preview[:1200])}</pre>')
    return '\n'.join(lines)


def format_session_tail(detail: SessionDetail, *, max_items: int = 6) -> str:
    lines = [f'<b>Tail: {escape_html(detail.summary.name)}</b> ({detail.summary.state.value})']
    recent = detail.items[-max_items:]
    for it in recent:
        if it.kind == 'user':
            lines.append(f'&gt; {escape_html(it.text[:300])}')
        elif it.kind == 'assistant':
            lines.append(escape_html(it.text[:800]))
        elif it.kind == 'tool' and it.tool is not None:
            lines.append(f'<code>[{escape_html(it.tool.status)}] {escape_html(it.tool.title)}</code>')
        elif it.kind == 'permission' and it.permission is not None:
            lines.append(f'<i>Approval: {escape_html(it.permission.title)}</i>')

    if not recent and detail.screen is not None:
        scr_lines = [ln for ln in detail.screen.lines if ln.strip()][-15:]
        if scr_lines:
            lines.append(f'<pre>{escape_html(chr(10).join(scr_lines))}</pre>')
    elif not recent:
        lines.append('<i>(no messages yet)</i>')
    return '\n'.join(lines)
