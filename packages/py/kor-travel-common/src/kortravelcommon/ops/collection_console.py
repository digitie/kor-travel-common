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
from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from time import monotonic
from typing import TYPE_CHECKING, Any

from ..collection_load import (
    keep_watching,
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
    cron_said,
    cron_view,
    locked_reason,
    spec_payload,
)
from ..cron_period import cron_fires, cron_key, cron_period, cron_season, max_daily_runs
from ..cron_text import describe_seasons
from ..dagster_cron import cron_interpreter
from ..dagster_ops import GraphQL, GraphQLShapeError
from ..schedule_apply import (
    LoadedSchedule,
    RunLimits,
    RunSeconds,
    ScheduleApplier,
    most_together,
    planned_job,
    read_active_runs,
    read_last_runs,
    read_run_history,
    read_run_limits,
    read_run_seconds,
    read_schedules,
    read_together,
    server_jobs,
    usual_seconds,
)
from ..schedule_overlap import (
    CrowdedRun,
    PlannedJob,
    PlannedRun,
    busy_periods,
    crowded_runs,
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
    OpsCollectionPreview,
    OpsCollectionRun,
    OpsCollectionTimeline,
    OpsCollectionUsual,
    OpsCronView,
    OpsLiveDatabase,
    OpsLiveRun,
    OpsLiveRunLoad,
    OpsLiveServer,
    OpsPreviewSide,
    OpsRecommendedCron,
    OpsScheduleIssue,
    OpsTimelineCount,
    OpsTimelineRow,
    OpsTimelineRun,
)
from .read_router import OpsReadError, OpsReaders, OpsReadQuery, OpsReadResult

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy import Connection, Table
    from sqlalchemy.ext.asyncio import AsyncEngine

    from .action_store import ActionRecord, ActionStore
    from .resource_reader import ResourceReader

__all__ = ["COLLECTION_ACTIONS", "CollectionConsole"]

_LOG = logging.getLogger(__name__)
_DAY = timedelta(days=1)
_WEEK = timedelta(days=7)
_DEFAULT_CROWD_LIMIT = 4
"""Dagster에 전체 동시 실행 제한이 없을 때의 겹침 기준."""
_HISTORY_DAYS = 3
_LONG_WAIT = timedelta(minutes=3)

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

    ``keep``초보다 오래된 값은 주지 않는다. 읽은 적이 없을 때만 ``wait``초까지 기다린다.
    """

    def __init__(self, seconds: float, *, wait: float = 2, keep: float = math.inf) -> None:
        self._seconds, self._wait, self._keep = seconds, wait, keep
        self._task: asyncio.Task[None] | None = None
        self._started = self._due = 0.0
        self._value: tuple[float, T] | None = None

    def _current(self) -> T | None:
        if self._value is None or monotonic() - self._value[0] > self._keep:
            return None
        return self._value[1]

    async def get(self, read: Callable[[], Awaitable[T]]) -> T | None:
        if self._task is None and monotonic() >= self._due:
            self._started = monotonic()
            self._task = asyncio.create_task(self._refresh(read))
        if self._task is not None and self._current() is None:
            left = self._started + self._wait - monotonic()
            await asyncio.wait({self._task}, timeout=max(0, left))
        return self._current()

    async def _refresh(self, read: Callable[[], Awaitable[T]]) -> None:
        try:
            self._value = (monotonic(), await read())
            self._due = monotonic() + self._seconds
        except Exception as error:  # noqa: BLE001 - 마지막으로 읽은 값을 계속 쓴다.
            _LOG.warning("보조 값을 읽지 못했습니다(%s).", type(error).__name__)
            self._due = monotonic() + min(self._seconds, 15)
        finally:
            self._task = None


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
    _plans: dict[tuple[datetime, tuple[str, str] | None], list[PlannedRun]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        self.jobs, self.skipped = server_jobs(self.schedules, self.seconds, limits=self.limits)

    @property
    def limit(self) -> int | None:
        if self.limits is None:
            return None
        return max(2, self.limits.total or _DEFAULT_CROWD_LIMIT)

    def plan_with(
        self, jobs: Sequence[PlannedJob], day: datetime, slow: tuple[str, str] | None,
        span: timedelta = _DAY,
    ) -> list[PlannedRun]:
        total = self.limits.total if self.limits else None
        return plan_runs(jobs, day, day + span, total=total, slow=slow)

    def plan(self, day: datetime, slow: tuple[str, str] | None = None) -> list[PlannedRun]:
        """그날의 회차. ``slow``는 오래 걸릴 때로 셀 수집 하나다."""
        if (day, slow) not in self._plans:
            self._plans[day, slow] = self.plan_with(self.jobs, day, slow)
        return self._plans[day, slow]

    def find(self, location: str, name: str) -> LoadedSchedule | None:
        return next((s for s in self.schedules if (s.location, s.name) == (location, name)), None)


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
    """문제가 있는 회차를 부르는 말과 첫 회차. 그 시각에 돌 때마다 그러면 시각만, 어떤 날만 그러면
    날짜와 요일도 적는다."""
    total = Counter(_hhmm(run.fire) for run in every)
    hit = Counter(_hhmm(run.fire) for run in some)
    found: dict[str, datetime] = {}
    for run in sorted(some, key=lambda run: run.fire):
        time = _hhmm(run.fire)
        always = total[time] > 1 and hit[time] == total[time]
        found.setdefault(time if always else _dated(run.fire), run.fire)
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
        memory_history: Callable[[], Awaitable[Sequence[tuple[datetime, int]]]] | None = None,
        calls_yesterday: Callable[[str], Awaitable[int | None]] | None = None,
        access: Callable[[Any], ActionAccess] = lambda principal: principal,
        apply_seconds: float = 25,
        now: Callable[[], datetime] = _local_now,
    ) -> None:
        """``applier``가 없는 앱은 보기만 한다. 주기 변경 동작을 등록하지 않는다.

        ``policy_blocks``는 갱신 정책이 막은 일정과 이유, ``budgets``는 묶음마다 앱이 쓰기로 한
        하루 호출 수, ``app_labels``는 코드 위치마다 화면에 보일 앱 이름이다.
        """
        if applier is not None:
            cron_interpreter()  # 없으면 뜰 때 알린다. 저장할 때 Dagster와 같은 해석기로 확인한다.
        self._catalog, self._location, self._graphql = catalog, location, graphql
        self._specs = {spec.schedule: spec for spec in catalog.specs}
        self._defaults = {name: cron_key(cron) for name, cron in catalog.schedules.items()}
        self._engine, self._table, self._loads = engine, settings_table, load_tables
        self._applier, self._audit = applier, audit
        self._resources, self._host = resources, host
        self._labels = dict(app_labels or {})
        self._budgets, self._policy, self._history = budgets, policy_blocks, memory_history
        self._calls_yesterday, self._access = calls_yesterday, access
        self._apply_seconds, self._now = apply_seconds, now
        self._schedules: _Cache[list[LoadedSchedule]] = _Cache(15)
        self._seconds: _Latest[Mapping[tuple[str, str], RunSeconds]] = _Latest(600, wait=10)
        self._last: _Cache[dict[str, dict[str, Any]]] = _Cache(15)
        self._memory: _Cache[Sequence[tuple[datetime, int]]] = _Cache(3600)
        self._limits: _Latest[RunLimits] = _Latest(600)
        self._work_jobs = {
            (location, spec.schedule): spec.work_job
            for spec in catalog.specs if spec.work_job is not None
        }
        self._together: _Latest[Mapping[tuple[str, str], int]] = _Latest(1800)
        self._host_now: _Latest[OpsLiveServer | None] = _Latest(5, keep=30)
        self._planned: _Server | None = None

    def readers(self) -> dict[str, Callable[[OpsReadQuery], Awaitable[OpsReadResult]]]:
        """`OpsReaders(**console.readers(), ...)`로 넘긴다."""
        found = {
            "collections": self.read_list, "collection": self.read_detail,
            "collection_timeline": self.read_timeline, "collection_live": self.read_live,
            "collection_preview": self.read_preview,
        }
        assert found.keys() <= OpsReaders.__dataclass_fields__.keys()
        return found

    # 읽기 재료 --------------------------------------------------------------------
    async def _db[T](self, work: Callable[[Connection], T]) -> T:
        async with self._engine().begin() as conn:
            return await conn.run_sync(work)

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

    async def _server(self) -> _Server:
        schedules = await self._schedules.get(self._read_schedules)
        schedules = [self._with_regular(schedule) for schedule in schedules]
        # 아래 값은 겹침 계산에만 쓴다. 읽지 못해도 일정과 실행 기록은 보인다.
        seconds, limits, together = await asyncio.gather(
            self._seconds.get(lambda: read_run_seconds(self._graphql, schedules)),
            self._limits.get(lambda: read_run_limits(self._graphql)),
            self._together.get(self._read_together),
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

    async def _read_schedules(self) -> list[LoadedSchedule]:
        return await read_schedules(self._graphql, work_jobs=self._work_jobs)

    async def _read_together(self) -> Mapping[tuple[str, str], int]:
        since = datetime.now(KST) - timedelta(days=_HISTORY_DAYS)
        runs = await read_run_history(self._graphql, since=since.timestamp())
        return await asyncio.to_thread(most_together, runs)

    async def _server_or_none(self) -> _Server | None:
        try:
            return await self._server()
        except GraphQLShapeError:
            raise
        except Exception as error:  # noqa: BLE001 - Dagster가 멈춰도 설명과 기록은 보인다.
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
        blocks: Mapping[str, str],
        now: datetime,
    ) -> OpsCollection:
        name = spec.schedule
        setting, default = settings.get(name), self._defaults[name]
        loaded = server.find(self._location, name) if server else None
        saved = self._cron(name, settings)
        # 화면의 "지금"은 실제로 도는 주기다. 저장했지만 반영 전이면 applied가 거짓이다.
        cron = loaded.cron if loaded else saved
        enabled = loaded.running if loaded else None
        following = _next_fire(self._shown(spec, cron), now) if enabled else None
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
        crowded = together = None
        regular = self._regular(spec, cron)
        if server is not None and loaded is not None and enabled:
            if server.limit is not None and not loaded.uncounted:
                crowded = self._crowded(server, name, _run_day(regular or cron, now))
            if server.together is not None:
                together = server.together.get((self._location, loaded.job_name))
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
            last_run=_last_run(run) if run else None,
            last_load=_load_model(rows[0], rows[1:]) if rows else None,
            crowded_runs=None if crowded is None else len(crowded),
            crowd=self._crowd(server, crowded) if server and crowded else None,
            recent_together=together,
            edit=OpsCollectionEdit(
                editable=sorted(spec.edit.editable),  # type: ignore[arg-type]
                locked_reason=locked_reason(spec),
                min_interval_seconds=_seconds(spec.edit.min_interval),
                max_interval_seconds=_seconds(spec.edit.max_interval),
            ),
            revision=setting.revision if setting else 0,
            applied=loaded is None or loaded.source == "invalid" or cron == saved,
            problem=problem, allowed_actions=actions,
        )

    def _crowded(
        self, server: _Server, name: str, day: datetime, runs: Sequence[PlannedRun] | None = None,
        spare: Callable[[datetime, datetime], int | None] | None = None,
        span: timedelta = _DAY,
    ) -> list[CrowdedRun]:
        key = (self._location, name)
        found = crowded_runs(
            server.plan(day, key) if runs is None else runs, key,
            limit=server.limit, **({} if spare is None else {"spare": spare}),
        )
        return [run for run in found if day <= run.fire < day + span]

    def _crowd(self, server: _Server, runs: Sequence[CrowdedRun]) -> OpsCollectionCrowd:
        worst = max(runs, key=lambda run: run.together)
        return OpsCollectionCrowd(
            at=[_hhmm(run.fire) for run in runs], together=worst.together,
            others=[self._label(server, key) for key in worst.others],
        )

    async def _items(self, caller: ActionAccess, specs: Sequence[CollectionSpec]) -> tuple[
        list[OpsCollection], _Server | None, dict[str, ScheduleSetting],
    ]:
        settings, server, blocks, loads = await asyncio.gather(
            self._settings(), self._server_or_none(), self._blocks(),
            self._db(lambda conn: recent_loads_by_job(conn, self._loads)),
        )
        last: Mapping[str, dict[str, Any]] = {}
        if server is not None:
            try:
                last = await self._last.get(lambda: read_last_runs(
                    self._graphql, server.schedules, location=self._location
                ))
            except Exception as error:  # noqa: BLE001 - 최근 실행만 비운다.
                _LOG.warning("최근 실행을 읽지 못했습니다(%s).", type(error).__name__)
        now = self._now()

        def build() -> list[OpsCollection]:
            return [
                self._item(spec, caller=caller, settings=settings, server=server, last=last,
                           loads=loads, blocks=blocks, now=now)
                for spec in specs
            ]

        return await asyncio.to_thread(build), server, settings

    async def read_list(self, query: OpsReadQuery) -> OpsReadResult:
        specs = [spec for spec in self._catalog.specs if spec.schedule in self._defaults]
        items, _, _ = await self._items(self._access(query.principal), specs)
        return OpsReadResult(OpsCollectionList(items=items))

    async def read_detail(self, query: OpsReadQuery) -> OpsReadResult:
        spec = self._spec(query.path["schedule"])
        caller = self._access(query.principal)
        [item], server, _ = await self._items(caller, [spec])
        loaded = server.find(self._location, spec.schedule) if server else None
        rows: list[dict[str, Any]] = []
        if loaded is not None:
            job = loaded.job_name
            rows = [_load(row) for row in await self._db(
                lambda conn: recent_loads(conn, self._loads, job, limit=60)
            )]
        usual = []
        # 마지막 실행이 기준을 스스로 올리지 않게 그 앞의 실행만 쓴다.
        for name in ("seconds", "peak_rss_bytes"):
            if found := usual_range([row[name] for row in rows[1:31]]):
                usual.append(OpsCollectionUsual(field=name, typical=found.typical, high=found.high))
        recommended = None
        if (
            server is not None and server.limit is not None
            and loaded and loaded.running and not loaded.uncounted
        ):
            recommended = await asyncio.to_thread(self._recommended_crowd, server, spec)
        together: Mapping[str, int] = {}
        try:
            together = await read_together(self._graphql, {
                row["run_id"]: (row["started_at"].timestamp(), row["sampled_at"].timestamp())
                for row in rows[:15]
            })
        except Exception as error:  # noqa: BLE001 - 함께 돈 수만 비운다.
            _LOG.warning("함께 돈 실행을 읽지 못했습니다(%s).", type(error).__name__)
        calls = None
        if self._calls_yesterday is not None:
            calls = await self._calls_yesterday(spec.schedule)
        return OpsReadResult(OpsCollectionDetail(
            collection=item, about=OpsCollectionAbout.model_validate(spec_payload(spec)),
            calls_yesterday=calls, recommended_crowded_runs=recommended,
            loads=[
                _load_model(row, rows[i + 1 : i + 31], together.get(row["run_id"]))
                for i, row in enumerate(rows[:30])
            ],
            usual=usual, changes=await self._changes(spec.schedule),
        ))

    def _recommended_crowd(self, server: _Server, spec: CollectionSpec) -> int:
        cron = cron_key(spec.recommended.cron)
        cron = self._regular(spec, cron) or cron
        key, day = (self._location, spec.schedule), _run_day(cron, self._now())
        runs = server.plan_with(with_cron(server.jobs, key, cron), day, key)
        return len(self._crowded(server, spec.schedule, day, runs))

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
                applied=effect.get("applied"),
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

        return OpsReadResult(await asyncio.to_thread(build))

    # 미리 보기 --------------------------------------------------------------------
    def _checked(
        self, spec: CollectionSpec, cron: str, settings: Mapping[str, ScheduleSetting],
        blocks: Mapping[str, str], budgets: Mapping[str, int],
    ) -> list[OpsScheduleIssue]:
        current = {name: self._cron(name, settings) for name in self._defaults}
        found = check_change(
            spec, cron, default_cron=self._defaults[spec.schedule], current=current,
            specs=self._catalog.specs, budgets=budgets,
            policy_block=blocks.get(spec.schedule),
        )
        return [OpsScheduleIssue(code=item.code, message=item.message) for item in found]

    async def read_preview(self, query: OpsReadQuery) -> OpsReadResult:
        spec = self._spec(query.path["schedule"])
        default = self._defaults[spec.schedule]
        asked = query.query.get("cron", [])
        if len(asked) > 1 or query.query.keys() - {"cron"} or any(len(c) > 500 for c in asked):
            raise OpsReadError(422, "INVALID_QUERY")
        after = _asked_cron(asked[0]) if asked else default
        if after is None:
            raise OpsReadError(422, "PARAM_INVALID_CRON")
        settings, blocks, loads, server = await asyncio.gather(
            self._settings(), self._blocks(),
            self._db(lambda conn: recent_loads_by_job(conn, self._loads)), self._server_or_none(),
        )
        history, budgets = await self._memory_history(), self._budgets()
        return OpsReadResult(await asyncio.to_thread(
            self._preview, spec, after, settings, blocks, budgets, loads, server, history,
        ))

    def _preview(
        self, spec: CollectionSpec, after: str, settings: Mapping[str, ScheduleSetting],
        blocks: Mapping[str, str], budgets: Mapping[str, int],
        loads: Mapping[str, Sequence[Mapping[str, Any]]], server: _Server | None,
        history: Sequence[tuple[datetime, int]],
    ) -> OpsCollectionPreview:
        """event loop 밖에서 돈다. 저장할 수 없는 주기는 겹침을 계산하지 않는다."""
        name = spec.schedule
        blockers = self._checked(spec, after, settings, blocks, budgets)
        now, setting = self._now(), settings.get(name)
        loaded = server.find(self._location, name) if server else None
        before = loaded.cron if loaded else self._cron(name, settings)
        share = None
        if spec.edit.budget_group is not None:
            share = budgets.get(spec.edit.budget_group)
        result = OpsCollectionPreview(
            before=self._side(spec, before, now, []), after=None, daily_share=share,
            blockers=blockers, warnings=[], timeline=None, timeline_before=None,
            revision=setting.revision if setting else 0,
        )
        if cron_period(after) is None:
            return result
        result.after = self._side(spec, after, now, [])
        if blockers:
            return result
        result.warnings = _timing_warnings(before, after, now)
        # 때만 확인하는 일정은 주기를 바꿔도 실제로 일하는 때가 달라진다고 할 수 없다.
        if server is None or loaded is None or loaded.only_checks:
            return result

        # 꺼 둔 일정도 켰을 때를 보여 준다.
        key = (self._location, name)
        rows = [_load(row) for row in loads.get(loaded.job_name, ())]
        peak = usual_range([row["peak_rss_bytes"] for row in rows])
        def counted(cron: str) -> str:
            return self._regular(spec, cron) or cron

        mine = replace(
            planned_job(loaded, server.seconds, limits=server.limits),
            cron=counted(before), memory_bytes=int(peak.high) if peak else None,
        )
        jobs = [*(job for job in server.jobs if job.key != key), mine]
        # 요일이나 날짜가 정해진 수집과의 겹침도 보이게 한 주를 본다.
        old_day, day = _run_day(counted(before), now), _run_day(counted(after), now)
        old_runs = server.plan_with(jobs, old_day, key, _WEEK)
        runs = server.plan_with(with_cron(jobs, key, counted(after)), day, key, _WEEK)
        old_mine, new_mine = _own(old_runs, key, old_day), _own(runs, key, day)
        usual = plan_runs([mine], day, day + _WEEK) if loaded.running else []
        old = [r for r in self._crowded(server, name, old_day, old_runs, span=_WEEK) if r.crowded]
        new = self._crowded(server, name, day, runs, spare_memory(history, usual), _WEEK)
        busy = [run for run in new if run.crowded]
        result.before = self._side(spec, before, now, _moments(old, old_mine))
        result.after = self._side(spec, after, now, _moments(busy, new_mine))
        result.warnings = [
            *self._load_warnings(server, new, new_mine),
            *self._wait_warnings(server, old_mine, new_mine),
            *result.warnings,
        ]
        # 그림은 하루다. 겹치는 날이 있으면 그날을 보인다.
        shown = _midnight(busy[0].fire) if busy else day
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
        crowded: Sequence[tuple[str, datetime]],
    ) -> OpsPreviewSide:
        daily, calls = max_daily_runs(cron), spec.edit.calls_per_run
        regular = max_daily_runs(self._regular(spec, cron) or cron)
        following = _next_fire(self._shown(spec, cron), now)
        return OpsPreviewSide(
            view=OpsCronView.model_validate(cron_view(spec, cron, today=now.date())),
            runs_per_day=regular, calls_per_day=None if calls is None else calls * daily,
            crowded=[text for text, _ in crowded],
            next_run_at=_aware(following) if following else None,
        )

    def _load_warnings(
        self, server: _Server, crowded: Sequence[CrowdedRun], mine: Sequence[PlannedRun],
    ) -> list[OpsScheduleIssue]:
        found = []
        if busy := [run for run in crowded if run.crowded]:
            crowd = self._crowd(server, busy)
            worst = max(busy, key=lambda run: run.together)
            times = _listed(_moments(busy, mine))
            often = ""
            if len(busy) < len(mine):
                often = f" 7일 동안 {len(mine)}번 가운데 {len(busy)}번({times})이 이렇습니다."
            elif len(mine) > 1:
                often = f" 7일 동안 {len(mine)}번 모두 이렇습니다."
            real = ""
            if server.together:
                real = (f" 최근 {_HISTORY_DAYS}일에 이 서버에서 실제로 함께 돈 수집은 가장 많을 때 "
                        f"{max(server.together.values())}개였습니다.")
            found.append(OpsScheduleIssue(
                code="OVERLAP",
                message=f"{_moment(worst, busy, mine)} 회차에는 모두 "
                f"{crowd.together}개가 함께 돕니다({_names(crowd.others)}). "
                f"기준은 {server.limit}개입니다.{often}{real} 그래도 저장할 수 있습니다.",
            ))
        if short := [run for run in crowded if run.short_of_memory]:
            low = min(short, key=lambda run: run.spare_bytes or 0)
            found.append(OpsScheduleIssue(
                code="MEMORY_SHORT",
                message=f"{_listed(_moments(short, mine))} 회차에는 메모리가 모자랄 수 있습니다. "
                f"지난 며칠 같은 시각에 서버에 남은 메모리가 "
                f"{_gigabytes(low.spare_bytes or 0)}까지 줄었습니다.",
            ))
        return found

    def _wait_warnings(
        self, server: _Server, before: Sequence[PlannedRun], after: Sequence[PlannedRun],
    ) -> list[OpsScheduleIssue]:
        """함께 돌 수 없는 수집 뒤에 서서 전보다 늦게 시작하는 회차."""

        def wait(run: PlannedRun) -> timedelta:
            return run.start - run.fire

        usual = max(map(wait, before), default=timedelta())
        late = [run for run in after if wait(run) >= _LONG_WAIT and wait(run) > usual]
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
            found = await self._memory.get(self._history)
        except Exception as error:  # noqa: BLE001 - 기록이 없으면 메모리만 판단하지 않는다.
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
            label = (spec.label if spec else schedule.label if schedule else None) or run.job_name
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
        if req.params.keys() != expected:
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
        blocks = await self._blocks()
        running = await self._running_cron(name)
        try:
            ready = await self._applier.ready()
        except GraphQLShapeError:
            raise
        except Exception as error:  # noqa: BLE001 - 저장하기 전이라 결과를 모르는 상태가 아니다.
            _LOG.warning("코드 위치를 확인하지 못했습니다(%s).", type(error).__name__)
            ready = False
        # 저장한 값 때문에 코드 위치가 실리지 않을 수 있어 되돌리기는 막지 않는다.
        if not ready and wanted is not None:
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
                self._checked, spec, wanted or default, settings, blocks, budgets
            )
            if issues:
                return ActionDecision("blocked", issues[0].code)
            saved = await conn.run_sync(lambda c: save_setting(
                c, self._table, schedule=name, cron=wanted, base_cron=default,
                expected_revision=req.params["expected_revision"], actor=caller.actor,
                reason=req.reason or "",
            ))
        effect = self._effect(
            spec, now.cron if now and now.cron else before, wanted or default,
            revision=saved.revision, applied=await self._apply(name, force=not ready),
        )
        if caller.actor_name:
            effect["actor_name"] = caller.actor_name
        return ActionDecision("accepted", effect=effect, asynchronous=not effect["applied"])

    async def _running_cron(self, name: str) -> str | None:
        """목록과 미리 보기가 "지금"으로 보이는 주기. 반영 전이면 저장한 값과 다르다."""
        try:
            schedules = await self._schedules.get(self._read_schedules)
        except Exception:  # noqa: BLE001 - 읽지 못하면 화면도 저장한 값을 보인다.
            return None
        return next(
            (s.cron for s in schedules if (s.location, s.name) == (self._location, name)), None
        )

    async def _apply(self, name: str, *, force: bool) -> bool:
        """``force``는 코드 위치가 실리지 않은 상태에서 되돌릴 때다. 바로 다시 읽는다."""
        assert self._applier is not None
        work = self._applier.reload if force else self._applier.apply
        try:
            waiting = await asyncio.wait_for(work(), self._apply_seconds)
        except Exception as error:  # noqa: BLE001 - 저장은 됐다. 1분마다 도는 대조가 다시 시도한다.
            _LOG.warning("저장한 주기를 아직 반영하지 못했습니다(%s).", type(error).__name__)
            return False
        finally:
            self._schedules.clear()
        return name not in waiting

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
        return ActionDecision("accepted", effect=self._effect(
            spec, cron_key(params["expected_cron"]), wanted or found.base_cron,
            revision=found.revision, applied=found.applied,
        ))

    def _effect(
        self, spec: CollectionSpec, before: str, after: str, *, revision: int, applied: bool
    ) -> dict[str, Any]:
        """변경 기록에 남길 전과 뒤. 누가 바꿨는지는 router가 이름을 더한다."""
        return {
            "before": cron_said(spec, before), "after": cron_said(spec, after),
            "before_cron": before, "after_cron": after, "revision": revision, "applied": applied,
        }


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
