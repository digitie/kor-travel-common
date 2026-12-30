# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집이 겹치는 때를 앞으로의 실행 시각과 지난 실행 시간으로 계산한다(표준 라이브러리만).

같은 서버의 다른 앱 일정도 함께 넣는다. 결과는 경고용이고 저장을 막지 않는다. Dagster 대기열처럼
동시 실행 제한에 걸린 회차는 자리가 날 때까지 줄을 세운다. 실행 시간은 지난 기록에서 온 값이라
실제와 다를 수 있다.
"""

from __future__ import annotations

import math
from array import array
from bisect import bisect_left, bisect_right, insort
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import lru_cache
from heapq import heappop, heappush
from itertools import groupby

from .cron_period import cron_fires

__all__ = [
    "BITS",
    "JOB",
    "LONG_WAIT",
    "SHORTEST_CROWD",
    "WARM_UP",
    "CrowdedRun",
    "Cuts",
    "Periods",
    "PlannedJob",
    "PlannedRun",
    "Rooms",
    "RunQueue",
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


@lru_cache(maxsize=8192)
def _day_fires(cron: str, day: datetime) -> tuple[datetime, ...]:
    return tuple(cron_fires(cron, day, day + timedelta(days=1)))


def fires_between(cron: str, start: datetime, end: datetime) -> tuple[datetime, ...]:
    """``start``부터 ``end`` 전까지의 회차. 겹치는 기간을 되풀이해 물으므로 날마다 기억해 둔다."""
    found: list[datetime] = []
    day = start.replace(hour=0, minute=0, second=0, microsecond=0)
    while day < end:
        fires = _day_fires(cron, day)
        if fires and (day < start or day + timedelta(days=1) > end):
            fires = fires[bisect_left(fires, start):bisect_left(fires, end)]
        found += fires
        day += timedelta(days=1)
    return tuple(found)


@lru_cache(maxsize=8192)
def _day_micros(cron: str, day: datetime) -> tuple[int, ...]:
    return tuple(_micro(fire - day) for fire in _day_fires(cron, day))


def _micros_between(cron: str, start: datetime, end: datetime) -> list[int]:
    """`fires_between`의 회차가 ``start``에서 몇 마이크로초 뒤인지."""
    found: list[int] = []
    day, until = start.replace(hour=0, minute=0, second=0, microsecond=0), _micro(end - start)
    while day < end:
        shift = _micro(day - start)
        found += [
            at for micro in _day_micros(cron, day) if 0 <= (at := micro + shift) < until
        ]
        day += timedelta(days=1)
    return found


type Fire = tuple[int, int, int, int]
"""(시각, 순서, 수집 번호, 걸린 시간의 자리)."""
type Span = tuple[int, int, int, int]
"""(회차, 시작, 끝, 수집 번호)."""


class Periods:
    """차례대로 적은, 겹치지 않는 구간. 어느 동안과 만나는지 빨리 답한다."""

    __slots__ = ("ends", "starts")

    def __init__(self) -> None:
        self.starts, self.ends = array("q"), array("q")  # 수만 개를 쥐고 있어 목록보다 작게 둔다.

    def add(self, start: int, end: int) -> None:
        """앞의 것과 맞닿아도 잇지 않는다. 그 순간에 자리가 났다가 다시 찼다는 뜻이다."""
        self.starts.append(start)
        self.ends.append(end)

    def stretch(self, start: int, end: int) -> None:
        """앞의 것과 맞닿으면 잇는다."""
        if self.ends and self.ends[-1] == start:
            self.ends[-1] = end
        else:
            self.add(start, end)

    def meets(self, start: int, end: int) -> bool:
        at = bisect_right(self.ends, start)
        return at < len(self.ends) and self.starts[at] < end


class Rooms:
    """수집 하나가 들고 나도 나머지가 그대로인지 알 수 있게, 자리가 없던 동안을 적는다.

    전체 자리는 묶음들의 뒤에 하나 더 있는 묶음으로 본다.
    """

    __slots__ = ("brim", "crowded", "held", "taken")

    def __init__(self, queue: RunQueue, limit: int) -> None:
        self.brim = limit - 1
        self.crowded = Periods()
        """하나가 더 돌면 겹침 기준에 닿는 동안."""
        self.taken = [Periods() for _ in range(len(queue.sizes) + 1)]
        """묶음마다 자리가 다 찬 동안."""
        self.held = [Periods() for _ in range(len(queue.sizes) + 1)]
        """묶음마다 자리가 다 차고 그 묶음을 쓰는 수집이 줄을 선 동안."""


@dataclass(slots=True)
class Cuts:
    """계산을 끊었다 이을 수 있는 때. 줄을 선 수집이 없고 도는 수집도 거의 없다."""

    limit: int
    """그 순간에 이만큼 돌고 있었으면 끊지 않는다. 겹친 구간을 나누지 않기 위해서다."""
    rooms: Rooms | None = None
    """주면 자리가 없던 동안도 적는다."""
    times: array[int] = field(default_factory=lambda: array("q"))
    running: list[tuple[int, ...]] = field(default_factory=list)
    """그때 돌던 수집(`RunQueue`의 표기). 앞으로의 계산은 이것과 남은 회차로만 정해진다."""

    def has(self, cut: int, job: int) -> bool:
        return any(run & JOB == job for run in self.running[cut])


_CUT_GAP = 60
_CUT_RUNNING = 3
_NEVER = 1 << 62
# 도는 수집은 (끝나는 때, 수집 번호)를 정수 하나로 적는다. 비교가 빠르고, 오래 쥐고 있어도 쓰레기
# 수집이 훑지 않는다.
BITS = 16
JOB = (1 << BITS) - 1


class RunQueue:
    """Dagster 대기열. 시각과 시간은 정수이고 단위는 쓰는 쪽이 정한다.

    `play`는 아무것도 돌지 않는 때에서 다음에 아무것도 돌지 않는 때까지, 한 묶음만 계산한다.
    묶음끼리는 서로 영향이 없어 살펴볼 묶음만 골라 계산할 수 있다. `replay`는 앞서 적어 둔 때에서
    이어 계산하다가, 도는 수집이 앞의 계산과 다시 같아지면 멈춘다.
    """

    __slots__ = ("active", "sizes", "slots", "total", "used", "watched")

    def __init__(self, jobs: Sequence[PlannedJob], total: int | None) -> None:
        self.total = len(jobs) if total is None else total
        # 전체보다 큰 자리는 먼저 차지 않아 셀 필요가 없다.
        sizes = {
            name: size for job in jobs for name, size in job.slots if size < self.total
        }
        index = {name: i for i, name in enumerate(sizes)}
        self.sizes = list(sizes.values())
        self.slots = [tuple(index[name] for name, _ in job.slots if name in index) for job in jobs]
        #: 누구 뒤에 줄을 섰는지 적을 수집. 없으면 모두 적는다.
        self.watched: int | None = None
        # 묶음이 끝나면 모두 처음 값으로 돌아와 다시 쓴다.
        self.used, self.active = [0] * len(sizes), [False] * len(jobs)

    def play(
        self, fires: Sequence[Fire], lengths: Sequence[int], index: int,
        behind: dict[tuple[int, int], tuple[int, ...]] | None = None,
        cuts: Cuts | None = None,
    ) -> tuple[list[Span], int, int, int]:
        """``fires[index]``부터 한 묶음. (실행, 다음 회차의 자리, 끝난 때, 가장 많이 함께 돈 수).

        ``behind``를 주면 줄을 선 (수집, 회차)마다 그때 자리를 쓰던 수집을 적는다. ``cuts``를 주면
        끊을 수 있는 때를 적는다.
        """
        return self._play(fires, lengths, index, fires[index][0], behind, cuts)

    def replay(
        self, fires: Sequence[Fire], lengths: Sequence[int], index: int, cuts: Cuts, cut: int,
        changed: int,
    ) -> tuple[list[Span], int, int, int]:
        """``cuts``의 ``cut``번째 때부터, 앞의 계산과 다시 같아질 때까지. 끝까지 다르면 끝난 때는
        마지막 회차보다 뒤다. ``changed``는 주기를 바꾼 수집이다."""
        since, running = (
            (cuts.times[cut], cuts.running[cut]) if cut >= 0 else (fires[index][0], ())
        )
        found, index, now, top = self._rejoin(
            fires, lengths, index, since, running, cuts, changed
        )
        return [
            *((-1, since, run >> BITS, run & JOB) for run in running), *found
        ], index, now, top

    def _play(
        self, fires: Sequence[Fire], lengths: Sequence[int], index: int, now: int,
        behind: dict[tuple[int, int], tuple[int, ...]] | None, cuts: Cuts | None,
    ) -> tuple[list[Span], int, int, int]:
        slots, sizes, total, used, active = (
            self.slots, self.sizes, self.total, self.used, self.active
        )
        count = len(fires)
        waiting: list[tuple[int, int, int, int]] = []
        running: list[int] = []
        found: list[Span] = []
        top = busy = 0
        marks = cuts.times if cuts is not None else ()
        most = cuts.limit if cuts is not None else -1
        rooms = cuts.rooms if cuts is not None else None
        since = [0] * (len(sizes) + 1)  # 묶음마다 자리가 다 찬 때.
        after = marks[-1] + _CUT_GAP if marks else now  # 앞의 것과 떨어진 때만 적는다.
        while True:
            ended = (now + 1) << BITS
            again = busy > 0 and running[0] < ended  # 자리가 나면 줄을 처음부터 다시 본다.
            before_now = busy
            while running and running[0] < ended:
                if busy == total and rooms is not None:
                    rooms.taken[-1].add(since[-1], now)
                i = heappop(running) & JOB
                busy -= 1
                active[i] = False
                for slot in slots[i]:
                    if used[slot] == sizes[slot] and rooms is not None:
                        rooms.taken[slot].add(since[slot], now)
                    used[slot] -= 1
            if (
                now >= after and not waiting and before_now < most and busy <= _CUT_RUNNING
                and cuts is not None
            ):
                state, states = tuple(sorted(running)), cuts.running
                cuts.times.append(now)
                # 긴 수집이 도는 동안은 앞의 때와 같다. 같은 것을 여러 벌 두지 않는다.
                states.append(states[-1] if states and states[-1] == state else state)
                after = now + _CUT_GAP
            # 줄이 비어 있으면 온 차례대로 바로 시작해 본다.
            fresh = not waiting
            while index < count and fires[index][0] <= now:
                fire, order, i, number = fires[index]
                index += 1
                if active[i]:
                    continue
                active[i] = True
                if fresh and busy < total:
                    for slot in slots[i]:
                        if used[slot] >= sizes[slot]:
                            break
                    else:
                        for slot in slots[i]:
                            used[slot] += 1
                            if used[slot] == sizes[slot]:
                                since[slot] = now
                        finish = now + lengths[number]
                        heappush(running, finish << BITS | i)
                        busy += 1
                        if busy == total:
                            since[-1] = now
                        found.append((fire, now, finish, i))
                        continue
                insort(waiting, (order, fire, i, number))
                again = True
                if fresh and behind is not None and self.watched in (None, i):
                    behind[i, fire] = self._ahead(running, i)
            if busy > top:
                top = busy
            if waiting and again and not fresh:
                left = []
                for n, item in enumerate(waiting):
                    full = busy >= total
                    if full and behind is None:  # 뒤는 볼 것도 없다.
                        left += waiting[n:]
                        break
                    _, fire, i, number = item
                    for slot in slots[i]:
                        if used[slot] >= sizes[slot]:
                            full = True
                            break
                    if full:
                        left.append(item)
                        if (
                            behind is not None and self.watched in (None, i)
                            and (i, fire) not in behind
                        ):
                            behind[i, fire] = self._ahead(running, i)
                        continue
                    for slot in slots[i]:
                        used[slot] += 1
                        if used[slot] == sizes[slot]:
                            since[slot] = now
                    finish = now + lengths[number]
                    heappush(running, finish << BITS | i)
                    busy += 1
                    if busy == total:
                        since[-1] = now
                    found.append((fire, now, finish, i))
                waiting = left
                if busy > top:
                    top = busy
            if running:
                began, now = now, running[0] >> BITS
                if index < count and fires[index][0] < now:
                    now = fires[index][0]
                if rooms is not None:
                    if busy >= rooms.brim:
                        rooms.crowded.stretch(began, now)
                    if waiting:
                        if busy == total:
                            rooms.held[-1].stretch(began, now)
                        for slot in {slot for item in waiting for slot in slots[item[2]]}:
                            if used[slot] == sizes[slot]:
                                rooms.held[slot].stretch(began, now)
            else:
                return found, index, now, top

    def _rejoin(
        self, fires: Sequence[Fire], lengths: Sequence[int], index: int, now: int,
        before: Sequence[int], cuts: Cuts, changed: int,
    ) -> tuple[list[Span], int, int, int]:
        """`_play`와 같은 규칙으로 ``before``가 돌던 때부터 이어 간다. 아무것도 적지 않고,
        ``cuts``의 한 때와 같아지면 멈춘다. 가장 자주 부르는 곳이라 따로 둔다."""
        slots, sizes, total, used, active = (
            self.slots, self.sizes, self.total, self.used, self.active
        )
        running = list(before)  # 차례대로라 그대로 힙이다.
        for run in running:
            active[run & JOB] = True
            for slot in slots[run & JOB]:
                used[slot] += 1
        waiting: list[tuple[int, int, int, int]] = []
        found: list[Span] = []
        top = busy = len(running)
        marks, states, most, count = cuts.times, cuts.running, cuts.limit, len(fires)
        mark = bisect_right(marks, now)  # 처음 때를 지나서부터 견준다.
        until = marks[mark] if mark < len(marks) else _NEVER
        coming = fires[index][0] if index < count else _NEVER
        while True:
            again, was, ended = False, busy, (now + 1) << BITS
            while busy and running[0] < ended:
                i = heappop(running) & JOB
                active[i], again = False, True
                busy -= 1
                for slot in slots[i]:
                    used[slot] -= 1
            if now >= until:
                while until < now:
                    mark += 1
                    until = marks[mark] if mark < len(marks) else _NEVER
                if (
                    until == now and not waiting and was < most and not active[changed]
                    and busy == len(states[mark]) and states[mark] == tuple(sorted(running))
                ):
                    for run in running:
                        active[run & JOB] = False
                        for slot in slots[run & JOB]:
                            used[slot] -= 1
                    return found, index, now, top
            while coming <= now:
                fire, order, i, number = fires[index]
                index += 1
                coming = fires[index][0] if index < count else _NEVER
                if not active[i]:
                    active[i] = True
                    # 같은 시각의 회차는 이미 우선순위 순이다. 앞에 줄이 없고 따로
                    # 필요한 자리가 없으면 대기열을 만들었다가 곧바로 비울 필요가 없다.
                    if not waiting and busy < total and not slots[i]:
                        busy += 1
                        finish = now + lengths[number]
                        heappush(running, finish << BITS | i)
                        found.append((fire, now, finish, i))
                        if busy > top:
                            top = busy
                    else:
                        again = True
                        insort(waiting, (order, fire, i, number))
            if again and waiting and busy < total:
                # 전체 자리가 차면 뒤의 줄은 그대로다. 앞에서 살펴본 부분만 바꾼다.
                left = []
                for n, item in enumerate(waiting):
                    if busy >= total:
                        waiting[:n] = left
                        break
                    _, fire, i, number = item
                    for slot in slots[i]:
                        if used[slot] >= sizes[slot]:
                            left.append(item)
                            break
                    else:
                        for slot in slots[i]:
                            used[slot] += 1
                        busy += 1
                        finish = now + lengths[number]
                        heappush(running, finish << BITS | i)
                        found.append((fire, now, finish, i))
                else:
                    waiting = left
                if busy > top:
                    top = busy
            if busy:
                now = running[0] >> BITS
                if coming < now:
                    now = coming
            elif index == count:
                return found, index, _NEVER, top
            else:
                now = coming

    def _ahead(self, running: Sequence[int], i: int) -> tuple[int, ...]:
        """``i``가 기다리는 자리를 쓰고 있는 수집. 늦게 끝나는 것이 앞이다."""
        full = {slot for slot in self.slots[i] if self.used[slot] >= self.sizes[slot]}
        return tuple(
            run & JOB for run in sorted(running, key=lambda run: run >> BITS, reverse=True)
            if not full or full & set(self.slots[run & JOB])
        )


_MICRO = timedelta(microseconds=1)


def _micro(value: timedelta) -> int:
    return value // _MICRO


def plan_runs(
    jobs: Iterable[PlannedJob], start: datetime, end: datetime, *,
    total: int | None = None, slow: tuple[str, str] | None = None,
    around: tuple[str, str] | None = None,
) -> list[PlannedRun]:
    """기간과 겹치는 회차. 기간 전에 시작해 아직 도는 것과, 기간의 마지막 회차가 도는 동안 뒤따라
    시작하는 것도 넣는다. 그래서 ``end`` 뒤의 회차도 나온다. 기간의 회차만 볼 때는 거른다.

    ``total``은 한 번에 돌 수 있는 수집의 수다. 같은 수집은 앞 회차가 끝나기 전에 다시 시작하지
    않는다(`coalescing_schedule`과 같다). ``slow`` 수집만 오래 걸릴 때의 시간으로 센다. 모든 수집이
    한꺼번에 오래 걸리는 날은 거의 없어, 모두 그렇게 세면 실제보다 훨씬 많이 겹친다.

    ``around``를 주면 그 수집과 이어지지 않는 회차를 뺀다. 그 수집의 겹침과 줄은 그대로고, 누구
    뒤에 섰는지는 그 수집만 적는다.
    """
    items = sorted(jobs, key=lambda job: job.key)
    lengths = [
        max(1, _micro(timedelta(seconds=max(
            job.long_seconds if job.key == slow and job.long_seconds else job.seconds, 1.0
        ))))
        for job in items
    ]
    margin = max([WARM_UP, *(timedelta(microseconds=length) for length in lengths)])
    epoch = start - margin
    fires = sorted(
        (at, -job.priority, i, i) for i, job in enumerate(items)
        for at in _micros_between(job.cron, epoch, end + margin)
    )
    watched = next((i for i, job in enumerate(items) if job.key == around), None)
    first, close = _micro(margin), _micro(end - epoch)
    queue, behind = RunQueue(items, total), {}
    queue.watched = watched
    index, tail, runs = 0, [], []
    # 기간이 끝난 뒤에 시작하는 묶음은 결과에 들지 않는다.
    while index < len(fires) and fires[index][0] < close:
        tail, index, _, _ = queue.play(fires, lengths, index, behind)
        if around is None or any(run[3] == watched and run[2] > first for run in tail):
            runs += [run for run in tail if run[2] > first]
    last = max((run[2] for run in tail if run[0] < close and run[2] > first), default=close)
    return [
        PlannedRun(
            items[i], epoch + timedelta(microseconds=fire), epoch + timedelta(microseconds=began),
            epoch + timedelta(microseconds=finish),
            tuple(items[other].key for other in behind.get((i, fire), ())),
        )
        for fire, began, finish, i in sorted(runs, key=lambda run: (run[0], run[3]))
        if began < last
    ]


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


def _began(run: PlannedRun) -> datetime:
    return run.start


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
    # 겹친 수집을 찾을 때 그 순간에 돌 수 있는 회차만 본다.
    ordered = sorted(runs, key=_began)
    longest = max(run.end - run.start for run in runs)
    reserves = [spare(run.start, run.end) for run in mine]

    def possible(run: PlannedRun, reserve: int | None) -> bool:
        """겹치는 회차를 다 더해도 기준에 못 미치고 메모리도 넉넉하면 더 볼 것이 없다."""
        need = run.job.memory_bytes
        if reserve is not None and need is not None and need > reserve:
            return True
        return limit is not None and limit <= sum(
            other.end > run.start for other in ordered[
                bisect_left(ordered, run.start - longest, key=_began)
                : bisect_left(ordered, run.end, key=_began)
            ]
        )

    asked = [pair for pair in zip(mine, reserves, strict=True) if possible(*pair)]
    if not asked:
        return []
    periods = busy_periods(
        runs, min(run.start for run in runs), max(run.end for run in runs), limit=limit
    )
    found = []
    for run, reserve in asked:
        first = bisect_right(periods, run.start, key=lambda period: period[1])
        last = bisect_left(periods, run.end, key=lambda period: period[0])
        left, _, together = max(periods[first:last], key=lambda period: period[2])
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
                other.job.key for other in ordered[
                    bisect_left(ordered, moment - longest, key=_began)
                    : bisect_right(ordered, moment, key=_began)
                ] if moment < other.end and other is not run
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
