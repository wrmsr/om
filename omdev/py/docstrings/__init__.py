"""Parse docstrings as per Sphinx notation."""
# https://github.com/rr-/docstring_parser/tree/4815a6957cb36b67cbf1507b64d594c205eb16d6
# (plus selected non-breaking bugfixes through 1.0.0a1 / aba4f6169863)

from .common import (  # noqa
    Docstring,
    DocstringDeprecated,
    DocstringMeta,
    DocstringParam,
    DocstringRaises,
    DocstringReturns,
    DocstringStyle,
    ParseError,
    RenderingStyle,
)

from .parser import (  # noqa
    parse,
    parse_from_object,
)
