# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집이 얼마나 자주 많이 겹치는지 지난 실행 기록으로 어림한다(표준 라이브러리만).

걸리는 시간은 날마다 다르다. 회차마다 그 수집의 최근 기록 가운데 하나를 골라 같은 기간을 여러 번
계산하고, 도는 날 가운데 기준에 닿은 날의 비율을 말로 바꾼다. 줄을 서는 규칙과 겹침의 뜻은
`schedule_overlap`과 같다. 고르는 값은 수집의 이름과 몇 번째 계산인지로 정해지므로, 같은 기록과
같은 주기는 언제나 같은 답을 낸다. 근거는 `docs/architecture/overlap-forecast.md`에 있다.
"""

from __future__ import annotations

import heapq
import random
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean, median

from .schedule_overlap import (
    LONG_WAIT,
    SHORTEST_CROWD,
    WARM_UP,
    PlannedJob,
    PlannedRun,
    fires_between,
)

__all__ = [
    "NEEDED_RUNS",
    "REPEATS",
    "Forecast",
    "ForecastStopped",
    "forecast",
    "how_often",
    "is_brief",
    "replay",
]

type Key = tuple[str, str]

REPEATS = 40
"""같은 기간을 계산하는 횟수."""
NEEDED_RUNS = 10
"""이보다 기록이 적은 수집에는 빈도를 말하지 않는다."""

_EVERY_DAY = ((0.65, "거의 매일"), (0.42, "이틀에 한 번쯤"), (0.24, "사흘에 한 번쯤"),
              (0.10, "일주일에 한 번쯤"))
_SOME_DAYS = ((0.65, "거의 돌 때마다"), (0.42, "두 번에 한 번쯤"), (0.24, "서너 번에 한 번쯤"),
              (0.10, "열 번에 한두 번쯤"))
_BUSY_DAYS = ((0.65, "거의 도는 날마다"), (0.42, "도는 날 이틀에 하루쯤"),
              (0.24, "도는 날 사흘에 하루쯤"), (0.10, "도는 날 열흘에 하루 이틀쯤"))
_RARE = 0.10


class ForecastStopped(Exception):  # noqa: N818 - 오류가 아니라 그만두라는 뜻이다.
    """답이 필요 없어져 계산을 그만뒀다."""


def how_often(share: float, *, every_day: bool, once: bool = True) -> str | None:
    """도는 날 가운데 비율을 말로 바꾼다. 드물면 ``None``이다.

    비율은 날을 센 것이다. 날마다 돌지 않으면서 도는 날에는 여러 번 도는 수집(``once``가 거짓)을
    "돌 때마다"라고 하면 회차마다 겹친다는 뜻이 되므로 날로 말한다.
    """
    steps = _EVERY_DAY if every_day else _SOME_DAYS if once else _BUSY_DAYS
    return next((text for least, text in steps if share >= least), None)


@dataclass(frozen=True, slots=True)
class Forecast:
    """한 수집의 예상."""

    fires: tuple[datetime, ...]
    """기간 안의 회차."""
    crowded: Mapping[datetime, float]
    """회차마다 많이 겹친 비율. 한 번도 겹치지 않은 회차는 없다."""
    share: float
    """도는 날 가운데 많이 겹친 날의 비율."""
    late: float
    """도는 날 가운데 `LONG_WAIT`보다 늦게 시작한 날의 비율."""
    every_day: bool
    once: bool
    """도는 날마다 한 번만 도는지."""
    together: int
    """많이 겹칠 때 함께 도는 수. 자신도 센다."""
    others: tuple[Key, ...]
    """그때 함께 도는 수집. 자주 만나는 것이 앞이다."""
    seen: Mapping[datetime, int]
    """많이 겹친 회차마다 그런 계산의 번호. `replay`로 그날을 다시 만든다."""

    @property
    def text(self) -> str | None:
        return self.say(self.share)

    def say(self, share: float) -> str | None:
        return how_often(share, every_day=self.every_day, once=self.once)

    def crowded_fires(self) -> list[datetime]:
        """사람에게 알릴 회차. 어떤 날에만 겹치는 시각은 그날만, 아니면 그 시각의 모든 날이다."""
        if self.share < _RARE:
            return []
        times: dict[tuple[int, int], list[datetime]] = defaultdict(list)
        for fire in self.fires:
            times[fire.hour, fire.minute].append(fire)
        rates = {
            time: [self.crowded.get(fire, 0.0) for fire in fires] for time, fires in times.items()
        }
        found = []
        for time, fires in times.items():
            mine = rates[time]
            if max(mine) >= 0.42 and median(mine) < _RARE:
                found += [fire for fire, rate in zip(fires, mine, strict=True) if rate >= 0.24]
            elif fmean(mine) >= _RARE:
                found += fires
        # 하루에 여러 번 도는 수집은 회차마다는 드물어도 하루로 보면 드물지 않을 수 있다.
        return sorted(found or times[max(times, key=lambda time: fmean(rates[time]))])


@dataclass(slots=True)
class _Table:
    """회차 목록. 걸린 시간만 다른 계산을 되풀이하므로 한 번만 만든다."""

    jobs: list[PlannedJob]
    epoch: datetime
    fires: list[tuple[int, int, int]]
    """(시각, 순서, 수집 번호)."""
    slots: list[tuple[int, ...]]
    sizes: list[int]
    total: int
    samples: list[tuple[int, ...]]
    """수집마다 회차가 쓸 걸린 시간."""


def is_brief(job: PlannedJob) -> bool:
    """몇 초 만에 끝나는 점검. 1분 넘게 겹칠 수 없어 계산에서 뺀다."""
    return bool(job.samples) and max(job.samples) < SHORTEST_CROWD.total_seconds()


def _table(
    jobs: Iterable[PlannedJob], start: datetime, end: datetime, total: int | None
) -> _Table:
    # 순서가 같은 회차는 이름으로 가른다. plan_runs와 같게 하려고 먼저 이름으로 늘어놓는다.
    items = sorted((job for job in jobs if not is_brief(job)), key=lambda job: job.key)
    names = {name: size for job in items for name, size in job.slots}
    index = {name: i for i, name in enumerate(names)}
    samples = [
        tuple(max(1, round(value)) for value in job.samples or (job.seconds,)) for job in items
    ]
    margin = max([WARM_UP, *(timedelta(seconds=max(values)) for values in samples)])
    epoch = start - margin
    fires = sorted(
        (int((fire - epoch).total_seconds()), -job.priority, i)
        for i, job in enumerate(items)
        for fire in fires_between(job.cron, epoch, end + margin)
    )
    return _Table(
        items, epoch, fires, [tuple(index[name] for name, _ in job.slots) for job in items],
        list(names.values()), len(items) if total is None else total, samples,
    )


def _lengths(table: _Table, repeat: int) -> list[int]:
    """회차마다 걸린 시간. 수집마다 따로 뽑아, 한 수집의 주기를 바꿔도 나머지는 같은 값을 쓴다."""
    draws = [
        random.Random(f"{job.app}|{job.name}|{repeat}").random  # noqa: S311 - 비밀이 아니다.
        for job in table.jobs
    ]
    return [
        table.samples[i][int(draws[i]() * len(table.samples[i]))] for _, _, i in table.fires
    ]


def _run(table: _Table, lengths: Sequence[int]) -> list[tuple[int, int, int, int]]:
    """`plan_runs`의 대기열을 정수로 돈다. (회차, 시작, 끝, 수집 번호)를 돌려준다."""
    fires, slots, sizes, total = table.fires, table.slots, table.sizes, table.total
    used, active = [0] * len(sizes), [False] * len(table.jobs)
    waiting: list[tuple[int, int, int, int]] = []
    running: list[tuple[int, int]] = []
    found = []
    index, count = 0, len(fires)
    while index < count or running:
        if index < count and (not running or fires[index][0] < running[0][0]):
            now = fires[index][0]
        else:
            now = running[0][0]
        while running and running[0][0] <= now:
            _, i = heapq.heappop(running)
            active[i] = False
            for slot in slots[i]:
                used[slot] -= 1
        while index < count and fires[index][0] <= now:
            fire, order, i = fires[index]
            if not active[i]:
                active[i] = True
                waiting.append((order, fire, i, index))
            index += 1
        if not waiting:
            continue
        if len(waiting) > 1:
            waiting.sort()
        left = []
        for item in waiting:
            _, fire, i, number = item
            full = len(running) >= total
            for slot in slots[i]:
                if used[slot] >= sizes[slot]:
                    full = True
            if full:
                left.append(item)
                continue
            for slot in slots[i]:
                used[slot] += 1
            finish = now + lengths[number]
            heapq.heappush(running, (finish, i))
            found.append((fire, now, finish, i))
        waiting = left
    return found


def _crowds(
    runs: Sequence[tuple[int, int, int, int]], limit: int
) -> tuple[list[int], list[list[int]]]:
    """기준에 1분 넘게 닿은 구간의 끝과 (시작, 끝, 가장 많을 때의 수)."""
    changes = [(start, 1) for _, start, _, _ in runs] + [(end, -1) for _, _, end, _ in runs]
    changes.sort()  # 같은 때면 끝나는 것이 먼저다.
    found: list[list[int]] = []
    count = 0
    since: int | None = None
    peak = 0
    for at, change in changes:
        count += change
        if since is None:
            if count >= limit:
                since, peak = at, count
                if found and found[-1][1] == at:  # 끝나자마자 이어받았다.
                    since, peak = found[-1][0], max(peak, found.pop()[2])
        elif count < limit:
            found.append([since, at, peak])
            since = None
        elif count > peak:
            peak = count
    least = SHORTEST_CROWD.total_seconds()
    found = [part for part in found if part[1] - part[0] >= least]
    return [part[1] for part in found], found


def forecast(
    jobs: Iterable[PlannedJob], start: datetime, days: int, *,
    total: int | None, limit: int, keys: Collection[Key] | None = None, repeats: int = REPEATS,
    stop: Callable[[], bool] | None = None,
) -> dict[Key, Forecast]:
    """``start``부터 ``days``일 동안의 예상. ``keys``가 없으면 모든 수집이다.

    기간에 돌지 않거나 몇 초 만에 끝나는 수집은 결과에 없다. 기록(``samples``)이 없는 수집은 늘
    ``seconds``가 걸린다고 본다. ``stop``이 참이 되면 `ForecastStopped`를 내고 그만둔다.
    """
    if limit < 2:
        raise ValueError("겹침 기준은 2 이상이어야 합니다.")
    end = start + timedelta(days=days)
    table = _table(jobs, start, end, total)
    first = int((start - table.epoch).total_seconds())
    last = first + days * 86400
    wanted = [keys is None or job.key in keys for job in table.jobs]
    mine: dict[int, list[int]] = defaultdict(list)
    for fire, _, i in table.fires:
        if wanted[i] and first <= fire < last:
            mine[i].append(fire)
    hits: dict[int, Counter[int]] = defaultdict(Counter)
    seen: dict[int, dict[int, int]] = defaultdict(dict)
    peaks: dict[int, Counter[int]] = defaultdict(Counter)
    met: dict[int, Counter[int]] = defaultdict(Counter)
    crowded_days: Counter[int] = Counter()
    late_days: Counter[int] = Counter()
    long_wait = LONG_WAIT.total_seconds()
    for repeat in range(repeats):
        if stop is not None and stop():
            raise ForecastStopped
        runs = _run(table, _lengths(table, repeat))
        ends, crowds = _crowds(runs, limit)
        members: list[list[tuple[int, int, int, int]]] = [[] for _ in crowds]
        late: set[tuple[int, int]] = set()
        for run in runs:
            fire, began, finish, i = run
            if began - fire >= long_wait and wanted[i] and first <= fire < last:
                late.add((i, (fire - first) // 86400))
            at = bisect_right(ends, began)
            while at < len(crowds) and crowds[at][0] < finish:
                members[at].append(run)
                at += 1
        crowded: set[tuple[int, int]] = set()
        for (_, _, peak), part in zip(crowds, members, strict=True):
            for fire, began, finish, i in part:
                if not wanted[i] or not first <= fire < last or (i, fire) in crowded:
                    continue
                crowded.add((i, fire))
                hits[i][fire] += 1
                seen[i].setdefault(fire, repeat)
                peaks[i][peak] += 1
                met[i].update(
                    {other for _, a, b, other in part if other != i and a < finish and b > began}
                )
        crowded_days.update(i for i, _ in {(i, (fire - first) // 86400) for i, fire in crowded})
        late_days.update(i for i, _ in late)

    def at_time(fire: int) -> datetime:
        return table.epoch + timedelta(seconds=fire)

    def daily(job: PlannedJob) -> bool:
        """며칠 이어 도는 달마다의 수집을 짧은 기간만 보고 날마다 돈다고 하지 않는다."""
        week = fires_between(job.cron, start, start + timedelta(days=max(7, days)))
        return len({fire.date() for fire in week}) == max(7, days)

    found = {}
    for i, fires in mine.items():
        ran = len({(fire - first) // 86400 for fire in fires})
        together = peaks[i].most_common(1)[0][0] if peaks[i] else 0
        others = sorted(met[i], key=lambda other: (-met[i][other], other))
        found[table.jobs[i].key] = Forecast(
            fires=tuple(at_time(fire) for fire in fires),
            crowded={at_time(fire): n / repeats for fire, n in sorted(hits[i].items())},
            share=crowded_days[i] / (ran * repeats), late=late_days[i] / (ran * repeats),
            every_day=days > 1 and ran == days and daily(table.jobs[i]),
            once=ran == len(fires), together=together,
            others=tuple(table.jobs[other].key for other in others[: max(0, together - 1)]),
            seen={at_time(fire): repeat for fire, repeat in seen[i].items()},
        )
    return found


def replay(
    jobs: Iterable[PlannedJob], start: datetime, days: int, repeat: int, *, total: int | None
) -> list[PlannedRun]:
    """`forecast`의 ``repeat``번째 계산을 다시 만든다. 많이 겹치는 날의 예를 그릴 때 쓴다."""
    table = _table(jobs, start, start + timedelta(days=days), total)

    def at_time(value: int) -> datetime:
        return table.epoch + timedelta(seconds=value)

    return [
        PlannedRun(table.jobs[i], at_time(fire), at_time(began), at_time(finish))
        for fire, began, finish, i in _run(table, _lengths(table, repeat))
    ]
