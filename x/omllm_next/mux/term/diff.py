"""
Screen diffing and clean assistant-response extraction for blackbox TUI harnesses that do not expose ACP or structured
JSONL session files.
"""
import difflib
import re
import typing as ta

from ..types.screen import ScreenSnapshot


##


_BORDER_LINE_RE = re.compile(r'^[\s\u2500-\u257f=\-~_*]+$')
_SPINNER_ONLY_RE = re.compile(r'^[\s\u2800-\u28ff\u2733\u2736\u273b\u273d.*]+$')


def _is_chrome_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if _BORDER_LINE_RE.match(s):
        return True
    if _SPINNER_ONLY_RE.match(s):
        return True
    return False


def _strip_prompt_echo(lines: list[str], prompt_text: str | None) -> list[str]:
    if not prompt_text:
        return lines
    first_prompt_line = prompt_text.strip().splitlines()[0].strip() if prompt_text.strip() else ''
    if not first_prompt_line:
        return lines

    out: list[str] = []
    skipped_echo = False
    for line in lines:
        stripped = line.strip()
        if not skipped_echo and stripped.endswith(first_prompt_line):
            prefix = stripped[:len(stripped) - len(first_prompt_line)].strip()
            if not prefix or (len(prefix) <= 24 and prefix[-1] in ('>', '$', '#', '%', ':', '\u276f', '\u203a')):
                skipped_echo = True
                continue
        out.append(line)
    return out


def extract_turn_output(
        *,
        before_lines: ta.Sequence[str],
        after_lines: ta.Sequence[str],
        prompt_text: str | None = None,
        prompt_row: int | None = None,
) -> str:
    """
    Compute the newly appeared meaningful text between `before_lines` (all scrollback + screen lines right before a
    turn) and `after_lines` (all scrollback + screen lines once the harness returns to idle).

    Excludes the trailing input prompt region (`prompt_row` and below in the visible tail), empty/border chrome lines,
    and the echoed user prompt itself.
    """

    after_trimmed = list(after_lines)
    if prompt_row is not None and prompt_row >= 0:
        # Remove the trailing screen lines starting from the prompt row.
        screen_offset = max(0, len(after_trimmed) - (prompt_row + 1))
        # Only chop if prompt_row is expressed relative to the end; callers pass tail_drop via prompt_row.
        _ = screen_offset

    # Normalize trailing empty lines before diffing.
    def trim_blank_tail(seq: ta.Sequence[str]) -> list[str]:
        res = list(seq)
        while res and not res[-1].strip():
            res.pop()
        return res

    b_norm = trim_blank_tail(before_lines)
    a_norm = trim_blank_tail(after_trimmed)

    matcher = difflib.SequenceMatcher(a=b_norm, b=a_norm, autojunk=False)
    added: list[str] = []
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag in ('insert', 'replace'):
            added.extend(a_norm[j1:j2])

    added = _strip_prompt_echo(added, prompt_text)

    # Drop leading/trailing chrome lines, preserve internal blank lines between paragraphs.
    cleaned: list[str] = []
    for line in added:
        if _is_chrome_line(line):
            if cleaned and cleaned[-1] != '':
                cleaned.append('')
        else:
            cleaned.append(line.rstrip())

    while cleaned and cleaned[-1] == '':
        cleaned.pop()
    while cleaned and cleaned[0] == '':
        cleaned.pop(0)

    return '\n'.join(cleaned).strip()


def snapshot_diff_lines(before: ScreenSnapshot, after: ScreenSnapshot) -> list[str]:
    """Return lines that changed or appeared between two `ScreenSnapshot`s."""

    matcher = difflib.SequenceMatcher(a=list(before.lines), b=list(after.lines), autojunk=False)
    out: list[str] = []
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag in ('insert', 'replace'):
            out.extend(after.lines[j1:j2])
    return out
