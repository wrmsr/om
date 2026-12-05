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
# https://github.com/pypa/packaging/blob/1eb66ee0a5259a2f6ffb23735bf9a6757abc1e7b/src/packaging/utils.py
import re
import typing as ta


NormalizedName = ta.NewType('NormalizedName', str)


##


# Core metadata spec for `Name`
_CANONICAL_NAME_VALIDATE_PATTERN = re.compile(r'[a-z0-9]|[a-z0-9][a-z0-9._-]*[a-z0-9]', re.IGNORECASE | re.ASCII)
_CANONICAL_NAME_CANONICALIZE_PATTERN = re.compile(r'[-_.]+')
_CANONICAL_NAME_NORMALIZED_PATTERN = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*', re.ASCII)

# PEP 427: The build number must start with a digit.
_CANONICAL_NAME_BUILD_TAG_PATTERN = re.compile(r'(\d+)(.*)', re.ASCII)


def canonicalize_name(name: str, *, validate: bool = False) -> NormalizedName:
    if validate and not _CANONICAL_NAME_VALIDATE_PATTERN.fullmatch(name):
        raise NameError(f'name is invalid: {name!r}')
    # This is taken from PEP 503.
    value = _CANONICAL_NAME_CANONICALIZE_PATTERN.sub('-', name).lower()
    return NormalizedName(value)


def is_normalized_name(name: str) -> bool:
    return _CANONICAL_NAME_NORMALIZED_PATTERN.fullmatch(name) is not None
