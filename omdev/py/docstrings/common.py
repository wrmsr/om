"""Common methods for parsing."""
import enum


##


PARAM_KEYWORDS = {
    'arg',
    'argument',
    'attribute',
    'key',
    'keyword',
    'kwarg',
    'kwparam',
    'param',
    'parameter',
}

RAISES_KEYWORDS = {
    'except',
    'exception',
    'raise',
    'raises',
}

DEPRECATION_KEYWORDS = {
    'deprecated',
    'deprecation',
}

RETURNS_KEYWORDS = {
    'return',
    'returns',
}

YIELDS_KEYWORDS = {
    'yield',
    'yields',
}

EXAMPLES_KEYWORDS = {
    'example',
    'examples',
}


##


def normalize_line_endings(text: str) -> str:
    """
    Turn Windows and old Mac line endings into plain newlines.

    ``inspect.cleandoc`` splits lines on ``\\n`` only, so a ``\\r`` stays at the end of each line. From Python 3.13 on
    it measures indentation by stripping spaces only, so a blank line holding just ``\\r`` counts as unindented text and
    nothing gets dedented.
    """

    return text.replace('\r\n', '\n').replace('\r', '\n')


def cleandoc(text: str) -> str:
    """
    Dedent a docstring as ``inspect.cleandoc`` did before Python 3.13.

    From 3.13 on, ``inspect.cleandoc`` measures indentation by stripping spaces only, so a blank line holding a tab or a
    form feed counts as text with no indent and nothing gets dedented. Here every line holding only whitespace counts as
    blank, on every version.
    """

    lines = text.expandtabs().split('\n')
    margin = None
    for line in lines[1:]:
        content = len(line.lstrip())
        if content:
            indent = len(line) - content
            margin = indent if margin is None else min(margin, indent)
    lines[0] = lines[0].lstrip()
    if margin is not None:
        lines[1:] = [line[margin:] for line in lines[1:]]
    # A line holding only whitespace longer than the margin, such as a tab or a form feed, is blank too.
    while lines and not lines[-1].strip():
        lines.pop()
    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    return '\n'.join(lines[start:])


def dedent(text: str) -> str:
    """
    Remove the indent all lines share, as ``textwrap.dedent`` does.

    A line holding only whitespace counts as blank and is emptied, on every version. ``textwrap.dedent`` only treats
    spaces and tabs as whitespace before Python 3.14, so there a line holding a form feed or vertical tab kept
    everything from being dedented.
    """

    lines = text.split('\n')
    indents = [
        line[: len(line) - len(line.lstrip())]
        for line in lines
        if line.strip()
    ]
    if indents:
        lo = min(indents)
        hi = max(indents)
        cut = len(lo)
        for i, c in enumerate(lo):
            if c != hi[i]:
                cut = i
                break
    else:
        cut = 0
    return '\n'.join(line[cut:] if line.strip() else '' for line in lines)


def excerpt(text: str, limit: int = 60) -> str:
    """Shorten text quoted in an error message to its first characters."""

    return text if len(text) <= limit else text[:limit] + '...'


##


class ParseError(RuntimeError):
    """Base class for all parsing related errors."""


##


class DocstringStyle(enum.Enum):
    """Docstring style."""

    REST = 1
    GOOGLE = 2
    NUMPYDOC = 3
    EPYDOC = 4
    AUTO = 255


class RenderingStyle(enum.Enum):
    """Rendering style when unparsing parsed docstrings."""

    COMPACT = 1
    CLEAN = 2
    EXPANDED = 3


##


class DocstringMeta:
    """
    Docstring meta information.

    Symbolizes lines in form of

        :param arg: description
        :raises ValueError: if something happens
    """

    def __init__(
            self,
            args: list[str],
            description: str | None,
    ) -> None:
        """
        Initialize self.

        :param args: list of arguments. The exact content of this variable is dependent on the kind of docstring; it's
            used to distinguish between custom docstring meta information items.
        :param description: associated docstring description.
        """

        super().__init__()

        self.args = args
        self.description = description


class DocstringParam(DocstringMeta):
    """DocstringMeta symbolizing :param metadata."""

    def __init__(
            self,
            args: list[str],
            description: str | None,
            arg_name: str,
            type_name: str | None,
            is_optional: bool | None,
            default: str | None,
    ) -> None:
        """Initialize self."""

        super().__init__(args, description)

        self.arg_name = arg_name
        self.type_name = type_name
        self.is_optional = is_optional
        self.default = default


class DocstringReturns(DocstringMeta):
    """DocstringMeta symbolizing :returns or :yields metadata."""

    def __init__(
            self,
            args: list[str],
            description: str | None,
            type_name: str | None,
            is_generator: bool,
            return_name: str | None = None,
    ) -> None:
        """Initialize self."""

        super().__init__(args, description)

        self.type_name = type_name
        self.is_generator = is_generator
        self.return_name = return_name


class DocstringRaises(DocstringMeta):
    """DocstringMeta symbolizing :raises metadata."""

    def __init__(
            self,
            args: list[str],
            description: str | None,
            type_name: str | None,
    ) -> None:
        """Initialize self."""

        super().__init__(args, description)

        self.type_name = type_name
        self.description = description


class DocstringDeprecated(DocstringMeta):
    """DocstringMeta symbolizing deprecation metadata."""

    def __init__(
            self,
            args: list[str],
            description: str | None,
            version: str | None,
    ) -> None:
        """Initialize self."""

        super().__init__(args, description)

        self.version = version
        self.description = description


class DocstringExample(DocstringMeta):
    """DocstringMeta symbolizing example metadata."""

    def __init__(
            self,
            args: list[str],
            snippet: str | None,
            description: str | None,
    ) -> None:
        """Initialize self."""

        super().__init__(args, description)

        self.snippet = snippet
        self.description = description


##


class Docstring:
    """Docstring object representation."""

    def __init__(
            self,
            style: DocstringStyle | None = None,
    ) -> None:
        """Initialize self."""

        super().__init__()

        self.short_description: str | None = None
        self.long_description: str | None = None
        self.blank_after_short_description = False
        self.blank_after_long_description = False
        self.meta: list[DocstringMeta] = []
        self.style: DocstringStyle | None = style

    @property
    def description(self) -> str | None:
        """
        Return the full description of the function

        Returns None if the docstring did not include any description
        """

        ret = []
        if self.short_description:
            ret.append(self.short_description)
            if self.blank_after_short_description:
                ret.append('')
        if self.long_description:
            ret.append(self.long_description)

        if not ret:
            return None

        return '\n'.join(ret)

    @property
    def params(self) -> list[DocstringParam]:
        """Return a list of information on function params."""

        return [item for item in self.meta if isinstance(item, DocstringParam)]

    @property
    def raises(self) -> list[DocstringRaises]:
        """Return a list of information on the exceptions that the function may raise."""

        return [item for item in self.meta if isinstance(item, DocstringRaises)]

    @property
    def returns(self) -> DocstringReturns | None:
        """
        Return a single information on function return.

        Takes the first return information.
        """

        for item in self.meta:
            if isinstance(item, DocstringReturns):
                return item
        return None

    @property
    def many_returns(self) -> list[DocstringReturns]:
        """Return a list of information on function return."""

        return [item for item in self.meta if isinstance(item, DocstringReturns)]

    @property
    def deprecation(self) -> DocstringDeprecated | None:
        """Return a single information on function deprecation notes."""

        for item in self.meta:
            if isinstance(item, DocstringDeprecated):
                return item
        return None

    @property
    def examples(self) -> list[DocstringExample]:
        """Return a list of information on function examples."""

        return [item for item in self.meta if isinstance(item, DocstringExample)]


##


def append_loose(
        ret: Docstring,
        chunks: list[str],
        *,
        blank_around: bool = False,
) -> None:
    """Attach loose text found among or after fields or sections to a docstring."""

    loose = '\n\n'.join(part.strip() for part in chunks if part.strip())
    if not loose:
        return

    if ret.short_description is None and ret.long_description is None:
        # With nothing before the fields, the text is the description, as if written before them.
        parts = loose.split('\n', 1)
        ret.short_description = parts[0].strip() or None
        if len(parts) > 1:
            long_desc_chunk = parts[1] or ''
            ret.blank_after_short_description = long_desc_chunk.startswith('\n')
            ret.blank_after_long_description = blank_around or long_desc_chunk.endswith('\n\n')
            ret.long_description = long_desc_chunk.strip() or None
        elif blank_around:
            ret.blank_after_short_description = True
        return

    ret.long_description = (
        f'{ret.long_description}\n\n{loose}'
        if ret.long_description
        else loose
    )
    if blank_around:
        ret.blank_after_short_description = True
        ret.blank_after_long_description = True
