"""ReST-style docstring parsing."""
import re

from .common import DEPRECATION_KEYWORDS
from .common import PARAM_KEYWORDS
from .common import RAISES_KEYWORDS
from .common import RETURNS_KEYWORDS
from .common import YIELDS_KEYWORDS
from .common import Docstring
from .common import DocstringDeprecated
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


# Words that join the words around them into one type, as in ``int or None`` or ``list of str``.
_TYPE_JOINERS = frozenset({'or', 'of', '|'})


def _join_type(words: list[str]) -> str | None:
    """
    Join the words of a field's head that make up one type.

    A type can have spaces inside brackets, as in ``Dict[str, int]``, after a comma, as in ``A, B``, and around ``or``,
    ``of`` and ``|``. Other words in a row are no type, so the field cannot be read.

    :returns: the type, or None if the words are not one
    """

    if len(words) == 1:
        return words[0]
    parts: list[str] = []
    depth = 0
    for word in words:
        if depth > 0:
            parts[-1] += ' ' + word
        elif not parts or (
            parts[-1].endswith(',') or
            parts[-1] in _TYPE_JOINERS or
            word in _TYPE_JOINERS
        ):
            parts.append(word)
        else:
            return None
        for char in word:
            if char in '([{':
                depth += 1
            elif char in ')]}':
                depth -= 1
                if depth < 0:
                    return None
    return ' '.join(parts) if depth == 0 else None


# A field's name and the colon closing it, as docutils reads them: a colon in the name is followed by neither whitespace
# nor a backtick, and the closing one is followed by whitespace or the end of the line. So a line starting with a role,
# as in ``:meth:`run` does stuff.``, is text.
_NAME = r'((?:[^:\n]|:(?![\s`]))*):(?=\s|\Z)'
_FIELD_NAME_PAT = re.compile(_NAME)
# What follows the colon starting a field: a name, or a line with no other colon, as in ``:param x``, which is a field
# that cannot be read.
_STARTS_FIELD = rf'{_NAME}|[^:\n]*$'
_START = rf'^:(?={_STARTS_FIELD})'
_FIELD_START_PAT = re.compile(_START, flags=re.MULTILINE)
# A field ends at the next field, at the end of the text (``\Z``), or at a blank line followed by unindented content
# that starts no field.
_FIELD_PAT = re.compile(
    rf'({_START}.*?)(?={_START}'
    rf'|\n[ \t]*\n(?=[^ \t\n:]|:(?!{_STARTS_FIELD}))|\Z)',
    flags=re.DOTALL | re.MULTILINE,
)
_TYPE_FIELD_PAT = re.compile(r':[ry]?type\b')
_UNINDENTED_PAT = re.compile(r'\n(?=[^ \t\n])')
_VERSION_PAT = re.compile(
    r'^(?P<version>v?((?:\d+)(?:\.[0-9a-z\.]+))) (?P<desc>.+)',
    flags=re.IGNORECASE | re.DOTALL,
)


def _build_meta(args: list[str], desc: str) -> DocstringMeta:
    key = args[0]

    if key in PARAM_KEYWORDS:
        # The field's head is its key, maybe a type, and the param's name.
        type_name = _join_type(args[1:-1]) if len(args) > 2 else None
        if len(args) < 2 or (len(args) > 2 and type_name is None):
            raise ParseError(f'Expected one or two arguments for a {key} keyword.')

        arg_name = args[-1]
        is_optional: bool | None
        if type_name is not None:
            if type_name.endswith('?'):
                is_optional = True
                type_name = type_name[:-1]
            else:
                is_optional = False
        else:
            is_optional = None

        match = re.match(r'.*defaults to (.+)', desc, flags=re.DOTALL)
        default = match.group(1).rstrip('.') if match else None

        return DocstringParam(
            args=args,
            description=desc,
            arg_name=arg_name,
            type_name=type_name,
            is_optional=is_optional,
            default=default,
        )

    if key in RETURNS_KEYWORDS | YIELDS_KEYWORDS:
        type_name = _join_type(args[1:]) if len(args) > 1 else None
        if len(args) > 1 and type_name is None:
            raise ParseError(f'Expected one or no arguments for a {key} keyword.')

        return DocstringReturns(
            args=args,
            description=desc,
            type_name=type_name,
            is_generator=key in YIELDS_KEYWORDS,
        )

    if key in DEPRECATION_KEYWORDS:
        match = _VERSION_PAT.search(desc)

        return DocstringDeprecated(
            args=args,
            version=match.group('version') if match else None,
            description=match.group('desc') if match else desc,
        )

    if key in RAISES_KEYWORDS:
        type_name = _join_type(args[1:]) if len(args) > 1 else None
        if len(args) > 1 and type_name is None:
            raise ParseError(f'Expected one or no arguments for a {key} keyword.')

        return DocstringRaises(
            args=args,
            description=desc,
            type_name=type_name,
        )

    return DocstringMeta(args=args, description=desc)


def parse(text: str | None) -> Docstring:
    """
    Parse the ReST-style docstring into its components.

    :returns: parsed docstring
    """

    ret = Docstring(style=DocstringStyle.REST)
    if not text:
        return ret

    text = cleandoc(normalize_line_endings(text))
    match = _FIELD_START_PAT.search(text)
    if match:
        desc_chunk = text[: match.start()]
        meta_chunk = text[match.start():]
    else:
        desc_chunk = text
        meta_chunk = ''

    parts = desc_chunk.split('\n', 1)
    ret.short_description = parts[0].strip() or None
    if len(parts) > 1:
        long_desc_chunk = parts[1] or ''
        ret.blank_after_short_description = long_desc_chunk.startswith('\n')
        ret.blank_after_long_description = long_desc_chunk.endswith('\n\n')
        ret.long_description = long_desc_chunk.strip() or None

    types: dict[str, str] = {}
    rtypes: dict[str | None, str] = {}
    ytypes: dict[str | None, str] = {}
    # Text between or after the fields, such as an example block, which goes to the long description instead of being
    # dropped.
    loose_chunks: list[str] = []
    loose_start = 0
    for match in _FIELD_PAT.finditer(meta_chunk):
        loose_chunks.append(meta_chunk[loose_start:match.start()])
        loose_start = match.end()
        chunk = match.group(0)
        if not chunk:
            continue

        # A type is a single value, so an unindented line after it ends the field rather than continuing the type.
        if _TYPE_FIELD_PAT.match(chunk):
            unindented = _UNINDENTED_PAT.search(chunk)
            if unindented:
                loose_chunks.append(chunk[unindented.end():])
                chunk = chunk[: unindented.start()]

        stripped = chunk.lstrip(':')
        name_match = _FIELD_NAME_PAT.match(stripped)
        if name_match:
            args_chunk, colon = name_match.group(1), ':'
            desc_chunk = stripped[name_match.end():]
        else:
            args_chunk, colon, desc_chunk = stripped.partition(':')

        args = args_chunk.split()
        if not colon or not args:
            raise ParseError(f'Error parsing meta information near "{excerpt(chunk)}".')

        desc = desc_chunk.strip()

        if '\n' in desc:
            # Dedent every continuation line alike, keeping blank lines and indents relative to each other, as Google
            # does.
            first_line, rest = desc.split('\n', 1)
            desc = first_line + '\n' + dedent(rest)

        # Add special handling for :type a: typename
        if len(args) == 2 and args[0] == 'type':
            if desc:
                types[args[1]] = desc

        elif len(args) in (1, 2) and args[0] in ('rtype', 'ytype'):
            if desc:
                target = ytypes if args[0] == 'ytype' else rtypes
                target[None if len(args) == 1 else args[1]] = desc

        else:
            ret.meta.append(_build_meta(args, desc))

    loose_chunks.append(meta_chunk[loose_start:])
    append_loose(ret, loose_chunks, blank_around=True)

    for meta in ret.meta:
        if isinstance(meta, DocstringParam):
            meta.type_name = meta.type_name or types.get(meta.arg_name)

        elif isinstance(meta, DocstringReturns):
            if meta.is_generator:
                meta.type_name = meta.type_name or ytypes.get(meta.return_name) or rtypes.get(meta.return_name)
            else:
                meta.type_name = meta.type_name or rtypes.get(meta.return_name)

    if not any(isinstance(m, DocstringReturns) for m in ret.meta):
        for return_name, type_name in rtypes.items():
            ret.meta.append(
                DocstringReturns(
                    args=[],
                    type_name=type_name,
                    description=None,
                    is_generator=False,
                    return_name=return_name,
                ),
            )
        for return_name, type_name in ytypes.items():
            ret.meta.append(
                DocstringReturns(
                    args=[],
                    type_name=type_name,
                    description=None,
                    is_generator=True,
                    return_name=return_name,
                ),
            )

    return ret
