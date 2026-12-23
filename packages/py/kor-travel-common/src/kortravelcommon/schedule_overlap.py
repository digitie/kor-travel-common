# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집이 겹치는 때를 앞으로의 실행 시각과 지난 실행 시간으로 계산한다(표준 라이브러리만).

같은 서버의 다른 앱 일정도 함께 넣는다. 결과는 경고용이고 저장을 막지 않는다. 실행 시간은 지난
기록에서 온 값이라 실제와 다를 수 있고, 대기열에서 기다린 시간은 반영하지 않는다.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from .cron_period import cron_fires

__all__ = [
    "CrowdedRun",
    "PlannedJob",
    "PlannedRun",
    "busy_periods",
    "crowded_runs",
    "plan_runs",
    "spare_memory",
    "with_cron",
]


@dataclass(frozen=True, slots=True)
class PlannedJob:
    """``app``과 ``name``이 함께 이름이다. ``seconds``는 평소보다 오래 걸릴 때의 시간을 권한다."""

    app: str
    name: str
    cron: str
    seconds: float
    memory_bytes: int | None = None
    """최대 메모리. 다른 앱의 수집처럼 모르면 비운다."""

    @property
    def key(self) -> tuple[str, str]:
        return self.app, self.name


@dataclass(frozen=True, slots=True)
class PlannedRun:
    job: PlannedJob
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class CrowdedRun:
    """한 회차가 도는 동안 가장 많이 겹친 순간과 메모리 여유."""

    start: datetime
    together: int
    """그 순간 도는 수집 수. 자신을 포함한다."""
    others: tuple[tuple[str, str], ...]
    crowded: bool
    spare_bytes: int | None
    """이 회차 동안 가장 적게 남는 메모리의 예상. 모르면 비운다."""
    short_of_memory: bool


def plan_runs(jobs: Iterable[PlannedJob], start: datetime, end: datetime) -> list[PlannedRun]:
    """기간과 겹치는 회차. 기간 전에 시작해 아직 도는 것도 넣는다.

    같은 수집은 앞 회차가 끝나기 전에 다시 시작하지 않는다(`coalescing_schedule`과 같다).
    """
    runs: list[PlannedRun] = []
    for job in jobs:
        length = timedelta(seconds=max(job.seconds, 1.0))
        busy_until: datetime | None = None
        for fire in cron_fires(job.cron, start - length, end):
            if busy_until is not None and fire < busy_until:
                continue
            busy_until = fire + length
            if busy_until > start:
                runs.append(PlannedRun(job, fire, busy_until))
    return sorted(runs, key=lambda run: (run.start, run.job.key))


def _at(runs: Sequence[PlannedRun], moment: datetime) -> list[PlannedRun]:
    return [run for run in runs if run.start <= moment < run.end]


def crowded_runs(
    runs: Sequence[PlannedRun],
    key: tuple[str, str],
    *,
    limit: int,
    spare: Callable[[datetime, datetime], int | None] = lambda _start, _end: None,
) -> list[CrowdedRun]:
    """``key`` 수집의 회차 가운데 ``limit``개 이상 겹치거나 메모리가 모자랄 수 있는 것.

    ``spare``는 그 기간에 이 수집을 빼고 남는 메모리다(`spare_memory`).
    """
    if limit < 2:
        raise ValueError("겹침 기준은 2 이상이어야 합니다.")
    found = []
    for run in runs:
        if run.job.key != key:
            continue
        near = [r for r in runs if r.start < run.end and r.end > run.start]
        # 겹친 수는 어떤 회차가 시작할 때만 늘어나므로 시작 시각만 보면 가장 많은 순간을 찾는다.
        moments = sorted({run.start, *(r.start for r in near if r.start >= run.start)})
        worst = max((_at(near, moment) for moment in moments), key=len)
        left = spare(run.start, run.end)
        need = run.job.memory_bytes
        item = CrowdedRun(
            start=run.start,
            together=len(worst),
            others=tuple(sorted(r.job.key for r in worst if r is not run)),
            crowded=len(worst) >= limit,
            spare_bytes=left,
            short_of_memory=left is not None and need is not None and need > left,
        )
        if item.crowded or item.short_of_memory:
            found.append(item)
    return found


def spare_memory(
    history: Sequence[tuple[datetime, int]],
    usual_runs: Sequence[PlannedRun] = (),
    *,
    minimum_days: int = 3,
) -> Callable[[datetime, datetime], int | None]:
    """지난 며칠의 서버 여유 메모리로 어느 시각에 남을 메모리를 짐작하는 함수.

    ``history``는 (현지 시각, 여유 바이트)이고 하루 중 같은 시각끼리 견줘 가장 적었던 값을 쓴다.
    서버 전체의 실제 값이라 다른 앱의 수집과 화면 요청이 이미 들어 있다. ``usual_runs``는 이
    수집이 지금 주기로 도는 회차다. 그때의 값에는 이 수집이 이미 들어 있어 견줄 수 없으므로
    ``None``이다. ``minimum_days``일의 기록이 모이지 않아도 ``None``이다.
    """
    slot_minutes = 10
    slots: dict[int, dict[object, int]] = {}
    for at, value in history:
        slot = (at.hour * 60 + at.minute) // slot_minutes
        days = slots.setdefault(slot, {})
        days[at.date()] = min(value, days.get(at.date(), value))
    usual = {
        (moment.hour * 60 + moment.minute) // slot_minutes
        for run in usual_runs
        for moment in _steps(run.start, run.end, slot_minutes)
    }

    def lookup(start: datetime, end: datetime) -> int | None:
        lowest: int | None = None
        for moment in _steps(start, end, slot_minutes):
            slot = (moment.hour * 60 + moment.minute) // slot_minutes
            days = slots.get(slot, {})
            if slot in usual or len(days) < minimum_days:
                return None
            value = min(days.values())
            lowest = value if lowest is None else min(lowest, value)
        return lowest

    return lookup


def _steps(start: datetime, end: datetime, minutes: int) -> list[datetime]:
    """``start``부터 ``end`` 전까지 지나는 칸마다 시각 하나. 하루를 넘으면 하루로 줄인다."""
    first = start.replace(minute=start.minute - start.minute % minutes, second=0, microsecond=0)
    end = min(end, start + timedelta(days=1))
    count = max(1, math.ceil((end - first) / timedelta(minutes=minutes)))
    return [first + timedelta(minutes=minutes * index) for index in range(count)]


def busy_periods(
    runs: Sequence[PlannedRun], start: datetime, end: datetime
) -> list[tuple[datetime, datetime, int]]:
    """기간을 겹친 수가 같은 구간으로 나눈다. 하루 시간표 그림에 쓴다."""
    edges = {start, end}
    for run in runs:
        edges.update(edge for edge in (run.start, run.end) if start < edge < end)
    ordered = sorted(edges)
    periods: list[tuple[datetime, datetime, int]] = []
    for left, right in zip(ordered, ordered[1:], strict=False):
        count = len(_at(runs, left))
        if periods and periods[-1][2] == count:
            periods[-1] = (periods[-1][0], right, count)
        else:
            periods.append((left, right, count))
    return periods


def with_cron(
    jobs: Iterable[PlannedJob], key: tuple[str, str], cron: str
) -> list[PlannedJob]:
    """한 수집의 주기만 바꾼 목록. 바꾸기 전과 뒤를 견줄 때 쓴다."""
    return [replace(job, cron=cron) if job.key == key else job for job in jobs]
