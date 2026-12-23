# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""저장한 수집 주기를 실제 일정에 반영하고 맞는지 확인한다. 공유 Dagster의 일정도 읽는다.

GraphQL 호출 함수는 앱이 준다(`kortravelcommon.dagster_ops.GraphQL`). 앱이 요청마다 시간 제한을
두고 Dagster 주소를 소유한다. 관리 API에서 쓰며 Dagster를 import하지 않는다.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

from .cron_period import cron_key
from .dagster_ops import GraphQL
from .dagster_schedule_settings import (
    CADENCE_KEY,
    DEFAULT_CRON_KEY,
    LABEL_KEY,
    REVISION_KEY,
    SOURCE_KEY,
)
from .ops.dagster_actions import _RELOAD
from .schedule_overlap import PlannedJob
from .schedule_settings import ScheduleSetting, effective_cron

__all__ = [
    "ActiveRun",
    "LoadedSchedule",
    "RunSeconds",
    "ScheduleApplier",
    "ScheduleReloadError",
    "differences",
    "read_active_runs",
    "read_together",
    "read_last_runs",
    "read_run_seconds",
    "read_schedules",
    "server_jobs",
]

_SCHEDULES = """query OpsServerSchedules {
  repositoriesOrError {
    __typename
    ... on RepositoryConnection { nodes {
      name location { name }
      schedules {
        name cronSchedule executionTimezone pipelineName scheduleState { status }
        metadataEntries { label ... on TextMetadataEntry { text } }
      }
    } }
  }
}"""
_LOCATION_TAG = "dagster/code_location"


@dataclass(frozen=True, slots=True)
class LoadedSchedule:
    """코드 위치에 실려 있는 일정 하나. 상태 행이 아니라 정의에서 읽은 cron이다."""

    location: str
    repository: str
    name: str
    job_name: str
    cron: str
    timezone: str | None
    running: bool
    default_cron: str | None
    source: str | None
    revision: int | None
    label: str | None = None
    cadence: str | None = None


async def read_schedules(graphql: GraphQL) -> list[LoadedSchedule]:
    """공유 Dagster에 실린 모든 앱의 일정. 읽지 못한 코드 위치의 일정은 빠진다."""
    data = await graphql(_SCHEDULES, {})
    found = data.get("repositoriesOrError") or {}
    if found.get("__typename") != "RepositoryConnection":
        raise ValueError("Dagster 일정 목록을 읽지 못했습니다.")
    items = []
    for repository in found["nodes"]:
        for schedule in repository["schedules"]:
            meta = {e["label"]: e.get("text") for e in schedule["metadataEntries"]}
            revision = meta.get(REVISION_KEY)
            items.append(LoadedSchedule(
                location=repository["location"]["name"],
                repository=repository["name"],
                name=schedule["name"],
                job_name=schedule["pipelineName"],
                cron=cron_key(schedule["cronSchedule"]),
                timezone=schedule["executionTimezone"],
                running=schedule["scheduleState"]["status"] == "RUNNING",
                default_cron=meta.get(DEFAULT_CRON_KEY),
                source=meta.get(SOURCE_KEY),
                revision=int(revision) if revision and revision.isdigit() else None,
                label=meta.get(LABEL_KEY),
                cadence=meta.get(CADENCE_KEY),
            ))
    return sorted(items, key=lambda item: (item.location, item.name))


_PER_REQUEST = 20


@dataclass(frozen=True, slots=True)
class RunSeconds:
    """성공한 실행이 걸린 시간. ``long``은 긴 쪽(90%)이다."""

    typical: float
    long: float


async def _by_job(
    graphql: GraphQL,
    jobs: Sequence[tuple[str, str]],
    *,
    operation: str,
    limit: int,
    fields: str,
    statuses: Sequence[str] | None = None,
) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """(코드 위치, 작업)마다 최근 실행을 묶어서 읽는다."""
    found: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for offset in range(0, len(jobs), _PER_REQUEST):
        part = jobs[offset : offset + _PER_REQUEST]
        names = ", ".join(f"$f{i}: RunsFilter!" for i in range(len(part)))
        body = "\n".join(
            f"r{i}: runsOrError(filter: $f{i}, limit: {int(limit)}) "
            f"{{ __typename ... on Runs {{ results {{ {fields} }} }} }}"
            for i in range(len(part))
        )
        variables: dict[str, object] = {
            f"f{i}": {
                "pipelineName": job,
                "tags": [{"key": _LOCATION_TAG, "value": location}],
                **({} if statuses is None else {"statuses": list(statuses)}),
            }
            for i, (location, job) in enumerate(part)
        }
        data = await graphql(f"query {operation}({names}) {{\n{body}\n}}", variables)
        for i, key in enumerate(part):
            found[key] = list((data.get(f"r{i}") or {}).get("results", ()))
    return found


async def read_run_seconds(
    graphql: GraphQL, schedules: Sequence[LoadedSchedule], *, runs: int = 20
) -> dict[tuple[str, str], RunSeconds]:
    """(코드 위치, 작업)마다 최근 성공한 실행이 걸린 시간.

    작업마다 조회하므로 결과를 10분쯤 다시 쓴다. 기록이 없는 작업은 결과에서 빠진다.
    """
    jobs = sorted({(item.location, item.job_name) for item in schedules})
    rows = await _by_job(
        graphql, jobs, operation="OpsRunSeconds", limit=runs,
        fields="startTime endTime", statuses=("SUCCESS",),
    )
    found = {}
    for key, results in rows.items():
        seconds = sorted(
            float(run["endTime"] - run["startTime"]) for run in results
            if run["startTime"] is not None and run["endTime"] is not None
        )
        if seconds:
            found[key] = RunSeconds(
                median(seconds), seconds[math.ceil(len(seconds) * 0.9) - 1]
            )
    return found


async def read_last_runs(
    graphql: GraphQL, schedules: Sequence[LoadedSchedule], *, location: str
) -> dict[str, dict[str, Any]]:
    """이 앱의 작업마다 마지막 실행 하나. 작업 이름으로 찾는다."""
    jobs = sorted({(s.location, s.job_name) for s in schedules if s.location == location})
    rows = await _by_job(
        graphql, jobs, operation="OpsLastRuns", limit=1,
        fields="runId status startTime endTime",
    )
    return {job: results[0] for (_, job), results in rows.items() if results}


@dataclass(frozen=True, slots=True)
class ActiveRun:
    run_id: str
    location: str
    job_name: str
    schedule: str | None
    started: float | None


_ACTIVE = """query OpsActiveRuns {
  runs: runsOrError(filter: {statuses: [STARTING, STARTED, CANCELING]}, limit: 100) {
    __typename
    ... on Runs { results { runId pipelineName startTime tags { key value } } }
  }
}"""


async def read_active_runs(graphql: GraphQL) -> list[ActiveRun]:
    """공유 Dagster에서 지금 도는 모든 앱의 실행. 이름과 시작 시각만 읽는다."""
    data = await graphql(_ACTIVE, {})
    found = data.get("runs") or {}
    if found.get("__typename") != "Runs":
        raise ValueError("도는 실행을 읽지 못했습니다.")
    items = []
    for run in found["results"]:
        tags = {tag["key"]: tag["value"] for tag in run["tags"]}
        items.append(ActiveRun(
            run["runId"], tags.get(_LOCATION_TAG, ""), run["pipelineName"],
            tags.get("dagster/schedule_name"), run["startTime"],
        ))
    return sorted(items, key=lambda run: (run.started is None, run.started or 0.0))


async def read_together(
    graphql: GraphQL, runs: Mapping[str, tuple[float, float]], *, limit: int = 500
) -> dict[str, int]:
    """실행마다 같은 때 함께 돈 수집의 최대 수. 자신도 센다. 모든 앱의 실행을 본다.

    ``runs``는 실행 번호마다 (시작, 끝) 시각이고 20개까지 받는다. 그때 겹친 실행이 ``limit``개를
    넘어 다 읽지 못하면 적게 세지 않도록 결과에서 뺀다.
    """
    if len(runs) > _PER_REQUEST:
        raise ValueError(f"한 번에 {_PER_REQUEST}개까지 읽습니다.")
    if not runs:
        return {}
    items = list(runs.items())
    # 끝난 실행은 마지막 변경이 끝난 시각이라 시작 뒤에 바뀐 것만 읽으면 된다. 도는 실행은 마지막
    # 변경이 시작할 때라 따로 읽는다.
    filters: dict[str, object] = {"active": {"statuses": ["STARTING", "STARTED", "CANCELING"]}}
    for i, (_, (start, end)) in enumerate(items):
        filters[f"f{i}"] = {"updatedAfter": start, "createdBefore": end}
    names = ", ".join(f"${name}: RunsFilter!" for name in filters)
    body = "\n".join(
        f"{name}: runsOrError(filter: ${name}, limit: {int(limit)}) "
        "{ __typename ... on Runs { results { runId startTime endTime } } }"
        for name in filters
    )
    data = await graphql(f"query OpsTogether({names}) {{\n{body}\n}}", filters)

    def results(name: str) -> list[dict[str, Any]]:
        return list((data.get(name) or {}).get("results", ()))

    active = results("active")
    found = {}
    for i, (run_id, (start, end)) in enumerate(items):
        ended = results(f"f{i}")
        if max(len(active), len(ended)) >= limit:
            continue
        seen = {run["runId"]: run for run in (*active, *ended)}
        others = [
            (run["startTime"], run["endTime"] or math.inf)
            for run in seen.values()
            if run["runId"] != run_id and run["startTime"] is not None
            and run["startTime"] < end and (run["endTime"] or math.inf) > start
        ]
        # 함께 도는 수는 어떤 실행이 시작할 때만 늘어난다.
        moments = [start, *(at for at, _ in others if at > start)]
        found[run_id] = 1 + max(sum(a <= at < b for a, b in others) for at in moments)
    return found


def server_jobs(
    schedules: Sequence[LoadedSchedule],
    seconds: Mapping[tuple[str, str], RunSeconds],
    *,
    memory: Mapping[str, int] | None = None,
    location: str | None = None,
    timezone: str = "Asia/Seoul",
) -> tuple[list[PlannedJob], list[LoadedSchedule]]:
    """겹침 계산에 넣을 켜진 일정과, 시간대가 달라 넣지 못한 일정.

    걸린 시간을 모르는 일정은 같은 앱의 중앙값으로, 그것도 없으면 5분으로 둔다. ``memory``는
    ``location``(이 앱) 작업의 최대 메모리다. 다른 앱의 값은 모른다.
    """
    jobs, skipped = [], []
    for item in schedules:
        if not item.running:
            continue
        if (item.timezone or "UTC") != timezone:
            skipped.append(item)
            continue
        same_app = [value.long for (name, _), value in seconds.items() if name == item.location]
        fallback = median(same_app) if same_app else 300.0
        jobs.append(PlannedJob(
            app=item.location, name=item.name, cron=item.cron,
            seconds=(
                known.long if (known := seconds.get((item.location, item.job_name))) else fallback
            ),
            memory_bytes=(memory or {}).get(item.job_name) if item.location == location else None,
        ))
    return jobs, skipped


def differences(
    loaded: Sequence[LoadedSchedule],
    settings: Mapping[str, ScheduleSetting],
    *,
    location: str,
) -> list[str]:
    """저장한 값이 아직 실리지 않은 일정 이름. 잘못된 값이라 기본값을 쓴 일정은 넣지 않는다."""
    found = []
    for item in loaded:
        if item.location != location or item.default_cron is None:
            continue
        setting = settings.get(item.name)
        revision = 0 if setting is None else setting.revision
        if item.source == "invalid" and item.revision == revision:
            continue
        if item.revision != revision or item.cron != effective_cron(setting, item.default_cron):
            found.append(item.name)
    return sorted(found)


class ScheduleApplier:
    """앱의 코드 위치 하나를 맡는다. 프로세스에 하나만 두고 leader에서만 `reconcile`을 부른다.

    ``read``는 저장한 값을, ``mark``는 (일정, 번호, cron)으로 반영을 적는 함수다.
    """

    def __init__(
        self,
        graphql: GraphQL,
        *,
        location: str,
        read: Callable[[], Awaitable[Mapping[str, ScheduleSetting]]],
        mark: Callable[[str, int, str], Awaitable[object]],
        on_failure: Callable[[str], Awaitable[object]] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._graphql, self._location = graphql, location
        self._read, self._mark, self._on_failure = read, mark, on_failure
        self._clock = clock
        self._lock = asyncio.Lock()
        self._since: float | None = None
        self._failures = 0
        self._next = 0.0
        self._alerted = False

    async def ready(self) -> bool:
        """코드 위치를 정상으로 읽은 상태인지. 저장하기 전에 본다."""
        return any(s.location == self._location for s in await read_schedules(self._graphql))

    async def apply(self) -> list[str]:
        """코드 위치를 다시 읽고, 아직 맞지 않는 일정을 돌려준다. 비어 있으면 모두 반영됐다."""
        async with self._lock:
            return await self._reload() if await self._compare() else []

    async def reload(self) -> list[str]:
        """어긋남과 관계없이 다시 읽는다. 코드 위치가 오류 상태일 때도 쓴다."""
        async with self._lock:
            return await self._reload()

    async def _reload(self) -> list[str]:
        data = await self._graphql(_RELOAD, {"name": self._location})
        state = ((data.get("change") or {}).get("locationOrLoadError") or {}).get("__typename")
        if state != "RepositoryLocation":
            raise ScheduleReloadError
        return await self._compare()

    async def _compare(self) -> list[str]:
        loaded = await read_schedules(self._graphql)
        if not any(item.location == self._location for item in loaded):
            raise ScheduleReloadError
        settings = await self._read()
        waiting = differences(loaded, settings, location=self._location)
        for item in loaded:
            setting = settings.get(item.name)
            if (
                item.location == self._location and item.name not in waiting
                and setting is not None and not setting.applied and item.source != "invalid"
            ):
                await self._mark(item.name, setting.revision, item.cron)
        return waiting

    async def reconcile(self) -> None:
        """1분마다 부른다. 2분 넘게 어긋나 있으면 다시 읽고, 세 번 실패하면 한 번 알린다."""
        now = self._clock()
        try:
            async with self._lock:
                waiting = await self._compare()
        except ScheduleReloadError:
            waiting = [self._location]
        if not waiting:
            self._since, self._failures, self._next, self._alerted = None, 0, 0.0, False
            return
        if self._since is None:
            self._since = now
        if now - self._since < 120 or now < self._next:
            return
        try:
            waiting = await self.reload()
        except Exception:  # noqa: BLE001 - 다음 차례에 다시 시도한다. 원문에는 내부 주소가 있을 수 있다.
            pass
        if waiting:
            self._failures += 1
            self._next = now + min(120 * 2**self._failures, 3600)
            if self._failures >= 3 and not self._alerted and self._on_failure is not None:
                self._alerted = True
                await self._on_failure(self._location)


class ScheduleReloadError(RuntimeError):
    """코드 위치를 읽지 못했다. 그 앱의 일정이 모두 멈춰 있을 수 있다."""

    code = "LOCATION_RELOAD_FAILED"

    def __init__(self) -> None:
        super().__init__("코드 위치를 다시 읽지 못했습니다.")
