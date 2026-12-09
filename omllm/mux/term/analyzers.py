"""
Screen analyzers that understand interactive TUI states without rendering them:
 - IDLE (ready for user input)
 - BUSY (streaming, thinking, running tools)
 - WAITING_PERMISSION (approval dialog detected, with extracted prompt text & key bindings)
 - ERROR / STARTING / UNKNOWN

Includes specialized analyzers for Claude Code and Codex CLI, plus a configurable `GenericTuiScreenAnalyzer` for any
arbitrary blackbox TUI harness.
"""
import abc
import hashlib
import re
import typing as ta

from omcore import lang

from ..types.screen import ScreenAnalysis
from ..types.screen import ScreenPermissionChoice
from ..types.screen import ScreenPermissionPrompt
from ..types.screen import ScreenSnapshot
from ..types.screen import ScreenStatus


##


# Braille spinner characters + Claude asterisk variants (ASCII escapes only for precheck compliance).
_SPINNER_RE = re.compile(r'[\u280b\u2819\u2839\u2838\u283c\u2834\u2826\u2827\u2807\u280f\u2733\u2736\u273b\u273d]')
_NUMBERED_CHOICE_RE = re.compile(r'^\s*(?:[\u276f\u203a>*]\s*)?(\d+)\.\s+(.+?)\s*$')
_YN_PROMPT_RE = re.compile(r'(\[y/n(?:/a)?\]|\(y/n\)|\(Y/n\)|\[Y/n\])', re.IGNORECASE)


def _fingerprint(text: str) -> str:
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]  # noqa: S324


def _classify_choice_kind(label: str) -> str:
    low = label.lower()
    if any(w in low for w in ('no', 'deny', 'reject', 'cancel', 'abort')):
        return 'reject_once'
    if any(w in low for w in ('always', 'don\'t ask', 'session', 'all')):
        return 'allow_always'
    if any(w in low for w in ('yes', 'allow', 'approve', 'accept', 'proceed', 'run')):
        return 'allow_once'
    return 'custom'


def _extract_numbered_choices(lines: ta.Sequence[str]) -> list[ScreenPermissionChoice]:
    choices: list[ScreenPermissionChoice] = []
    for line in lines:
        m = _NUMBERED_CHOICE_RE.match(line)
        if m:
            num, label = m.group(1), m.group(2).strip()
            choices.append(ScreenPermissionChoice(
                option_id=f'choice_{num}',
                label=label,
                key=num,
                kind=_classify_choice_kind(label),
            ))
    return choices


class ScreenAnalyzer(lang.Abstract):
    """Inspects a `ScreenSnapshot` to classify harness readiness and extract approval prompts."""

    @abc.abstractmethod
    def analyze(self, snapshot: ScreenSnapshot) -> ScreenAnalysis:
        raise NotImplementedError


class ClaudeScreenAnalyzer(ScreenAnalyzer):
    """Understands Claude Code's Ink-based interactive TUI."""

    _PROMPT_RE = re.compile(r'^\s*(?:\u276f|>)\s*')
    _BUSY_RE = re.compile(
        r'(esc to interrupt|ctrl\+c to interrupt|thinking\.\.\.|working\.\.\.|running\.\.\.|'
        r'claude is (?:thinking|working))',
        re.IGNORECASE,
    )
    _PERM_HEADER_RE = re.compile(
        r'(do you want to|allow claude to|permission required|approve (?:command|tool|edit))',
        re.IGNORECASE,
    )

    def analyze(self, snapshot: ScreenSnapshot) -> ScreenAnalysis:
        lines = snapshot.lines
        non_empty = [(i, ln) for i, ln in enumerate(lines) if ln.strip()]
        if not non_empty:
            return ScreenAnalysis(status=ScreenStatus.STARTING)

        # 1. Check for permission approval dialog.
        perm_idx: int | None = None
        for idx, ln in non_empty[-20:]:
            if self._PERM_HEADER_RE.search(ln):
                perm_idx = idx
                break

        if perm_idx is not None:
            window = [ln for ln in lines[perm_idx:min(len(lines), perm_idx + 12)] if ln.strip()]
            choices = _extract_numbered_choices(window)
            if not choices and any(_YN_PROMPT_RE.search(ln) for ln in window):
                choices = [
                    ScreenPermissionChoice(option_id='allow', label='Yes', key='y', kind='allow_once'),
                    ScreenPermissionChoice(option_id='deny', label='No', key='n', kind='reject_once'),
                ]
            if choices:
                title = window[0].strip()
                body_lines = [ln.strip() for ln in window[1:] if not _NUMBERED_CHOICE_RE.match(ln)]
                body = '\n'.join(body_lines).strip() or None
                fp = _fingerprint(title + '\n' + (body or ''))
                return ScreenAnalysis(
                    status=ScreenStatus.WAITING_PERMISSION,
                    permission=ScreenPermissionPrompt(
                        title=title,
                        body=body,
                        choices=tuple(choices),
                        fingerprint=fp,
                    ),
                )

        # 2. Check for busy / working indicators in the lower half of the screen.
        tail = non_empty[-12:]
        for _idx, ln in tail:
            if self._BUSY_RE.search(ln) or _SPINNER_RE.search(ln):
                return ScreenAnalysis(
                    status=ScreenStatus.BUSY,
                    status_text=ln.strip(),
                )

        # 3. Check for idle prompt near the bottom.
        for idx, ln in reversed(non_empty[-8:]):
            if self._PROMPT_RE.match(ln):
                return ScreenAnalysis(
                    status=ScreenStatus.IDLE,
                    prompt_line=idx,
                )

        return ScreenAnalysis(status=ScreenStatus.UNKNOWN)


class CodexScreenAnalyzer(ScreenAnalyzer):
    """Understands Codex CLI's Ratatui-based interactive TUI."""

    _PROMPT_RE = re.compile(r'^\s*(?:\u203a|codex>|>\s)')
    _BUSY_RE = re.compile(
        r'(esc to interrupt|working\b|running\b|thinking\b|executing\b)',
        re.IGNORECASE,
    )
    _PERM_HEADER_RE = re.compile(
        r'(allow command|approve (?:command|patch|action)|would you like to (?:run|apply)|approval required)',
        re.IGNORECASE,
    )

    def analyze(self, snapshot: ScreenSnapshot) -> ScreenAnalysis:
        lines = snapshot.lines
        non_empty = [(i, ln) for i, ln in enumerate(lines) if ln.strip()]
        if not non_empty:
            return ScreenAnalysis(status=ScreenStatus.STARTING)

        # 1. Permission / approval modal.
        perm_idx: int | None = None
        for idx, ln in non_empty[-20:]:
            if self._PERM_HEADER_RE.search(ln):
                perm_idx = idx
                break

        if perm_idx is not None:
            window = [ln for ln in lines[perm_idx:min(len(lines), perm_idx + 12)] if ln.strip()]
            choices = _extract_numbered_choices(window)
            if not choices and any(_YN_PROMPT_RE.search(ln) for ln in window):
                choices = [
                    ScreenPermissionChoice(option_id='allow', label='Yes (y)', key='y', kind='allow_once'),
                    ScreenPermissionChoice(option_id='always', label='Always (a)', key='a', kind='allow_always'),
                    ScreenPermissionChoice(option_id='deny', label='No (n)', key='n', kind='reject_once'),
                ]
            if choices:
                title = window[0].strip()
                body_lines = [ln.strip() for ln in window[1:] if not _NUMBERED_CHOICE_RE.match(ln)]
                body = '\n'.join(body_lines).strip() or None
                fp = _fingerprint(title + '\n' + (body or ''))
                return ScreenAnalysis(
                    status=ScreenStatus.WAITING_PERMISSION,
                    permission=ScreenPermissionPrompt(
                        title=title,
                        body=body,
                        choices=tuple(choices),
                        fingerprint=fp,
                    ),
                )

        # 2. Busy / streaming state.
        for _idx, ln in non_empty[-10:]:
            if self._BUSY_RE.search(ln) or _SPINNER_RE.search(ln):
                return ScreenAnalysis(
                    status=ScreenStatus.BUSY,
                    status_text=ln.strip(),
                )

        # 3. Idle prompt.
        for idx, ln in reversed(non_empty[-8:]):
            if self._PROMPT_RE.match(ln):
                return ScreenAnalysis(
                    status=ScreenStatus.IDLE,
                    prompt_line=idx,
                )

        return ScreenAnalysis(status=ScreenStatus.UNKNOWN)


class GenericTuiScreenAnalyzer(ScreenAnalyzer):
    """
    Configurable heuristic analyzer for arbitrary blackbox TUI harnesses (pi-mono, custom REPLs, third-party CLIs).
    """

    DEFAULT_PROMPT_PATTERN = r'^\s*(?:[\u276f\u203a>$%#]|>>>|[a-zA-Z0-9_.-]+>)\s*'
    DEFAULT_BUSY_PATTERN = r'(thinking\.\.\.|working\.\.\.|running\.\.\.|loading\.\.\.|esc to interrupt|streaming)'
    DEFAULT_PERMISSION_PATTERN = r'(approve|allow\b|confirm\b|proceed\?|\[y/n\]|\(y/n\))'

    def __init__(
            self,
            *,
            prompt_pattern: str | None = None,
            busy_pattern: str | None = None,
            permission_pattern: str | None = None,
    ) -> None:
        super().__init__()

        self._prompt_re = re.compile(prompt_pattern or self.DEFAULT_PROMPT_PATTERN)
        self._busy_re = re.compile(busy_pattern or self.DEFAULT_BUSY_PATTERN, re.IGNORECASE)
        self._perm_re = re.compile(permission_pattern or self.DEFAULT_PERMISSION_PATTERN, re.IGNORECASE)

    def analyze(self, snapshot: ScreenSnapshot) -> ScreenAnalysis:
        lines = snapshot.lines
        non_empty = [(i, ln) for i, ln in enumerate(lines) if ln.strip()]
        if not non_empty:
            return ScreenAnalysis(status=ScreenStatus.STARTING)

        # 1. Permission check (only if not superseded by a prompt on the final line).
        last_idx, last_ln = non_empty[-1]
        for idx, ln in reversed(non_empty[-8:]):
            if self._perm_re.search(ln) and (
                _YN_PROMPT_RE.search(ln) or
                _extract_numbered_choices(lines[idx:min(len(lines), idx + 8)])
            ):
                if idx < last_idx and self._prompt_re.match(last_ln):
                    break
                window = [x for x in lines[idx:min(len(lines), idx + 8)] if x.strip()]
                choices = _extract_numbered_choices(window)
                if not choices:
                    choices = [
                        ScreenPermissionChoice(option_id='allow', label='Yes', key='y', kind='allow_once'),
                        ScreenPermissionChoice(option_id='deny', label='No', key='n', kind='reject_once'),
                    ]
                title = ln.strip()
                return ScreenAnalysis(
                    status=ScreenStatus.WAITING_PERMISSION,
                    permission=ScreenPermissionPrompt(
                        title=title,
                        choices=tuple(choices),
                        fingerprint=_fingerprint(title),
                    ),
                )

        # 2. Busy check (recent bottom lines).
        for _idx, ln in non_empty[-3:]:
            if self._busy_re.search(ln) or _SPINNER_RE.search(ln):
                return ScreenAnalysis(
                    status=ScreenStatus.BUSY,
                    status_text=ln.strip(),
                )

        # 3. Idle prompt check.
        for idx, ln in reversed(non_empty[-6:]):
            if self._prompt_re.match(ln):
                return ScreenAnalysis(
                    status=ScreenStatus.IDLE,
                    prompt_line=idx,
                )

        return ScreenAnalysis(status=ScreenStatus.UNKNOWN)


def build_screen_analyzer(
        name: str,
        *,
        prompt_pattern: str | None = None,
        busy_pattern: str | None = None,
        permission_pattern: str | None = None,
) -> ScreenAnalyzer:
    if name == 'claude':
        return ClaudeScreenAnalyzer()
    if name == 'codex':
        return CodexScreenAnalyzer()
    return GenericTuiScreenAnalyzer(
        prompt_pattern=prompt_pattern,
        busy_pattern=busy_pattern,
        permission_pattern=permission_pattern,
    )
