import enum
import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore import marshal as msh


##


def _screen_marshal_options(cls):
    return msh.update_object_options(
        field_defaults=msh.FieldOptions(omit_if=lang.is_none),
    )(cls)


class ScreenStatus(enum.StrEnum):
    UNKNOWN = 'unknown'
    STARTING = 'starting'
    IDLE = 'idle'
    BUSY = 'busy'
    WAITING_PERMISSION = 'waiting_permission'
    ERROR = 'error'


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_screen_marshal_options
class ScreenSnapshot(lang.Final):
    rows: int
    cols: int
    lines: ta.Sequence[str]
    cursor_row: int = 0
    cursor_col: int = 0
    cursor_visible: bool = True
    in_alt_screen: bool = False
    bracketed_paste: bool = False
    title: str | None = None
    seq: int = 0

    @property
    def text(self) -> str:
        return '\n'.join(self.lines)


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_screen_marshal_options
class ScreenPermissionChoice(lang.Final):
    option_id: str
    label: str
    key: str
    kind: str = 'custom'


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_screen_marshal_options
class ScreenPermissionPrompt(lang.Final):
    title: str
    body: str | None = None
    choices: ta.Sequence[ScreenPermissionChoice] = ()
    fingerprint: str = ''


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_screen_marshal_options
class ScreenAnalysis(lang.Final):
    status: ScreenStatus
    prompt_line: int | None = None
    status_text: str | None = None
    permission: ScreenPermissionPrompt | None = None
    error_text: str | None = None
