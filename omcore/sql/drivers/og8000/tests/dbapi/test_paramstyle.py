import pytest

from ...dbapi import convert_paramstyle


#        "(id %% 2) = 0",


@pytest.mark.parametrize(
    ('query', 'statement'),
    [
        (
            (
                'SELECT ?, ?, "field_?" FROM t '
                "WHERE a='say ''what?''' AND b=? AND c=E'?\\'test\\'?'"
            ),
            (
                'SELECT $1, $2, "field_?" FROM t WHERE '
                "a='say ''what?''' AND b=$3 AND c=E'?\\'test\\'?'"
            ),
        ),
        (
            "SELECT ?, ?, * FROM t WHERE a=? AND b='are you ''sure?'",
            "SELECT $1, $2, * FROM t WHERE a=$3 AND b='are you ''sure?'",
        ),
    ],
)
def test_qmark(query, statement):
    args = 1, 2, 3
    new_query, vals = convert_paramstyle('qmark', query, args)
    assert (new_query, vals) == (statement, args)


@pytest.mark.parametrize(
    ('query', 'expected'),
    [
        (
            'SELECT sum(x)::decimal(5, 2) :2, :1, * FROM t WHERE a=:3',
            'SELECT sum(x)::decimal(5, 2) $2, $1, * FROM t WHERE a=$3',
        ),
    ],
)
def test_numeric(query, expected):
    args = 1, 2, 3
    new_query, vals = convert_paramstyle('numeric', query, args)
    assert (new_query, vals) == (expected, args)


@pytest.mark.parametrize(
    'query',
    [
        'make_interval(days := 10)',
    ],
)
def test_numeric_unchanged(query):
    args = 1, 2, 3
    new_query, vals = convert_paramstyle('numeric', query, args)
    assert (new_query, vals) == (query, args)


@pytest.mark.parametrize(
    ('query', 'args', 'expected_query', 'expected_args'),
    [
        (
            'SELECT sum(x)::decimal(5, 2) :f_2, :f1 FROM t WHERE a=:f_2',
            {'f_2': 1, 'f1': 2},
            'SELECT sum(x)::decimal(5, 2) $1, $2 FROM t WHERE a=$1',
            (1, 2),
        ),
        ("SELECT $$'$$ = :v", {'v': "'"}, "SELECT $$'$$ = $1", ("'",)),
        # lowercase e'...' must be treated as an escape string, so \' doesn't end it
        (r"SELECT e'\'' AS a, :p", {'p': 1}, r"SELECT e'\'' AS a, $1", (1,)),
        # uppercase E
        (r"SELECT E'\'' AS a, :p", {'p': 1}, r"SELECT E'\'' AS a, $1", (1,)),
        # escaped backslash followed by the closing quote must leave string state
        (r"SELECT E'\\', :p", {'p': 1}, r"SELECT E'\\', $1", (1,)),
        (r"SELECT e'\\', :p", {'p': 1}, r"SELECT e'\\', $1", (1,)),
        # multiple placeholders after the string must all be converted
        (
            r"SELECT E'\\' || :a || :b",
            {'a': 1, 'b': 2},
            r"SELECT E'\\' || $1 || $2",
            (1, 2),
        ),
        # placeholder-like text inside the E-string must be left alone
        (r"SELECT e'\\ :notparam', :p", {'p': 1}, r"SELECT e'\\ :notparam', $1", (1,)),
        # :name inside a block comment must be left alone
        (
            'SELECT /* why :x */ :a, :b',
            {'a': 1, 'b': 2},
            'SELECT /* why :x */ $1, $2',
            (1, 2),
        ),
        # comment at the start, several :names inside it
        ('/* :x :y */ SELECT :a', {'a': 1}, '/* :x :y */ SELECT $1', (1,)),
        # placeholder after the comment is still converted
        (
            'SELECT 1 /* why :x */ WHERE a = :a',
            {'a': 1},
            'SELECT 1 /* why :x */ WHERE a = $1',
            (1,),
        ),
        # original report: ? in a comment is inert under named style
        (
            'SELECT /* why? */ :a, :b',
            {'a': 1, 'b': 2},
            'SELECT /* why? */ $1, $2',
            (1, 2),
        ),
        # PostgreSQL block comments nest
        (
            'SELECT /* a /* :x */ :y */ :a',
            {'a': 1},
            'SELECT /* a /* :x */ :y */ $1',
            (1,),
        ),
        # :x inside a tagged dollar quote must be left alone
        ('SELECT $f$ :x $f$, :a', {'a': 1}, 'SELECT $f$ :x $f$, $1', (1,)),
        # several :names inside the quote
        ('SELECT $f$ :x :y $f$ || :a', {'a': 1}, 'SELECT $f$ :x :y $f$ || $1', (1,)),
        # placeholder after the quote is still converted
        (
            'SELECT $body$ :x $body$ WHERE a = :a',
            {'a': 1},
            'SELECT $body$ :x $body$ WHERE a = $1',
            (1,),
        ),
        # a different tag inside must not close the quote
        (
            'SELECT $f$ $g$ :x $g$ $f$, :a',
            {'a': 1},
            'SELECT $f$ $g$ :x $g$ $f$, $1',
            (1,),
        ),
        # a bare $$ inside a tagged quote must not close it
        ('SELECT $f$ $$ :x $$ $f$, :a', {'a': 1}, 'SELECT $f$ $$ :x $$ $f$, $1', (1,)),
        # single quotes inside the quote must not change state
        ("SELECT $f$ it's :x $f$, :a", {'a': 1}, "SELECT $f$ it's :x $f$, $1", (1,)),
        # tags are case-sensitive: $F$ does not close $f$
        ('SELECT $f$ $F$ :x $f$, :a', {'a': 1}, 'SELECT $f$ $F$ :x $f$, $1', (1,)),
        ('SELECT a[1:2]', {}, 'SELECT a[1:2]', ()),
    ],
)
def test_named(query, args, expected_query, expected_args):
    new_query, vals = convert_paramstyle('named', query, args)
    assert (new_query, vals) == (expected_query, expected_args)


@pytest.mark.parametrize(
    ('query', 'expected'),
    [
        (
            "SELECT %s, %s, \"f1_%%\", E'txt_%%' FROM t WHERE a=%s AND b='75%%' AND c = '%' -- Comment with %",
            "SELECT $1, $2, \"f1_%%\", E'txt_%%' FROM t WHERE a=$3 AND b='75%%' AND c = '%' -- Comment with %",
        ),
        (
            'SELECT -- Comment\n%s FROM t',
            'SELECT -- Comment\n$1 FROM t',
        ),
    ],
)
def test_format_changed(query, expected):
    args = 1, 2, 3
    new_query, vals = convert_paramstyle('format', query, args)
    assert (new_query, vals) == (expected, args)


@pytest.mark.parametrize(
    'query',
    [
        r"""COMMENT ON TABLE test_schema.comment_test IS 'the test % '' " \ table comment'""",
    ],
)
def test_format_unchanged(query):
    args = 1, 2, 3
    new_query, vals = convert_paramstyle('format', query, args)
    assert (new_query, vals) == (query, args)


def test_py_format():
    args = {'f2': 1, 'f1': 2, 'f3': 3}

    new_query, vals = convert_paramstyle(
        'pyformat',
        "SELECT %(f2)s, %(f1)s, \"f1_%%\", E'txt_%%' "
        "FROM t WHERE a=%(f2)s AND b='75%%'",
        args,
    )
    expected = "SELECT $1, $2, \"f1_%%\", E'txt_%%' FROM t WHERE a=$1 AND b='75%%'"
    assert (new_query, vals) == (expected, (1, 2))


def test_pyformat_format():
    """pyformat should support %s and an array, too:"""

    args = 1, 2, 3
    new_query, vals = convert_paramstyle(
        'pyformat',
        "SELECT %s, %s, \"f1_%%\", E'txt_%%' FROM t WHERE a=%s AND b='75%%'",
        args,
    )
    expected = "SELECT $1, $2, \"f1_%%\", E'txt_%%' FROM t WHERE a=$3 AND b='75%%'"
    assert (new_query, vals) == (expected, args)
