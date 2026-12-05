# ruff: noqa: PT009
# @om-lite
import unittest

from ..names import canonicalize_name
from ..names import is_normalized_name


class TestNames(unittest.TestCase):
    def test_canonicalize_name(self):
        self.assertEqual(canonicalize_name('Foo_Bar.Baz', validate=True), 'foo-bar-baz')
        self.assertEqual(canonicalize_name('a', validate=True), 'a')

        for bad in ('', '-foo', 'foo-', 'foo\n', 'foo\r', 'foo\u212a', 'foo\u017f', 'foo bar'):
            with self.assertRaises(NameError, msg=repr(bad)):
                canonicalize_name(bad, validate=True)

    def test_is_normalized_name(self):
        for good in ('a', 'foo', 'foo-bar', 'a1-b2-c3'):
            self.assertTrue(is_normalized_name(good), msg=repr(good))

        for bad in ('', 'Foo', 'foo_bar', 'foo.bar', 'a--b', 'foo\n', '-foo', 'foo-', 'foo\u212a', 'a\u00b2'):
            self.assertFalse(is_normalized_name(bad), msg=repr(bad))
