# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""cron 식의 실행 간격."""

import json

import pytest

from kortravelcommon.cron_period import CronPeriod, cron_period
from kortravelcommon.scheduling import staggered_cron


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
