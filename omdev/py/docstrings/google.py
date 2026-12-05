"""Google-style docstring parsing."""
import enum
import re
import typing as ta

from .common import EXAMPLES_KEYWORDS
from .common import PARAM_KEYWORDS
from .common import RAISES_KEYWORDS
from .common import RETURNS_KEYWORDS
from .common import YIELDS_KEYWORDS
from .common import Docstring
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
from .common import excerpt
from .common import normalize_line_endings


##


class SectionType(enum.IntEnum):
    """Types of sections."""

    SINGULAR = 0
    """For sections like examples."""

    MULTIPLE = 1
    """For sections like params."""

    SINGULAR_OR_MULTIPLE = 2
    """For sections like returns or yields."""


class Section(ta.NamedTuple):
    """A docstring section."""

    title: str
    key: str
    type: SectionType


_GOOGLE_ARG_DESC_PAT = re.compile(r'.*\. Defaults to (.+)\.')
_MULTIPLE_PATTERN = re.compile(
    r'(\s*[^:\s]+:)|'  # simple word:
    r'([^:]*\]:.*)|'  # name[type]:
    r'(\s*\w+(?:\s*\|\s*\w+)+:)',  # word | word | ... :  (PEP 604 union)
)

# One member of a union type: a dotted name with an optional subscript, such as ``None``, ``np.ndarray`` or
# ``dict[str, int]``.
_UNION_MEMBER_PAT = re.compile(r'[A-Za-z_][\w.]*(?:\[[^:]*\])?')

# A named return's head, as in ``x (int):``, whole on its line.
_NAMED_RETURN_HEAD_PAT = re.compile(
    r'[ \t]*[A-Za-z_]\w*[ \t]+\((?:[^()\n]|\([^()\n]*\))+\)[ \t]*:(?:\s|$)',
)


def _is_union_head(text: str) -> bool:
    """
    Tell whether an item starts with a union type and a colon.

    The members are split at each ``|`` outside brackets, as in ``dict[str, int | None] | None:``, in one pass over the
    head.
    """

    colon = text.find(':')
    if colon < 0:
        return False
    head = text[:colon]
    if '|' not in head or '\n' in head.strip():
        return False
    members = []
    depth = start = 0
    for i, char in enumerate(head):
        if char == '[':
            depth += 1
        elif char == ']':
            depth -= 1
            if depth < 0:
                return False
        elif char == '|' and not depth:
            members.append(head[start:i])
            start = i + 1
    members.append(head[start:])
    return not depth and all(
        _UNION_MEMBER_PAT.fullmatch(member.strip()) for member in members
    )


def _join_wrapped(text: str) -> str:
    """
    Join the lines of a wrapped item head into one line.

    Lines are joined with a space, as wrapped prose and types are written, except right inside brackets: ``List[`` and
    ``int]`` give ``List[int]``.
    """

    joined = ''
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if joined and not joined.endswith(('(', '[', '{')):
            if not line.startswith((')', ']', '}')):
                joined += ' '
        joined += line
    return joined


def _split_typed_arg(text: str) -> tuple[str, str] | None:
    """
    Split a parameter name and the type in parentheses after it.

    The type ends at the parenthesis matching the opening one, found in a single pass, so anything after it is ignored.
    """

    text = text.lstrip()
    opening = text.find('(', 1)
    if opening < 0:
        return None
    name = text[:opening].rstrip()
    if not name:
        return None
    depth = 0
    for closing in range(opening, len(text)):
        if text[closing] in '([{':
            depth += 1
        elif text[closing] in ')]}':
            depth -= 1
            if depth == 0:
                break
    else:
        return None
    type_name = text[opening + 1:closing].strip()
    if not type_name:
        return None
    return name, type_name


DEFAULT_SECTIONS = [
    Section('Arguments', 'param', SectionType.MULTIPLE),
    Section('Args', 'param', SectionType.MULTIPLE),
    Section('Parameters', 'param', SectionType.MULTIPLE),
    Section('Params', 'param', SectionType.MULTIPLE),
    Section('Raises', 'raises', SectionType.MULTIPLE),
    Section('Exceptions', 'raises', SectionType.MULTIPLE),
    Section('Except', 'raises', SectionType.MULTIPLE),
    Section('Attributes', 'attribute', SectionType.MULTIPLE),
    Section('Example', 'examples', SectionType.SINGULAR),
    Section('Examples', 'examples', SectionType.SINGULAR),
    Section('Returns', 'returns', SectionType.SINGULAR_OR_MULTIPLE),
    Section('Yields', 'yields', SectionType.SINGULAR_OR_MULTIPLE),
]


class GoogleParser:
    """Parser for Google-style docstrings."""

    def __init__(
            self,
            sections: list[Section] | None = None,
            *,
            title_colon: bool = True,
            meta_separators: ta.Sequence[str] = ':-',
    ) -> None:
        """
        Setup sections.

        :param sections: Recognized sections or None to defaults.
        :param title_colon: require colon after section title.
        """

        super().__init__()

        if not sections:
            sections = DEFAULT_SECTIONS
        self.sections = {s.title: s for s in sections}
        self.title_colon = title_colon
        self.meta_separators = meta_separators
        self._setup()

    def _setup(self) -> None:
        if self.title_colon:
            colon = ':'
        else:
            colon = ''

        self.titles_re = re.compile(
            '^(' +
            '|'.join(f'({re.escape(t)})' for t in self.sections) +
            ')' +
            colon +
            '[ \t\r\f\v]*$',
            flags=re.MULTILINE,
        )

    def _build_meta(self, text: str, title: str) -> DocstringMeta:
        """
        Build docstring element.

        :param text: docstring element text
        :param title: title of section containing element
        :return:
        """

        section = self.sections[title]

        if (
            (
                section.type == SectionType.SINGULAR_OR_MULTIPLE and
                not _MULTIPLE_PATTERN.match(text) and
                not _is_union_head(text) and
                not _NAMED_RETURN_HEAD_PAT.match(text)
            ) or
            section.type == SectionType.SINGULAR
        ):
            return self._build_single_meta(section, text)

        seps = self.meta_separators
        for sep in seps:
            if sep not in text:
                continue

            # Split spec and description
            before, desc = text.split(sep, 1)
            if before and '\n' in before:
                before = _join_wrapped(before)
            # Spaces before the separator, as in ``x : text``, set it off.
            before = before.rstrip()

            if desc:
                # The spaces after the separator set the description off.
                desc = desc.lstrip(' \t')
                if '\n' in desc:
                    # Dedent every continuation line alike. cleandoc would strip the first of them entirely and lose its
                    # indent relative to the rest.
                    first_line, rest = desc.split('\n', 1)
                    # A first line of only whitespace is blank, as the others.
                    if not first_line.strip():
                        first_line = ''
                    desc = first_line + '\n' + dedent(rest)
                elif not desc.strip():
                    desc = ''
                desc = desc.strip('\n')

            return self._build_multi_meta(section, before, desc)

        raise ParseError(f'Expected some separator {seps!r} in {excerpt(text)!r}.')

    @staticmethod
    def _build_single_meta(section: Section, desc: str) -> DocstringMeta:
        if section.key in RETURNS_KEYWORDS | YIELDS_KEYWORDS:
            return DocstringReturns(
                args=[section.key],
                description=desc,
                type_name=None,
                is_generator=section.key in YIELDS_KEYWORDS,
            )

        if section.key in RAISES_KEYWORDS:
            return DocstringRaises(
                args=[section.key],
                description=desc,
                type_name=None,
            )

        if section.key in EXAMPLES_KEYWORDS:
            return DocstringExample(
                args=[section.key],
                snippet=None,
                description=desc,
            )

        if section.key in PARAM_KEYWORDS:
            raise ParseError('Expected parameter name.')

        return DocstringMeta(args=[section.key], description=desc)

    @staticmethod
    def _build_multi_meta(
            section: Section,
            before: str,
            desc: str,
    ) -> DocstringMeta:
        if section.key in PARAM_KEYWORDS:
            typed_arg = _split_typed_arg(before)
            if typed_arg:
                arg_name, type_name = typed_arg
                if type_name.endswith(', optional'):
                    is_optional = True
                    type_name = type_name[:-10]
                elif type_name.endswith('(optional)'):
                    is_optional = True
                    type_name = type_name[:-10].rstrip()
                elif type_name.endswith('?'):
                    is_optional = True
                    type_name = type_name[:-1]
                else:
                    is_optional = False
            else:
                arg_name, type_name = before, None
                is_optional = None

            match = _GOOGLE_ARG_DESC_PAT.match(desc)
            default = match.group(1) if match else None

            return DocstringParam(
                args=[section.key, before],
                description=desc,
                arg_name=arg_name,
                type_name=type_name,
                is_optional=is_optional,
                default=default,
            )
        if section.key in RETURNS_KEYWORDS | YIELDS_KEYWORDS:
            named = _NAMED_RETURN_HEAD_PAT.match(before + ':')
            typed = _split_typed_arg(before) if named else None
            return DocstringReturns(
                args=[section.key, before],
                description=desc,
                type_name=typed[1] if typed else before,
                is_generator=section.key in YIELDS_KEYWORDS,
                return_name=typed[0] if typed else None,
            )
        if section.key in RAISES_KEYWORDS:
            return DocstringRaises(
                args=[section.key, before], description=desc, type_name=before,
            )
        return DocstringMeta(args=[section.key, before], description=desc)

    def add_section(self, section: Section) -> None:
        """
        Add or replace a section.

        :param section: The new section.
        """

        self.sections[section.title] = section
        self._setup()

    def parse(self, text: str | None) -> Docstring:
        """
        Parse the Google-style docstring into its components.

        :returns: parsed docstring
        """

        ret = Docstring(style=DocstringStyle.GOOGLE)
        if not text:
            return ret

        text = normalize_line_endings(text)

        # A title on the first line has no summary before it. Push it below one so that cleandoc dedents it with its
        # entries instead of stripping only the first line and leaving the entries flush with the title.
        if self.titles_re.match(text.lstrip()):
            text = '\n' + text

        # Clean according to PEP-0257
        text = cleandoc(text)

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

        # Split by sections determined by titles
        matches = list(self.titles_re.finditer(meta_chunk))
        if not matches:
            return ret

        splits = []
        for j in range(len(matches) - 1):
            splits.append((matches[j].end(), matches[j + 1].start()))

        splits.append((matches[-1].end(), len(meta_chunk)))

        # A list rather than a dict, so that a section whose title appears twice keeps both of its chunks.
        chunks: list[tuple[str, str]] = []
        # Unindented text after a section, which goes to the long description instead of being dropped.
        loose: list[str] = []
        for j, (start, end) in enumerate(splits):
            title = matches[j].group(1)
            if title not in self.sections:
                continue

            # An unindented line ends the section, as in issue #29.
            meta_details = meta_chunk[start:end]
            unknown_meta = re.search(r'\n\S', meta_details)
            if unknown_meta is not None:
                loose.append(meta_details[unknown_meta.start():])
                meta_details = meta_details[: unknown_meta.start()]

            chunks.append((title, meta_details.strip('\n')))

        append_loose(ret, loose, blank_around=True)

        if not chunks:
            return ret

        # Add elements from each chunk
        for title, chunk in chunks:
            # Determine indent
            indent_match = re.search(r'^\s*', chunk)
            if not indent_match:
                raise ParseError(f'Can\'t infer indent from "{excerpt(chunk)}"')

            indent = indent_match.group()

            # Check for singular elements
            if self.sections[title].type in [
                SectionType.SINGULAR,
                SectionType.SINGULAR_OR_MULTIPLE,
            ]:
                part = cleandoc(chunk)
                ret.meta.append(self._build_meta(part, title))
                continue

            # Split based on lines which have exactly that indent
            _re = '^' + indent + r'(?=\S)'

            c_matches = list(re.finditer(_re, chunk, flags=re.MULTILINE))
            if not c_matches:
                raise ParseError(f'No specification for "{title}": "{excerpt(chunk)}"')

            c_splits = []
            for j in range(len(c_matches) - 1):
                c_splits.append((c_matches[j].end(), c_matches[j + 1].start()))
            c_splits.append((c_matches[-1].end(), len(chunk)))

            for start, end in c_splits:
                part = chunk[start:end].strip('\n')
                ret.meta.append(self._build_meta(part, title))

        return ret


_default_parser: GoogleParser | None = None
_default_parser_sections: tuple[Section, ...] = ()


def parse(text: str | None) -> Docstring:
    """
    Parse the Google-style docstring into its components.

    :returns: parsed docstring
    """

    global _default_parser, _default_parser_sections
    # Building a parser compiles its title regex, so reuse one until DEFAULT_SECTIONS changes.
    sections = tuple(DEFAULT_SECTIONS)
    if _default_parser is None or sections != _default_parser_sections:
        _default_parser = GoogleParser()
        _default_parser_sections = sections
    return _default_parser.parse(text)
