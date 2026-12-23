# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""주기를 바꾼 직후의 회차 경고. DB 없이 계산만 본다."""

from __future__ import annotations

from datetime import datetime

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("fastapi")

from kortravelcommon.cron_period import cron_key  # noqa: E402
from kortravelcommon.ops.collection_console import _timing_warnings  # noqa: E402

SEASONAL = cron_key(("20 * * 5-10 *", "20 1,5,9,13,17,21 * 1-4,11,12 *"))


@pytest.mark.parametrize(
    ("after", "now", "skips"),
    [
        # 겨울의 평소 간격은 4시간이다. 한 시간 밀린 것을 건너뛴 회차로 세지 않는다.
        ("20 2,6,10,14,18,22 * * *", datetime(2027, 1, 5, 11, 0), False),
        ("20 4,8,12,16,20,0 * * *", datetime(2027, 1, 5, 12, 30), True),
        ("20 */4 * * *", datetime(2027, 7, 5, 12, 30), True),
        # 달이 바뀌기 직전에는 다음 회차가 든 달의 간격으로 본다.
        ("20 2,6,10,14,18,22 * * *", datetime(2027, 10, 31, 23, 30), False),
        ("20 1,5,9,13,17,21 * * *", datetime(2027, 4, 30, 23, 30), True),
    ],
)
def test_skipped_run_is_judged_by_the_interval_of_the_month_of_the_next_run(
    after: str, now: datetime, skips: bool,
) -> None:
    codes = [issue.code for issue in _timing_warnings(SEASONAL, after, now)]
    assert ("SKIPS_RUN" in codes) is skips
