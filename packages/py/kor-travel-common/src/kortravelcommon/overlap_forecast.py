# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집이 얼마나 자주 많이 겹치는지 지난 실행 기록으로 어림한다(표준 라이브러리만).

걸리는 시간은 날마다 다르다. 회차마다 그 수집의 최근 기록 가운데 하나를 골라 같은 기간을 여러 번
계산하고, 도는 날 가운데 기준에 닿은 날의 비율을 말로 바꾼다. 줄을 서는 규칙과 겹침의 뜻은
`schedule_overlap`과 같다. 고르는 값은 수집의 이름과 몇 번째 계산인지로 정해지므로, 같은 기록과
같은 주기는 언제나 같은 답을 낸다. 근거는 `docs/architecture/overlap-forecast.md`에 있다.
"""

from __future__ import annotations

import random
from array import array
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from heapq import heapreplace
from operator import itemgetter
from statistics import fmean, median

from .schedule_overlap import (
    BITS,
    JOB,
    LONG_WAIT,
    SHORTEST_CROWD,
    WARM_UP,
    Cuts,
    Fire,
    Periods,
    PlannedJob,
    PlannedRun,
    Rooms,
    RunQueue,
    Span,
    fires_between,
)

__all__ = [
    "NEEDED_RUNS",
    "REPEATS",
    "Forecast",
    "ForecastStopped",
    "World",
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


def is_brief(job: PlannedJob) -> bool:
    """몇 초 만에 끝나는 점검. 1분 넘게 겹칠 수 없어 계산에서 뺀다."""
    return bool(job.samples) and max(job.samples) < SHORTEST_CROWD.total_seconds()


class _Table:
    """회차 목록. 걸린 시간만 다른 계산을 되풀이하므로 한 번만 만든다."""

    __slots__ = (
        "end", "epoch", "fires", "first", "jobs", "last", "margin", "mine", "offsets", "samples",
        "start", "times", "total",
    )

    def __init__(
        self, jobs: Iterable[PlannedJob], start: datetime, days: int, total: int | None,
        off: Iterable[PlannedJob] = (),
    ) -> None:
        # 순서가 같은 회차는 이름으로 가른다. plan_runs와 같게 하려고 먼저 이름으로 늘어놓는다.
        listed = [(job, True) for job in jobs if not is_brief(job)]
        listed += [(job, False) for job in off if not is_brief(job)]
        listed.sort(key=lambda item: item[0].key)
        self.jobs = [job for job, _ in listed]
        self.samples = [_seconds(job) for job in self.jobs]
        self.start, self.end = start, start + timedelta(days=days)
        longest = [timedelta(seconds=max(values)) for values in self.samples]
        margin = max([WARM_UP, *longest])
        self.epoch, self.margin = start - margin, int(margin.total_seconds())
        self.first = self.margin
        self.last = self.first + days * 86400
        #: 수집마다 회차의 시각.
        self.mine = [self.moments(job.cron) if on else [] for job, on in listed]
        self.offsets, self.fires = [], []
        size = 0
        for i, moments in enumerate(self.mine):
            self.offsets.append(size)
            order = -self.jobs[i].priority
            self.fires += [(at, order, i, size + n) for n, at in enumerate(moments)]
            size += len(moments)
        self.fires.sort()
        self.times = [fire[0] for fire in self.fires]
        self.total = total

    def queue(self) -> RunQueue:
        """새 대기열. 계산하는 동안 고쳐 쓰므로 여러 스레드가 함께 쓰지 않게 계산마다 만든다."""
        return RunQueue(self.jobs, self.total)

    def moments(self, cron: str) -> list[int]:
        until = self.end + timedelta(seconds=self.margin)
        return [
            int((fire - self.epoch).total_seconds())
            for fire in fires_between(cron, self.epoch, until)
        ]

    def trials(self, repeats: int) -> int:
        """회차가 있는 모든 수집의 시간이 고정이면 매번 같은 대기열이 된다."""
        if repeats > 1 and all(
            not times or len(values) == 1
            for times, values in zip(self.mine, self.samples, strict=True)
        ):
            return 1
        return repeats

    def lengths(self, repeat: int) -> list[int]:
        """회차마다 걸린 시간. 수집마다 따로 뽑아, 한 수집을 바꿔도 나머지는 같은 값을 쓴다."""
        found: list[int] = []
        for job, samples, moments in zip(self.jobs, self.samples, self.mine, strict=True):
            found += _draw(job, samples, len(moments), repeat)
        return found

    def at(self, second: int) -> datetime:
        return self.epoch + timedelta(seconds=second)


def _seconds(job: PlannedJob) -> tuple[int, ...]:
    values = tuple(max(1, round(value)) for value in job.samples or (job.seconds,))
    # 같은 초만 있으면 추출 결과가 항상 같다. 서로 다른 값이 있으면 빈도와 순서를 지킨다.
    return values[:1] if min(values) == max(values) else values


def _draw(job: PlannedJob, samples: Sequence[int], count: int, repeat: int) -> list[int]:
    if len(samples) == 1:
        return [samples[0]] * count
    seed = f"{job.app}|{job.name}|{repeat}"
    return random.Random(seed).choices(samples, k=count)  # noqa: S311 - 비밀이 아니다.


def _crowds(runs: Sequence[Span], limit: int) -> list[tuple[int, int, int]]:
    """시작 순서의 실행에서 기준에 1분 이상 닿은 구간의 (시작, 끝, 가장 많을 때의 수)."""
    # 시작 순서로 i번째(0부터)가 들어오면, 끝난 수가 i-limit+1 이하인 동안 기준을
    # 채운다. 끝나는 순서는 시작 순서와 다를 수 있다. 맞닿은 구간은 길이를 재기 전에 잇는다.
    ends = sorted(map(itemgetter(2), runs))
    found: list[tuple[int, int, int]] = []
    least = SHORTEST_CROWD.total_seconds()
    since = until = peak = ended = 0
    for i, (_, start, _, _) in enumerate(runs):
        if i < limit - 1:
            continue
        end = ends[i - limit + 1]
        if end <= start:
            continue
        while ends[ended] <= start:
            ended += 1
        count = i + 1 - ended
        if not peak or start > until:
            if until - since >= least:
                found.append((since, until, peak))
            since, peak = start, count
        elif count > peak:
            peak = count
        until = end
    if until - since >= least:
        found.append((since, until, peak))
    return found


class _Tally:
    """되풀이한 계산에서 센 것."""

    __slots__ = ("crowded_days", "hits", "late_days", "limit", "met", "peaks", "seen", "table",
                 "wanted")

    def __init__(self, table: _Table, limit: int, wanted: Sequence[bool]) -> None:
        self.table, self.limit, self.wanted = table, limit, wanted
        self.hits: dict[int, Counter[int]] = defaultdict(Counter)
        self.seen: dict[int, dict[int, int]] = defaultdict(dict)
        self.peaks: dict[int, Counter[int]] = defaultdict(Counter)
        self.met: dict[int, Counter[int]] = defaultdict(Counter)
        self.crowded_days: Counter[int] = Counter()
        self.late_days: Counter[int] = Counter()

    def crowd(self, runs: Sequence[Span], repeat: int, days: set[tuple[int, int]]) -> None:
        """한 묶음에서 많이 겹친 회차. ``days``에는 (수집, 며칠째)를 모은다."""
        wanted, first, last = self.wanted, self.table.first, self.table.last
        crowded: set[tuple[int, int]] = set()
        # RunQueue.play가 시작 순서로 준다. 다음 구간까지 이어진 실행만 남긴다.
        cursor = 0
        part: list[Span] = []
        for since, until, peak in _crowds(runs, self.limit):
            part = [run for run in part if run[2] > since]
            while cursor < len(runs) and runs[cursor][1] < until:
                run = runs[cursor]
                if run[2] > since:
                    part.append(run)
                cursor += 1
            for fire, began, finish, i in part:
                if not wanted[i] or not first <= fire < last or (i, fire) in crowded:
                    continue
                crowded.add((i, fire))
                self.hits[i][fire] += 1
                self.seen[i].setdefault(fire, repeat)
                self.peaks[i][peak] += 1
                self.met[i].update(
                    {other for _, a, b, other in part if other != i and a < finish and b > began}
                )
        days.update((i, (fire - first) // 86400) for i, fire in crowded)

    def crowd_of(
        self, mine: int, runs: Sequence[Span], repeat: int, days: set[tuple[int, int]]
    ) -> None:
        """`crowd`와 같지만 한 수집만 센다."""
        own = [run for run in runs if run[3] == mine]
        # 도는 동안 만나는 실행을 다 더해도 기준에 못 미치면 볼 것이 없다.
        if not any(
            sum([start < finish and end > began for _, start, end, _ in runs]) >= self.limit
            for _, began, finish, _ in own
        ):
            return
        # 긴 대기열에서는 바꾼 수집의 회차마다 한 주 전체를 다시 훑지 않는다.
        # 겹친 구간과 그 안의 내 실행을 시작 순서대로 보면서 이미 끝난 실행을 뺀다.
        ordered = sorted(runs, key=itemgetter(1))
        own.sort(key=itemgetter(1))
        cursor = 0
        active: list[Span] = []
        first, last = self.table.first, self.table.last
        crowded: set[int] = set()
        for since, until, peak in _crowds(ordered, self.limit):
            for fire, began, finish, _ in own:
                if (
                    began >= until or finish <= since or not first <= fire < last
                    or fire in crowded
                ):
                    continue
                crowded.add(fire)
                self.hits[mine][fire] += 1
                self.seen[mine].setdefault(fire, repeat)
                self.peaks[mine][peak] += 1
                left, right = max(since, began), min(until, finish)
                while cursor < len(ordered) and ordered[cursor][1] < right:
                    active.append(ordered[cursor])
                    cursor += 1
                active = [run for run in active if run[2] > left]
                others = {i for _, start, _, i in active if start < right and i != mine}
                self.met[mine].update(others)
                days.add((mine, (fire - first) // 86400))

    def close(self, crowded: set[tuple[int, int]], late: Iterable[tuple[int, int]]) -> None:
        """한 번의 계산이 끝났다."""
        self.crowded_days.update(i for i, _ in crowded)
        self.late_days.update(i for i, _ in late)

    def forecast(self, job: PlannedJob, i: int, moments: Iterable[int], repeats: int) -> (
        Forecast | None
    ):
        table = self.table
        fires = [fire for fire in moments if table.first <= fire < table.last]
        if not fires:
            return None
        days = (table.last - table.first) // 86400
        ran = len({(fire - table.first) // 86400 for fire in fires})
        together = self.peaks[i].most_common(1)[0][0] if self.peaks[i] else 0
        met = self.met[i]
        others = sorted(met, key=lambda other: (-met[other], other))
        return Forecast(
            fires=tuple(table.at(fire) for fire in fires),
            crowded={table.at(fire): n / repeats for fire, n in sorted(self.hits[i].items())},
            share=self.crowded_days[i] / (ran * repeats),
            late=self.late_days[i] / (ran * repeats),
            every_day=days > 1 and ran == days and _daily(job, table.start, days),
            once=ran == len(fires), together=together,
            others=tuple(table.jobs[other].key for other in others[: max(0, together - 1)]),
            seen={table.at(fire): repeat for fire, repeat in self.seen[i].items()},
        )


def _daily(job: PlannedJob, start: datetime, days: int) -> bool:
    """며칠 이어 도는 달마다의 수집을 짧은 기간만 보고 날마다 돈다고 하지 않는다."""
    week = fires_between(job.cron, start, start + timedelta(days=max(7, days)))
    return len({fire.date() for fire in week}) == max(7, days)


_LATE = int(LONG_WAIT.total_seconds())
_END = 1 << 62
_REJOIN_STRIDE = 8
"""선착순 재계산에서 원래 대기열과 다시 비교할 간격. 단위는 끊을 수 있는 시점의 수다."""
_INSIDE: tuple[int, int, list[Span]] = (-1, -1, [])
"""앞의 회차 때문에 달라지는 동안에 든 회차."""


@dataclass(slots=True)
class _Played:
    """한 번의 계산에서 다시 쓸 것."""

    lengths: list[int]
    cuts: Cuts
    late: list[tuple[int, int]]
    """`LONG_WAIT`보다 늦게 시작한 (회차, 수집)."""
    began: array[int]
    """모든 실행의 시작. 차례대로다."""
    ended: array[int]
    job: array[int]

    def runs_of(self, mine: int) -> Periods:
        found, at = Periods(), -1
        with suppress(ValueError):  # 더 없다.
            while True:
                at = self.job.index(mine, at + 1)
                found.add(self.began[at], self.ended[at])
        return found


@dataclass(slots=True)
class _Gone:
    """한 번의 계산에서 수집 하나를 뺄 때의 답. 새 주기와 상관없어 한 번만 센다."""

    own: Periods
    """그 수집이 돌던 동안."""
    moved: dict[int, tuple[int, int, list[Span]]]
    """빠지면 남이 달라지는 회차마다 달라지는 (시작, 끝)과 그동안 늦게 시작한 실행. 앞의 회차 때문에
    달라지는 동안에 든 회차는 끝이 -1이다."""


def _replay_fifo(
    fires: Sequence[Fire], lengths: Sequence[int], index: int, cuts: Cuts, cut: int,
    when: int, mine: int, table: _Table, days: set[tuple[int, int]],
) -> tuple[int, dict[int, set[int]]]:
    """우선순위가 같고 전체 자리만 기다리면 먼저 온 순서대로 가장 빨리 날 자리를 예약한다.

    시작 전에 같은 수집의 다음 회차가 와도 건너뛰므로, 수집마다 예약한 끝만 있으면 된다.
    자리 수와 겹침 기준이 같아서 자리가 다 찬 동안을 여기서 바로 알 수 있다.
    """
    marks, states, limit = cuts.times, cuts.running, cuts.limit
    since = marks[cut] if cut >= 0 else -1
    first, last = table.first, table.last
    ends = [-1] * len(table.jobs)
    running = states[cut] if cut >= 0 else ()
    free = [-1] * (limit - len(running))
    for run in running:  # 끝나는 순서로 적혀 있어 그대로 최소 힙이다.
        i, end = run & JOB, run >> BITS
        ends[i] = end
        free.append(end)
    began = since
    mark = bisect_right(marks, when)
    check = marks[mark] if mark < len(marks) else _END
    # 회차마다 처음 만난 1분 이상 겹침만 센다. 아직 이어질 수 있는 구간은 따로 둔다.
    hits: dict[int, set[int]] = {}
    pending: dict[int, set[int]] = {}
    own = -1
    least = SHORTEST_CROWD.total_seconds()
    left = right = filling = -1
    done = _END
    size = len(fires)
    while index < size:
        fire, _, i, number = fires[index]
        # 앞의 예약이 모두 시작했고 한 자리라도 비었다. 그때 도는 수집과 종료 시각이 모두
        # 원래와 같아진 뒤에만 나머지를 재사용한다. 같은 시각의 도착은 한꺼번에 처리한다.
        if fire >= check and free[0] < fire and began < fire:
            mark = bisect_right(marks, fire, mark) - 1
            at = marks[mark]
            if began < at and free[0] < at and ends[mine] <= at:
                state = states[mark]
                for run in state:
                    if ends[run & JOB] != run >> BITS:
                        break
                else:
                    if len(state) == sum(end > at for end in free):
                        done = at
                        break
            # 모든 시각마다 비교하는 대신 몇 회차 더 계산해도 결과는 같다.
            mark += _REJOIN_STRIDE
            check = marks[mark] if mark < len(marks) else _END
        index += 1
        if ends[i] > fire:
            continue
        began = free[0] if free[0] > fire else fire
        end = began + lengths[number]
        ends[i] = end
        heapreplace(free, end)
        if began - fire >= _LATE and first <= fire < last:
            days.add((i, (fire - first) // 86400))
        if i == mine:
            own = fire
        if free[0] <= began:
            filling = began
            continue
        if began > right:  # 맞닿은 구간은 길이를 재기 전에 잇는다.
            if pending:
                if right - left >= least:
                    hits.update(pending)
                pending.clear()
            left = began
        right = free[0]
        if ends[mine] > began and first <= own < last and own not in hits:
            # 시작 순서로 보므로 처음에는 현재 실행 전부, 그 뒤에는 새로 들어온 실행만 더한다.
            if own not in pending or filling == began:  # 동시에 여러 자리가 바뀔 수도 있다.
                pending.setdefault(own, set()).update(
                    k for k, until in enumerate(ends) if until > began and k != mine
                )
            else:
                pending[own].add(i)
    if right - left >= least:
        hits.update(pending)
    return done, hits


class World:
    """한 서버의 7일을 여러 번 계산해 둔 것. 수집 하나의 주기만 바꾼 답을 `change`로 빨리 얻는다.

    주기를 바꾸면 그 수집이 돌던 때와 새로 도는 때부터 달라지다가, 도는 수집이 다시 같아지면 그
    뒤는 같다. 그래서 달라지는 동안만 다시 계산한다. 걸린 시간도 같은 값을 쓰므로 처음부터 다시
    계산한 답과 같다. 전체 자리만 선착순으로 기다리는 혼잡한 서버는 편집 중인 수집을 뺀 회차 목록
    하나를 재사용한다. 나머지는 수집마다 뺀 답을 보관하며 자리가 넉넉하면 건너뛴다. 어느 쪽도
    보관한 답을 고쳐 쓰지 않으므로 여러 스레드가 함께 물어도 된다.
    ``off``는 꺼져 있지만 나중에 물을 수 있는 수집이다. ``keys``를 주면 ``found``에 그 수집만 둔다.
    늦게 시작하는 날의 비율(``late``)은 늘 모든 수집의 것이다.
    """

    def __init__(
        self, jobs: Iterable[PlannedJob], start: datetime, days: int, *,
        total: int | None, limit: int, off: Iterable[PlannedJob] = (), repeats: int = REPEATS,
        keys: Collection[Key] | None = None, stop: Callable[[], bool] | None = None,
    ) -> None:
        if limit < 2:
            raise ValueError("겹침 기준은 2 이상이어야 합니다.")
        self.start, self.days, self.limit, self.repeats = start, days, limit, repeats
        self._table = table = _Table(jobs, start, days, total, off)
        wanted = [keys is None or job.key in keys for job in table.jobs]
        some, tally = any(wanted), _Tally(table, limit, wanted)
        self._played: list[_Played] = []
        self._gone: dict[int, list[_Gone]] = {}
        queue = table.queue()
        fires, play, first, last = table.fires, queue.play, table.first, table.last
        trials = table.trials(repeats)
        for repeat in range(trials):
            if stop is not None and stop():
                raise ForecastStopped
            lengths, cuts = table.lengths(repeat), Cuts(limit, Rooms(queue, limit))
            late: list[tuple[int, int]] = []
            began, ended, ran = array("q"), array("q"), array("H")
            crowded: set[tuple[int, int]] = set()
            index = 0
            while index < len(fires):
                runs, index, _, top = play(fires, lengths, index, None, cuts)
                for _, at, until, i in runs:
                    began.append(at)
                    ended.append(until)
                    ran.append(i)
                if len(runs) > 1:  # 혼자 돌면 줄도 없다.
                    late += _late(runs, first, last)
                if some and top >= limit:
                    tally.crowd(runs, repeat, crowded)
            late.sort()
            self._played.append(_Played(lengths, cuts, late, began, ended, ran))
            tally.close(crowded, {(i, (fire - first) // 86400) for fire, i in late})
        # 대기열이 긴 서버에서만 선착순 계산을 쓴다. 자리가 넉넉하면 _begin으로 건너뛴다.
        self._fifo = (
            total == limit <= len(table.jobs)
            and all(
                not item.slots and item.priority == table.jobs[0].priority for item in table.jobs
            )
            and any(played.late for played in self._played)
        )
        self._others: tuple[int, list[Fire]] | None = None
        self._late_days = tally.late_days
        self._ran = [
            len({(fire - first) // 86400 for fire in moments if first <= fire < last})
            for moments in table.mine
        ]
        self.late = self._late({}, trials)
        self.found: dict[Key, Forecast] = {}
        for i, job in enumerate(table.jobs):
            if wanted[i] and (seen := tally.forecast(job, i, table.mine[i], trials)) is not None:
                self.found[job.key] = seen

    def knows(self, job: PlannedJob) -> bool:
        """`change`로 물을 수 있는 수집인지."""
        return is_brief(job) or any(item.key == job.key for item in self._table.jobs)

    def say(self, key: Key, share: float) -> str | None:
        """그 수집이 도는 날 가운데 비율을 말로 바꾼다."""
        table = self._table
        i = next(i for i, job in enumerate(table.jobs) if job.key == key)
        fires = _Tally(table, self.limit, ()).forecast(table.jobs[i], i, table.mine[i], 1)
        return fires.say(share) if fires is not None else None

    def change(
        self, job: PlannedJob, *, stop: Callable[[], bool] | None = None
    ) -> tuple[Forecast | None, dict[Key, float]]:
        """``job``을 그 주기로 돌릴 때 그 수집의 예상과, 다른 수집마다 늦게 시작하는 날의 비율.

        같은 이름의 수집을 바꾼 것으로 본다. 이 계산에 없는 이름이면 ``KeyError``다.
        """
        table, limit = self._table, self.limit
        if is_brief(job) and all(item.key != job.key for item in table.jobs):
            return None, self._late({}, len(self._played))
        mine, first, last = self._at(job), table.first, table.last
        moments = [] if is_brief(job) else table.moments(job.cron)
        tally = _Tally(table, limit, [i == mine for i in range(len(table.jobs))])
        moved: Counter[int] = Counter()
        # 원래 일정이 고정이어도 새로 켠 수집의 시간은 매번 다를 수 있다.
        trials = self.repeats if len(_seconds(job)) > 1 else len(self._played)
        if self._fifo and table.jobs[mine].priority == job.priority and not job.slots:
            found = self._fifo_change(job, mine, moments, trials, tally, stop)
            return tally.forecast(job, mine, moments, trials), found
        for repeat, played, parts in self._again(job, mine, moments, stop, trials):
            crowded: set[tuple[int, int]] = set()
            gone: list[tuple[int, int]] = []
            came: list[tuple[int, int]] = []
            for since, done, runs, top in parts:
                came += _late(runs, first, last)
                if top >= limit:
                    tally.crowd_of(mine, runs, repeat, crowded)
                late = played.late
                gone += late[bisect_left(late, (since,)):bisect_left(late, (done,))]
            tally.close(crowded, {
                (i, (fire - first) // 86400) for fire, i in came if i == mine
            })
            if gone or came:
                self._move(moved, played.late, gone, came)
        found = self._late(moved, trials)
        found.pop(job.key, None)
        return tally.forecast(job, mine, moments, trials), found

    def _fifo_change(
        self, job: PlannedJob, mine: int, moments: Sequence[int], trials: int, tally: _Tally,
        stop: Callable[[], bool] | None,
    ) -> dict[Key, float]:
        """기존 회차와 새 회차가 영향을 주는 동안만 선착순으로 계산한다."""
        table = self._table
        first, size = table.first, len(table.fires)
        samples = _seconds(job)
        merged = self._other_fires(mine).copy()
        merged += [(when, -job.priority, mine, size + n) for n, when in enumerate(moments)]
        merged.sort()
        times = [fire[0] for fire in merged]
        touched = sorted(set(table.mine[mine]).union(moments))
        for repeat in range(trials):
            if stop is not None and stop():
                raise ForecastStopped
            played = self._played[0 if len(self._played) == 1 else repeat]
            lengths = played.lengths + _draw(job, samples, len(moments), repeat)
            cuts, late = played.cuts, played.late
            crowded: set[tuple[int, int]] = set()
            days: set[tuple[int, int]] = set()
            cursor, done = 0, -1
            for when in touched:
                if when < done:
                    continue
                cut = self._cut(cuts, when, mine)
                since = cuts.times[cut] if cut >= 0 else -1
                done, hits = _replay_fifo(
                    merged, lengths, bisect_left(times, since), cuts, cut, when, mine, table, days,
                )
                for fire, others in hits.items():
                    tally.hits[mine][fire] += 1
                    tally.seen[mine].setdefault(fire, repeat)
                    tally.peaks[mine][self.limit] += 1
                    tally.met[mine].update(others)
                    crowded.add((mine, (fire - first) // 86400))
                # 바뀌지 않은 구간만 기존 지연을 쓰고 같은 날의 지연은 한 번만 센다.
                days.update(
                    (i, (fire - first) // 86400)
                    for fire, i in late[cursor:bisect_left(late, (since,))]
                )
                cursor = bisect_left(late, (done,))
            days.update((i, (fire - first) // 86400) for fire, i in late[cursor:])
            tally.close(crowded, days)
        return {
            item.key: tally.late_days[i] / (ran * trials)
            for i, (item, ran) in enumerate(zip(table.jobs, self._ran, strict=True))
            if i != mine and ran
        }

    def prepare(self, key: Key, *, stop: Callable[[], bool] | None = None) -> None:
        """수집을 뺀 목록이나 결과를 준비한다. 생략하면 `change`가 처음에 센다."""
        mine = {item.key: i for i, item in enumerate(self._table.jobs)}.get(key)
        if mine is not None:
            if not self._fifo:
                self._without(mine, stop)
            elif stop is not None and stop():
                raise ForecastStopped
            else:
                self._other_fires(mine)

    def _other_fires(self, mine: int) -> list[Fire]:
        """수집 하나를 뺀 목록 한 벌만 보관한다. 다른 편집과 공유하므로 고쳐 쓰지 않는다."""
        cached = self._others
        if cached is None or cached[0] != mine:
            cached = mine, [fire for fire in self._table.fires if fire[2] != mine]
            self._others = cached
        return cached[1]

    def _without(self, mine: int, stop: Callable[[], bool] | None) -> list[_Gone]:
        if mine in self._gone:
            return self._gone[mine]
        table, found = self._table, []
        fires = [fire for fire in table.fires if fire[2] != mine]
        times = [fire[0] for fire in fires]
        queue, first, last = table.queue(), table.first, table.last
        slots = [*queue.slots[mine], -1]  # 끝의 것은 전체 자리다.
        for played in self._played:
            if stop is not None and stop():
                raise ForecastStopped
            cuts, done = played.cuts, -1
            assert cuts.rooms is not None
            held = [cuts.rooms.held[slot] for slot in slots]
            gone = _Gone(played.runs_of(mine), {})
            for n, when in enumerate(table.mine[mine], table.offsets[mine]):
                # 이 수집이 쓰던 자리를 기다린 수집이 없으면 빠져도 남이 그대로다.
                until = when + played.lengths[n]
                if not any(waits.meets(when, until) for waits in held):
                    continue
                if when < done:
                    gone.moved[when] = _INSIDE
                    continue
                cut = self._cut(cuts, when, mine)
                since = cuts.times[cut] if cut >= 0 else -1
                index = bisect_left(times, since)
                if index == len(fires):
                    runs, done = [], _END
                else:
                    runs, _, done, _ = queue.replay(fires, played.lengths, index, cuts, cut, mine)
                late = [run for run in runs if run[1] - run[0] >= _LATE and first <= run[0] < last]
                gone.moved[when] = since, done, late
            found.append(gone)
        self._gone[mine] = found
        return found

    def around(
        self, job: PlannedJob, others: Collection[Key] | None = None
    ) -> list[list[PlannedRun]]:
        """``job``을 그 주기로 돌릴 때 많이 겹칠 수 있는 동안마다, 첫 번째 계산의 회차.

        많이 겹치거나 줄을 서는 회차는 모두 들어 있다. 그럴 수 없는 회차는 없을 수 있다. 끊은 때에
        걸친 회차는 두 곳에 나올 수 있어 따로 돌려준다.
        ``others``를 주면 그 수집 가운데 하나라도 도는 동안만 돌려준다.
        """
        table, mine = self._table, self._at(job)
        asked = {i for i, item in enumerate(table.jobs) if others is None or item.key in others}
        jobs = [job if i == mine else item for i, item in enumerate(table.jobs)]
        _, _, parts = next(self._again(job, mine, table.moments(job.cron), None, 1))
        return [
            [
                PlannedRun(
                    jobs[i], table.at(max(fire, 0)), table.at(max(began, 0)), table.at(finish)
                )
                for fire, began, finish, i in runs
            ]
            for _, _, runs, _ in parts
            if any(run[3] == mine for run in runs) and any(run[3] in asked for run in runs)
        ]

    def _at(self, job: PlannedJob) -> int:
        return {item.key: i for i, item in enumerate(self._table.jobs)}[job.key]

    def _again(
        self, job: PlannedJob, mine: int, moments: Sequence[int],
        stop: Callable[[], bool] | None, trials: int,
    ) -> Iterator[tuple[int, _Played, list[tuple[int, int, list[Span], int]]]]:
        """계산마다 달라지는 동안의 (시작, 끝, 실행, 가장 많이 함께 돈 수).

        나머지가 그대로면 시작과 끝이 같다. 그런 회차 가운데 제때 시작해 많이 겹치지 않는 것은 뺀다.
        """
        table = self._table
        samples, size, queue = _seconds(job), len(table.fires), table.queue()
        merged = [fire for fire in table.fires if fire[2] != mine]
        merged += [(when, -job.priority, mine, size + n) for n, when in enumerate(moments)]
        merged.sort()
        times = [fire[0] for fire in merged]
        slots = [*queue.slots[mine], -1]  # 끝의 것은 전체 자리다.
        without = self._without(mine, stop)
        for repeat in range(trials):
            baseline = 0 if len(self._played) == 1 else repeat
            played, gone = self._played[baseline], without[baseline]
            if stop is not None and stop():
                raise ForecastStopped
            drawn = _draw(job, samples, len(moments), repeat)
            lengths: list[int] | None = None
            cuts, parts, done = played.cuts, [], -1
            rooms, own = cuts.rooms, gone.own
            assert rooms is not None
            taken = [rooms.taken[slot] for slot in slots]
            skipped: list[tuple[int, int, int]] = []  # 넘어간 새 회차의 (회차, 시작, 끝).
            # 새로 도는 때와, 빠지면 남이 달라지는 때.
            touched = [(when, n) for n, when in enumerate(moments)]
            touched += [(when, -1) for when in gone.moved]
            touched.sort()
            for when, now in touched:
                if when < done:
                    continue
                if now >= 0:
                    if skipped and skipped[-1][2] > when:
                        continue  # 앞의 회차가 아직 돈다.
                    # 남이 쓰지 않는 자리에만 들어오면 남은 그대로다.
                    began = _begin(taken, own, when, drawn[now])
                    if began is not None:
                        skipped.append((when, began, began + drawn[now]))
                        continue
                else:
                    since, until, late = gone.moved[when]
                    following = bisect_left(moments, when)
                    if (
                        until >= 0 and since >= done
                        and (following == len(moments) or moments[following] >= until)
                        and not (skipped and skipped[-1][2] >= since)
                    ):  # 새 회차와 만나지 않으면 세어 둔 답 그대로다.
                        parts.append((since, until, late, 0))
                        done = until
                        continue
                cut = self._cut(cuts, when, mine)
                # 넘어간 회차가 그때까지 돌면 그 앞에서 시작한다. 맞닿으면 겹친 구간이 이어진다.
                while skipped and skipped[-1][2] >= (cuts.times[cut] if cut >= 0 else -1):
                    cut = min(cut, self._cut(cuts, skipped.pop()[0], mine))
                if lengths is None:
                    lengths = played.lengths + drawn
                done = cuts.times[cut] if cut >= 0 else -1
                while done <= when:  # 앞에서 시작했으면 이 회차에 닿기 전에 같아질 수 있다.
                    since, index = done, bisect_left(times, done)
                    if index == len(merged):
                        done = _END
                        parts.append((since, done, [], 0))
                        break
                    runs, _, done, top = queue.replay(merged, lengths, index, cuts, cut, mine)
                    parts.append((since, done, runs, top))
                    cut = bisect_left(cuts.times, done)
            parts += self._beside(played, mine, skipped)
            parts.sort(key=lambda part: part[0])  # 같은 수면 먼저 나온 것을 고른다.
            yield repeat, played, parts

    def _beside(
        self, played: _Played, mine: int, added: Iterable[tuple[int, int, int]],
    ) -> list[tuple[int, int, list[Span], int]]:
        """남을 바꾸지 않고 들어온 회차 가운데 많이 겹치거나 줄을 선 것과, 그때 돌던 앞 계산의 실행.

        남의 회차는 -1로 적는다. 늦게 시작했더라도 앞의 계산과 같아 다시 세지 않는다.
        """
        cuts = played.cuts
        assert cuts.rooms is not None
        parts: list[tuple[int, int, list[Span], int]] = []
        runs: list[Span] = []
        until = -1
        for fire, began, finish in added:
            run = (fire, began, finish, mine)
            if not cuts.rooms.crowded.meets(began, finish):
                if began > fire:
                    parts.append((began, began, [run], 1))
                continue
            # 끊을 수 있는 때는 기준에 닿지 않아 겹친 구간이 걸치지 않는다.
            cut = bisect_right(cuts.times, began) - 1
            since = cuts.times[cut] if cut >= 0 else -1
            if since < until:  # 앞의 회차와 같은 겹친 구간일 수 있다.
                since = until
            else:
                runs = [
                    (-1, since, end >> BITS, end & JOB)
                    for end in (cuts.running[cut] if cut >= 0 else ()) if end & JOB != mine
                ]
                parts.append((since, since, runs, self.limit))
            if finish >= until:
                end = bisect_right(cuts.times, finish)
                until = cuts.times[end] if end < len(cuts.times) else _END
                a, b = bisect_left(played.began, since), bisect_left(played.began, until)
                runs += [
                    (-1, start, stop, i) for start, stop, i in zip(
                        played.began[a:b], played.ended[a:b], played.job[a:b], strict=True
                    ) if i != mine
                ]
            runs.append(run)
        return parts

    @staticmethod
    def _cut(cuts: Cuts, when: int, mine: int) -> int:
        """``when``까지에서 가장 늦은, 그 수집이 돌지 않던 때의 번호. 없으면 -1이다."""
        cut = bisect_right(cuts.times, when) - 1
        while cut >= 0 and cuts.has(cut, mine):
            cut -= 1
        return cut

    def _move(
        self, moved: Counter[int], late: Sequence[tuple[int, int]],
        gone: Sequence[tuple[int, int]], came: Sequence[tuple[int, int]],
    ) -> None:
        """늦게 시작한 날이 늘거나 준 수."""
        first = self._table.first

        def days(rows: Iterable[tuple[int, int]]) -> Counter[tuple[int, int]]:
            return Counter((i, (fire - first) // 86400) for fire, i in rows)

        less, more = days(gone), days(came)
        if less == more:
            return
        was = days(late)
        for pair in less.keys() | more.keys():
            now = was[pair] - less[pair] + more[pair]
            moved[pair[0]] += (now > 0) - (was[pair] > 0)

    def _late(self, moved: Mapping[int, int], trials: int) -> dict[Key, float]:
        # 한 번만 센 원래 대기열을 여러 추출에 썼다면 원래 늦은 날 수도 그만큼 반영한다.
        weight = trials if len(self._played) == 1 else 1
        return {
            job.key: (self._late_days[i] * weight + moved.get(i, 0)) / (ran * trials)
            for i, (job, ran) in enumerate(zip(self._table.jobs, self._ran, strict=True)) if ran
        }


def _begin(taken: Sequence[Periods], own: Periods, when: int, length: int) -> int | None:
    """남의 시작을 하나도 바꾸지 않고 들어올 수 있으면 그 시작이다.

    ``taken``은 이 수집이 쓸 자리마다 다 찬 동안이다. ``own``은 빠지는 회차가 돌던 동안이다. 그동안
    다 찼던 자리는 하나씩 난다. 줄을 서는 동안에도 자리가 났다가 바로 다시 찬 순간이 있으면 누가
    먼저인지 따져야 하므로 ``None``이다.
    """
    now = when
    while True:
        until, swapped = now, False
        for some in taken:
            at = bisect_right(some.ends, now)
            if at == len(some.ends) or (start := some.starts[at]) > now:
                continue
            if own.meets(start, start + 1):
                continue
            if start == now:
                swapped = True
            else:
                until = max(until, some.ends[at])
        if until > now:
            now = until
        elif swapped:
            return None
        else:
            break
    for some in taken:
        for at in range(bisect_right(some.ends, now), len(some.ends)):
            if some.starts[at] >= now + length:
                break
            if not own.meets(some.starts[at], some.starts[at] + 1):
                return None
    return now


def _late(runs: Iterable[Span], first: int, last: int) -> list[tuple[int, int]]:
    return [
        (fire, i) for fire, began, _, i in runs if began - fire >= _LATE and first <= fire < last
    ]


def forecast(
    jobs: Iterable[PlannedJob], start: datetime, days: int, *,
    total: int | None, limit: int, keys: Collection[Key] | None = None, repeats: int = REPEATS,
    stop: Callable[[], bool] | None = None,
) -> dict[Key, Forecast]:
    """``start``부터 ``days``일 동안의 예상. ``keys``가 없으면 모든 수집이다.

    기간에 돌지 않거나 몇 초 만에 끝나는 수집은 결과에 없다. 기록(``samples``)이 없는 수집은 늘
    ``seconds``가 걸린다고 본다. ``stop``이 참이 되면 `ForecastStopped`를 내고 그만둔다.
    ``keys``를 주면 그 수집의 마지막 회차까지만 계산한다.
    """
    if keys is None:
        return World(
            jobs, start, days, total=total, limit=limit, repeats=repeats, stop=stop
        ).found
    if limit < 2:
        raise ValueError("겹침 기준은 2 이상이어야 합니다.")
    table = _Table(jobs, start, days, total)
    wanted = [job.key in keys for job in table.jobs]
    first, last = table.first, table.last
    asked = max((
        fire for i, moments in enumerate(table.mine) if wanted[i]
        for fire in moments if first <= fire < last
    ), default=-1)
    tally, queue = _Tally(table, limit, wanted), table.queue()
    trials = table.trials(repeats)
    for repeat in range(trials if asked >= 0 else 0):
        if stop is not None and stop():
            raise ForecastStopped
        lengths = table.lengths(repeat)
        crowded: set[tuple[int, int]] = set()
        late: set[tuple[int, int]] = set()
        index = 0
        while index < len(table.fires) and table.times[index] <= asked:
            runs, index, _, top = queue.play(table.fires, lengths, index)
            late.update(
                (i, (fire - first) // 86400) for fire, i in _late(runs, first, last) if wanted[i]
            )
            if top >= limit:
                tally.crowd(runs, repeat, crowded)
        tally.close(crowded, late)
    return {
        job.key: seen for i, job in enumerate(table.jobs)
        if wanted[i] and (seen := tally.forecast(job, i, table.mine[i], trials)) is not None
    }


def replay(
    jobs: Iterable[PlannedJob], start: datetime, days: int, repeat: int, *, total: int | None,
    day: datetime | None = None,
) -> list[PlannedRun]:
    """`forecast`의 ``repeat``번째 계산을 다시 만든다. 많이 겹치는 날의 예를 그릴 때 쓴다.

    ``day``를 주면 그날부터 이틀 안에 도는 것만 돌려준다.
    """
    table = _Table(jobs, start, days, total)
    lengths = table.lengths(repeat)
    since, until = 0, table.last + 2 * table.margin
    if day is not None:
        since = int((day - table.epoch).total_seconds())
        until = since + 2 * 86400
    index, found, queue = 0, [], table.queue()
    while index < len(table.fires) and table.times[index] < until:
        runs, index, _, _ = queue.play(table.fires, lengths, index)
        found += [run for run in runs if run[1] < until and run[2] > since]
    return [
        PlannedRun(table.jobs[i], table.at(fire), table.at(began), table.at(finish))
        for fire, began, finish, i in found
    ]
