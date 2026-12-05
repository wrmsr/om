# Copyright (c) 2007-2009, Mathieu Fenniak
# Copyright (c) The Contributors
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
# following conditions are met:
#
# * Redistributions of source code must retain the above copyright notice, this list of conditions and the following
#   disclaimer.
# * Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
#   disclaimer in the documentation and/or other materials provided with the distribution.
# * The name of the author may not be used to endorse or promote products derived from this software without specific
#   prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
# INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
# SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
# WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
# Original Author: Mathieu Fenniak
"""The query-text side of the native API: converting `:name` placeholder queries into what the server wants."""
import collections
import enum
import typing as ta

from ..errors import InterfaceError


##


class State(enum.Enum):
    OUT = enum.auto()  # outside quoted string
    IN_SQ = enum.auto()  # inside single-quote string '...'
    IN_QI = enum.auto()  # inside quoted identifier   "..."
    IN_ES = enum.auto()  # inside escaped single-quote string, E'...'
    IN_PN = enum.auto()  # inside parameter name eg. :name
    IN_CO = enum.auto()  # inside inline comment eg. --
    IN_DQ = enum.auto()  # inside dollar-quoted string eg. $$...$$
    IN_BQ = enum.auto()  # inside block quote eg. /* ... */


def to_statement(query: str) -> tuple[str, ta.Callable[[ta.Mapping[str, ta.Any]], tuple[ta.Any, ...]]]:
    in_quote_escape = False
    tag: str | None = None
    nesting_level: list[str | None] = []
    placeholders: list[str] = []
    output_query: list[str] = []
    state = State.OUT
    prev_c: str | None = None
    for i, c in enumerate(query):
        if i + 1 < len(query):
            next_c: str | None = query[i + 1]
        else:
            next_c = None

        if state == State.OUT:
            if c == "'":
                output_query.append(c)
                if prev_c is not None and prev_c in 'Ee':
                    state = State.IN_ES
                else:
                    state = State.IN_SQ

            elif c == '"':
                output_query.append(c)
                state = State.IN_QI

            elif c == '-':
                output_query.append(c)
                if prev_c == '-':
                    state = State.IN_CO

            elif c == '*':
                output_query.append(c)
                if prev_c == '/':
                    state = State.IN_BQ
                    nesting_level = [None]

            elif c == '$':
                output_query.append(c)
                state = State.IN_DQ
                nesting_level = []
                tag = ''

            elif (
                    c == ':' and
                    next_c is not None and
                    next_c.isidentifier() and
                    prev_c != ':'
            ):
                state = State.IN_PN
                placeholders.append('')

            else:
                output_query.append(c)

        elif state == State.IN_SQ:
            if c == "'":
                if in_quote_escape:
                    in_quote_escape = False
                elif next_c == "'":
                    in_quote_escape = True
                else:
                    state = State.OUT
            output_query.append(c)

        elif state == State.IN_QI:
            if c == '"':
                state = State.OUT
            output_query.append(c)

        elif state == State.IN_ES:
            if in_quote_escape:
                in_quote_escape = False
            else:
                if c == '\\':
                    in_quote_escape = True

                if c == "'":
                    state = State.OUT
            output_query.append(c)

        elif state == State.IN_PN:
            placeholders[-1] += c
            if next_c is None or (not next_c.isalnum() and next_c != '_'):
                state = State.OUT
                try:
                    pidx = placeholders.index(placeholders[-1], 0, -1)
                    output_query.append(f'${pidx + 1}')
                    del placeholders[-1]
                except ValueError:
                    output_query.append(f'${len(placeholders)}')

        elif state == State.IN_CO:
            output_query.append(c)
            if c == '\n':
                state = State.OUT

        elif state == State.IN_DQ:
            if c == '$':
                if tag is None:
                    tag = ''
                else:
                    if tag in nesting_level:
                        idx = nesting_level.index(tag)
                        nesting_level = nesting_level[:idx]
                        if len(nesting_level) == 0:
                            state = State.OUT
                    else:
                        nesting_level.append(tag)
                    tag = None
            else:
                if tag is not None:
                    tag += c
            output_query.append(c)

        elif state == State.IN_BQ:
            output_query.append(c)
            if c == '/' and prev_c == '*':
                nesting_level.pop()
                if len(nesting_level) == 0:
                    state = State.OUT
            elif c == '*' and prev_c == '/':
                nesting_level.append(None)

        prev_c = c

    for reserved in ('types', 'stream'):
        if reserved in placeholders:
            raise InterfaceError(
                f"The name '{reserved}' can't be used as a placeholder because it's "
                f"used for another purpose.",
            )

    def make_vals(args: ta.Mapping[str, ta.Any]) -> tuple[ta.Any, ...]:
        vals: list[ta.Any] = []
        for p in placeholders:
            try:
                vals.append(args[p])
            except KeyError:
                raise InterfaceError(
                    f"There's a placeholder '{p}' in the query, but no matching keyword argument.",
                ) from None
        return tuple(vals)

    return ''.join(output_query), make_vals


def plan_run(
        sql: str,
        params: ta.Mapping[str, ta.Any],
        types: ta.Mapping[str, int] | None,
) -> tuple[str, tuple[ta.Any, ...], tuple[ta.Any, ...]]:
    """Converts a native-style query plus keyword parameters into the statement, values, and oids to execute."""

    statement, make_vals = to_statement(sql)
    oids = () if types is None else make_vals(collections.defaultdict(lambda: None, types))
    return statement, make_vals(params), oids
