# ruff: noqa: PT009
# @om-lite
import pickle
import sys
import unittest

from ..versions import InvalidVersion
from ..versions import Version


class TestVersions(unittest.TestCase):
    def test_versions(self):
        for s in [
            sys.version.split()[0],
            '3.13.0rc1',
        ]:
            v = Version(s)
            self.assertEqual(Version(str(v)), v)

    def test_ascii_only(self):
        for bad in (
            '1.0+\u212a',
            '1.0+\u017f',
            '1.0+\u00b2',
            '1.0po\u017ft1',
            '1.0+abc.\u03b1',
        ):
            with self.assertRaises(InvalidVersion, msg=repr(bad)):
                Version(bad)

    def test_non_string_rejected(self):
        for bad in (None, 123, b'1.0', ['1.0']):
            with self.assertRaises(InvalidVersion, msg=repr(bad)):
                Version(bad)  # type: ignore[arg-type]

    def test_int_max_str_digits_propagates(self):
        if not hasattr(sys, 'get_int_max_str_digits'):
            return
        too_long = '1' * (sys.get_int_max_str_digits() + 10)
        with self.assertRaises(ValueError) as ctx:
            Version(too_long)
        self.assertNotIsInstance(ctx.exception, InvalidVersion)

    def test_pickle_roundtrip_and_compat(self):
        for s in ('1.2.3', '2!1.0a1.post2.dev3+abc.4', '0.0.1'):
            v = Version(s)
            restored = pickle.loads(pickle.dumps(v))  # noqa: S301
            self.assertEqual(restored, v)
            self.assertEqual(hash(restored), hash(v))
            self.assertEqual(str(restored), str(v))

            # Old dict state format
            old = Version.__new__(Version)
            old.__setstate__({'_version': v._version})  # noqa: SLF001
            self.assertEqual(old, v)

        bad = Version.__new__(Version)
        with self.assertRaises(TypeError):
            bad.__setstate__(('bad',))
