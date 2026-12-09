"""
Pure cell/line fullscreen frame builder for `omllm.mux.tui`, built directly on `omdev.minitui` primitives.

Layout:
 - Row 0: Header bar (brand, active session, driver/docker badges, token usage, pending approval alert)
 - Middle rows: Left session rail (26 cols when width >= 72) | Transcript pane (+ optional live Terminal Screen peek)
 - Composer: `mt.TextArea` prompt box (1-5 rows)
 - Bottom row: Keybinding & status bar
 - Optional centered modal overlays: Help (`F1`) or New Session Preset Picker (`Ctrl+N`)
"""
import textwrap
import typing as ta

from omdev import minitui as mt

from ..types.messages import TranscriptItem
from ..types.specs import DockerExecutionTarget
from ..types.states import SessionState
from .state import TuiSessionRecord
from .state import TuiState


##


_S_HEADER = mt.Style(bold=True, fg=mt.FOREGROUND, bg=mt.SECONDARY)
_S_FOOTER = mt.Style(fg=mt.MUTED, bg=mt.SURFACE)
_S_DIM = mt.Style(fg=mt.MUTED)
_S_BORDER = mt.Style(fg=mt.COMMENT_GREY)
_S_SEL = mt.Style(bold=True, fg=mt.BACKGROUND, bg=mt.STRING_GREEN)
_S_GREEN = mt.Style(fg=mt.STRING_GREEN, bold=True)
_S_CYAN = mt.Style(fg=mt.TEXT_PRIMARY, bold=True)
_S_YELLOW = mt.Style(fg=mt.TEXT_WARNING, bold=True)
_S_RED = mt.Style(fg=mt.TEXT_ERROR, bold=True)
_S_BLUE = mt.Style(fg=mt.TEXT_PRIMARY, bold=True)
_S_BOLD = mt.Style(bold=True)
_S_TERM = mt.Style(fg=mt.CODE_FG, bg=mt.BACKGROUND)
_S_MODAL = mt.Style(fg=mt.FOREGROUND, bg=mt.SURFACE)
_S_MODAL_SEL = mt.Style(bold=True, fg=mt.BACKGROUND, bg=mt.STRING_GREEN)

_SPINNERS = ('|', '/', '-', '\\')


def _pad_cells(cells: ta.Iterable[mt.Cell], width: int, fill_style: mt.Style = mt.EMPTY_STYLE) -> tuple[mt.Cell, ...]:
    fitted = mt.fit_cells(tuple(cells), width)
    used = sum(c.width for c in fitted)
    if used < width:
        return (*fitted, *(mt.Cell(' ', 1, fill_style),) * (width - used))
    return tuple(fitted)


def _text_line(text: str, width: int, style: mt.Style = mt.EMPTY_STYLE) -> mt.Line:
    return mt.Line.from_cells(_pad_cells(mt.cells_from_text(text, style), width, style))


def _state_glyph_style(state: SessionState, spin_idx: int) -> tuple[str, mt.Style]:
    if state == SessionState.IDLE:
        return ('*', _S_GREEN)
    if state in (SessionState.BUSY, SessionState.STARTING):
        return (_SPINNERS[spin_idx % len(_SPINNERS)], _S_CYAN)
    if state == SessionState.WAITING_PERMISSION:
        return ('!', _S_YELLOW)
    if state == SessionState.ERROR:
        return ('x', _S_RED)
    return ('.', _S_DIM)


def _wrap_prefixed(
        prefix: str,
        text: str,
        width: int,
        *,
        prefix_style: mt.Style,
        body_style: mt.Style = mt.EMPTY_STYLE,
) -> list[tuple[mt.Cell, ...]]:
    avail = max(10, width - len(prefix))
    lines_out: list[tuple[mt.Cell, ...]] = []
    first = True
    for raw_ln in (text or '').splitlines() or ['']:
        wrapped = textwrap.wrap(raw_ln, width=avail, replace_whitespace=False, drop_whitespace=False) or ['']
        for chunk in wrapped:
            p = prefix if first else (' ' * len(prefix))
            cells = (*mt.cells_from_text(p, prefix_style if first else _S_DIM), *mt.cells_from_text(chunk, body_style))
            lines_out.append(_pad_cells(cells, width))
            first = False
    return lines_out


def _render_sidebar_rows(state: TuiState, width: int, height: int) -> list[tuple[mt.Cell, ...]]:
    rows: list[tuple[mt.Cell, ...]] = []
    title = f' SESSIONS ({len(state.ordered_sessions())})'
    rows.append(_pad_cells(mt.cells_from_text(title, _S_BOLD), width))
    rows.append(_pad_cells(mt.cells_from_text('-' * width, _S_BORDER), width))

    recs = state.ordered_sessions()
    if not recs:
        rows.append(_pad_cells(mt.cells_from_text(' (none - Ctrl+N)', _S_DIM), width))
    else:
        for i, rec in enumerate(recs):
            if len(rows) >= height:
                break
            s = rec.summary
            glyph, gstyle = _state_glyph_style(s.state, state.spinner_frame)
            is_sel = s.session_id == state.selected_id
            num = f'{i + 1}' if i < 9 else ' '
            unread = f' [{rec.unread}]' if rec.unread > 0 else ''
            perm_tag = ' !' if s.pending_permissions else ''
            name_str = f' {num} {glyph} {s.name}{perm_tag}{unread}'
            if is_sel:
                rows.append(_pad_cells(mt.cells_from_text(name_str, _S_SEL), width, _S_SEL))
            else:
                cells = (
                    *mt.cells_from_text(f' {num} ', _S_DIM),
                    *mt.cells_from_text(glyph, gstyle),
                    *mt.cells_from_text(f' {s.name}', _S_BOLD if s.pending_permissions else mt.EMPTY_STYLE),
                    *mt.cells_from_text(perm_tag, _S_YELLOW),
                    *mt.cells_from_text(unread, _S_CYAN),
                )
                rows.append(_pad_cells(cells, width))

            if len(rows) < height:
                docker_tag = (
                    f' dkr:{s.spec.target.container}'
                    if isinstance(s.spec.target, DockerExecutionTarget)
                    else ''
                )
                meta = f'     {s.spec.harness}/{s.spec.driver_kind}{docker_tag}'
                rows.append(_pad_cells(mt.cells_from_text(meta, _S_DIM), width))

    blank = _pad_cells((), width)
    while len(rows) < height:
        rows.append(blank)
    return rows[:height]


def _render_transcript_items(items: ta.Sequence[TranscriptItem], width: int) -> list[tuple[mt.Cell, ...]]:
    rows: list[tuple[mt.Cell, ...]] = []
    for item in items:
        if item.kind == 'user':
            src = f'[{item.source}] ' if item.source else ''
            rows.extend(_wrap_prefixed(f'you {src}> ', item.text, width, prefix_style=_S_BLUE))
            rows.append(_pad_cells((), width))

        elif item.kind == 'thought':
            preview = (item.text or '').splitlines()[0][:max(10, width - 14)] if item.text else ''
            rows.append(_pad_cells(mt.cells_from_text(f'  (thought) {preview}', _S_DIM), width))

        elif item.kind == 'tool' and item.tool is not None:
            t = item.tool
            st_style = _S_GREEN if t.status == 'completed' else (_S_RED if t.status == 'failed' else _S_CYAN)
            icon = '+' if t.status == 'completed' else ('x' if t.status == 'failed' else '~')
            head = (
                *mt.cells_from_text(f'  [{icon} {t.kind}] ', st_style),
                *mt.cells_from_text(f'{t.title} ({t.status})', _S_BOLD),
            )
            rows.append(_pad_cells(head, width))
            for diff in t.diffs:
                rows.append(_pad_cells(mt.cells_from_text(f'    diff: {diff.path}', _S_CYAN), width))
                for ln in (diff.old_text or '').splitlines()[:6]:
                    rows.append(_pad_cells(mt.cells_from_text(f'    - {ln}', _S_RED), width))
                for ln in (diff.new_text or '').splitlines()[:6]:
                    rows.append(_pad_cells(mt.cells_from_text(f'    + {ln}', _S_GREEN), width))
            if t.raw_output and not t.diffs:
                first_out = t.raw_output.splitlines()[0] if t.raw_output.splitlines() else ''
                rows.append(_pad_cells(mt.cells_from_text(f'    -> {first_out}', _S_DIM), width))

        elif item.kind == 'assistant':
            suffix = ' _' if item.streaming else ''
            rows.extend(_wrap_prefixed('ai > ', item.text + suffix, width, prefix_style=_S_GREEN))
            rows.append(_pad_cells((), width))

        elif item.kind == 'permission' and item.permission is not None:
            if item.permission_resolved:
                txt = f'  [approval] {item.permission.title} -> {item.permission_resolved}'
                rows.append(_pad_cells(mt.cells_from_text(txt, _S_DIM), width))
            else:
                rows.append(_pad_cells(
                    mt.cells_from_text(f'  [APPROVAL REQUIRED] {item.permission.title}', _S_YELLOW),
                    width,
                ))
                if item.permission.preview:
                    rows.append(_pad_cells(
                        mt.cells_from_text(f'    {item.permission.preview.splitlines()[0]}', _S_DIM),
                        width,
                    ))
                rows.append(_pad_cells(
                    mt.cells_from_text('    Press F10 to Allow or F2 to Deny', _S_YELLOW),
                    width,
                ))

        elif item.kind == 'notice':
            st = _S_RED if item.level == 'error' else _S_DIM
            rows.append(_pad_cells(mt.cells_from_text(f'  * {item.text}', st), width))

    return rows


def _render_workspace_rows(
        rec: TuiSessionRecord | None,
        state: TuiState,
        width: int,
        height: int,
) -> list[tuple[mt.Cell, ...]]:
    rows: list[tuple[mt.Cell, ...]] = []
    if rec is None:
        welcome = [
            ' omllm.mux - Agent Coding Harness Multiplexer (TUI)',
            '',
            ' No active sessions yet.',
            ' Press Ctrl+N to launch a Claude, Codex, ACP, tmux, PTY, or Blackbox harness,',
            ' or type `/new fake-claude-acp` in the prompt below.',
        ]
        for ln in welcome:
            st = _S_BOLD if ln.startswith(' omllm') else mt.EMPTY_STYLE
            rows.append(_pad_cells(mt.cells_from_text(ln, st), width))
        blank = _pad_cells((), width)
        while len(rows) < height:
            rows.append(blank)
        return rows[:height]

    s = rec.summary
    # Pending permission banner across any session
    all_perms = state.all_pending_permissions()
    if all_perms:
        sid0, sname0, perm0 = all_perms[0]
        who = 'THIS SESSION' if sid0 == s.session_id else sname0
        banner = f' ! APPROVAL ({len(all_perms)}): [{who}] {perm0.title}  [F10 Allow | F2 Deny]'
        rows.append(_pad_cells(mt.cells_from_text(banner, _S_YELLOW), width))

    # Plan strip
    if s.plan:
        plan_str = ' Plan: ' + ' | '.join(
            f'[{"x" if st.status == "completed" else ("~" if st.status == "in_progress" else " ")}] {st.content}'
            for st in s.plan
        )
        rows.append(_pad_cells(mt.cells_from_text(plan_str, _S_CYAN), width))

    rem_h = max(1, height - len(rows))
    term_h = 0
    if state.show_screen_peek and rem_h >= 8:
        term_h = max(5, rem_h // 3)
        rem_h -= term_h

    # Transcript viewport
    t_rows = _render_transcript_items(rec.items, width)
    if not t_rows:
        empty_msg = f' Session "{s.name}" is {s.state}. Send a prompt below.'
        t_rows = [_pad_cells(mt.cells_from_text(empty_msg, _S_DIM), width)]

    max_scroll = max(0, len(t_rows) - rem_h)
    scroll = min(max(0, rec.scroll_from_bottom), max_scroll)
    rec.scroll_from_bottom = scroll
    end = len(t_rows) - scroll
    start = max(0, end - rem_h)
    visible = t_rows[start:end]
    blank = _pad_cells((), width)
    while len(visible) < rem_h:
        visible.append(blank)
    rows.extend(visible[:rem_h])

    # Optional live VT100 terminal screen peek pane
    if term_h > 0:
        scr = rec.screen
        hdr = (
            f'--- Live Terminal Screen ({scr.cols}x{scr.rows}) ---'
            if scr is not None
            else '--- Live Terminal Screen (ACP: no TTY) ---'
        )
        rows.append(_pad_cells(mt.cells_from_text(hdr, _S_CYAN), width))
        screen_lines = list(scr.lines) if scr is not None else ['(no TTY screen)']
        # Show bottom non-empty slice fitting term_h - 1 rows
        while len(screen_lines) > 1 and not screen_lines[-1].strip():
            screen_lines.pop()
        tail = screen_lines[-(term_h - 1):]
        for ln in tail:
            rows.append(_pad_cells(mt.cells_from_text(ln, _S_TERM), width, _S_TERM))
        while len(rows) < height:
            rows.append(_pad_cells((), width, _S_TERM))

    return rows[:height]


def _overlay_centered_box(
        lines: list[mt.Line],
        width: int,
        height: int,
        title: str,
        body_lines: list[tuple[str, mt.Style]],
) -> list[mt.Line]:
    box_w = min(max(44, width - 10), 74)
    box_h = min(len(body_lines) + 4, max(6, height - 4))
    top = max(1, (height - box_h) // 2)
    left = max(1, (width - box_w) // 2)

    inner_w = box_w - 2
    box_rows: list[tuple[mt.Cell, ...]] = [
        _pad_cells(mt.cells_from_text('+' + f' {title} '.center(inner_w, '-') + '+', _S_CYAN), box_w, _S_MODAL),
    ]
    for txt, st in body_lines[:box_h - 2]:
        inner = _pad_cells(mt.cells_from_text(' ' + txt, st), inner_w, st)
        box_rows.append((*mt.cells_from_text('|', _S_CYAN), *inner, *mt.cells_from_text('|', _S_CYAN)))
    box_rows.append(_pad_cells(mt.cells_from_text('+' + ('-' * inner_w) + '+', _S_CYAN), box_w, _S_MODAL))

    out = list(lines)
    for i, brow in enumerate(box_rows):
        y = top + i
        if 0 <= y < len(out):
            out[y] = mt.overlay_line(out[y], mt.Line.from_cells(brow), left, box_w)
    return out


def render_mux_frame(
        state: TuiState,
        textarea: mt.TextArea,
        *,
        width: int,
        height: int,
) -> mt.Frame:
    width = max(20, width)
    height = max(8, height)

    # 1. Header bar
    rec = state.selected_record()
    if rec is not None:
        s = rec.summary
        usage_s = (
            f' | tok {s.usage.input_tokens}/{s.usage.output_tokens}'
            if (s.usage.input_tokens or s.usage.output_tokens)
            else ''
        )
        attach_s = f' | $ {" ".join(s.attach_command)}' if s.attach_command else ''
        hdr_txt = f' omllm.mux | {s.name} [{s.spec.harness}/{s.spec.driver_kind}] ({s.state}){usage_s}{attach_s}'
    else:
        hdr_txt = f' omllm.mux | {len(state.ordered_sessions())} sessions'
    header_line = _text_line(hdr_txt, width, _S_HEADER)

    # 2. Composer (`mt.TextArea`)
    ta_max_h = min(4, max(1, height // 5))
    textarea.set_max_height(ta_max_h)
    ta_seg_rows = textarea.render(width)
    ta_lines = [
        mt.Line.from_cells(_pad_cells(mt.line_from_segments(r, mt.DEFAULT_THEME).cells, width))
        for r in ta_seg_rows
    ]
    ta_h = len(ta_lines)

    # 3. Body (Sidebar | Workspace)
    body_h = max(3, height - 2 - ta_h - 1)  # header + divider + composer + footer
    show_rail = width >= 72
    if show_rail:
        rail_w = 26
        ws_w = width - rail_w - 1
        rail_rows = _render_sidebar_rows(state, rail_w, body_h)
        ws_rows = _render_workspace_rows(rec, state, ws_w, body_h)
        sep = mt.cells_from_text('|', _S_BORDER)
        body_lines = [
            mt.Line.from_cells((*rail_rows[y], *sep, *ws_rows[y]))
            for y in range(body_h)
        ]
    else:
        ws_rows = _render_workspace_rows(rec, state, width, body_h)
        body_lines = [mt.Line.from_cells(r) for r in ws_rows]

    # 4. Composer separator + lines
    mode_tag = ' [RAW TTY MODE] ' if state.raw_input_mode else ' [PROMPT] '
    sep_line = _text_line(f'---{mode_tag}' + ('-' * max(0, width - len(mode_tag) - 3)), width, _S_BORDER)

    # 5. Footer bar
    if state.toast:
        foot_txt = f' {state.toast}'
    else:
        foot_txt = (
            ' Alt+1..9/Alt+j,k switch | Ctrl+N new | Ctrl+T term | '
            'F10/F2 allow/deny | Ctrl+Q cancel | F1 help | Ctrl+D quit'
        )
    footer_line = _text_line(foot_txt, width, _S_FOOTER)

    all_lines: list[mt.Line] = [
        header_line,
        *body_lines,
        sep_line,
        *ta_lines,
        footer_line,
    ]
    all_lines = all_lines[:height]

    # Cursor lives in the composer unless a modal is active.
    ta_top_y = 1 + body_h + 1
    cx, cy = textarea.cursor(width) or (0, 0)
    cursor = (min(cx, width - 1), min(ta_top_y + cy, height - 1))
    cursor_visible = not (state.show_help or state.show_new_modal)

    if state.show_help:
        help_body = [
            ('Alt+1..9       Switch to session #1..#9', _S_MODAL),
            ('Alt+j / Alt+k  Next / previous session', _S_MODAL),
            ('Ctrl+N         New session preset picker', _S_MODAL),
            ('Ctrl+T         Toggle live terminal screen peek', _S_MODAL),
            ('Ctrl+X         Toggle raw TTY input mode', _S_MODAL),
            ('F10 / F2       Allow / Deny pending permission', _S_MODAL),
            ('Ctrl+Q         Cancel active harness turn', _S_MODAL),
            ('PgUp / PgDn    Scroll transcript up / down', _S_MODAL),
            ('Enter / Ctrl+J Submit prompt (Shift+Enter newline)', _S_MODAL),
            ('Slash cmds     /new <preset> [name], /use <name>, /raw <txt>, /stop, /quit', _S_MODAL),
            ('', _S_MODAL),
            ('Press Esc or F1 to close.', _S_DIM),
        ]
        all_lines = _overlay_centered_box(all_lines, width, height, 'omllm.mux Help', help_body)

    elif state.show_new_modal:
        modal_rows: list[tuple[str, mt.Style]] = [
            ('Select harness preset (Up/Down, Enter to launch, Esc cancel):', _S_DIM),
        ]
        for i, preset in enumerate(state.presets):
            mark = '>' if i == state.new_modal_idx else ' '
            st = _S_MODAL_SEL if i == state.new_modal_idx else _S_MODAL
            modal_rows.append((f'{mark} {preset.name:<20} {preset.title}', st))
        all_lines = _overlay_centered_box(all_lines, width, height, 'New Harness Session', modal_rows)

    return mt.Frame(
        lines=tuple(all_lines),
        cursor=cursor,
        cursor_visible=cursor_visible,
    )
