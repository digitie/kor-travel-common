# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import pytest

from kortravelcommon.snapshot_shrink import SnapshotShrink, check_snapshot_shrink


@pytest.mark.parametrize("previous", [None, 0, 19])
def test_no_comparable_snapshot(previous):
    assert check_snapshot_shrink(
        previous, 0, min_previous=20, max_drop_ratio=0.2
    ) == SnapshotShrink(None, False)


@pytest.mark.parametrize(
    "previous,current,ratio,floor,below",
    [
        (20, 16, 0.2, 16, False),
        (20, 15, 0.2, 16, True),
        (21, 16, 0.2, 17, True),
        (100, 71, 0.29, 71, False),
        (100, 50, 0.5, 50, False),
        (100, 24, 0.75, 25, True),
        (20, 21, 0, 20, False),
        (20, 0, 1, 0, False),
        (10**20 + 1, 8 * 10**19, 0.2, 8 * 10**19 + 1, True),
    ],
)
def test_integer_floor(previous, current, ratio, floor, below):
    result = check_snapshot_shrink(previous, current, min_previous=20, max_drop_ratio=ratio)
    assert result.floor == floor
    assert result.below_floor is below


@pytest.mark.parametrize("ratio", [True, -0.1, 1.1, float("nan"), float("inf"), "0.2"])
def test_bad_ratio_even_without_baseline(ratio):
    with pytest.raises(ValueError):
        check_snapshot_shrink(None, 1, min_previous=0, max_drop_ratio=ratio)


@pytest.mark.parametrize(
    "previous,current,minimum", [(-1, 0, 0), (None, -1, 1), (1, 2, -1), (False, 0, 0), (1, 1.5, 0)]
)
def test_bad_count(previous, current, minimum):
    with pytest.raises(ValueError):
        check_snapshot_shrink(previous, current, min_previous=minimum, max_drop_ratio=0.5)
