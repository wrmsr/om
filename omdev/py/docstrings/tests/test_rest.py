# @om-no-fixdocstrings
"""Tests for ReST-style docstring routines."""
import pytest

from ..common import ParseError
from ..rest import parse


@pytest.mark.parametrize(
    (
        'source',
        'expected',
    ),
    [
        pytest.param(None, None, id='No __doc__'),
        ('', None),
        ('\n', None),
        ('Short description', 'Short description'),
        ('\nShort description\n', 'Short description'),
        ('\n   Short description\n', 'Short description'),
        ('Short description\r\n', 'Short description'),
    ],
)
def test_short_description(source: str | None, expected: str | None) -> None:
    """Test parsing short description."""

    docstring = parse(source)
    assert docstring.short_description == expected
    assert docstring.description == expected
    assert docstring.long_description is None
    assert not docstring.meta


@pytest.mark.parametrize(
    (
        'source',
        'expected_short_desc',
        'expected_long_desc',
        'expected_blank',
    ),
    [
        (
            'Short description\n\nLong description',
            'Short description',
            'Long description',
            True,
        ),
        (
            """
            Short description

            Long description
            """,
            'Short description',
            'Long description',
            True,
        ),
        (
            """
            Short description

            Long description
            Second line
            """,
            'Short description',
            'Long description\nSecond line',
            True,
        ),
        (
            'Short description\nLong description',
            'Short description',
            'Long description',
            False,
        ),
        (
            """
            Short description
            Long description
            """,
            'Short description',
            'Long description',
            False,
        ),
        (
            '\nShort description\nLong description\n',
            'Short description',
            'Long description',
            False,
        ),
        (
            """
            Short description
            Long description
            Second line
            """,
            'Short description',
            'Long description\nSecond line',
            False,
        ),
    ],
)
def test_long_description(
    source: str,
    expected_short_desc: str,
    expected_long_desc: str,
    expected_blank: bool,
) -> None:
    """Test parsing long description."""

    docstring = parse(source)
    assert docstring.short_description == expected_short_desc
    assert docstring.long_description == expected_long_desc
    assert docstring.blank_after_short_description == expected_blank
    assert not docstring.meta


@pytest.mark.parametrize(
    (
        'source',
        'expected_short_desc',
        'expected_long_desc',
        'expected_blank_short_desc',
        'expected_blank_long_desc',
        'expected_full_desc',
    ),
    [
        (
            """
            Short description
            :meta: asd
            """,
            'Short description',
            None,
            False,
            False,
            'Short description',
        ),
        (
            """
            Short description
            Long description
            :meta: asd
            """,
            'Short description',
            'Long description',
            False,
            False,
            'Short description\nLong description',
        ),
        (
            """
            Short description
            First line
                Second line
            :meta: asd
            """,
            'Short description',
            'First line\n    Second line',
            False,
            False,
            'Short description\nFirst line\n    Second line',
        ),
        (
            """
            Short description

            First line
                Second line
            :meta: asd
            """,
            'Short description',
            'First line\n    Second line',
            True,
            False,
            'Short description\n\nFirst line\n    Second line',
        ),
        (
            """
            Short description

            First line
                Second line

            :meta: asd
            """,
            'Short description',
            'First line\n    Second line',
            True,
            True,
            'Short description\n\nFirst line\n    Second line',
        ),
        (
            """
            :meta: asd
            """,
            None,
            None,
            False,
            False,
            None,
        ),
    ],
)
def test_meta_newlines(
    source: str,
    expected_short_desc: str | None,
    expected_long_desc: str | None,
    expected_blank_short_desc: bool,
    expected_blank_long_desc: bool,
    expected_full_desc: str | None,
) -> None:
    """Test parsing newlines around description sections."""

    docstring = parse(source)
    assert docstring.short_description == expected_short_desc
    assert docstring.long_description == expected_long_desc
    assert docstring.blank_after_short_description == expected_blank_short_desc
    assert docstring.blank_after_long_description == expected_blank_long_desc
    assert docstring.description == expected_full_desc
    assert len(docstring.meta) == 1


def test_meta_with_multiline_description() -> None:
    """Test parsing multiline meta documentation."""

    docstring = parse(
        """
        Short description

        :meta: asd
            1
                2
            3
        """,
    )
    assert docstring.short_description == 'Short description'
    assert len(docstring.meta) == 1
    assert docstring.meta[0].args == ['meta']
    assert docstring.meta[0].description == 'asd\n1\n    2\n3'


def test_multiple_meta() -> None:
    """Test parsing multiple meta."""

    docstring = parse(
        """
        Short description

        :meta1: asd
            1
                2
            3
        :meta2: herp
        :meta3: derp
        """,
    )
    assert docstring.short_description == 'Short description'
    assert len(docstring.meta) == 3
    assert docstring.meta[0].args == ['meta1']
    assert docstring.meta[0].description == 'asd\n1\n    2\n3'
    assert docstring.meta[1].args == ['meta2']
    assert docstring.meta[1].description == 'herp'
    assert docstring.meta[2].args == ['meta3']
    assert docstring.meta[2].description == 'derp'


def test_meta_with_args() -> None:
    """Test parsing meta with additional arguments."""

    docstring = parse(
        """
        Short description

        :meta ene due rabe: asd
        """,
    )
    assert docstring.short_description == 'Short description'
    assert len(docstring.meta) == 1
    assert docstring.meta[0].args == ['meta', 'ene', 'due', 'rabe']
    assert docstring.meta[0].description == 'asd'


def test_params() -> None:
    """Test parsing params."""

    docstring = parse('Short description')
    assert len(docstring.params) == 0

    docstring = parse(
        """
        Short description

        :param name: description 1
        :param int priority: description 2
        :param str? sender: description 3
        :param str? message: description 4, defaults to 'hello'
        :param str? multiline: long description 5,
        defaults to 'bye'
        """,
    )
    assert len(docstring.params) == 5
    assert docstring.params[0].arg_name == 'name'
    assert docstring.params[0].type_name is None
    assert docstring.params[0].description == 'description 1'
    assert docstring.params[0].default is None
    assert not docstring.params[0].is_optional
    assert docstring.params[1].arg_name == 'priority'
    assert docstring.params[1].type_name == 'int'
    assert docstring.params[1].description == 'description 2'
    assert not docstring.params[1].is_optional
    assert docstring.params[1].default is None
    assert docstring.params[2].arg_name == 'sender'
    assert docstring.params[2].type_name == 'str'
    assert docstring.params[2].description == 'description 3'
    assert docstring.params[2].is_optional
    assert docstring.params[2].default is None
    assert docstring.params[3].arg_name == 'message'
    assert docstring.params[3].type_name == 'str'
    assert (
        docstring.params[3].description == "description 4, defaults to 'hello'"
    )
    assert docstring.params[3].is_optional
    assert docstring.params[3].default == "'hello'"
    assert docstring.params[4].arg_name == 'multiline'
    assert docstring.params[4].type_name == 'str'
    assert (
        docstring.params[4].description
        == "long description 5,\ndefaults to 'bye'"
    )
    assert docstring.params[4].is_optional
    assert docstring.params[4].default == "'bye'"

    docstring = parse(
        """
        Short description

        :param a: description a
        :type a: int
        :param int b: description b
        """,
    )
    assert len(docstring.params) == 2
    assert docstring.params[0].arg_name == 'a'
    assert docstring.params[0].type_name == 'int'
    assert docstring.params[0].description == 'description a'
    assert docstring.params[0].default is None
    assert not docstring.params[0].is_optional


def test_returns() -> None:
    """Test parsing returns."""

    docstring = parse(
        """
        Short description
        """,
    )
    assert docstring.returns is None
    assert docstring.many_returns is not None
    assert len(docstring.many_returns) == 0

    docstring = parse(
        """
        Short description
        :returns: description
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == 'description'
    assert not docstring.returns.is_generator
    assert docstring.many_returns == [docstring.returns]

    docstring = parse(
        """
        Short description
        :returns int: description
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name == 'int'
    assert docstring.returns.description == 'description'
    assert not docstring.returns.is_generator
    assert docstring.many_returns == [docstring.returns]

    docstring = parse(
        """
        Short description
        :returns: description
        :rtype: int
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name == 'int'
    assert docstring.returns.description == 'description'
    assert not docstring.returns.is_generator
    assert docstring.many_returns == [docstring.returns]


def test_yields() -> None:
    """Test parsing yields."""

    docstring = parse(
        """
        Short description
        """,
    )
    assert docstring.returns is None
    assert docstring.many_returns is not None
    assert len(docstring.many_returns) == 0

    docstring = parse(
        """
        Short description
        :yields: description
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == 'description'
    assert docstring.returns.is_generator
    assert docstring.many_returns is not None
    assert len(docstring.many_returns) == 1
    assert docstring.many_returns[0] == docstring.returns

    docstring = parse(
        """
        Short description
        :yields int: description
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name == 'int'
    assert docstring.returns.description == 'description'
    assert docstring.returns.is_generator
    assert docstring.many_returns is not None
    assert len(docstring.many_returns) == 1
    assert docstring.many_returns[0] == docstring.returns


def test_raises() -> None:
    """Test parsing raises."""

    docstring = parse(
        """
        Short description
        """,
    )
    assert len(docstring.raises) == 0

    docstring = parse(
        """
        Short description
        :raises: description
        """,
    )
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name is None
    assert docstring.raises[0].description == 'description'

    docstring = parse(
        """
        Short description
        :raises ValueError: description
        """,
    )
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name == 'ValueError'
    assert docstring.raises[0].description == 'description'


def test_broken_meta() -> None:
    """Test parsing broken meta."""

    with pytest.raises(ParseError):
        parse(':')

    with pytest.raises(ParseError):
        parse(':: foo')

    with pytest.raises(ParseError):
        parse(': : foo')

    with pytest.raises(ParseError):
        parse(':param herp derp')

    with pytest.raises(ParseError):
        parse(':param: invalid')

    with pytest.raises(ParseError):
        parse(':param with too many args: desc')

    # these should not raise any errors
    parse(':sthstrange: desc')


def test_deprecation() -> None:
    """Test parsing deprecation notes."""

    docstring = parse(':deprecation: 1.1.0 this function will be removed')
    assert docstring.deprecation is not None
    assert docstring.deprecation.version == '1.1.0'
    assert docstring.deprecation.description == 'this function will be removed'

    docstring = parse(':deprecation: this function will be removed')
    assert docstring.deprecation is not None
    assert docstring.deprecation.version is None
    assert docstring.deprecation.description == 'this function will be removed'

    docstring = parse(':deprecation: 1.1.0 first line\n    second line')
    assert docstring.deprecation is not None
    assert docstring.deprecation.version == '1.1.0'
    assert docstring.deprecation.description == 'first line\nsecond line'


def test_trailing_text_and_type_field_end() -> None:
    """Test keeping trailing text out of fields and ending :type:/:rtype: at unindented lines."""

    docstring = parse(
        """
        Short description

        :param x: the x
        :type x: int
        Trailing unindented text.
        """,
    )
    assert docstring.short_description == 'Short description'
    assert docstring.long_description == 'Trailing unindented text.'
    assert docstring.params[0].type_name == 'int'

    docstring = parse(
        """
        Short description

        :param x: first paragraph

            second paragraph

        Example block after blank line.
        """,
    )
    assert docstring.params[0].description == 'first paragraph\n\nsecond paragraph'
    assert docstring.long_description == 'Example block after blank line.'

    # Text after fields becomes the summary when nothing precedes the fields.
    docstring = parse(
        """
        :param x: the x

        Summary after fields.
        """,
    )
    assert docstring.short_description == 'Summary after fields.'
    assert docstring.long_description is None


def test_roles_spaced_types_ytype_and_kwargs() -> None:
    """Test leading roles as text, types with spaces, :ytype:, and :kwarg:/:kwparam:."""

    docstring = parse(
        """
        Short description

        :meth:`run` does the work.
        :py:class:`Foo` is used internally.

        :param int or None x: nullable int
        :param Dict[str, int] mapping: a dict
        :kwarg str extra: a keyword arg
        :kwparam bool flag: another keyword arg
        :type empty:
        :param empty: untyped param
        :yields: generated item
        :ytype: list of str
        :raises ValueError | TypeError: on bad input
        """,
    )
    assert docstring.long_description == ':meth:`run` does the work.\n:py:class:`Foo` is used internally.'
    assert [(p.arg_name, p.type_name) for p in docstring.params] == [
        ('x', 'int or None'),
        ('mapping', 'Dict[str, int]'),
        ('extra', 'str'),
        ('flag', 'bool'),
        ('empty', None),
    ]
    assert docstring.returns is not None
    assert docstring.returns.is_generator
    assert docstring.returns.type_name == 'list of str'
    assert docstring.returns.description == 'generated item'
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name == 'ValueError | TypeError'

    # Lone :ytype: without :yields:
    lone_ytype = parse('Short\n\n:ytype: int')
    assert lone_ytype.returns is not None
    assert lone_ytype.returns.is_generator
    assert lone_ytype.returns.type_name == 'int'
    assert lone_ytype.returns.description is None
