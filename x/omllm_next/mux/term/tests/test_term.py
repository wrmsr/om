from ...types.screen import ScreenSnapshot
from ...types.screen import ScreenStatus
from ..analyzers import ClaudeScreenAnalyzer
from ..analyzers import CodexScreenAnalyzer
from ..analyzers import GenericTuiScreenAnalyzer
from ..diff import extract_turn_output
from ..emulator import TerminalEmulator


##


def test_emulator_scroll_regions_and_reverse_index():
    emu = TerminalEmulator(rows=5, cols=20)
    emu.feed('HEADER\r\n')
    emu.feed('L1\r\nL2\r\nL3\r\n')
    emu.feed('FOOTER')

    # Set scroll region to rows 2..4 (1-based) -> 0-based rows 1..3
    emu.feed('\x1b[2;4r')
    emu.feed('\x1b[4;1H')  # Bottom of scroll region
    emu.feed('\nL4')

    lines = emu.screen_lines()
    assert lines[0] == 'HEADER'
    assert lines[1] == 'L2'
    assert lines[2] == 'L3'
    assert lines[3] == 'L4'
    assert lines[4] == 'FOOTER'

    # Reverse index at top of region pushes down
    emu.feed('\x1b[2;1H\x1bML1_BACK')
    lines = emu.screen_lines()
    assert lines[0] == 'HEADER'
    assert lines[1] == 'L1_BACK'
    assert lines[2] == 'L2'
    assert lines[3] == 'L3'
    assert lines[4] == 'FOOTER'


def test_emulator_alt_screen_sync_output_and_bracketed_paste():
    emu = TerminalEmulator(rows=4, cols=20)
    emu.feed('main line 1\r\nmain line 2')
    assert not emu.in_alt_screen
    assert not emu.bracketed_paste

    # Enable bracketed paste and enter alt screen
    emu.feed('\x1b[?2004h\x1b[?1049h')
    snap_alt = emu.snapshot(prefer_settled=False)
    assert snap_alt.bracketed_paste
    assert snap_alt.in_alt_screen
    emu.feed('\x1b[1;1HAlt View')
    assert emu.screen_lines()[0] == 'Alt View'

    # Synchronized output holds pre-sync snapshot until ?2026l
    emu.feed('\x1b[?2026h\x1b[2J\x1b[1;1HPartial')
    assert bool(emu.in_sync_output)
    assert emu.snapshot(prefer_settled=True).lines[0] == 'Alt View'
    assert emu.snapshot(prefer_settled=False).lines[0] == 'Partial'

    emu.feed(' Done\x1b[?2026l')
    assert not bool(emu.in_sync_output)
    assert emu.snapshot(prefer_settled=True).lines[0] == 'Partial Done'

    # Exit alt screen restores main screen
    emu.feed('\x1b[?1049l')
    assert not emu.snapshot(prefer_settled=False).in_alt_screen
    assert emu.screen_lines()[0] == 'main line 1'
    assert emu.screen_lines()[1] == 'main line 2'


def test_emulator_utf8_split_bytes_wide_chars_sgr_and_osc():
    emu = TerminalEmulator(rows=3, cols=16)
    # Feed split UTF-8 bytes for CJK wide chars and OSC title
    raw = '\x1b]2;My Agent\x07\x1b[1;7;38;2;10;20;30mHi \u4e2d\u6587\x1b[0m'.encode()
    emu.feed(raw[:10])
    emu.feed(raw[10:25])
    emu.feed(raw[25:])

    assert emu.title == 'My Agent'
    assert emu.screen_lines()[0] == 'Hi \u4e2d\u6587'
    assert emu.cell(0, 0).bold
    assert emu.cell(0, 0).reverse
    assert emu.cell(0, 0).fg == ('rgb', 10, 20, 30)
    assert emu.row_has_reverse(0)
    assert emu.cell(0, 3).width == 2
    assert emu.cell(0, 4).width == 0

    # Resize shrinks & expands cleanly
    emu.resize(5, 8)
    assert emu.rows == 5
    assert emu.cols == 8
    assert emu.screen_lines()[0] == 'Hi \u4e2d\u6587'


def test_screen_analyzers():
    claude = ClaudeScreenAnalyzer()

    idle = claude.analyze(ScreenSnapshot(rows=5, cols=40, lines=('', 'Ready.', '\u276f ', '')))
    assert idle.status == ScreenStatus.IDLE
    assert idle.prompt_line == 2

    busy = claude.analyze(ScreenSnapshot(rows=5, cols=40, lines=('', '\u280b Thinking... (esc to interrupt)', '')))
    assert busy.status == ScreenStatus.BUSY

    perm = claude.analyze(ScreenSnapshot(rows=8, cols=60, lines=(
        'Do you want to run bash command?',
        '  pytest -q',
        '  1. Yes',
        '  2. Yes, and don\'t ask again',
        '  3. No',
    )))
    assert perm.status == ScreenStatus.WAITING_PERMISSION
    assert perm.permission is not None
    assert [c.key for c in perm.permission.choices] == ['1', '2', '3']
    assert perm.permission.choices[0].kind == 'allow_once'
    assert perm.permission.choices[1].kind == 'allow_always'
    assert perm.permission.choices[2].kind == 'reject_once'

    codex = CodexScreenAnalyzer()
    c_idle = codex.analyze(ScreenSnapshot(rows=4, cols=40, lines=('OpenAI Codex', '\u203a ')))
    assert c_idle.status == ScreenStatus.IDLE

    c_perm = codex.analyze(ScreenSnapshot(rows=6, cols=60, lines=(
        'Allow command: rm -rf build',
        'Confirm? [y/n/a]',
    )))
    assert c_perm.status == ScreenStatus.WAITING_PERMISSION
    assert c_perm.permission is not None
    assert len(c_perm.permission.choices) == 3

    generic = GenericTuiScreenAnalyzer()
    g_idle = generic.analyze(ScreenSnapshot(rows=3, cols=40, lines=('blackbox ready', 'agent> ')))
    assert g_idle.status == ScreenStatus.IDLE


def test_extract_turn_output():
    before = ['Welcome to Blackbox', 'agent> ']
    after = [
        'Welcome to Blackbox',
        'agent> explain fizzbuzz',
        '----------------',
        'FizzBuzz prints Fizz for multiples of 3',
        'and Buzz for multiples of 5.',
        '----------------',
        'agent> ',
    ]
    # Trim trailing prompt line from after before diffing
    out = extract_turn_output(before_lines=before, after_lines=after[:-1], prompt_text='explain fizzbuzz')
    assert 'FizzBuzz prints Fizz' in out
    assert 'explain fizzbuzz' not in out
    assert '----' not in out
