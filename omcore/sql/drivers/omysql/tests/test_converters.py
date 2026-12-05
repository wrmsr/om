# ruff: noqa: DTZ001
import datetime
import decimal

import pytest

from .. import converters
from ..constants import SERVER_STATUS
from ..core.sync import SyncConnection
from ..errors import ProgrammingError


def test_escape_string():
    assert converters.escape_string('foo\nbar') == 'foo\\nbar'


def test_convert_datetime():
    expected = datetime.datetime(2007, 2, 24, 23, 6, 20)
    dt = converters.convert_datetime('2007-02-24 23:06:20')
    assert dt == expected


def test_convert_datetime_with_fsp():
    expected = datetime.datetime(2007, 2, 24, 23, 6, 20, 511581)
    dt = converters.convert_datetime('2007-02-24 23:06:20.511581')
    assert dt == expected


def test_convert_datetime_rejects_non_dot_fraction():
    raw = '2007-02-24 23:06:20X511581'
    assert converters.convert_datetime(raw) == raw


def _check_convert_timedelta(*, with_negate=False, with_fsp=False):
    d = {'hours': 789, 'minutes': 12, 'seconds': 34}
    s = '%(hours)s:%(minutes)s:%(seconds)s' % d  # noqa
    if with_fsp:
        d['microseconds'] = 511581
        s += '.%(microseconds)s' % d  # noqa

    expected = datetime.timedelta(**d)
    if with_negate:
        expected = -expected
        s = '-' + s

    tdelta = converters.convert_timedelta(s)
    assert tdelta == expected


def test_convert_timedelta():
    _check_convert_timedelta(with_negate=False, with_fsp=False)
    _check_convert_timedelta(with_negate=True, with_fsp=False)


def test_convert_timedelta_with_fsp():
    _check_convert_timedelta(with_negate=False, with_fsp=True)
    _check_convert_timedelta(with_negate=True, with_fsp=True)


def test_convert_timedelta_rejects_non_dot_fraction():
    raw = '25:06:17X511581'
    assert converters.convert_timedelta(raw) == raw


def test_escape_timedelta():
    # MySQL TIME allows negatives, and a timedelta is the registered param encoder, so a negative value must escape to
    # its real magnitude with a single leading sign - not with complemented sub-hour fields.
    cases = {
        datetime.timedelta(hours=1, minutes=30): "'01:30:00'",
        datetime.timedelta(days=1, hours=2): "'26:00:00'",
        -datetime.timedelta(minutes=30): "'-00:30:00'",
        -datetime.timedelta(hours=1, minutes=30): "'-01:30:00'",
        datetime.timedelta(seconds=83579, microseconds=51000): "'23:12:59.051000'",
        -datetime.timedelta(seconds=83579, microseconds=51000): "'-23:12:59.051000'",
    }
    for tdelta, expected in cases.items():
        assert converters.escape_timedelta(tdelta) == expected
        # The escaped literal must re-parse to the same duration.
        assert converters.convert_timedelta(converters.escape_timedelta(tdelta).strip("'")) == tdelta


def test_convert_time():
    expected = datetime.time(23, 6, 20)
    time_obj = converters.convert_time('23:06:20')
    assert time_obj == expected


def test_convert_time_with_fsp():
    expected = datetime.time(23, 6, 20, 511581)
    time_obj = converters.convert_time('23:06:20.511581')
    assert time_obj == expected


def test_convert_time_rejects_non_dot_fraction():
    raw = '23:06:20X511581'
    assert converters.convert_time(raw) == raw


def test_decimal_special_values():
    values = (
        decimal.Decimal('NaN'),
        decimal.Decimal('sNaN'),
        decimal.Decimal('Infinity'),
        decimal.Decimal('-Infinity'),
    )
    for value in values:
        with pytest.raises(ProgrammingError, match=f'{str(value).lower()} can not be used with MySQL'):
            converters.Decimal2Literal(value, None)


def test_escape_not_supported_and_deprecated_sequence():
    vals: tuple[object, ...] = ((), [], set(), frozenset(), {})
    for val in vals:
        with pytest.raises(TypeError, match=f'{type(val).__name__} can not be used as parameter'):
            converters.escape_item(val, 'utf8mb4')

    with pytest.warns(DeprecationWarning, match='escape_sequence is deprecated'):
        assert converters.escape_sequence((1, 'a'), 'utf8mb4') == "(1,'a')"


def test_connection_escape_sequence_no_backslash_escapes():
    con = SyncConnection(user='u', defer_connect=True)

    # Normal mode (backslash escapes enabled)
    assert con.escape(("foo'bar", 'foo\\bar')) == "('foo\\'bar','foo\\\\bar')"
    assert con.escape(["foo'bar", b"a'b"]) == "('foo\\'bar','a\\'b')"

    # NO_BACKSLASH_ESCAPES mode
    con._session._server_status |= SERVER_STATUS.SERVER_STATUS_NO_BACKSLASH_ESCAPES  # noqa: SLF001
    for container in (tuple, list, set, frozenset):
        escaped = con.escape(container(["foo'bar"]))
        assert escaped == "('foo''bar')"

    assert con.escape(("foo'bar", 'foo\\bar', "foo\\'bar")) == "('foo''bar','foo\\bar','foo\\''bar')"
    assert con.escape((("foo'bar", 'foo\\bar'), ('baz', 'qux'))) == "(('foo''bar','foo\\bar'),('baz','qux'))"
    assert con.escape([b"a'b"]) == "('a''b')"

    # Tuple subclasses such as time.struct_time still use their registered encoder.
    val = datetime.datetime(2012, 3, 4, 5, 6)
    assert con.escape(val.timetuple()) == "'2012-03-04 05:06:00'"
