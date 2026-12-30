# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""저장한 수집 주기를 실제 일정에 반영하고 맞는지 확인한다. 공유 Dagster의 일정도 읽는다.

GraphQL 호출 함수는 앱이 준다(`kortravelcommon.dagster_ops.GraphQL`). 응답 본문 전체를 돌려준다.
앱이 Dagster 주소를 소유하고 요청마다 시간 제한을 둔다. 제한은 코드 위치를 다시 읽는 데 걸리는
시간보다 길어야 한다. 관리 API에서 쓰며 Dagster를 import하지 않는다.
"""

from __future__ import annotations

import asyncio
import math
import re
import time
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from statistics import median
from typing import Any

from .cron_period import cron_fires, cron_key
from .dagster_ops import GraphQL, GraphQLShapeError, graphql_data
from .dagster_schedule_settings import (
    CADENCE_KEY,
    DEFAULT_CRON_KEY,
    LABEL_KEY,
    REGULAR_CRON_KEY,
    REVISION_KEY,
    SOURCE_KEY,
    WORK_JOB_KEY,
)
from .ops.dagster_actions import _RELOAD
from .schedule_overlap import PlannedJob
from .schedule_settings import ScheduleSetting, effective_cron

__all__ = [
    "ActiveRun",
    "LoadedSchedule",
    "PastRun",
    "RunLimits",
    "RunSeconds",
    "ScheduleApplier",
    "ScheduleReloadError",
    "differences",
    "matches_setting",
    "most_together",
    "read_active_runs",
    "read_together",
    "read_last_runs",
    "read_run_history",
    "read_run_limits",
    "read_run_seconds",
    "planned_job",
    "read_schedules",
    "read_sensors",
    "server_jobs",
    "usual_seconds",
]

_SCHEDULES = """query OpsServerSchedules {
  repositoriesOrError {
    __typename
    ... on RepositoryConnection { nodes {
      name location { name }
      jobs { name tags { key value } runTags { key value } }
      schedules {
        name cronSchedule executionTimezone pipelineName scheduleState { status }
        metadataEntries { label ... on TextMetadataEntry { text } }
      }
    } }
  }
}"""
_LOCATION_TAG = "dagster/code_location"
_PRIORITY_TAG = "dagster/priority"
_CATCH_UP = "_catch_up"
"""`dagster_catch_up`의 보충 일정 이름. 그 모듈은 Dagster를 import해 여기서 쓸 수 없다."""


@dataclass(frozen=True, slots=True)
class LoadedSchedule:
    """코드 위치에 실려 있는 일정 하나. 상태 행이 아니라 정의에서 읽은 cron이다."""

    location: str
    repository: str
    name: str
    job_name: str
    """실제로 일하는 job. 일정이 때만 확인하면 일정이 띄우는 job과 다르다."""
    cron: str
    timezone: str | None
    running: bool
    default_cron: str | None
    source: str | None
    revision: int | None
    label: str | None = None
    cadence: str | None = None
    regular_cron: str | None = None
    """``cron`` 가운데 정기로 도는 시각. 나머지는 앞 회차가 실패했을 때처럼 조건이 맞아야 돈다."""
    conditional: bool = False
    """빠진 회차만 채우는 보충 일정. 평소에는 돌지 않는다."""
    run_tags: Mapping[str, str] = field(default_factory=dict)
    only_checks: bool = False
    """일정은 때만 확인하고 ``job_name``은 다른 길로 뜬다."""

    unreadable: frozenset[str] = frozenset()
    """해석하지 못한 칸(``cron``, ``regular_cron``). 다른 앱이 잘못 적어도 이 앱의 화면은 나온다."""

    @property
    def uncounted(self) -> bool:
        """언제 돌지 미리 알 수 없어 겹침 예상에서 뺀다."""
        return self.conditional or (self.only_checks and self.regular_cron is None)


def _readable(raw: str | None) -> str | None:
    """해석되는 cron만. 다른 앱의 값이라 틀려도 오류를 내지 않는다."""
    if raw is None:
        return None
    try:
        key = cron_key(raw)
        cron_fires(key, datetime(2027, 1, 1), datetime(2027, 1, 2))
    except (ValueError, RecursionError):
        return None
    return key


async def read_schedules(
    graphql: GraphQL, *, work_jobs: Mapping[tuple[str, str], str] | None = None
) -> list[LoadedSchedule]:
    """공유 Dagster에 실린 모든 앱의 일정. 읽지 못한 코드 위치의 일정은 빠진다.

    ``work_jobs``는 (코드 위치, 일정)마다 실제로 일하는 job이다. 없으면 일정의 metadata를 본다.
    """
    data = graphql_data(await graphql(_SCHEDULES, {}))
    found = data.get("repositoriesOrError") or {}
    if found.get("__typename") != "RepositoryConnection":
        raise ValueError("Dagster 일정 목록을 읽지 못했습니다.")
    items = []
    for repository in found["nodes"]:
        # job이 `run_tags`를 따로 주지 않으면 `tags`가 실행에도 붙지만 `runTags`에는 나오지 않는다.
        tags = {
            job["name"]: {tag["key"]: tag["value"] for tag in job["runTags"] or job["tags"]}
            for job in repository.get("jobs", ())
        }
        jobs = {schedule["name"]: schedule["pipelineName"] for schedule in repository["schedules"]}
        for schedule in repository["schedules"]:
            name = schedule["name"]
            meta = {e["label"]: e.get("text") for e in schedule["metadataEntries"]}
            keys = (DEFAULT_CRON_KEY, SOURCE_KEY, REVISION_KEY)
            if any(sum(e["label"] == key for e in schedule["metadataEntries"]) > 1 for key in keys):
                meta.pop(REVISION_KEY, None)
            revision = meta.get(REVISION_KEY) or ""
            location = repository["location"]["name"]
            cron = _readable(schedule["cronSchedule"])
            regular = _readable(meta.get(REGULAR_CRON_KEY))
            job = (work_jobs or {}).get((location, name)) or meta.get(WORK_JOB_KEY)
            if job == schedule["pipelineName"]:  # 자기 job을 적었으면 때만 확인하는 일정이 아니다.
                job = None
            items.append(LoadedSchedule(
                location=location,
                repository=repository["name"],
                name=name,
                job_name=job or schedule["pipelineName"],
                cron=cron or " ".join(schedule["cronSchedule"].split()),
                timezone=schedule["executionTimezone"],
                running=schedule["scheduleState"]["status"] == "RUNNING",
                default_cron=_readable(meta.get(DEFAULT_CRON_KEY)),
                source=meta.get(SOURCE_KEY),
                revision=int(revision) if re.fullmatch(r"[0-9]{1,18}", revision) else None,
                label=meta.get(LABEL_KEY),
                cadence=meta.get(CADENCE_KEY),
                regular_cron=regular,
                conditional=name.endswith(_CATCH_UP)
                and jobs.get(name.removesuffix(_CATCH_UP)) == schedule["pipelineName"],
                run_tags=tags.get(job or schedule["pipelineName"], {}),
                only_checks=job is not None,
                unreadable=frozenset(name for name, bad in (
                    ("cron", cron is None),
                    ("regular_cron", regular is None and meta.get(REGULAR_CRON_KEY) is not None),
                ) if bad),
            ))
    return sorted(items, key=lambda item: (item.location, item.name))


_SENSORS = """query OpsSensors {
  repositoriesOrError {
    __typename
    ... on RepositoryConnection { nodes {
      location { name } sensors { name sensorState { status } }
    } }
  }
}"""


async def read_sensors(graphql: GraphQL, *, location: str) -> dict[str, bool]:
    """이 코드 위치의 감지기마다 켜져 있는지."""
    data = graphql_data(await graphql(_SENSORS, {}))
    found = data.get("repositoriesOrError") or {}
    if found.get("__typename") != "RepositoryConnection":
        raise ValueError("Dagster 감지기 목록을 읽지 못했습니다.")
    return {
        sensor["name"]: sensor["sensorState"]["status"] == "RUNNING"
        for repository in found["nodes"] if repository["location"]["name"] == location
        for sensor in repository["sensors"]
    }


JOBS_PER_REQUEST = 20


@dataclass(frozen=True, slots=True)
class RunSeconds:
    """성공한 실행이 걸린 시간. ``long``은 긴 쪽(90%)이다."""

    typical: float
    long: float
    pools: tuple[str, ...] = ()
    """마지막 실행이 쓴 Dagster pool."""
    samples: tuple[float, ...] = ()
    """걸린 시간의 기록. 기록이 없어 다른 수집의 값을 빌렸으면 비어 있다."""


async def runs_by_job(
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
    for offset in range(0, len(jobs), JOBS_PER_REQUEST):
        part = jobs[offset : offset + JOBS_PER_REQUEST]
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
        data = graphql_data(
            await graphql(f"query {operation}({names}) {{\n{body}\n}}", variables)
        )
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
    rows = await runs_by_job(
        graphql, jobs, operation="OpsRunSeconds", limit=runs,
        fields="startTime endTime allPools", statuses=("SUCCESS",),
    )
    found = {key: run_seconds(results) for key, results in rows.items()}
    return {key: seconds for key, seconds in found.items() if seconds is not None}


def run_seconds(results: Sequence[Mapping[str, Any]]) -> RunSeconds | None:
    """한 작업의 성공한 실행(새것부터)이 걸린 시간."""
    seconds = sorted(
        float(run["endTime"] - run["startTime"]) for run in results
        if run["startTime"] is not None and run["endTime"] is not None
    )
    if not seconds:
        return None
    return RunSeconds(
        median(seconds), seconds[math.ceil(len(seconds) * 0.9) - 1],
        tuple(results[0].get("allPools") or ()), tuple(seconds),
    )


async def read_last_runs(
    graphql: GraphQL, schedules: Sequence[LoadedSchedule], *, location: str,
    others: Iterable[str] = (),
) -> dict[str, dict[str, Any]]:
    """이 앱의 작업마다 마지막 실행 하나. ``others``는 일정이 없는 작업의 이름이다."""
    jobs = sorted({
        *((s.location, s.job_name) for s in schedules if s.location == location),
        *((location, job) for job in others),
    })
    rows = await runs_by_job(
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
    data = graphql_data(await graphql(_ACTIVE, {}))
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
    if len(runs) > JOBS_PER_REQUEST:
        raise ValueError(f"한 번에 {JOBS_PER_REQUEST}개까지 읽습니다.")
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
    data = graphql_data(await graphql(f"query OpsTogether({names}) {{\n{body}\n}}", filters))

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


_HISTORY = """query OpsRunHistory($filter: RunsFilter!, $cursor: String, $limit: Int!) {
  runs: runsOrError(filter: $filter, cursor: $cursor, limit: $limit) {
    __typename
    ... on Runs { results {
      runId pipelineName startTime endTime repositoryOrigin { repositoryLocationName }
    } }
  }
}"""


@dataclass(frozen=True, slots=True)
class PastRun:
    location: str
    job_name: str
    start: float
    end: float
    run_id: str = field(default="", compare=False)


def past_run(location: str, job: str, run: Mapping[str, Any]) -> PastRun | None:
    """시작하고 끝난 실행만."""
    if run["startTime"] is None or run["endTime"] is None:
        return None
    return PastRun(location, job, run["startTime"], run["endTime"], run["runId"])


async def read_run_history(
    graphql: GraphQL, *, since: float, page: int = 500, pages: int = 40
) -> list[PastRun]:
    """``since``(epoch 초) 뒤에 끝난 모든 앱의 실행. 양이 많으니 결과를 오래 다시 쓴다."""
    found: list[PastRun] = []
    cursor: str | None = None
    for _ in range(pages):
        data = graphql_data(await graphql(_HISTORY, {
            "filter": {"updatedAfter": since}, "cursor": cursor, "limit": page,
        }))
        runs = data.get("runs") or {}
        if runs.get("__typename") != "Runs":
            raise ValueError("지난 실행을 읽지 못했습니다.")
        for run in runs["results"]:
            origin = run["repositoryOrigin"] or {}
            past = past_run(origin.get("repositoryLocationName", ""), run["pipelineName"], run)
            if past is not None:
                found.append(past)
        if len(runs["results"]) < page:
            return found
        cursor = runs["results"][-1]["runId"]
    raise ValueError("지난 실행이 너무 많아 다 읽지 못했습니다.")


def most_together(runs: Sequence[PastRun]) -> dict[tuple[str, str], int]:
    """(코드 위치, 작업)마다 도는 동안 함께 돈 수집의 최대 수. 자신도 센다."""
    found: dict[tuple[str, str], int] = {}
    active: list[PastRun] = []
    for run in sorted(runs, key=lambda item: item.start):
        # 함께 도는 수는 어떤 실행이 시작할 때만 늘어난다.
        active = [other for other in active if other.end > run.start] + [run]
        for other in active:
            key = (other.location, other.job_name)
            found[key] = max(found.get(key, 0), len(active))
    return found


_LIMITS = """query OpsRunLimits {
  instance {
    runQueueConfig { maxConcurrentRuns tagConcurrencyLimitsYaml }
    poolConfig { poolGranularity defaultPoolLimit }
    concurrencyLimits { concurrencyKey limit }
  }
}"""


@dataclass(frozen=True, slots=True)
class RunLimits:
    """공유 Dagster의 동시 실행 제한."""

    total: int | None = None
    """한 번에 돌 수 있는 실행 수. 제한이 없으면 비운다."""
    tags: tuple[tuple[str, str | None, bool, int], ...] = ()
    """(tag 이름, 값, 값마다 따로 세는지, 자리 수). 값이 없으면 그 tag가 붙은 모두다."""
    pools: Mapping[str, int] = field(default_factory=dict)
    default_pool: int | None = None

    def slots(self, tags: Mapping[str, str], pools: Sequence[str]) -> tuple[tuple[str, int], ...]:
        """이 실행이 자리를 쓰는 묶음.

        Dagster처럼 tag 전체, tag의 한 값, 값마다 따로 세는 제한은 서로 다른 묶음이다. 같은 묶음을
        두 번 적으면 뒤에 적은 것을 쓴다.
        """
        found = {}
        for key, value, each, limit in self.tags:
            if key in tags and (value is None or tags[key] == value):
                name = f"{key}={value}" if value is not None else (
                    f"{key} 값마다 {tags[key]}" if each else key
                )
                found[name] = limit
        for pool in pools:
            size = self.pools.get(pool, self.default_pool)
            if size is not None:
                found[f"pool {pool}"] = size
        return tuple(found.items())


async def read_run_limits(graphql: GraphQL) -> RunLimits:
    """`dagster.yaml`의 전체, tag, pool 제한."""
    import yaml

    instance = graphql_data(await graphql(_LIMITS, {}))["instance"]
    queue, pool = instance["runQueueConfig"] or {}, instance["poolConfig"] or {}
    total = queue.get("maxConcurrentRuns")
    tags = []
    for item in yaml.safe_load(queue.get("tagConcurrencyLimitsYaml") or "[]"):
        value = item.get("value")
        each = isinstance(value, dict) and value.get("applyLimitPerUniqueValue") is True
        tags.append((item["key"], value if isinstance(value, str) else None, each, item["limit"]))
    # op 단위 pool은 세지 않는다. Dagster는 처음 도는 op가 모두 꽉 찬 pool을 쓰면 실행도 줄
    # 세우지만, 이 응답만으로는 어느 op가 처음 도는지 모른다.
    by_run = pool.get("poolGranularity") == "run"
    return RunLimits(
        total=None if total is None or total < 0 else total,
        tags=tuple(tags),
        pools={
            item["concurrencyKey"]: item["limit"] for item in instance["concurrencyLimits"]
            if item["limit"] is not None
        } if by_run else {},
        default_pool=pool.get("defaultPoolLimit") if by_run else None,
    )


def server_jobs(
    schedules: Sequence[LoadedSchedule],
    seconds: Mapping[tuple[str, str], RunSeconds],
    *,
    limits: RunLimits | None = None,
    timezone: str = "Asia/Seoul",
) -> tuple[list[PlannedJob], list[LoadedSchedule]]:
    """겹침 계산에 넣을 켜진 일정과, 시간대가 다르거나 cron을 해석하지 못해 넣지 못한 일정.

    정기로 도는 시각만 넣고 보충 일정은 뺀다. 걸린 시간을 모르는 일정은 같은 앱의 중앙값으로,
    그것도 없으면 5분으로 둔다.
    """
    jobs, skipped = [], []
    for item in schedules:
        if not item.running:
            continue
        if (item.timezone or "UTC") != timezone or "cron" in item.unreadable:
            skipped.append(item)
            continue
        if not item.uncounted:
            jobs.append(planned_job(item, seconds, limits=limits))
    return jobs, skipped


def planned_job(
    item: LoadedSchedule, seconds: Mapping[tuple[str, str], RunSeconds],
    *, limits: RunLimits | None = None,
) -> PlannedJob:
    known = usual_seconds(item, seconds)
    tags = {**item.run_tags, _LOCATION_TAG: item.location}
    priority = tags.get(_PRIORITY_TAG, "0")
    return PlannedJob(
        app=item.location, name=item.name, cron=item.regular_cron or item.cron,
        seconds=known.typical, long_seconds=known.long,
        slots=limits.slots(tags, known.pools) if limits else (),
        priority=int(priority) if re.fullmatch(r"-?[0-9]{1,18}", priority) else 0,
        samples=known.samples,
    )


def usual_seconds(
    item: LoadedSchedule, seconds: Mapping[tuple[str, str], RunSeconds]
) -> RunSeconds:
    """걸리는 시간. 기록이 없으면 같은 앱의 중앙값, 그것도 없으면 5분이다."""
    if known := seconds.get((item.location, item.job_name)):
        return known
    same_app = [value for (name, _), value in seconds.items() if name == item.location]
    if not same_app:
        return RunSeconds(300.0, 300.0)
    return RunSeconds(
        median(value.typical for value in same_app), median(value.long for value in same_app)
    )


def matches_setting(
    item: LoadedSchedule | None, setting: ScheduleSetting | None, default: str,
) -> bool:
    """이름과 위치로 하나만 찾은 정의가 저장한 주기와 같은지 확인한다."""
    return (
        item is not None and item.default_cron == default and "cron" not in item.unreadable
        and (setting is None or setting.schedule == item.name)
        and item.revision == (setting.revision if setting else 0)
        and item.source == ("setting" if setting and setting.cron is not None else "default")
        and item.cron == effective_cron(setting, default)
    )


def _comparison(
    loaded: Sequence[LoadedSchedule], settings: Mapping[str, ScheduleSetting],
    location: str, defaults: Mapping[str, str] | None,
) -> tuple[dict[str, LoadedSchedule], list[str], list[str]]:
    """확인된 정의, 다시 읽을 일정, 같은 번호를 다시 읽어도 고쳐지지 않을 일정을 나눈다."""
    here: dict[str, LoadedSchedule | None] = {}
    for item in loaded:
        if item.location == location:
            here[item.name] = None if item.name in here else item
    confirmed: dict[str, LoadedSchedule] = {}
    retry, invalid = [], []
    names = set(settings) | {
        name for name, row in here.items() if row is not None and row.default_cron is not None
    }
    if defaults is not None:
        names.intersection_update(defaults)
    for name in sorted(names):
        item, setting = here.get(name), settings.get(name)
        default = defaults[name] if defaults is not None else (
            item.default_cron if item is not None else None
        )
        if item is None or not default or item.default_cron != default:
            retry.append(name)
        elif matches_setting(item, setting, default):
            confirmed[name] = item
        elif (
            setting is not None and setting.cron is not None and item.source == "invalid"
            and item.revision == setting.revision and item.cron == default
        ):
            invalid.append(name)
        else:
            retry.append(name)
    return confirmed, retry, invalid


def differences(
    loaded: Sequence[LoadedSchedule],
    settings: Mapping[str, ScheduleSetting],
    *,
    location: str,
    defaults: Mapping[str, str] | None = None,
) -> list[str]:
    """다시 읽을 일정. 잘못된 값의 기본값 대체는 재시도하지 않는다."""
    return _comparison(loaded, settings, location, defaults)[1]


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
        self._defaults: dict[str, str] | None = None

    def manage(self, defaults: Mapping[str, str]) -> None:
        """현재 앱의 카탈로그에 없는 옛 DB 행은 다시 읽을 대상에서 뺀다."""
        self._defaults = dict(defaults)

    async def ready(self, schedule: str | None = None) -> bool:
        """저장할 일정이 이 위치에 한 번만 등록되어 있고 메타데이터가 온전한지 본다."""
        rows = [s for s in await read_schedules(self._graphql) if s.location == self._location]
        if schedule is None:
            return bool(rows)
        found = [s for s in rows if s.name == schedule]
        return (
            len(found) == 1 and found[0].default_cron is not None
            and (self._defaults is None or found[0].default_cron == self._defaults.get(schedule))
            and found[0].source in ("default", "setting", "invalid")
            and found[0].revision is not None and "cron" not in found[0].unreadable
        )

    async def apply(self) -> list[str]:
        """다시 읽을 필요가 있을 때만 읽고, 확인되지 않은 일정을 돌려준다."""
        async with self._lock:
            retry, invalid = await self._compare()
            return await self._reload() if retry else invalid

    async def reload(self) -> list[str]:
        """어긋남과 관계없이 다시 읽는다. 코드 위치가 오류 상태일 때도 쓴다."""
        async with self._lock:
            return await self._reload()

    async def _reload(self, *, retry_only: bool = False) -> list[str]:
        data = graphql_data(await self._graphql(_RELOAD, {"name": self._location}))
        state = ((data.get("change") or {}).get("locationOrLoadError") or {}).get("__typename")
        if state != "RepositoryLocation":
            raise ScheduleReloadError
        retry, invalid = await self._compare()
        return retry if retry_only else sorted(retry + invalid)

    async def _compare(self) -> tuple[list[str], list[str]]:
        loaded = await read_schedules(self._graphql)
        if not any(item.location == self._location for item in loaded):
            raise ScheduleReloadError
        settings = await self._read()
        confirmed, retry, invalid = _comparison(loaded, settings, self._location, self._defaults)
        for name, item in confirmed.items():
            setting = settings.get(name)
            if setting is not None and not setting.applied:
                await self._mark(name, setting.revision, item.cron)
        # 직접 반영과 재시도 모두 성공한 순간부터 다음 장애를 독립적으로 센다.
        if not retry:
            self._since, self._failures, self._next, self._alerted = None, 0, 0.0, False
        return retry, invalid

    async def reconcile(self) -> None:
        """1분마다 부른다. 2분 넘게 어긋나 있으면 다시 읽고, 세 번 실패하면 한 번 알린다."""
        async with self._lock:
            now = self._clock()
            try:
                waiting, _ = await self._compare()
            except ScheduleReloadError:
                waiting = [self._location]
            if not waiting:
                return
            if self._since is None:
                self._since = now
            if now - self._since < 120 or now < self._next:
                return
            try:
                waiting = await self._reload(retry_only=True)
            except GraphQLShapeError:
                raise
            except Exception:  # noqa: BLE001 - 다음 차례에 재시도한다. 원문에는 내부 주소가 있을 수 있다.
                pass
            if not waiting:
                return
            self._failures += 1
            self._next = now + min(120 * 2**min(self._failures, 5), 3600)
            if self._failures < 3 or self._alerted or self._on_failure is None:
                return
            self._alerted = True
            notify = self._on_failure
        await notify(self._location)


class ScheduleReloadError(RuntimeError):
    """코드 위치를 읽지 못했다. 그 앱의 일정이 모두 멈춰 있을 수 있다."""

    code = "LOCATION_RELOAD_FAILED"

    def __init__(self) -> None:
        super().__init__("코드 위치를 다시 읽지 못했습니다.")
