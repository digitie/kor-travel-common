# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""우리가 계산한 실행 시각이 Dagster가 실제로 도는 시각과 같은지 여러 cron으로 견준다."""

from __future__ import annotations

import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from itertools import islice

import pytest

from kortravelcommon import dagster_cron
from kortravelcommon.cron_period import cron_fields, cron_fires, cron_period, max_daily_runs
from kortravelcommon.dagster_cron import CronInterpreterMissing, reads_like_dagster

BUILDERS = {"dagster": dagster_cron._from_dagster, "croniter": dagster_cron._from_croniter}


@pytest.fixture(params=sorted(BUILDERS))
def interpreter(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    pytest.importorskip(request.param)
    expand = BUILDERS[request.param]()
    monkeypatch.setattr(dagster_cron, "cron_interpreter", lambda: expand)
    return request.param


#: Dagster가 거절하거나, 값 하나로 보이지만 전체로 읽는 식. 저장되면 안 된다.
UNSAFE = [
    "45 */ * * *", "*/ 3 * * *", "0 3 */ * *", "5/ 3 * * *", "7-7 * * * *", "0 3-3 * * *",
    "0 3 1-1 * *", "0 3 * 1-1 *", "0 3 * * 1-1", "0 3 * * 7-7", "7-7/5 * * * *", "0 23/1 * * *",
    "59/1 * * * *", "59/30 3 * * *", "0 3 31/1 * *", "0 3 * 12/1 *", "0 3 * * 7/1",
    "0 3,5-5 * * *", "0 3 30 2 *", "* 9 31 feb 7", "0 9 30 2 1-5",
    "0 9 31,31 2 0", "0 3 l * *", "0 3 * * 1#2", "0 3 ? * *", "0 0 3 * * *",
    "h 3 * * *", "0 3 * * l5", "0 5-3 * * *", "60 3 * * *", "0 24 * * *", "0 3 0 * *",
]
SAFE = [
    "*/15 * * * *", "7-59/15 * * * *", "45 2-22/4 * * *", "45 */4 * * *", "10 22 * * 0",
    "0 3 * * 7", "0 3 * * mon-fri", "20 4 2-8 1,7 *", "0 0 1 * sun", "20 10 18 * *",
    "50 21 12-16 1,4,7,10 *", "5/20 * * * *", "* * * * *", "0 0,7,13 * * *", "00 05 * * *",
]


@pytest.mark.parametrize("cron", UNSAFE)
def test_what_dagster_reads_differently_is_refused(cron: str, interpreter: str) -> None:
    assert cron_period(cron) is None or not reads_like_dagster(cron)


@pytest.mark.parametrize("cron", SAFE)
def test_ordinary_crons_are_accepted(cron: str, interpreter: str) -> None:
    assert cron_period(cron) is not None and reads_like_dagster(cron)


def _part(rng: random.Random, low: int, high: int) -> str:
    def value() -> str:
        # 경계 값을 자주 뽑는다. 해석이 갈리는 곳은 대부분 끝이다.
        return str(rng.choice([low, high, rng.randint(low, high), rng.randint(low, high)]))

    base = rng.choice(["*", value(), value(), f"{value()}-{value()}"])
    step = rng.choice(["", "", "", "/", f"/{rng.choice([1, 2, 3, 5, 7, high, high + 1])}"])
    return base + step


def _cron(rng: random.Random) -> str:
    fields = []
    for low, high, free in ((0, 59, 0.1), (0, 23, 0.3), (1, 31, 0.6), (1, 12, 0.7), (0, 7, 0.6)):
        parts = [_part(rng, low, high) for _ in range(rng.choice([1, 1, 1, 2, 3]))]
        fields.append("*" if rng.random() < free else ",".join(parts))
    return " ".join(fields)


def test_accepted_crons_run_exactly_when_dagster_runs_them(interpreter: str) -> None:
    schedules = pytest.importorskip("dagster._utils.schedules")
    zone = pytest.importorskip("dagster._time").get_timezone("Asia/Seoul")
    rng = random.Random(20261223)
    start = datetime(2026, 12, 1)
    accepted = 0
    for cron in [*SAFE, *UNSAFE, *(_cron(rng) for _ in range(4000))]:
        if cron_period(cron) is None or not reads_like_dagster(cron):
            continue
        accepted += 1
        assert schedules.is_valid_cron_string(cron), cron
        # 하루에 한 번 이상 도는 식은 사흘로 충분하고, 드문 식은 한 해를 본다.
        ours: list[datetime] = []
        for days in (3, 60, 399):
            ours = cron_fires(cron, start, start + timedelta(days=days))[:120]
            if len(ours) > 1:
                break
        theirs = [
            moment.replace(tzinfo=None) for moment in islice(schedules.cron_string_iterator(
                start.replace(tzinfo=zone).timestamp(), cron, "Asia/Seoul"
            ), len(ours))
        ]
        assert ours == theirs, cron
    # 거의 다 거절해서 통과하는 일이 없게 한다.
    assert accepted > 500


def test_both_interpreters_give_the_same_answer() -> None:
    """Dagster가 없는 API도 Dagster와 같은 식을 받고 같은 식을 거절한다."""
    pytest.importorskip("dagster")
    pytest.importorskip("croniter")
    rng = random.Random(31)
    february = [
        f"{minute} 9 {day} {month} {weekday}"
        for minute in ("*", "0") for month in ("2", "feb", "2,3")
        for day in ("28", "29", "30", "31", "30,31", "29-31") for weekday in ("*", "7", "1-5")
    ]

    def answer(build: str, cron: str) -> object:
        try:
            return BUILDERS[build]()(cron)[0]
        except ValueError:
            return None

    for cron in [*SAFE, *UNSAFE, *february, *(_cron(rng) for _ in range(4000))]:
        assert answer("croniter", cron) == answer("dagster", cron), cron


def test_daily_runs_by_multiplication_match_listing_every_run() -> None:
    rng = random.Random(7)
    crons = [cron for cron in (_cron(rng) for _ in range(400)) if cron_period(cron) is not None]
    crons = [*crons[:60], '["20 * * 5-10 *", "20 1-23/4 * 1-4,11,12 *"]',
             '["0 3 * * *", "0 3,4 * * 1", "30 3 1 * *"]']
    start = datetime(2026, 1, 1)
    # 늘어놓고 세는 쪽이 느리므로 하루 200번이 넘는 식은 뺀다.
    crons = [cron for cron in crons if cron.startswith("[") or (
        len(cron_fields(cron).hours) * len(cron_fields(cron).minutes) <= 200)]
    for cron in crons:
        counts = Counter(m.date() for m in cron_fires(cron, start, start + timedelta(days=400)))
        assert max_daily_runs(cron) == max(counts.values()), cron


def test_missing_interpreter_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "dagster._utils.schedules", None)
    monkeypatch.setitem(sys.modules, "croniter", None)
    with pytest.raises(CronInterpreterMissing, match=r"kor-travel-common\[cron\]"):
        dagster_cron.cron_interpreter.__wrapped__()
