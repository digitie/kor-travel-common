# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""겹침 경고가 실제와 맞는지 본다.

``SERVER``는 세 앱이 함께 쓰는 서버의 일정을 옮긴 것이다. 이름, 시각, 걸린 시간은 바꿨다. 이 일정이
돈 사흘 동안 실제로 가장 많이 함께 돈 수는 5였고 기준은 6이다. 그래서 어느 수집에도 경고가 없어야
하고, 한 시각에 몰아 넣으면 반드시 있어야 한다.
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

LIMIT = 6
# 앱, 이름, 정기 시각, 평소 초, 오래 걸릴 때 초, 함께 돌 수 있는 수가 정해진 묶음
SERVER = (
    ("alpha", "01", "2 6 * * *", 30, 35, ""),
    ("alpha", "02", "2-59/15 * * * *", 3, 4, ""),
    ("beta", "01", "47 1 * * *", 2210, 2635, ""),
    ("beta", "02", "37 * * * *", 535, 825, ""),
    ("beta", "03", "2 * * * *", 355, 700, ""),
    ("beta", "04", "22 * * * *", 270, 470, ""),
    ("beta", "05", "7 * * * *", 255, 475, ""),
    ("beta", "06", "54 * * * *", 145, 295, ""),
    ("beta", "07", "32 18 * * *", 25, 50, ""),
    ("beta", "08", "17 2,5,8,11,14,17,20,23 * * *", 2320, 4300, ""),
    ("beta", "09", "2-59/5 * * * *", 4, 5, ""),
    ("beta", "10", "29 0,3,6,9,12,15,18,21 * * *", 470, 595, ""),
    ("beta", "11", "59 1,4,7,10,13,16,19,22 * * *", 1160, 2415, ""),
    ("beta", "12", "9 0,3,6,9,12,15,18,21 * * *", 170, 380, "g4"),
    ("beta", "13", "39 1,4,7,10,13,16,19,22 * * *", 575, 1325, "g4"),
    ("beta", "14", "42 5,6,8,17,18,20 * * *", 60, 70, ""),
    ("beta", "15", "47 5,6,8,17,18,20 * * *", 140, 165, ""),
    ("beta", "16", "52 5,6,8,17,18,20 * * *", 160, 220, ""),
    ("beta", "17", "32 5,6,8,17,18,20 * * *", 85, 100, ""),
    ("beta", "18", "28,43 * * * *", 120, 160, ""),
    ("beta", "19", "20 * * * *", 395, 770, ""),
    ("gamma", "01", "32 3 * * *", 440, 945, "g1"),
    ("gamma", "02", "47 2-22/4 * * *", 610, 640, "g1"),
    ("gamma", "03", "2 0,8,16 * * *", 3675, 4750, "g3"),
    ("gamma", "04", "32 2 * * *", 8, 28, "g1"),
    ("gamma", "05", "22 4 * * *", 5, 25, "g2"),
    ("gamma", "06", "32 6 * * *", 270, 920, "g1"),
    ("gamma", "07", "52 21 12-16 1,4,7,10 *", 310, 310, "g1"),
    ("gamma", "08", "2 * * * *", 230, 2465, "g1"),
    ("gamma", "09", "14 4 */3 * *", 755, 1200, "g1"),
    ("gamma", "10", "12 2 8 * *", 440, 440, "g1"),
    ("gamma", "11", "12 2 9-15 * *", 335, 335, "g1"),
    ("gamma", "12", "2 7 * * *", 10, 14, "g1"),
    ("gamma", "13", "12 2 5 * *", 335, 335, "g1"),
    ("gamma", "14", "22 19 6-9 * *", 335, 335, "g1"),
    ("gamma", "15", "12 2 7 * *", 335, 335, "g1"),
    ("gamma", "16", "32 5 * * *", 335, 335, "g1"),
    ("gamma", "17", "12 5 * * *", 325, 360, "g2"),
    ("gamma", "18", "32 4 * * *", 225, 400, "g1"),
    ("gamma", "19", "47 4 4 * *", 335, 335, "g1"),
    ("gamma", "20", "22 4 2-8 1,7 *", 1115, 1115, "g1"),
    ("gamma", "21", "2 3 * * *", 8, 210, "g1"),
    ("gamma", "22", "3-59/5 * * * *", 45, 65, "g2"),
    ("gamma", "23", "52 3 * * *", 45, 75, "g1"),
    ("gamma", "24", "27 */4 * * *", 90, 130, "g1"),
    ("gamma", "25", "42 3 * * *", 8, 35, "g1"),
    ("gamma", "26", "17 3 * * *", 9, 210, "g1"),
)
GROUPS = {"g1": 1, "g2": 1, "g3": 1, "g4": 3}
APPS = {"alpha": 10, "beta": 10, "gamma": 3}
JOBS = [
    PlannedJob(
        app, f"{app}-{name}", cron, seconds, long_seconds=long,
        slots=((app, APPS[app]), *(((group, GROUPS[group]),) if group else ())),
    )
    for app, name, cron, seconds, long, group in SERVER
]
DAYS = [datetime(2026, 12, 20) + timedelta(days=i) for i in range(3)]
# 평소에는 아무것도 몰려 있지 않은 시각.
RUSH = "2 13 * * *"


def _plan(jobs: list[PlannedJob], day: datetime, key: tuple[str, str]) -> list[PlannedRun]:
    return plan_runs(jobs, day, day + timedelta(days=1), total=LIMIT, slow=key)


def _crowded(jobs: list[PlannedJob], day: datetime, key: tuple[str, str]) -> list[CrowdedRun]:
    return [r for r in crowded_runs(_plan(jobs, day, key), key, limit=LIMIT) if r.fire >= day]


def _wait(jobs: list[PlannedJob], key: tuple[str, str]) -> timedelta:
    runs = [r for r in _plan(jobs, DAYS[0], key) if r.job.key == key and r.fire >= DAYS[0]]
    return max((run.start - run.fire for run in runs), default=timedelta())


@pytest.mark.parametrize("job", JOBS, ids=lambda job: job.name)
def test_no_warning_where_the_real_days_stayed_under_the_limit(job: PlannedJob) -> None:
    assert [_crowded(JOBS, day, job.key) for day in DAYS] == [[], [], []]


@pytest.mark.parametrize("job", JOBS, ids=lambda job: job.name)
def test_crowding_one_moment_always_warns(job: PlannedJob) -> None:
    """오래 걸리는 수집이 몰린 시각으로 옮기면 함께 돌거나 줄을 선다."""
    rush = [
        replace(other, cron=RUSH) if other.app == "beta" and other.seconds >= 250 else other
        for other in JOBS
    ]
    moved = with_cron(rush, job.key, RUSH)
    found = _crowded(moved, DAYS[0], job.key)
    assert found or _wait(moved, job.key) >= timedelta(minutes=10)
    if found:
        assert found[-1].together == LIMIT and len(found[-1].others) == LIMIT - 1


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
