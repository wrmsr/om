# ruff: noqa: PT009
# @om-lite
import pickle
import unittest

from ..requirements import InvalidRequirementError
from ..requirements import InvalidRequirementMarkerError
from ..requirements import Requirement
from ..requirements import RequirementMarker
from ..requirements import UndefinedRequirementComparisonError
from ..requirements import UndefinedRequirementEnvironmentNameError
from ..requirements import parse_requirement


class TestRequirements(unittest.TestCase):
    def test_requires(self):
        for s in [
            """pytest-mypy ; (platform_python_implementation != "PyPy") and extra == 'testing'""",
            """openai ~=1.48 ; extra == 'backends'""",
        ]:
            parsed = parse_requirement(s)
            self.assertTrue(parsed.name)

    def test_trailing_newline_and_url_whitespace_rejected(self):
        for bad in (
            'foo\n',
            'foo>=1.0\n',
            'foo @ https://example.com\nbar',
            'foo @ https://example.com\rbar',
        ):
            with self.assertRaises(InvalidRequirementError, msg=repr(bad)):
                Requirement(bad)

        with self.assertRaises(InvalidRequirementMarkerError):
            RequirementMarker('os_name == "posix"\n')

    def test_arbitrary_equality_with_spaced_specifiers(self):
        for spec in (
            '===bar===',
            '===arbitrarystring,>=1',
            '>=1,===arbitrarystring',
            '===arbitrarystring,>= 1',
            '===arbitrarystring, >=1',
            '===arbitrarystring , != 1.0',
            ' (===arbitrarystring,>= 1)',
            "===arbitrarystring,>= 1 ; python_version >= '3'",
        ):
            req = Requirement(f'foo{spec}')
            self.assertEqual(req.specifier, spec.partition(';')[0].strip(' ()'))

        for bad in ('foo===', 'foo=== ', 'foo===; os_name == "posix"'):
            with self.assertRaises(InvalidRequirementError, msg=repr(bad)):
                Requirement(bad)

    def test_post_release_wildcard_error_message(self):
        with self.assertRaises(InvalidRequirementError) as ctx:
            Requirement('foo==1.0.post1.*')
        self.assertIn('pre-release, post-release, dev or local versions', str(ctx.exception))

    def test_backslashes_and_quotes_in_markers(self):
        with self.assertRaises(InvalidRequirementMarkerError):
            RequirementMarker(r"os_name == 'a\b'")
        with self.assertRaises(InvalidRequirementError):
            Requirement(r'foo; os_name == "a\nb"')

        # Quote preservation when serializing
        m = RequirementMarker("""os_name == 'a"b'""")
        self.assertEqual(str(m), """os_name == 'a"b'""")
        self.assertEqual(RequirementMarker(str(m)), m)

    def test_deeply_nested_markers_rejected(self):
        deep = '(' * 205 + 'os_name == "posix"' + ')' * 205
        with self.assertRaises(InvalidRequirementMarkerError):
            RequirementMarker(deep)
        with self.assertRaises(InvalidRequirementError):
            Requirement(f'foo; {deep}')

    def test_nested_marker_parens_and_chained_ops(self):
        m = RequirementMarker("((os_name == 'posix' or os_name == 'nt')) and sys_platform == 'linux'")
        self.assertEqual(str(m), '(os_name == "posix" or os_name == "nt") and sys_platform == "linux"')

        # Chained & stays flat and avoids RecursionError
        acc = RequirementMarker('os_name == "a"')
        for i in range(300):
            acc = acc & RequirementMarker(f'os_name == "{i}"')
        self.assertIn('os_name == "299"', str(acc))
        self.assertFalse(acc.evaluate({'os_name': 'a'}))

        # Mixed precedence preserves parens
        mixed = (RequirementMarker('os_name == "a"') | RequirementMarker('os_name == "b"')) & RequirementMarker(
            'os_name == "c"',
        )
        self.assertEqual(str(mixed), '(os_name == "a" or os_name == "b") and os_name == "c"')

    def test_extras_and_dependency_groups_markers(self):
        # Nested extra normalization & variable-vs-variable preservation
        m_nested = RequirementMarker('(extra == "Foo_Bar") and os_name == "posix"')
        self.assertEqual(str(m_nested), 'extra == "foo-bar" and os_name == "posix"')

        m_var_var = RequirementMarker('extra == os_name')
        self.assertEqual(str(m_var_var), 'extra == os_name')

        # Parse-time normalization for extras / dependency_groups membership
        m1 = RequirementMarker('"Foo_Bar" in extras')
        m2 = RequirementMarker('"foo-bar" in extras')
        self.assertEqual(str(m1), '"foo-bar" in extras')
        self.assertEqual(m1, m2)
        self.assertEqual(hash(m1), hash(m2))
        self.assertTrue(m1.evaluate({'extras': {'FOO.BAR'}}, context='lock_file'))
        self.assertFalse(m1.evaluate({'extras': {'other'}}, context='lock_file'))

        m_dg = RequirementMarker('"Dev_Test" in dependency_groups')
        self.assertEqual(str(m_dg), '"dev-test" in dependency_groups')
        self.assertTrue(m_dg.evaluate({'dependency_groups': {'dev-test'}}, context='lock_file'))

        # Missing env key raises UndefinedRequirementEnvironmentNameError (KeyError subclass)
        with self.assertRaises(UndefinedRequirementEnvironmentNameError) as ctx:
            m1.evaluate(context='metadata')
        self.assertIsInstance(ctx.exception, KeyError)

        # Passing a string for set-valued marker raises UndefinedRequirementComparisonError
        with self.assertRaises(UndefinedRequirementComparisonError):
            m1.evaluate({'extras': 'foo-bar'}, context='lock_file')

        # Set-valued variable on LHS raises UndefinedRequirementComparisonError
        m_lhs = RequirementMarker('extras == "foo"')
        with self.assertRaises(UndefinedRequirementComparisonError):
            m_lhs.evaluate({'extras': {'foo'}}, context='lock_file')

    def test_requirement_eq_hash_and_pickle_prereleases(self):
        r1 = Requirement('Foo_Bar[Extra_One]==1.0.0')
        r2 = Requirement('foo-bar[extra-one]==1.0.0.0')
        self.assertEqual(r1, r2)
        self.assertEqual(hash(r1), hash(r2))

        r = Requirement('foo>=1.0,<2.0')
        r.specifier.prereleases = False
        for s in r.specifier:
            if s.operator == '>=':
                s.prereleases = True
        restored = pickle.loads(pickle.dumps(r))  # noqa: S301
        self.assertEqual(restored, r)
        self.assertIs(restored.specifier._prereleases, False)  # noqa: SLF001
        inner = {s.operator: s._prereleases for s in restored.specifier}  # noqa: SLF001
        self.assertEqual(inner, {'>=': True, '<': None})

        # Backward compatibility with string-only and 2-tuple states
        r_str = Requirement.__new__(Requirement)
        r_str.__setstate__('foo>=1.0')
        self.assertEqual(r_str, Requirement('foo>=1.0'))

        r_tup2 = Requirement.__new__(Requirement)
        r_tup2.__setstate__(('foo>=1.0', True))
        self.assertIs(r_tup2.specifier._prereleases, True)  # noqa: SLF001
