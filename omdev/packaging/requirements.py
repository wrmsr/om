# ruff: noqa: UP037
# @om-lite
# Copyright (c) Donald Stufft and individual contributors.
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
# following conditions are met:
#
#     1. Redistributions of source code must retain the above copyright notice, this list of conditions and the
#        following disclaimer.
#
#     2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the
#        following disclaimer in the documentation and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
# INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
# SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
# WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE. This file is dual licensed under the terms of the
# Apache License, Version 2.0, and the BSD License. See the LICENSE file in the root of this repository for complete
# details.
# https://github.com/pypa/packaging/blob/1eb66ee0a5259a2f6ffb23735bf9a6757abc1e7b/src/packaging/_parser.py
# ruff: noqa: UP006 UP007 UP045
import ast
import contextlib
import dataclasses as dc
import operator
import os
import platform
import re
import sys
import typing as ta

from omcore.lite.check import check
from omcore.lite.dataclasses import install_dataclass_cache_hash

from .names import canonicalize_name
from .specifiers import InvalidSpecifierError
from .specifiers import Specifier
from .specifiers import SpecifierSet


RequirementMarkerVar = ta.Union['RequirementVariable', 'RequirementValue']  # ta.TypeAlias

RequirementMarkerAtom = ta.Union['RequirementMarkerItem', ta.Sequence['RequirementMarkerAtom']]  # ta.TypeAlias
RequirementMarkerList = ta.Sequence[ta.Union['RequirementMarkerList', 'RequirementMarkerAtom', str]]  # ta.TypeAlias

RequirementEvaluationContext = ta.Literal['metadata', 'lock_file', 'requirement']  # ta.TypeAlias
RequirementEvaluationOperator = ta.Callable[[str, ta.Union[str, ta.AbstractSet[str]]], bool]  # ta.TypeAlias


##


@dc.dataclass()
class RequirementToken:
    name: str
    text: str
    position: int


class RequirementParserSyntaxError(Exception):
    def __init__(
        self,
        message: str,
        *,
        source: str,
        span: ta.Tuple[int, int],
    ) -> None:
        self.span = span
        self.message = message
        self.source = source

        super().__init__()

    def __str__(self) -> str:
        marker = ' ' * self.span[0] + '~' * (self.span[1] - self.span[0]) + '^'
        return '\n    '.join([self.message, self.source, marker])


REQUIRES_DEFAULT_RULES: ta.Dict[str, ta.Union[str, ta.Pattern[str]]] = {
    'LEFT_PARENTHESIS': r'\(',
    'RIGHT_PARENTHESIS': r'\)',
    'LEFT_BRACKET': r'\[',
    'RIGHT_BRACKET': r'\]',
    'SEMICOLON': r';',
    'COMMA': r',',
    'QUOTED_STRING': re.compile(
        r"""
            (
                ('[^']*')
                |
                ("[^"]*")
            )
        """,
        re.VERBOSE,
    ),
    'OP': r'(===|==|~=|!=|<=|>=|<|>)',
    'BOOLOP': r'\b(or|and)\b',
    'IN': r'\bin\b',
    'NOT': r'\bnot\b',
    'VARIABLE': re.compile(
        r"""
            \b(
                python_version
                |python_full_version
                |os[._]name
                |sys[._]platform
                |platform_(release|system)
                |platform[._](version|machine|python_implementation)
                |python_implementation
                |implementation_(name|version)
                |extras?
                |dependency_groups
            )\b
        """,
        re.VERBOSE,
    ),
    'SPECIFIER': re.compile(
        Specifier._operator_regex_str + Specifier._version_regex_str.replace(r'[^\s;)]+', r'[^\s;,)]+'),  # noqa
        re.VERBOSE | re.IGNORECASE,
    ),
    'AT': r'\@',
    'URL': r'\S+',
    'IDENTIFIER': r'\b[a-zA-Z0-9][a-zA-Z0-9._-]*\b',
    'VERSION_PREFIX_TRAIL': r'\.\*',
    'VERSION_LOCAL_LABEL_TRAIL': r'\+[a-z0-9]+(?:[-_\.][a-z0-9]+)*',
    'WS': r'[ \t]+',
    'END': r'\Z',
}


class RequirementTokenizer:
    def __init__(
        self,
        source: str,
        *,
        rules: ta.Dict[str, ta.Union[str, ta.Pattern[str]]],
    ) -> None:
        super().__init__()

        self.source = source
        self.rules: ta.Dict[str, ta.Pattern[str]] = {name: re.compile(pattern) for name, pattern in rules.items()}
        self.next_token: ta.Optional[RequirementToken] = None
        self.position = 0

    def consume(self, name: str) -> None:
        if self.check(name):
            self.read()

    def check(self, name: str, *, peek: bool = False) -> bool:
        check.state(self.next_token is None, f'Cannot check for {name!r}, already have {self.next_token!r}')
        check.state(name in self.rules, f'Unknown token name: {name!r}')

        expression = self.rules[name]

        match = expression.match(self.source, self.position)
        if match is None:
            return False
        if not peek:
            self.next_token = RequirementToken(name, match[0], self.position)
        return True

    def expect(self, name: str, *, expected: str) -> RequirementToken:
        if not self.check(name):
            raise self.raise_syntax_error(f'Expected {expected}')
        return self.read()

    def read(self) -> RequirementToken:
        token = self.next_token
        check.state(token is not None)

        self.position += len(check.not_none(token).text)
        self.next_token = None

        return check.not_none(token)

    def raise_syntax_error(
        self,
        message: str,
        *,
        span_start: ta.Optional[int] = None,
        span_end: ta.Optional[int] = None,
    ) -> ta.NoReturn:
        span = (
            self.position if span_start is None else span_start,
            self.position if span_end is None else span_end,
        )
        raise RequirementParserSyntaxError(
            message,
            source=self.source,
            span=span,
        )

    @contextlib.contextmanager
    def enclosing_tokens(self, open_token: str, close_token: str, *, around: str) -> ta.Iterator[None]:
        if self.check(open_token):
            open_position = self.position
            self.read()
        else:
            open_position = None

        yield

        if open_position is None:
            return

        if not self.check(close_token):
            self.raise_syntax_error(
                f'Expected matching {close_token} for {open_token}, after {around}',
                span_start=open_position,
            )

        self.read()


@dc.dataclass(frozen=True)
class RequirementNode:
    value: str

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}('{self}')>"

    def serialize(self) -> str:
        raise NotImplementedError


@dc.dataclass(frozen=True)
class RequirementVariable(RequirementNode):
    def serialize(self) -> str:
        return str(self)


@dc.dataclass(frozen=True)
class RequirementValue(RequirementNode):
    def serialize(self) -> str:
        value = str(self)
        if '"' not in value:
            return f'"{value}"'
        if "'" not in value:
            return f"'{value}'"
        raise ValueError('Cannot serialize marker value containing both quote characters')


@dc.dataclass(frozen=True)
class RequirementOp(RequirementNode):
    def serialize(self) -> str:
        return str(self)


class RequirementMarkerItem(ta.NamedTuple):
    l: ta.Union[RequirementVariable, RequirementValue]
    op: RequirementOp
    r: ta.Union[RequirementVariable, RequirementValue]


@install_dataclass_cache_hash()
@dc.dataclass(frozen=True)
class ParsedRequirement:
    name: str
    url: str
    extras: ta.List[str]
    specifier: str
    marker: ta.Optional[RequirementMarkerList]


def parse_requirement(source: str) -> ParsedRequirement:
    return _parse_requirement(RequirementTokenizer(source, rules=REQUIRES_DEFAULT_RULES))


def _parse_requirement(tokenizer: RequirementTokenizer) -> ParsedRequirement:
    tokenizer.consume('WS')

    name_token = tokenizer.expect('IDENTIFIER', expected='package name at the start of dependency specifier')
    name = name_token.text
    tokenizer.consume('WS')

    extras = _parse_requirement_extras(tokenizer)
    tokenizer.consume('WS')

    url, specifier, marker = _parse_requirement_details(tokenizer)
    tokenizer.expect('END', expected='end of dependency specifier')

    return ParsedRequirement(name, url, extras, specifier, marker)


def _parse_requirement_details(
        tokenizer: RequirementTokenizer,
) -> ta.Tuple[str, str, ta.Optional[RequirementMarkerList]]:
    specifier = ''
    url = ''
    marker = None

    if tokenizer.check('AT'):
        tokenizer.read()
        tokenizer.consume('WS')

        url_start = tokenizer.position
        url = tokenizer.expect('URL', expected='URL after @').text
        if tokenizer.check('END', peek=True):
            return (url, specifier, marker)

        tokenizer.expect('WS', expected='whitespace after URL')

        # The input might end after whitespace.
        if tokenizer.check('END', peek=True):
            return (url, specifier, marker)

        marker = _parse_requirement_marker(
            tokenizer,
            span_start=url_start,
            expected='semicolon (after URL and whitespace)',
        )
    else:
        specifier_start = tokenizer.position
        specifier = _parse_requirement_specifier(tokenizer)
        tokenizer.consume('WS')

        if tokenizer.check('END', peek=True):
            return (url, specifier, marker)

        marker = _parse_requirement_marker(
            tokenizer,
            span_start=specifier_start,
            expected=(
                'comma (within version specifier), semicolon (after version specifier)'
                if specifier
                else 'semicolon (after name with no version specifier)'
            ),
        )

    return (url, specifier, marker)


def _parse_requirement_marker(
    tokenizer: RequirementTokenizer, *, span_start: int, expected: str,
) -> RequirementMarkerList:
    if not tokenizer.check('SEMICOLON'):
        tokenizer.raise_syntax_error(
            f'Expected {expected} or end',
            span_start=span_start,
        )
    tokenizer.read()

    marker = _parse_requirement_marker_(tokenizer)
    tokenizer.consume('WS')

    return marker


def _parse_requirement_extras(tokenizer: RequirementTokenizer) -> ta.List[str]:
    if not tokenizer.check('LEFT_BRACKET', peek=True):
        return []

    with tokenizer.enclosing_tokens(
        'LEFT_BRACKET',
        'RIGHT_BRACKET',
        around='extras',
    ):
        tokenizer.consume('WS')
        extras = _parse_requirement_extras_list(tokenizer)
        tokenizer.consume('WS')

    return extras


def _parse_requirement_extras_list(tokenizer: RequirementTokenizer) -> ta.List[str]:
    extras: ta.List[str] = []

    if not tokenizer.check('IDENTIFIER'):
        return extras

    extras.append(tokenizer.read().text)

    while True:
        tokenizer.consume('WS')
        if tokenizer.check('IDENTIFIER', peek=True):
            tokenizer.raise_syntax_error('Expected comma between extra names')
        elif not tokenizer.check('COMMA'):
            break

        tokenizer.read()
        tokenizer.consume('WS')

        extra_token = tokenizer.expect('IDENTIFIER', expected='extra name after comma')
        extras.append(extra_token.text)

    return extras


def _parse_requirement_specifier(tokenizer: RequirementTokenizer) -> str:
    with tokenizer.enclosing_tokens(
        'LEFT_PARENTHESIS',
        'RIGHT_PARENTHESIS',
        around='version specifier',
    ):
        tokenizer.consume('WS')
        parsed_specifiers = _parse_requirement_version_many(tokenizer)
        tokenizer.consume('WS')

    return parsed_specifiers


def _parse_requirement_version_many(tokenizer: RequirementTokenizer) -> str:
    parsed_specifiers = ''
    while tokenizer.check('SPECIFIER'):
        span_start = tokenizer.position
        specifier = tokenizer.read().text
        parsed_specifiers += specifier
        if tokenizer.check('VERSION_PREFIX_TRAIL', peek=True):
            message = '.* suffix can only be used with `==` or `!=` operators'
            if specifier.startswith('!=') or (
                specifier.startswith('==') and not specifier.startswith('===')
            ):
                message = '.* suffix cannot be used with pre-release, post-release, dev or local versions'
            tokenizer.raise_syntax_error(
                message,
                span_start=span_start,
                span_end=tokenizer.position + 1,
            )
        if tokenizer.check('VERSION_LOCAL_LABEL_TRAIL', peek=True):
            tokenizer.raise_syntax_error(
                'Local version label can only be used with `==` or `!=` operators',
                span_start=span_start,
                span_end=tokenizer.position,
            )
        tokenizer.consume('WS')
        if not tokenizer.check('COMMA'):
            break
        parsed_specifiers += tokenizer.read().text
        tokenizer.consume('WS')

    return parsed_specifiers


_REQUIREMENT_MAX_MARKER_NESTING = 200


def parse_requirement_marker(source: str) -> RequirementMarkerList:
    return _parse_requirement_full_marker(RequirementTokenizer(source, rules=REQUIRES_DEFAULT_RULES))


def _parse_requirement_full_marker(tokenizer: RequirementTokenizer) -> RequirementMarkerList:
    retval = _parse_requirement_marker_(tokenizer)
    tokenizer.expect('END', expected='end of marker expression')
    return retval


def _parse_requirement_marker_(tokenizer: RequirementTokenizer, depth: int = 0) -> RequirementMarkerList:
    expression = [_parse_requirement_marker_atom(tokenizer, depth)]
    while tokenizer.check('BOOLOP'):
        token = tokenizer.read()
        expr_right = _parse_requirement_marker_atom(tokenizer, depth)
        expression.extend((token.text, expr_right))
    return expression


def _parse_requirement_marker_atom(tokenizer: RequirementTokenizer, depth: int = 0) -> RequirementMarkerAtom:
    tokenizer.consume('WS')
    if tokenizer.check('LEFT_PARENTHESIS', peek=True):
        if depth >= _REQUIREMENT_MAX_MARKER_NESTING:
            tokenizer.raise_syntax_error(
                f'Marker expression is nested more than {_REQUIREMENT_MAX_MARKER_NESTING} levels deep',
            )
        with tokenizer.enclosing_tokens(
            'LEFT_PARENTHESIS',
            'RIGHT_PARENTHESIS',
            around='marker expression',
        ):
            tokenizer.consume('WS')
            marker: RequirementMarkerAtom = _parse_requirement_marker_(tokenizer, depth + 1)
            tokenizer.consume('WS')
    else:
        marker = _parse_requirement_marker_item(tokenizer)
    tokenizer.consume('WS')
    return marker


def _parse_requirement_marker_item(tokenizer: RequirementTokenizer) -> RequirementMarkerItem:
    tokenizer.consume('WS')
    marker_var_left = _parse_requirement_marker_var(tokenizer)
    tokenizer.consume('WS')
    marker_op = _parse_requirement_marker_op(tokenizer)
    tokenizer.consume('WS')
    marker_var_right = _parse_requirement_marker_var(tokenizer)
    tokenizer.consume('WS')
    return RequirementMarkerItem(marker_var_left, marker_op, marker_var_right)


def _parse_requirement_marker_var(tokenizer: RequirementTokenizer) -> RequirementMarkerVar:
    if tokenizer.check('VARIABLE'):
        return process_requirement_env_var(tokenizer.read().text.replace('.', '_'))
    elif tokenizer.check('QUOTED_STRING'):
        token = tokenizer.read()
        try:
            return process_requirement_python_str(token.text)
        except (SyntaxError, ValueError) as exc:
            raise RequirementParserSyntaxError(
                'Invalid quoted string',
                source=tokenizer.source,
                span=(token.position, token.position + len(token.text)),
            ) from exc
    else:
        tokenizer.raise_syntax_error(message='Expected a marker variable or quoted string')
        raise RuntimeError  # noqa


def process_requirement_env_var(env_var: str) -> RequirementVariable:
    if env_var in ('platform_python_implementation', 'python_implementation'):
        return RequirementVariable('platform_python_implementation')
    else:
        return RequirementVariable(env_var)


def process_requirement_python_str(python_str: str) -> RequirementValue:
    if '\\' in python_str:
        raise ValueError('Backslashes are not allowed in marker values')
    if python_str.isprintable():
        return RequirementValue(python_str[1:-1])
    value = ast.literal_eval(python_str)
    return RequirementValue(str(value))


def _parse_requirement_marker_op(tokenizer: RequirementTokenizer) -> RequirementOp:
    if tokenizer.check('IN'):
        tokenizer.read()
        return RequirementOp('in')
    elif tokenizer.check('NOT'):
        tokenizer.read()
        tokenizer.expect('WS', expected="whitespace after 'not'")
        tokenizer.expect('IN', expected="'in' after 'not'")
        return RequirementOp('not in')
    elif tokenizer.check('OP'):
        return RequirementOp(tokenizer.read().text)
    else:
        return tokenizer.raise_syntax_error(
            'Expected marker operator, one of '
            '<=, <, !=, ==, >=, >, ~=, ===, in, not in',
        )


##


def _normalize_requirement_marker_extras(
        result: ta.Union[RequirementMarkerList, RequirementMarkerAtom, str],
) -> ta.Union[RequirementMarkerList, RequirementMarkerAtom, str]:
    if isinstance(result, list):
        return [_normalize_requirement_marker_extras(r) for r in result]
    if not isinstance(result, tuple):
        return result

    lhs, op, rhs = result
    if isinstance(lhs, RequirementVariable) and lhs.value == 'extra' and isinstance(rhs, RequirementValue):
        normalized_extra = canonicalize_name(rhs.value)
        rhs = RequirementValue(normalized_extra)
    elif isinstance(rhs, RequirementVariable) and rhs.value == 'extra' and isinstance(lhs, RequirementValue):
        normalized_extra = canonicalize_name(lhs.value)
        lhs = RequirementValue(normalized_extra)
    elif (
            isinstance(rhs, RequirementVariable) and
            rhs.value in RequirementEvaluation.MARKERS_ALLOWING_SET and
            isinstance(lhs, RequirementValue)
    ):
        lhs = RequirementValue(canonicalize_name(lhs.value))
    return RequirementMarkerItem(lhs, op, rhs)


def _normalize_requirement_marker_extra_values(results: RequirementMarkerList) -> RequirementMarkerList:
    return [_normalize_requirement_marker_extras(r) for r in results]


def _format_requirement_marker(
        marker: ta.Union[ta.List[str], RequirementMarkerAtom, str],
        first: ta.Optional[bool] = True,
) -> str:
    check.isinstance(marker, (list, tuple, str))

    if (
            isinstance(marker, list) and
            len(marker) == 1 and
            isinstance(marker[0], (list, tuple))
    ):
        return _format_requirement_marker(marker[0], first=first)

    if isinstance(marker, list):
        inner = (_format_requirement_marker(m, first=False) for m in marker)
        if first:
            return ' '.join(inner)
        else:
            return '(' + ' '.join(inner) + ')'
    elif isinstance(marker, tuple):
        return ' '.join([m.serialize() for m in marker])
    else:
        return marker  # type: ignore[return-value]


def _splice_requirement_marker_operand(markers: RequirementMarkerList, op: str) -> RequirementMarkerList:
    while len(markers) == 1 and isinstance(markers[0], list):
        markers = markers[0]
    if all(markers[i] == op for i in range(1, len(markers), 2)):
        return markers
    return [markers]


def _join_requirement_markers(
        lhs: RequirementMarkerList,
        op: str,
        rhs: RequirementMarkerList,
) -> RequirementMarkerList:
    return [*_splice_requirement_marker_operand(lhs, op), op, *_splice_requirement_marker_operand(rhs, op)]


class InvalidRequirementMarkerError(ValueError):
    """An invalid requirement was found, users should refer to PEP 508."""


class RequirementMarker:
    def __init__(self, marker: str) -> None:
        self._markers: RequirementMarkerList = []

        try:
            self._markers = _normalize_requirement_marker_extra_values(parse_requirement_marker(marker))
        except RequirementParserSyntaxError as e:
            raise InvalidRequirementMarkerError(str(e)) from e

    @classmethod
    def _from_markers(cls, markers: RequirementMarkerList) -> 'RequirementMarker':
        new = cls.__new__(cls)
        new._markers = markers  # noqa
        return new

    def __str__(self) -> str:
        return _format_requirement_marker(self._markers)

    def __repr__(self) -> str:
        return f'<{self.__class__.__name__}({str(self)!r})>'

    def __hash__(self) -> int:
        return hash(str(self))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, RequirementMarker):
            return NotImplemented

        return str(self) == str(other)

    def __getstate__(self) -> str:
        return str(self)

    def __setstate__(self, state: object) -> None:
        s = check.isinstance(state, str)
        try:
            self._markers = _normalize_requirement_marker_extra_values(parse_requirement_marker(s))
        except RequirementParserSyntaxError as exc:
            raise TypeError(f'Cannot restore Marker from {state!r}') from exc

    def __and__(self, other: 'RequirementMarker') -> 'RequirementMarker':
        if not isinstance(other, RequirementMarker):
            return NotImplemented
        return self._from_markers(_join_requirement_markers(self._markers, 'and', other._markers))

    def __or__(self, other: 'RequirementMarker') -> 'RequirementMarker':
        if not isinstance(other, RequirementMarker):
            return NotImplemented
        return self._from_markers(_join_requirement_markers(self._markers, 'or', other._markers))

    def evaluate(
            self,
            environment: ta.Optional[ta.Mapping[str, ta.Union[str, ta.AbstractSet[str]]]] = None,
            context: RequirementEvaluationContext = 'metadata',
    ) -> bool:
        current_environment = ta.cast(dict, RequirementEvaluation.default_environment())  # noqa
        if context == 'lock_file':
            current_environment.update(
                extras=frozenset(), dependency_groups=frozenset(),
            )
        elif context == 'metadata':
            current_environment['extra'] = ''

        if environment is not None:
            current_environment.update(environment)
            if 'extra' in current_environment:
                # The API used to allow setting extra to None. We need to handle this case for backwards compatibility.
                # Also skip running normalize name if extra is empty.
                extra = ta.cast('ta.Optional[str]', current_environment['extra'])
                current_environment['extra'] = canonicalize_name(extra) if extra else ''

        return RequirementEvaluation.evaluate_markers(
            self._markers,
            RequirementEvaluation.repair_python_full_version(current_environment),
        )


class InvalidRequirementError(ValueError):
    """An invalid requirement was found, users should refer to PEP 508."""


class Requirement:
    def __init__(self, requirement_string: str) -> None:
        try:
            parsed = parse_requirement(requirement_string)
        except RequirementParserSyntaxError as e:
            raise InvalidRequirementError(str(e)) from e

        self.name: str = parsed.name
        self.url: ta.Optional[str] = parsed.url or None
        self.extras: ta.Set[str] = set(parsed.extras or [])
        try:
            self.specifier: SpecifierSet = SpecifierSet(parsed.specifier)
        except InvalidSpecifierError as e:
            raise InvalidRequirementError(str(e)) from e
        self.marker: ta.Optional[RequirementMarker] = None
        if parsed.marker is not None:
            self.marker = RequirementMarker.__new__(RequirementMarker)
            self.marker._markers = _normalize_requirement_marker_extra_values(parsed.marker)  # noqa

    def _iter_parts(self, name: str) -> ta.Iterator[str]:
        yield name

        if self.extras:
            formatted_extras = ','.join(sorted(self.extras))
            yield f'[{formatted_extras}]'

        if self.specifier:
            yield str(self.specifier)

        if self.url:
            yield f' @ {self.url}'
            if self.marker:
                yield ' '

        if self.marker:
            yield f'; {self.marker}'

    def __getstate__(self) -> ta.Tuple[str, ta.Optional[bool], ta.Tuple[ta.Optional[bool], ...]]:
        specs = sorted(self.specifier, key=str)
        return (
            str(self),
            self.specifier._prereleases,  # noqa: SLF001
            tuple(s._prereleases for s in specs),  # noqa: SLF001
        )

    def __setstate__(self, state: object) -> None:
        inner: object = None
        prereleases: ta.Optional[bool] = None
        if isinstance(state, str):
            requirement_string = state
        elif (
                isinstance(state, tuple) and
                len(state) in (2, 3) and
                isinstance(state[0], str) and
                (state[1] is None or isinstance(state[1], bool))
        ):
            requirement_string, prereleases = state[:2]
            if len(state) == 3:
                inner = state[2]
        elif isinstance(state, dict):
            self.__dict__.update(state)
            return
        else:
            raise TypeError(f'Cannot restore Requirement from {state!r}')

        try:
            tmp = Requirement(requirement_string)
        except InvalidRequirementError as exc:
            raise TypeError(f'Cannot restore Requirement from {state!r}') from exc
        if inner is not None:
            specs = sorted(tmp.specifier, key=str)
            if (
                    not isinstance(inner, tuple) or
                    len(inner) != len(specs) or
                    not all(p is None or isinstance(p, bool) for p in inner)
            ):
                raise TypeError(f'Cannot restore Requirement from {state!r}')
            for spec, spec_prereleases in zip(specs, inner):
                spec._prereleases = spec_prereleases  # noqa: SLF001
        tmp.specifier._prereleases = prereleases  # noqa: SLF001
        self.name = tmp.name
        self.url = tmp.url
        self.extras = tmp.extras
        self.specifier = tmp.specifier
        self.marker = tmp.marker

    def __str__(self) -> str:
        return ''.join(self._iter_parts(self.name))

    def __repr__(self) -> str:
        return f'<{self.__class__.__name__}({str(self)!r})>'

    def __hash__(self) -> int:
        return hash((
            canonicalize_name(self.name),
            frozenset(canonicalize_name(e) for e in self.extras),
            self.specifier,
            self.url,
            self.marker,
        ))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Requirement):
            return NotImplemented

        self_extras = frozenset(canonicalize_name(e) for e in self.extras)
        other_extras = frozenset(canonicalize_name(e) for e in other.extras)
        return (
            canonicalize_name(self.name) == canonicalize_name(other.name) and
            self_extras == other_extras and
            self.specifier == other.specifier and
            self.url == other.url and
            self.marker == other.marker
        )


##


class UndefinedRequirementComparisonError(Exception):
    pass


class UndefinedRequirementEnvironmentNameError(KeyError):
    pass


class RequirementEvaluationEnvironment(ta.TypedDict):
    implementation_name: str
    implementation_version: str
    os_name: str
    platform_machine: str
    platform_release: str
    platform_system: str
    platform_version: str
    python_full_version: str
    platform_python_implementation: str
    python_version: str
    sys_platform: str


class RequirementEvaluation:
    def __new__(cls, *args, **kwargs):  # noqa
        raise TypeError

    #

    @classmethod
    def repair_python_full_version(
            cls,
            env: ta.Dict[str, ta.Union[str, ta.AbstractSet[str]]],
    ) -> ta.Dict[str, ta.Union[str, ta.AbstractSet[str]]]:
        python_full_version = ta.cast(str, env['python_full_version'])
        if python_full_version.endswith('+'):
            env['python_full_version'] = f'{python_full_version}local'
        return env

    @classmethod
    def _format_full_version(cls, info: ta.Any) -> str:
        version = f'{info.major}.{info.minor}.{info.micro}'
        kind = info.releaselevel
        if kind != 'final':
            version += kind[0] + str(info.serial)
        return version

    @classmethod
    def default_environment(cls) -> RequirementEvaluationEnvironment:
        iver = cls._format_full_version(sys.implementation.version)
        implementation_name = sys.implementation.name
        return {
            'implementation_name': implementation_name,
            'implementation_version': iver,
            'os_name': os.name,
            'platform_machine': platform.machine(),
            'platform_release': platform.release(),
            'platform_system': platform.system(),
            'platform_version': platform.version(),
            'python_full_version': platform.python_version(),
            'platform_python_implementation': platform.python_implementation(),
            'python_version': '.'.join(platform.python_version_tuple()[:2]),
            'sys_platform': sys.platform,
        }

    #

    _OPERATORS: ta.ClassVar[ta.Mapping[str, RequirementEvaluationOperator]] = {
        'in': lambda lhs, rhs: lhs in rhs,
        'not in': lambda lhs, rhs: lhs not in rhs,
        '<': lambda _lhs, _rhs: False,
        '<=': operator.eq,
        '==': operator.eq,
        '!=': operator.ne,
        '>=': operator.eq,
        '>': lambda _lhs, _rhs: False,
    }

    MARKERS_REQUIRING_VERSION: ta.ClassVar = frozenset([
        'implementation_version',
        'platform_release',
        'python_full_version',
        'python_version',
    ])

    @classmethod
    def _eval_op(cls, lhs: str, op: RequirementOp, rhs: ta.Union[str, ta.AbstractSet[str]], *, key: str) -> bool:
        op_str = op.serialize()
        if key in cls.MARKERS_REQUIRING_VERSION:
            try:
                spec = Specifier(f'{op_str}{rhs}')
            except InvalidSpecifierError:
                pass
            else:
                return spec.contains(lhs, prereleases=True)

        oper: ta.Optional[RequirementEvaluationOperator] = cls._OPERATORS.get(op_str)
        if oper is None:
            raise UndefinedRequirementComparisonError(f'Undefined {op!r} on {lhs!r} and {rhs!r}.')

        return oper(lhs, rhs)

    #

    MARKERS_ALLOWING_SET: ta.ClassVar = frozenset([
        'extras',
        'dependency_groups',
    ])

    @classmethod
    def _normalize(
            cls,
            lhs: str, rhs: ta.Union[str, ta.AbstractSet[str]], key: str,
    ) -> ta.Tuple[str, ta.Union[str, ta.AbstractSet[str]]]:
        if key == 'extra':
            return (lhs, check.isinstance(rhs, str))
        if key in cls.MARKERS_ALLOWING_SET:
            if isinstance(rhs, str):
                raise UndefinedRequirementComparisonError(f'Marker {key!r} must be a set, not {rhs!r}.')
            return (canonicalize_name(lhs), {canonicalize_name(v) for v in rhs})
        # other environment markers don't have such standards
        return lhs, rhs

    @classmethod
    def _lookup_environment(
            cls,
            environment: ta.Mapping[str, ta.Union[str, ta.AbstractSet[str]]],
            key: str,
    ) -> ta.Union[str, ta.AbstractSet[str]]:
        try:
            return environment[key]
        except KeyError:
            raise UndefinedRequirementEnvironmentNameError(key) from None

    @classmethod
    def evaluate_markers(
            cls,
            markers: RequirementMarkerList, environment: ta.Dict[str, ta.Union[str, ta.AbstractSet[str]]],
    ) -> bool:
        groups: ta.List[ta.List[bool]] = [[]]

        for marker in markers:
            if isinstance(marker, list):
                groups[-1].append(cls.evaluate_markers(marker, environment))
            elif isinstance(marker, tuple):
                lhs, op, rhs = marker

                if isinstance(lhs, RequirementVariable):
                    environment_key = lhs.value
                    lhs_value = cls._lookup_environment(environment, environment_key)
                    rhs_value: ta.Union[str, ta.AbstractSet[str]] = rhs.value
                else:
                    lhs_value = lhs.value
                    environment_key = rhs.value
                    rhs_value = cls._lookup_environment(environment, environment_key)

                if not isinstance(lhs_value, str):
                    raise UndefinedRequirementComparisonError(
                        f'Set-valued marker {environment_key!r} can only be used with the membership form '
                        f'(e.g. "<name>" in {environment_key}); it cannot appear on the left-hand side of '
                        f'{op.serialize()!r}.',
                    )
                lhs_value, rhs_value = cls._normalize(lhs_value, rhs_value, key=environment_key)
                groups[-1].append(cls._eval_op(lhs_value, op, rhs_value, key=environment_key))
            elif marker == 'or':
                groups.append([])
            elif marker == 'and':
                pass
            else:  # pragma: nocover
                raise TypeError(f'Unexpected marker {marker!r}')

        return any(all(item) for item in groups)
