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
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean, median

from .schedule_overlap import (
    LONG_WAIT,
    SHORTEST_CROWD,
    WARM_UP,
    Cuts,
    PlannedJob,
    PlannedRun,
    RunQueue,
    Span,
    fires_between,
)

__all__ = [
    "FEWEST",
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
_MUCH_MORE = 0.24
FEWEST, _STEP = 16, 8
"""주기를 바꿔 볼 때 적어도 계산하는 횟수와, 그 뒤에 그만둘지 살피는 간격."""
_CLEAR, _CLEAR_TIME = 0.08, 0.05
"""말이 바뀌는 값에서 이만큼 떨어져 있으면 더 계산해도 말이 바뀌지 않는다고 본다."""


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

    def clear_times(self) -> Iterable[bool]:
        """시각마다, 더 계산해도 `crowded_fires`에 들고 나지 않을 만큼 뚜렷한지."""
        times: dict[tuple[int, int], list[float]] = defaultdict(list)
        for fire in self.fires:
            times[fire.hour, fire.minute].append(self.crowded.get(fire, 0.0))
        for rates in times.values():
            some = max(rates) >= 0.42 - 2 * _CLEAR and median(rates) < _RARE + _CLEAR
            yield not some and abs(fmean(rates) - _RARE) >= _CLEAR_TIME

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
        "end", "epoch", "fires", "first", "jobs", "last", "margin", "mine", "offsets", "queue",
        "samples", "start", "times",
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
        self.queue = RunQueue(self.jobs, total)

    def moments(self, cron: str) -> list[int]:
        until = self.end + timedelta(seconds=self.margin)
        return [
            int((fire - self.epoch).total_seconds())
            for fire in fires_between(cron, self.epoch, until)
        ]

    def lengths(self, repeat: int) -> list[int]:
        """회차마다 걸린 시간. 수집마다 따로 뽑아, 한 수집을 바꿔도 나머지는 같은 값을 쓴다."""
        found: list[int] = []
        for job, samples, moments in zip(self.jobs, self.samples, self.mine, strict=True):
            found += _draw(job, samples, len(moments), repeat)
        return found

    def at(self, second: int) -> datetime:
        return self.epoch + timedelta(seconds=second)


def _seconds(job: PlannedJob) -> tuple[int, ...]:
    return tuple(max(1, round(value)) for value in job.samples or (job.seconds,))


def _draw(job: PlannedJob, samples: Sequence[int], count: int, repeat: int) -> list[int]:
    if len(samples) == 1:
        return [samples[0]] * count
    seed = f"{job.app}|{job.name}|{repeat}"
    return random.Random(seed).choices(samples, k=count)  # noqa: S311 - 비밀이 아니다.


def _crowds(runs: Sequence[Span], limit: int) -> list[tuple[int, int, int]]:
    """기준에 1분 넘게 닿은 구간의 (시작, 끝, 가장 많을 때의 수)."""
    changes = [(start, 1) for _, start, _, _ in runs] + [(end, -1) for _, _, end, _ in runs]
    changes.sort()  # 같은 때면 끝나는 것이 먼저다.
    found: list[tuple[int, int, int]] = []
    count = 0
    since: int | None = None
    peak = 0
    for at, change in changes:
        count += change
        if since is None:
            if count >= limit:
                since, peak = at, count
                if found and found[-1][1] == at:  # 끝나자마자 이어받았다.
                    since, _, before = found.pop()
                    peak = max(peak, before)
        elif count < limit:
            found.append((since, at, peak))
            since = None
        elif count > peak:
            peak = count
    least = SHORTEST_CROWD.total_seconds()
    return [part for part in found if part[1] - part[0] >= least]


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
        for since, until, peak in _crowds(runs, self.limit):
            part = [run for run in runs if run[1] < until and run[2] > since]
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


@dataclass(slots=True)
class _Played:
    """한 번의 계산에서 다시 쓸 것."""

    lengths: list[int]
    cuts: Cuts
    late: list[tuple[int, int]]
    """`LONG_WAIT`보다 늦게 시작한 (회차, 수집)."""


class World:
    """한 서버의 7일을 여러 번 계산해 둔 것. 수집 하나의 주기만 바꾼 답을 `change`로 빨리 얻는다.

    주기를 바꾸면 그 수집이 돌던 때와 새로 도는 때부터 달라지다가, 도는 수집이 다시 같아지면 그
    뒤는 같다. 그래서 달라지는 동안만 다시 계산한다. 걸린 시간도 같은 값을 쓰므로 처음부터 다시
    계산한 답과 같다.
    ``off``는 꺼져 있지만 나중에 물을 수 있는 수집이다.
    """

    def __init__(
        self, jobs: Iterable[PlannedJob], start: datetime, days: int, *,
        total: int | None, limit: int, off: Iterable[PlannedJob] = (), repeats: int = REPEATS,
        stop: Callable[[], bool] | None = None,
    ) -> None:
        if limit < 2:
            raise ValueError("겹침 기준은 2 이상이어야 합니다.")
        self.start, self.days, self.limit, self.repeats = start, days, limit, repeats
        self._table = table = _Table(jobs, start, days, total, off)
        tally = _Tally(table, limit, [True] * len(table.jobs))
        self._played: list[_Played] = []
        fires, play, first, last = table.fires, table.queue.play, table.first, table.last
        for repeat in range(repeats):
            if stop is not None and stop():
                raise ForecastStopped
            played = _Played(table.lengths(repeat), Cuts(limit), [])
            crowded: set[tuple[int, int]] = set()
            index = 0
            while index < len(fires):
                runs, index, _, top = play(fires, played.lengths, index, None, played.cuts)
                if len(runs) > 1:  # 혼자 돌면 줄도 없다.
                    played.late += _late(runs, first, last)
                if top >= limit:
                    tally.crowd(runs, repeat, crowded)
            played.late.sort()
            self._played.append(played)
            tally.close(crowded, {(i, (fire - first) // 86400) for fire, i in played.late})
        self._late_days = tally.late_days
        self._ran = [
            len({(fire - first) // 86400 for fire in moments if first <= fire < last})
            for moments in table.mine
        ]
        self.found: dict[Key, Forecast] = {}
        for i, job in enumerate(table.jobs):
            if (seen := tally.forecast(job, i, table.mine[i], repeats)) is not None:
                self.found[job.key] = seen

    def change(
        self, job: PlannedJob, *, stop: Callable[[], bool] | None = None
    ) -> tuple[Forecast | None, dict[Key, float]]:
        """``job``을 그 주기로 돌릴 때 그 수집의 예상과, 다른 수집마다 늦게 시작하는 날의 비율.

        같은 이름의 수집을 바꾼 것으로 본다. 이 계산에 없는 이름이면 ``KeyError``다. 알릴 말이
        더 계산해도 바뀌지 않을 만큼 뚜렷하면 ``repeats``보다 적게 계산하고 그만둔다.
        """
        table, limit = self._table, self.limit
        at = {item.key: i for i, item in enumerate(table.jobs)}
        if is_brief(job) and job.key not in at:
            return None, self._late({}, 1)
        mine = at[job.key]
        fires, first, last = table.fires, table.first, table.last
        moments = [] if is_brief(job) else table.moments(job.cron)
        samples, size = _seconds(job), len(fires)
        merged = [fire for fire in fires if fire[2] != mine]
        merged += [(when, -job.priority, mine, size + n) for n, when in enumerate(moments)]
        merged.sort()
        times = [fire[0] for fire in merged]
        # 이 수집이 돌던 때와 새로 도는 때. 여기서만 달라진다.
        touched = sorted({*moments, *table.mine[mine]})
        tally = _Tally(table, limit, [i == mine for i in range(len(table.jobs))])
        moved: Counter[int] = Counter()
        for repeat, played in enumerate(self._played):
            if stop is not None and stop():
                raise ForecastStopped
            lengths = played.lengths + _draw(job, samples, len(moments), repeat)
            cuts = played.cuts
            crowded: set[tuple[int, int]] = set()
            gone: list[tuple[int, int]] = []
            came: list[tuple[int, int]] = []
            done = -1
            for when in touched:
                if when < done or not merged:
                    continue
                cut = bisect_right(cuts.times, when) - 1
                while cut >= 0 and any(i == mine for _, i in cuts.running[cut]):
                    cut -= 1
                since = cuts.times[cut] if cut >= 0 else -1
                index = bisect_left(times, since)
                if index == len(merged):
                    done = _END
                else:
                    runs, _, done, top = table.queue.replay(
                        merged, lengths, index, cuts, cut, mine
                    )
                    if len(runs) > 1:
                        came += _late(runs, first, last)
                    if top >= limit:
                        tally.crowd(runs, repeat, crowded)
                late = played.late
                gone += late[bisect_left(late, (since,)):bisect_left(late, (done,))]
            tally.close(crowded, {
                (i, (fire - first) // 86400) for fire, i in came if i == mine
            })
            if gone or came:
                self._move(moved, played.late, gone, came)
            ran = repeat + 1
            if ran == self.repeats or (ran >= FEWEST and ran % _STEP == 0):
                seen = tally.forecast(job, mine, moments, ran)
                found = self._late(moved, ran)
                found.pop(job.key, None)
                if ran == self.repeats or self._settled(seen, found):
                    break
        return seen, found

    def _settled(self, seen: Forecast | None, late: Mapping[Key, float]) -> bool:
        """지금까지의 비율이 말이 바뀌는 값에서 모두 멀다."""
        shares = []
        if seen is not None:
            shares.append(seen.share)
            if seen.share >= _RARE and not all(seen.clear_times()):
                return False
        for key, now in late.items():
            more = now - self.found[key].late
            if abs(more - _MUCH_MORE) < _CLEAR:
                return False
            if more >= _MUCH_MORE:
                shares.append(now)
        return all(abs(share - least) >= _CLEAR for share in shares for least, _ in _EVERY_DAY)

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

    def _late(self, moved: Mapping[int, int], repeats: int) -> dict[Key, float]:
        # 바뀐 만큼만 더한다. 적게 계산해도 바뀌지 않은 수집의 비율은 그대로다.
        return {
            job.key: self._late_days[i] / (ran * self.repeats) + moved.get(i, 0) / (ran * repeats)
            for i, (job, ran) in enumerate(zip(self._table.jobs, self._ran, strict=True)) if ran
        }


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
    ``keys``를 주면 그 수집이 도는 때와 그 앞 몇 시간만 계산한다.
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
    asked = [
        n for n, (fire, _, i, _) in enumerate(table.fires) if wanted[i] and first <= fire < last
    ]
    tally = _Tally(table, limit, wanted)
    for repeat in range(repeats if asked else 0):
        if stop is not None and stop():
            raise ForecastStopped
        lengths = table.lengths(repeat)
        crowded: set[tuple[int, int]] = set()
        late: set[tuple[int, int]] = set()
        index = 0
        for number in asked:
            if number < index:
                continue
            index = max(index, bisect_left(table.times, table.times[number] - table.margin))
            while index <= number:
                runs, index, _, top = table.queue.play(table.fires, lengths, index)
                if index <= number:
                    continue
                late.update(
                    (i, (fire - first) // 86400)
                    for fire, i in _late(runs, first, last) if wanted[i]
                )
                if top >= limit:
                    tally.crowd(runs, repeat, crowded)
        tally.close(crowded, late)
    return {
        job.key: seen for i, job in enumerate(table.jobs)
        if wanted[i] and (seen := tally.forecast(job, i, table.mine[i], repeats)) is not None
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
    index, found = 0, []
    while index < len(table.fires) and table.times[index] < until:
        runs, index, _, _ = table.queue.play(table.fires, lengths, index)
        found += [run for run in runs if run[1] < until and run[2] > since]
    return [
        PlannedRun(table.jobs[i], table.at(fire), table.at(began), table.at(finish))
        for fire, began, finish, i in found
    ]
