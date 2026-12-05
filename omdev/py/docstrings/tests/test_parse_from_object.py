# @om-no-fixdocstrings
"""Tests for parse_from_object function and attribute docstrings."""
from unittest.mock import patch

from .. import parse_from_object


module_attr: int = 1
"""Description for module_attr"""


def test_from_module_attribute_docstrings() -> None:
    """Test the parse of attribute docstrings from a module."""

    from . import test_parse_from_object  # noqa

    docstring = parse_from_object(test_parse_from_object)

    assert 'parse_from_object' in docstring.short_description  # type: ignore
    assert len(docstring.params) == 1
    assert docstring.params[0].arg_name == 'module_attr'
    assert docstring.params[0].type_name == 'int'
    assert docstring.params[0].description == 'Description for module_attr'


def test_from_class_attribute_docstrings() -> None:
    """Test the parse of attribute docstrings from a class."""

    class StandardCase:
        """Short description
        Long description
        """

        attr_one: str
        """Description for attr_one"""
        attr_two: bool = False
        """Description for attr_two"""

    docstring = parse_from_object(StandardCase)

    assert docstring.short_description == 'Short description'
    assert docstring.long_description == 'Long description'
    assert docstring.description == 'Short description\nLong description'
    assert len(docstring.params) == 2
    assert docstring.params[0].arg_name == 'attr_one'
    assert docstring.params[0].type_name == 'str'
    assert docstring.params[0].description == 'Description for attr_one'
    assert docstring.params[1].arg_name == 'attr_two'
    assert docstring.params[1].type_name == 'bool'
    assert docstring.params[1].description == 'Description for attr_two'


def test_from_class_attribute_docstrings_without_type() -> None:
    """Test the parse of untyped attribute docstrings."""

    class WithoutType:  # pylint: disable=missing-class-docstring
        attr_one = 'value'
        """Description for attr_one"""

    docstring = parse_from_object(WithoutType)

    assert docstring.short_description is None
    assert docstring.long_description is None
    assert docstring.description is None
    assert len(docstring.params) == 1
    assert docstring.params[0].arg_name == 'attr_one'
    assert docstring.params[0].type_name is None
    assert docstring.params[0].description == 'Description for attr_one'


def test_from_class_without_source() -> None:
    """Test the parse of class when source is unavailable."""

    class WithoutSource:
        """Short description"""

        attr_one: str
        """Description for attr_one"""

    with patch(
        'inspect.getsource', side_effect=OSError('could not get source code'),
    ):
        docstring = parse_from_object(WithoutSource)

    assert docstring.short_description == 'Short description'
    assert docstring.long_description is None
    assert docstring.description == 'Short description'
    assert len(docstring.params) == 0


def test_from_function() -> None:
    """Test the parse of a function docstring."""

    def a_function(param1: str, param2: int = 2):
        """Short description
        Args:
            param1: Description for param1
            param2: Description for param2
        """
        return f'{param1} {param2}'

    docstring = parse_from_object(a_function)

    assert docstring.short_description == 'Short description'
    assert docstring.description == 'Short description'
    assert len(docstring.params) == 2
    assert docstring.params[0].arg_name == 'param1'
    assert docstring.params[0].type_name is None
    assert docstring.params[0].description == 'Description for param1'
    assert docstring.params[1].arg_name == 'param2'
    assert docstring.params[1].type_name is None
    assert docstring.params[1].description == 'Description for param2'


def test_from_builtin_and_non_str_doc() -> None:
    """Test parse_from_object on built-ins and objects with non-string __doc__."""

    builtin_doc = parse_from_object(int)
    assert builtin_doc.short_description is not None

    class NonStrDoc:
        __doc__ = 123  # type: ignore[assignment]

    non_str_doc = parse_from_object(NonStrDoc)
    assert non_str_doc.short_description is None
    assert non_str_doc.description is None


def test_nested_class_attributes_excluded() -> None:
    """Test that nested class attributes do not leak into the enclosing class."""

    class Outer:
        """Outer class."""

        outer_attr: int = 1
        """Outer attribute."""

        class Inner:
            """Inner class."""

            inner_attr: str = 'x'
            """Inner attribute."""

    docstring = parse_from_object(Outer)
    assert [p.arg_name for p in docstring.params] == ['outer_attr']
    assert docstring.params[0].description == 'Outer attribute.'


def test_multiline_attribute_docstring_cleaned() -> None:
    """Test that multi-line attribute docstrings are dedented like regular docstrings."""

    class CleanedAttrs:
        """Class with multiline attribute doc."""

        value: int = 0
        """First line.

        Second line.
        """

    docstring = parse_from_object(CleanedAttrs)
    assert len(docstring.params) == 1
    assert docstring.params[0].description == 'First line.\n\nSecond line.'
