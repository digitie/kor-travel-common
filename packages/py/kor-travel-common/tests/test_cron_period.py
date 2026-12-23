# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""cron 식의 실행 간격."""

import json
import textwrap
from bisect import bisect_right
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from kortravelcommon.cron_period import (
    CronPeriod,
    CronSeason,
    cron_fires,
    cron_key,
    cron_period,
    cron_season,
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


SUMMER = "0 * * 5-10 *"
QUARTERLY = "0 4 * 1,4,7,10 *"
SHIFTED = cron_key(("0 20 * 5-10 *", "0 8 * 1-4,11,12 *"))


def _longest(raw: str) -> dict[int, float | None]:
    """달마다 그달 15일에 잰 가장 긴 간격(시간). 돌지 않는 달은 None."""
    seasons = {month: cron_season(raw, datetime(2027, month, 15)) for month in range(1, 13)}
    return {month: season and season.max_gap_seconds / 3600 for month, season in seasons.items()}


def test_season_gap_is_the_gap_of_the_running_months_or_none() -> None:
    summer = set(range(5, 11))
    assert _longest(SEASONAL) == {month: 1 if month in summer else 4 for month in range(1, 13)}
    assert _longest(SUMMER) == {month: 1 if month in summer else None for month in range(1, 13)}
    assert _longest(QUARTERLY) == {m: 24 if m in {1, 4, 7, 10} else None for m in range(1, 13)}
    assert _longest("5 */4 * * *") == dict.fromkeys(range(1, 13), 4)
    assert _longest('["0 * * JAN-JUN *", "0 0 * * *"]')[3] == 1
    # 한 해 전체의 간격은 쉬는 달까지 센다.
    whole = cron_period(SUMMER)
    assert whole is not None and whole.max_gap_seconds == 4345 * 3600


def test_season_starts_on_the_first_day_of_the_months_that_run_alike() -> None:
    summer = CronSeason(datetime(2027, 5, 1), 3600, 3600)
    assert cron_season(SUMMER, datetime(2027, 7, 20, 3)) == summer
    july = CronSeason(datetime(2027, 7, 1), 86400, 86400)
    assert cron_season(QUARTERLY, datetime(2027, 7, 20)) == july
    winter = cron_season(SEASONAL, datetime(2027, 2, 3))
    assert winter is not None and winter.starts_at == datetime(2026, 11, 1)


@pytest.mark.parametrize("cron", [
    SEASONAL, SUMMER, QUARTERLY, SHIFTED, "20 4 2-8 1,7 *", "12 4 22 * *", "0 3 31 * *", "@yearly",
    "0 9 * 3-6 mon",
    '["0 3 1 1-6 *", "0 4 * 7-12 1"]', '["0 1 * * *", "0 13 * 7 *"]',
])
def test_a_schedule_that_never_missed_is_never_late(cron: str) -> None:
    """회차를 하나도 놓치지 않은 일정은 어느 순간에도 늦지 않다. 달과 철이 바뀌는 때도 같다."""
    start = datetime(2027, 1, 1)
    fires = [at for part in range(4) for at in cron_fires(
        cron, start + timedelta(days=200 * part), start + timedelta(days=200 * (part + 1)))]
    months = [datetime(2027 + index // 12, index % 12 + 1, 1) for index in range(1, 25)]
    seasons = {}
    # 가장 늦어 보이는 때는 다음 회차나 다음 달이 시작하기 바로 전이다.
    for moment in sorted({*fires[1:], *(m for m in months if m > fires[0])}):
        now = moment - timedelta(seconds=1)
        month = (now.year, now.month)
        if month not in seasons:
            seasons[month] = cron_season(cron, now)
        if (season := seasons[month]) is None:
            continue
        last = fires[bisect_right(fires, now) - 1]
        waited = (now - max(last, season.starts_at)).total_seconds()
        assert waited <= season.max_gap_seconds, (now, last)


def test_a_missed_run_shows_up_after_one_interval() -> None:
    # 10월 말에 성공한 뒤 5월에 다시 돌지 않는다. 쉬는 달에는 판정하지 않고 5월 첫날에 안다.
    last = datetime(2026, 10, 31, 23, 0, 20)
    late = []
    for now in (datetime(2027, 1, 5), datetime(2027, 5, 1, 0, 30), datetime(2027, 5, 1, 1, 30)):
        season = cron_season(SUMMER, now)
        waited = season and (now - max(last, season.starts_at)).total_seconds()
        late.append(waited and waited > 3600)
    assert late == [None, False, True]


def test_season_refuses_what_it_cannot_read() -> None:
    for raw in ("", "0 0 * *", "0 0 L * *"):
        with pytest.raises(ValueError):
            cron_season(raw, datetime(2027, 1, 1))
    with pytest.raises(ValueError, match="시간대"):
        cron_season("0 0 * * *", datetime.now().astimezone())


def test_stall_window_of_a_summer_schedule() -> None:
    # 쉬는 겨울까지 간격으로 세므로 기본 관찰 창(7일)으로는 만들 수 없다. 지금 철의 간격이면 된다.
    with pytest.raises(ValueError, match="창"):
        ScheduledDataset.from_cron("forest", "slide", SUMMER)
    season = cron_season(SUMMER, datetime(2027, 7, 1))
    assert season is not None
    assert ScheduledDataset("forest", "slide", int(season.max_gap_seconds)).interval_seconds == 3600


@pytest.mark.parametrize(
    ("cron", "since", "now", "late"),
    [
        # 분기 첫 달 1일. 1월 회차를 놓치면 2월에도 3월에도 늦음이다.
        ("0 3 1 1,4,7,10 *", datetime(2026, 10, 1, 4), datetime(2027, 1, 1, 4), False),
        ("0 3 1 1,4,7,10 *", datetime(2026, 10, 1, 4), datetime(2027, 1, 2), True),
        ("0 3 1 1,4,7,10 *", datetime(2026, 10, 1, 4), datetime(2027, 3, 20), True),
        ("0 3 1 1,4,7,10 *", datetime(2027, 1, 1, 4), datetime(2027, 3, 20), False),
        ("0 3 1 */2 *", datetime(2027, 1, 1, 4), datetime(2027, 4, 15), True),
        ("0 3 1 3 *", datetime(2026, 3, 1, 4), datetime(2027, 2, 20), False),
        ("0 3 1 3 *", datetime(2026, 3, 1, 4), datetime(2028, 2, 20), True),
        # 반년마다 2~8일에 다시 시도한다. 하루만 성공하면 되고, 기간 안에는 아직 늦지 않았다.
        ("20 4 2-8 1,7 *", datetime(2027, 1, 2, 5), datetime(2027, 5, 1), False),
        ("20 4 2-8 1,7 *", datetime(2026, 7, 2, 5), datetime(2027, 1, 5), False),
        ("20 4 2-8 1,7 *", datetime(2026, 7, 2, 5), datetime(2027, 1, 9), True),
        ("20 4 2-8 1,7 *", datetime(2026, 7, 2, 5), datetime(2027, 6, 1), True),
    ],
)
def test_documented_check_for_schedules_months_apart(
    cron: str, since: datetime, now: datetime, late: bool
) -> None:
    """`schedule-settings.md`의 지연 판정에 적은 코드를 그대로 돌린다."""
    text = (Path(__file__).parents[4] / "docs/architecture/schedule-settings.md").read_text("utf-8")
    code = text.split("  ```python\n  groups:", 1)[1].split("  ```", 1)[0]
    names = {
        "cron_fires": cron_fires, "timedelta": timedelta, "datetime": datetime, "cron": cron,
        "since": since, "now": now, "grace": timedelta(hours=6),
    }
    exec(textwrap.dedent("  groups:" + code), names)  # noqa: S102 - 저장소의 문서다.
    assert names["late"] is late
