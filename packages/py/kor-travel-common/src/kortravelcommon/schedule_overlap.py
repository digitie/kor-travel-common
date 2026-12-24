# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집이 겹치는 때를 앞으로의 실행 시각과 지난 실행 시간으로 계산한다(표준 라이브러리만).

같은 서버의 다른 앱 일정도 함께 넣는다. 결과는 경고용이고 저장을 막지 않는다. Dagster 대기열처럼
동시 실행 제한에 걸린 회차는 자리가 날 때까지 줄을 세운다. 실행 시간은 지난 기록에서 온 값이라
실제와 다를 수 있다.
"""

from __future__ import annotations

import heapq
import math
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import lru_cache
from itertools import groupby

from .cron_period import cron_fires

__all__ = [
    "LONG_WAIT",
    "SHORTEST_CROWD",
    "WARM_UP",
    "CrowdedRun",
    "PlannedJob",
    "PlannedRun",
    "busy_periods",
    "crowded_runs",
    "fires_between",
    "plan_runs",
    "spare_memory",
    "with_cron",
]


SHORTEST_CROWD = timedelta(minutes=1)
"""이보다 짧게 겹친 것은 세지 않는다. 몇 초 만에 끝나는 점검이 정각에 몰리는 일은 늘 있다."""
LONG_WAIT = timedelta(minutes=3)
"""줄을 서서 이만큼 늦게 시작하면 알린다."""
WARM_UP = timedelta(hours=6)
"""보려는 기간의 앞뒤로 더 계산하는 시간. 앞서 시작해 아직 도는 회차를 센다."""


@dataclass(frozen=True, slots=True)
class PlannedJob:
    """``app``과 ``name``이 함께 이름이다. ``cron``은 정기로 도는 시각이다."""

    app: str
    name: str
    cron: str
    seconds: float
    """평소 걸리는 시간."""
    memory_bytes: int | None = None
    """최대 메모리. 다른 앱의 수집처럼 모르면 비운다."""
    long_seconds: float | None = None
    """오래 걸릴 때의 시간. 살펴보는 수집 하나에만 쓴다(``plan_runs``의 ``slow``)."""
    slots: tuple[tuple[str, int], ...] = ()
    """이 수집이 자리를 하나씩 쓰는 동시 실행 묶음의 이름과 자리 수."""
    priority: int = 0
    """대기열에서 큰 것이 먼저 돈다."""
    samples: tuple[float, ...] = ()
    """최근에 성공한 회차마다 걸린 시간. `overlap_forecast`가 하나씩 골라 쓴다."""

    @property
    def key(self) -> tuple[str, str]:
        return self.app, self.name


@dataclass(frozen=True, slots=True)
class PlannedRun:
    job: PlannedJob
    fire: datetime
    """일정의 시각. 줄을 서면 ``start``가 이보다 늦다."""
    start: datetime
    end: datetime
    behind: tuple[tuple[str, str], ...] = ()
    """줄을 섰다면 그때 자리를 쓰고 있던 수집. 늦게 끝나는 것이 앞이다."""


@dataclass(frozen=True, slots=True)
class CrowdedRun:
    """한 회차가 도는 동안 가장 많이 겹친 순간과 메모리 여유."""

    fire: datetime
    together: int
    """그 순간 도는 수집 수. 자신을 포함한다."""
    others: tuple[tuple[str, str], ...]
    crowded: bool
    spare_bytes: int | None
    """이 회차 동안 가장 적게 남는 메모리의 예상. 모르면 비운다."""
    short_of_memory: bool


@lru_cache(maxsize=1024)
def fires_between(cron: str, start: datetime, end: datetime) -> tuple[datetime, ...]:
    """``start``부터 ``end`` 전까지의 회차. 같은 주기를 되풀이해 물으므로 기억해 둔다."""
    return tuple(cron_fires(cron, start, end))


def plan_runs(
    jobs: Iterable[PlannedJob], start: datetime, end: datetime, *,
    total: int | None = None, slow: tuple[str, str] | None = None,
) -> list[PlannedRun]:
    """기간과 겹치는 회차. 기간 전에 시작해 아직 도는 것과, 기간의 마지막 회차가 도는 동안 뒤따라
    시작하는 것도 넣는다. 그래서 ``end`` 뒤의 회차도 나온다. 기간의 회차만 볼 때는 거른다.

    ``total``은 한 번에 돌 수 있는 수집의 수다. 같은 수집은 앞 회차가 끝나기 전에 다시 시작하지
    않는다(`coalescing_schedule`과 같다). ``slow`` 수집만 오래 걸릴 때의 시간으로 센다. 모든 수집이
    한꺼번에 오래 걸리는 날은 거의 없어, 모두 그렇게 세면 실제보다 훨씬 많이 겹친다.
    """
    items = list(jobs)
    lengths = {
        job.key: timedelta(seconds=max(
            job.long_seconds if job.key == slow and job.long_seconds else job.seconds, 1.0
        ))
        for job in items
    }
    margin = max([WARM_UP, *lengths.values()])
    since, until = start - margin, end + margin
    fires = sorted(
        ((fire, -job.priority, job.key, job) for job in items
         for fire in fires_between(job.cron, since, until)),
        key=lambda item: item[:3],
    )
    runs: list[PlannedRun] = []
    waiting: list[tuple[int, datetime, tuple[str, str], PlannedJob]] = []
    running: list[tuple[datetime, tuple[str, str], PlannedJob]] = []
    active: set[tuple[str, str]] = set()
    used: Counter[str] = Counter()
    behind: dict[tuple[str, str], tuple[tuple[str, str], ...]] = {}
    index = 0
    while index < len(fires) or running:
        upcoming = [fires[index][0]] if index < len(fires) else []
        now = min(upcoming + [run[0] for run in running[:1]])
        while running and running[0][0] <= now:
            _, key, job = heapq.heappop(running)
            active.discard(key)
            used.subtract(name for name, _ in job.slots)
        while index < len(fires) and fires[index][0] <= now:
            fire, order, key, job = fires[index]
            index += 1
            if key not in active:
                active.add(key)
                waiting.append((order, fire, key, job))
        waiting.sort(key=lambda item: item[:3])
        left = []
        for item in waiting:
            _, fire, key, job = item
            full = {name for name, size in job.slots if used[name] >= size}
            if full or (total is not None and len(running) >= total):
                if key not in behind:
                    behind[key] = tuple(
                        other.key for _, _, other in sorted(
                            running, key=lambda run: run[0], reverse=True
                        ) if not full or full & {name for name, _ in other.slots}
                    )
                left.append(item)
                continue
            used.update(name for name, _ in job.slots)
            finish = now + lengths[key]
            heapq.heappush(running, (finish, key, job))
            waited = behind.pop(key, ())
            if finish > start:
                runs.append(PlannedRun(job, fire, now, finish, waited))
        waiting = left
    last = max((run.end for run in runs if run.fire < end), default=end)
    return sorted(
        (run for run in runs if run.start < last), key=lambda run: (run.fire, run.job.key)
    )


def busy_periods(
    runs: Sequence[PlannedRun], start: datetime, end: datetime, *, limit: int | None = None
) -> list[tuple[datetime, datetime, int]]:
    """기간을 겹친 수가 같은 구간으로 나눈다. 하루 시간표 그림과 겹침 판정이 함께 쓴다.

    ``limit``을 주면 그 수에 `SHORTEST_CROWD`보다 짧게 닿은 구간을 ``limit - 1``로 낮춘다.
    """
    changes: Counter[datetime] = Counter({start: 0, end: 0})
    for run in runs:
        if run.start < end and run.end > start:
            changes[max(run.start, start)] += 1
            changes[min(run.end, end)] -= 1
    edges = sorted(changes)
    count, periods = 0, []
    for left, right in zip(edges, edges[1:], strict=False):
        count += changes[left]
        periods.append((left, right, count))
    if limit is not None:
        periods = _without_brief_crowds(periods, limit)
    merged: list[tuple[datetime, datetime, int]] = []
    for left, right, count in periods:
        if merged and merged[-1][2] == count:
            merged[-1] = (merged[-1][0], right, count)
        else:
            merged.append((left, right, count))
    return merged


def _without_brief_crowds(
    periods: Sequence[tuple[datetime, datetime, int]], limit: int
) -> list[tuple[datetime, datetime, int]]:
    found: list[tuple[datetime, datetime, int]] = []
    for over, group in groupby(periods, key=lambda period: period[2] >= limit):
        part = list(group)
        brief = over and part[-1][1] - part[0][0] < SHORTEST_CROWD
        found += [(a, b, limit - 1) for a, b, _ in part] if brief else part
    return found


def crowded_runs(
    runs: Sequence[PlannedRun],
    key: tuple[str, str],
    *,
    limit: int | None,
    spare: Callable[[datetime, datetime], int | None] = lambda _start, _end: None,
) -> list[CrowdedRun]:
    """``key`` 수집의 회차 가운데 ``limit``개 이상 겹치거나 메모리가 모자랄 수 있는 것.

    ``limit``을 모르면(``None``) 겹침은 판정하지 않는다. ``spare``는 그 기간에 이 수집을 빼고 남는
    메모리다(`spare_memory`).
    """
    if limit is not None and limit < 2:
        raise ValueError("겹침 기준은 2 이상이어야 합니다.")
    mine = [run for run in runs if run.job.key == key]
    if not mine:
        return []
    periods = busy_periods(
        runs, min(run.start for run in runs), max(run.end for run in runs), limit=limit
    )
    found = []
    for run in mine:
        first = bisect_right(periods, run.start, key=lambda period: period[1])
        last = bisect_left(periods, run.end, key=lambda period: period[0])
        left, _, together = max(periods[first:last], key=lambda period: period[2])
        reserve = spare(run.start, run.end)
        need = run.job.memory_bytes
        crowded = limit is not None and together >= limit
        short = reserve is not None and need is not None and need > reserve
        if not crowded and not short:
            continue
        moment = max(left, run.start)
        found.append(CrowdedRun(
            fire=run.fire,
            together=together,
            others=tuple(sorted(
                r.job.key for r in runs if r.start <= moment < r.end and r is not run
            )),
            crowded=crowded, spare_bytes=reserve, short_of_memory=short,
        ))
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


def with_cron(
    jobs: Iterable[PlannedJob], key: tuple[str, str], cron: str
) -> list[PlannedJob]:
    """한 수집의 주기만 바꾼 목록. 바꾸기 전과 뒤를 견줄 때 쓴다."""
    return [replace(job, cron=cron) if job.key == key else job for job in jobs]
