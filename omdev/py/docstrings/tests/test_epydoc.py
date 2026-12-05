# @om-no-fixdocstrings
"""Tests for epydoc-style docstring routines."""
import pytest

from ..common import ParseError
from ..epydoc import parse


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
    ),
    [
        (
            """
            Short description
            @meta: asd
            """,
            'Short description',
            None,
            False,
            False,
        ),
        (
            """
            Short description
            Long description
            @meta: asd
            """,
            'Short description',
            'Long description',
            False,
            False,
        ),
        (
            """
            Short description
            First line
                Second line
            @meta: asd
            """,
            'Short description',
            'First line\n    Second line',
            False,
            False,
        ),
        (
            """
            Short description

            First line
                Second line
            @meta: asd
            """,
            'Short description',
            'First line\n    Second line',
            True,
            False,
        ),
        (
            """
            Short description

            First line
                Second line

            @meta: asd
            """,
            'Short description',
            'First line\n    Second line',
            True,
            True,
        ),
        (
            """
            @meta: asd
            """,
            None,
            None,
            False,
            False,
        ),
    ],
)
def test_meta_newlines(
    source: str,
    expected_short_desc: str | None,
    expected_long_desc: str | None,
    expected_blank_short_desc: bool,
    expected_blank_long_desc: bool,
) -> None:
    """Test parsing newlines around description sections."""

    docstring = parse(source)
    assert docstring.short_description == expected_short_desc
    assert docstring.long_description == expected_long_desc
    assert docstring.blank_after_short_description == expected_blank_short_desc
    assert docstring.blank_after_long_description == expected_blank_long_desc
    assert len(docstring.meta) == 1


def test_meta_with_multiline_description() -> None:
    """Test parsing multiline meta documentation."""

    docstring = parse(
        """
        Short description

        @meta: asd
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

        @meta1: asd
            1
                2
            3
        @meta2: herp
        @meta3: derp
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

        @meta ene due rabe: asd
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

        @param name: description 1
        @param priority: description 2
        @type priority: int
        @param sender: description 3
        @type sender: str?
        @param message: description 4, defaults to 'hello'
        @type message: str?
        @param multiline: long description 5,
        defaults to 'bye'
        @type multiline: str?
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


def test_attributes() -> None:
    """Test parsing attributes."""

    docstring = parse('Short description')
    assert len(docstring.params) == 0

    docstring = parse(
        """
        Short description

        @ivar name: description 1
        @ivar priority: description 2
        @type priority: int
        @cvar sender: description 3
        @type sender: str?
        @var message: description 4, defaults to 'hello'
        @type message: str?
        @var multiline: long description 5,
        defaults to 'bye'
        @type multiline: str?
        """,
    )
    assert len(docstring.params) == 5
    assert docstring.params[0].arg_name == 'name'
    assert docstring.params[0].args[0] == 'ivar'
    assert docstring.params[0].type_name is None
    assert docstring.params[0].description == 'description 1'
    assert docstring.params[0].default is None
    assert not docstring.params[0].is_optional
    assert docstring.params[1].arg_name == 'priority'
    assert docstring.params[1].args[0] == 'ivar'
    assert docstring.params[1].type_name == 'int'
    assert docstring.params[1].description == 'description 2'
    assert not docstring.params[1].is_optional
    assert docstring.params[1].default is None
    assert docstring.params[2].arg_name == 'sender'
    assert docstring.params[2].args[0] == 'cvar'
    assert docstring.params[2].type_name == 'str'
    assert docstring.params[2].description == 'description 3'
    assert docstring.params[2].is_optional
    assert docstring.params[2].default is None
    assert docstring.params[3].arg_name == 'message'
    assert docstring.params[3].args[0] == 'var'
    assert docstring.params[3].type_name == 'str'
    assert docstring.params[3].description == "description 4, defaults to 'hello'"
    assert docstring.params[3].is_optional
    assert docstring.params[3].default == "'hello'"
    assert docstring.params[4].arg_name == 'multiline'
    assert docstring.params[4].type_name == 'str'
    assert docstring.params[4].args[0] == 'var'
    assert docstring.params[4].description == "long description 5,\ndefaults to 'bye'"
    assert docstring.params[4].is_optional
    assert docstring.params[4].default == "'bye'"


def test_type_before_param_and_return() -> None:
    """Test that @type/@rtype before @param/@ivar/@return keeps the item's key and default."""

    docstring = parse(
        """
        Short description

        @type x: int?
        @ivar x: value, defaults to 5.
        @rtype: str
        @return: the result
        """,
    )
    assert len(docstring.params) == 1
    assert docstring.params[0].args == ['ivar', 'x']
    assert docstring.params[0].type_name == 'int'
    assert docstring.params[0].is_optional
    assert docstring.params[0].default == '5'
    assert docstring.returns is not None
    assert docstring.returns.args == ['return']
    assert docstring.returns.type_name == 'str'
    assert docstring.returns.description == 'the result'


def test_synonyms_and_header_matching() -> None:
    """Test Epydoc field synonyms and header-only matching."""

    docstring = parse(
        """
        Short description

        @arg a: first param mentioning param b: ignored
        @kwarg b: keyword param
        @returns: result
        @returntype: int
        @raises ValueError: if invalid
        """,
    )
    assert [p.arg_name for p in docstring.params] == ['a', 'b']
    assert docstring.params[0].args == ['arg', 'a']
    assert docstring.params[0].description == 'first param mentioning param b: ignored'
    assert docstring.params[1].args == ['kwarg', 'b']
    assert docstring.returns is not None
    assert docstring.returns.type_name == 'int'
    assert docstring.returns.description == 'result'
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name == 'ValueError'

    # Field-like text in a description must not override the field header.
    note_doc = parse('Summary.\n\n@note: param value: detail')
    assert len(note_doc.meta) == 1
    assert note_doc.meta[0].args == ['note']
    assert note_doc.meta[0].description == 'param value: detail'
    assert not note_doc.params

    # A known keyword suffix must not change a custom field's identity.
    custom_doc = parse('Summary.\n\n@myparam value: detail')
    assert len(custom_doc.meta) == 1
    assert custom_doc.meta[0].args == ['myparam', 'value']
    assert custom_doc.meta[0].description == 'detail'
    assert not custom_doc.params

    # Colonless header with no colon must raise ParseError without stalling.
    with pytest.raises(ParseError):
        parse('@unknown ' + 'arg ' * 100)


def test_multiline_relative_indent_and_blank_lines() -> None:
    """Test preserving relative indentation and blank lines in epydoc descriptions."""

    docstring = parse(
        """
        Short description

        @param x: first line
                indented line

            base line
        """,
    )
    assert docstring.params[0].description == 'first line\n    indented line\n\nbase line'


def test_returns() -> None:
    """Test parsing returns."""

    docstring = parse(
        """
        Short description
        """,
    )
    assert docstring.returns is None

    docstring = parse(
        """
        Short description
        @return: description
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == 'description'
    assert not docstring.returns.is_generator

    docstring = parse(
        """
        Short description
        @return: description
        @rtype: int
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name == 'int'
    assert docstring.returns.description == 'description'
    assert not docstring.returns.is_generator


def test_yields() -> None:
    """Test parsing yields."""

    docstring = parse(
        """
        Short description
        """,
    )
    assert docstring.returns is None

    docstring = parse(
        """
        Short description
        @yield: description
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name is None
    assert docstring.returns.description == 'description'
    assert docstring.returns.is_generator

    docstring = parse(
        """
        Short description
        @yield: description
        @ytype: int
        """,
    )
    assert docstring.returns is not None
    assert docstring.returns.type_name == 'int'
    assert docstring.returns.description == 'description'
    assert docstring.returns.is_generator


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
        @raise: description
        """,
    )
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name is None
    assert docstring.raises[0].description == 'description'

    docstring = parse(
        """
        Short description
        @raise ValueError: description
        """,
    )
    assert len(docstring.raises) == 1
    assert docstring.raises[0].type_name == 'ValueError'
    assert docstring.raises[0].description == 'description'


def test_broken_meta() -> None:
    """Test parsing broken meta."""

    with pytest.raises(ParseError):
        parse('@')

    with pytest.raises(ParseError):
        parse('@param herp derp')

    with pytest.raises(ParseError):
        parse('@param: invalid')

    with pytest.raises(ParseError):
        parse('@param with too many args: desc')

    # these should not raise any errors
    parse('@sthstrange: desc')
