"""
Numpydoc-style docstring parsing.

:see: https://numpydoc.readthedocs.io/en/latest/format.html
"""
import abc
import itertools
import re
import typing as ta

from .common import Docstring
from .common import DocstringDeprecated
from .common import DocstringExample
from .common import DocstringMeta
from .common import DocstringParam
from .common import DocstringRaises
from .common import DocstringReturns
from .common import DocstringStyle
from .common import ParseError
from .common import append_loose
from .common import cleandoc
from .common import dedent
from .common import normalize_line_endings


##


def _pairwise(iterable: ta.Iterable, end=None) -> ta.Iterable:
    left, right = itertools.tee(iterable)
    next(right, None)
    return itertools.zip_longest(left, right, fillvalue=end)


def _clean_str(string: str) -> str | None:
    string = string.strip()
    if len(string) > 0:
        return string
    return None


KV_PAT = re.compile(r'^[^\s].*$', flags=re.MULTILINE)
PARAM_KEY_PAT = re.compile(r'^(?P<name>.*?)(?:\s*:\s*(?P<type>.*?))?$')
PARAM_OPTIONAL_PAT = re.compile(r'(?P<type>.*?)(?:, optional|\(optional\))$')

# Ideally, default value will be specified in the type declaration, for which the following are supported:
#
#   copy : bool, default True
#   copy : bool, default=True
#   copy : bool, default: True
#
PARAM_DEFAULT_PAT = re.compile(
    r'(?P<type>.*?)(?:, default|\(default\))(?: | |=| = |= |: |)*(?P<value>.*)$',
)

# If the default value isn't specified in the type declaration, it might be in the description. There isn't any formal
# grammar for this in numpydoc, but we can make some educated guesses. A bare "default" followed by a word is left out,
# since prose such as "the default engine" or "by default only" reads the same.
PARAM_DEFAULT_IN_DESC_PAT = re.compile(
    r'(?<!\S)[Dd]efault(?:s to |\s*(?:is|[=:])\s*)(?P<value>(?:[\'"]).*?(?:[\'"])|[\w\-\.]*\w)',
)

# The colon after a return's name is not one of a role's, as in a type alone such as ``:class:`numpy.ndarray```.
RETURN_KEY_PAT = re.compile(
    r'^(?:(?P<name>.*?)\s*:(?!`|[\w.+-]+(?::[\w.+-]+)*:`)\s*)?(?P<type>.*?)$',
)

# One exception type: a dotted name, maybe marked as Sphinx does it (``~pkg.Error``) or quoted (```Error```), with an
# optional subscript.
_EXCEPTION_TYPE = r'`?[~!]?[A-Za-z_][\w.]*(?:\[[^\]\n]*\])?`?'

# A raises item's head that starts its description after a type and a colon, as in ``ValueError : if bad.``, which
# napoleon reads too.
_RAISES_HEAD_PAT = re.compile(
    rf'(?P<type>{_EXCEPTION_TYPE})[ \t]*:(?:[ \t]+(?P<desc>.*)|[ \t]*)',
)


class Section:
    """
    Numpydoc section parser.

    :param title: section title. For most sections, this is a heading like "Parameters" which appears on its own line,
        underlined by en-dashes ('-') on the following line.
    :param key: meta key string. In the parsed ``DocstringMeta`` instance this will be the first element of the ``args``
        attribute list.
    """

    def __init__(self, title: str, key: str) -> None:
        super().__init__()

        self.title = title
        self.key = key

    @property
    def title_pattern(self) -> str:
        """
        Regular expression pattern matching this section's header.

        This pattern will match this instance's ``title`` attribute in an anonymous group.
        """

        # As in napoleon, the underline may be shorter or longer than the title, and made of equals signs as a ReST
        # heading's may be.
        return rf'^({re.escape(self.title)})\s*?\n(?:-{{2,}}|={{2,}})\s*$'

    def parse(self, text: str) -> ta.Iterator[DocstringMeta]:
        """
        Parse ``DocstringMeta`` objects from the body of this section.

        :param text: section body text. Should be cleaned with ``inspect.cleandoc`` before parsing.
        """

        yield DocstringMeta([self.key], description=_clean_str(text))


class _KVSection(Section, abc.ABC):
    """
    Base parser for numpydoc sections with key-value syntax.

    E.g. sections that look like this:
        key
            value
        key2 : type
            values can also span...
            ... multiple lines
    """

    @abc.abstractmethod
    def _parse_item(self, key: str, value: str) -> DocstringMeta:
        raise NotImplementedError

    def parse(self, text: str) -> ta.Iterator[DocstringMeta]:
        for match, next_match in _pairwise(KV_PAT.finditer(text)):
            start = match.end()
            end = next_match.start() if next_match is not None else None
            value = text[start:end]
            yield self._parse_item(
                key=match.group(),
                value=cleandoc(value),
            )


class _SphinxSection(Section):
    """
    Base parser for numpydoc sections with sphinx-style syntax.

    E.g. sections that look like this:
        .. title:: something
            possibly over multiple lines
    """

    @property
    def title_pattern(self) -> str:
        return rf'^\.\.\s*({re.escape(self.title)})\s*::'


class ParamSection(_KVSection):
    """
    Parser for numpydoc parameter sections.

    E.g. any section that looks like this:
        arg_name
            arg_description
        arg_2 : type, optional
            descriptions can also span...
            ... multiple lines
    """

    def _parse_item(self, key: str, value: str) -> DocstringParam:
        # The key is a single line, which the pattern always matches.
        match = PARAM_KEY_PAT.match(key)
        if match is None:
            raise ParseError
        arg_name: str = match.group('name')
        type_name: str | None = match.group('type')
        is_optional: bool | None = None
        default: str | None = None
        if type_name is not None:
            is_optional = False
            # "optional" may come before the default or after it.
            for pat in (
                PARAM_OPTIONAL_PAT,
                PARAM_DEFAULT_PAT,
                PARAM_OPTIONAL_PAT,
            ):
                m = pat.match(type_name)
                if m is not None:
                    type_name = m.group('type')
                    is_optional = True
                    if pat is PARAM_DEFAULT_PAT:
                        default = m.group('value')

        # If the default wasn't specified in the type declaration, try and see if we can find it in the description.
        if len(value) > 0 and default is None:
            default_match = PARAM_DEFAULT_IN_DESC_PAT.search(value)
            if default_match is not None:
                default = default_match.group('value')

        return DocstringParam(
            args=[self.key, arg_name],
            description=_clean_str(value),
            arg_name=arg_name,
            type_name=type_name,
            is_optional=is_optional,
            default=default,
        )


class RaisesSection(_KVSection):
    """
    Parser for numpydoc raises sections.

    E.g. any section that looks like this:
        ValueError
            A description of what might raise ValueError
    """

    def _parse_item(self, key: str, value: str) -> DocstringRaises:
        head = _RAISES_HEAD_PAT.fullmatch(key)
        if head is not None:
            key = head.group('type')
            first = (head.group('desc') or '').strip()
            if first:
                value = f'{first}\n{value}' if value else first

        return DocstringRaises(
            args=[self.key, key],
            description=_clean_str(value),
            type_name=key if len(key) > 0 else None,
        )


class ReturnsSection(_KVSection):
    """
    Parser for numpydoc returns sections.

    E.g. any section that looks like this:
        return_name : type
            A description of this returned value
        another_type
            Return names are optional, types are required
    """

    is_generator = False

    def _parse_item(self, key: str, value: str) -> DocstringReturns:
        match = RETURN_KEY_PAT.match(key)
        if match is not None:
            return_name = match.group('name')
            type_name = match.group('type')
        else:
            return_name = None
            type_name = None

        return DocstringReturns(
            args=[self.key],
            description=_clean_str(value),
            type_name=type_name,
            is_generator=self.is_generator,
            return_name=return_name,
        )


class YieldsSection(ReturnsSection):
    """Parser for numpydoc generator "yields" sections."""

    is_generator = True


def _split_directive(text: str) -> tuple[str, str]:
    """
    Split a directive from the unindented text that follows its body.

    The body is the directive's first line and the indented lines after it. It ends at a blank line followed by an
    unindented one.
    """

    lines = text.split('\n')
    for i in range(2, len(lines)):
        line = lines[i]
        if line and not line[0].isspace() and not lines[i - 1].strip():
            return '\n'.join(lines[:i]), '\n'.join(lines[i:])
    return text, ''


class DeprecationSection(_SphinxSection):
    """Parser for numpydoc "deprecation warning" sections."""

    def parse(self, text: str) -> ta.Iterator[DocstringDeprecated]:
        version, _, desc = text.partition('\n')

        yield DocstringDeprecated(
            args=[self.key],
            description=_clean_str(cleandoc(desc)),
            version=_clean_str(version),
        )


class ExamplesSection(Section):
    """
    Parser for numpydoc examples sections.

    E.g. any section that looks like this:
        >>> import numpy.matlib
        >>> np.matlib.empty((2, 2))    # filled with random data
        matrix([[  6.76425276e-320,   9.79033856e-307], # random
                [  7.39337286e-309,   3.22135945e-309]])
        >>> np.matlib.empty((2, 2), dtype=int)
        matrix([[ 6600475,        0], # random
                [ 6586976, 22740995]])
    """

    def parse(self, text: str) -> ta.Iterator[DocstringMeta]:
        """
        Parse ``DocstringExample`` objects from the body of this section.

        :param text: section body text. Should be cleaned with ``cleandoc`` before parsing.
        """

        lines = dedent(text).strip().splitlines()
        # Walk an index instead of popping from the front, which is quadratic in the number of lines.
        i = 0
        while i < len(lines):
            snippet_lines = []
            description_lines = []
            while i < len(lines) and lines[i].startswith('>>>'):
                snippet_lines.append(lines[i])
                i += 1
            while i < len(lines) and not lines[i].startswith('>>>'):
                description_lines.append(lines[i])
                i += 1
            yield DocstringExample(
                [self.key],
                snippet='\n'.join(snippet_lines) if snippet_lines else None,
                description='\n'.join(description_lines),
            )


DEFAULT_SECTIONS = [
    ParamSection('Parameters', 'param'),
    ParamSection('Params', 'param'),
    ParamSection('Arguments', 'param'),
    ParamSection('Args', 'param'),
    ParamSection('Other Parameters', 'other_param'),
    ParamSection('Other Params', 'other_param'),
    ParamSection('Other Arguments', 'other_param'),
    ParamSection('Other Args', 'other_param'),
    ParamSection('Receives', 'receives'),
    ParamSection('Receive', 'receives'),
    RaisesSection('Raises', 'raises'),
    RaisesSection('Raise', 'raises'),
    RaisesSection('Warns', 'warns'),
    RaisesSection('Warn', 'warns'),
    ParamSection('Attributes', 'attribute'),
    ParamSection('Attribute', 'attribute'),
    ReturnsSection('Returns', 'returns'),
    ReturnsSection('Return', 'returns'),
    YieldsSection('Yields', 'yields'),
    YieldsSection('Yield', 'yields'),
    ExamplesSection('Examples', 'examples'),
    ExamplesSection('Example', 'examples'),
    Section('Warnings', 'warnings'),
    Section('Warning', 'warnings'),
    Section('See Also', 'see_also'),
    Section('Related', 'see_also'),
    Section('Notes', 'notes'),
    Section('Note', 'notes'),
    Section('References', 'references'),
    Section('Reference', 'references'),
    DeprecationSection('deprecated', 'deprecation'),
]


class NumpydocParser:
    """Parser for numpydoc-style docstrings."""

    def __init__(self, sections: ta.Iterable[Section] | None = None) -> None:
        """
        Setup sections.

        :param sections: Recognized sections or None to defaults.
        """

        super().__init__()

        sections = sections or DEFAULT_SECTIONS
        self.sections = {s.title: s for s in sections}
        self._setup()

    def _setup(self) -> None:
        self.titles_re = re.compile(
            r'|'.join(s.title_pattern for s in self.sections.values()),
            flags=re.MULTILINE,
        )

    def add_section(self, section: Section) -> None:
        """
        Add or replace a section.

        :param section: The new section.
        """

        self.sections[section.title] = section
        self._setup()

    def parse(self, text: str | None) -> Docstring:
        """
        Parse the numpy-style docstring into its components.

        :returns: parsed docstring
        """

        ret = Docstring(style=DocstringStyle.NUMPYDOC)
        if not text:
            return ret

        # Clean according to PEP-0257
        text = cleandoc(normalize_line_endings(text))

        # Find first title and split on its position
        match = self.titles_re.search(text)
        if match:
            desc_chunk = text[: match.start()]
            meta_chunk = text[match.start():]
        else:
            desc_chunk = text
            meta_chunk = ''

        # Break description into short and long parts
        parts = desc_chunk.split('\n', 1)
        ret.short_description = parts[0].strip() or None
        if len(parts) > 1:
            long_desc_chunk = parts[1] or ''
            ret.blank_after_short_description = long_desc_chunk.startswith('\n')
            ret.blank_after_long_description = long_desc_chunk.endswith('\n\n')
            ret.long_description = long_desc_chunk.strip() or None

        # Text after a directive's body, which goes to the long description.
        loose_chunks: list[str] = []
        for match, nextmatch in _pairwise(self.titles_re.finditer(meta_chunk)):
            if match is None:
                raise ParseError
            title = next(g for g in match.groups() if g is not None)
            factory = self.sections[title]

            # section chunk starts after the header, ends at the start of the next header
            start = match.end()
            end = nextmatch.start() if nextmatch is not None else None
            chunk = meta_chunk[start:end]
            if isinstance(factory, _SphinxSection):
                chunk, loose = _split_directive(chunk)
                if loose.strip():
                    loose_chunks.append(loose.strip())
            ret.meta.extend(factory.parse(chunk))

        append_loose(ret, loose_chunks)

        return ret


_default_parser: NumpydocParser | None = None
_default_parser_sections: tuple[list[Section], list[str]] = ([], [])


def parse(text: str | None) -> Docstring:
    """
    Parse the numpy-style docstring into its components.

    :returns: parsed docstring
    """

    global _default_parser, _default_parser_sections
    # Building a parser compiles its title regex, so reuse one until DEFAULT_SECTIONS changes: a section added, removed
    # or replaced, or a title changed in place.
    sections = (list(DEFAULT_SECTIONS), [s.title for s in DEFAULT_SECTIONS])
    if _default_parser is None or sections != _default_parser_sections:
        _default_parser = NumpydocParser()
        _default_parser_sections = sections
    return _default_parser.parse(text)
