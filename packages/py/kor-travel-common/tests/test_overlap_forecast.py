# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""여러 번 계산한 빈도가 실제와 맞는지 본다.

일정은 `test_schedule_overlap`의 ``SERVER``다. ``TIMES``는 그 사흘보다 앞서 성공한 실행이 걸린
시간을 짧은 쪽부터 열 칸으로 나눈 값이다(유효숫자 둘). 기록이 없던 수집은 비어 있다.
"""

from __future__ import annotations

import random
import sys
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta

import pytest
from test_schedule_overlap import DAYS, JOBS, LIMIT, RUSHES, SERVER, _crowded, _wait

import kortravelcommon.overlap_forecast as overlap
from kortravelcommon.overlap_forecast import (
    NEEDED_RUNS,
    Forecast,
    ForecastStopped,
    World,
    _crowds,
    forecast,
    how_often,
    is_brief,
    replay,
)
from kortravelcommon.schedule_overlap import (
    LONG_WAIT,
    SHORTEST_CROWD,
    PlannedJob,
    RunQueue,
    crowded_runs,
    plan_runs,
    with_cron,
)

TIMES: dict[str, tuple[int, ...]] = {
    "alpha-01": (21, 27, 28, 28, 29, 30, 31, 33, 36, 57),
    "alpha-02": (2, 2, 3, 3, 3, 3, 3, 4, 5, 6),
    "beta-01": (1300, 1900, 1900, 2000, 2100, 2100, 2100, 2200, 2200, 2900),
    "beta-02": (350, 370, 390, 430, 470, 480, 490, 510, 620, 1100),
    "beta-03": (240, 240, 260, 270, 270, 300, 320, 360, 410, 730),
    "beta-04": (180, 180, 190, 210, 220, 240, 260, 320, 380, 610),
    "beta-05": (190, 200, 200, 220, 220, 230, 240, 260, 320, 540),
    "beta-06": (88, 90, 95, 98, 120, 120, 130, 130, 170, 200),
    "beta-07": (23, 24, 25, 25, 30, 74, 75, 79, 85, 100),
    "beta-08": (1500, 1600, 1700, 1800, 1800, 1800, 1900, 2000, 3300, 4400),
    "beta-09": (3, 3, 4, 4, 4, 4, 5, 5, 6, 9),
    "beta-10": (440, 440, 440, 440, 440, 440, 440, 450, 480, 980),
    "beta-11": (780, 790, 810, 830, 870, 890, 910, 1000, 1200, 2100),
    "beta-12": (130, 130, 140, 140, 140, 140, 150, 230, 360, 500),
    "beta-13": (400, 400, 400, 410, 420, 420, 450, 510, 790, 1200),
    "beta-14": (50, 54, 55, 58, 62, 68, 90, 110, 150, 160),
    "beta-15": (98, 110, 130, 130, 150, 150, 170, 280, 330, 380),
    "beta-16": (130, 140, 150, 160, 170, 200, 220, 250, 320, 360),
    "beta-17": (61, 65, 69, 74, 82, 89, 100, 150, 750, 1000),
    "beta-18": (67, 71, 77, 79, 83, 87, 92, 100, 110, 160),
    "beta-19": (280, 290, 290, 330, 340, 370, 380, 450, 600, 1100),
    "gamma-01": (320, 380, 420, 510, 700, 1100, 1200, 1300, 1300, 1600),
    "gamma-02": (580, 580, 580, 580, 580, 580, 590, 590, 610, 620),
    "gamma-03": (2400, 2500, 3200, 3300, 3300, 3500, 4000, 4100, 4500, 5900),
    "gamma-04": (3, 6, 9, 10, 28, 45, 62, 64, 76, 90),
    "gamma-05": (2, 2, 3, 4, 5, 43, 44, 55, 63, 72),
    "gamma-06": (170, 250, 340, 390, 530, 570, 670, 880, 1200, 1300),
    "gamma-08": (5, 5, 5, 6, 7, 300, 640, 1500, 2400, 3100),
    "gamma-09": (400, 730, 870, 1000, 1200, 1400, 1400, 1500, 1700, 2000),
    "gamma-17": (300, 320, 320, 340, 350, 370, 390, 420, 430, 490),
    "gamma-18": (160, 160, 240, 380, 490, 530, 620, 920, 920, 1200),
    "gamma-21": (5, 6, 7, 130, 130, 140, 190, 280, 400, 540),
    "gamma-22": (20, 20, 30, 43, 53, 56, 63, 64, 69, 78),
    "gamma-23": (41, 43, 44, 47, 72, 100, 110, 130, 130, 200),
    "gamma-24": (40, 42, 49, 54, 58, 85, 92, 110, 120, 160),
    "gamma-26": (7, 7, 9, 10, 35, 51, 54, 64, 67, 79),
    "gamma-27": (2, 2, 13, 17, 49, 61, 65, 82, 85, 290),
}
KNOWN = [
    replace(job, samples=TIMES.get(job.name, ()),
            long_seconds=sorted(TIMES[job.name])[8] if job.name in TIMES else job.long_seconds)
    for job in JOBS
]
TOUCHED = {f"{row[0]}-{row[1]}" for row in SERVER if row[-1]}


def _forecast(jobs: list[PlannedJob], days: int = 3) -> dict[str, Forecast]:
    found = forecast(jobs, DAYS[0], days, total=LIMIT, limit=LIMIT)
    return {name: item for (_, name), item in found.items()}


@pytest.fixture(scope="module")
def known() -> dict[str, Forecast]:
    return _forecast(KNOWN)


def test_it_finds_more_of_the_real_crowds_than_one_calculation(known: dict[str, Forecast]) -> None:
    """한 번 계산하는 방식은 실제로 닿은 열아홉 가운데 몇 개만 찾았다."""
    once = {
        job.name for job in KNOWN if any(_crowded(KNOWN, day, job.key) for day in DAYS)
    }
    told = {name for name, item in known.items() if item.text is not None}
    often = {name for name, item in known.items() if item.share >= 0.24}
    assert len(once & TOUCHED) <= 8
    assert len(told & TOUCHED) >= 15 and len(told - TOUCHED) <= 2
    assert len(often & TOUCHED) >= 12 and often <= TOUCHED


@pytest.mark.parametrize("moment", RUSHES)
def test_crowding_one_moment_is_always_told(moment: str) -> None:
    """오래 걸리는 수집을 한 시각에 몰면 옮긴 수집은 거의 매일 겹치거나 줄을 선다."""
    rush = [replace(job, cron=moment) if job.seconds >= 250 else job for job in KNOWN]
    for job in KNOWN[::6]:
        if is_brief(job):
            continue
        moved = with_cron(rush, job.key, moment)
        item = _forecast(moved)[job.name]
        assert item.share + item.late >= 0.65 or _wait(moved, job.key) >= timedelta(minutes=3)


def test_the_same_question_has_the_same_answer(known: dict[str, Forecast]) -> None:
    again = _forecast(list(reversed(KNOWN)))
    assert again == known


def test_moving_one_collection_keeps_the_times_of_the_others() -> None:
    """바꾸기 전과 뒤의 차이가 우연히 다른 시간을 뽑아서 생기지 않게 한다."""
    key = ("gamma", "gamma-02")
    alone = [replace(job, slots=()) for job in KNOWN]

    def lengths(jobs: list[PlannedJob]) -> dict[tuple[str, datetime], timedelta]:
        runs = replay(jobs, DAYS[0], 1, 3, total=None)
        return {(r.job.name, r.fire): r.end - r.start for r in runs if r.job.key != key}

    assert lengths(alone) == lengths(with_cron(alone, key, "10 9 * * *"))


def test_the_fast_queue_matches_the_shared_rules() -> None:
    """걸린 시간이 늘 같으면 `plan_runs`, `crowded_runs`와 똑같은 답이 나와야 한다."""
    jobs = [replace(job, samples=(job.seconds,)) for job in JOBS]
    jobs = [job for job in jobs if not is_brief(job)]
    end = DAYS[0] + timedelta(days=7)
    slow = plan_runs(jobs, DAYS[0], end, total=LIMIT)
    fast = {(r.job.key, r.fire, r.start, r.end) for r in replay(jobs, DAYS[0], 7, 0, total=LIMIT)}
    assert {(r.job.key, r.fire, r.start, r.end) for r in slow} <= fast
    found = forecast(jobs, DAYS[0], 7, total=LIMIT, limit=LIMIT, repeats=1)
    for job in jobs:
        expected = {
            run.fire: run.together for run in crowded_runs(slow, job.key, limit=LIMIT)
            if DAYS[0] <= run.fire < end
        }
        assert set(found[job.key].crowded if job.key in found else ()) == set(expected), job.name


def test_a_replay_shows_the_crowd_it_was_kept_for(known: dict[str, Forecast]) -> None:
    item = known["beta-08"]
    fire, repeat = next(iter(item.seen.items()))
    runs = replay(KNOWN, DAYS[0], 3, repeat, total=LIMIT)
    hit = {run.fire for run in crowded_runs(runs, ("beta", "beta-08"), limit=LIMIT)}
    assert fire in hit


def _pair(cron: str, other: str, samples: tuple[float, ...]) -> Forecast:
    jobs = [
        PlannedJob("a", "x", cron, 600, samples=(600.0,) * 10),
        PlannedJob("b", "y", other, 600, samples=samples),
    ]
    start = datetime(2026, 12, 24)  # 목요일
    return forecast(jobs, start, 7, total=None, limit=2)["a", "x"]


def test_the_words_follow_the_share_of_days() -> None:
    # 상대가 25분 넘게 걸리는 날에만 겹친다.
    quarter = _pair("30 3 * * *", "5 3 * * *", (1800.0, *(600.0,) * 3))
    assert 0.2 <= quarter.share <= 0.3 and quarter.together == 2
    assert quarter.others == (("b", "y"),)
    assert [f"{fire:%H:%M}" for fire in quarter.crowded_fires()] == ["03:30"] * 7
    never = _pair("30 3 * * *", "5 5 * * *", (600.0,) * 10)
    assert never.text is None and never.crowded_fires() == []
    assert _pair("30 3 * * *", "25 3 * * *", (600.0,) * 10).text == "거의 매일"
    # 월요일에만 겹치면 그날만 알린다.
    monday = _pair("30 3 * * *", "25 3 * * 1", (600.0,) * 10)
    assert monday.text == "일주일에 한 번쯤"
    assert monday.crowded_fires() == [datetime(2026, 12, 28, 3, 30)]
    # 날마다 돌지 않는 수집은 도는 날로 센다.
    weekly = _pair("30 3 * * 1", "25 3 * * *", (600.0,) * 10)
    assert not weekly.every_day and weekly.text == "거의 돌 때마다"
    # 하루에 여러 번 돌면 회차마다 겹친다는 뜻으로 읽히지 않게 날로 말한다.
    hourly = _pair("0 * * * 1-5", "55 13 * * *", (600.0,) * 10)
    assert hourly.text == "거의 도는 날마다" and len(hourly.crowded) == 5
    assert _pair("30 3 24-26 * *", "25 3 * * *", (600.0,) * 10).text == "거의 돌 때마다"


def test_a_few_days_in_a_row_are_not_every_day() -> None:
    jobs = [
        PlannedJob("a", "x", "30 3 24-26 * *", 600), PlannedJob("b", "y", "25 3 * * *", 600),
    ]
    found = forecast(jobs, datetime(2026, 12, 24), 3, total=None, limit=2)
    assert found["a", "x"].text == "거의 돌 때마다" and found["b", "y"].text == "거의 매일"


def test_an_unneeded_forecast_stops() -> None:
    asked = iter([False, False, True])
    with pytest.raises(ForecastStopped):
        forecast(KNOWN, DAYS[0], 3, total=LIMIT, limit=LIMIT, stop=lambda: next(asked))
    assert next(asked, None) is None


def test_a_world_answers_several_threads_at_once() -> None:
    """창의 계산과 뒤의 계산이 같은 `World`에 함께 묻는다."""
    world = World(KNOWN, DAYS[0], 3, total=LIMIT, limit=LIMIT, repeats=5)
    asked = [replace(job, cron=f"{minute} */3 * * *") for job in KNOWN[:4] for minute in (7, 37)]
    alone = [world.change(job) for job in asked]
    before = sys.getswitchinterval()
    sys.setswitchinterval(1e-5)
    try:
        with ThreadPoolExecutor(4) as pool:
            for _ in range(5):
                assert list(pool.map(world.change, asked)) == alone
    finally:
        sys.setswitchinterval(before)


def test_rare_times_of_a_frequent_collection_still_name_a_time() -> None:
    """회차마다는 드물어도 하루로 보면 자주면, 가장 자주 겹치는 시각을 적는다."""
    jobs = [
        PlannedJob("a", "x", "30 * * * *", 300, samples=(300.0,) * 10),
        PlannedJob("b", "y", "5 * * * *", 600, samples=(1800.0, *(600.0,) * 19)),
    ]
    found = forecast(jobs, DAYS[0], 7, total=None, limit=2)["a", "x"]
    assert found.share > 0.5 and max(Counter(found.crowded).values()) < 0.3
    assert found.crowded_fires()


def test_brief_checks_and_missing_records() -> None:
    brief = PlannedJob("a", "check", "*/5 * * * *", 4, samples=(3.0, 59.0))
    long = PlannedJob("b", "long", "0 3 * * *", 3600)
    found = forecast([brief, long], DAYS[0], 7, total=None, limit=2)
    assert is_brief(brief) and found.keys() == {("b", "long")}
    assert found["b", "long"].text is None and len(brief.samples) < NEEDED_RUNS
    with pytest.raises(ValueError, match="2 이상"):
        forecast([long], DAYS[0], 7, total=None, limit=1)


@pytest.mark.parametrize(("share", "daily", "sometimes"), [
    (1.0, "거의 매일", "거의 돌 때마다"), (0.5, "이틀에 한 번쯤", "두 번에 한 번쯤"),
    (0.3, "사흘에 한 번쯤", "서너 번에 한 번쯤"), (0.14, "일주일에 한 번쯤", "열 번에 한두 번쯤"),
    (0.05, None, None),
])
def test_how_often(share: float, daily: str | None, sometimes: str | None) -> None:
    assert (how_often(share, every_day=True), how_often(share, every_day=False)) == (
        daily, sometimes,
    )


def _plain(
    jobs: list[PlannedJob], days: int, repeats: int, total: int, limit: int
) -> dict[tuple[str, str], tuple[dict[datetime, float], float, float]]:
    """빠르게 하는 방법을 쓰지 않고, 모든 회차를 처음부터 1초 단위로 따라간 답."""
    start, end = DAYS[0], DAYS[0] + timedelta(days=days)
    hits: dict[tuple[str, str], Counter[datetime]] = {job.key: Counter() for job in jobs}
    busy: dict[tuple[str, str], int] = Counter()
    late: dict[tuple[str, str], int] = Counter()
    ran: dict[tuple[str, str], set[object]] = {job.key: set() for job in jobs}
    for repeat in range(repeats):
        runs = replay(jobs, start, days, repeat, total=total)
        # 줄을 서는 규칙은 `test_the_fast_queue_matches_the_shared_rules`가 본다. 여기서는 센다.
        crowd: dict[tuple[str, str], set[object]] = {job.key: set() for job in jobs}
        slow: dict[tuple[str, str], set[object]] = {job.key: set() for job in jobs}
        edges = sorted({run.start for run in runs} | {run.end for run in runs})
        parts: list[list[datetime]] = []
        for since, until in zip(edges, edges[1:], strict=False):
            if sum(run.start <= since < run.end for run in runs) >= limit:
                if parts and parts[-1][1] == since:
                    parts[-1][1] = until
                else:
                    parts.append([since, until])
        parts = [part for part in parts if part[1] - part[0] >= SHORTEST_CROWD]
        for run in runs:
            if not start <= run.fire < end:
                continue
            if run.start - run.fire >= LONG_WAIT:
                slow[run.job.key].add(run.fire.date())
            if any(run.start < until and run.end > since for since, until in parts):
                hits[run.job.key][run.fire] += 1
                crowd[run.job.key].add(run.fire.date())
        for job in jobs:
            busy[job.key] += len(crowd[job.key])
            late[job.key] += len(slow[job.key])
    found = forecast(jobs, start, days, total=total, limit=limit, repeats=repeats)
    for key, item in found.items():
        ran[key] = {fire.date() for fire in item.fires}
    return {
        key: (
            {fire: n / repeats for fire, n in hits[key].items()},
            busy[key] / (len(ran[key]) * repeats), late[key] / (len(ran[key]) * repeats),
        )
        for key in found
    }


def test_a_forecast_matches_counting_everything() -> None:
    expected = _plain(KNOWN, 3, 3, LIMIT, LIMIT)
    found = forecast(KNOWN, DAYS[0], 3, total=LIMIT, limit=LIMIT, repeats=3)
    assert {k: (dict(v.crowded), v.share, v.late) for k, v in found.items()} == expected


CHANGES = ("10 */4 * * *", "3 5 * * *", "*/20 * * * *", "0 0 * * *", "25 3 */2 * *", "15 4 * * 5")


def _same(world: World, jobs: list[PlannedJob], job: PlannedJob, **rules: int) -> None:
    """바꾼 곳만 다시 계산한 답이 처음부터 계산한 답과 조금도 다르지 않다."""
    mine, late = world.change(job)
    fresh = forecast(
        [*(item for item in jobs if item.key != job.key), job], world.start, world.days,
        repeats=world.repeats, **rules,
    )
    assert mine == fresh.get(job.key), (job.key, job.cron)
    assert late == {k: item.late for k, item in fresh.items() if k != job.key}, (job.key, job.cron)
    only = forecast(
        [*(item for item in jobs if item.key != job.key), job], world.start, world.days,
        keys=[job.key], repeats=world.repeats, **rules,
    )
    assert only.get(job.key) == mine


@pytest.mark.parametrize(("total", "limit"), [(LIMIT, LIMIT), (3, 3), (4, 2), (8, 5)])
def test_a_changed_interval_matches_a_fresh_forecast(total: int, limit: int) -> None:
    world = World(KNOWN, DAYS[0], 4, total=total, limit=limit, repeats=5)
    for n, job in enumerate(KNOWN):
        if not is_brief(job):
            changed = replace(job, cron=CHANGES[n % len(CHANGES)])
            _same(world, KNOWN, changed, total=total, limit=limit)


def test_crowds_join_handoffs_and_keep_the_peak() -> None:
    """짧은 두 구간이 맞닿아 1분이 된다. 같은 초의 종료와 시작은 중복해 세지 않는다."""
    runs = [
        (0, 0, 400, 0), (0, 0, 30, 1), (30, 30, 60, 2),
        (100, 100, 159, 1), (200, 200, 260, 2), (210, 210, 220, 1),
    ]
    assert _crowds(runs, 2) == [(0, 60, 2), (200, 260, 3)]
    assert _crowds(runs, 3) == []


def test_changed_queue_respects_waiters_slots_and_simultaneous_fires() -> None:
    """빈 자리에 바로 넣을 때도 우선순위, 기다리는 수집, 이미 도는 회차를 지킨다."""
    jobs = [
        PlannedJob("a", "long", "0 * * * *", 2700, slots=(("pool", 1),)),
        PlannedJob("a", "held", "5 * * * *", 1200, slots=(("pool", 1),), priority=2),
        PlannedJob("a", "first", "10 * * * *", 900, priority=1),
        PlannedJob("a", "edit", "20 * * * *", 1100, samples=(900, 1150, 1800)),
        PlannedJob("a", "short", "10,25 * * * *", 600),
    ]
    world = World(jobs, DAYS[0], 2, total=3, limit=2, repeats=4)
    for minute in ("0", "10", "10,15", "45"):
        changed = replace(jobs[3], cron=f"{minute} * * * *")
        _same(world, jobs, changed, total=3, limit=2)


def test_random_schedules_match_a_fresh_forecast() -> None:
    """줄이 길고, 우선순위와 앱마다의 제한이 섞이고, 앞 회차가 다음 회차까지 도는 일정."""
    pick = random.Random(1121)
    for _ in range(25):
        jobs = [
            PlannedJob(
                "ab"[n % 2], f"j{n}",
                pick.choice(("*/10 * * * *", f"{pick.randrange(60)} * * * *",
                             f"{pick.randrange(60)} */3 * * *",
                             f"{pick.randrange(60)} {pick.randrange(24)} * * *")),
                600, priority=pick.choice((0, 0, 1, -1)),
                slots=((f"app {n % 2}", 2),) if pick.random() < 0.7 else (),
                samples=tuple(float(pick.choice((70, 300, 900, 2400, 9000))) for _ in range(12)),
            )
            for n in range(9)
        ]
        total = pick.choice((2, 3, 5))
        limit = pick.randint(2, total)
        off = replace(jobs.pop(), name="off")
        world = World(jobs, DAYS[0], 2, total=total, limit=limit, off=[off], repeats=3)
        assert world.knows(off) and not world.knows(replace(off, name="new"))
        for job in (*jobs, off):
            _same(world, jobs, replace(job, cron=pick.choice(CHANGES)), total=total, limit=limit)


ROOMY = ("*/10 * * * *", "7 * * * *", "30 */3 * * *", "0 6 * * *", "0,1 9 * * *", "45 5,18 * * *")


@pytest.mark.parametrize("seed", range(4))
def test_roomy_schedules_match_a_fresh_forecast(seed: int) -> None:
    """남을 바꾸지 않고 들고 나는 회차가 많은 일정. 넘어간 회차까지 답이 같아야 한다.

    제한이 넉넉하거나 없고, 하나씩만 도는 묶음이 있고, 걸린 시간이 회차 사이와 꼭 맞아 앞의 실행이
    끝나는 때에 다음이 시작한다.
    """
    pick = random.Random(1500 + seed)
    for _ in range(8):
        jobs = [
            PlannedJob(
                "ab"[n % 2], f"j{n}", pick.choice(ROOMY), 600, priority=pick.choice((0, 0, 1, -1)),
                slots=pick.choice(((), (("one", 1),), (("one", 1), ("two", 2)), (("two", 2),))),
                samples=tuple(
                    float(pick.choice((60, 61, 120, 600, 1380, 3600))) for _ in range(12)
                ),
            )
            for n in range(9)
        ]
        total = pick.choice((None, 5, 6, 9))
        limit = pick.randint(2, 5)
        world = World(jobs, DAYS[0], 3, total=total, limit=limit, repeats=3)
        for job in jobs:
            for cron in pick.sample((*ROOMY, *CHANGES), 3):
                _same(world, jobs, replace(job, cron=cron), total=total, limit=limit)


def test_preparing_first_or_not_gives_the_same_answer() -> None:
    """뒤에서 미리 세어 둔 것이 있어도 없어도 답이 같다. 멈춘 준비는 남지 않는다."""
    job = replace(next(j for j in KNOWN if j.name == "beta-10"), cron="22 */3 * * *")
    first, second = (
        World(KNOWN, DAYS[0], 4, total=LIMIT, limit=LIMIT, repeats=4) for _ in range(2)
    )
    with pytest.raises(ForecastStopped):
        first.prepare(job.key, stop=lambda: True)
    first.prepare(job.key)
    first.prepare(("없는 앱", "없는 수집"))
    assert first.change(job) == second.change(job) == first.change(job)


def test_a_change_that_fits_beside_the_others_replays_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """자리가 남으면 다시 계산하지 않고, 겹침은 그대로 센다."""
    long = PlannedJob("a", "long", "0 3 * * *", 3600, samples=(3600.0,) * 5)
    mine = PlannedJob("b", "mine", "0 12 * * *", 600, samples=(600.0,) * 5)
    world = World([long, mine], DAYS[0], 3, total=5, limit=2, repeats=3)
    monkeypatch.setattr(RunQueue, "_rejoin", lambda *_: pytest.fail("다시 계산했다"))
    found, late = world.change(replace(mine, cron="30 3 * * *"))
    assert found is not None and found.share == 1.0 and found.others == (long.key,)
    assert late == {long.key: 0.0}


def test_busy_fifo_joins_multiple_handoffs_and_keeps_every_neighbour() -> None:
    """두 자리를 동시에 바꾸면 마지막에 들어온 수집 외에 먼저 들어온 수집도 만난다."""
    jobs = [
        PlannedJob("a", "mine", "30 1 * * *", 900),
        PlannedJob("a", "y", "0 2 * * *", 300),
        PlannedJob("a", "z", "0 2 * * *", 300),
        PlannedJob("a", "a", "1 2 * * *", 300),
        PlannedJob("a", "b", "1 2 * * *", 300),
        PlannedJob("a", "c", "1 2 * * *", 300),
        PlannedJob("a", "d", "1 2 * * *", 300),
    ]
    world = World(jobs, DAYS[0], 3, total=3, limit=3, repeats=4)
    changed = replace(jobs[0], cron="0 2 * * *")
    found, _ = world.change(changed)
    assert found and found.others == (("a", "a"), ("a", "b"))
    _same(world, jobs, changed, total=3, limit=3)


def test_busy_fifo_edits_match_fresh_draws_and_do_not_share_mutable_state() -> None:
    """같은 수집의 연속 편집, 다른 수집과 동시 편집, 취소 뒤에도 기준 계산과 같다."""
    samples = (10, 59, 60, 350, 660, 1200, 1800, 3600)
    jobs = [
        PlannedJob("a", str(i), cron, 900, samples=samples, priority=2)
        for i, cron in enumerate((
            "40 3 * * *", "*/10 * * * *", "0,1,5 * * * *", "0,30 * * * *",
            "0,10,40 * * * *", "0,1 * * * *", "*/15 * * * *", "5 3 * * *",
        ))
    ]
    world = World(jobs, DAYS[0], 2, total=4, limit=4, repeats=4)
    edits = [replace(jobs[0], cron=f"{m} 3 * * *") for m in (10, 20, 30, 41, 11, 21, 31)]
    edits += [replace(jobs[1], cron="*/3 * * * *"), replace(jobs[2], cron="59 23 * * *")]
    with pytest.raises(ForecastStopped):
        world.prepare(jobs[0].key, stop=lambda: True)
    world.prepare(jobs[0].key)
    cached = world._others
    assert cached is not None
    stops = iter((False, True))
    with pytest.raises(ForecastStopped):
        world.change(edits[0], stop=lambda: next(stops))
    for job in edits:
        _same(world, jobs, job, total=4, limit=4)
        if job.key == jobs[0].key:
            assert world._others is cached
    with ThreadPoolExecutor(max_workers=2) as pool:
        together = list(pool.map(world.change, edits))
    assert together == [world.change(job) for job in edits]


@pytest.mark.parametrize("constraint", ["priority", "pool", "limit"])
def test_busy_queue_keeps_the_general_rules(
    constraint: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    jobs = [PlannedJob("a", str(i), "0 * * * *", 1300) for i in range(8)]
    if constraint == "priority":
        jobs[1] = replace(jobs[1], priority=1)
    if constraint == "pool":
        jobs[1] = replace(jobs[1], slots=(("pool", 1),))
    limit = 2 if constraint == "limit" else 3
    world = World(jobs, DAYS[0], 2, total=3, limit=limit, repeats=3)
    monkeypatch.setattr(overlap, "_replay_fifo", lambda *_: pytest.fail("선착순 적용"))
    _same(world, jobs, replace(jobs[0], cron="5 * * * *"), total=3, limit=limit)


def test_fixed_durations_use_one_simulation(monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 초만 있는 과밀 일정도 40회분의 빈도와 첫 예시를 한 번에 구한다."""
    jobs = [
        PlannedJob("app", name, "0 * * * *", 1800, samples=(1799.9, 1800.1) * 6)
        for name in ("a", "b", "c", "d")
    ]
    change = replace(jobs[0], cron="10 * * * *")
    calls: Counter[str] = Counter()

    def count(owner: object, name: str) -> None:
        original = getattr(owner, name)

        def run(*args: object, **kwargs: object) -> object:
            calls[name] += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(owner, name, run)

    count(RunQueue, "play")
    count(RunQueue, "replay")
    count(overlap, "_replay_fifo")

    def simulate(repeats: int) -> tuple[dict[tuple[str, str], Forecast], Forecast | None]:
        world = World(jobs, DAYS[0], 2, total=2, limit=2, repeats=repeats)
        assert world.repeats == repeats
        result, _ = world.change(change)
        assert result is not None and result.share == 1 and set(result.seen.values()) == {0}
        return world.found, result

    once = simulate(1)
    work = calls.copy()
    assert work["play"] and work["_replay_fifo"] and not work["replay"]
    calls.clear()
    assert simulate(40) == once
    assert calls == work


def test_variable_job_uses_every_draw_against_a_fixed_queue() -> None:
    """꺼진 수집만 기록이 다양할 때도 원래 줄 서던 날과 새로 기다린 날의 분모가 같다."""
    jobs = [
        PlannedJob("app", name, "0 3 * * *", 1800, samples=(1800.0,) * 12)
        for name in ("a", "b", "c")
    ]
    off = PlannedJob("app", "off", "50 2 * * *", 300, samples=(300.0, 300.0, 3600.0) * 4)
    world = World(jobs, DAYS[0], 3, total=2, limit=2, off=[off], repeats=40)
    assert world.late[jobs[2].key] == 1
    world.prepare(off.key)
    changed, waits = world.change(off)
    assert changed is not None and 0 < changed.share < 1
    assert 0 < waits[jobs[1].key] < 1
    _same(world, jobs, off, total=2, limit=2)
    _same(world, jobs, replace(jobs[0], cron="10 4 * * *"), total=2, limit=2)


def test_a_changed_interval_calculates_only_what_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    """시간은 시험하는 PC마다 달라서 따라간 회차를 센다. 날마다 도는 수집은 전체의 1/8도 안 된다."""
    world = World(KNOWN, DAYS[0], 7, total=LIMIT, limit=LIMIT, repeats=4)
    runs = 0

    def counted(real: Callable[..., tuple[list[object], int, int, int]]) -> object:
        def call(*args: object, **kwargs: object) -> object:
            nonlocal runs
            found = real(*args, **kwargs)
            runs += len(found[0])
            return found

        return call

    monkeypatch.setattr(RunQueue, "_play", counted(RunQueue._play))
    monkeypatch.setattr(RunQueue, "_rejoin", counted(RunQueue._rejoin))
    forecast(KNOWN, DAYS[0], 7, total=LIMIT, limit=LIMIT, repeats=4)
    every, runs = runs, 0
    daily = [job for job in KNOWN if len(job.cron.split()[1]) <= 2 and job.cron.endswith("* * *")
             and job.cron.split()[1].isdigit() and not is_brief(job)]
    assert len(daily) >= 5
    for job in daily:
        world.change(replace(job, cron="26 14 * * *"))
    assert 0 < runs / len(daily) < every / 8


def _around(
    jobs: list[PlannedJob], job: PlannedJob, start: datetime, days: int, total: int, limit: int,
) -> tuple[dict[datetime, tuple[object, ...]], dict[datetime, tuple[object, ...]]]:
    """``job``의 겹침을, 기간 전체를 한 번 계산한 것과 달라지는 동안만 계산한 것."""
    end = start + timedelta(days=days)
    changed = [*(item for item in jobs if item.key != job.key), job]
    every = [plan_runs(changed, start, end, total=total, slow=job.key)]
    world = World(
        [replace(item, samples=()) for item in jobs], start, days, total=total, limit=limit,
        repeats=1,
    )
    parts = world.around(replace(job, seconds=job.long_seconds or job.seconds, samples=()))
    old, new = (
        {
            run.fire: (run.together, run.others, run.crowded)
            for runs in some for run in crowded_runs(runs, job.key, limit=limit)
            if start <= run.fire < end and run.crowded
        }
        for some in (every, parts)
    )
    return old, new


@pytest.mark.parametrize(("mine", "rare", "at"), [
    # 드물게 도는 수집이 두 시간 넘게 기다린 뒤에 겹친다.
    (("10 5 * * *", 1200, 0), ("30 2 15 * *", 1800, 1), "05:10"),
    # 바꾼 수집이 두 시간 넘게 기다린 뒤에 겹친다.
    (("30 2 * * *", 1200, 1), ("50 4 15 * *", 1800, 0), "02:30"),
])
def test_a_long_queue_still_meets_a_rare_collection(
    mine: tuple[str, int, int], rare: tuple[str, int, int], at: str,
) -> None:
    pool = (("pool", 1),)
    job, other = (
        PlannedJob("a", name, cron, seconds, slots=pool * held)
        for name, (cron, seconds, held) in (("mine", mine), ("rare", rare))
    )
    jobs = [
        replace(job, cron="0 12 * * *"), other,
        PlannedJob("a", "load", "0 2 * * *", 10800, slots=pool),
        PlannedJob("a", "other", "5 5 * * *", 1200),
    ]
    old, new = _around(jobs, job, datetime(2027, 1, 2), 24, 3, 3)
    assert new == old
    [(fire, found)] = new.items()
    assert f"{fire:%m-%d %H:%M}" == f"01-15 {at}" and found[0] == 3


def test_the_month_ahead_matches_one_full_calculation() -> None:
    pick = random.Random(339)
    seen = 0
    for _ in range(40):
        jobs = [
            PlannedJob(
                "ab"[n % 2], f"j{n}",
                pick.choice(("*/20 * * * *", f"{pick.randrange(60)} */4 * * *",
                             f"{pick.randrange(60)} {pick.randrange(24)} * * *",
                             f"5 {pick.randrange(24)} {pick.randint(4, 9)} * *")),
                pick.choice((200, 900, 4000, 12000)), pick.choice((None, 15000)),
                priority=pick.choice((0, 0, 1)),
                slots=((f"app {n % 2}", 2),) if pick.random() < 0.7 else (),
            )
            for n in range(10)
        ]
        total = pick.choice((2, 3, 5))
        for job in jobs[:4]:
            old, new = _around(
                jobs, replace(job, cron=pick.choice(CHANGES)), DAYS[0], 14, total,
                pick.randint(2, total),
            )
            assert new == old
            seen += len(new)
    assert seen > 50


def test_asking_for_some_collections_leaves_the_rest_of_the_answer_alone() -> None:
    whole = World(KNOWN, DAYS[0], 4, total=LIMIT, limit=LIMIT, repeats=4)
    wanted = {job.key for job in KNOWN[::3]}
    some = World(KNOWN, DAYS[0], 4, total=LIMIT, limit=LIMIT, repeats=4, keys=wanted)
    assert some.found == {key: item for key, item in whole.found.items() if key in wanted}
    assert some.late == whole.late == {key: item.late for key, item in whole.found.items()}
    for key, item in whole.found.items():
        assert some.say(key, item.late) == item.say(item.late)
    for job in KNOWN[:6]:
        changed = replace(job, cron="26 */4 * * *")
        assert some.change(changed) == whole.change(changed)
