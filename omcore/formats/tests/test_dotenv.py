# Copyright (c) 2014, Saurabh Kumar (python-dotenv), 2013, Ted Tieken (django-dotenv-rw), 2013, Jacob Kaplan-Moss
# (django-dotenv)
#
# Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
# following conditions are met:
#
# - Redistributions of source code must retain the above copyright notice, this list of conditions and the following
#   disclaimer.
#
# - Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
#   disclaimer in the documentation and/or other materials provided with the distribution.
#
# - Neither the name of django-dotenv nor the names of its contributors may be used to endorse or promote products
#   derived from this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
# INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
# SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
# WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
import io
import os
import stat
import sys
import threading

import pytest

from ..dotenv import Dotenv
from ..dotenv import DotenvBinding
from ..dotenv import DotenvOriginal
from ..dotenv import _dotenv_discard_temp_file
from ..dotenv import dotenv_get_key
from ..dotenv import dotenv_set_key
from ..dotenv import dotenv_unset_key
from ..dotenv import dotenv_values
from ..dotenv import parse_dotenv_stream


@pytest.mark.parametrize(('test_input', 'expected'), [
    ('', []),
    ('a=b', [DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b', line=1), error=False)]),
    ("'a'=b", [DotenvBinding(key='a', value='b', original=DotenvOriginal(string="'a'=b", line=1), error=False)]),
    ('[=b', [DotenvBinding(key='[', value='b', original=DotenvOriginal(string='[=b', line=1), error=False)]),
    (' a = b ', [DotenvBinding(key='a', value='b', original=DotenvOriginal(string=' a = b ', line=1), error=False)]),
    ('export a=b', [DotenvBinding(key='a', value='b', original=DotenvOriginal(string='export a=b', line=1), error=False)]),  # noqa
    (
        " export 'a'=b",
        [DotenvBinding(key='a', value='b', original=DotenvOriginal(string=" export 'a'=b", line=1), error=False)],
    ),
    ('# a=b', [DotenvBinding(key=None, value=None, original=DotenvOriginal(string='# a=b', line=1), error=False)]),
    ('a=b#c', [DotenvBinding(key='a', value='b#c', original=DotenvOriginal(string='a=b#c', line=1), error=False)]),
    (
        'a=b #c',
        [DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b #c', line=1), error=False)],
    ),
    (
        'a=b\t#c',
        [DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\t#c', line=1), error=False)],
    ),
    (
        'a=b c',
        [DotenvBinding(key='a', value='b c', original=DotenvOriginal(string='a=b c', line=1), error=False)],
    ),
    (
        'a=b\tc',
        [DotenvBinding(key='a', value='b\tc', original=DotenvOriginal(string='a=b\tc', line=1), error=False)],
    ),
    (
        'a=b  c',
        [DotenvBinding(key='a', value='b  c', original=DotenvOriginal(string='a=b  c', line=1), error=False)],
    ),
    (
        'a=b\u00a0 c',
        [DotenvBinding(key='a', value='b\u00a0 c', original=DotenvOriginal(string='a=b\u00a0 c', line=1), error=False)],
    ),
    (
        'a=b c ',
        [DotenvBinding(key='a', value='b c', original=DotenvOriginal(string='a=b c ', line=1), error=False)],
    ),
    (
        "a='b c '",
        [DotenvBinding(key='a', value='b c ', original=DotenvOriginal(string="a='b c '", line=1), error=False)],
    ),
    (
        'a="b c "',
        [DotenvBinding(key='a', value='b c ', original=DotenvOriginal(string='a="b c "', line=1), error=False)],
    ),
    (
        'export export_a=1',
        [DotenvBinding(key='export_a', value='1', original=DotenvOriginal(string='export export_a=1', line=1), error=False)],  # noqa
    ),
    (
        'export port=8000',
        [DotenvBinding(key='port', value='8000', original=DotenvOriginal(string='export port=8000', line=1), error=False)],  # noqa
    ),
    ('a="b\nc"', [DotenvBinding(key='a', value='b\nc', original=DotenvOriginal(string='a="b\nc"', line=1), error=False)]),  # noqa
    ("a='b\nc'", [DotenvBinding(key='a', value='b\nc', original=DotenvOriginal(string="a='b\nc'", line=1), error=False)]),  # noqa
    ('a="b\\nc"', [DotenvBinding(key='a', value='b\nc', original=DotenvOriginal(string='a="b\\nc"', line=1), error=False)]),  # noqa
    ("a='b\\nc'", [DotenvBinding(key='a', value='b\\nc', original=DotenvOriginal(string="a='b\\nc'", line=1), error=False)]),  # noqa
    ('a="b\\"c"', [DotenvBinding(key='a', value='b"c', original=DotenvOriginal(string='a="b\\"c"', line=1), error=False)]),  # noqa
    ("a='b\\'c'", [DotenvBinding(key='a', value="b'c", original=DotenvOriginal(string="a='b\\'c'", line=1), error=False)]),  # noqa
    ('a=à', [DotenvBinding(key='a', value='à', original=DotenvOriginal(string='a=à', line=1), error=False)]),
    ('a="à"', [DotenvBinding(key='a', value='à', original=DotenvOriginal(string='a="à"', line=1), error=False)]),
    (
        'no_value_var',
        [DotenvBinding(key='no_value_var', value=None, original=DotenvOriginal(string='no_value_var', line=1), error=False)],  # noqa
    ),
    ('a: b', [DotenvBinding(key=None, value=None, original=DotenvOriginal(string='a: b', line=1), error=True)]),
    (
        'a=b\nc=d',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\n', line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d', line=2), error=False),
        ],
    ),
    (
        'a=b\rc=d',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\r', line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d', line=2), error=False),
        ],
    ),
    (
        'a=b\r\nc=d',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\r\n', line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d', line=2), error=False),
        ],
    ),
    (
        'a=\nb=c',
        [
            DotenvBinding(key='a', value='', original=DotenvOriginal(string='a=\n', line=1), error=False),
            DotenvBinding(key='b', value='c', original=DotenvOriginal(string='b=c', line=2), error=False),
        ],
    ),
    (
        '\n\n',
        [
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='\n\n', line=1), error=False),
        ],
    ),
    (
        'a=b\n\n',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\n', line=1), error=False),
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='\n', line=2), error=False),
        ],
    ),
    (
        'a=b\n\nc=d',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\n', line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='\nc=d', line=2), error=False),
        ],
    ),
    (
        'a="\nb=c',
        [
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='a="\n', line=1), error=True),
            DotenvBinding(key='b', value='c', original=DotenvOriginal(string='b=c', line=2), error=False),
        ],
    ),
    (
        '# comment\na="b\nc"\nd=e\n',
        [
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='# comment\n', line=1), error=False),
            DotenvBinding(key='a', value='b\nc', original=DotenvOriginal(string='a="b\nc"\n', line=2), error=False),
            DotenvBinding(key='d', value='e', original=DotenvOriginal(string='d=e\n', line=4), error=False),
        ],
    ),
    (
        'a=b\n# comment 1',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\n', line=1), error=False),
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='# comment 1', line=2), error=False),
        ],
    ),
    (
        '# comment 1\n# comment 2',
        [
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='# comment 1\n', line=1), error=False),
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='# comment 2', line=2), error=False),
        ],
    ),
    (
        'uglyKey[%$="S3cr3t_P4ssw#rD" #\na=b',
        [
            DotenvBinding(
                key='uglyKey[%$',
                value='S3cr3t_P4ssw#rD',
                original=DotenvOriginal(string='uglyKey[%$="S3cr3t_P4ssw#rD" #\n', line=1),
                error=False,
            ),
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b', line=2), error=False),
        ],
    ),
    # UTF-8 BOM at the start of the file should be stripped
    (
        '\ufeffa=b',
        [DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b', line=1), error=False)],
    ),
    (
        '\ufeffa=b\nc=d',
        [
            DotenvBinding(key='a', value='b', original=DotenvOriginal(string='a=b\n', line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d', line=2), error=False),
        ],
    ),
    # Escaped backslashes in quoted values must not consume closing quote
    (
        "a='b\\\\'",
        [DotenvBinding(key='a', value='b\\', original=DotenvOriginal(string="a='b\\\\'", line=1), error=False)],
    ),
    (
        "a='b\\\\'\nc=d",
        [
            DotenvBinding(key='a', value='b\\', original=DotenvOriginal(string="a='b\\\\'\n", line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d', line=2), error=False),
        ],
    ),
    (
        'a="b\\\\"\nc=d',
        [
            DotenvBinding(key='a', value='b\\', original=DotenvOriginal(string='a="b\\\\"\n', line=1), error=False),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d', line=2), error=False),
        ],
    ),
    (
        "a='b\\\\\\'c'",
        [DotenvBinding(key='a', value="b\\'c", original=DotenvOriginal(string="a='b\\\\\\'c'", line=1), error=False)],
    ),
    (
        'a="b\\\\\\"c"',
        [DotenvBinding(key='a', value='b\\"c', original=DotenvOriginal(string='a="b\\\\\\"c"', line=1), error=False)],
    ),
    # Empty unquoted values with inline comments vs `#` directly after `=`
    (
        'a= #b',
        [DotenvBinding(key='a', value='', original=DotenvOriginal(string='a= #b', line=1), error=False)],
    ),
    (
        'a=  # b',
        [DotenvBinding(key='a', value='', original=DotenvOriginal(string='a=  # b', line=1), error=False)],
    ),
    (
        'a=\t# comment',
        [DotenvBinding(key='a', value='', original=DotenvOriginal(string='a=\t# comment', line=1), error=False)],
    ),
    (
        'a=#b',
        [DotenvBinding(key='a', value='#b', original=DotenvOriginal(string='a=#b', line=1), error=False)],
    ),
    (
        'a=# # comment',
        [DotenvBinding(key='a', value='#', original=DotenvOriginal(string='a=# # comment', line=1), error=False)],
    ),
    # CRLF invalid lines in parser recovery
    (
        'a: b\r\nc=d\r\ne: f',
        [
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='a: b\r\n', line=1), error=True),
            DotenvBinding(key='c', value='d', original=DotenvOriginal(string='c=d\r\n', line=2), error=False),
            DotenvBinding(key=None, value=None, original=DotenvOriginal(string='e: f', line=3), error=True),
        ],
    ),
])
def test_parse_stream(test_input, expected):
    result = parse_dotenv_stream(io.StringIO(test_input))

    assert list(result) == expected


@pytest.mark.parametrize(('string', 'expected'), [
    ('KEY= # comment', {'KEY': ''}),
    ('KEY=  # comment', {'KEY': ''}),
    ('KEY=val # comment', {'KEY': 'val'}),
    ('KEY=a#b', {'KEY': 'a#b'}),
    ('KEY=#novalue', {'KEY': '#novalue'}),
    ('KEY=# # comment', {'KEY': '#'}),
    ('KEY=\t# comment', {'KEY': ''}),
    ('KEY= # comment\nOTHER=val', {'KEY': '', 'OTHER': 'val'}),
])
def test_dotenv_values_empty_value_with_inline_comment(string, expected):
    assert dotenv_values(stream=io.StringIO(string)) == expected


def test_empty_dotenv_dict_is_cached(tmp_path):
    path = os.path.join(str(tmp_path), '.env')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('')

    class CountingDotenv(Dotenv):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)

            self.parse_count = 0

        def parse(self):
            self.parse_count += 1
            return super().parse()

    dotenv_obj = CountingDotenv(path)
    assert dotenv_obj.dict() == {}
    assert dotenv_obj.dict() == {}
    assert dotenv_obj.parse_count == 1


@pytest.mark.parametrize('value', [
    'C:\\Users',
    'C:\\Users\\',
    '\\d+',
    "b\\'c",
    '\\\\',
    "'\\'",
])
def test_set_key_roundtrip_backslashes(tmp_path, value):
    path = os.path.join(str(tmp_path), '.env')
    dotenv_set_key(path, 'P', value)
    dotenv_set_key(path, 'NEXT', 'ok')
    assert dotenv_get_key(path, 'P') == value
    assert dotenv_get_key(path, 'NEXT') == 'ok'


def test_set_key_preserves_mode_and_respects_symlinks(tmp_path):
    target = os.path.join(str(tmp_path), 'target.env')
    with open(target, 'w', encoding='utf-8') as f:
        f.write('a=1\n')
    os.chmod(target, 0o644)

    dotenv_set_key(target, 'b', '2')
    assert stat.S_IMODE(os.lstat(target).st_mode) == 0o644
    assert dotenv_values(target) == {'a': '1', 'b': '2'}

    link = os.path.join(str(tmp_path), 'link.env')
    os.symlink(target, link)

    dotenv_set_key(link, 'c', '3', follow_symlinks=True)
    assert os.path.islink(link)
    assert dotenv_values(target) == {'a': '1', 'b': '2', 'c': '3'}

    dotenv_set_key(link, 'd', '4')
    assert not os.path.islink(link)
    assert dotenv_values(link) == {'a': '1', 'b': '2', 'c': '3', 'd': '4'}
    assert dotenv_values(target) == {'a': '1', 'b': '2', 'c': '3'}


def test_unset_key_respects_symlinks(tmp_path):
    target = os.path.join(str(tmp_path), 'target.env')
    with open(target, 'w', encoding='utf-8') as f:
        f.write('a=1\nb=2\n')

    link = os.path.join(str(tmp_path), 'link.env')
    os.symlink(target, link)

    dotenv_unset_key(link, 'a', follow_symlinks=True)
    assert os.path.islink(link)
    assert dotenv_values(target) == {'b': '2'}

    dotenv_unset_key(link, 'b')
    assert not os.path.islink(link)
    assert dotenv_values(link) == {}
    assert dotenv_values(target) == {'b': '2'}


def test_set_key_missing_directory_names_target_path(tmp_path):
    missing_path = os.path.join(str(tmp_path), 'nx_dir', '.env')
    with pytest.raises(FileNotFoundError) as exc_info:
        dotenv_set_key(missing_path, 'a', 'b')
    assert exc_info.value.filename == missing_path


@pytest.mark.skipif(
    sys.platform != 'win32' and os.geteuid() == 0,
    reason='Root user can access files even with 000 permissions.',
)
def test_set_key_permission_error_leaves_no_temp_file(tmp_path):
    path = os.path.join(str(tmp_path), '.env')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('')
    os.chmod(path, 0o000)

    try:
        with pytest.raises(PermissionError):
            dotenv_set_key(path, 'a', 'b')

        assert [n for n in os.listdir(str(tmp_path)) if n.startswith('.tmp_')] == []
    finally:
        os.chmod(path, 0o600)


def test_discard_temp_file_handles_missing_and_readonly(tmp_path):
    missing = os.path.join(str(tmp_path), 'does-not-exist')
    _dotenv_discard_temp_file(missing)

    readonly = os.path.join(str(tmp_path), 'ro.tmp')
    with open(readonly, 'w', encoding='utf-8') as f:
        f.write('x')
    os.chmod(readonly, 0o400)
    _dotenv_discard_temp_file(readonly)
    assert not os.path.exists(readonly)


def test_expanduser_in_paths(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))

    dotenv_set_key('~/.env', 'FOO', 'bar')
    assert dotenv_get_key('~/.env', 'FOO') == 'bar'
    assert dotenv_values('~/.env') == {'FOO': 'bar'}
    assert dotenv_values(tmp_path / '.env') == {'FOO': 'bar'}

    dotenv_unset_key('~/.env', 'FOO')
    assert dotenv_values('~/.env') == {}


@pytest.mark.skipif(sys.platform.startswith('win'), reason='FIFOs are Unix-only')
def test_dotenv_values_from_fifo(tmp_path):
    fifo = os.path.join(str(tmp_path), '.env')
    os.mkfifo(fifo)

    def writer():
        with open(fifo, 'w', encoding='utf-8') as w:
            w.write('MY_PASSWORD=pipe-secret\n')

    t = threading.Thread(target=writer)
    t.start()
    try:
        assert dotenv_values(fifo) == {'MY_PASSWORD': 'pipe-secret'}
    finally:
        t.join(timeout=2)
