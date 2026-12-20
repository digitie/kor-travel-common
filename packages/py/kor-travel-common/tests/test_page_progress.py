# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import pytest

from kortravelcommon.page_progress import PageProgress, check_page_progress


def test_consecutive_bodies_ignore_page_metadata_and_allow_partial_overlap():
    previous = None
    for number, body, repeated in [(1, b"ab", False), (2, b"bc", False), (3, b"bc", True)]:
        result = check_page_progress(
            previous, body, page_number=number, max_pages=3, has_next=number < 3
        )
        assert result == PageProgress(repeated, False)
        previous = body


def test_alternating_cycle_reaches_ceiling_before_another_request():
    previous = None
    for number, body in enumerate("ABAB", 1):
        result = check_page_progress(previous, body, page_number=number, max_pages=4, has_next=True)
        assert not result.repeated
        assert result.limit_exceeded is (number == 4)
        previous = body
    assert check_page_progress(
        "B", "B", page_number=5, max_pages=4, has_next=False
    ) == PageProgress(True, True)


@pytest.mark.parametrize(
    "override",
    [
        {"page_number": 0},
        {"max_pages": -1},
        {"max_pages": True},
        {"has_next": 1},
        {"current": ""},
        {"previous": b"body"},
        {"previous": ""},
    ],
)
def test_invalid_progress_never_echoes_fingerprints(override):
    args = dict(previous=None, current="body", page_number=1, max_pages=1, has_next=False)
    with pytest.raises(ValueError) as error:
        check_page_progress(**(args | override))
    assert "body" not in str(error.value)
