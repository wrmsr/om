"""
Modern VT100/xterm terminal emulator tailored for understanding (scraping & analyzing) interactive coding agent TUIs
such as Claude Code (Ink), Codex CLI (Ratatui), pi-mono, and arbitrary blackbox terminal apps.

Models:
 - Incremental UTF-8 decoding with wide-character (CJK/emoji) & zero-width combining handling via `omcore.text.widths`
 - Full CSI cursor motion, erase (ED/EL/ECH), insert/delete chars & lines (ICH/DCH/IL/DL), scroll up/down (SU/SD)
 - Scroll regions (DECSTBM `CSI top;bottom r`), origin mode (`?6`), IND (`ESC D`), NEL (`ESC E`), RI (`ESC M`)
 - Cursor save/restore (DECSC/DECRC `ESC 7/8` and `CSI s/u`), autowrap (`?7`), cursor visibility (`?25`)
 - Alternate screen buffer (`?47`, `?1047`, `?1049`) with main-screen save/restore
 - Bracketed paste mode tracking (`?2004`) so drivers know whether multiline paste escapes are supported
 - Synchronized output tracking (`?2026`) so scrapers can avoid inspecting half-painted frames
 - OSC window title (`OSC 0`/`OSC 2`) and clean swallowing of DCS/APC/PM/SOS/OSC 8 hyperlinks
 - Full SGR attributes & colors (named 16, 256-indexed, 24-bit RGB, both semicolon and colon subparam forms)
 - Dynamic `resize(rows, cols)` and immutable `ScreenSnapshot` extraction
"""
import codecs
import collections
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang
from omcore.text.widths import char_width

from ..types.screen import ScreenSnapshot


CellColor: ta.TypeAlias = tuple[str, int] | tuple[str, int, int, int] | None


##


@ta.final
@dc.dataclass(frozen=True)
class TermCell(lang.Final):
    char: str = ' '
    width: int = 1
    fg: CellColor = None
    bg: CellColor = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    blink: bool = False
    reverse: bool = False
    strike: bool = False
    hidden: bool = False


BLANK_CELL = TermCell()
WIDE_CONT_CELL = TermCell(char='', width=0)


@ta.final
@dc.dataclass(frozen=True)
class _SavedCursor(lang.Final):
    row: int
    col: int
    attrs: TermCell
    wrap_pending: bool
    origin_mode: bool


@ta.final
@dc.dataclass(frozen=True)
class _SavedMainScreen(lang.Final):
    grid: list[list[TermCell]]
    cursor_row: int
    cursor_col: int
    wrap_pending: bool
    scroll_top: int
    scroll_bottom: int
    origin_mode: bool


class TerminalEmulator:
    def __init__(
            self,
            rows: int = 40,
            cols: int = 120,
            *,
            max_scrollback: int = 4_000,
    ) -> None:
        super().__init__()

        check.arg(rows > 0 and cols > 0)
        check.arg(max_scrollback >= 0)

        self._rows = rows
        self._cols = cols
        self._max_scrollback = max_scrollback

        self._grid: list[list[TermCell]] = [self._blank_row() for _ in range(rows)]
        self._scrollback: collections.deque[list[TermCell]] = collections.deque(maxlen=max_scrollback)
        self._scrollback_total = 0

        self._cursor_row = 0
        self._cursor_col = 0
        self._wrap_pending = False

        self._scroll_top = 0
        self._scroll_bottom = rows - 1

        self._attrs = BLANK_CELL
        self._autowrap = True
        self._origin_mode = False
        self._cursor_visible = True
        self._bracketed_paste = False
        self._sync_output = False
        self._in_alt_screen = False
        self._title: str | None = None
        self._bells = 0
        self._seq = 0

        self._saved_cursor: _SavedCursor | None = None
        self._saved_main: _SavedMainScreen | None = None
        self._settled_snapshot: ScreenSnapshot | None = None

        self._utf8_decoder = codecs.getincrementaldecoder('utf-8')('replace')
        self._state: ta.Literal['ground', 'esc', 'esc_inter', 'csi', 'osc', 'osc_esc', 'st_str', 'st_esc'] = 'ground'
        self._buf: list[str] = []

    def _blank_row(self, cols: int | None = None) -> list[TermCell]:
        return [BLANK_CELL] * (self._cols if cols is None else cols)

    ##
    # Properties & introspection

    @property
    def rows(self) -> int:
        return self._rows

    @property
    def cols(self) -> int:
        return self._cols

    @property
    def cursor_row(self) -> int:
        return self._cursor_row

    @property
    def cursor_col(self) -> int:
        return self._cursor_col

    @property
    def cursor_visible(self) -> bool:
        return self._cursor_visible

    @property
    def in_alt_screen(self) -> bool:
        return self._in_alt_screen

    @property
    def bracketed_paste(self) -> bool:
        return self._bracketed_paste

    @property
    def in_sync_output(self) -> bool:
        return self._sync_output

    @property
    def title(self) -> str | None:
        return self._title

    @property
    def bells(self) -> int:
        return self._bells

    @property
    def seq(self) -> int:
        return self._seq

    @property
    def scrollback_total(self) -> int:
        return self._scrollback_total

    def cell(self, row: int, col: int) -> TermCell:
        return self._grid[row][col]

    @staticmethod
    def _row_to_str(row: ta.Sequence[TermCell], *, no_rstrip: bool = False) -> str:
        s = ''.join(c.char for c in row if c.width > 0)
        return s if no_rstrip else s.rstrip(' ')

    def screen_lines(self, *, no_rstrip: bool = False) -> list[str]:
        return [self._row_to_str(r, no_rstrip=no_rstrip) for r in self._grid]

    def scrollback_lines(self, *, no_rstrip: bool = False, limit: int | None = None) -> list[str]:
        rows = list(self._scrollback)
        if limit is not None and limit >= 0:
            rows = rows[-limit:] if limit > 0 else []
        return [self._row_to_str(r, no_rstrip=no_rstrip) for r in rows]

    def all_lines(self, *, no_rstrip: bool = False) -> list[str]:
        return self.scrollback_lines(no_rstrip=no_rstrip) + self.screen_lines(no_rstrip=no_rstrip)

    def row_has_reverse(self, row: int) -> bool:
        if row < 0 or row >= self._rows:
            return False
        return any(c.reverse and c.char.strip() for c in self._grid[row])

    def snapshot(self, *, prefer_settled: bool = True) -> ScreenSnapshot:
        """
        Capture an immutable `ScreenSnapshot`.

        When `prefer_settled=True` and the TUI is mid-synchronized-update (`?2026h`), returns the last pre-sync frame
        if available so callers never observe a half-painted repaint.
        """

        if prefer_settled and self._sync_output and self._settled_snapshot is not None:
            return self._settled_snapshot

        return ScreenSnapshot(
            rows=self._rows,
            cols=self._cols,
            lines=tuple(self.screen_lines()),
            cursor_row=self._cursor_row,
            cursor_col=self._cursor_col,
            cursor_visible=self._cursor_visible,
            in_alt_screen=self._in_alt_screen,
            bracketed_paste=self._bracketed_paste,
            title=self._title,
            seq=self._seq,
        )

    ##
    # Resize & reset

    def resize(self, rows: int, cols: int) -> None:
        check.arg(rows > 0 and cols > 0)
        if rows == self._rows and cols == self._cols:
            return

        new_grid: list[list[TermCell]] = []
        for r in range(rows):
            if r < len(self._grid):
                old_row = self._grid[r]
                if cols <= len(old_row):
                    trimmed = list(old_row[:cols])
                    # Do not leave a dangling wide char half at the right edge.
                    if cols > 0 and trimmed[-1].width == 2:
                        trimmed[-1] = BLANK_CELL
                    new_grid.append(trimmed)
                else:
                    new_grid.append(list(old_row) + [BLANK_CELL] * (cols - len(old_row)))
            else:
                new_grid.append(self._blank_row(cols))

        self._rows = rows
        self._cols = cols
        self._grid = new_grid
        self._scroll_top = 0
        self._scroll_bottom = rows - 1
        self._cursor_row = min(self._cursor_row, rows - 1)
        self._cursor_col = min(self._cursor_col, cols - 1)
        self._wrap_pending = False
        self._seq += 1

    def reset(self) -> None:
        self._grid = [self._blank_row() for _ in range(self._rows)]
        self._cursor_row = 0
        self._cursor_col = 0
        self._wrap_pending = False
        self._scroll_top = 0
        self._scroll_bottom = self._rows - 1
        self._attrs = BLANK_CELL
        self._autowrap = True
        self._origin_mode = False
        self._cursor_visible = True
        self._bracketed_paste = False
        self._sync_output = False
        self._in_alt_screen = False
        self._saved_cursor = None
        self._saved_main = None
        self._settled_snapshot = None
        self._state = 'ground'
        self._buf.clear()
        self._seq += 1

    ##
    # Feeding input

    def feed(self, data: str | bytes) -> None:
        text = self._utf8_decoder.decode(data) if isinstance(data, bytes) else data
        if not text:
            return

        for ch in text:
            self._feed_char(ch)

        self._seq += 1
        if not self._sync_output:
            self._settled_snapshot = self.snapshot(prefer_settled=False)

    def _feed_char(self, ch: str) -> None:
        st = self._state

        if st == 'ground':
            if ch == '\x1b':
                self._state = 'esc'
                self._buf.clear()
            elif ch == '\r':
                self._cursor_col = 0
                self._wrap_pending = False
            elif ch in ('\n', '\x0b', '\x0c'):
                self._linefeed()
            elif ch == '\b':
                self._wrap_pending = False
                if self._cursor_col > 0:
                    self._cursor_col -= 1
            elif ch == '\t':
                self._wrap_pending = False
                next_tab = ((self._cursor_col // 8) + 1) * 8
                self._cursor_col = min(next_tab, self._cols - 1)
            elif ch == '\x07':
                self._bells += 1
            elif ord(ch) < 0x20 or ch == '\x7f':
                # Ignore other C0 controls & DEL.
                pass
            else:
                self._put_char(ch)
            return

        if st == 'esc':
            if ch == '[':
                self._state = 'csi'
                self._buf.clear()
            elif ch == ']':
                self._state = 'osc'
                self._buf.clear()
            elif ch in ('P', 'X', '^', '_'):
                # DCS, SOS, PM, APC: consume until ST (ESC \).
                self._state = 'st_str'
                self._buf.clear()
            elif ch in ('(', ')', '*', '+', '#', '%'):
                # Character set / DEC line attributes: consume one following designator byte.
                self._state = 'esc_inter'
            elif ch == '7':
                self._save_cursor()
                self._state = 'ground'
            elif ch == '8':
                self._restore_cursor()
                self._state = 'ground'
            elif ch == 'D':
                self._index()
                self._state = 'ground'
            elif ch == 'E':
                self._cursor_col = 0
                self._index()
                self._state = 'ground'
            elif ch == 'M':
                self._reverse_index()
                self._state = 'ground'
            elif ch == 'c':
                self.reset()
            else:
                self._state = 'ground'
            return

        if st == 'esc_inter':
            self._state = 'ground'
            return

        if st == 'csi':
            o = ord(ch)
            if 0x40 <= o <= 0x7E:
                self._dispatch_csi(''.join(self._buf), ch)
                self._buf.clear()
                self._state = 'ground'
            elif ch == '\x1b':
                self._buf.clear()
                self._state = 'esc'
            elif o >= 0x20:
                if len(self._buf) < 256:
                    self._buf.append(ch)
            return

        if st == 'osc':
            if ch == '\x07':
                self._dispatch_osc(''.join(self._buf))
                self._buf.clear()
                self._state = 'ground'
            elif ch == '\x1b':
                self._state = 'osc_esc'
            elif len(self._buf) < 4096:
                self._buf.append(ch)
            return

        if st == 'osc_esc':
            if ch == '\\':
                self._dispatch_osc(''.join(self._buf))
                self._buf.clear()
                self._state = 'ground'
            else:
                self._buf.clear()
                self._state = 'ground'
            return

        if st == 'st_str':
            if ch == '\x1b':
                self._state = 'st_esc'
            return

        if st == 'st_esc':
            if ch == '\\':
                self._state = 'ground'
            elif ch != '\x1b':
                self._state = 'st_str'

    ##
    # Character placement & scrolling

    def _put_char(self, ch: str) -> None:
        w = char_width(ch)
        if w <= 0:
            # Combining mark: attach to previous cell if available.
            if self._cursor_col > 0:
                col = self._cursor_col - 1
                prev = self._grid[self._cursor_row][col]
                if prev.width == 0 and col > 0:
                    col -= 1
                    prev = self._grid[self._cursor_row][col]
                if prev.width > 0:
                    self._grid[self._cursor_row][col] = dc.replace(prev, char=prev.char + ch)
            return

        if self._wrap_pending:
            if self._autowrap:
                self._cursor_col = 0
                self._linefeed()
            else:
                self._wrap_pending = False

        if w == 2 and self._cursor_col == self._cols - 1:
            if self._autowrap:
                self._grid[self._cursor_row][self._cursor_col] = BLANK_CELL
                self._cursor_col = 0
                self._linefeed()
            else:
                return

        row = self._grid[self._cursor_row]
        self._clear_wide_overlap(row, self._cursor_col)
        if w == 2 and self._cursor_col + 1 < self._cols:
            self._clear_wide_overlap(row, self._cursor_col + 1)

        cell = dc.replace(self._attrs, char=ch, width=w)
        row[self._cursor_col] = cell
        if w == 2 and self._cursor_col + 1 < self._cols:
            row[self._cursor_col + 1] = WIDE_CONT_CELL

        next_col = self._cursor_col + w
        if next_col >= self._cols:
            self._cursor_col = self._cols - 1
            self._wrap_pending = self._autowrap
        else:
            self._cursor_col = next_col
            self._wrap_pending = False

    def _clear_wide_overlap(self, row: list[TermCell], col: int) -> None:
        cur = row[col]
        if cur.width == 0 and col > 0 and row[col - 1].width == 2:
            row[col - 1] = BLANK_CELL
            row[col] = BLANK_CELL
        elif cur.width == 2 and col + 1 < self._cols:
            row[col + 1] = BLANK_CELL

    def _scroll_up(self, count: int = 1, *, top: int | None = None, bottom: int | None = None) -> None:
        t = self._scroll_top if top is None else top
        b = self._scroll_bottom if bottom is None else bottom
        n = min(max(count, 1), b - t + 1)

        for _ in range(n):
            removed = self._grid.pop(t)
            if not self._in_alt_screen and t == 0 and b == self._rows - 1 and self._max_scrollback > 0:
                self._scrollback.append(removed)
                self._scrollback_total += 1
            self._grid.insert(b, self._blank_row())

    def _scroll_down(self, count: int = 1, *, top: int | None = None, bottom: int | None = None) -> None:
        t = self._scroll_top if top is None else top
        b = self._scroll_bottom if bottom is None else bottom
        n = min(max(count, 1), b - t + 1)

        for _ in range(n):
            self._grid.pop(b)
            self._grid.insert(t, self._blank_row())

    def _linefeed(self) -> None:
        self._wrap_pending = False
        if self._cursor_row == self._scroll_bottom:
            self._scroll_up(1)
        elif self._cursor_row < self._rows - 1:
            self._cursor_row += 1

    def _index(self) -> None:
        self._linefeed()

    def _reverse_index(self) -> None:
        self._wrap_pending = False
        if self._cursor_row == self._scroll_top:
            self._scroll_down(1)
        elif self._cursor_row > 0:
            self._cursor_row -= 1

    def _save_cursor(self) -> None:
        self._saved_cursor = _SavedCursor(
            row=self._cursor_row,
            col=self._cursor_col,
            attrs=self._attrs,
            wrap_pending=self._wrap_pending,
            origin_mode=self._origin_mode,
        )

    def _restore_cursor(self) -> None:
        if (sc := self._saved_cursor) is None:
            return
        self._cursor_row = min(sc.row, self._rows - 1)
        self._cursor_col = min(sc.col, self._cols - 1)
        self._attrs = sc.attrs
        self._wrap_pending = sc.wrap_pending
        self._origin_mode = sc.origin_mode

    ##
    # CSI & OSC dispatch

    @staticmethod
    def _parse_params(raw: str) -> list[int]:
        if not raw:
            return []
        out: list[int] = []
        for part in raw.split(';'):
            # Strip colon subparameters if any (SGR handles them separately).
            head = part.split(':', 1)[0]
            if not head:
                out.append(0)
            else:
                try:
                    out.append(int(head))
                except ValueError:
                    out.append(0)
        return out

    def _dispatch_osc(self, body: str) -> None:
        cmd, sep, payload = body.partition(';')
        if sep and cmd in ('0', '2'):
            self._title = payload

    def _dispatch_csi(self, raw_params: str, final: str) -> None:
        if raw_params.startswith('?'):
            self._dispatch_dec_private(raw_params[1:], final)
            return

        if raw_params.startswith(('>', '<', '=', '!')):
            # Kitty keyboard / secondary DA / etc.: ignore cleanly.
            return

        if final == 'm':
            self._apply_sgr(raw_params)
            return

        params = self._parse_params(raw_params)
        p0 = params[0] if params else 0
        p1 = params[1] if len(params) > 1 else 0

        if final == 'A':  # CUU
            n = max(p0, 1)
            self._wrap_pending = False
            limit = self._scroll_top if self._cursor_row >= self._scroll_top else 0
            self._cursor_row = max(limit, self._cursor_row - n)

        elif final == 'B':  # CUD
            n = max(p0, 1)
            self._wrap_pending = False
            limit = self._scroll_bottom if self._cursor_row <= self._scroll_bottom else self._rows - 1
            self._cursor_row = min(limit, self._cursor_row + n)

        elif final == 'C':  # CUF
            n = max(p0, 1)
            self._wrap_pending = False
            self._cursor_col = min(self._cols - 1, self._cursor_col + n)

        elif final == 'D':  # CUB
            n = max(p0, 1)
            self._wrap_pending = False
            self._cursor_col = max(0, self._cursor_col - n)

        elif final == 'E':  # CNL
            n = max(p0, 1)
            self._wrap_pending = False
            self._cursor_row = min(self._rows - 1, self._cursor_row + n)
            self._cursor_col = 0

        elif final == 'F':  # CPL
            n = max(p0, 1)
            self._wrap_pending = False
            self._cursor_row = max(0, self._cursor_row - n)
            self._cursor_col = 0

        elif final in ('G', '`'):  # CHA / HPA
            self._wrap_pending = False
            self._cursor_col = max(0, min(self._cols - 1, max(p0, 1) - 1))

        elif final == 'd':  # VPA
            self._wrap_pending = False
            base = self._scroll_top if self._origin_mode else 0
            limit = self._scroll_bottom if self._origin_mode else self._rows - 1
            self._cursor_row = max(base, min(limit, base + max(p0, 1) - 1))

        elif final in ('H', 'f'):  # CUP / HVP
            self._wrap_pending = False
            base = self._scroll_top if self._origin_mode else 0
            limit = self._scroll_bottom if self._origin_mode else self._rows - 1
            self._cursor_row = max(base, min(limit, base + max(p0, 1) - 1))
            self._cursor_col = max(0, min(self._cols - 1, max(p1, 1) - 1))

        elif final == 'J':  # ED
            self._erase_display(p0)

        elif final == 'K':  # EL
            self._erase_line(p0)

        elif final == 'X':  # ECH
            n = max(p0, 1)
            row = self._grid[self._cursor_row]
            end = min(self._cols, self._cursor_col + n)
            for c in range(self._cursor_col, end):
                row[c] = BLANK_CELL

        elif final == 'L':  # IL (insert lines)
            if self._scroll_top <= self._cursor_row <= self._scroll_bottom:
                self._scroll_down(max(p0, 1), top=self._cursor_row, bottom=self._scroll_bottom)

        elif final == 'M':  # DL (delete lines)
            if self._scroll_top <= self._cursor_row <= self._scroll_bottom:
                self._scroll_up(max(p0, 1), top=self._cursor_row, bottom=self._scroll_bottom)

        elif final == '@':  # ICH (insert blank chars)
            n = min(max(p0, 1), self._cols - self._cursor_col)
            row = self._grid[self._cursor_row]
            row[self._cursor_col:] = ([BLANK_CELL] * n) + row[self._cursor_col:self._cols - n]

        elif final == 'P':  # DCH (delete chars)
            n = min(max(p0, 1), self._cols - self._cursor_col)
            row = self._grid[self._cursor_row]
            row[self._cursor_col:] = row[self._cursor_col + n:] + ([BLANK_CELL] * n)

        elif final == 'S':  # SU (scroll up)
            self._scroll_up(max(p0, 1))

        elif final == 'T':  # SD (scroll down)
            self._scroll_down(max(p0, 1))

        elif final == 'r':  # DECSTBM (set scroll region)
            top = (max(p0, 1) - 1) if p0 > 0 else 0
            bottom = (min(p1, self._rows) - 1) if p1 > 0 else (self._rows - 1)
            if 0 <= top < bottom < self._rows:
                self._scroll_top = top
                self._scroll_bottom = bottom
            else:
                self._scroll_top = 0
                self._scroll_bottom = self._rows - 1
            self._cursor_row = self._scroll_top if self._origin_mode else 0
            self._cursor_col = 0
            self._wrap_pending = False

        elif final == 's':
            self._save_cursor()

        elif final == 'u':
            self._restore_cursor()

    def _dispatch_dec_private(self, raw_params: str, final: str) -> None:
        if final not in ('h', 'l'):
            return
        enabled = final == 'h'
        for mode in self._parse_params(raw_params):
            if mode == 6:  # DECOM
                self._origin_mode = enabled
                self._cursor_row = self._scroll_top if enabled else 0
                self._cursor_col = 0
                self._wrap_pending = False
            elif mode == 7:  # DECAWM
                self._autowrap = enabled
                if not enabled:
                    self._wrap_pending = False
            elif mode == 25:  # DECTCEM
                self._cursor_visible = enabled
            elif mode in (47, 1047, 1049):  # Alt screen
                if enabled:
                    self._enter_alt_screen(save_cursor=(mode == 1049))
                else:
                    self._exit_alt_screen(restore_cursor=(mode == 1049))
            elif mode == 2004:  # Bracketed paste
                self._bracketed_paste = enabled
            elif mode == 2026:  # Synchronized output
                if enabled and not self._sync_output:
                    self._settled_snapshot = self.snapshot(prefer_settled=False)
                self._sync_output = enabled
                if not enabled:
                    self._settled_snapshot = self.snapshot(prefer_settled=False)

    def _enter_alt_screen(self, *, save_cursor: bool) -> None:
        if self._in_alt_screen:
            return
        if save_cursor:
            self._save_cursor()
        self._saved_main = _SavedMainScreen(
            grid=[list(r) for r in self._grid],
            cursor_row=self._cursor_row,
            cursor_col=self._cursor_col,
            wrap_pending=self._wrap_pending,
            scroll_top=self._scroll_top,
            scroll_bottom=self._scroll_bottom,
            origin_mode=self._origin_mode,
        )
        self._in_alt_screen = True
        self._grid = [self._blank_row() for _ in range(self._rows)]
        self._cursor_row = 0
        self._cursor_col = 0
        self._wrap_pending = False
        self._scroll_top = 0
        self._scroll_bottom = self._rows - 1

    def _exit_alt_screen(self, *, restore_cursor: bool) -> None:
        if not self._in_alt_screen:
            return
        self._in_alt_screen = False
        if (saved := self._saved_main) is not None:
            self._saved_main = None
            self._grid = saved.grid
            # Adapt if resized while in alt screen.
            if len(self._grid) != self._rows or (self._grid and len(self._grid[0]) != self._cols):
                old_rows, old_cols = len(self._grid), len(self._grid[0]) if self._grid else self._cols
                cur_rows, cur_cols = self._rows, self._cols
                self._rows, self._cols = old_rows, old_cols
                self.resize(cur_rows, cur_cols)
            self._cursor_row = min(saved.cursor_row, self._rows - 1)
            self._cursor_col = min(saved.cursor_col, self._cols - 1)
            self._wrap_pending = saved.wrap_pending
            self._scroll_top = min(saved.scroll_top, self._rows - 1)
            self._scroll_bottom = min(saved.scroll_bottom, self._rows - 1)
            self._origin_mode = saved.origin_mode
        if restore_cursor:
            self._restore_cursor()

    def _erase_display(self, mode: int) -> None:
        if mode == 0:
            row = self._grid[self._cursor_row]
            for c in range(self._cursor_col, self._cols):
                row[c] = BLANK_CELL
            for r in range(self._cursor_row + 1, self._rows):
                self._grid[r] = self._blank_row()
        elif mode == 1:
            for r in range(self._cursor_row):
                self._grid[r] = self._blank_row()
            row = self._grid[self._cursor_row]
            for c in range(self._cursor_col + 1):
                row[c] = BLANK_CELL
        elif mode == 2:
            self._grid = [self._blank_row() for _ in range(self._rows)]
        elif mode == 3:
            self._scrollback.clear()

    def _erase_line(self, mode: int) -> None:
        row = self._grid[self._cursor_row]
        if mode == 0:
            for c in range(self._cursor_col, self._cols):
                row[c] = BLANK_CELL
        elif mode == 1:
            for c in range(self._cursor_col + 1):
                row[c] = BLANK_CELL
        elif mode == 2:
            self._grid[self._cursor_row] = self._blank_row()

    def _apply_sgr(self, raw_params: str) -> None:
        if not raw_params:
            self._attrs = BLANK_CELL
            return

        # Flatten colon-separated extended colors (e.g. 38:2::r:g:b) alongside standard semicolons.
        tokens: list[int] = []
        for part in raw_params.split(';'):
            if ':' in part:
                sub = part.split(':')
                if sub[0] in ('38', '48') and len(sub) >= 3:
                    if sub[1] == '5':
                        tokens.extend([int(sub[0]), 5, int(sub[2] or '0')])
                    elif sub[1] == '2':
                        # 38:2:colorspace:r:g:b or 38:2:r:g:b
                        rgb = sub[3:6] if len(sub) >= 6 else sub[2:5]
                        if len(rgb) == 3:
                            tokens.extend([int(sub[0]), 2, int(rgb[0] or '0'), int(rgb[1] or '0'), int(rgb[2] or '0')])
                else:
                    try:
                        tokens.append(int(sub[0] or '0'))
                    except ValueError:
                        pass
            else:
                try:
                    tokens.append(int(part or '0'))
                except ValueError:
                    pass

        attrs = self._attrs
        i = 0
        n = len(tokens)
        while i < n:
            code = tokens[i]
            if code == 0:
                attrs = BLANK_CELL
            elif code == 1:
                attrs = dc.replace(attrs, bold=True)
            elif code == 2:
                attrs = dc.replace(attrs, dim=True)
            elif code == 3:
                attrs = dc.replace(attrs, italic=True)
            elif code == 4:
                attrs = dc.replace(attrs, underline=True)
            elif code == 5:
                attrs = dc.replace(attrs, blink=True)
            elif code == 7:
                attrs = dc.replace(attrs, reverse=True)
            elif code == 8:
                attrs = dc.replace(attrs, hidden=True)
            elif code == 9:
                attrs = dc.replace(attrs, strike=True)
            elif code == 22:
                attrs = dc.replace(attrs, bold=False, dim=False)
            elif code == 23:
                attrs = dc.replace(attrs, italic=False)
            elif code == 24:
                attrs = dc.replace(attrs, underline=False)
            elif code == 25:
                attrs = dc.replace(attrs, blink=False)
            elif code == 27:
                attrs = dc.replace(attrs, reverse=False)
            elif code == 28:
                attrs = dc.replace(attrs, hidden=False)
            elif code == 29:
                attrs = dc.replace(attrs, strike=False)
            elif 30 <= code <= 37:
                attrs = dc.replace(attrs, fg=('named', code - 30))
            elif code == 39:
                attrs = dc.replace(attrs, fg=None)
            elif 40 <= code <= 47:
                attrs = dc.replace(attrs, bg=('named', code - 40))
            elif code == 49:
                attrs = dc.replace(attrs, bg=None)
            elif 90 <= code <= 97:
                attrs = dc.replace(attrs, fg=('named', code - 90 + 8))
            elif 100 <= code <= 107:
                attrs = dc.replace(attrs, bg=('named', code - 100 + 8))
            elif code in (38, 48) and i + 1 < n:
                mode = tokens[i + 1]
                color: CellColor = None
                if mode == 5 and i + 2 < n:
                    color = ('idx', tokens[i + 2])
                    i += 2
                elif mode == 2 and i + 4 < n:
                    color = ('rgb', tokens[i + 2], tokens[i + 3], tokens[i + 4])
                    i += 4
                if color is not None:
                    if code == 38:
                        attrs = dc.replace(attrs, fg=color)
                    else:
                        attrs = dc.replace(attrs, bg=color)
            i += 1

        self._attrs = attrs
