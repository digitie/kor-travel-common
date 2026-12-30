# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 화면의 조회와 주기 저장(설계 `docs/architecture/schedule-settings.md` §10).

앱은 `CollectionConsole`을 하나 만들어 조회는 `readers()`로 운영 읽기 router에, 저장은
`validate`·`execute`·`observe`로 동작 router에 연결한다. 다른 앱의 일정과 실행은 공유 Dagster에서
읽고 다른 앱의 API나 DB를 부르지 않는다. 막을 것은 저장할 때 여기서 다시 검사한다. 화면의
단추가 감춰졌는지에 기대지 않는다.
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
from collections import Counter
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Collection,
    Iterator,
    Mapping,
    Sequence,
)
from contextlib import asynccontextmanager, contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import partial
from time import monotonic, process_time, sleep
from typing import TYPE_CHECKING, Any, Literal, TypeGuard
from zlib import crc32

from ..collection_load import (
    STALE_SECONDS,
    SURELY_MEASURED_SECONDS,
    keep_watching,
    measuring_since,
    recent_loads,
    recent_loads_by_job,
    running_loads,
    unusual_fields,
    usual_range,
)
from ..collection_spec import (
    KINDS,
    CollectionCatalog,
    CollectionSpec,
    CollectionTargets,
    LoopCollection,
    LoopState,
    SensorCollection,
    cron_said,
    cron_view,
    interval_ok,
    locked_reason,
    span_text,
    spec_payload,
)
from ..cron_period import cron_fires, cron_key, cron_period, cron_season, max_daily_runs
from ..cron_text import describe_seasons
from ..dagster_cron import cron_interpreter
from ..dagster_ops import GraphQL, GraphQLShapeError
from ..overlap_forecast import NEEDED_RUNS, Forecast, ForecastStopped, World, forecast, replay
from ..run_records import RunRecords
from ..schedule_apply import (
    LoadedSchedule,
    RunLimits,
    RunSeconds,
    ScheduleApplier,
    matches_setting,
    most_together,
    planned_job,
    read_active_runs,
    read_run_limits,
    read_schedules,
    read_sensors,
    read_together,
    server_jobs,
    usual_seconds,
)
from ..schedule_overlap import (
    LONG_WAIT,
    SHORTEST_CROWD,
    CrowdedRun,
    PlannedJob,
    PlannedRun,
    busy_periods,
    crowded_runs,
    fires_between,
    plan_runs,
    spare_memory,
    with_cron,
)
from ..schedule_settings import (
    RevisionConflict,
    ScheduleSetting,
    check_change,
    effective_cron,
    read_settings,
    save_setting,
    stored_cron_problem,
)
from .action_handler import ActionAccess, ActionDecision
from .models import (
    KST,
    OpsActionRequest,
    OpsCollection,
    OpsCollectionAbout,
    OpsCollectionChange,
    OpsCollectionCrowd,
    OpsCollectionDetail,
    OpsCollectionEdit,
    OpsCollectionList,
    OpsCollectionLive,
    OpsCollectionLoad,
    OpsCollectionLoop,
    OpsCollectionOften,
    OpsCollectionPreview,
    OpsCollectionRun,
    OpsCollectionTargets,
    OpsCollectionTimeline,
    OpsCollectionUsual,
    OpsCronView,
    OpsLiveDatabase,
    OpsLiveRun,
    OpsLiveRunLoad,
    OpsLiveServer,
    OpsLoopRun,
    OpsPreviewSide,
    OpsRecommendedCron,
    OpsScheduleIssue,
    OpsTimelineCount,
    OpsTimelineLoop,
    OpsTimelineRow,
    OpsTimelineRun,
)
from .read_router import OpsReadError, OpsReaders, OpsReadQuery, OpsReadResult

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy import Connection, Table
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

    from .action_store import ActionRecord, ActionStore
    from .resource_reader import ResourceReader

__all__ = ["COLLECTION_ACTIONS", "CollectionConsole"]

_LOG = logging.getLogger(__name__)
_DAY = timedelta(days=1)
_WEEK = timedelta(days=7)
_DEFAULT_CROWD_LIMIT = 4
"""Dagster에 전체 동시 실행 제한이 없을 때의 겹침 기준."""
_HISTORY_DAYS = 3
_FORECAST_DAYS = 7
_ANSWERS = 32
_RETRY_SECONDS = 60
"""겹침을 세다가 실패하면 이만큼 지나야 같은 일정으로 다시 센다."""
_ANSWER_SECONDS = 0.7
"""화면의 첫 답이 겹침 계산이나 Dagster를 기다리는 가장 긴 시간(초)."""
_CALLS_SECONDS = 1.0
"""상세가 앱의 어제 호출 수를 기다리는 가장 긴 시간(초)."""
_DB_SECONDS = 5.0
"""목록과 창이 앱의 DB를 기다리는 가장 긴 시간(초). 넘으면 503이다."""
_COUNT_SECONDS = 180.0
"""창 하나의 겹침을 이만큼 세도 끝나지 않으면 그만둔다(초)."""
_LEFT_SECONDS = 15.0
"""창이 이만큼 다시 묻지 않으면 닫힌 것으로 보고 계산을 그만둔다(초)."""
_COUNTED_SECONDS = 5.0
"""다 센 창의 답을 다시 쓰는 시간(초). 그림까지 들어 하나가 1MB쯤이라 오래 쥐지 않는다."""
_WINDOW = re.compile(r"[0-9A-Za-z-]{1,36}")
_AGAIN_SECONDS = 0.5
"""겹침을 셀 값을 아직 읽고 있을 때 다시 보는 간격(초)."""
_FAILED_SECONDS = 5.0
"""세지 못한 창의 답을 다시 쓰는 시간(초). 지나고 물으면 다시 센다."""
_RECORD_SECONDS = 3600.0
"""겹침을 셀 때 걸린 시간 기록이 이보다 묵었으면 새로 읽는다(초). 읽지 못하면 앞의 것을 쓴다."""
_NIGHT = timedelta(hours=3, minutes=15)
_UNUSED_SECONDS = 3 * 86400.0
"""이만큼 아무도 화면을 열지 않았으면 밤에 미리 세지 않는다(초)."""
_WARM_AGAIN = (20.0, 40.0, 60.0)
"""미리 읽기가 실패하면 이만큼씩 쉬고 다시 읽는다(초)."""
_SLOW_SECONDS = 1.0
"""화면의 답이 이보다 오래 걸리면 어디서 걸렸는지 로그에 남긴다."""
_BREATH = 0.001
"""계산하다가 한 번에 쉬는 초."""
_WORK = 0.005
"""쉬지 않고 이어서 계산하는 초."""
_ASIDE = 0.01
"""비켜 준 계산이 다시 해도 되는지 묻는 간격(초)."""
_ASIDE_SECONDS = 10.0
"""뒤의 계산 하나가 비켜 주는 시간의 합. 요청이 끊이지 않아도 언젠가는 끝나야 한다."""
_MUCH_MORE = 0.24
"""다른 수집이 늦는 날의 비율이 이만큼 늘면 알린다. 사흘에 하루쯤이다."""
_LATER_DAYS = 31
"""이만큼 앞까지, 다음 주에는 돌지 않는 수집과 겹치는 날을 찾는다."""

COLLECTION_ACTIONS: Mapping[str, str] = {
    "schedule.set_cron": "schedule",
    "schedule.clear_cron": "schedule",
}
"""동작 router의 ``targets``에 더한다. 대상은 일정 이름이다."""

_DB_NOW = """
    SELECT count(DISTINCT pid) FILTER (WHERE state = 'active' AND pid <> pg_backend_pid()),
           count(DISTINCT pid) FILTER (WHERE wait_event_type = 'Lock')
    FROM ops_monitor.db_activity()
"""


_STEPS: ContextVar[dict[str, float] | None] = ContextVar("collection_steps", default=None)
"""지금 답하는 요청이 단계마다 기다린 초."""


@contextmanager
def _step(name: str) -> Iterator[None]:
    """요청 안에서 ``name``에 걸린 시간을 더한다. 함께 기다린 단계는 시간이 겹친다."""
    steps, began = _STEPS.get(), monotonic()
    try:
        yield
    finally:
        if steps is not None:
            steps[name] = steps.get(name, 0.0) + monotonic() - began


def _timed(
    screen: str, read: Callable[[OpsReadQuery], Awaitable[OpsReadResult]]
) -> Callable[[OpsReadQuery], Awaitable[OpsReadResult]]:
    async def timed(query: OpsReadQuery) -> OpsReadResult:
        steps: dict[str, float] = {}
        token, began = _STEPS.set(steps), monotonic()
        try:
            return await read(query)
        finally:
            _STEPS.reset(token)
            _slow(screen, began, steps)

    return timed


def _slow(screen: str, began: float, steps: Mapping[str, float]) -> None:
    if (took := monotonic() - began) >= _SLOW_SECONDS:
        _LOG.warning("수집 화면 응답이 느립니다: %s %.2f초(%s)", screen, took, ", ".join(
            f"{name} {seconds:.2f}"
            for name, seconds in sorted(steps.items(), key=lambda item: -item[1])
        ))


class _Cache[T]:
    """여러 화면 요청이 같은 결과를 나눠 쓴다. 실패는 담아 두지 않는다."""

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._lock = asyncio.Lock()
        self._value: tuple[float, T] | None = None

    def clear(self) -> None:
        self._value = None

    async def get(self, read: Callable[[], Awaitable[T]]) -> T:
        async with self._lock:
            if self._value is None or monotonic() >= self._value[0]:
                self._value = (monotonic() + self._seconds, await read())
            return self._value[1]


class _Latest[T]:
    """늦거나 실패해도 화면을 붙잡지 않는 값. 새로 읽는 동안에는 마지막으로 읽은 값을 준다.

    ``keep``초보다 오래된 값은 주지 않는다. 다시 읽다가 실패했으면 ``trust``초까지만 준다. 줄 값이
    없을 때만 ``wait``초까지 기다린다. ``limit``초 안에 끝나지 않은 읽기는 실패로 본다.
    """

    def __init__(
        self, seconds: float, *, wait: float = 2, keep: float = math.inf, trust: float = math.inf,
        limit: float = 120, reuse_stale: Callable[[T], bool] | None = None,
    ) -> None:
        self._reuse_stale = reuse_stale
        self._limit = limit
        self._seconds, self._wait, self._keep, self._trust = seconds, wait, keep, trust
        self._task: asyncio.Task[None] | None = None
        self._started = self._due = 0.0
        self._value: tuple[float, T] | None = None
        self._error: Exception | None = None

    @property
    def failed(self) -> bool:
        """읽다가 실패해 줄 값이 없다. 다시 읽는 동안에도 읽을 때까지는 참이다."""
        return self._current() is None and self._error is not None

    @property
    def last(self) -> T | None:
        """마지막으로 읽은 값. 새로 읽지 않는다."""
        return self._current()

    async def settle(self, older: float) -> None:
        """값이 ``older``초보다 오래됐고 새로 읽는 중이면 그 읽기가 끝나기를 기다린다."""
        if self._task is not None and (
            self._value is None or monotonic() - self._value[0] > older
        ):
            await asyncio.wait({self._task})

    def clear(self) -> None:
        """값을 바꾼 뒤에 부른다. 그 전에 읽기 시작한 것은 옛 값이라 버린다."""
        self._value = self._task = self._error = None
        self._due = 0.0

    def _current(self) -> T | None:
        if self._value is None:
            return None
        now = monotonic()
        age = now - self._value[0]
        if age > self._keep or (self._error is not None and age > self._trust):
            return None
        if (
            self._reuse_stale is not None and (now >= self._due or self._error is not None)
            and not self._reuse_stale(self._value[1])
        ):
            return None
        return self._value[1]

    async def need(
        self, read: Callable[[], Awaitable[T]], *, wait: float | None = None,
    ) -> T:
        """`get`과 같지만 줄 값이 없으면 읽을 때 난 오류를 낸다."""
        value = await self.get(read, wait=wait)
        if value is None:
            raise TimeoutError if self._error is None else self._error.with_traceback(None)
        return value

    async def get(
        self, read: Callable[[], Awaitable[T]], *, wait: float | None = None,
    ) -> T | None:
        """``wait``를 주면 줄 값이 없을 때 그만큼만 기다린다."""
        if self._task is None and monotonic() >= self._due:
            self._started = monotonic()
            self._task = asyncio.create_task(self._refresh(read))
        if self._task is not None and self._current() is None:
            left = self._started + (self._wait if wait is None else wait) - monotonic()
            await asyncio.wait({self._task}, timeout=max(0, left))
        return self._current()

    async def _refresh(self, read: Callable[[], Awaitable[T]]) -> None:
        began, mine = monotonic(), asyncio.current_task()
        try:
            async with asyncio.timeout(self._limit):
                value = await read()
        except Exception as error:  # noqa: BLE001 - 마지막으로 읽은 값을 계속 쓴다.
            _LOG.warning("보조 값을 읽지 못했습니다(%s).", type(error).__name__)
            if self._task is mine:
                self._error = error
                self._due = monotonic() + min(self._seconds, 15)
        else:
            if self._task is mine:
                self._value, self._error = (began, value), None
                self._due = monotonic() + self._seconds
        finally:
            if self._task is mine:
                self._task = None


class _Desk:
    """겹침 계산을 한 번에 하나만 한다.

    순수 Python 계산이라 스레드로 옮겨도 다른 요청과 CPU를 나눠 쓴다. 여럿이 함께 돌면 API 전체가
    느려진다. 답이 필요 없어진 계산은 차례가 와도 하지 않고, 하던 것은 곧 그만둔다.
    화면이 기다리는 계산이 있으면 뒤에서 하는 계산(``behind``)은 하던 자리에서 멈춰 비켜 준다.
    """

    def __init__(self) -> None:
        self._front, self._behind = asyncio.Lock(), asyncio.Lock()
        self._waiting = 0
        """차례를 기다리거나 돌고 있는, 화면이 기다리는 계산의 수."""

    @contextmanager
    def first(self) -> Iterator[None]:
        """화면에 줄 답을 만드는 동안 뒤에서 하는 계산이 비켜 준다."""
        self._waiting += 1
        try:
            yield
        finally:
            self._waiting -= 1

    async def run[T](
        self, work: Callable[[Callable[[], bool]], T], *, stale: Callable[[], bool] = bool,
        behind: bool = False,
    ) -> T:
        """``work``는 그만둘 때를 묻는 함수를 받는다. 그만두면 `ForecastStopped`다."""
        if behind:
            async with self._behind:
                return await self._run(work, stale, behind=True)
        with self.first():
            async with self._front:
                return await self._run(work, stale, behind=False)

    async def _run[T](
        self, work: Callable[[Callable[[], bool]], T], stale: Callable[[], bool], *, behind: bool,
    ) -> T:
        # 시작하자마자 비켜 주지는 못하므로, 화면에 줄 답을 만드는 동안에는 시작하지 않는다.
        began = monotonic()
        while (
            behind and self._waiting and not stale() and monotonic() - began < _ASIDE_SECONDS
        ):
            await asyncio.sleep(_ASIDE)
        if stale():
            raise ForecastStopped
        left, rested = False, monotonic()
        aside = rested - began

        def stop() -> bool:
            nonlocal rested, aside
            if monotonic() - rested >= _WORK:
                sleep(_BREATH)  # 계산하는 동안에도 다른 요청이 GIL을 얻게 한다.
                rested = monotonic()
            while (
                behind and self._waiting and aside < _ASIDE_SECONDS and not (left or stale())
            ):
                since = monotonic()
                sleep(_ASIDE)
                aside += monotonic() - since
            return left or stale()

        task = asyncio.ensure_future(asyncio.to_thread(work, stop))
        try:
            await asyncio.wait({task})  # 취소돼도 계산 자체는 취소하지 않는다.
        except asyncio.CancelledError:
            left = True
            # 스레드가 끝나기 전에 자리를 비우면 둘이 함께 계산한다. 다시 취소돼도 기다린다.
            while not task.done():
                with suppress(asyncio.CancelledError):
                    await asyncio.wait({task})
            task.exception()
            raise
        return task.result()


@dataclass(slots=True)
class _Server:
    """공유 Dagster에서 읽은 일정과 겹침 계산."""

    schedules: list[LoadedSchedule]
    seconds: Mapping[tuple[str, str], RunSeconds]
    limits: RunLimits | None
    """읽지 못했으면 ``None``이고, 그동안은 겹침을 판정하지 않는다."""
    together: Mapping[tuple[str, str], int] | None
    """작업마다 최근 실제로 가장 많이 함께 돈 수."""
    jobs: list[PlannedJob] = field(init=False)
    skipped: list[LoadedSchedule] = field(init=False)
    _plans: dict[tuple[datetime, tuple[str, str] | None, timedelta], list[PlannedRun]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        self.jobs, self.skipped = server_jobs(self.schedules, self.seconds, limits=self.limits)

    @property
    def limit(self) -> int | None:
        if self.limits is None:
            return None
        return max(2, self.limits.total or _DEFAULT_CROWD_LIMIT)

    @property
    def total(self) -> int | None:
        return self.limits.total if self.limits else None

    def plan_with(
        self, jobs: Sequence[PlannedJob], day: datetime, slow: tuple[str, str] | None,
        span: timedelta = _DAY,
    ) -> list[PlannedRun]:
        return plan_runs(jobs, day, day + span, total=self.total, slow=slow)

    def near(
        self, jobs: Sequence[PlannedJob], day: datetime, key: tuple[str, str],
        span: timedelta = _DAY,
    ) -> list[PlannedRun]:
        """``key``의 회차와, 그 겹침과 줄에 영향을 주는 회차. ``key``는 오래 걸릴 때로 센다."""
        return plan_runs(jobs, day, day + span, total=self.total, slow=key, around=key)

    def plan(
        self, day: datetime, slow: tuple[str, str] | None = None, span: timedelta = _DAY
    ) -> list[PlannedRun]:
        """그날의 회차. ``slow``를 주면 그 수집 둘레만 오래 걸릴 때로 센다."""
        asked = (day, slow, span)
        found = self._plans.get(asked)
        if found is None:
            found = (
                self.plan_with(self.jobs, day, slow, span) if slow is None
                else self.near(self.jobs, day, slow, span)
            )
            if span == _WEEK:  # 창 하나의 한 주는 크다. 마지막 것만 둔다.
                for old in list(self._plans):
                    if old[2] == _WEEK:
                        self._plans.pop(old, None)
            self._plans[asked] = found
        return found

    def forecast(
        self, jobs: Sequence[PlannedJob], start: datetime, days: int,
        keys: Sequence[tuple[str, str]], *, stop: Callable[[], bool] | None = None,
    ) -> dict[tuple[str, str], Forecast]:
        assert self.limit is not None
        return forecast(
            jobs, start, days, total=self.total, limit=self.limit, keys=keys, stop=stop
        )

    def world(self, start: datetime, location: str, stop: Callable[[], bool]) -> World:
        """켜진 수집의 다음 한 주. 꺼 둔 이 앱의 수집도 켰을 때를 물을 수 있게 넣는다."""
        assert self.limit is not None
        known = {job.key for job in self.jobs}
        return World(
            self.jobs, start, _FORECAST_DAYS, total=self.total, limit=self.limit, stop=stop,
            keys={key for key in known if key[0] == location},
            off=[
                planned_job(item, self.seconds, limits=self.limits) for item in self.schedules
                if item.location == location and (item.location, item.name) not in known
            ],
        )

    def find(self, location: str, name: str) -> LoadedSchedule | None:
        rows = [s for s in self.schedules if (s.location, s.name) == (location, name)]
        return rows[0] if len(rows) == 1 else None


@dataclass(slots=True)
class _Outlook:
    """켜진 모든 수집이 얼마나 자주 많이 겹치는지."""

    server: _Server
    day: datetime
    world: World | None
    """창의 답을 셀 자료. 수십 MB라 다시 세기 시작하면 먼저 비운다. 목록의 답은 남는다."""
    found: dict[tuple[str, str], Forecast]
    rough: dict[str, list[CrowdedRun]] = field(default_factory=dict)
    """기록이 모자란 이 앱의 수집을 평소 시간으로 하루만 센 것."""
    _answers: dict[tuple[PlannedJob, datetime], tuple[
        Forecast | None, dict[tuple[str, str], float]
    ]] = field(default_factory=dict)
    _later: dict[datetime, World] = field(default_factory=dict)

    def fits(self, server: _Server) -> bool:
        """``server``로 다시 계산할 만큼 달라지지 않았다. 실행 기록이 몇 개 늘어난 것만으로는 답이
        거의 바뀌지 않아 날이 바뀔 때 다시 센다. 기록이 모자란 수집은 하나만 늘어도 걸린 시간이
        크게 바뀔 수 있어 바로 다시 센다. 기록이 없는 수집이 빌려 쓰는 값은 보지 않는다."""
        old = self.server
        return old is server or _records(old) == _records(server)

    def later(
        self, job: PlannedJob, start: datetime, days: int, rare: Collection[tuple[str, str]],
    ) -> list[list[PlannedRun]]:
        """``start``부터 평소 시간으로 한 번 계산한, ``job``의 회차와 ``rare``의 수집이 든 동안들.
        그 밖의 동안도 들어 있을 수 있다. ``job``만 오래 걸릴 때로 센다. 줄이 길면 멀리 떨어진
        회차와도 겹치므로 드문 수집의 둘레만 보지 않는다."""
        slow = replace(job, seconds=job.long_seconds or job.seconds, samples=())
        world = self.month(start, days)
        if world.knows(slow):
            return world.around(slow, rare)
        jobs = [*(item for item in self.server.jobs if item.key != job.key), job]
        return [self.server.near(jobs, start, job.key, timedelta(days=days))]

    def month(self, start: datetime, days: int) -> World:
        found = self._later.get(start)
        if found is None:
            server = self.server
            assert server.limit is not None
            self._later = {}  # 두 벌을 함께 들고 있지 않는다.
            found = World(
                [replace(item, samples=()) for item in server.jobs], start, days,
                total=server.total, limit=server.limit, repeats=1, keys=(),
            )
            self._later = {start: found}
        return found

    def ready(self, key: tuple[str, str], stop: Callable[[], bool]) -> None:
        """그 수집의 다른 주기를 물을 때 쓸 것을 미리 센다. 부르지 않아도 답은 같다.

        `prepare`는 ``stop``이 참이면 비켜 주지만 뒤의 `month`는 시작하면 끝까지 한다. 주기 하나로
        한 번만 하는 짧은 계산이다."""
        world = self.world
        if world is not None:
            world.prepare(key, stop=stop)
            if not stop():
                self.month(world.start + _WEEK, _LATER_DAYS - _FORECAST_DAYS)

    def job(self, job: PlannedJob) -> PlannedJob:
        """계산해 둔 답과 같은 기록을 쓴다. 꺼 둔 수집은 그대로다."""
        return next((item for item in self.server.jobs if item.key == job.key), job)

    def change(
        self, job: PlannedJob, now: datetime, stop: Callable[[], bool]
    ) -> tuple[Forecast | None, dict[tuple[str, str], float]]:
        """``job``을 그 주기로 돌릴 때의 예상과, 다른 수집이 늦게 시작하는 날의 비율.

        다음 한 주에 돌지 않는 주기면 다음에 도는 날부터 보고, 다른 수집은 비운다. 계산한 뒤에
        새로 생긴 수집도 그렇다. 창에서 같은 값을 다시 고르면 앞의 답을 준다. 창과 뒤의 계산이
        함께 부를 수 있다.
        """
        world = self.world
        assert world is not None
        asked = (job, _midnight(now))
        answer = self._answers.get(asked)
        if answer is None:
            start, days = _window(job.cron, now)
            if start == world.start and job in self.server.jobs:
                answer = world.found.get(job.key), {}  # 지금 주기 그대로다.
            elif start == world.start and world.knows(job):
                answer = world.change(job, stop=stop)
            else:
                jobs = [*(item for item in self.server.jobs if item.key != job.key), job]
                found = self.server.forecast(jobs, start, days, [job.key], stop=stop)
                answer = found.get(job.key), {}
            if len(self._answers) >= _ANSWERS:
                self._answers.clear()
            self._answers[asked] = answer
        return answer


@dataclass(slots=True)
class _Found:
    """창 하나의 겹침. 화면에 이미 준 답에 채워 넣는다."""

    judged: bool = True
    """동시 실행 제한을 읽지 못했으면 거짓이다. 메모리와 시간표는 그대로 보인다."""
    warnings: list[OpsScheduleIssue] = field(default_factory=list)
    before: tuple[list[str], OpsCollectionOften | None] = field(default_factory=lambda: ([], None))
    after: tuple[list[str], OpsCollectionOften | None] = field(default_factory=lambda: ([], None))
    timeline: OpsCollectionTimeline | None = None
    timeline_before: OpsTimelineRow | None = None
    day_reason: Literal["crowded", "not_today"] | None = None

    def fill(self, result: OpsCollectionPreview) -> None:
        assert result.after is not None
        result.overlap = "done" if self.judged else "failed"
        result.before.crowded, result.before.often = self.before
        result.after.crowded, result.after.often = self.after
        result.warnings = [*self.warnings, *result.warnings]
        result.timeline, result.timeline_before = self.timeline, self.timeline_before
        result.day_reason = self.day_reason


@dataclass(slots=True, eq=False)
class _Count:
    """창의 겹침을 세는 일 하나."""

    day: datetime
    askers: set[tuple[str, str, str]] = field(default_factory=set)
    """이 주기를 고른 창. 모두 다른 주기를 고르면 세지 않는다."""
    asked: float = 0.0
    """마지막으로 물은 때."""
    ended: float | None = None
    schedules: list[LoadedSchedule] | None = None
    """센 일정. 그 뒤에 바뀌었으면 다시 센다."""
    limits: RunLimits | None = None
    task: asyncio.Task[_Found | None] = field(init=False)

    def left(self) -> bool:
        """기다리는 창이 없다."""
        return not self.askers or monotonic() - self.asked > _LEFT_SECONDS

    def waiting(self) -> bool:
        """아직 세고 있거나, 묻는 사람이 없어 그만둔 참이라 다음에 물으면 다시 센다."""
        return not self.task.done() or self.task.cancelled() or isinstance(
            self.task.exception(), ForecastStopped
        )

    def found(self) -> _Found | None:
        """다 센 답. 세지 못했으면 ``None``이다."""
        if self.task.cancelled() or self.task.exception() is not None:
            return None
        return self.task.result()

    def expired(self, now: float) -> bool:
        if self.ended is None:
            return False
        known = self.found()
        return now - self.ended > (
            _FAILED_SECONDS if known is None or not known.judged else _COUNTED_SECONDS
        )

    def holds(
        self, schedules: list[LoadedSchedule] | None, limits: RunLimits | None, day: datetime,
    ) -> bool:
        """지금 물어도 같은 답이다. 세는 동안 바뀐 일정은 계산이 스스로 따라간다."""
        if self.ended is None:
            return self.day == day
        if self.task.cancelled() or self.task.exception() is not None:
            return False
        if (found := self.task.result()) is None or not found.judged:
            return True  # 세지 못했다. `expired`가 지날 때까지는 그렇게 답한다.
        return self.day == day and (self.schedules, self.limits) == (schedules, limits)


def _window(cron: str, now: datetime) -> tuple[datetime, int]:
    """내일부터 7일. 그 안에 돌지 않으면 다음에 도는 날부터 7일 안의 마지막 회차까지다."""
    tomorrow = _midnight(now) + _DAY
    if cron_fires(cron, tomorrow, tomorrow + _WEEK):
        return tomorrow, _FORECAST_DAYS
    start = _run_day(cron, now)
    fires = cron_fires(cron, start, start + _WEEK)
    return start, (fires[-1] - start).days + 1 if fires else 1


def _asked_crons(server: _Server) -> list[tuple[tuple[str, str], str]]:
    return [(job.key, job.cron) for job in server.jobs]  # `read_schedules`가 늘어놓은 순서다.


def _asked(server: _Server) -> tuple[object, ...]:
    """바뀌면 겹침을 처음부터 다시 세는 것."""
    return _asked_crons(server), server.limits


def _records(server: _Server) -> dict[tuple[str, str], tuple[object, ...]]:
    return {
        job.key: (job.slots, job.priority, _enough(job) or job.samples) for job in server.jobs
    }


def _enough(job: PlannedJob) -> bool:
    return len(job.samples) >= NEEDED_RUNS


def _too_short(job: PlannedJob) -> bool:
    """거의 늘 1분 안에 끝나는 수집. 어쩌다 길어진 회차로 겹친다고 하지 않는다."""
    return (job.long_seconds or job.seconds) < SHORTEST_CROWD.total_seconds()


def _local_now() -> datetime:
    return datetime.now(KST).replace(tzinfo=None)


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=KST)


def _midnight(value: datetime) -> datetime:
    return value.replace(hour=0, minute=0, second=0, microsecond=0)


def _asked_cron(value: str) -> str | None:
    """요청에 온 cron. 목록 모양이 깨졌거나 비었으면 ``None``이다."""
    try:
        return cron_key(value) or None
    except (ValueError, RecursionError):
        return None


def _next_fire(cron: str, after: datetime) -> datetime | None:
    for days in (1, 32, 400):
        if found := cron_fires(cron, after + timedelta(seconds=1), after + timedelta(days=days)):
            return found[0]
    return None


def _run_day(cron: str, now: datetime) -> datetime:
    """겹침을 볼 하루. 오늘 도는 일정이면 오늘, 아니면 다음에 도는 날이다."""
    today = _midnight(now)
    if cron_fires(cron, today, today + _DAY):
        return today
    following = _next_fire(cron, now)
    return today if following is None else _midnight(following)


def _may_skip(
    cadence: str | None, cron: str, fire: datetime, regular: str | None = None
) -> bool:
    """정기 시각이 아니거나, 며칠에 걸친 일정에서 첫날 뒤의 회차."""
    if regular is not None and not cron_fires(regular, fire, fire + timedelta(minutes=1)):
        return True
    if cadence not in ("retry", "resume"):
        return False
    return bool(cron_fires(cron, fire - timedelta(days=2), fire))


def _hhmm(value: datetime) -> str:
    return f"{value:%H:%M}"


def _dated(value: datetime) -> str:
    return f"{value.month}월 {value.day}일({'월화수목금토일'[value.weekday()]}) {value:%H:%M}"


def _own(
    runs: Sequence[PlannedRun], key: tuple[str, str], day: datetime, span: timedelta = _WEEK
) -> list[PlannedRun]:
    return [run for run in runs if run.job.key == key and day <= run.fire < day + span]


def _moments(
    some: Sequence[CrowdedRun | PlannedRun], every: Sequence[PlannedRun]
) -> list[tuple[str, datetime]]:
    """문제가 있는 회차를 부르는 말과 첫 회차."""
    return _named([run.fire for run in some], [run.fire for run in every])


def _named(some: Sequence[datetime], every: Sequence[datetime]) -> list[tuple[str, datetime]]:
    """그 시각에 돌 때마다 그러면 시각만, 어떤 날만 그러면 날짜와 요일도 적는다."""
    total, hit = Counter(map(_hhmm, every)), Counter(map(_hhmm, some))
    found: dict[str, datetime] = {}
    for fire in sorted(some):
        time = _hhmm(fire)
        always = total[time] > 1 and hit[time] == total[time]
        found.setdefault(time if always else _dated(fire), fire)
    return sorted(found.items(), key=lambda item: item[1])


def _moment(
    run: CrowdedRun | PlannedRun, some: Sequence[CrowdedRun | PlannedRun],
    every: Sequence[PlannedRun],
) -> str:
    names = dict(_moments(some, every))
    return _hhmm(run.fire) if _hhmm(run.fire) in names else _dated(run.fire)


def _listed(moments: Sequence[tuple[str, datetime]]) -> str:
    return ", ".join(text for text, _ in moments[:6]) + (" 등" if len(moments) > 6 else "")


def _names(labels: Sequence[str]) -> str:
    """이름은 셋까지 적고 나머지는 수로 적는다."""
    if len(labels) <= 3:
        return ", ".join(labels)
    return f"{', '.join(labels[:3])} 외 {len(labels) - 3}개"


def _gigabytes(value: int) -> str:
    return f"{value / 1e9:.1f}GB" if value >= 1e9 else f"{value / 1e6:.0f}MB"


def _load(row: Mapping[str, Any]) -> dict[str, Any]:
    return {**row, "seconds": (row["sampled_at"] - row["started_at"]).total_seconds()}


def _load_model(
    row: Mapping[str, Any], earlier: Sequence[Mapping[str, Any]], together: int | None = None
) -> OpsCollectionLoad:
    names = OpsCollectionLoad.model_fields.keys() - {"unusual", "together"}
    return OpsCollectionLoad(
        **{name: row[name] for name in names}, unusual=sorted(unusual_fields(row, earlier)),
        together=together,
    )


class CollectionConsole:
    """앱마다 하나. ``location``은 이 앱의 Dagster 코드 위치 이름이다."""

    def __init__(
        self,
        catalog: CollectionCatalog,
        *,
        location: str,
        graphql: GraphQL,
        engine: Callable[[], AsyncEngine],
        settings_table: Table,
        load_tables: tuple[Table, Table],
        applier: ScheduleApplier | None = None,
        audit: ActionStore | None = None,
        resources: ResourceReader | None = None,
        host: str | None = None,
        app_labels: Mapping[str, str] | None = None,
        budgets: Callable[[], Mapping[str, int]] = dict,
        policy_blocks: Callable[[], Awaitable[Mapping[str, str]]] | None = None,
        prepare_policy: Callable[
            [str, bool], Awaitable[Callable[[AsyncConnection], Awaitable[str | None]]]
        ] | None = None,
        targets: Mapping[str, Callable[[], Awaitable[CollectionTargets]]] | None = None,
        loops: Mapping[str, Callable[[], Awaitable[LoopState]]] | None = None,
        memory_history: Callable[[], Awaitable[Sequence[tuple[datetime, int]]]] | None = None,
        calls_yesterday: Callable[[str], Awaitable[int | None]] | None = None,
        access: Callable[[Any], ActionAccess] = lambda principal: principal,
        apply_seconds: float = 25,
        now: Callable[[], datetime] = _local_now,
    ) -> None:
        """``applier``가 없는 앱은 보기만 한다. 주기 변경 동작을 등록하지 않는다.

        ``policy_blocks``는 갱신 정책이 막은 일정과 이유, ``budgets``는 묶음마다 앱이 쓰기로 한
        하루 호출 수다. ``prepare_policy``는 저장 전 외부 대상을 확인하고 저장 잠금 안에서
        정책을 판정할 함수를 준다. 지정하면 저장 시 ``policy_blocks``를 대신한다.
        ``app_labels``는 코드 위치마다 화면에 보일 앱 이름이다. ``targets``는 감지기
        수집(`CollectionCatalog.sensors`)마다 대상 요약을 앱의 DB에서 읽는 함수다. ``interval``을
        적은 수집은 주지 않아도 된다. ``loops``는 앱의 프로세스 안에서 도는 수집
        (`CollectionCatalog.loops`)마다 켜짐과 최근 실행을 앱의 DB에서 읽는 함수다.
        """
        self._sensors = {spec.name: spec for spec in catalog.sensors}
        self._targets = dict(targets or {})
        # 간격은 운영의 설정값일 수 있어 CI 검사만으로는 모자란다.
        if bad := [name for name, spec in self._sensors.items() if not interval_ok(spec.interval)]:
            raise ValueError(f"interval은 1초 이상의 timedelta여야 합니다: {bad}")
        # 간격이 하나로 정해진 수집은 대상을 세지 않아도 된다.
        needed = {name for name, spec in self._sensors.items() if spec.interval is None}
        if wrong := (needed - self._targets.keys()) | (self._targets.keys() - self._sensors.keys()):
            raise ValueError(
                "감지기 수집마다 targets에 대상을 읽는 함수가 하나씩 있어야 합니다: "
                f"{sorted(wrong)}"
            )
        self._loops = {spec.name: spec for spec in catalog.loops}
        self._loop_readers = dict(loops or {})
        if wrong := self._loops.keys() ^ self._loop_readers.keys():
            raise ValueError(
                f"반복 수집마다 loops에 상태를 읽는 함수가 하나씩 있어야 합니다: {sorted(wrong)}"
            )
        if bad := [
            name for name, spec in self._loops.items()
            if spec.interval is None or not interval_ok(spec.interval)
        ]:
            raise ValueError(f"interval은 1초 이상의 timedelta여야 합니다: {bad}")
        if applier is not None:
            cron_interpreter()  # 없으면 뜰 때 알린다. 저장할 때 Dagster와 같은 해석기로 확인한다.
        self._catalog, self._location, self._graphql = catalog, location, graphql
        self._runs = RunRecords(graphql, history=_HISTORY_DAYS * 86400)
        self._specs = {spec.schedule: spec for spec in catalog.specs}
        self._defaults = {name: cron_key(cron) for name, cron in catalog.schedules.items()}
        self._engine, self._table, self._loads = engine, settings_table, load_tables
        self._applier, self._audit = applier, audit
        if applier is not None:
            applier.manage(self._defaults)
        self._prepare_policy = prepare_policy
        self._resources, self._host = resources, host
        self._labels = dict(app_labels or {})
        self._budgets, self._policy, self._history = budgets, policy_blocks, memory_history
        self._calls_yesterday, self._access = calls_yesterday, access
        self._apply_seconds, self._now = apply_seconds, now
        self._schedules: _Latest[list[LoadedSchedule]] = _Latest(
            15, wait=15, keep=3600, trust=60,
            # 배포 중 미리 읽은 전체 정지를 복원 뒤의 상태로 표시하지 않는다.
            reuse_stale=lambda rows: any(s.location == location and s.running for s in rows),
        )
        self._seconds: _Latest[Mapping[tuple[str, str], RunSeconds]] = _Latest(600, wait=10)
        self._last: _Latest[dict[str, dict[str, Any]]] = _Latest(
            15, wait=10, keep=3600, trust=60
        )
        self._sensors_on: _Latest[dict[str, bool]] = _Latest(15, wait=10, keep=3600, trust=60)
        self._targets_now: dict[str, _Latest[CollectionTargets]] = {
            name: _Latest(15, keep=60, limit=10) for name in self._targets
        }
        self._loops_now: dict[str, _Latest[LoopState]] = {
            name: _Latest(15, keep=60, limit=10) for name in self._loops
        }
        self._memory: _Latest[Sequence[tuple[datetime, int]]] = _Latest(
            3600, wait=10, keep=86400, trust=21600
        )
        self._limits: _Latest[RunLimits] = _Latest(600)
        self._work_jobs = {
            (location, spec.schedule): spec.work_job
            for spec in catalog.specs if spec.work_job is not None
        }
        self._together: _Latest[Mapping[tuple[str, str], int]] = _Latest(1800)
        self._host_now: _Latest[OpsLiveServer | None] = _Latest(5, keep=30)
        self._planned: _Server | None = None
        self._outlook: _Outlook | None = None
        self._desk = _Desk()
        self._looking: asyncio.Task[None] | None = None
        self._looking_for: tuple[object, ...] = ()
        self._failed: tuple[tuple[object, ...], float] | None = None
        """겹침을 세지 못한 일정과, 다시 셀 때."""
        self._preparing: asyncio.Task[None] | None = None
        self._easing: asyncio.Task[None] | None = None
        self._night: asyncio.Task[None] | None = None
        self._opened = -math.inf
        """화면이 마지막으로 물은 때."""
        self._asked: dict[tuple[str, str, str], tuple[str, float]] = {}
        """계정, 창, 수집마다 마지막으로 고른 주기와 그때."""
        self._counts: dict[tuple[str, str], _Count] = {}
        """수집과 주기마다 창의 겹침을 센 것. 여러 사람이 함께 물어도 하나다."""
        self._advice: dict[str, tuple[_Outlook, asyncio.Task[int | None]]] = {}
        """수집마다 추천 주기로 돌 때 많이 겹치는 회차 수. 상세를 열 때 센다."""

    def readers(self) -> dict[str, Callable[[OpsReadQuery], Awaitable[OpsReadResult]]]:
        """`OpsReaders(**console.readers(), ...)`로 넘긴다."""
        found = {
            "collections": self.read_list, "collection": self.read_detail,
            "collection_timeline": self.read_timeline, "collection_live": self.read_live,
            "collection_preview": self.read_preview,
        }
        assert found.keys() <= OpsReaders.__dataclass_fields__.keys()
        return {name: _timed(name, read) for name, read in found.items()}

    async def warm(self) -> None:
        """API가 뜰 때 뒤에서 한 번 부르면 첫 화면이 기다리지 않는다. 실패해도 오류를 내지 않는다.

        ``asyncio.create_task(console.warm())``처럼 부르고 돌려받은 task를 앱이 쥐고 있는다.
        기다리지는 않는다. 화면을 열 때 읽는 것과 같은 것을 미리 읽는다. 겹침을 셀 값까지 읽지
        못했으면 잠시 쉬고 몇 번 더 읽는다. 앱과 함께 뜨는 Dagster는 처음에 늦을 수 있다.
        """
        for pause in (*_WARM_AGAIN, None):
            try:
                server = await self._server_or_none()
                if server is not None:
                    await asyncio.gather(
                        self._last_runs(server), self._look(server), self._memory_history(),
                    )
                    if server.limit is not None:
                        return
            except Exception as error:  # noqa: BLE001 - 화면을 열 때 다시 읽는다.
                _LOG.warning("수집 화면의 값을 미리 읽지 못했습니다(%s).", type(error).__name__)
            if pause is not None:
                await asyncio.sleep(pause)

    # 읽기 재료 --------------------------------------------------------------------
    async def _db[T](self, work: Callable[[Connection], T]) -> T:
        with _step("db"):
            async with self._engine().begin() as conn:
                return await conn.run_sync(work)

    @staticmethod
    @asynccontextmanager
    async def _db_limit() -> AsyncIterator[None]:
        """DB가 연결을 주지 않거나 답하지 않아도 화면이 끝없이 기다리지 않는다."""
        try:
            async with asyncio.timeout(_DB_SECONDS):
                yield
        except TimeoutError:
            raise OpsReadError(503, "DATABASE_TIMEOUT") from None

    async def _settings(self) -> dict[str, ScheduleSetting]:
        return await self._db(lambda conn: read_settings(conn, self._table))

    def _cron(self, name: str, settings: Mapping[str, ScheduleSetting]) -> str:
        """코드 위치를 다시 읽으면 도는 주기. 저장한 값을 쓸 수 없으면 실을 때처럼 기본값이다."""
        default = self._defaults[name]
        cron, spec = effective_cron(settings.get(name), default), self._specs.get(name)
        if cron == default:
            return default
        if spec is None or stored_cron_problem(spec, cron, default_cron=default) is not None:
            return default
        return cron

    async def _server(self, *, wait: float | None = None) -> _Server:
        """``wait``는 읽어 둔 값이 없을 때 모두 합해 기다릴 초다. 일정은 `_ANSWER_SECONDS`보다 적게
        기다리지 않는다."""
        began = monotonic()
        with _step("schedules"):
            schedules = await self._schedules.need(
                self._read_schedules, wait=None if wait is None else max(wait, _ANSWER_SECONDS)
            )
        schedules = [self._with_regular(schedule) for schedule in schedules]
        if wait is not None:
            wait = max(0, began + wait - monotonic())
        # 아래 값은 겹침 계산에만 쓴다. 읽지 못해도 일정과 실행 기록은 보인다.
        with _step("run_seconds"):
            seconds, limits, together = await asyncio.gather(
                self._seconds.get(lambda: self._runs.seconds(
                    (item.location, item.job_name) for item in schedules
                ), wait=wait),
                self._limits.get(lambda: read_run_limits(self._graphql), wait=wait),
                self._together.get(self._read_together, wait=wait),
            )
        if seconds is None:
            seconds, limits = {}, None
        old = self._planned
        if old is None or (old.schedules, old.seconds, old.limits, old.together) != (
            schedules, seconds, limits, together
        ):
            self._planned = _Server(schedules, seconds, limits, together)
        assert self._planned is not None
        return self._planned

    # 겹치는 빈도 ------------------------------------------------------------------
    async def _look(self, server: _Server | None, *, wait: float = 3) -> _Outlook | None:
        """켜진 수집의 예상. 계산이 길어 뒤에서 하고, 그동안 주기가 그대로면 앞의 답을 준다.
        줄 답이 없으면 ``wait``초까지 기다린다."""
        if server is None or server.limit is None:
            return None
        day = _midnight(self._now())
        asked = _asked(server)
        old = self._usable(server)
        if old is None or old.day != day or old.world is None or not old.fits(server):
            looking = self._looking
            if looking is None and self._gave_up(asked):
                return self._usable(server)
            if looking is None or self._looking_for != asked:
                if looking is not None:
                    looking.cancel()
                self._looking_for = asked
                why = self._why(server, old, day)
                # 옛 자료와 새 자료를 함께 들고 있지 않는다. 목록에 보일 답은 남긴다.
                if old is not None:
                    self._outlook = replace(old, world=None, _answers={}, _later={})
                else:
                    self._outlook = None
                for task in (self._easing, *(task for _, task in self._advice.values())):
                    if task is not None:
                        task.cancel()
                self._advice.clear()
                looking = self._looking = asyncio.create_task(
                    self._look_ahead(server, day, why)
                )
            if old is None:
                with _step("overlap"):
                    await asyncio.wait({looking}, timeout=wait)
        return self._usable(server)

    def _why(self, server: _Server, old: _Outlook | None, day: datetime) -> str:
        """겹침을 다시 세는 까닭. 로그에 남긴다."""
        if old is not None:
            return "날이 바뀜" if old.day != day else "기록이 모자란 수집에 새 기록이 생김"
        if self._outlook is None:
            return "세어 둔 것이 없음"
        was, now = self._outlook.server, server
        if was.limits != now.limits:
            return "동시 실행 제한이 바뀜"
        before, after = dict(_asked_crons(was)), dict(_asked_crons(now))
        names = sorted(
            name for (_, name) in {
                key for key in before.keys() | after.keys() if before.get(key) != after.get(key)
            }
        )
        return f"켜진 일정이 바뀜({', '.join(names[:5])}{' 등' if len(names) > 5 else ''})"

    def _gave_up(self, asked: tuple[object, ...]) -> bool:
        """이 일정의 겹침을 세다가 실패했고 아직 다시 셀 때가 아니다."""
        return (
            self._failed is not None and self._failed[0] == asked
            and monotonic() < self._failed[1]
        )

    def _counting(self, server: _Server | None, outlook: _Outlook | None) -> bool:
        """겹침을 아직 세고 있다. 읽거나 세다가 실패했으면 거짓이다."""
        if server is None:
            return not self._schedules.failed
        if outlook is not None:
            return False
        if server.limit is None:
            return not (self._seconds.failed or self._limits.failed)
        return self._failed is None or self._failed[0] != _asked(server)

    def _reading_together(self, server: _Server | None) -> bool:
        """최근 실제로 함께 돈 수를 아직 읽고 있다. 읽다가 실패했으면 거짓이다."""
        return server is not None and server.together is None and not self._together.failed

    async def _prepare(self) -> None:
        """목록이 기다리지 않은 값을 뒤에서 마저 읽고 겹침을 세기 시작한다."""
        server = await self._server_or_none()
        if server is not None:
            await self._look(server, wait=0)

    async def _known(
        self, server: _Server | None, stale: Callable[[], bool]
    ) -> tuple[_Server | None, _Outlook | None]:
        """창에서 쓸 일정과 예상. 처음 세는 중이면 따로 또 세지 않고 끝나기를 기다린다.

        어제 센 답은 기간이 어긋나 다른 수집이 늦는 날을 견줄 수 없으므로 오늘 것을 기다린다.
        """
        outlook = None
        for _ in range(3):
            outlook = await self._look(server)
            if server is None or server.limit is None or self._ready(outlook) or stale():
                break
            if self._looking is not None:
                with _step("overlap"):
                    await asyncio.wait({self._looking})
            outlook = self._usable(server)
            if self._ready(outlook) or stale():
                break
            newer = await self._server_or_none()
            if newer is None or _asked(newer) == _asked(server):
                break  # 세지 못했다. 창에서 따로 센다.
            server = newer  # 세는 동안 일정이나 제한이 바뀌었다. 바뀐 것으로 답한다.
        return server, outlook

    def _ready(self, outlook: _Outlook | None) -> TypeGuard[_Outlook]:
        """창에서 쓸 수 있다. 목록에만 쓰는 답이면 거짓이다."""
        return (
            outlook is not None and outlook.world is not None
            and outlook.day == _midnight(self._now())
        )

    def _usable(self, server: _Server) -> _Outlook | None:
        """켜진 수집의 주기와 동시 실행 제한이 그대로인 앞의 답."""
        found = self._outlook
        return found if found is not None and _asked(found.server) == _asked(server) else None

    def _sketch(self, server: _Server, now: datetime, stop: Callable[[], bool]) -> _Outlook:
        """뒤의 계산이 실패했을 때 창에서 쓸 것. 목록에는 쓰지 않는다."""
        world = server.world(_midnight(now) + _DAY, self._location, stop)
        return _Outlook(server, _midnight(now), world, dict(world.found))

    async def _look_ahead(self, server: _Server, day: datetime, why: str) -> None:
        now, began, used = self._now(), monotonic(), process_time()
        end = "실패"
        try:
            # 오래 열지 않았거나 밤이면 읽어 둔 기록이 묵었다. 새로 읽는 것을 기다린다.
            await self._seconds.settle(_RECORD_SECONDS)
            newer = await self._server(wait=0)
            if _asked(newer) == _asked(server):
                server = newer
            world, found, rough = await self._desk.run(
                lambda stop: self._forecast_all(server, now, stop), behind=True
            )
            self._outlook, self._failed, end = (
                _Outlook(server, day, world, found, rough), None, "끝남"
            )
            self._at_night(now)
        except asyncio.CancelledError:
            end = "그만둠"
            raise
        except Exception:
            _LOG.exception("수집이 겹치는 빈도를 계산하지 못했습니다.")
            self._failed = _asked(server), monotonic() + _RETRY_SECONDS
        finally:
            if self._looking is asyncio.current_task():
                self._looking = None
            # 하루 몇 번뿐이고, 화면이 느릴 때 까닭을 찾는 데 쓴다.
            _LOG.warning(
                "겹침을 다시 셌습니다: %s, 수집 %d개, %s, %.1f초(이 프로세스의 CPU %.1f초)",
                why, len(server.jobs), end, monotonic() - began, process_time() - used,
            )

    def _at_night(self, now: datetime) -> None:
        """날이 바뀌면 화면을 열기 전에 미리 센다. 자정의 긴 수집과 새벽 백업이 끝난 뒤이고, 앱마다
        20분 안에서 어긋난다. 요즘 아무도 열지 않은 화면은 열 때 센다."""
        if self._night is not None:
            self._night.cancel()
        at = _midnight(now) + _DAY + _NIGHT + timedelta(
            seconds=crc32(self._location.encode()) % 1200
        )
        wait = (at - now).total_seconds()

        async def later() -> None:
            await asyncio.sleep(wait)
            self._night = None  # 아래에서 다시 세면 새로 만든다.
            if monotonic() - self._opened > _UNUSED_SECONDS:
                return
            try:
                await self._prepare()
            except Exception as error:  # noqa: BLE001 - 화면을 열 때 센다.
                _LOG.warning("겹침을 미리 세지 못했습니다(%s).", type(error).__name__)

        self._night = asyncio.create_task(later())

    def _forecast_all(
        self, server: _Server, now: datetime, stop: Callable[[], bool]
    ) -> tuple[World, dict[tuple[str, str], Forecast], dict[str, list[CrowdedRun]]]:
        world = server.world(_midnight(now) + _DAY, self._location, stop)
        found = dict(world.found)
        # 다음 7일에 돌지 않는 이 앱의 수집은 다음에 도는 날부터 본다.
        idle: dict[tuple[datetime, int], list[tuple[str, str]]] = {}
        for job in server.jobs:
            if job.app == self._location and job.key not in found and _enough(job):
                start, days = _window(job.cron, now)
                if start != _midnight(now) + _DAY:
                    idle.setdefault((start, days), []).append(job.key)
        for (start, days), keys in idle.items():
            found |= server.forecast(server.jobs, start, days, keys, stop=stop)
        rough = {}
        for job in server.jobs:
            if job.app == self._location and job.name in self._specs and not _enough(job):
                if stop():
                    raise ForecastStopped
                rough[job.name] = self._crowded(server, job.name, _run_day(job.cron, now))
        return world, found, rough

    async def _count_advice(self, outlook: _Outlook, spec: CollectionSpec) -> int | None:
        """추천 주기로 돌 때 많이 겹치는 회차 수."""
        key = (self._location, spec.schedule)
        job = next((job for job in outlook.server.jobs if job.key == key), None)
        if job is None or _too_short(job):
            return 0
        now = self._now()
        seen, _ = await self._desk.run(partial(
            outlook.change, replace(job, cron=self._advised(spec)), now
        ))
        return len(_clock(seen)) if seen is not None else 0

    def _advised(self, spec: CollectionSpec) -> str:
        cron = cron_key(spec.recommended.cron)
        return self._regular(spec, cron) or cron

    async def _read_schedules(self) -> list[LoadedSchedule]:
        return await read_schedules(self._graphql, work_jobs=self._work_jobs)

    async def _read_together(self) -> Mapping[tuple[str, str], int]:
        return await asyncio.to_thread(most_together, await self._runs.history())

    async def _server_or_none(self, *, wait: float | None = None) -> _Server | None:
        try:
            return await self._server(wait=wait)
        except GraphQLShapeError:
            raise
        except Exception as error:  # noqa: BLE001 - Dagster가 멈춰도 설명과 기록은 보인다.
            if not self._schedules.failed:  # 아직 읽고 있다.
                return None
            _LOG.warning("Dagster 일정을 읽지 못했습니다(%s).", type(error).__name__)
            return None

    def _regular(self, spec: CollectionSpec, cron: str) -> str | None:
        """기본 주기로 돌 때만 정기 시각이 따로 있다."""
        if spec.regular_cron is None or cron != self._defaults[spec.schedule]:
            return None
        return cron_key(spec.regular_cron)

    def _shown(self, spec: CollectionSpec, cron: str) -> str:
        """화면에 실행으로 보일 시각. 때만 확인하는 일정은 실제로 일하는 시각이다."""
        return (self._regular(spec, cron) if spec.work_job else None) or cron

    def _with_regular(self, schedule: LoadedSchedule) -> LoadedSchedule:
        """설명에 적은 정기 시각. 일정에 metadata를 싣지 않은 앱에서도 자기 화면은 맞게 센다."""
        spec = self._specs.get(schedule.name) if schedule.location == self._location else None
        return schedule if spec is None else replace(
            schedule, regular_cron=self._regular(spec, schedule.cron)
        )

    def _label(self, server: _Server, key: tuple[str, str]) -> str:
        location, name = key
        if location == self._location and name in self._specs:
            return self._specs[name].label
        found = server.find(location, name)
        return (found.label if found else None) or name

    async def _blocks(self) -> Mapping[str, str]:
        with _step("policy"):
            return await self._policy() if self._policy is not None else {}

    def _spec(self, name: str) -> CollectionSpec:
        spec = self._specs.get(name)
        if spec is None or name not in self._defaults:
            raise OpsReadError(404, "NOT_FOUND")
        return spec

    # 목록과 상세 ------------------------------------------------------------------
    def _item(
        self,
        spec: CollectionSpec,
        *,
        caller: ActionAccess,
        settings: Mapping[str, ScheduleSetting],
        server: _Server | None,
        last: Mapping[str, dict[str, Any]],
        loads: Mapping[str, Sequence[Mapping[str, Any]]],
        since: datetime | None,
        blocks: Mapping[str, str],
        now: datetime,
        outlook: _Outlook | None,
        counting: bool,
        here: bool,
        reading: bool,
    ) -> OpsCollection:
        name = spec.schedule
        setting, default = settings.get(name), self._defaults[name]
        loaded = server.find(self._location, name) if server else None
        saved = self._cron(name, settings)
        # 화면의 "지금"은 실제로 도는 주기다. 저장했지만 반영 전이면 applied가 거짓이다.
        cron = loaded.cron if loaded else saved
        enabled = loaded.running if loaded else None
        following = _next_fire(self._shown(spec, cron), now) if enabled else None
        missing: Literal["not_registered", "unread"] | None = None
        if loaded is None:
            # 앱의 일정이 하나도 없으면 코드 위치가 아직 실리지 않은 것이다.
            here = server is not None and any(
                s.location == self._location for s in server.schedules
            )
            missing = "not_registered" if here else "unread"
        today = now.date()
        recommended = cron_key(spec.recommended.cron)
        cadence: Any = spec.cadence.mode if spec.cadence else None
        run = last.get(loaded.job_name) if loaded else None
        rows = [_load(row) for row in loads.get(loaded.job_name, ())] if loaded else []
        problem = blocks.get(name)
        if problem is None and loaded is not None and loaded.source == "invalid":
            problem = "저장한 주기를 쓸 수 없어 기본값으로 돌고 있습니다."
        if problem is None and setting is not None and setting.cron is not None:
            if setting.base_cron != default:
                now_default = cron_said(spec, default)
                problem = f"주기를 바꾼 뒤 코드의 기본값이 바뀌었습니다: {now_default}"
        crowded_runs = crowd = often = together = None
        pending, together_pending = reading, False
        regular = self._regular(spec, cron)
        if server is not None and loaded is not None and enabled:
            if server.limit is not None and not loaded.uncounted:
                crowded_runs, crowd, often = self._overlap(
                    server, name, regular or cron, now, outlook, here=here
                )
            pending |= crowded_runs is None and counting and not loaded.uncounted
            if server.together is not None:
                together = server.together.get((self._location, loaded.job_name))
            together_pending = self._reading_together(server)
        reason = "SCHEDULE_LOCKED" if locked_reason(spec) else (
            "COLLECTION_POLICY_OFF" if name in blocks else None
        )
        actions = []
        if self._applier is not None:
            actions = caller.allowed("schedule.set_cron", reason)
            if setting is not None and setting.cron is not None:
                # 되돌리기는 잠근 일정에도 되지만, 꺼 둔 자료는 저장할 때와 같이 막는다.
                off = "COLLECTION_POLICY_OFF" if name in blocks else None
                actions = [*actions, *caller.allowed("schedule.clear_cron", off)]
        return OpsCollection(
            schedule=name, label=spec.label, kind=spec.kind, kind_label=KINDS[spec.kind],
            provides=spec.provides,
            current=OpsCronView.model_validate(cron_view(spec, cron, today=today)),
            default=OpsCronView.model_validate(cron_view(spec, default, today=today)),
            recommended=OpsRecommendedCron.model_validate({
                **cron_view(spec, recommended, today=today),
                "reason": spec.recommended.reason,
                "decided_by_owner": spec.recommended.decided_by_owner,
            }),
            matches_recommended=cron == recommended,
            seasonal=bool(describe_seasons(cron)), cadence=cadence, enabled=enabled,
            next_run_at=_aware(following) if following else None,
            next_run_may_skip=bool(
                following and (
                    (loaded is not None and loaded.uncounted)
                    or _may_skip(cadence, cron, following, regular)
                )
            ),
            next_run_missing=missing,
            last_run=_last_run(run) if run else None,
            last_load=_load_model(rows[0], rows[1:]) if rows else None,
            last_run_unmeasured=_unmeasured(run, rows, since, now),
            crowded_runs=crowded_runs, overlap_pending=pending, crowd=crowd, often=often,
            recent_together=together, recent_together_pending=together_pending,
            edit=OpsCollectionEdit(
                editable=sorted(spec.edit.editable),  # type: ignore[arg-type]
                locked_reason=locked_reason(spec),
                min_interval_seconds=_seconds(spec.edit.min_interval),
                max_interval_seconds=_seconds(spec.edit.max_interval),
            ),
            revision=setting.revision if setting else 0,
            applied=matches_setting(loaded, setting, default) and (
                setting is None or (setting.applied and setting.applied_cron == cron)
            ),
            problem=problem, allowed_actions=actions,
        )

    def _overlap(
        self, server: _Server, name: str, cron: str, now: datetime, outlook: _Outlook | None,
        *, here: bool,
    ) -> tuple[int | None, OpsCollectionCrowd | None, OpsCollectionOften | None]:
        """많이 겹치는 회차 수, 그 내용, 빈도. 기록이 모자라면 평소 시간으로 하루를 한 번 계산하고,
        아직 뒤에서 계산하고 있으면 비운다. ``here``면 하루의 계산은 여기서 바로 한다."""
        key = (self._location, name)
        job = next((job for job in server.jobs if job.key == key), None)
        if job is None:  # 시간대가 다르거나 cron을 해석하지 못해 셀 수 없다.
            return None, None, None
        often = OpsCollectionOften(text=None, runs=len(job.samples), needed=NEEDED_RUNS)
        if not _enough(job):
            crowded = outlook.rough.get(name) if outlook is not None else None
            if crowded is None:
                if outlook is None and not here:
                    return None, None, None
                crowded = self._crowded(server, name, _run_day(cron, now))
            return len(crowded), self._crowd(server, crowded) if crowded else None, often
        if outlook is None:
            return None, None, None
        found = outlook.found.get(key)
        if found is None or _too_short(job) or not (at := _clock(found)):
            return 0, None, often
        often.text = found.text
        return len(at), OpsCollectionCrowd(
            at=at, together=found.together, others=[self._label(server, k) for k in found.others],
        ), often

    def _crowded(
        self, server: _Server, name: str, day: datetime, runs: Sequence[PlannedRun] | None = None,
        spare: Callable[[datetime, datetime], int | None] | None = None,
        span: timedelta = _DAY, memory_only: bool = False,
    ) -> list[CrowdedRun]:
        key = (self._location, name)
        found = crowded_runs(
            server.plan(day, key) if runs is None else runs, key,
            limit=None if memory_only else server.limit,
            **({} if spare is None else {"spare": spare}),
        )
        return [run for run in found if day <= run.fire < day + span]

    def _crowd(self, server: _Server, runs: Sequence[CrowdedRun]) -> OpsCollectionCrowd:
        worst = max(runs, key=lambda run: run.together)
        return OpsCollectionCrowd(
            at=[_hhmm(run.fire) for run in runs], together=worst.together,
            others=[self._label(server, key) for key in worst.others],
        )

    def _recorded(
        self, conn: Connection,
    ) -> tuple[dict[str, list[Mapping[str, Any]]], datetime | None]:
        """작업마다 최근 부하 기록과, 재기 시작한 때."""
        return recent_loads_by_job(conn, self._loads), measuring_since(conn, self._loads)

    async def _items(
        self, caller: ActionAccess, specs: Sequence[CollectionSpec], *, alone: bool = False,
    ) -> tuple[list[OpsCollection], _Server | None, dict[str, ScheduleSetting]]:
        """``alone``은 수집 하나의 상세다. 목록은 겹침을 기다리지 않고 세는 중이라고 적는다."""
        began = self._opened = monotonic()
        wait = _ANSWER_SECONDS if alone else 0
        async with self._db_limit():
            settings, server, blocks, (loads, since) = await asyncio.gather(
                self._settings(), self._server_or_none(wait=wait), self._blocks(),
                self._db(self._recorded),
            )
        last: Mapping[str, dict[str, Any]] | None = {}
        outlook = None
        if server is not None:
            left = max(0, began + _ANSWER_SECONDS - monotonic())
            last, outlook = await asyncio.gather(
                self._last_runs(server, wait=left),
                self._look(server, wait=left if alone else 0),
            )
        if (server is None or server.limit is None) and (
            self._preparing is None or self._preparing.done()
        ):
            self._preparing = asyncio.create_task(self._prepare())
        counting = self._counting(server, outlook)
        # 최근 실행을 아직 읽고 있으면 화면이 다시 읽게 한다.
        reading = last is None or (server is None and counting)
        now = self._now()

        def build() -> list[OpsCollection]:
            return [
                self._item(spec, caller=caller, settings=settings, server=server, last=last or {},
                           loads=loads, since=since, blocks=blocks, now=now, outlook=outlook,
                           counting=counting, here=alone or not counting, reading=reading)
                for spec in specs
            ]

        with _step("build"), self._desk.first():
            return await asyncio.to_thread(build), server, settings

    async def _last_runs(
        self, server: _Server, *, wait: float | None = None,
    ) -> Mapping[str, dict[str, Any]] | None:
        """``None``이면 ``wait``초 안에 다 읽지 못했다. 뒤에서 마저 읽는다."""
        try:
            with _step("last_runs"):
                return await self._last.need(lambda: self._read_last(server), wait=wait)
        except GraphQLShapeError:
            raise
        except Exception as error:  # noqa: BLE001 - 최근 실행만 비운다.
            if not self._last.failed:
                return None
            _LOG.warning("최근 실행을 읽지 못했습니다(%s).", type(error).__name__)
            return {}

    async def _read_last(self, server: _Server) -> dict[str, dict[str, Any]]:
        """이 앱의 작업마다 마지막 실행. 일정이 없는 감지기 수집의 작업도 읽는다."""
        found = await self._runs.last({
            *((s.location, s.job_name) for s in server.schedules if s.location == self._location),
            *((self._location, spec.job) for spec in self._catalog.sensors),
        })
        return {job: run for (_, job), run in found.items()}

    # 감지기 수집 --------------------------------------------------------------------
    async def _sensor_items(self, specs: Sequence[SensorCollection]) -> list[OpsCollection]:
        """감지기로 도는 수집. 정해진 시각이 없어 다음 회차와 겹침을 말하지 않는다."""
        if not specs:
            return []
        began = monotonic()
        async with self._db_limit():
            server, (loads, since), on, *targets = await asyncio.gather(
                self._server_or_none(wait=0), self._db(self._recorded),
                self._sensors_on.get(
                    lambda: read_sensors(self._graphql, location=self._location),
                    wait=_ANSWER_SECONDS,
                ),
                *(self._targets_of(spec.name) for spec in specs),
            )
        now = self._now()
        last: Mapping[str, dict[str, Any]] | None = {}
        if server is not None:
            last = await self._last_runs(
                server, wait=max(0, began + _ANSWER_SECONDS - monotonic())
            )
        reading = last is None or (server is None and not self._schedules.failed) or (
            on is None and not self._sensors_on.failed
        ) or any(
            found is None and spec.name in self._targets
            and not self._targets_now[spec.name].failed
            for spec, found in zip(specs, targets, strict=True)
        )
        together = server.together if server is not None else None
        return [
            _sensor_item(
                spec, found, unread=spec.name in self._targets and found is None,
                enabled=(on or {}).get(spec.sensor), run=(last or {}).get(spec.job), now=now,
                since=since,
                loads=[_load(row) for row in loads.get(spec.job, ())],
                together=(together or {}).get((self._location, spec.job)),
                together_pending=reading or self._reading_together(server),
            )
            for spec, found in zip(specs, targets, strict=True)
        ]

    async def _calls(self, name: str) -> int | None:
        """어제 호출 수. 앱의 함수가 늦으면 비운다."""
        if self._calls_yesterday is None:
            return None
        try:
            async with asyncio.timeout(_CALLS_SECONDS):
                return await self._calls_yesterday(name)
        except TimeoutError:
            _LOG.warning("%s의 어제 호출 수를 제때 읽지 못했습니다.", name)
            return None

    async def _targets_of(self, name: str) -> CollectionTargets | None:
        latest = self._targets_now.get(name)
        if latest is None:
            return None
        return await latest.get(partial(self._read_targets, name), wait=_ANSWER_SECONDS)

    async def _read_targets(self, name: str) -> CollectionTargets:
        found = await self._targets[name]()
        if not isinstance(found, CollectionTargets):
            raise TypeError("targets의 함수는 CollectionTargets를 돌려줘야 합니다.")
        if found.next_check_at is not None and found.next_check_at.utcoffset() is None:
            _LOG.warning("%s의 next_check_at에 시간대가 없어 확인 시각을 비웁니다.", name)
            return replace(found, next_check_at=None)
        return found

    # 앱의 프로세스 안에서 도는 수집 ------------------------------------------------------
    async def _loop_state(self, name: str) -> LoopState | None:
        async def read() -> LoopState:
            found = await self._loop_readers[name]()
            if not isinstance(found, LoopState):
                raise TypeError("loops의 함수는 LoopState를 돌려줘야 합니다.")
            return found

        return await self._loops_now[name].get(read, wait=_ANSWER_SECONDS)

    async def _loop_items(self) -> list[OpsCollection]:
        """Dagster를 읽지 않는다. Dagster가 멈춰도 보인다."""
        states = await asyncio.gather(*(self._loop_state(name) for name in self._loops))
        items = [
            _loop_item(spec, state)
            for spec, state in zip(self._loops.values(), states, strict=True)
        ]
        for item, state in zip(items, states, strict=True):
            item.overlap_pending = state is None and not self._loops_now[item.schedule].failed
        return items

    async def _loop_detail(self, spec: LoopCollection) -> OpsReadResult:
        state = await self._loop_state(spec.name)
        calls = await self._calls(spec.name)
        return OpsReadResult(OpsCollectionDetail(
            collection=_loop_item(spec, state),
            about=OpsCollectionAbout.model_validate(spec_payload(spec)),
            calls_yesterday=calls, recommended_crowded_runs=None, loads=[], usual=[], changes=[],
            loop_runs=_loop_runs(state)[:30],
        ))

    async def read_list(self, query: OpsReadQuery) -> OpsReadResult:
        specs = [spec for spec in self._catalog.specs if spec.schedule in self._defaults]
        with self._desk.first():  # 목록이 기다리지 않는 뒤의 계산은 비켜 둔다.
            (items, _, _), sensors, loops = await asyncio.gather(
                self._items(self._access(query.principal), specs),
                self._sensor_items(self._catalog.sensors), self._loop_items(),
            )
            return OpsReadResult(OpsCollectionList(items=[*items, *sensors, *loops]))

    async def read_detail(self, query: OpsReadQuery) -> OpsReadResult:
        name = query.path["schedule"]
        if (loop := self._loops.get(name)) is not None:
            return await self._loop_detail(loop)
        if (sensor := self._sensors.get(name)) is not None:
            [item] = await self._sensor_items([sensor])
            return await self._detail(name, item, spec_payload(sensor), sensor.job)
        spec = self._spec(name)
        caller = self._access(query.principal)
        [item], server, _ = await self._items(caller, [spec], alone=True)
        loaded = server.find(self._location, name) if server else None
        advice, waiting = None, False
        if (
            server is not None and server.limit is not None
            and loaded and loaded.running and not loaded.uncounted
        ):
            advice, waiting = await self._recommended_crowd(server, spec, item)
        return await self._detail(
            name, item, spec_payload(spec), loaded.job_name if loaded else None, advice,
            await self._changes(name), waiting,
        )

    async def _detail(
        self, name: str, item: OpsCollection, about: Mapping[str, object], job: str | None,
        advice: int | None = None, changes: Sequence[OpsCollectionChange] = (),
        advice_pending: bool = False,
    ) -> OpsReadResult:
        rows: list[dict[str, Any]] = []
        if job is not None:
            rows = [_load(row) for row in await self._db(
                lambda conn: recent_loads(conn, self._loads, job, limit=60)
            )]
        usual = []
        # 마지막 실행이 기준을 스스로 올리지 않게 그 앞의 실행만 쓴다.
        for column in ("seconds", "peak_rss_bytes"):
            if found := usual_range([row[column] for row in rows[1:31]]):
                usual.append(OpsCollectionUsual(
                    field=column, typical=found.typical, high=found.high
                ))
        together: Mapping[str, int] = {}
        try:
            together = await read_together(self._graphql, {
                row["run_id"]: (row["started_at"].timestamp(), row["sampled_at"].timestamp())
                for row in rows[:15]
            })
        except Exception as error:  # noqa: BLE001 - 함께 돈 수만 비운다.
            _LOG.warning("함께 돈 실행을 읽지 못했습니다(%s).", type(error).__name__)
        calls = await self._calls(name)
        return OpsReadResult(OpsCollectionDetail(
            collection=item, about=OpsCollectionAbout.model_validate(about),
            calls_yesterday=calls, recommended_crowded_runs=advice,
            recommended_pending=advice_pending,
            loads=[
                _load_model(row, rows[i + 1 : i + 31], together.get(row["run_id"]))
                for i, row in enumerate(rows[:30])
            ],
            usual=usual, changes=list(changes),
        ))

    async def _recommended_crowd(
        self, server: _Server, spec: CollectionSpec, item: OpsCollection
    ) -> tuple[int | None, bool]:
        """추천 주기로 돌 때 많이 겹치는 회차 수와, 아직 세고 있는지. 목록과 같은 방식으로 센다."""
        if item.matches_recommended:
            return item.crowded_runs, False
        name = spec.schedule
        if item.often is not None and item.often.runs >= item.often.needed:
            outlook = self._usable(server)
            if not self._ready(outlook):
                return None, self._counting(server, None) and self._looking is not None
            known = self._advice.get(name)
            if known is None or known[0] is not outlook:
                known = self._advice[name] = (
                    outlook, asyncio.create_task(self._count_advice(outlook, spec))
                )
            task = known[1]
            await asyncio.wait({task}, timeout=_ANSWER_SECONDS / 2)
            if not task.done():
                return None, True
            if task.cancelled() or (error := task.exception()) is not None:
                if self._advice.get(name) is known:
                    del self._advice[name]  # 다음에 열면 다시 센다.
                if known[0] is outlook and not task.cancelled():
                    _LOG.warning("추천 주기의 겹침을 세지 못했습니다(%s).", type(error).__name__)
                return None, task.cancelled()  # 취소는 다시 세기 시작했을 때뿐이다.
            return task.result(), False
        if item.often is None and item.overlap_pending:
            return None, True

        def count() -> int:
            cron = self._advised(spec)
            key, day = (self._location, name), _run_day(cron, self._now())
            runs = server.near(with_cron(server.jobs, key, cron), day, key)
            return len(self._crowded(server, name, day, runs))

        return await asyncio.to_thread(count), False

    async def _changes(self, schedule: str) -> list[OpsCollectionChange]:
        if self._audit is None:
            return []
        records, _ = await self._audit.list_for_target(
            "schedule", schedule, allowed_actions=frozenset(COLLECTION_ACTIONS), limit=20
        )
        spec, found = self._specs[schedule], []
        for record in records:
            if record.result != "accepted":
                continue
            effect = record.effect or {}

            def said(side: str, effect: Mapping[str, Any] = effect) -> str | None:
                try:
                    return cron_said(spec, effect[f"{side}_cron"])
                except (KeyError, ValueError):
                    return effect.get(side)

            found.append(OpsCollectionChange(
                at=record.created_at, actor=effect.get("actor_name") or record.actor,
                reason=record.reason, before=said("before"), after=said("after"),
                applied=effect.get("applied"), overlap=effect.get("overlap"),
            ))
        return found

    # 시간표 -----------------------------------------------------------------------
    def _row(
        self, server: _Server, schedule: LoadedSchedule, cron: str, day: datetime, now: datetime,
        cadence: str | None = None,
    ) -> OpsTimelineRow:
        own = schedule.location == self._location
        spec = self._specs.get(schedule.name) if own else None
        if spec is not None and spec.cadence is not None:
            cadence = spec.cadence.mode
        cadence = cadence or schedule.cadence
        mode: Any = cadence if cadence in ("retry", "resume", "check") else None
        usual = usual_seconds(schedule, server.seconds)
        if schedule.uncounted and schedule.only_checks:
            usual = RunSeconds(0, 0)  # 확인만 하는 때라 표시만 남긴다.
        regular = self._regular(spec, cron) if spec else schedule.regular_cron
        if schedule.only_checks and regular is not None:
            cron, regular = regular, None
        label = (spec.label if spec else schedule.label) or schedule.name
        if spec is None and "regular_cron" in schedule.unreadable:
            label += " (정기 시각을 읽지 못함)"
        fires = cron_fires(cron, day, day + _DAY)
        following = None if fires else _next_fire(cron, max(day, now))
        return OpsTimelineRow(
            app=self._labels.get(schedule.location, schedule.location), own=own,
            schedule=schedule.name,
            label=label,
            seasonal=bool(describe_seasons(cron)), cadence=mode,
            typical_seconds=usual.typical, long_seconds=usual.long,
            runs=[
                OpsTimelineRun(
                    start=_aware(fire),
                    may_skip=schedule.uncounted or _may_skip(mode, cron, fire, regular),
                )
                for fire in fires
            ],
            next_run_at=_aware(following) if following else None,
        )

    def _timeline(
        self, server: _Server, runs: Sequence[PlannedRun], rows: list[OpsTimelineRow],
        day: datetime, now: datetime,
    ) -> OpsCollectionTimeline:
        return OpsCollectionTimeline(
            start=_aware(day), end=_aware(day + _DAY), now=_aware(now), crowd_limit=server.limit,
            recent_max=max(server.together.values(), default=None) if server.together else None,
            rows=rows,
            counts=[
                OpsTimelineCount(start=_aware(start), end=_aware(end), count=count)
                for start, end, count in busy_periods(
                    runs, day, day + _DAY, limit=server.limit
                )
            ],
            missing=sorted(item.label or item.name for item in server.skipped),
        )

    async def read_timeline(self, _query: OpsReadQuery) -> OpsReadResult:
        server = await self._server_or_none()
        if server is None:
            raise OpsReadError(503, "DAGSTER_UNAVAILABLE")
        now = self._now()
        day = _midnight(now)
        order = {spec.schedule: i for i, spec in enumerate(self._catalog.specs)}
        skipped = {(s.location, s.name) for s in server.skipped}
        shown = sorted(
            (s for s in server.schedules if s.running and (s.location, s.name) not in skipped),
            key=lambda s: (
                s.location != self._location, s.location,
                order.get(s.name, len(order)) if s.location == self._location else 0, s.name,
            ),
        )

        def build() -> OpsCollectionTimeline:
            rows = [self._row(server, s, s.cron, day, now) for s in shown]
            # 다른 앱의 수집은 겹침을 보려고 넣으므로 오늘 도는 것만 둔다.
            rows = [row for row in rows if row.own or row.runs]
            return self._timeline(server, server.plan(day), rows, day, now)

        with _step("build"):
            timeline = await asyncio.to_thread(build)
        states = await asyncio.gather(*(self._loop_state(name) for name in self._loops))
        timeline.loops = [
            OpsTimelineLoop(
                schedule=spec.name, label=spec.label, enabled=state.enabled if state else None,
                interval_seconds=int(_loop_interval(spec, state).total_seconds()),
            )
            for spec, state in zip(self._loops.values(), states, strict=True)
        ]
        return OpsReadResult(timeline)

    # 미리 보기 --------------------------------------------------------------------
    def _checked(
        self, spec: CollectionSpec, cron: str, settings: Mapping[str, ScheduleSetting],
        blocks: Mapping[str, str], budgets: Mapping[str, int], *, restoring: bool = False,
    ) -> list[OpsScheduleIssue]:
        current = {name: self._cron(name, settings) for name in self._defaults}
        found = check_change(
            spec, cron, default_cron=self._defaults[spec.schedule], current=current,
            specs=self._catalog.specs, budgets=budgets,
            policy_block=blocks.get(spec.schedule), restoring=restoring,
        )
        return [OpsScheduleIssue(code=item.code, message=item.message) for item in found]

    async def read_preview(self, query: OpsReadQuery) -> OpsReadResult:
        """막는 이유와 시각은 바로 답하고, 겹침은 조금만 기다린다. 다 세지 못했으면 뒤에서 마저 세고
        ``overlap``을 ``pending``으로 답한다. 화면이 다시 물으면 다 센 답을 준다."""
        if query.path["schedule"] in self._sensors.keys() | self._loops.keys():
            raise OpsReadError(409, "NOT_A_SCHEDULE")
        spec = self._spec(query.path["schedule"])
        name, default = spec.schedule, self._defaults[spec.schedule]
        asked, window = query.query.get("cron", []), query.query.get("window", [])
        if (
            len(asked) > 1 or query.query.keys() - {"cron", "window"}
            or any(len(c) > 500 for c in asked)
            or len(window) > 1 or not all(_WINDOW.fullmatch(item) for item in window)
        ):
            raise OpsReadError(422, "INVALID_QUERY")
        after = _asked_cron(asked[0]) if asked else default
        if after is None:
            raise OpsReadError(422, "PARAM_INVALID_CRON")
        began = self._opened = monotonic()
        # 같은 계정이 창을 둘 열고 다른 주기를 봐도 서로 끊지 않는다.
        who = self._access(query.principal).actor, *(window or [""]), name
        self._asked = {
            key: item for key, item in self._asked.items() if began - item[1] < _LEFT_SECONDS
        }
        old, _ = self._asked.get(who, (after, 0))
        if old != after and (count := self._counts.get((name, old))) is not None:
            count.askers.discard(who)
        self._asked[who] = mine = after, began
        async with self._db_limit():
            with _step("schedules"):
                settings, blocks, schedules = await asyncio.gather(
                    self._settings(), self._blocks(),
                    self._schedules.get(self._read_schedules, wait=_ANSWER_SECONDS),
                )
        loaded = next((
            self._with_regular(item) for item in schedules or ()
            if (item.location, item.name) == (self._location, name)
        ), None)
        with _step("build"), self._desk.first():
            result = await asyncio.to_thread(
                self._brief, spec, after, settings, blocks, self._budgets(), loaded, not asked
            )
        # 저장할 수 없는 주기는 겹침을 세지 않는다.
        if result.after is None or result.blockers:
            return OpsReadResult(result)
        # 앞의 값을 읽는 동안 같은 창에서 다른 주기를 골랐으면 세지 않는다.
        if self._asked.get(who, mine)[0] != after:
            raise OpsReadError(409, "SUPERSEDED")
        now_loaded = None if schedules is None else [self._with_regular(s) for s in schedules]
        count = self._counted(spec, after, who, now_loaded)
        with _step("overlap"):
            await asyncio.wait({count.task}, timeout=max(0, began + _ANSWER_SECONDS - monotonic()))
        # 화면이 끊은 요청도 서버에는 남는다. 같은 창에서 다른 주기를 골랐으면 앞의 것은 버린다.
        if self._asked.get(who, mine)[0] != after:
            raise OpsReadError(409, "SUPERSEDED")
        if count.waiting():
            result.overlap = "pending"
        elif (found := count.found()) is None:
            result.overlap = "failed"
        else:
            found.fill(result)
        return OpsReadResult(result)

    def _counted(
        self, spec: CollectionSpec, after: str, who: tuple[str, str, str],
        schedules: list[LoadedSchedule] | None,
    ) -> _Count:
        """그 주기의 겹침을 세는 일. 이미 세고 있거나 방금 셌으면 그것이다."""
        now = monotonic()
        self._forget_counts()
        key, day = (spec.schedule, after), _midnight(self._now())
        count = self._counts.get(key)
        if count is None or not count.holds(schedules, self._limits.last, day):
            count = self._counts[key] = _Count(day)
            count.task = asyncio.create_task(self._count(spec, after, count))
            # 아무도 다시 묻지 않은 계산의 예외를 asyncio가 오류로 남기지 않게 한다.
            count.task.add_done_callback(lambda task: task.cancelled() or task.exception())
        count.askers.add(who)
        count.asked = now
        return count

    def _ease(self, outlook: _Outlook, name: str) -> None:
        """창을 열어 둔 사람이 주기를 고르는 동안, 그 수집에 드는 계산을 뒤에서 해 둔다."""

        async def work() -> None:
            try:
                await self._desk.run(
                    partial(outlook.ready, (self._location, name)), behind=True
                )
            except ForecastStopped:
                pass
            except Exception as error:  # noqa: BLE001 - 다음에 물을 때 센다.
                _LOG.warning("겹침을 미리 세지 못했습니다(%s).", type(error).__name__)

        if self._easing is not None:
            self._easing.cancel()
        self._easing = asyncio.create_task(work())

    def _forget_counts(self) -> None:
        now = monotonic()
        for key, old in list(self._counts.items()):
            if old.expired(now):
                del self._counts[key]

    async def _count(self, spec: CollectionSpec, after: str, count: _Count) -> _Found | None:
        steps: dict[str, float] = {}
        token, began = _STEPS.set(steps), monotonic()
        try:
            async with asyncio.timeout(_COUNT_SECONDS):
                server, history = await asyncio.gather(
                    self._server_or_none(), self._memory_history()
                )
                # 아직 읽고 있으면 세지 못한 것이 아니다. 목록도 이때 세는 중이라고 적는다.
                while (
                    (server is None or server.limit is None) and self._counting(server, None)
                ) or (
                    self._history is not None and self._memory.last is None
                    and not self._memory.failed
                ):
                    if count.left():
                        raise ForecastStopped
                    await asyncio.sleep(_AGAIN_SECONDS)
                    server, history = await asyncio.gather(
                        self._server_or_none(), self._memory_history()
                    )
                server, outlook = await self._known(server, count.left)
                if server is None:
                    return None
                if count.left():
                    raise ForecastStopped
                # 기다리는 동안 일정이 바뀔 수 있다. 최종 일정에서 실제로 일하는 작업만 읽는다.
                loaded = server.find(self._location, spec.schedule)
                if loaded is None:
                    return None
                loads = [] if loaded.only_checks else await self._db(
                    lambda conn: recent_loads(conn, self._loads, loaded.job_name)
                )
                with _step("build"):
                    found = await self._desk.run(
                        partial(self._preview, spec, after, loads, server, history, outlook),
                        stale=count.left,
                    )
                count.schedules, count.limits = server.schedules, server.limits
                # 세는 동안 다시 세기 시작했으면 옛 자료를 쥐지 않는다.
                if self._ready(outlook) and outlook is self._outlook:
                    self._ease(outlook, spec.schedule)
                return found
        except ForecastStopped:
            raise
        except Exception:
            _LOG.exception("창의 겹침을 세지 못했습니다.")
            return None
        finally:
            count.ended = monotonic()
            asyncio.get_running_loop().call_later(_COUNTED_SECONDS + 1, self._forget_counts)
            _STEPS.reset(token)
            _slow("collection_preview 겹침", began, steps)

    def _brief(
        self, spec: CollectionSpec, after: str, settings: Mapping[str, ScheduleSetting],
        blocks: Mapping[str, str], budgets: Mapping[str, int], loaded: LoadedSchedule | None,
        restoring: bool = False,
    ) -> OpsCollectionPreview:
        """겹침을 뺀 답. event loop 밖에서 돈다."""
        name, now = spec.schedule, self._now()
        blockers = self._checked(spec, after, settings, blocks, budgets, restoring=restoring)
        setting = settings.get(name)
        before = loaded.cron if loaded else self._cron(name, settings)
        share = None
        if spec.edit.budget_group is not None:
            share = budgets.get(spec.edit.budget_group)
        result = OpsCollectionPreview(
            before=self._side(spec, before, now), after=None, daily_share=share,
            blockers=blockers, warnings=[], timeline=None, timeline_before=None,
            revision=setting.revision if setting else 0,
        )
        if cron_period(after) is None:
            return result
        result.after = self._side(spec, after, now)
        if not blockers:
            result.warnings = _timing_warnings(before, after, now)
        return result

    def _preview(
        self, spec: CollectionSpec, after: str,
        loads: Sequence[Mapping[str, Any]], server: _Server,
        history: Sequence[tuple[datetime, int]], outlook: _Outlook | None,
        stop: Callable[[], bool],
    ) -> _Found | None:
        """그 주기로 돌 때의 겹침. event loop 밖에서 돈다. 셀 수 없으면 ``None``이다."""
        name, now = spec.schedule, self._now()
        loaded = server.find(self._location, name)
        if loaded is None:
            return None
        before = loaded.cron
        # 때만 확인하는 일정은 주기를 바꿔도 실제로 일하는 때가 달라진다고 할 수 없다.
        if loaded.only_checks:
            return _Found()

        # 꺼 둔 일정도 켰을 때를 보여 준다.
        key = (self._location, name)
        peak = usual_range([row["peak_rss_bytes"] for row in loads])

        def counted(cron: str) -> str:
            return self._regular(spec, cron) or cron

        mine = replace(
            planned_job(loaded, server.seconds, limits=server.limits),
            cron=counted(before), memory_bytes=int(peak.high) if peak else None,
        )
        jobs = [*(job for job in server.jobs if job.key != key), mine]
        # 요일이나 날짜가 정해진 수집과의 겹침도 보이게 한 주를 본다.
        old_day, day = _run_day(counted(before), now), _run_day(counted(after), now)
        changed = with_cron(jobs, key, counted(after))
        old_runs = (
            server.plan(old_day, key, _WEEK) if loaded.running
            else server.near(jobs, old_day, key, _WEEK)
        )
        runs = (
            old_runs if (counted(before), old_day) == (counted(after), day)
            else server.near(changed, day, key, _WEEK)
        )
        old_mine, new_mine = _own(old_runs, key, old_day), _own(runs, key, day)
        usual = plan_runs([mine], day, day + _WEEK) if loaded.running else []
        known = _enough(mine)
        old = [] if known and server.limit is not None else [
            r for r in self._crowded(server, name, old_day, old_runs, span=_WEEK) if r.crowded
        ]
        # 기록이 넉넉하면 겹침은 아래에서 따로 센다. 여기서는 메모리만 본다.
        new = self._crowded(
            server, name, day, runs, spare_memory(history, usual), _WEEK, memory_only=known
        )
        was = will = None
        warnings: list[OpsScheduleIssue] = []
        shown: datetime | None = None
        drawn: list[PlannedRun] | None = None
        if server.limit is None:
            sides = [_moments(old, old_mine), []]
        elif not known:
            busy = [run for run in new if run.crowded]
            sides = [_moments(old, old_mine), _moments(busy, new_mine)]
            if busy:
                warnings = [self._unknown_overlap(server, mine, busy, new_mine)]
                shown = busy[0].fire
        else:
            # 앞의 계산이 끝난 뒤에 차례가 왔으면 그 답을 쓴다.
            newest = self._usable(server)
            if self._ready(newest):
                outlook = newest
            elif not self._ready(outlook):
                outlook = self._sketch(server, now, stop)
            asked = replace(outlook.job(mine), cron=counted(after))
            will, waits = outlook.change(asked, now, stop)
            was = outlook.found.get(key) or outlook.change(mine, now, stop)[0]
            if _too_short(mine):
                was = will = None
            sides = [_forecast_moments(was), _forecast_moments(will)]
            if will is not None and (fires := will.crowded_fires()):
                warnings = [self._often_overlap(server, mine, will, sides[1])]
                # 평소 시간으로는 겹치지 않을 수 있어 많이 겹치는 날의 예를 그린다.
                shown = max(fires, key=lambda fire: will.crowded.get(fire, 0))
                start, days = _window(counted(after), now)
                others = [job for job in outlook.server.jobs if job.key != key]
                drawn = replay(
                    [*others, asked], start, days, will.seen[shown],
                    total=outlook.server.total, day=_midnight(shown),
                )
            warnings += self._others_wait(server, outlook, waits)
            warnings += self._later_overlap(
                server, outlook, asked, _window(counted(after), now)[0], will
            )

        def often(found: Forecast | None) -> OpsCollectionOften | None:
            return None if server.limit is None else OpsCollectionOften(
                text=found.text if found else None, runs=len(mine.samples), needed=NEEDED_RUNS
            )

        warnings += self._memory_warnings(new, new_mine)
        warnings += self._wait_warnings(server, old_mine, new_mine)
        result = _Found(
            judged=server.limit is not None, warnings=warnings,
            before=([text for text, _ in sides[0]], often(was)),
            after=([text for text, _ in sides[1]], often(will)),
        )
        # 그림은 하루다. 겹치는 날이 있으면 그날을 보인다.
        today = _midnight(now)
        if shown is not None:
            result.day_reason = "crowded"
        elif day != today and not cron_fires(after, today, today + _DAY):
            result.day_reason = "not_today"
        shown = _midnight(shown) if shown else day
        runs = server.plan_with(changed, shown, key) if drawn is None else drawn
        near = self._nearby(server, runs, _own(runs, key, shown, _DAY))
        result.timeline = self._timeline(
            server, runs,
            [self._row(server, loaded, after, shown, now),
             *(self._row(server, item, item.cron, shown, now) for item in near)],
            shown, now,
        )
        result.timeline_before = self._row(server, loaded, before, shown, now)
        return result

    def _side(
        self, spec: CollectionSpec, cron: str, now: datetime,
    ) -> OpsPreviewSide:
        daily, calls = max_daily_runs(cron), spec.edit.calls_per_run
        regular = max_daily_runs(self._regular(spec, cron) or cron)
        following = _next_fire(self._shown(spec, cron), now)
        return OpsPreviewSide(
            view=OpsCronView.model_validate(cron_view(spec, cron, today=now.date())),
            runs_per_day=regular, calls_per_day=None if calls is None else calls * daily,
            crowded=[], often=None,
            next_run_at=_aware(following) if following else None,
        )

    def _often_overlap(
        self, server: _Server, job: PlannedJob, found: Forecast,
        moments: Sequence[tuple[str, datetime]],
    ) -> OpsScheduleIssue:
        """빈도는 화면이 제목에 적는다."""
        others = [self._label(server, key) for key in found.others]
        return OpsScheduleIssue(
            code="OVERLAP",
            message=f"{_listed(moments)} 회차에 모두 {found.together}개가 함께 돕니다"
            f"({_names(others)}). 기준은 {server.limit}개입니다. 최근 {len(job.samples)}번의 "
            "걸린 시간으로 어림했습니다. 그래도 저장할 수 있습니다.",
        )

    def _unknown_overlap(
        self, server: _Server, job: PlannedJob, busy: Sequence[CrowdedRun],
        mine: Sequence[PlannedRun],
    ) -> OpsScheduleIssue:
        crowd = self._crowd(server, busy)
        runs = f"실행 기록이 {len(job.samples)}번뿐이라" if job.samples else "실행 기록이 없어"
        return OpsScheduleIssue(
            code="OVERLAP",
            message=f"{runs} 계산하지 못했습니다. {NEEDED_RUNS}번쯤 쌓이면 알 수 있습니다. "
            f"오래 걸리는 날에는 {_listed(_moments(busy, mine))} 회차에 모두 {crowd.together}개가 "
            f"함께 돌 수 있습니다({_names(crowd.others)}).",
        )

    def _others_wait(
        self, server: _Server, before: _Outlook, after: Mapping[tuple[str, str], float],
    ) -> list[OpsScheduleIssue]:
        """이 주기 때문에 눈에 띄게 더 자주 줄을 서는 다른 수집."""
        world = before.world
        assert world is not None
        found = [
            (late, key) for key, late in after.items() if late - world.late[key] >= _MUCH_MORE
        ]
        if not found:
            return []
        found.sort(reverse=True)
        told = []
        for late, key in found[:3]:
            was = world.say(key, world.late[key])
            told.append(
                f"{self._label(server, key)} {world.say(key, late)}"
                + (f"(전에는 {was})" if was else "")
            )
        more = f" 외 {len(found) - 3}개" if len(found) > 3 else ""
        return [OpsScheduleIssue(
            code="DELAYS_OTHERS",
            message=f"3분 넘게 늦게 시작하는 날이 늘어나는 수집: {', '.join(told)}{more}. "
            "그래도 저장할 수 있습니다.",
        )]

    def _later_overlap(
        self, server: _Server, outlook: _Outlook, own: PlannedJob, start: datetime,
        soon: Forecast | None,
    ) -> list[OpsScheduleIssue]:
        """한 달 안에서, 앞의 7일에는 돌지 않는 수집과 많이 겹치는 날. 평소 시간으로 한 번만
        계산한다."""
        week = start + timedelta(days=_FORECAST_DAYS)
        rare = {
            job.key for job in outlook.server.jobs
            if job.key != own.key and not fires_between(job.cron, start, week)
        }
        if not rare:
            return []
        span = timedelta(days=_LATER_DAYS - _FORECAST_DAYS)
        known = {_hhmm(fire) for fire in soon.crowded_fires()} if soon is not None else set()
        found = [
            run for runs in outlook.later(own, week, span.days, rare)
            for run in self._crowded(server, own.name, week, runs, span=span)
            if run.crowded and rare & set(run.others) and _hhmm(run.fire) not in known
        ]
        if not found:
            return []
        names = _names(sorted({
            self._label(server, other) for run in found for other in run.others if other in rare
        }))
        times = _listed([(_dated(run.fire), run.fire) for run in found])
        return [OpsScheduleIssue(
            code="OVERLAP_LATER",
            message=f"{times} 회차에는 가끔 도는 수집({names})과도 겹쳐 모두 "
            f"{max(run.together for run in found)}개가 함께 돕니다. 그래도 저장할 수 있습니다.",
        )]

    def _memory_warnings(
        self, crowded: Sequence[CrowdedRun], mine: Sequence[PlannedRun],
    ) -> list[OpsScheduleIssue]:
        short = [run for run in crowded if run.short_of_memory]
        if not short:
            return []
        low = min(short, key=lambda run: run.spare_bytes or 0)
        return [OpsScheduleIssue(
            code="MEMORY_SHORT",
            message=f"{_listed(_moments(short, mine))} 회차에는 메모리가 모자랄 수 있습니다. "
            f"지난 며칠 같은 시각에 서버에 남은 메모리가 "
            f"{_gigabytes(low.spare_bytes or 0)}까지 줄었습니다.",
        )]

    def _wait_warnings(
        self, server: _Server, before: Sequence[PlannedRun], after: Sequence[PlannedRun],
    ) -> list[OpsScheduleIssue]:
        """함께 돌 수 없는 수집 뒤에 서서 전보다 늦게 시작하는 회차."""

        def wait(run: PlannedRun) -> timedelta:
            return run.start - run.fire

        usual = max(map(wait, before), default=timedelta())
        late = [run for run in after if wait(run) >= LONG_WAIT and wait(run) > usual]
        if server.limits is None or not late:
            return []
        new = max(late, key=wait)
        names = _names([self._label(server, other) for other in new.behind])
        return [OpsScheduleIssue(
            code="WAITS",
            message=f"{_moment(new, late, after)} 회차는 {names} 뒤에 줄을 서서 약 "
            f"{round(wait(new).total_seconds() / 60)}분 늦게 시작합니다. "
            "그래도 저장할 수 있습니다.",
        )]

    def _nearby(
        self, server: _Server, runs: Sequence[PlannedRun], mine: Sequence[PlannedRun]
    ) -> list[LoadedSchedule]:
        """``mine``과 겹치는 일정을 많이 겹치는 순서로 여섯 개까지."""
        if not mine:
            return []
        key = mine[0].job.key
        counts: dict[tuple[str, str], int] = {}
        for run in runs:
            if run.job.key != key and any(
                run.start < own.end and run.end > own.start for own in mine
            ):
                counts[run.job.key] = counts.get(run.job.key, 0) + 1
        order = sorted(counts, key=lambda k: (-counts[k], k[0] != self._location, k))[:6]
        return [item for k in order if (item := server.find(*k)) is not None]

    async def _memory_history(self) -> Sequence[tuple[datetime, int]]:
        if self._history is None:
            return []
        try:
            found = await self._memory.need(self._history)
        except Exception as error:  # noqa: BLE001 - 기록이 없으면 메모리만 판단하지 않는다.
            if self._memory.failed:  # 아니면 아직 읽고 있다.
                _LOG.warning("서버 메모리 기록을 읽지 못했습니다(%s).", type(error).__name__)
            return []
        return [(at.astimezone(KST).replace(tzinfo=None), value) for at, value in found]

    # 실시간 -----------------------------------------------------------------------
    async def read_live(self, _query: OpsReadQuery) -> OpsReadResult:
        def loads(conn: Connection) -> list[Mapping[str, Any]]:
            keep_watching(conn, self._loads)
            return running_loads(conn, self._loads)

        rows, active, server, database, planned = await asyncio.gather(
            self._db(loads), read_active_runs(self._graphql), self._live_server(),
            self._live_database(), self._server_or_none(), return_exceptions=True,
        )
        for found in (active, planned):
            if isinstance(found, GraphQLShapeError):
                raise found
        if isinstance(active, BaseException):
            raise OpsReadError(503, "DAGSTER_UNAVAILABLE")
        known = {} if isinstance(rows, BaseException) else {row["run_id"]: row for row in rows}
        schedules = [] if isinstance(planned, BaseException) or planned is None else (
            planned.schedules
        )
        seconds = {} if isinstance(planned, BaseException) or planned is None else planned.seconds
        runs = []
        for run in active:
            schedule = next((s for s in schedules if s.location == run.location and (
                s.name == run.schedule or (run.schedule is None and s.job_name == run.job_name)
            )), None)
            own = run.location == self._location
            spec = self._specs.get(schedule.name) if own and schedule else None
            sensors = [
                s.label for s in self._catalog.sensors
                if own and schedule is None and s.job == run.job_name
            ]
            label = (spec.label if spec else schedule.label if schedule else None) or (
                # 한 job이 여러 수집을 하면 어느 것인지 모른다.
                sensors[0] if len(sensors) == 1 else run.job_name
            )
            usual = seconds.get((run.location, run.job_name))
            load = known.get(run.run_id) if own else None
            runs.append(OpsLiveRun(
                run_id=run.run_id, app=self._labels.get(run.location, run.location), own=own,
                schedule=schedule.name if schedule else None,
                label=label if schedule is None or run.job_name == schedule.job_name
                else f"{label} 확인",
                started_at=datetime.fromtimestamp(run.started, KST) if run.started else None,
                typical_seconds=usual.typical if usual else None,
                long_seconds=usual.long if usual else None,
                load=None if load is None else OpsLiveRunLoad(
                    cpu_cores=load["now_cpu_cores"], rss_bytes=load["now_rss_bytes"],
                    read_per_second=load["now_read_per_second"],
                    write_per_second=load["now_write_per_second"],
                    db_sessions=load["now_db_sessions"], db_active=load["now_db_active"],
                    db_waiting=load["now_db_waiting"],
                ),
            ))
        return OpsReadResult(OpsCollectionLive(
            server=None if isinstance(server, BaseException) else server,
            db=None if isinstance(database, BaseException) else database, runs=runs,
        ))

    async def _live_server(self) -> OpsLiveServer | None:
        return await self._host_now.get(self._read_host)

    async def _read_host(self) -> OpsLiveServer | None:
        if self._resources is None or self._host is None:
            return None
        data, _, _ = await self._resources.read()
        host = next((item for item in data.hosts or [] if item.host == self._host), None)
        if host is None:
            return None
        return OpsLiveServer(
            cpu_pct=host.cpu_pct, cpu_count=host.cpu_count, mem_used_bytes=host.mem_used_bytes,
            mem_total_bytes=host.mem_total_bytes,
            io_wait_pct=host.psi.io_some_pct_2m if host.psi else None,
        )

    async def _live_database(self) -> OpsLiveDatabase:
        from sqlalchemy import text

        async with self._engine().connect() as conn:
            row = (await conn.execute(text(_DB_NOW))).one()
        return OpsLiveDatabase(active=row[0], waiting=row[1])

    # 저장 -------------------------------------------------------------------------
    def validate(self, req: OpsActionRequest) -> str | None:
        """동작 router의 ``validate``."""
        expected = {"expected_revision", "expected_cron"}
        if req.action == "schedule.set_cron":
            expected.add("cron")
        if req.target.kind != "schedule" or req.action not in COLLECTION_ACTIONS:
            return "UNKNOWN_ACTION"
        # 겹침을 보지 못하고 저장했으면 화면이 그때의 상태를 함께 보낸다.
        if req.params.keys() - {"overlap"} != expected:
            return "BAD_PARAMS"
        if req.params.get("overlap", "pending") not in ("pending", "failed"):
            return "BAD_PARAMS"
        revision = req.params["expected_revision"]
        if type(revision) is not int or not 0 <= revision < 2**31:
            return "BAD_PARAMS"
        shown = req.params["expected_cron"]
        if not isinstance(shown, str) or len(shown) > 500 or not _asked_cron(shown):
            return "BAD_PARAMS"
        if req.action == "schedule.set_cron":
            cron = req.params["cron"]
            if not isinstance(cron, str) or len(cron) > 120 or not _asked_cron(cron):
                return "PARAM_INVALID_CRON"
        return None

    async def execute(self, caller: ActionAccess, req: OpsActionRequest) -> ActionDecision:
        """동작 router의 ``execute``. 검사와 저장은 한 transaction이고 반영은 그 뒤에 한다."""
        spec = self._specs.get(req.target.id)
        if spec is None or spec.schedule not in self._defaults:
            return ActionDecision("rejected", "NOT_FOUND", rejected_status=404)
        if self._applier is None:
            return ActionDecision("blocked", "ACTION_UNAVAILABLE")
        name, default = spec.schedule, self._defaults[spec.schedule]
        wanted = cron_key(req.params["cron"]) if req.action == "schedule.set_cron" else None
        if wanted is not None and locked_reason(spec) is not None:
            return ActionDecision("blocked", "SCHEDULE_LOCKED")
        # 외부 조회는 잠금 전에, 최신 정책의 DB 판정은 저장과 같은 트랜잭션에서 한다.
        guard = await self._prepare_policy(name, wanted is None) if self._prepare_policy else None
        blocks = {} if guard else await self._blocks()
        running = await self._running_cron(name)
        try:
            ready = await self._applier.ready(name)
        except GraphQLShapeError:
            raise
        except Exception as error:  # noqa: BLE001 - 저장하기 전이라 결과를 모르는 상태가 아니다.
            _LOG.warning("코드 위치를 확인하지 못했습니다(%s).", type(error).__name__)
            ready = False
        # 저장한 값 때문에 코드 위치가 실리지 않을 수 있어 되돌리기는 막지 않는다.
        if not ready and wanted is not None:
            if running is not None and cron_key(req.params["expected_cron"]) != running:
                return ActionDecision("blocked", RevisionConflict.code)
            return ActionDecision("blocked", "LOCATION_LOAD_FAILED")
        budgets = self._budgets()

        async with self._engine().begin() as conn:
            # 하루 호출 수는 여러 일정의 합이라 두 일정을 동시에 바꾸면 각자 검사를 통과할 수 있다.
            await conn.run_sync(lambda c: _lock(c, self._table))
            settings = await conn.run_sync(lambda c: read_settings(c, self._table))
            now = settings.get(name)
            before = self._cron(name, settings)
            # 번호만 보면 저장한 적 없는 수집끼리 섞이거나 코드의 기본값이 바뀐 것을 모른다.
            if (now.revision if now else 0) != req.params["expected_revision"] or (
                cron_key(req.params["expected_cron"]) not in (before, running)
            ):
                return ActionDecision("blocked", RevisionConflict.code)
            if (now.cron if now else None) == wanted:
                return ActionDecision("unchanged")
            issues = await asyncio.to_thread(
                self._checked, spec, wanted or default, settings, blocks, budgets,
                restoring=wanted is None,
            )
            if issues:
                return ActionDecision("blocked", issues[0].code)
            if guard is not None and (code := await guard(conn)) is not None:
                return ActionDecision("blocked", code)
            saved = await conn.run_sync(lambda c: save_setting(
                c, self._table, schedule=name, cron=wanted, base_cron=default,
                expected_revision=req.params["expected_revision"], actor=caller.actor,
                reason=req.reason or "",
            ))
        effect = self._effect(
            spec, now.cron if now and now.cron else before, wanted or default,
            revision=saved.revision, applied=await self._apply(saved, force=not ready),
            overlap=req.params.get("overlap"),
        )
        if caller.actor_name:
            effect["actor_name"] = caller.actor_name
        return ActionDecision("accepted", effect=effect, asynchronous=not effect["applied"])

    async def _running_cron(self, name: str) -> str | None:
        """목록과 미리 보기가 "지금"으로 보이는 주기. 반영 전이면 저장한 값과 다르다."""
        try:
            schedules = await self._schedules.need(self._read_schedules)
        except Exception:  # noqa: BLE001 - 읽지 못하면 화면도 저장한 값을 보인다.
            return None
        return next(
            (s.cron for s in schedules if (s.location, s.name) == (self._location, name)), None
        )

    async def _apply(self, saved: ScheduleSetting, *, force: bool) -> bool:
        """``force``는 코드 위치가 실리지 않은 상태에서 되돌릴 때다. 바로 다시 읽는다."""
        assert self._applier is not None
        work = self._applier.reload if force else self._applier.apply
        try:
            async with asyncio.timeout(self._apply_seconds):
                if saved.schedule in await work():
                    return False
                # mark는 다른 저장에 뒤처져도 예외를 내지 않는다. 이 요청의 행을 다시 확인한다.
                current = (await self._settings()).get(saved.schedule)
                return (
                    current is not None and current.revision == saved.revision and current.applied
                    and current.applied_cron == effective_cron(saved, saved.base_cron)
                )
        except Exception as error:  # noqa: BLE001 - 저장은 됐다. 1분마다 도는 대조가 다시 시도한다.
            _LOG.warning("저장한 주기를 아직 반영하지 못했습니다(%s).", type(error).__name__)
            return False
        finally:
            self._schedules.clear()

    async def observe(self, record: ActionRecord) -> ActionDecision | None:
        """결과를 모르는 저장을 확인한다. 저장되지 않았으면 다시 보내도 안전하다."""
        found = (await self._settings()).get(record.target_id)
        if found is None or found.updated_at < record.created_at:
            return None
        spec, params = self._specs.get(record.target_id), record.params
        wanted = cron_key(params["cron"]) if record.action == "schedule.set_cron" else None
        if (
            spec is None or found.updated_by != record.actor or found.cron != wanted
            or found.revision != params["expected_revision"] + 1
        ):
            return ActionDecision("unknown")
        applied = False
        if found.applied:
            try:
                rows = [s for s in await self._read_schedules()
                        if (s.location, s.name) == (self._location, found.schedule)]
                applied = (
                    len(rows) == 1 and rows[0].cron == found.applied_cron
                    and matches_setting(rows[0], found, self._defaults[found.schedule])
                )
            except Exception as error:  # noqa: BLE001 - 저장은 확인됐지만 반영은 확인하지 못했다.
                _LOG.warning("반영을 확인하지 못했습니다(%s).", type(error).__name__)
        return ActionDecision("accepted", asynchronous=not applied, effect=self._effect(
            spec, cron_key(params["expected_cron"]), wanted or found.base_cron,
            revision=found.revision, applied=applied, overlap=params.get("overlap"),
        ))

    def _effect(
        self, spec: CollectionSpec, before: str, after: str, *, revision: int, applied: bool,
        overlap: str | None,
    ) -> dict[str, Any]:
        """변경 기록에 남길 전과 뒤. 누가 바꿨는지는 router가 이름을 더한다."""
        return {
            "before": cron_said(spec, before), "after": cron_said(spec, after),
            "before_cron": before, "after_cron": after, "revision": revision, "applied": applied,
            **({} if overlap is None else {"overlap": overlap}),
        }


def _forecast_moments(found: Forecast | None) -> list[tuple[str, datetime]]:
    if found is None:
        return []
    return _named(found.crowded_fires(), found.fires)


def _clock(found: Forecast) -> list[str]:
    return sorted({_hhmm(fire) for fire in found.crowded_fires()})


def _sensor_item(
    spec: SensorCollection, targets: CollectionTargets | None, *, unread: bool,
    enabled: bool | None, run: Mapping[str, Any] | None, loads: Sequence[Mapping[str, Any]],
    together: int | None, together_pending: bool, now: datetime, since: datetime | None,
) -> OpsCollection:
    low, high = (targets.min_interval, targets.max_interval) if targets else (None, None)
    fixed, notes = spec.interval, []
    if fixed is None and low is not None and high is not None:
        spans = span_text(low) if low == high else f"{span_text(low)}~{span_text(high)}"
        notes = [f"{spans}마다"]
    text = f"{span_text(fixed)}마다" if fixed else "대상마다 다름"
    view = {"cron": "", "text": text, "notes": notes}
    owner = "코드나 설정에 정해 둔 간격" if fixed else "대상마다 앱에서 정하는 간격"
    return OpsCollection(
        schedule=spec.name, label=spec.label, kind=spec.kind, kind_label=KINDS[spec.kind],
        provides=spec.provides, current=OpsCronView.model_validate(view),
        default=OpsCronView.model_validate(view),
        recommended=OpsRecommendedCron.model_validate(
            {**view, "reason": f"{owner}입니다.", "decided_by_owner": False}
        ),
        matches_recommended=True, seasonal=False, cadence=None, enabled=enabled,
        next_run_at=None, next_run_may_skip=False, last_run=_last_run(run) if run else None,
        last_load=_load_model(loads[0], loads[1:]) if loads else None,
        last_run_unmeasured=_unmeasured(run, loads, since, now),
        crowded_runs=None, crowd=None, recent_together=together,
        recent_together_pending=together_pending,
        targets=OpsCollectionTargets(
            count=targets.count if targets else None, due=targets.due if targets else None,
            min_interval_seconds=_seconds(low), max_interval_seconds=_seconds(high),
            next_check_at=targets.next_check_at if targets else None,
            interval_seconds=_seconds(fixed), none_reason=targets.none_reason if targets else None,
        ),
        edit=OpsCollectionEdit(
            editable=[], locked_reason=owner,
            min_interval_seconds=None, max_interval_seconds=None,
        ),
        revision=0, applied=True, allowed_actions=[],
        # 간격은 알아도 대상은 못 읽은 것을 화면이 가릴 수 있게 한다.
        problem="대상을 읽지 못했습니다." if fixed and unread else None,
    )


def _loop_runs(state: LoopState | None) -> list[OpsLoopRun]:
    """새것부터."""
    runs = sorted(state.runs if state else (), key=lambda run: run.started_at, reverse=True)
    return [
        OpsLoopRun(
            started_at=run.started_at, seconds=run.seconds, result=run.result, note=run.note
        )
        for run in runs
    ]


def _loop_interval(spec: LoopCollection, state: LoopState | None) -> timedelta:
    """지금의 실제 간격. 앱이 따로 주지 않으면 평소 간격이다."""
    return state.interval if state and state.interval else spec.interval


def _loop_item(spec: LoopCollection, state: LoopState | None) -> OpsCollection:
    interval = _loop_interval(spec, state)
    view = {"cron": "", "text": f"{span_text(spec.interval)}마다", "notes": []}
    current = {**view, "text": f"{span_text(interval)}마다"}
    owner = "코드나 설정에 정해 둔 간격"
    return OpsCollection(
        schedule=spec.name, label=spec.label, kind=spec.kind, kind_label=KINDS[spec.kind],
        provides=spec.provides, current=OpsCronView.model_validate(current),
        default=OpsCronView.model_validate(view),
        recommended=OpsRecommendedCron.model_validate(
            {**view, "reason": f"{owner}입니다.", "decided_by_owner": False}
        ),
        matches_recommended=True, seasonal=False, cadence=None,
        enabled=state.enabled if state else None,
        next_run_at=state.next_run_at if state and state.enabled else None,
        next_run_may_skip=False, last_run=None, last_load=None,
        crowded_runs=None, crowd=None, recent_together=None,
        loop=OpsCollectionLoop(
            interval_seconds=int(interval.total_seconds()),
            last=next(iter(_loop_runs(state)), None),
            calls_today=state.calls_today if state else None,
            calls_limit=state.calls_limit if state else None,
        ),
        edit=OpsCollectionEdit(
            editable=[], locked_reason=owner,
            min_interval_seconds=None, max_interval_seconds=None,
        ),
        revision=0, applied=True, allowed_actions=[],
        problem=None if state else "실행 기록을 읽지 못했습니다.",
    )


def _lock(conn: Connection, table: Table) -> None:
    from sqlalchemy import text

    name = conn.dialect.identifier_preparer.format_table(table)
    conn.execute(text(f"LOCK TABLE {name} IN SHARE ROW EXCLUSIVE MODE"))


def _seconds(value: timedelta | None) -> int | None:
    return None if value is None else int(value.total_seconds())


def _last_run(run: Mapping[str, Any]) -> OpsCollectionRun:
    start, end = run.get("startTime"), run.get("endTime")
    return OpsCollectionRun(
        run_id=run["runId"], status=run["status"],
        started_at=datetime.fromtimestamp(start, KST) if start else None,
        seconds=float(end - start) if start and end else None,
    )


def _unmeasured(
    run: Mapping[str, Any] | None, rows: Sequence[Mapping[str, Any]], since: datetime | None,
    now: datetime,
) -> Any:
    """마지막 실행에 부하 기록이 없는 까닭. 확실하지 않으면 ``None``이다."""
    start, end = (run.get("startTime"), run.get("endTime")) if run else (None, None)
    if run is None or not start or not end or since is None:
        return None
    if any(row["run_id"] == run["runId"] for row in rows):
        return None
    # 끝난 실행은 15초마다 한꺼번에 저장한다. 막 끝난 실행은 아직 말하지 않는다.
    if start < since.timestamp() or _aware(now).timestamp() - end < STALE_SECONDS:
        return None
    if end - start < SURELY_MEASURED_SECONDS:
        return "too_short"
    # 실패하거나 취소한 실행은 단계가 뜨기 전에 끝났을 수 있어 측정 고장이라고 하지 않는다.
    return "missed" if run.get("status") == "SUCCESS" else None


def _timing_warnings(before: str, after: str, now: datetime) -> list[OpsScheduleIssue]:
    """바꾼 직후의 한 번. scheduler가 마지막으로 살핀 시각은 약 한 시간까지 늦을 수 있다."""
    if before == after:
        return []
    found = []
    passed = set(cron_fires(before, now - timedelta(hours=1), now))
    just = [at for at in cron_fires(after, now - timedelta(hours=1), now) if at not in passed]
    if just:
        found.append(OpsScheduleIssue(
            code="RUNS_NOW",
            message=f"방금 지난 {_hhmm(just[-1])} 회차가 저장하자마자 실행될 수 있습니다.",
        ))
    old, new = _next_fire(before, now), _next_fire(after, now)
    # 달이 바뀌기 직전에는 다음 회차가 든 달의 간격으로 본다.
    usual = cron_season(before, old) if old else None
    if old and new and usual and new - old > timedelta(seconds=usual.min_gap_seconds / 2):
        found.append(OpsScheduleIssue(
            code="SKIPS_RUN",
            message=f"{old:%m월 %d일 %H:%M} 회차는 돌지 않고 다음은 {new:%m월 %d일 %H:%M}입니다.",
        ))
    return found
