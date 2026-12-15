# ruff: noqa: PT009 UP006 UP007 UP036 UP045
import ast
import collections
import os
import os.path
import sys
import typing as ta
import unittest

from .utils import TEST_ARTIFACT_MAIN
from .utils import artifact_source


_TEST_SOURCE_ROOT = os.path.dirname(os.path.dirname(__file__))
_TEST_REPO_ROOT = os.path.abspath(os.path.join(_TEST_SOURCE_ROOT, '..', '..'))

_TEST_PROCESS_CALL_ALLOWLIST = {
    os.path.join('runtime', 'processes.py'): {
        ('os', 'kill'),
        ('os', 'killpg'),
        ('os', 'wait'),
        ('os', 'wait3'),
        ('os', 'wait4'),
        ('os', 'waitid'),
        ('os', 'waitpid'),
        ('signal', 'pidfd_send_signal'),
    },
}

_TEST_PROCESS_CALLS = {
    ('os', 'kill'),
    ('os', 'killpg'),
    ('os', 'wait'),
    ('os', 'wait3'),
    ('os', 'wait4'),
    ('os', 'waitid'),
    ('os', 'waitpid'),
    ('signal', 'pidfd_send_signal'),
}


def _test_source_paths() -> ta.Iterator[str]:
    for dir_path, dir_names, file_names in os.walk(_TEST_SOURCE_ROOT):
        dir_names[:] = [
            name
            for name in dir_names
            if name not in {'_bin', '_devdocs', '__pycache__', 'tests'}
        ]
        for file_name in file_names:
            if file_name.endswith('.py'):
                yield os.path.join(dir_path, file_name)


def _test_parse_source(path: str) -> ast.Module:
    with open(path) as source_file:
        return ast.parse(source_file.read(), filename=path)


def _test_assigned_names(node: ast.AST) -> ta.Iterator[str]:
    if isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, (ast.Tuple, ast.List)):
        for element in node.elts:
            yield from _test_assigned_names(element)


def _test_is_overload(node: ast.AST) -> bool:
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    for dec in node.decorator_list:
        if isinstance(dec, ast.Name) and dec.id == 'overload':
            return True
        if isinstance(dec, ast.Attribute) and dec.attr == 'overload':
            return True
    return False


def _test_top_level_defs(path: str) -> ta.List[ta.Tuple[str, int]]:
    tree = _test_parse_source(path)
    seen_overloads: ta.Set[str] = set()
    defs: ta.List[ta.Tuple[str, int]] = []
    for node in tree.body:
        names: ta.Iterable[str]
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if _test_is_overload(node):
                seen_overloads.add(node.name)
                continue
            if node.name in seen_overloads:
                seen_overloads.discard(node.name)
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [
                name
                for target in node.targets
                for name in _test_assigned_names(target)
            ]
        elif isinstance(node, ast.AnnAssign):
            names = list(_test_assigned_names(node.target))
        else:
            continue

        for name in names:
            if name.startswith('__') and name.endswith('__'):
                continue
            defs.append((name, node.lineno))
    return defs


class TestSourceGuards(unittest.TestCase):
    def test_flattened_namespace_has_no_collisions(self) -> None:
        systevisor_defs: ta.Dict[str, ta.List[ta.Tuple[str, int]]] = {}
        bare_privates: ta.List[ta.Tuple[str, int, str]] = []

        for path in _test_source_paths():
            rel = os.path.relpath(path, _TEST_SOURCE_ROOT)
            for name, lineno in _test_top_level_defs(path):
                systevisor_defs.setdefault(name, []).append((rel, lineno))
                if name.startswith('_') and '_' not in name[1:]:
                    bare_privates.append((rel, lineno, name))

        internal_collisions = {
            name: locs
            for name, locs in systevisor_defs.items()
            if len(locs) > 1
        }
        self.assertEqual(internal_collisions, {})
        self.assertEqual(bare_privates, [])

        if sys.version_info >= (3, 9):
            from omdev.amalg.gen.gen import AmalgGenerator

            gen = AmalgGenerator(
                TEST_ARTIFACT_MAIN,
                mounts={
                    'omcore': os.path.join(_TEST_REPO_ROOT, 'omcore'),
                    'omxtra': os.path.join(_TEST_REPO_ROOT, 'omxtra'),
                },
            )
            external_collisions: ta.List[ta.Tuple[str, ta.List[ta.Tuple[str, int]], str, int]] = []
            for src_path in gen._src_files():  # noqa: SLF001
                if os.path.commonpath([src_path, _TEST_SOURCE_ROOT]) == _TEST_SOURCE_ROOT:
                    continue
                rel_ext = os.path.relpath(src_path, _TEST_REPO_ROOT)
                for name, lineno in _test_top_level_defs(src_path):
                    if name in systevisor_defs:
                        external_collisions.append((name, systevisor_defs[name], rel_ext, lineno))
            self.assertEqual(external_collisions, [])

    def test_no_pathlib_in_production_code(self) -> None:
        bad: ta.List[ta.Tuple[str, int, str]] = []
        for path in _test_source_paths():
            relative_path = os.path.relpath(path, _TEST_SOURCE_ROOT)
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    modules = (
                        [alias.name for alias in node.names]
                        if isinstance(node, ast.Import)
                        else [node.module or '']
                    )
                    for module in modules:
                        if module == 'pathlib' or module.startswith('pathlib.'):
                            bad.append((relative_path, node.lineno, module))

        self.assertEqual(bad, [])

    def test_process_control_calls_are_confined(self) -> None:
        bad: ta.List[ta.Tuple[str, int, str]] = []
        for path in _test_source_paths():
            relative_path = os.path.relpath(path, _TEST_SOURCE_ROOT)
            allowed = _TEST_PROCESS_CALL_ALLOWLIST.get(relative_path, set())
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                if not isinstance(node.func.value, ast.Name):
                    continue
                call = (node.func.value.id, node.func.attr)
                if call in _TEST_PROCESS_CALLS and call not in allowed:
                    bad.append((relative_path, node.lineno, '.'.join(call)))

        self.assertEqual(bad, [])

    def test_process_control_imports_are_confined(self) -> None:
        bad: ta.List[ta.Tuple[str, int, str]] = []
        protected_names = {
            call_name
            for module_name, call_name in _TEST_PROCESS_CALLS
            if module_name == 'os'
        }
        for path in _test_source_paths():
            relative_path = os.path.relpath(path, _TEST_SOURCE_ROOT)
            if relative_path in _TEST_PROCESS_CALL_ALLOWLIST:
                continue
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or node.module != 'os':
                    continue
                for alias in node.names:
                    if alias.name in protected_names:
                        bad.append((relative_path, node.lineno, alias.name))

        self.assertEqual(bad, [])

    def test_no_subprocess_runtime(self) -> None:
        bad: ta.List[ta.Tuple[str, int, str]] = []
        for path in _test_source_paths():
            relative_path = os.path.relpath(path, _TEST_SOURCE_ROOT)
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    modules = (
                        [alias.name for alias in node.names]
                        if isinstance(node, ast.Import)
                        else [node.module or '']
                    )
                    for module in modules:
                        if module == 'subprocess' or module.startswith('asyncio.subprocess'):
                            bad.append((relative_path, node.lineno, module))

        self.assertEqual(bad, [])

    def test_subpackage_dependency_graph_is_acyclic(self) -> None:
        edges: ta.Dict[str, ta.Set[str]] = collections.defaultdict(set)
        for path in _test_source_paths():
            rel = os.path.relpath(path, _TEST_SOURCE_ROOT)
            pkg = rel.split(os.sep)[0] if os.sep in rel else '<root>'
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level >= 2 and node.module:
                    target = node.module.split('.')[0]
                    if target != pkg:
                        edges[pkg].add(target)

        color: ta.Dict[str, int] = {}
        cycles: ta.List[ta.List[str]] = []

        def dfs(u: str, stack: ta.List[str]) -> None:
            color[u] = 1
            for v in sorted(edges.get(u, ())):
                if color.get(v, 0) == 1:
                    cycles.append([*stack[stack.index(v):], v])
                elif color.get(v, 0) == 0:
                    dfs(v, [*stack, v])
            color[u] = 2

        for u in sorted(edges):
            if color.get(u, 0) == 0:
                dfs(u, [u])
        self.assertEqual(cycles, [])

    def test_selfupdate_does_not_import_subsystems(self) -> None:
        forbidden = {'app', 'control', 'core', 'platforms', 'resources', 'runtime', 'scheduling'}
        bad: ta.List[ta.Tuple[str, int, str]] = []
        for path in _test_source_paths():
            rel = os.path.relpath(path, _TEST_SOURCE_ROOT)
            if not rel.startswith('selfupdate' + os.sep):
                continue
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level >= 2 and node.module:
                    target = node.module.split('.')[0]
                    if target in forbidden:
                        bad.append((rel, node.lineno, node.module))
        self.assertEqual(bad, [])

    def test_all_production_inits_call_super_init(self) -> None:
        missing: ta.List[ta.Tuple[str, str, int]] = []
        for path in _test_source_paths():
            rel = os.path.relpath(path, _TEST_SOURCE_ROOT)
            tree = _test_parse_source(path)
            for node in ast.walk(tree):
                if not isinstance(node, ast.ClassDef):
                    continue
                for item in node.body:
                    if not isinstance(item, ast.FunctionDef) or item.name != '__init__':
                        continue
                    has_super = any(
                        isinstance(n, ast.Call) and
                        isinstance(n.func, ast.Attribute) and
                        n.func.attr == '__init__' and
                        isinstance(n.func.value, ast.Call) and
                        isinstance(n.func.value.func, ast.Name) and
                        n.func.value.func.id == 'super'
                        for n in ast.walk(item)
                    )
                    if not has_super:
                        missing.append((rel, node.name, item.lineno))
        self.assertEqual(missing, [])

    def test_blank_line_after_docstrings(self) -> None:
        missing: ta.List[ta.Tuple[str, str, int]] = []
        for path in _test_source_paths():
            rel = os.path.relpath(path, _TEST_SOURCE_ROOT)
            with open(path) as handle:
                src = handle.read()
            lines = src.splitlines()
            tree = ast.parse(src, filename=path)
            for node in ast.walk(tree):
                if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if (
                        len(node.body) >= 2 and
                        isinstance(node.body[0], ast.Expr) and
                        isinstance(node.body[0].value, ast.Constant) and
                        isinstance(node.body[0].value.value, str)
                ):
                    doc_end = node.body[0].end_lineno
                    next_start = node.body[1].lineno
                    if doc_end is None:
                        continue
                    between = lines[doc_end:next_start - 1]
                    if not any(not line.strip() for line in between):
                        missing.append((rel, node.name, doc_end))
        self.assertEqual(missing, [])

    def test_amalgamated_artifact_is_up_to_date(self) -> None:
        if sys.version_info < (3, 9):
            return
        checked_in = os.path.join(_TEST_SOURCE_ROOT, '_bin', 'systevisor.py')
        with open(checked_in, encoding='utf-8') as handle:
            on_disk = handle.read()
        self.assertEqual(on_disk, artifact_source(), '_bin/systevisor.py is stale; run `make gen-amalg`')
