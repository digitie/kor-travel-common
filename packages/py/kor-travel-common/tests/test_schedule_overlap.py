# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""겹침 경고가 실제와 맞는지 본다.

``SERVER``는 세 앱이 함께 쓰는 서버의 일정을 옮긴 것이다. 이름, 시각, 걸린 시간은 바꿨다. 이 일정이
돈 사흘의 실행 기록에서 1분 넘게 기준에 닿은 적이 있는 수집을 따로 적었다. 닿은 적이 없는 수집에는
경고가 없어야 하고, 한 시각에 몰아 넣으면 모든 수집에 반드시 있어야 한다.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from kortravelcommon.schedule_overlap import (
    CrowdedRun,
    PlannedJob,
    PlannedRun,
    busy_periods,
    crowded_runs,
    plan_runs,
    with_cron,
)

LIMIT = 5
# 앱, 이름, 정기 시각, 평소 초, 오래 걸릴 때 초, 함께 돌 수 있는 수가 정해진 묶음, 우선순위,
# 실제로 기준에 닿은 적
SERVER = (
    ("alpha", "01", "2 6 * * *", 30, 35, "", 0, False),
    ("alpha", "02", "2-59/15 * * * *", 3, 6, "", 0, False),
    ("beta", "01", "47 1 * * *", 2210, 2740, "g6", 0, True),
    ("beta", "02", "37 * * * *", 535, 945, "g6", 5, True),
    ("beta", "03", "2 * * * *", 355, 985, "g6", 5, True),
    ("beta", "04", "22 * * * *", 270, 620, "g6", 5, True),
    ("beta", "05", "7 * * * *", 255, 590, "", 5, True),
    ("beta", "06", "54 * * * *", 145, 320, "", 0, True),
    ("beta", "07", "32 18 * * *", 25, 50, "g6", 0, False),
    ("beta", "08", "17 2,5,8,11,14,17,20,23 * * *", 2320, 4520, "g6", 5, True),
    ("beta", "09", "2-59/5 * * * *", 4, 6, "", 10, False),
    ("beta", "10", "29 0,3,6,9,12,15,18,21 * * *", 470, 600, "g6 g5", 5, True),
    ("beta", "11", "59 1,4,7,10,13,16,19,22 * * *", 1160, 2530, "g6 g5", 5, True),
    ("beta", "12", "9 0,3,6,9,12,15,18,21 * * *", 170, 390, "g6 g5", 5, True),
    ("beta", "13", "39 1,4,7,10,13,16,19,22 * * *", 575, 1355, "g6 g5", 5, True),
    ("beta", "14", "42 5,17 * * *", 60, 85, "g6", 5, False),
    ("beta", "15", "47 5,17 * * *", 140, 165, "g6", 5, False),
    ("beta", "16", "52 5,17 * * *", 160, 230, "g6", 5, False),
    ("beta", "17", "32 5,17 * * *", 85, 110, "g6", 5, False),
    ("beta", "18", "28,43 * * * *", 120, 185, "", 0, True),
    ("beta", "19", "20 * * * *", 395, 1085, "", 0, True),
    ("gamma", "01", "32 3 * * *", 480, 1200, "g1", 0, False),
    ("gamma", "02", "47 2-22/4 * * *", 610, 640, "g1", 0, True),
    ("gamma", "03", "2 0,8,16 * * *", 3675, 5000, "g3", 5, True),
    ("gamma", "04", "32 2 * * *", 10, 65, "g1", 0, False),
    ("gamma", "05", "22 4 * * *", 5, 50, "g2", 0, False),
    ("gamma", "06", "32 6 * * *", 270, 920, "g1", 0, False),
    ("gamma", "07", "52 21 12-16 1,4,7,10 *", 310, 310, "g1", 0, False),
    ("gamma", "08", "2 * * * *", 230, 3250, "g1", 0, True),
    ("gamma", "09", "14 4 */3 * *", 755, 1200, "g1", 0, False),
    ("gamma", "10", "12 2 8 * *", 440, 440, "g1", 0, False),
    ("gamma", "11", "12 2 9-15 * *", 30, 35, "g1", 0, False),
    ("gamma", "12", "2 7 * * *", 10, 14, "g1", 0, False),
    ("gamma", "13", "12 2 5 * *", 30, 35, "g1", 0, False),
    ("gamma", "14", "22 19 6-9 * *", 30, 35, "g1", 0, True),
    ("gamma", "15", "12 2 7 * *", 30, 35, "g1", 0, False),
    ("gamma", "16", "32 5 * * *", 30, 35, "g1", 0, False),
    ("gamma", "17", "12 5 * * *", 330, 395, "g2", 0, False),
    ("gamma", "18", "32 4 * * *", 250, 650, "g1", 0, False),
    ("gamma", "19", "47 4 4 * *", 30, 35, "g1", 0, False),
    ("gamma", "20", "22 4 2-8 1,7 *", 1115, 1115, "g1", 0, False),
    ("gamma", "21", "2 3 * * *", 9, 290, "g1", 0, False),
    ("gamma", "22", "3-59/5 * * * *", 45, 65, "g2", 10, True),
    ("gamma", "23", "52 3 * * *", 50, 130, "g1", 0, False),
    ("gamma", "24", "27 */4 * * *", 90, 175, "g1", 5, True),
    ("gamma", "25", "37 6 1 * *", 30, 35, "", 0, False),
    ("gamma", "26", "42 3 * * *", 9, 55, "g1", 0, False),
    ("gamma", "27", "17 3 * * *", 14, 210, "g1", 0, False),
)
GROUPS = {"g1": 1, "g2": 1, "g3": 1, "g4": 2, "g5": 1, "g6": 3}
APPS = {"alpha": 1, "beta": 4, "gamma": 3}
JOBS = [
    PlannedJob(
        app, f"{app}-{name}", cron, seconds, long_seconds=long, priority=priority,
        slots=((app, APPS[app]), *((group, GROUPS[group]) for group in groups.split())),
    )
    for app, name, cron, seconds, long, groups, priority, _ in SERVER
]
QUIET = [job for job, row in zip(JOBS, SERVER, strict=True) if not row[-1]]
DAYS = [datetime(2026, 12, 20) + timedelta(days=i) for i in range(3)]
# 평소에는 아무것도 몰려 있지 않은 시각과 자정 앞뒤.
RUSHES = ("2 13 * * *", "45 23 * * *", "58 23 * * *", "2 0 * * *")
RUSH = RUSHES[0]


def _plan(jobs: list[PlannedJob], day: datetime, key: tuple[str, str]) -> list[PlannedRun]:
    return plan_runs(jobs, day, day + timedelta(days=1), total=LIMIT, slow=key)


def _crowded(jobs: list[PlannedJob], day: datetime, key: tuple[str, str]) -> list[CrowdedRun]:
    found = crowded_runs(_plan(jobs, day, key), key, limit=LIMIT)
    return [run for run in found if day <= run.fire < day + timedelta(days=1)]


def _wait(jobs: list[PlannedJob], key: tuple[str, str]) -> timedelta:
    runs = [
        r for r in _plan(jobs, DAYS[0], key) if r.job.key == key and DAYS[0] <= r.fire < DAYS[1]
    ]
    return max((run.start - run.fire for run in runs), default=timedelta())


@pytest.mark.parametrize("job", QUIET, ids=lambda job: job.name)
def test_no_warning_where_the_real_days_stayed_under_the_limit(job: PlannedJob) -> None:
    assert [_crowded(JOBS, day, job.key) for day in DAYS] == [[], [], []]


@pytest.mark.parametrize("moment", RUSHES)
@pytest.mark.parametrize("job", JOBS, ids=lambda job: job.name)
def test_crowding_one_moment_always_warns(job: PlannedJob, moment: str) -> None:
    """오래 걸리는 수집이 몰린 시각으로 옮기면 함께 돌거나 줄을 선다."""
    rush = [
        replace(other, cron=moment) if other.seconds >= 250 else other
        for other in JOBS
    ]
    moved = with_cron(rush, job.key, moment)
    found = _crowded(moved, DAYS[0], job.key)
    assert found or _wait(moved, job.key) >= timedelta(minutes=3)
    if found:
        assert found[-1].together == LIMIT and len(found[-1].others) == LIMIT - 1


@pytest.mark.parametrize("moment", RUSHES[1:3])
@pytest.mark.parametrize(
    "job", [job for job in JOBS if (job.long_seconds or 0) >= 1200], ids=lambda job: job.name
)
def test_a_crowd_just_after_midnight_warns_the_run_before_it(job: PlannedJob, moment: str) -> None:
    """자정 전에 시작해 도는 동안 0시 2분에 수집이 몰린다."""
    rush = [replace(o, cron=RUSHES[3]) if o.seconds >= 250 else o for o in JOBS]
    found = _crowded(with_cron(rush, job.key, moment), DAYS[0], job.key)
    assert [run.together for run in found] == [LIMIT]


def test_a_run_past_midnight_meets_the_next_day() -> None:
    jobs = [PlannedJob("a", "x", "50 23 * * *", 7200), PlannedJob("b", "y", "10 0 * * *", 3600)]
    for key in (("a", "x"), ("b", "y")):
        [found] = [
            run for run in crowded_runs(plan_runs(jobs, DAYS[0], DAYS[1]), key, limit=2)
            if DAYS[0] <= run.fire < DAYS[1]
        ]
        assert found.together == 2 and len(found.others) == 1


def test_a_group_that_runs_one_at_a_time_waits_instead_of_overlapping() -> None:
    group = [job for job in JOBS if ("g1", 1) in job.slots]
    moved = [replace(job, cron=RUSH) if job in group else job for job in JOBS]
    plan = plan_runs(moved, DAYS[0], DAYS[0] + timedelta(days=1), total=LIMIT)
    mine = sorted(
        (run for run in plan if ("g1", 1) in run.job.slots and run.fire.hour == 13),
        key=lambda run: run.start,
    )
    assert len(mine) == len(group)
    assert all(a.end <= b.start for a, b in zip(mine, mine[1:], strict=False))
    assert mine[0].behind == () and mine[0].job.key in mine[1].behind
    assert all(_crowded(moved, DAYS[0], job.key) == [] for job in group[:3])


def test_only_the_watched_collection_uses_its_long_time() -> None:
    jobs = [
        PlannedJob("a", "x", "0 1 * * *", 600, long_seconds=6000),
        PlannedJob("b", "y", "30 1 * * *", 600, long_seconds=6000),
    ]
    day = DAYS[0]
    plan = {r.job.name: r.end - r.start for r in _plan(jobs, day, ("a", "x"))}
    assert plan == {"x": timedelta(seconds=6000), "y": timedelta(seconds=600)}


def test_total_limit_and_priority_order_the_queue() -> None:
    jobs = [
        PlannedJob("a", "long", "0 1 * * *", 3600),
        PlannedJob("a", "low", "10 1 * * *", 60),
        PlannedJob("a", "high", "20 1 * * *", 60, priority=5),
    ]
    runs = plan_runs(jobs, DAYS[0], DAYS[0] + timedelta(days=1), total=1)
    starts = {run.job.name: run.start for run in runs}
    assert starts["high"] == DAYS[0] + timedelta(hours=2)
    assert starts["low"] == DAYS[0] + timedelta(hours=2, minutes=1)
    assert max(count for *_, count in busy_periods(runs, DAYS[0], DAYS[1])) == 1


@pytest.mark.parametrize("job", JOBS, ids=lambda job: job.name)
def test_looking_around_one_collection_keeps_its_answer(job: PlannedJob) -> None:
    """이어지지 않는 회차를 빼도 그 수집의 회차, 겹침, 앞에 선 수집은 전체를 계산한 것과 같다."""
    asked = {"total": LIMIT, "slow": job.key}
    every = plan_runs(JOBS, DAYS[0], DAYS[1], **asked)
    near = plan_runs(JOBS, DAYS[0], DAYS[1], around=job.key, **asked)
    assert [run for run in near if run.job == job] == [run for run in every if run.job == job]
    assert crowded_runs(near, job.key, limit=LIMIT) == crowded_runs(every, job.key, limit=LIMIT)


def test_overlap_shorter_than_a_minute_is_not_a_crowd() -> None:
    def plan(seconds: float) -> list[PlannedRun]:
        jobs = [PlannedJob("a", "x", "0 1 * * *", 3600), PlannedJob("b", "y", "5 1 * * *", seconds)]
        return plan_runs(jobs, DAYS[0], DAYS[1])

    assert crowded_runs(plan(59), ("a", "x"), limit=2) == []
    assert [run.together for run in crowded_runs(plan(60), ("a", "x"), limit=2)] == [2]
    brief = busy_periods(plan(59), DAYS[0], DAYS[1], limit=2)
    assert [count for *_, count in brief] == [0, 1, 0]
    # 기준을 모르면 겹침을 판정하지 않는다.
    assert crowded_runs(plan(60), ("a", "x"), limit=None) == []
