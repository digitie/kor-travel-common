# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""같은 범위의 직전 성공본과 교체 후보의 행 수를 비교한다."""

from fractions import Fraction
from typing import NamedTuple


class SnapshotShrink(NamedTuple):
    floor: int | None
    below_floor: bool


def check_snapshot_shrink(
    previous: int | None, current: int, *, min_previous: int, max_drop_ratio: float
) -> SnapshotShrink:
    """허용 감소율(0~1)을 넘지 않는 최소 정수 건수와 미달 여부를 반환한다.

    직전 성공본이 없거나 비었거나 최소 표본 미만이면 하한은 None이다.
    비교 범위, 빈 결과 거부, 잠금과 교체 여부는 호출자가 정한다.
    """
    counts = (current, min_previous) if previous is None else (previous, current, min_previous)
    if any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("건수는 음이 아닌 정수여야 합니다.")
    if type(max_drop_ratio) not in (int, float) or not 0 <= max_drop_ratio <= 1:
        raise ValueError("허용 감소율은 0 이상 1 이하여야 합니다.")
    if previous is None or previous == 0 or previous < min_previous:
        return SnapshotShrink(None, False)
    # 설정값 0.2 등의 이진 반올림 오차로 경계에서 한 건을 더 허용하거나 거부하지 않는다.
    floor = previous - int(previous * Fraction(str(max_drop_ratio)))
    return SnapshotShrink(floor, current < floor)
