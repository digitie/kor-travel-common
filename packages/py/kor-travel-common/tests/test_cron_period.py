# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""cron 식의 실행 간격."""

import json
from datetime import datetime, timedelta

import pytest

from kortravelcommon.cron_period import (
    CronPeriod,
    cron_fires,
    cron_for_month,
    cron_key,
    cron_period,
)
from kortravelcommon.scheduling import staggered_cron
from kortravelcommon.sync_freshness import ScheduledDataset


@pytest.mark.parametrize(
    ("expr", "low", "high"),
    [
        ("*/15 * * * *", 900, 900),
        ("@hourly", 3600, 3600),
        ("@daily", 86400, 86400),
        ("0 9,18 * * *", 9 * 3600, 15 * 3600),
        ("0 9 * * mon-fri", 86400, 3 * 86400),
        ("0 0 1 * *", 28 * 86400, 31 * 86400),
        ("0 0 * * 7", 7 * 86400, 7 * 86400),
        ("5/20 * * * *", 20 * 60, 20 * 60),
        ("* * * * *", 60, 60),
        # 촘촘한 달이 지난 뒤의 긴 공백까지 본다.
        ("*/5 * * 1 *", 300, 334 * 86400 + 300),
    ],
)
def test_gaps(expr, low, high):
    assert cron_period(expr) == CronPeriod(low, high)


def test_day_and_weekday_restricted_is_or():
    # 매월 1일 또는 일요일 — 둘 다 제한되면 OR이므로 간격은 하루~일주일이다.
    period = cron_period("0 0 1 * sun")
    assert period is not None and period.min_gap_seconds == 86400
    assert period.max_gap_seconds <= 7 * 86400


def test_list_expressions_merge():
    raw = json.dumps(["0 0 * * *", "0 12 * * *"])
    assert cron_period(raw) == CronPeriod(43200, 43200)


def test_staggered_cron_round_trip():
    assert cron_period(staggered_cron(interval_minutes=10, phase_minutes=3)) == CronPeriod(600, 600)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "not cron",
        "61 * * * *",
        "* * * *",
        "0 0 29 2 *",  # 지평(400일) 안 실행 1회
        "0 0 L * *",
        "*/0 * * * *",
        "45 */ * * *",  # Dagster가 거절한다
        "0 7-7 * * *",  # Dagster는 매시간으로 읽는다
        "0 23/1 * * *",
        "٣ * * * *",  # ASCII가 아닌 숫자
        "[]",
        json.dumps(["0 0 * * *"] * 17),
        "[1]",
        "0 " * 1500,
    ],
)
def test_unparseable_is_none(raw):
    assert cron_period(raw) is None


SEASONAL = cron_key(("20 * * 5-10 *", "20 1,5,9,13,17,21 * 1-4,11,12 *"))


def _gap(raw: str, month: int) -> float:
    period = cron_period(cron_for_month(raw, month))
    assert period is not None
    return period.max_gap_seconds


def test_month_gap_of_a_schedule_that_runs_all_year() -> None:
    summer = set(range(5, 11))
    assert {month: _gap(SEASONAL, month) for month in range(1, 13)} == {
        month: 3600 if month in summer else 14400 for month in range(1, 13)
    }
    # 달을 이름으로 적거나 cron 하나에 모든 달을 적어도 같다. 요일과 날짜는 그대로 둔다.
    assert _gap('["0 * * JAN-JUN *", "0 0 * * *"]', 3) == 3600
    assert cron_for_month('["0 3 1 1-6 *", "0 4 * 7-12 1"]', 2) == "0 3 1 * *"
    assert cron_for_month('["0 3 1 1-6 *", "0 4 * 7-12 1"]', 8) == "0 4 * * 1"
    assert cron_for_month("5 */4 * * *", 1) == "5 */4 * * *"
    assert cron_for_month("@hourly", 1) == "0 * * * *"


@pytest.mark.parametrize("cron", ["0 4 * 1,4,7,10 *", "20 4 2-8 1,7 *", "20 * * 5-10 *", "@yearly"])
def test_rest_months_stay_in_the_gap_of_a_schedule_that_skips_months(cron: str) -> None:
    # 쉬는 달에 거짓 경보가 나지 않게, 어느 달에 재도 쉬는 기간이 가장 긴 간격이다.
    assert {_gap(cron, month) for month in range(1, 13)} == {_gap(cron, 1)}
    assert _gap(cron, 1) > 60 * 86400
    assert cron_for_month(cron, 1) == cron_for_month(cron, 2) == cron


def test_gap_across_the_month_change_fits_the_longer_of_the_two_months() -> None:
    for year in (2026, 2027):
        for month in range(1, 13):
            first = datetime(year, month, 1)
            fires = cron_fires(SEASONAL, first - timedelta(days=1), first + timedelta(days=1))
            longest = max(b - a for a, b in zip(fires, fires[1:], strict=False)).total_seconds()
            assert longest <= max(_gap(SEASONAL, month), _gap(SEASONAL, (month - 2) % 12 + 1))
    # 5월 1일 0시 10분의 마지막 회차는 전날 21시 20분이다. 5월의 간격만 보면 늦은 것으로 보인다.
    now = datetime(2027, 5, 1, 0, 10)
    waited = (now - cron_fires(SEASONAL, now - timedelta(days=1), now)[-1]).total_seconds()
    assert _gap(SEASONAL, 5) < waited < _gap(SEASONAL, 4)


def test_stall_threshold_of_a_winter_month() -> None:
    dataset = ScheduledDataset.from_cron("forest", "landslide", cron_for_month(SEASONAL, 1))
    assert dataset.interval_seconds == 14400
