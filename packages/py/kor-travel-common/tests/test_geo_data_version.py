# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import re

import pytest

from kortravelcommon.geo_data_version import DATA_TOKEN_PATTERN, compare_data_tokens

EXAMPLE_VERSION = "dd1-" + "0123456789abcdef" * 2


def test_only_well_formed_tokens_can_match_or_change():
    assert re.fullmatch(DATA_TOKEN_PATTERN, EXAMPLE_VERSION)
    assert compare_data_tokens(EXAMPLE_VERSION, EXAMPLE_VERSION) == "match"
    assert compare_data_tokens(EXAMPLE_VERSION, EXAMPLE_VERSION[:-1] + "0") == "mismatch"


@pytest.mark.parametrize(
    "left,right", [(None, EXAMPLE_VERSION), (EXAMPLE_VERSION, None), (None, None)]
)
def test_missing_is_neither_match_nor_change(left, right):
    assert compare_data_tokens(left, right) == "missing"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "dv1-" + EXAMPLE_VERSION[4:],
        EXAMPLE_VERSION[:-1],
        EXAMPLE_VERSION + "0",
        "dd1-" + "A" * 32,
        " " + EXAMPLE_VERSION,
        EXAMPLE_VERSION + "\n",
        EXAMPLE_VERSION.encode(),
        1,
        {},
    ],
)
def test_invalid_even_if_equal_or_other_is_missing(value):
    for other in (EXAMPLE_VERSION, value, None):
        assert compare_data_tokens(value, other) == "invalid"
        assert compare_data_tokens(other, value) == "invalid"
