# ruff: noqa: PT009
# @om-lite
import pickle
import unittest

from ..specifiers import InvalidSpecifierError
from ..specifiers import Specifier
from ..specifiers import SpecifierSet
from ..versions import Version


class TestSpecifiers(unittest.TestCase):
    def test_specifiers(self):
        for v, s in [
                ('2.0', '==2'),
                ('2.0', '==2.0'),
                ('2.0', '==2.0.0'),
        ]:
            self.assertTrue(Specifier(s).contains(v))

    def test_create_from_specifiers(self):
        spec_strs = [
            '>=1.0',
            '!=1.1',
            '!=1.2',
            '<2.0',
        ]
        specs = [Specifier(s) for s in spec_strs]
        spec = SpecifierSet(iter(specs))
        self.assertEqual(set(spec), set(specs))

    def test_create_from_plain_strings(self):
        from_strs = SpecifierSet(['>=1.0', '<2.0'])
        from_str = SpecifierSet('>=1.0,<2.0')
        self.assertEqual(from_strs, from_str)
        self.assertEqual(hash(from_strs), hash(from_str))
        self.assertTrue(from_strs.contains('1.5'))
        with self.assertRaises(TypeError):
            SpecifierSet([123])  # type: ignore[list-item]

    def test_empty_arbitrary_and_non_ascii_rejected(self):
        for bad in ('===', '===   ', '==1.0+\u212a', '~=1.0po\u017ft1', '>=1.0po\u017ft1'):
            with self.assertRaises(InvalidSpecifierError, msg=repr(bad)):
                Specifier(bad)

    def test_contains_invalid_version_returns_false(self):
        self.assertFalse(Specifier('>=1.0').contains('not-a-version'))
        self.assertFalse(SpecifierSet('>=1.0').contains('not-a-version'))
        self.assertEqual(list(Specifier('>=1.0').filter(['not-a-version', '2.0'])), ['2.0'])

    def test_arbitrary_equality_original_string_and_intersection(self):
        self.assertIsNone(Specifier('===foo').prereleases)
        self.assertTrue(Specifier('===foo').contains('FOO'))
        self.assertTrue(SpecifierSet('===foo').contains('FOO'))
        self.assertFalse(Specifier('===foo').contains('bar'))

        # Original string, not normalized PEP 440 form
        self.assertTrue(Specifier('===1.00').contains('1.00'))
        self.assertFalse(Specifier('===1.00').contains('1.0'))
        self.assertTrue(SpecifierSet('===1.00').contains('1.00'))
        self.assertFalse(SpecifierSet('===1.00').contains('1.0'))

        # Intersection preservation: ===1.0 and ===1.0.0 are distinct
        ss = SpecifierSet('===1.0,===1.0.0')
        self.assertEqual(len(ss), 2)
        self.assertFalse(ss.contains('1.0'))
        self.assertFalse(ss.contains('1.0.0'))

    def test_pep440_lt_post_and_gt_post_and_dev_local(self):
        # <V.postN allows pre-releases of V, still excludes pre-releases of V.postN
        self.assertTrue(Specifier('<1.2.post1').contains('1.2a1', prereleases=True))
        self.assertTrue(Specifier('<1.2.post1').contains('1.2.post0.dev0', prereleases=True))
        self.assertFalse(Specifier('<1.2.post1').contains('1.2.post1.dev0', prereleases=True))
        self.assertFalse(Specifier('<1.2').contains('1.2a1', prereleases=True))

        # >V allows post-releases of later versions sharing base_version, excludes post-releases of V itself
        self.assertTrue(Specifier('>1.0a1').contains('1.0.post1'))
        self.assertFalse(Specifier('>1.0a1').contains('1.0a1.post0'))
        self.assertFalse(Specifier('>1.0').contains('1.0.post0'))
        self.assertFalse(Specifier('>1.0').contains('1.0.post0.dev1', prereleases=True))

        # >V with dev+local segments compares public version, not base_version
        self.assertTrue(Specifier('>4.1.0a2.dev1234').contains('4.1.0a2.dev1235+local', prereleases=True))
        self.assertTrue(Specifier('>1.0a1').contains('1.0a2+local', prereleases=True))
        self.assertFalse(Specifier('>1.0a1').contains('1.0a1+local', prereleases=True))

    def test_specifierset_filter_prerelease_edge_case(self):
        # No final release matches BOTH >=1.0 and <2.0, so 1.1a1 should be yielded
        ss = SpecifierSet('>=1.0,<2.0')
        self.assertEqual(list(ss.filter(['1.1a1', '2.0'])), ['1.1a1'])
        self.assertEqual(list(ss.filter(['1.1a1', '1.5', '2.0'])), ['1.5'])
        self.assertEqual(list(ss.filter(['1.1a1', '2.0'], prereleases=False)), [])
        self.assertEqual(list(SpecifierSet('').filter(['foo', '1.1a1', '1.0'], prereleases=False)), ['foo', '1.0'])
        self.assertTrue(SpecifierSet('>=1.0').contains(Version('1.5')))

    def test_pickle_roundtrip_and_compat(self):
        sp = Specifier('>=1.0', prereleases=True)
        restored_sp = pickle.loads(pickle.dumps(sp))  # noqa: S301
        self.assertEqual(restored_sp, sp)
        self.assertTrue(restored_sp.prereleases)

        ss = SpecifierSet('>=1.0,<2.0', prereleases=False)
        restored_ss = pickle.loads(pickle.dumps(ss))  # noqa: S301
        self.assertEqual(restored_ss, ss)
        self.assertIs(restored_ss.prereleases, False)

        old_sp = Specifier.__new__(Specifier)
        old_sp.__setstate__({'_spec': ('>=', '1.0'), '_prereleases': None})
        self.assertEqual(old_sp, Specifier('>=1.0'))

        old_ss = SpecifierSet.__new__(SpecifierSet)
        old_ss.__setstate__({'_specs': frozenset([Specifier('===foo')]), '_prereleases': None})
        self.assertTrue(old_ss.contains('foo'))
