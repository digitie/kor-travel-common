# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 화면의 조회와 저장을 실제 PostgreSQL과 가짜 Dagster로 본다."""

from __future__ import annotations

import asyncio
import secrets
import threading
from collections.abc import AsyncIterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from time import monotonic, sleep
from types import SimpleNamespace
from typing import Any, cast
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import MetaData, insert, text
from sqlalchemy.ext.asyncio import AsyncEngine

from kortravelcommon.collection_load import collection_load_tables
from kortravelcommon.collection_spec import (
    INTERNAL,
    NOT_REQUIRED,
    Cadence,
    CollectionCatalog,
    CollectionSpec,
    CollectionTargets,
    EditRule,
    LoopCollection,
    LoopRun,
    LoopState,
    Quota,
    Recommendation,
    SensorCollection,
    check_collections,
)
from kortravelcommon.cron_period import cron_key
from kortravelcommon.dagster_ops import GraphQLShapeError
from kortravelcommon.dagster_schedule_settings import (
    DEFAULT_CRON_KEY,
    LABEL_KEY,
    REGULAR_CRON_KEY,
    REVISION_KEY,
    SOURCE_KEY,
)
from kortravelcommon.ops import collection_console
from kortravelcommon.ops.action_handler import ActionAccess
from kortravelcommon.ops.collection_console import CollectionConsole
from kortravelcommon.ops.models import OpsActionRequest
from kortravelcommon.ops.read_router import (
    OpsReadError,
    OpsReaders,
    OpsReadQuery,
    build_ops_read_router,
)
from kortravelcommon.overlap_forecast import ForecastStopped
from kortravelcommon.schedule_apply import LoadedSchedule, RunSeconds, ScheduleApplier, server_jobs
from kortravelcommon.schedule_settings import (
    mark_applied,
    read_settings,
    save_setting,
    schedule_settings_table,
)

pytestmark = [pytest.mark.pg, pytest.mark.anyio]

NOW = datetime(2026, 12, 23, 11, 38)
RECOMMENDED = "45 2-22/4 * * *"
ACCESS = ActionAccess(
    "kim", frozenset({"ops:read"}), frozenset({"schedule.set_cron", "schedule.clear_cron"})
)
URL = "https://www.data.go.kr/data/15000001/openapi.do"


def _spec(name: str, cron: Any, *, owner: bool = False, **changes: Any) -> CollectionSpec:
    return CollectionSpec(**({
        "schedule": name, "label": f"{name} 수집", "kind": "timetable", "provides": "시각",
        "source": "기관", "source_update": "하루 한 번", "terms": "출처 표시",
        "quota": Quota(daily_limit=1000, daily_share=300),
        "apply_url": NOT_REQUIRED, "docs_url": URL,
        "recommended": Recommendation(cron=cron, reason="겹치지 않는다", decided_by_owner=owner),
        "edit": EditRule() if owner else EditRule(
            editable=frozenset({"interval", "time"}), min_interval=timedelta(hours=2),
            max_interval=timedelta(days=1), calls_per_run=30, budget_group="g",
        ),
    } | changes))


CATALOG = CollectionCatalog(
    (
        _spec("ferry", "45 2-22/4 * * *"),
        _spec("rest", "25 */4 * * *"),
        _spec("landslide", ("20 * * 5-10 *", "20 1,5,9,13,17,21 * 1-4,11-12 *"), owner=True),
        _spec("amenity", "20 4 2-8 1,7 *", owner=True,
              cadence=Cadence(every="6개월에 한 번", mode="retry")),
        CollectionSpec(
            schedule="purge", label="정리", kind=INTERNAL, provides="지난 기록 삭제",
            recommended=Recommendation(cron="20 4 * * *", reason="한가한 때"),
            edit=EditRule(locked_reason="운영 작업"),
        ),
    ),
    {
        "ferry": "45 */4 * * *", "rest": "25 */4 * * *",
        "landslide": ("20 * * 5-10 *", "20 1,5,9,13,17,21 * 1-4,11-12 *"),
        "amenity": "20 4 2-8 1,7 *", "purge": "20 4 * * *",
    },
)


@dataclass
class World:
    """저장한 값을 다시 읽을 때 싣는 Dagster. ``weather``는 다른 앱이다."""

    engine: AsyncEngine
    table: Any
    loads: Any
    broken: bool = False
    missing: bool = False
    """코드 위치가 실리지 않아 일정이 하나도 보이지 않는 상태. 다시 읽으면 풀린다."""
    crons: dict[str, tuple[str, int]] | None = None
    limits: Any = field(default_factory=lambda: {
        "runQueueConfig": {"maxConcurrentRuns": 4, "tagConcurrencyLimitsYaml": None},
        "poolConfig": None, "concurrencyLimits": [],
    })
    """동시 실행 제한. 예외를 넣으면 읽지 못한다."""
    slow: float = 0
    """동시 실행 제한을 읽는 데 걸리는 시간."""
    lengths: dict[str, list[float]] = field(default_factory=dict)
    """작업마다 지난 성공 실행이 걸린 시간. 없으면 30분씩 열두 번이다."""
    sensors: dict[str, str] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    changed: list[dict[str, Any]] = field(default_factory=list)
    """앞에 읽은 뒤에 바뀐 실행."""
    active: list[dict[str, Any]] | None = None
    others: list[dict[str, Any]] = field(default_factory=list)
    last: dict[str, tuple[datetime, datetime]] = field(default_factory=dict)
    """작업마다 마지막 실행의 시작과 끝. 없으면 옛날에 1분 돈 실행이다."""
    stopped: set[str] = field(default_factory=set)

    async def graphql(self, query: str, variables: dict[str, object]) -> dict[str, Any]:
        self.calls.append(query.split("(")[0].split("{")[0].split()[1])
        if "OpsRunLimits" in query:
            await asyncio.sleep(self.slow)
            if isinstance(self.limits, Exception):
                raise self.limits
        return {"data": await self._data(query, variables)}

    async def _data(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "OpsRunLimits" in query:
            return {"instance": self.limits}
        if "OpsRunChanges" in query:
            return {"runs": {"__typename": "Runs", "results": self.changed}}
        if "OpsRunHistory" in query:
            return {"runs": {"__typename": "Runs", "results": self.history}}
        if "reloadRepositoryLocation" in query:
            if self.broken:
                return {"change": {"locationOrLoadError": {"__typename": "PythonError"}}}
            self.missing = False
            stored = await self.read()
            self.crons = {name: (row.cron, row.revision) for name, row in stored.items()}
            return {"change": {"locationOrLoadError": {"__typename": "RepositoryLocation"}}}
        if "OpsRunSeconds" in query:
            return {
                name.replace("f", "r"): {"results": [
                    {"runId": f"{name}-{i}", "status": "SUCCESS", "creationTime": 0.0,
                     "startTime": 0.0, "endTime": seconds, "allPools": []}
                    for i, seconds in enumerate(
                        self.lengths.get(asked["pipelineName"], [1800.0] * 12)
                    )
                ]}
                for name, asked in variables.items()
            }
        if "OpsSensors" in query:
            return {"repositoriesOrError": {"__typename": "RepositoryConnection", "nodes": [
                {"location": {"name": "ours"}, "sensors": [
                    {"name": name, "sensorState": {"status": status}}
                    for name, status in self.sensors.items()
                ]},
                {"location": {"name": "weather"}, "sensors": [
                    {"name": "dispatch", "sensorState": {"status": "STOPPED"}},
                ]},
            ]}}
        if "OpsLastRuns" in query:
            return {name.replace("f", "r"): {"results": [
                {"runId": "a" * 36, "status": "SUCCESS", "creationTime": 1.0,
                 "startTime": 1.0, "endTime": 61.0}
                if (run := self.last.get(asked["pipelineName"])) is None else
                {"runId": "z" * 36, "status": "SUCCESS", "creationTime": run[0].timestamp(),
                 "startTime": run[0].timestamp(), "endTime": run[1].timestamp()}
            ]} for name, asked in variables.items()
                if asked["pipelineName"] in ("ferry_job", "source_scan")}
        if "OpsTogether" in query:
            return {"active": {"results": [{"runId": "x", "startTime": 0.0, "endTime": None}]},
                    "f0": {"results": [{"runId": "y", "startTime": 0.0, "endTime": 1.0}]}}
        if "OpsActiveRuns" in query:
            return {"runs": {"__typename": "Runs", "results": self.active or [
                _run("own-run", "ours", "ferry"), _run("their-run", "weather", "forecast"),
            ]}}
        return {"repositoriesOrError": {"__typename": "RepositoryConnection", "nodes": [
            {"name": "r", "location": {"name": "ours"}, "schedules": [
                self._node(name, cron) for name, cron in CATALOG.schedules.items()
                if not self.missing
            ]},
            {"name": "r", "location": {"name": "weather"}, "schedules": [
                _schedule("forecast", "40 */4 * * *", {LABEL_KEY: "단기예보"}),
                _schedule("air", "35 0,8,16 * * *", {}),
                _schedule("overseas", "0 5 * * *", {}, timezone="UTC"),
                *self.others,
            ]},
        ]}}

    def _node(self, name: str, default: Any) -> dict[str, Any]:
        cron, revision = (self.crons or {}).get(name, (None, 0))
        text_default = default if isinstance(default, str) else str(list(default))
        node = _schedule(name, cron or text_default, {
            DEFAULT_CRON_KEY: text_default if isinstance(default, str) else
            '["' + '", "'.join(default) + '"]',
            SOURCE_KEY: "setting" if cron else "default", REVISION_KEY: str(revision),
        })
        if name in self.stopped:
            node["scheduleState"] = {"status": "STOPPED"}
        return node

    async def read(self) -> Any:
        async with self.engine.begin() as conn:
            return await conn.run_sync(lambda c: read_settings(c, self.table))

    async def mark(self, schedule: str, revision: int, cron: str) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(lambda c: mark_applied(
                c, self.table, schedule=schedule, revision=revision, cron=cron
            ))

    def console(self, **changes: Any) -> CollectionConsole:
        return CollectionConsole(changes.pop("catalog", CATALOG), **({
            "location": "ours", "graphql": self.graphql, "engine": lambda: self.engine,
            "settings_table": self.table, "load_tables": self.loads,
            "applier": ScheduleApplier(
                self.graphql, location="ours", read=self.read, mark=self.mark
            ),
            "app_labels": {"ours": "교통", "weather": "날씨"}, "budgets": lambda: {"g": 500},
            "now": lambda: NOW,
        } | changes))


def _run(run_id: str, location: str, schedule: str) -> dict[str, Any]:
    return {"runId": run_id, "pipelineName": f"{schedule}_job", "startTime": 100.0, "tags": [
        {"key": "dagster/code_location", "value": location},
        {"key": "dagster/schedule_name", "value": schedule},
    ]}


def _schedule(
    name: str, cron: str, meta: dict[str, str], timezone: str = "Asia/Seoul"
) -> dict[str, Any]:
    return {
        "name": name, "cronSchedule": cron, "executionTimezone": timezone,
        "pipelineName": f"{name}_job", "scheduleState": {"status": "RUNNING"},
        "metadataEntries": [{"label": k, "text": v} for k, v in meta.items()],
    }


@pytest.fixture
async def world(admin_engine: AsyncEngine) -> AsyncIterator[World]:
    schema = f"t_{secrets.token_hex(4)}"
    metadata = MetaData()
    table = schedule_settings_table(metadata, schema=schema)
    loads = collection_load_tables(metadata, schema=schema)
    async with admin_engine.begin() as conn:
        await conn.execute(text(f"CREATE SCHEMA {schema}"))
        await conn.run_sync(metadata.create_all)
    try:
        yield World(admin_engine, table, loads)
    finally:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))


async def _get(console: CollectionConsole, path: str, status: int = 200) -> Any:
    """화면처럼 겹침을 다 셀 때까지 다시 읽는다. 한 번만 읽으려면 `_once`를 쓴다."""
    async with asyncio.timeout(30):
        while _pending(data := await _once(console, path, status)):
            await asyncio.sleep(0.02)
        return data


def _pending(data: Any) -> bool:
    if not data:
        return False
    items = data.get("items") or [data.get("collection") or {}]
    return data.get("overlap") == "pending" or data.get("recommended_pending", False) or any(
        i.get("overlap_pending") or i.get("recent_together_pending") for i in items
    )


async def _idle(console: CollectionConsole) -> None:
    """뒤에서 세는 일이 끝나기를 기다린다."""
    while (task := console._looking) is not None and not task.done():
        await asyncio.wait({task})


async def _asking(console: CollectionConsole, query: OpsReadQuery) -> Any:
    """화면처럼 겹침이 채워질 때까지 다시 묻는다."""
    async with asyncio.timeout(30):
        while (found := (await console.read_preview(query)).data).overlap == "pending":
            await asyncio.sleep(0.02)
        return found


async def _once(console: CollectionConsole, path: str, status: int = 200) -> Any:
    app = FastAPI()
    app.include_router(build_ops_read_router(
        OpsReaders(**console.readers()), authenticate=lambda: ACCESS, request_id=lambda _: "r",
    ))
    async with AsyncClient(transport=ASGITransport(app), base_url="http://t") as client:
        response = await client.get(path)
    assert response.status_code == status, response.text
    return response.json().get("data")


def _request(
    schedule: str, cron: str | None, revision: int = 0, *, shown: str | None = None
) -> OpsActionRequest:
    """`shown`은 화면이 "지금"으로 보인 주기다. 없으면 코드의 기본값이다."""
    params: dict[str, Any] = {
        "expected_revision": revision,
        "expected_cron": shown or cron_key(CATALOG.schedules.get(schedule, "0 0 * * *")),
    }
    if cron is not None:
        params["cron"] = cron
    return OpsActionRequest(
        action="schedule.set_cron" if cron is not None else "schedule.clear_cron",
        target={"kind": "schedule", "id": schedule}, reason="새 시간표", params=params,
    )


def test_catalog_is_valid() -> None:
    assert check_collections(CATALOG) == []


async def test_list_shows_seasons_cadence_overlap_and_locks(world: World) -> None:
    items = {i["schedule"]: i for i in (await _get(world.console(), "/collections"))["items"]}
    ferry = items["ferry"]
    assert ferry["current"]["text"] == "0시부터 4시간마다, 45분"
    assert ferry["recommended"]["text"] == "2시부터 4시간마다, 45분"
    assert not ferry["matches_recommended"] and ferry["applied"]
    assert ferry["next_run_at"] == "2026-12-23T12:45:00.000+09:00"
    assert ferry["last_run"]["seconds"] == 60.0
    assert ferry["allowed_actions"][0]["disabled_reason"] is None
    slide = items["landslide"]
    assert slide["seasonal"] and slide["current"]["text"] == "11~4월 1시부터 4시간마다, 20분"
    assert slide["current"]["notes"] == ["5~10월 매시 20분"] and slide["matches_recommended"]
    assert slide["edit"]["locked_reason"] == "소유자가 정한 주기"
    assert slide["allowed_actions"][0]["disabled_reason"] == "SCHEDULE_LOCKED"
    amenity = items["amenity"]
    assert amenity["cadence"] == "retry" and amenity["current"]["text"] == "6개월에 한 번"
    assert amenity["next_run_at"].startswith("2027-01-02T04:20")
    assert amenity["next_run_may_skip"] is False


async def test_timeline_has_other_apps_and_the_next_day_for_idle_rows(world: World) -> None:
    data = await _get(world.console(), "/collections/timeline")
    rows = {row["schedule"]: row for row in data["rows"]}
    assert [row["own"] for row in data["rows"]] == [True] * 5 + [False] * 2
    assert rows["forecast"]["label"] == "단기예보" and rows["forecast"]["app"] == "날씨"
    assert rows["air"]["label"] == "air"
    assert data["missing"] == ["overseas"]
    assert rows["amenity"]["runs"] == []
    assert rows["amenity"]["next_run_at"].startswith("2027-01-02")
    assert max(c["count"] for c in data["counts"]) == 4 == data["crowd_limit"]

    january = world.console(now=lambda: datetime(2027, 1, 3, 9, 0))
    rows = {r["schedule"]: r for r in (await _get(january, "/collections/timeline"))["rows"]}
    assert [run["may_skip"] for run in rows["amenity"]["runs"]] == [True]


async def test_preview_warns_about_overlap_and_blocks_limits(world: World) -> None:
    console = world.console()
    data = await _get(console, "/collections/ferry/preview?cron=30 */4 * * *")
    assert data["blockers"] == [] and data["revision"] == 0
    assert [w["code"] for w in data["warnings"]] == ["OVERLAP"]
    assert data["after"]["crowded"] == ["00:30", "04:30", "08:30", "16:30"]
    assert data["before"]["crowded"] == ["00:45", "04:45", "08:45", "16:45"]
    assert data["timeline"]["rows"][0]["schedule"] == "ferry"
    assert {r["schedule"] for r in data["timeline"]["rows"]} >= {"rest", "forecast", "air"}

    often = await _get(console, "/collections/ferry/preview?cron=5 * * * *")
    assert {b["code"] for b in often["blockers"]} == {
        "INTERVAL_OUT_OF_RANGE", "DAILY_BUDGET_EXCEEDED",
    }
    assert often["after"]["runs_per_day"] == 24 and often["after"]["calls_per_day"] == 720
    wrong = await _get(console, "/collections/ferry/preview?cron=99 * * * *")
    assert wrong["after"] is None and wrong["blockers"][0]["code"] == "PARAM_INVALID_CRON"
    locked = await _get(console, "/collections/landslide/preview?cron=5 * * * *")
    assert locked["blockers"][0]["code"] == "SCHEDULE_LOCKED"
    just = await _get(console, "/collections/ferry/preview?cron=10 3-23/4 * * *")
    assert "RUNS_NOW" in {w["code"] for w in just["warnings"]}
    await _get(console, "/collections/nothing/preview", 404)
    await _get(console, "/collections/ferry/preview?x=1", 422)


async def test_warning_says_when_with_what_and_how_many(world: World) -> None:
    ended = datetime.now(UTC).timestamp() - 3600
    world.history = [
        {"runId": str(i), "pipelineName": "ferry_job", "startTime": ended - 800 + i,
         "endTime": ended,
         "repositoryOrigin": {"repositoryLocationName": place}}
        for i, place in enumerate(("ours", "weather", "weather"))
    ]
    console = world.console()
    data = await _get(console, "/collections/ferry/preview?cron=30 */4 * * *")
    [warning] = data["warnings"]
    assert warning["message"] == (
        "00:30, 04:30, 08:30, 16:30 회차에 모두 4개가 함께 돕니다"
        "(rest 수집, 단기예보, air). 기준은 4개입니다. 최근 12번의 걸린 시간으로 "
        "어림했습니다. 그래도 저장할 수 있습니다."
    )
    assert data["after"]["often"] == {"text": "거의 매일", "runs": 12, "needed": 10}
    assert data["before"]["often"]["text"] == "거의 매일"
    items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    crowd = items["ferry"]["crowd"]
    assert crowd["at"] == ["00:45", "04:45", "08:45", "16:45"] and crowd["together"] == 4
    assert {"rest 수집", "단기예보"} <= set(crowd["others"])
    assert items["ferry"]["often"]["text"] == "거의 매일"
    assert items["ferry"]["recent_together"] == 3 and items["purge"]["recent_together"] is None
    assert (await _get(console, "/collections/timeline"))["recent_max"] == 3


async def test_few_records_say_so_instead_of_how_often(world: World) -> None:
    world.lengths = {"ferry_job": [1800.0] * 4, "rest_job": []}
    console = world.console()
    data = await _get(console, "/collections/ferry/preview?cron=30 */4 * * *")
    [warning] = data["warnings"]
    assert warning["message"].startswith(
        "실행 기록이 4번뿐이라 계산하지 못했습니다. 10번쯤 쌓이면 알 수 있습니다. "
        "오래 걸리는 날에는 00:30, 04:30, 08:30, 16:30 회차에 모두 4개가 함께 돌 수 있습니다("
    )
    assert data["after"]["often"] == {"text": None, "runs": 4, "needed": 10}
    assert data["after"]["crowded"] == ["00:30", "04:30", "08:30", "16:30"]
    items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    assert items["ferry"]["crowded_runs"] == 4 and items["ferry"]["often"]["text"] is None
    assert items["rest"]["often"] == {"text": None, "runs": 0, "needed": 10}


async def test_days_that_differ_are_told_as_days(world: World) -> None:
    """평소에는 겹치지 않지만 오래 걸리는 날이 네 번에 한 번쯤이다."""
    world.others = [_schedule("slow", "0 4 * * *", {LABEL_KEY: "느린 앱"})]
    world.lengths = {
        "slow_job": [600.0] * 9 + [4000.0] * 3, "ferry_job": [600.0] * 12,
        "rest_job": [60.0] * 12, "forecast_job": [900.0] * 12, "purge_job": [2400.0] * 12,
    }
    console = world.console()
    data = await _get(console, "/collections/ferry/preview?cron=43 4 * * *")
    assert data["after"]["often"]["text"] == "사흘에 한 번쯤"
    assert data["after"]["crowded"] == ["04:43"] and data["warnings"][0]["code"] == "OVERLAP"
    # 그림은 그렇게 많이 겹치는 날의 예다.
    assert max(c["count"] for c in data["timeline"]["counts"]) >= 4
    again = await _get(console, "/collections/ferry/preview?cron=43 4 * * *")
    assert again == data
    quiet = await _get(console, "/collections/ferry/preview?cron=30 22 * * *")
    assert {w["code"] for w in quiet["warnings"]} == {"SKIPS_RUN"}
    assert quiet["after"]["often"]["text"] is None
    assert quiet["after"]["crowded"] == []


async def test_quick_checks_never_overlap(world: World) -> None:
    world.lengths = {"ferry_job": [5.0] * 11 + [90.0]}
    console = world.console()
    items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    assert items["ferry"]["crowded_runs"] == 0 and items["ferry"]["often"]["text"] is None
    data = await _get(console, "/collections/ferry/preview?cron=30 */4 * * *")
    assert data["warnings"] == []


async def test_preview_tells_what_happens_to_others_and_later(world: World) -> None:
    world.limits = {**world.limits, "runQueueConfig": {
        "maxConcurrentRuns": 4,
        "tagConcurrencyLimitsYaml": "- {key: dagster/code_location, value: ours, limit: 1}",
    }}
    data = await _get(world.console(), "/collections/ferry/preview?cron=10 */4 * * *")
    codes = {w["code"]: w["message"] for w in data["warnings"]}
    assert codes["DELAYS_OTHERS"] == (
        "3분 넘게 늦게 시작하는 날이 늘어나는 수집: 정리 거의 매일. 그래도 저장할 수 있습니다."
    )

    world.limits["runQueueConfig"] = {"maxConcurrentRuns": 3, "tagConcurrencyLimitsYaml": None}
    world.others = [
        _schedule("first", "0 13 2 * *", {LABEL_KEY: "매달 하나"}),
        _schedule("second", "5 13 2 * *", {LABEL_KEY: "매달 둘"}),
    ]
    data = await _get(world.console(), "/collections/ferry/preview?cron=10 13 * * *")
    [later] = data["warnings"]
    assert later["code"] == "OVERLAP_LATER" and later["message"].startswith(
        "1월 2일(토) 13:10 회차에는 가끔 도는 수집(매달 둘, 매달 하나)과도 겹쳐 모두 3개가"
    )


async def test_recommended_interval_is_counted_the_same_way(world: World) -> None:
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    detail = await _get(console, "/collections/ferry")
    assert detail["collection"]["crowded_runs"] == 4
    assert detail["recommended_crowded_runs"] == 0
    same = await _get(console, "/collections/rest")
    assert same["recommended_crowded_runs"] == same["collection"]["crowded_runs"]


async def test_forecast_is_reused_until_an_interval_changes(world: World) -> None:
    clock = [NOW]
    console = world.console(now=lambda: clock[0])
    await _get(console, "/collections")
    await _idle(console)
    first = console._outlook
    await _get(console, "/collections")
    assert first is not None and console._outlook is first

    async def read_again(lengths: dict[str, list[float]]) -> Any:
        world.lengths = lengths
        console._runs._forget()  # 이미 읽은 기록을 바꾼 것이라 처음부터 읽힌다.
        console._seconds._due = 0.0
        await _get(console, "/collections")
        if console._seconds._task is not None:
            await asyncio.wait({console._seconds._task})
        await _get(console, "/collections")
        await _idle(console)
        return console._outlook

    # 기록이 넉넉한 수집의 새 기록은 다음 날부터 겹침에 든다.
    assert await read_again({"rest_job": [600.0] * 12}) is first
    assert first.job(first.server.jobs[0]).samples[0] == 1800.0
    clock[0] += timedelta(days=1)
    second = await read_again({"rest_job": [600.0] * 12})
    assert second is not first
    assert {job.name: job.samples[0] for job in second.server.jobs}["rest"] == 600.0
    # 기록이 모자라던 수집이 충분해지거나 그 반대면 바로 다시 센다.
    assert await read_again({"rest_job": [600.0] * 3}) is not second


async def test_a_new_day_is_counted_with_records_read_just_before(world: World) -> None:
    """여러 날 열지 않았으면 읽어 둔 기록도 묵었다. 새 기록을 기다려 센다."""
    clock = [NOW]
    console = world.console(now=lambda: clock[0])
    await _get(console, "/collections")
    await _idle(console)
    world.lengths = {"rest_job": [600.0] * 12}
    console._runs._forget()
    read, _ = console._seconds._value or (0.0, None)
    console._seconds._value = read - 90000, console._seconds._value[1]  # type: ignore[index]
    console._seconds._due = 0.0
    clock[0] += timedelta(days=1)
    await _once(console, "/collections")
    await _idle(console)
    assert console._outlook is not None and console._outlook.day.day == NOW.day + 1
    found = {job.name: job.samples[0] for job in console._outlook.server.jobs}
    assert found["rest"] == 600.0


async def test_the_night_before_anyone_looks(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """날이 바뀐 밤에 미리 센다. 실패하면 다음에 여는 사람이 세고, 쓰지 않는 화면은 세지 않는다."""
    clock, waits, real = [NOW], list[float](), asyncio.sleep
    wake = asyncio.Event()

    async def nap(seconds: float, *args: Any) -> None:
        if seconds < 3600:
            return await real(seconds, *args)
        waits.append(seconds)
        await wake.wait()
        wake.clear()

    monkeypatch.setattr(collection_console.asyncio, "sleep", nap)
    console = world.console(now=lambda: clock[0])

    async def night() -> None:
        task = console._night
        assert task is not None
        clock[0] += timedelta(days=1)
        wake.set()
        await asyncio.wait({task})
        await _idle(console)

    await _get(console, "/collections")
    await _idle(console)
    at = NOW + timedelta(seconds=waits[0])
    assert at.date() == NOW.date() + timedelta(days=1)
    assert (3, 15) <= (at.hour, at.minute) < (3, 35)
    await night()
    assert console._outlook is not None and console._outlook.day.day == NOW.day + 1

    forecast = console._forecast_all

    def broken(*_args: Any) -> Any:
        raise ValueError

    monkeypatch.setattr(console, "_forecast_all", broken)
    await night()
    assert console._outlook.day.day == NOW.day + 1  # 목록에는 앞의 답이 남는다.
    monkeypatch.setattr(console, "_forecast_all", forecast)
    assert console._failed is not None
    console._failed = console._failed[0], 0.0
    data = await _get(console, "/collections/ferry/preview?cron=15 */4 * * *")
    assert data["overlap"] == "done" and console._outlook.day.day == NOW.day + 2

    console._opened -= collection_console._UNUSED_SECONDS + 1
    last = console._outlook
    await night()
    assert console._outlook is last and console._night is None


async def test_a_stopped_collection_shows_what_happens_when_it_runs(world: World) -> None:
    path = "/collections/ferry/preview?cron=10 */4 * * *"
    running = await _get(world.console(), path)
    world.stopped = {"ferry"}
    console = world.console()
    stopped = await _get(console, path)
    assert stopped["after"]["often"] == running["after"]["often"]
    assert stopped["before"]["often"]["text"] == running["before"]["often"]["text"]
    assert [w for w in stopped["warnings"] if w["code"] == "OVERLAP"] == [
        w for w in running["warnings"] if w["code"] == "OVERLAP"
    ]
    # 계산해 둔 뒤에 새로 생긴 꺼 둔 수집도 물을 수 있다.
    assert console._outlook is not None
    table = console._outlook.world._table
    table.jobs = [replace(j, name="old") if j.name == "ferry" else j for j in table.jobs]
    console._outlook._answers.clear()
    again = await _get(console, path)
    assert again["after"]["often"] == running["after"]["often"]


async def test_a_few_days_a_month_are_all_looked_at(world: World) -> None:
    """10~13일에 도는 수집이 셋째 날에만 다른 셋과 겹친다."""
    world.others = [_schedule(name, "0 13 12 * *", {}) for name in ("m1", "m2", "m3")]
    ferry, *rest = CATALOG.specs
    ferry = replace(ferry, edit=replace(ferry.edit, max_interval=timedelta(days=40)))
    console = world.console(catalog=replace(CATALOG, specs=(ferry, *rest)))
    data = await _get(console, "/collections/ferry/preview?cron=0 13 10-13 * *")
    assert data["after"]["often"]["text"] == "서너 번에 한 번쯤"
    [overlap] = [w for w in data["warnings"] if w["code"] == "OVERLAP"]
    assert overlap["message"].startswith("1월 12일(화) 13:00 회차에 모두 4개가")
    assert data["timeline"]["start"].startswith("2027-01-12")


def _counting(monkeypatch: pytest.MonkeyPatch, seconds: float = 0) -> list[dict[str, int]]:
    """바꾼 주기를 끝까지 계산한 것과 한꺼번에 돈 수를 센다."""
    seen, lock = [{"done": 0, "now": 0, "most": 0}], threading.Lock()
    real = collection_console.World.change

    def slow(*args: Any, stop: Any = None, **kwargs: Any) -> Any:
        with lock:
            seen[0]["now"] += 1
            seen[0]["most"] = max(seen[0]["most"], seen[0]["now"])
        try:
            end = monotonic() + seconds
            while monotonic() < end:
                if stop is not None and stop():
                    raise ForecastStopped
                sleep(0.01)
            found = real(*args, stop=stop, **kwargs)
            seen[0]["done"] += 1
            return found
        finally:
            with lock:
                seen[0]["now"] -= 1

    monkeypatch.setattr(collection_console.World, "change", slow)
    return seen


async def test_changing_the_choice_quickly_calculates_only_the_last(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    [seen] = _counting(monkeypatch, 0.3)
    query = [
        OpsReadQuery(ACCESS, {"schedule": "ferry"}, {"cron": [f"{minute} */4 * * *"]})
        for minute in range(10, 20)
    ]
    # 화면이 끊은 요청의 계산도, 같은 사람이 다른 주기를 고르면 곧 그만둔다.
    gone = asyncio.create_task(console.read_preview(query[0]))
    while not seen["now"]:
        await asyncio.sleep(0.01)
    gone.cancel()
    await asyncio.wait({gone})
    asked = []
    for item in query[1:]:
        asked.append(asyncio.create_task(console.read_preview(item)))
        await asyncio.sleep(0.05)
    *old, _ = await asyncio.gather(*asked, return_exceptions=True)
    last = await _asking(console, query[-1])
    assert last.after.view.cron == "19 */4 * * *" and last.overlap == "done"
    assert {(error.status, error.code) for error in old} == {(409, "SUPERSEDED")}
    assert seen == {"done": 1, "now": 0, "most": 1}
    # 같은 값을 다시 고르면 다시 계산하지 않는다. 다른 사람의 선택은 버리지 않는다.
    await _asking(console, query[-1])
    assert seen["done"] == 1
    other = replace(query[0], principal=replace(ACCESS, actor="other"))
    mine, theirs = await asyncio.gather(_asking(console, query[1]), _asking(console, other))
    assert mine.after.view.cron != theirs.after.view.cron
    assert seen == {"done": 3, "now": 0, "most": 1}


async def test_people_looking_at_the_same_interval_share_one_count(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    [seen] = _counting(monkeypatch, 0.3)
    people = [
        OpsReadQuery(replace(ACCESS, actor=f"p{i}"), {"schedule": "ferry"},
                     {"cron": ["15 */4 * * *"]})
        for i in range(5)
    ]
    asked = [asyncio.create_task(_asking(console, person)) for person in people]
    while not seen["now"]:
        await asyncio.sleep(0.01)
    # 한 사람이 다른 주기로 옮겨도 남은 사람의 계산은 이어진다.
    moved = asyncio.create_task(_asking(console, replace(
        people[0], query={"cron": ["20 */4 * * *"]}
    )))
    first, *rest = await asyncio.gather(*asked, return_exceptions=True)
    assert isinstance(first, OpsReadError) and first.code == "SUPERSEDED"
    assert {found.overlap for found in rest} == {"done"}
    assert (await moved).after.view.cron == "20 */4 * * *"
    assert seen == {"done": 2, "now": 0, "most": 1}


async def test_the_window_opens_before_the_overlap_is_counted(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """첫 답에는 막는 이유와 시각이 있고, 나중에 채운 답은 처음부터 기다린 답과 같다."""
    path = "/collections/ferry/preview?cron=30 0-23/3 * * *"
    whole = await _get(world.console(), path)
    assert whole["overlap"] == "done" and whole["after"]["often"]
    console = world.console()
    finish, real = threading.Event(), console._forecast_all

    def slow(server: Any, now: Any, stop: Any) -> Any:
        while not finish.is_set():
            if stop():
                raise ForecastStopped
            sleep(0.01)
        return real(server, now, stop)

    monkeypatch.setattr(console, "_forecast_all", slow)
    began = monotonic()
    first = await _once(console, path)
    assert monotonic() - began < 2
    assert first["overlap"] == "pending" and first["timeline"] is None
    blank = {"crowded": [], "often": None}
    for side in ("before", "after"):
        assert first[side] == whole[side] | blank
    assert first["blockers"] == whole["blockers"] == []
    assert all(warning in whole["warnings"] for warning in first["warnings"])
    # 저장할 수 없는 주기는 겹침과 상관없이 끝난 답이다.
    refused = await _once(console, "/collections/ferry/preview?cron=30 * * * *")
    assert refused["overlap"] == "done" and refused["blockers"]
    finish.set()
    assert await _get(console, path) == whole


async def test_the_first_answer_does_not_wait_for_slow_sources(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dagster가 아무것도 답하지 않아도 목록과 창은 저장한 값으로 먼저 열린다."""
    ready = asyncio.Event()

    async def late(query: str, variables: dict[str, object]) -> dict[str, Any]:
        await ready.wait()
        return await world.graphql(query, variables)

    path = "/collections/ferry/preview?cron=15 */4 * * *"
    console = world.console(graphql=late)
    began = monotonic()
    listed = await _once(console, "/collections")
    assert monotonic() - began < 2
    assert all(i["overlap_pending"] for i in listed["items"])
    console, began = world.console(graphql=late), monotonic()
    first = await _once(console, path)
    assert monotonic() - began < 2 and first["overlap"] == "pending"
    assert first["after"]["view"]["cron"] == "15 */4 * * *"
    ready.set()
    assert await _get(console, path) == await _get(world.console(), path)

    # DB가 답하지 않으면 끝없이 기다리지 않고 오류로 답한다.
    async def stuck(_work: Any) -> Any:
        await asyncio.Event().wait()

    monkeypatch.setattr(console, "_db", stuck)
    monkeypatch.setattr(collection_console, "_DB_SECONDS", 0.05)
    await _once(console, path, 503)
    await _once(console, "/collections", 503)


async def test_an_overlap_that_cannot_be_counted_is_not_shown_as_none(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """세다가 실패하거나 너무 오래 걸리면 그렇다고 답하고, 잠시 뒤에 물으면 다시 센다."""
    path = "/collections/ferry/preview?cron=15 */4 * * *"
    console, real = world.console(), CollectionConsole._preview

    def broken(*_args: Any) -> Any:
        raise ValueError

    monkeypatch.setattr(console, "_preview", broken)
    found = await _get(console, path)
    assert found["overlap"] == "failed" and found["after"]["often"] is None
    assert found["after"]["next_run_at"] and found["timeline"] is None

    def endless(*args: Any) -> Any:
        while not args[-1]():
            sleep(0.01)
        raise ForecastStopped

    monkeypatch.setattr(collection_console, "_FAILED_SECONDS", 0)
    monkeypatch.setattr(collection_console, "_COUNT_SECONDS", 0.2)
    monkeypatch.setattr(console, "_preview", endless)
    assert (await _get(console, path))["overlap"] == "failed"
    monkeypatch.setattr(collection_console, "_COUNT_SECONDS", 60)
    monkeypatch.setattr(console, "_preview", partial(real, console))
    assert (await _get(console, path))["overlap"] == "done"

    # 동시 실행 제한만 읽지 못했으면 시간표는 보인다.
    world.limits = TimeoutError()
    found = await _get(world.console(), path)
    assert found["overlap"] == "failed" and found["timeline"]
    # Dagster를 읽지 못했으면 저장한 값으로 창은 열린다.

    async def down(_query: str, _variables: dict[str, object]) -> dict[str, Any]:
        raise TimeoutError

    found = await _get(world.console(graphql=down), path)
    assert found["overlap"] == "failed" and found["after"]["next_run_at"]


async def test_a_window_left_open_is_counted_and_a_closed_one_is_not(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collection_console, "_LEFT_SECONDS", 0.2)
    monkeypatch.setattr(collection_console, "_ANSWER_SECONDS", 0.05)
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    [seen] = _counting(monkeypatch, 1)
    query = OpsReadQuery(ACCESS, {"schedule": "ferry"}, {"cron": ["15 */4 * * *"]})
    assert (await console.read_preview(query)).data.overlap == "pending"
    [count] = console._counts.values()
    await asyncio.wait({count.task})
    assert seen["done"] == 0
    # 닫았다가 다시 열면 실패가 아니라 다시 센다.
    assert (await _asking(console, query)).overlap == "done" and seen["done"] == 1


async def test_a_changed_interval_does_not_wait_for_old_work(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def endless(*args: Any, stop: Any = None, **_kwargs: Any) -> Any:
        while not stop():
            sleep(0.01)
        raise ForecastStopped

    monkeypatch.setattr(collection_console.World, "change", endless)
    console = world.console()
    await _get(console, "/collections")
    # 상세는 추천 주기까지 다 셀 때를 기다리지 않는다.
    detail = await _once(console, "/collections/ferry")
    assert detail["collection"]["often"]["text"] == "거의 매일"
    assert detail["recommended_pending"] and detail["recommended_crowded_runs"] is None
    _, old = console._advice["ferry"]
    world.crons = {"ferry": ("30 22 * * *", 1)}
    console._schedules.clear()
    items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    assert items["ferry"]["current"]["cron"] == "30 22 * * *"
    assert items["ferry"]["often"]["text"] is None and items["ferry"]["crowded_runs"] == 0
    await asyncio.wait({old})
    assert old.cancelled() and not console._advice


async def test_a_preview_does_not_wait_for_the_recount_behind(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """뒤에서 다시 세는 동안에도 창은 바로 열리고, 앞의 답은 목록에 남는다. 옛 자료는 놓는다."""
    clock = [NOW]
    console = world.console(now=lambda: clock[0])
    await _get(console, "/collections")
    await _idle(console)
    old, real, running = console._outlook, console._forecast_all, threading.Event()
    finish, seen, brief = threading.Event(), [0], console._brief

    def slow(server: Any, now: Any, stop: Any) -> Any:
        running.set()
        while not finish.is_set():
            seen[0] += 1
            if stop():
                raise ForecastStopped
        return real(server, now, stop)

    def watched(*args: Any) -> Any:
        sleep(0.05)
        before = seen[0]
        found = brief(*args)
        sleep(0.05)
        assert seen[0] == before  # 화면에 줄 답을 만드는 동안 비켜 준다.
        return found

    monkeypatch.setattr(console, "_forecast_all", slow)
    monkeypatch.setattr(console, "_brief", watched)
    clock[0] += timedelta(days=1)
    items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    while not running.is_set():
        await asyncio.sleep(0.01)
    assert old is not None and old.world is not None and items["ferry"]["crowded_runs"] == 4
    assert console._outlook is not None and console._outlook.world is None
    path = "/collections/ferry/preview?cron=15 */4 * * *"
    began = monotonic()
    assert (await _once(console, path))["overlap"] == "pending"
    assert monotonic() - began < 2
    finish.set()
    assert await _get(console, path) == await _get(world.console(now=lambda: clock[0]), path)


async def test_the_first_preview_of_a_day_waits_for_that_day(world: World) -> None:
    """어제 센 답으로는 다른 수집이 늦어지는 날을 견줄 수 없다. 오늘 것을 기다린다."""
    world.limits = {**world.limits, "runQueueConfig": {
        "maxConcurrentRuns": 4,
        "tagConcurrencyLimitsYaml": "- {key: dagster/code_location, value: ours, limit: 1}",
    }}
    clock = [NOW]
    console = world.console(now=lambda: clock[0])
    await _get(console, "/collections/ferry/preview?cron=15 */4 * * *")
    clock[0] = NOW + timedelta(days=1)
    path = "/collections/ferry/preview?cron=10 */4 * * *"
    data = await _get(console, path)
    assert "DELAYS_OTHERS" in {warning["code"] for warning in data["warnings"]}
    assert data == await _get(world.console(now=lambda: clock[0]), path)


async def test_a_preview_does_not_wait_when_overlap_is_not_judged(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """동시 실행 제한을 읽지 못했으면 세는 중인 답은 쓰지 않으므로 기다리지 않는다."""
    console = world.console()
    server = await console._server()
    never = asyncio.create_task(asyncio.Event().wait())
    monkeypatch.setattr(console, "_looking", never)
    unread = replace(server, limits=None)
    assert await asyncio.wait_for(console._known(unread, bool), 5) == (unread, None)
    never.cancel()


async def test_a_preview_counts_once_when_schedules_change_meanwhile(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """처음 세는 동안 일정이 바뀌면 바뀐 일정으로 한 번만 더 센다. 창에서 따로 세지 않는다."""
    console, real, counted = world.console(), CollectionConsole._forecast_all, [0]
    started, finish = threading.Event(), threading.Event()

    def first(self: Any, server: Any, now: Any, stop: Any) -> Any:
        counted[0] += 1
        started.set()
        while counted[0] == 1 and not finish.is_set():
            if stop():
                raise ForecastStopped
        return real(self, server, now, stop)

    def sketch(*_args: Any) -> Any:
        raise AssertionError("창에서 따로 셌다")

    monkeypatch.setattr(CollectionConsole, "_forecast_all", first)
    monkeypatch.setattr(CollectionConsole, "_sketch", sketch)
    asked = asyncio.create_task(_get(console, "/collections/ferry/preview?cron=15 */4 * * *"))
    while not started.is_set():
        await asyncio.sleep(0.01)
    world.crons = {"rest": ("30 22 * * *", 1)}
    console._schedules.clear()
    listed = asyncio.create_task(_get(console, "/collections"))
    data = await asyncio.wait_for(asked, 20)
    assert data["after"]["often"]["runs"] == 12 and counted == [2]
    await listed
    finish.set()


async def test_overlap_is_blank_until_it_is_known(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError

    monkeypatch.setattr(collection_console, "World", broken)
    world.lengths = {"rest_job": [1800.0] * 3}
    items = {i["schedule"]: i for i in (await _get(world.console(), "/collections"))["items"]}
    assert items["ferry"]["crowded_runs"] is None and items["ferry"]["often"] is None
    assert items["rest"]["often"] == {"text": None, "runs": 3, "needed": 10}


async def test_wrong_metadata_of_another_app_marks_only_that_row(world: World) -> None:
    world.others = [
        _schedule("broken", "0 9 * * *", {LABEL_KEY: "틀린 앱", REGULAR_CRON_KEY: "x"}),
        _schedule("unread", "0 9 * *", {LABEL_KEY: "모르는 주기"}),
    ]
    console = world.console()
    for path in ("", "/ferry", "/ferry/preview?cron=30 */4 * * *", "/live"):
        await _get(console, f"/collections{path}")
    data = await _get(console, "/collections/timeline")
    labels = {row["schedule"]: row["label"] for row in data["rows"]}
    assert labels["broken"] == "틀린 앱 (정기 시각을 읽지 못함)" and "unread" not in labels
    assert "모르는 주기" in data["missing"]


async def test_preview_looks_a_week_ahead_and_names_the_day(world: World) -> None:
    """오늘은 수요일이다. 월요일에만 도는 수집과의 겹침도 날짜와 함께 알린다."""
    world.others = [
        _schedule(name, "10 13 * * 1", {LABEL_KEY: name}) for name in ("월요일 하나", "월요일 둘")
    ]
    world.limits = {**world.limits, "runQueueConfig": {
        "maxConcurrentRuns": 3, "tagConcurrencyLimitsYaml": None,
    }}
    console = world.console()
    data = await _get(console, "/collections/ferry/preview?cron=0 13 * * *")
    [warning] = [w for w in data["warnings"] if w["code"] == "OVERLAP"]
    assert warning["message"].startswith("12월 28일(월) 13:00 회차에 모두 3개가")
    assert data["after"]["often"]["text"] == "일주일에 한 번쯤"
    assert data["after"]["crowded"] == ["12월 28일(월) 13:00"]
    assert data["timeline"]["start"].startswith("2026-12-28T00:00")
    # 오늘 13시에도 돌지만 많이 겹치는 날을 골라 그렸다.
    assert data["day_reason"] == "crowded"
    assert "월요일 하나" in {row["label"] for row in data["timeline"]["rows"]}


@pytest.mark.parametrize(("now", "cron", "day", "reason"), [
    # 오늘 이미 돌았거나 마지막 회차만 남아도 오늘을 그린다.
    (datetime(2026, 12, 23, 23, 59), "0 0 * * *", "2026-12-23", None),
    (datetime(2026, 12, 23, 0, 0), "59 23 * * *", "2026-12-23", None),
    # UTC로는 아직 전날이다. 한국 날짜로 오늘과 다음 날을 가른다.
    (datetime(2026, 12, 23, 23, 59), "0 0 24 * *", "2026-12-24", "not_today"),
    (datetime(2026, 12, 24, 0, 0), "0 0 24 * *", "2026-12-24", None),
])
async def test_preview_says_why_it_draws_another_day(
    world: World, now: datetime, cron: str, day: str, reason: str | None
) -> None:
    ferry, *rest = CATALOG.specs
    ferry = replace(ferry, edit=replace(ferry.edit, max_interval=timedelta(days=40)))
    console = world.console(now=lambda: now, catalog=replace(CATALOG, specs=(ferry, *rest)))
    data = await _get(console, f"/collections/ferry/preview?cron={cron}")
    assert data["timeline"]["start"].startswith(f"{day}T00:00:00")
    assert data["day_reason"] == reason


async def test_runs_that_cannot_run_together_wait_in_line(world: World) -> None:
    world.limits = {**world.limits, "runQueueConfig": {
        "maxConcurrentRuns": 4,
        "tagConcurrencyLimitsYaml": "- {key: dagster/code_location, value: ours, limit: 1}",
    }}
    data = await _get(world.console(), "/collections/ferry/preview?cron=30 */4 * * *")
    assert [warning["code"] for warning in data["warnings"]] == ["WAITS"]
    # 04:20 정리와 04:25 휴게소가 30분씩 돌고 난 05:20에 시작한다.
    assert "04:30 회차는 정리 뒤에 줄을 서서 약 50분 늦게" in data["warnings"][0]["message"]


@pytest.mark.parametrize("slow", [0, 30])
async def test_unreadable_limit_hides_only_the_overlap(world: World, slow: float) -> None:
    """기준을 읽지 못하거나 늦어도 일정과 실행 기록은 그대로다. 기준을 지어내지 않는다."""
    world.limits, world.slow = TimeoutError(), slow
    console = world.console()
    began = monotonic()
    items = {i["schedule"]: i for i in (await _once(console, "/collections"))["items"]}
    assert monotonic() - began < 1
    ferry = items["ferry"]
    assert ferry["enabled"] and ferry["next_run_at"] and ferry["last_run"]
    assert ferry["crowded_runs"] is None and ferry["crowd"] is None
    timeline = await _get(console, "/collections/timeline")
    assert timeline["crowd_limit"] is None and timeline["rows"] and timeline["counts"]
    preview = await _get(console, "/collections/ferry/preview?cron=30 */4 * * *")
    assert preview["warnings"] == [] and preview["after"]["crowded"] == []
    detail = await _get(console, "/collections/ferry")
    assert detail["recommended_crowded_runs"] is None


async def test_last_known_limit_is_kept(world: World) -> None:
    console = world.console()
    assert (await _get(console, "/collections/timeline"))["crowd_limit"] == 4
    world.limits, world.slow = TimeoutError(), 30
    console._limits._due = 0.0
    began = monotonic()
    assert (await _get(console, "/collections/timeline"))["crowd_limit"] == 4
    assert monotonic() - began < 2


async def test_slow_resources_hide_only_the_server_box(world: World) -> None:
    class Slow:
        async def read(self) -> Any:
            await asyncio.sleep(30)

    console = world.console(resources=Slow(), host="h")
    began = monotonic()
    live = await _get(console, "/collections/live")
    assert monotonic() - began < 4
    assert live["server"] is None and len(live["runs"]) == 2
    assert (await _get(console, "/collections/timeline"))["crowd_limit"] == 4


async def test_graphql_without_the_envelope_is_reported(world: World) -> None:
    async def inner(query: str, variables: dict[str, object]) -> dict[str, Any]:
        return (await world.graphql(query, variables))["data"]

    with pytest.raises(GraphQLShapeError, match="data 안쪽만"):
        await _get(world.console(graphql=inner), "/collections")


async def test_only_declared_regular_times_are_counted(world: World) -> None:
    """유가처럼 cron의 대부분이 조건부인 일정은 정기 시각만 겹침으로 센다."""
    catalog = replace(CATALOG, specs=tuple(
        replace(spec, regular_cron="45 0,12 * * *") if spec.schedule == "ferry" else spec
        for spec in CATALOG.specs
    ))
    console = world.console(catalog=catalog)
    items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    assert items["ferry"]["crowd"]["at"] == ["00:45"]
    assert items["ferry"]["next_run_may_skip"] is False
    rows = {r["schedule"]: r for r in (await _get(console, "/collections/timeline"))["rows"]}
    assert [run["may_skip"] for run in rows["ferry"]["runs"]] == [
        False, True, True, False, True, True,
    ]
    data = await _get(console, "/collections/ferry/preview?cron=30 */4 * * *")
    assert (data["before"]["runs_per_day"], data["after"]["runs_per_day"]) == (2, 6)


async def test_preview_does_not_say_not_today_when_only_a_retry_runs_today(world: World) -> None:
    """오늘 재시도 회차만 돌면 정기 회차가 있는 날을 그리고 까닭은 적지 않는다."""
    ferry, *rest = CATALOG.specs
    ferry = replace(ferry, regular_cron="45 12 24 * *")
    console = world.console(
        now=lambda: datetime(2026, 12, 23, 12, 0), catalog=replace(CATALOG, specs=(ferry, *rest))
    )
    data = await _get(console, "/collections/ferry/preview?cron=45 */4 * * *")
    assert data["timeline"]["start"].startswith("2026-12-24T00:00:00")
    assert data["day_reason"] is None


async def test_schedule_that_only_checks_shows_the_job_that_works(world: World) -> None:
    """백업처럼 일정은 15분마다 때만 보고 실제 일은 다른 job이 하는 경우."""
    def console() -> CollectionConsole:
        specs = tuple(
            replace(spec, work_job="backup", cadence=Cadence(every="달마다", mode="check"))
            if spec.schedule == "purge" else spec for spec in CATALOG.specs
        )
        return world.console(catalog=replace(CATALOG, specs=specs, jobs=frozenset({"backup"})))

    async with world.engine.begin() as conn:
        for run_id, job, rss in (("w", "backup", 9_000), ("c", "purge_job", 10)):
            await conn.execute(insert(world.loads[0]).values(
                _load(run_id, 1) | {"job_name": job, "peak_rss_bytes": rss}
            ))
    items = {i["schedule"]: i for i in (await _get(console(), "/collections"))["items"]}
    assert items["purge"]["last_load"]["peak_rss_bytes"] == 9_000
    assert items["purge"]["crowded_runs"] is None  # 언제 일할지 모르면 겹침을 말하지 않는다.
    assert items["purge"]["next_run_may_skip"] is True
    detail = await _get(console(), "/collections/purge")
    assert [row["peak_rss_bytes"] for row in detail["loads"]] == [9_000]
    rows = {r["schedule"]: r for r in (await _get(console(), "/collections/timeline"))["rows"]}
    assert rows["purge"]["long_seconds"] == 0 and rows["purge"]["runs"][0]["may_skip"]

    world.active = [_run("w", "ours", "purge") | {"pipelineName": "backup", "tags": [
        {"key": "dagster/code_location", "value": "ours"},
    ]}, _run("c", "ours", "purge")]
    live = await _get(console(), "/collections/live")
    assert [(run["schedule"], run["label"]) for run in live["runs"]] == [
        ("purge", "정리"), ("purge", "정리 확인"),
    ]


async def test_only_checking_schedule_is_counted_at_its_working_time() -> None:
    schedule = LoadedSchedule(
        location="ours", repository="r", name="backup", job_name="db_backup",
        cron="*/15 * * * *", timezone="Asia/Seoul", running=True, default_cron=None,
        source=None, revision=None, only_checks=True,
    )
    seconds = {("ours", "db_backup"): RunSeconds(3600, 7200)}
    assert server_jobs([schedule], seconds) == ([], [])
    [job], _ = server_jobs([replace(schedule, regular_cron="0 2 * * *")], seconds)
    assert (job.cron, job.seconds, job.long_seconds) == ("0 2 * * *", 3600, 7200)


async def test_change_record_shows_the_time_and_the_account_name(world: World) -> None:
    """받는 주기가 같으면 시각이 없이는 전과 뒤가 똑같이 보인다."""
    catalog = replace(CATALOG, specs=tuple(
        replace(spec, cadence=Cadence(every="2일에 한 번", mode="check"))
        if spec.schedule == "ferry" else spec
        for spec in CATALOG.specs
    ))
    records: list[Any] = []

    class Audit:
        async def list_for_target(self, *_args: Any, **_kwargs: Any) -> tuple[list[Any], None]:
            return records, None

    console = world.console(catalog=catalog, audit=Audit())
    caller = replace(ACCESS, actor="u_0123", actor_name="kim")
    done = await console.execute(caller, _request("ferry", "50 3 * * *"))
    records.append(SimpleNamespace(
        created_at=datetime.now(UTC), actor="u_0123", reason="새 시간표", result="accepted",
        effect=done.effect,
    ))
    # 문구만 남긴 옛 기록도 저장된 cron으로 다시 적는다.
    old = {"before": "2일에 한 번", "after": "2일에 한 번",
           "before_cron": "0 3 * * *", "after_cron": "20 5 * * *"}
    records.append(SimpleNamespace(
        created_at=datetime.now(UTC), actor="u_0123", reason=None, result="accepted", effect=old,
    ))
    new, past = (await _get(console, "/collections/ferry"))["changes"]
    assert new["actor"] == "kim" and past["actor"] == "u_0123"
    assert new["before"] == "2일에 한 번 (0시부터 4시간마다, 45분)"
    assert new["after"] == "2일에 한 번 (매일 03:50)"
    assert (past["before"], past["after"]) == (
        "2일에 한 번 (매일 03:00)", "2일에 한 번 (매일 05:20)",
    )


async def test_preview_reads_only_the_selected_jobs_loads(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """다른 작업의 실행과 재는 중인 기록은 미리보기의 메모리 판단에 쓰지 않는다."""
    async with world.engine.begin() as conn:
        await conn.execute(insert(world.loads[0]), [
            *(_load(f"ferry-{i}", i) for i in range(32)),
            _load("running", 0, finished=False),
            _load("other", 0) | {"job_name": "rest_job"},
        ])

    seen: list[list[str]] = []
    read = collection_console.recent_loads

    def selected(*args: Any, **kwargs: Any) -> Any:
        rows = read(*args, **kwargs)
        seen.append([row["run_id"] for row in rows])
        return rows

    def all_jobs(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("미리보기에서 모든 작업의 기록을 읽었다")

    monkeypatch.setattr(collection_console, "recent_loads", selected)
    monkeypatch.setattr(collection_console, "recent_loads_by_job", all_jobs)
    data = await _get(world.console(), "/collections/ferry/preview?cron=45 3,7 * * *")
    assert data["overlap"] == "done"
    assert seen == [[f"ferry-{i}" for i in range(30)]]


async def test_preview_and_list_use_the_same_loads_at_a_tied_cutoff(world: World) -> None:
    """시작 시각이 같아도 목록과 미리보기는 같은 30건으로 메모리 여유를 판단한다."""
    async with world.engine.begin() as conn:
        await conn.execute(insert(world.loads[0]), [
            _load("older", 2),
            *(_load(f"tie-{i:02}", 1) | {"peak_rss_bytes": 100 if i < 15 else 500}
              for i in reversed(range(31))),
            _load("newest", 0),
        ])
        listed = await conn.run_sync(lambda c: collection_console.recent_loads_by_job(
            c, world.loads
        ))
        preview = await conn.run_sync(lambda c: collection_console.recent_loads(
            c, world.loads, "ferry_job"
        ))
    expected = ["newest", *(f"tie-{i:02}" for i in range(29))]
    assert [row["run_id"] for row in preview] == expected
    assert [row["run_id"] for row in listed["ferry_job"]] == expected


async def test_preview_compares_memory_with_past_days(world: World) -> None:
    async with world.engine.begin() as conn:
        for index in range(6):
            await conn.execute(insert(world.loads[0]).values(_load(f"run-{index}", index)))

    async def history() -> list[tuple[datetime, int]]:
        start = datetime(2026, 12, 18, tzinfo=UTC)
        return [(start + timedelta(minutes=10 * i), 300_000_000) for i in range(4 * 144)]

    console = world.console(memory_history=history)
    data = await _get(console, "/collections/ferry/preview?cron=45 3,7 * * *")
    assert "MEMORY_SHORT" in {w["code"] for w in data["warnings"]}
    detail = await _get(console, "/collections/ferry")
    assert len(detail["loads"]) == 6 and detail["loads"][0]["seconds"] == 600.0
    assert [load["together"] for load in detail["loads"]] == [2] * 6
    assert [u["field"] for u in detail["usual"]] == ["seconds", "peak_rss_bytes"]
    assert detail["about"]["apply"]["state"] == "not_required"
    assert detail["about"]["docs"]["url"] == URL


def _load(run_id: str, days: int, *, finished: bool = True) -> dict[str, Any]:
    start = datetime(2026, 12, 22, 8, 45, tzinfo=UTC) - timedelta(days=days)
    zero = dict.fromkeys((
        "read_bytes", "write_bytes", "db_active_seconds", "db_lock_seconds", "db_read_bytes",
        "db_wal_bytes", "now_read_per_second", "now_write_per_second", "now_db_waiting",
    ), 0)
    return zero | {
        "run_id": run_id, "job_name": "ferry_job", "started_at": start,
        "sampled_at": start + timedelta(minutes=10), "finished": finished, "samples": 9,
        "cpu_seconds": 60.0, "peak_rss_bytes": 400_000_000, "now_cpu_cores": 0.5,
        "now_rss_bytes": 390_000_000, "now_db_sessions": 2, "now_db_active": 1,
    }


async def test_save_applies_and_reset_returns_to_default(world: World) -> None:
    console = world.console()
    done = await console.execute(ACCESS, _request("ferry", "45 2-22/4 * * *"))
    assert done.result == "accepted" and not done.asynchronous
    assert done.effect is not None and done.effect["before"] == "0시부터 4시간마다, 45분"
    assert done.effect["after"] == "2시부터 4시간마다, 45분" and done.effect["revision"] == 1
    [item] = [i for i in (await _get(console, "/collections"))["items"]
              if i["schedule"] == "ferry"]
    assert item["matches_recommended"] and item["applied"] and item["revision"] == 1
    assert [a["action"] for a in item["allowed_actions"]] == [
        "schedule.set_cron", "schedule.clear_cron",
    ]
    again = await console.execute(ACCESS, _request("ferry", RECOMMENDED, 1, shown=RECOMMENDED))
    assert again.result == "unchanged"
    stale = await console.execute(ACCESS, _request("ferry", None, 0, shown=RECOMMENDED))
    assert (stale.result, stale.code) == ("blocked", "REVISION_CONFLICT")
    reset = await console.execute(ACCESS, _request("ferry", None, 1, shown=RECOMMENDED))
    assert reset.result == "accepted"
    row = (await world.read())["ferry"]
    assert row.cron is None and row.revision == 2 and row.applied


async def test_save_refuses_when_the_screen_showed_another_interval(world: World) -> None:
    console = world.console()
    # 저장한 적 없는 수집은 번호가 모두 0이라 번호만으로는 다른 수집의 화면을 가리지 못한다.
    other = cron_key(CATALOG.schedules["rest"])
    mixed = await console.execute(ACCESS, _request("ferry", RECOMMENDED, shown=other))
    assert (mixed.result, mixed.code) == ("blocked", "REVISION_CONFLICT")
    # 화면을 연 뒤 배포로 코드의 기본값이 바뀌어도 번호는 그대로다.
    changed = world.console(catalog=CollectionCatalog(
        CATALOG.specs, {**CATALOG.schedules, "ferry": "45 1-21/4 * * *"}
    ))
    world.crons = {"ferry": ("45 1-21/4 * * *", 0)}
    moved = await changed.execute(ACCESS, _request("ferry", RECOMMENDED))
    assert (moved.result, moved.code) == ("blocked", "REVISION_CONFLICT")
    assert await world.read() == {}


async def test_list_tells_when_the_code_default_changed_after_a_save(world: World) -> None:
    await world.console().execute(ACCESS, _request("ferry", "45 2-22/4 * * *"))
    changed = CollectionCatalog(
        CATALOG.specs, {**CATALOG.schedules, "ferry": "45 1-21/4 * * *"}
    )
    items = (await _get(world.console(catalog=changed), "/collections"))["items"]
    problems = {item["schedule"]: item["problem"] for item in items if item["problem"]}
    assert problems == {
        "ferry": "주기를 바꾼 뒤 코드의 기본값이 바뀌었습니다: 1시부터 4시간마다, 45분"
    }


async def test_server_blocks_what_the_screen_would_hide(world: World) -> None:
    async def blocks() -> dict[str, str]:
        return {"rest": "갱신을 꺼 둔 자료입니다."}

    console = world.console(policy_blocks=blocks)
    for schedule, cron, code in (
        ("landslide", "5 * * * *", "SCHEDULE_LOCKED"),
        ("amenity", "20 5 2-8 1,7 *", "SCHEDULE_LOCKED"),
        ("purge", "20 5 * * *", "SCHEDULE_LOCKED"),
        ("ferry", "5 * * * *", "INTERVAL_OUT_OF_RANGE"),
        ("ferry", "5 */2 * * *", "DAILY_BUDGET_EXCEEDED"),
        ("rest", "30 */4 * * *", "COLLECTION_POLICY_OFF"),
    ):
        decision = await console.execute(ACCESS, _request(schedule, cron))
        assert (decision.result, decision.code) == ("blocked", code), (schedule, cron)
    missing = await console.execute(ACCESS, _request("gone", "5 3 * * *"))
    assert (missing.result, missing.code) == ("rejected", "NOT_FOUND")
    assert await world.read() == {}


async def test_broken_cron_text_is_a_client_error(world: World) -> None:
    console = world.console()
    for text_ in ("[", "[1]", '["0 3 * * *"', "[]", "   "):
        await _get(console, f"/collections/ferry/preview?cron={quote(text_)}", 422)
        assert console.validate(_request("ferry", text_)) == "PARAM_INVALID_CRON"
        assert console.validate(_request("ferry", "0 3 * * *", shown=text_)) == "BAD_PARAMS"


async def test_crons_dagster_reads_differently_are_not_saved(world: World) -> None:
    console = world.console()
    for cron in ("45 */ * * *", "7-7 */6 * * *", "0 23/1 * * *", "5 3-3 * * *"):
        decision = await console.execute(ACCESS, _request("ferry", cron))
        assert (decision.result, decision.code) == ("blocked", "PARAM_INVALID_CRON"), cron
    assert await world.read() == {}


async def test_reset_works_while_the_location_cannot_load(world: World) -> None:
    async with world.engine.begin() as conn:
        # 이 검사가 없던 때 저장된 값이라고 본다.
        await conn.run_sync(lambda c: save_setting(
            c, world.table, schedule="ferry", cron="45 */ * * *", base_cron="45 */4 * * *",
            expected_revision=0, actor="kim", reason="옛 값",
        ))
    world.missing = True
    console = world.console()
    change = await console.execute(ACCESS, _request("ferry", RECOMMENDED, 1, shown="45 */ * * *"))
    assert (change.result, change.code) == ("blocked", "LOCATION_LOAD_FAILED")
    [item] = [i for i in (await _get(console, "/collections"))["items"]
              if i["schedule"] == "ferry"]
    clear = next(a for a in item["allowed_actions"] if a["action"] == "schedule.clear_cron")
    assert clear["disabled_reason"] is None
    reset = await console.execute(ACCESS, _request("ferry", None, 1, shown=item["current"]["cron"]))
    assert reset.result == "accepted" and reset.effect is not None and reset.effect["applied"]
    assert reset.effect["before_cron"] == "45 */ * * *"
    assert (await world.read())["ferry"].cron is None


async def test_reset_is_disabled_for_collections_turned_off(world: World) -> None:
    await world.console().execute(ACCESS, _request("ferry", RECOMMENDED))

    async def blocks() -> dict[str, str]:
        return {"ferry": "갱신을 꺼 둔 자료입니다."}

    console = world.console(policy_blocks=blocks)
    [item] = [i for i in (await _get(console, "/collections"))["items"]
              if i["schedule"] == "ferry"]
    assert {a["action"]: a["disabled_reason"] for a in item["allowed_actions"]} == {
        "schedule.set_cron": "COLLECTION_POLICY_OFF",
        "schedule.clear_cron": "COLLECTION_POLICY_OFF",
    }
    reset = await console.execute(ACCESS, _request("ferry", None, 1, shown=RECOMMENDED))
    assert reset.code == "COLLECTION_POLICY_OFF"


async def test_preview_does_not_hold_the_event_loop(world: World) -> None:
    console = world.console()
    longest, last, done = 0.0, 0.0, False

    async def beat() -> None:
        nonlocal longest, last
        while not done:
            await asyncio.sleep(0.005)
            longest, last = max(longest, monotonic() - last), monotonic()

    await _get(console, "/collections/ferry/preview?cron=5 3 * * *")  # 해석기를 처음 읽는다.
    started = last = monotonic()  # 위의 준비에 걸린 시간은 멈춤으로 세지 않는다.
    task = asyncio.create_task(beat())
    data = await _get(console, "/collections/ferry/preview?cron=* * * * *")
    spent, done = monotonic() - started, True
    await task
    assert data["after"]["runs_per_day"] == 1440 and data["timeline"] is None
    assert spent < 1.5 and longest < 0.5


async def test_two_schedules_cannot_exceed_the_shared_limit_together(world: World) -> None:
    console = world.console(budgets=lambda: {"g": 550})
    results = await asyncio.gather(
        console.execute(ACCESS, _request("ferry", "5 */2 * * *")),
        console.execute(ACCESS, _request("rest", "10 */2 * * *")),
    )
    assert sorted(r.result for r in results) == ["accepted", "blocked"]


async def test_saved_but_not_applied_is_reported(world: World) -> None:
    world.broken = True
    console = world.console()
    done = await console.execute(ACCESS, _request("ferry", "45 2-22/4 * * *"))
    assert done.result == "accepted" and done.asynchronous
    assert done.effect is not None and done.effect["applied"] is False
    [item] = [i for i in (await _get(console, "/collections"))["items"]
              if i["schedule"] == "ferry"]
    assert item["applied"] is False
    assert item["current"]["text"] == "0시부터 4시간마다, 45분"
    # 화면이 보이는 것은 아직 도는 주기다. 그 값으로도 다시 저장할 수 있다.
    again = await console.execute(ACCESS, _request("ferry", None, 1, shown=item["current"]["cron"]))
    assert again.result == "accepted"


async def test_view_only_app_offers_no_change(world: World) -> None:
    console = world.console(applier=None)
    data = await _get(console, "/collections")
    assert all(item["allowed_actions"] == [] for item in data["items"])
    blocked = await console.execute(ACCESS, _request("ferry", "5 3 * * *"))
    assert blocked.code == "ACTION_UNAVAILABLE"


async def test_live_shows_other_apps_without_their_load(world: World) -> None:
    async with world.engine.begin() as conn:
        now = datetime.now(UTC)
        await conn.execute(insert(world.loads[0]).values(
            _load("own-run", 0, finished=False) | {"started_at": now, "sampled_at": now}
        ))
    data = await _get(world.console(), "/collections/live")
    own, theirs = data["runs"]
    assert own["label"] == "ferry 수집" and own["load"]["cpu_cores"] == 0.5
    assert theirs["app"] == "날씨" and theirs["label"] == "단기예보" and theirs["load"] is None
    assert data["server"] is None
    async with world.engine.begin() as conn:
        assert (await conn.execute(world.loads[1].select())).one()


async def test_validate_and_observe(world: World) -> None:
    console = world.console()
    assert console.validate(_request("ferry", "5 3 * * *")) is None
    assert console.validate(_request("ferry", None)) is None
    bad = _request("ferry", "5 3 * * *")
    without = bad.model_copy(update={"params": {"cron": "5 3 * * *"}})
    assert console.validate(without) == "BAD_PARAMS"
    assert console.validate(_request("ferry", "5 3 * * *", -1)) == "BAD_PARAMS"
    before = datetime.now(UTC) - timedelta(seconds=5)
    request = _request("ferry", "5 3 * * *")
    record: Any = SimpleNamespace(
        target_id="ferry", actor="kim", created_at=before, action=request.action,
        params=dict(request.params),
    )
    assert await console.observe(record) is None
    await console.execute(ACCESS, _request("ferry", "5 3 * * *"))
    found = await console.observe(record)
    assert found is not None and found.result == "accepted" and found.effect is not None
    # 나중에 확인한 저장도 바로 확인한 저장과 같은 전후 값을 남긴다.
    assert found.effect == {
        "before": "0시부터 4시간마다, 45분", "after": "매일 03:05", "before_cron": "45 */4 * * *",
        "after_cron": "5 3 * * *", "revision": 1, "applied": True,
    }
    record.params["expected_revision"] = 1  # 그 뒤에 다른 저장이 있으면 이 요청의 결과를 모른다.
    found = await console.observe(record)
    assert found is not None and found.result == "unknown"
    record.params["expected_revision"] = 0
    record.actor = "lee"
    found = await console.observe(record)
    assert found is not None and found.result == "unknown"


async def test_saving_before_the_overlap_is_known_leaves_a_mark(world: World) -> None:
    """겹침을 보지 못하고 저장한 것이 나중에 겹침이 없었던 것으로 읽히지 않는다."""
    records: list[Any] = []

    class Audit:
        async def list_for_target(self, *_args: Any, **_kwargs: Any) -> tuple[list[Any], None]:
            return records, None

    console = world.console(audit=Audit())
    request = _request("ferry", "5 3 * * *")

    def told(value: object) -> OpsActionRequest:
        return request.model_copy(update={"params": {**request.params, "overlap": value}})

    for value in ("done", "", None, 1, ["pending"]):
        assert console.validate(told(value)) == "BAD_PARAMS"
    assert console.validate(told("failed")) is None
    asked = told("pending")
    assert console.validate(asked) is None
    done = await console.execute(ACCESS, asked)
    assert done.result == "accepted" and done.effect is not None
    assert done.effect["overlap"] == "pending"
    seen = await console.observe(cast("Any", SimpleNamespace(
        target_id="ferry", actor="kim", created_at=datetime.now(UTC) - timedelta(seconds=5),
        action=asked.action, params=dict(asked.params),
    )))
    assert seen is not None and seen.effect == done.effect
    for effect in (done.effect, {k: v for k, v in done.effect.items() if k != "overlap"}):
        records.append(SimpleNamespace(
            created_at=datetime.now(UTC), actor="kim", reason=None, result="accepted",
            effect=effect,
        ))
    changes = (await _get(console, "/collections/ferry"))["changes"]
    assert [change["overlap"] for change in changes] == ["pending", None]


async def test_opening_a_window_prepares_the_next_choice(world: World) -> None:
    """주기를 고르는 동안 그 수집에 드는 계산을 뒤에서 해 둔다."""
    console = world.console()
    opened = await _get(console, "/collections/ferry/preview?cron=45 */4 * * *")
    assert opened["overlap"] == "done"
    assert console._easing is not None
    await asyncio.wait({console._easing})
    assert console._outlook is not None and console._outlook.world is not None
    [ready] = console._outlook.world._gone
    assert console._outlook.world._table.jobs[ready].name == "ferry"
    path = "/collections/ferry/preview?cron=15 */4 * * *"
    assert await _get(console, path) == await _get(world.console(), path)


async def test_counting_behind_starts_after_the_answer() -> None:
    """화면에 줄 답을 만드는 동안에는 뒤의 계산을 시작하지 않는다."""
    desk, began = collection_console._Desk(), threading.Event()

    def work(_stop: Any) -> int:
        began.set()
        return 1

    with desk.first():
        behind = asyncio.create_task(desk.run(work, behind=True))
        await asyncio.sleep(0.1)
        assert not began.is_set()
    assert await behind == 1


async def test_counting_behind_finishes_while_requests_never_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """요청이 끊이지 않아도 정한 시간만 비켜 주고 끝낸다."""
    monkeypatch.setattr(collection_console, "_ASIDE_SECONDS", 0.2)
    desk, behind = collection_console._Desk(), 0

    def work(stop: Any) -> int:
        nonlocal behind
        while behind < 50 and not stop():
            behind += 1
        return behind

    with desk.first():
        assert await asyncio.wait_for(desk.run(work, behind=True), 10) == 50


async def test_counting_ahead_never_keeps_replaced_values(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """세는 사이 다시 세기 시작했으면 옛 자료로 미리 세지 않는다."""
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    real = console._preview

    def replaced(*args: Any) -> Any:
        found = real(*args)
        assert console._outlook is not None
        console._outlook = replace(console._outlook, world=None)
        return found

    monkeypatch.setattr(console, "_preview", replaced)
    query = OpsReadQuery(ACCESS, {"schedule": "ferry"}, {"cron": ["15 */4 * * *"]})
    assert (await _asking(console, query)).overlap == "done"
    assert console._easing is None


async def test_an_overlap_that_cannot_be_judged_ends(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """걸린 시간을 읽지 못하면 끝없이 다시 세지 않고 세지 못했다고 답한다."""
    async def broken(query: str, variables: dict[str, object]) -> dict[str, Any]:
        if "OpsRunSeconds" in query:
            raise TimeoutError
        return await world.graphql(query, variables)

    monkeypatch.setattr(collection_console, "_ANSWER_SECONDS", 0.05)
    console, counted = world.console(graphql=broken), [0]
    real = console._preview

    def slow(*args: Any) -> Any:
        counted[0] += 1
        sleep(0.3)
        return real(*args)

    monkeypatch.setattr(console, "_preview", slow)
    found = await _get(console, "/collections/ferry/preview?cron=15 */4 * * *")
    assert found["overlap"] == "failed" and counted == [1]


async def test_values_still_being_read_are_waited_for(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """걸린 시간이나 메모리 기록을 아직 읽고 있으면 세지 못했다고 하지 않는다."""
    ready = asyncio.Event()

    async def late(query: str, variables: dict[str, object]) -> dict[str, Any]:
        if "OpsRunSeconds" in query:
            await ready.wait()
        return await world.graphql(query, variables)

    async def memory() -> list[tuple[datetime, int]]:
        await ready.wait()
        return []

    monkeypatch.setattr(collection_console, "_ANSWER_SECONDS", 0.05)
    monkeypatch.setattr(collection_console, "_AGAIN_SECONDS", 0.02)
    path = "/collections/ferry/preview?cron=15 */4 * * *"
    for changes in ({"graphql": late}, {"memory_history": memory}):
        ready.clear()
        console = world.console(**changes)
        console._seconds._wait = console._memory._wait = 0.05
        for _ in range(5):
            assert (await _once(console, path))["overlap"] == "pending"
            await asyncio.sleep(0.05)
        ready.set()
        assert await _get(console, path) == await _get(world.console(), path)


async def test_a_choice_left_while_reading_is_not_counted(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    ready, real = asyncio.Event(), console._settings

    async def late() -> Any:
        await ready.wait()
        return await real()

    monkeypatch.setattr(console, "_settings", late)
    query = OpsReadQuery(ACCESS, {"schedule": "ferry"}, {"cron": ["15 */4 * * *"]})
    left = asyncio.create_task(console.read_preview(query))
    await asyncio.sleep(0.05)
    monkeypatch.setattr(console, "_settings", real)
    await _asking(console, replace(query, query={"cron": ["20 */4 * * *"]}))
    ready.set()
    with pytest.raises(OpsReadError) as error:
        await left
    assert error.value.code == "SUPERSEDED"
    assert [cron for _, cron in console._counts] == ["20 */4 * * *"]


async def test_two_windows_of_one_account_do_not_stop_each_other(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collection_console, "_ANSWER_SECONDS", 0.05)
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    [seen] = _counting(monkeypatch, 0.4)
    first, second = await asyncio.gather(*(
        _asking(console, OpsReadQuery(
            ACCESS, {"schedule": "ferry"}, {"cron": [f"{minute} */4 * * *"], "window": [name]}
        )) for minute, name in ((15, "a-1"), (20, "b-2"))
    ))
    assert first.overlap == second.overlap == "done" and seen["done"] == 2
    for bad in ("", "a b", "x" * 37):
        await _get(console, f"/collections/ferry/preview?cron=15 */4 * * *&window={bad}", 422)


async def test_a_failed_recommendation_is_counted_again(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    real = console._count_advice

    async def broken(*_args: Any) -> Any:
        raise ValueError

    monkeypatch.setattr(console, "_count_advice", broken)
    detail = await _get(console, "/collections/ferry")
    assert detail["recommended_crowded_runs"] is None and not detail["recommended_pending"]
    monkeypatch.setattr(console, "_count_advice", real)
    assert (await _get(console, "/collections/ferry"))["recommended_crowded_runs"] == 0


async def test_finished_windows_are_not_kept(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """다 센 창의 답과 한 주의 회차는 커서 오래 쥐지 않는다."""
    monkeypatch.setattr(collection_console, "_COUNTED_SECONDS", 0.05)
    console = world.console()
    for name in ("ferry", "rest"):
        await _get(console, f"/collections/{name}/preview?cron=15 */4 * * *")
    assert console._planned is not None
    weeks = [asked for asked in console._planned._plans if asked[2] == collection_console._WEEK]
    assert len(weeks) == 1
    async with asyncio.timeout(5):
        while console._counts:
            await asyncio.sleep(0.05)


SCAN = SensorCollection(
    name="channel_scan", sensor="dispatch", job="source_scan", label="새 글", kind="place",
    provides="새 글의 제목", source="기관", source_update="대상마다 다름", terms="출처 표시",
    quota=Quota(daily_limit=NOT_REQUIRED), apply_url=NOT_REQUIRED, docs_url=URL,
)
WITH_SENSOR = replace(
    CATALOG, sensors=(SCAN,), sensor_names=frozenset({"dispatch"}), jobs=frozenset({"source_scan"}),
)


async def test_sensor_collection_is_read_only(world: World) -> None:
    async def targets() -> CollectionTargets:
        return CollectionTargets(
            count=24, due=2, min_interval=timedelta(hours=6), max_interval=timedelta(days=7),
            next_check_at=datetime(2026, 12, 23, 3, 10, tzinfo=UTC),
        )

    assert check_collections(WITH_SENSOR) == []
    world.sensors = {"dispatch": "RUNNING"}
    async with world.engine.begin() as conn:
        await conn.execute(insert(world.loads[0]).values(
            _load("s", 1) | {"job_name": "source_scan", "peak_rss_bytes": 7_000}
        ))
    console = world.console(catalog=WITH_SENSOR, targets={"channel_scan": targets})
    plain = (await _get(world.console(), "/collections"))["items"]
    *scheduled, item = (await _get(console, "/collections"))["items"]
    assert scheduled == plain  # 일정으로 도는 수집은 그대로다.
    assert all(i["targets"] is None for i in plain) and "OpsSensors" in world.calls
    assert item["schedule"] == "channel_scan" and item["enabled"] is True
    assert item["targets"] == {
        "count": 24, "due": 2, "min_interval_seconds": 21600, "max_interval_seconds": 604800,
        "next_check_at": "2026-12-23T12:10:00.000+09:00", "interval_seconds": None,
        "none_reason": None,
    }
    assert item["current"] == {
        "cron": "", "text": "대상마다 다름", "notes": ["6시간~7일마다"],
    }
    assert item["allowed_actions"] == [] and item["edit"]["editable"] == []
    assert item["next_run_at"] is None and item["crowded_runs"] is None and item["often"] is None
    assert item["last_run"]["status"] == "SUCCESS" and item["last_load"]["peak_rss_bytes"] == 7_000
    detail = await _get(console, "/collections/channel_scan")
    assert detail["collection"] == item and detail["about"]["source"] == "기관"
    assert detail["changes"] == [] and detail["recommended_crowded_runs"] is None
    assert len(detail["loads"]) == 1

    # 시각이 없으므로 시간표에 넣지 않고, 주기를 바꾸는 요청은 서버가 거절한다.
    rows = (await _get(console, "/collections/timeline"))["rows"]
    assert "channel_scan" not in {row["schedule"] for row in rows}
    await _get(console, "/collections/channel_scan/preview?cron=0 3 * * *", 409)
    refused = await console.execute(ACCESS, _request("channel_scan", "0 3 * * *"))
    assert (refused.result, refused.code) == ("rejected", "NOT_FOUND")
    world.active = [{**_run("s", "ours", "x"), "pipelineName": "source_scan", "tags": [
        {"key": "dagster/code_location", "value": "ours"},
    ]}]
    [run] = (await _get(console, "/collections/live"))["runs"]
    assert run["label"] == "새 글" and run["schedule"] is None


BEAT = LoopCollection(
    name="charger_status", interval=timedelta(minutes=5), label="충전기 상태", kind="realtime",
    provides="충전기 상태", source="기관", source_update="5분", terms="출처 표시",
    quota=Quota(daily_limit=1000), apply_url=NOT_REQUIRED, docs_url=URL,
)
WITH_LOOP = replace(CATALOG, loops=(BEAT,))


async def test_loop_collection_needs_no_dagster(world: World) -> None:
    first = datetime(2026, 12, 23, 1, 0, tzinfo=UTC)
    runs = [
        LoopRun(started_at=first + timedelta(minutes=5 * i), result="success", seconds=2.5)
        for i in range(40)
    ]
    runs[-1] = replace(runs[-1], result="failure", seconds=None, note="응답이 늦음")

    async def state() -> LoopState:
        return LoopState(
            enabled=True, calls_today=120, calls_limit=900, runs=runs,
            next_run_at=first + timedelta(hours=4),
        )

    console = world.console(catalog=WITH_LOOP, loops={"charger_status": state})
    plain = (await _get(world.console(), "/collections"))["items"]
    *scheduled, item = (await _get(console, "/collections"))["items"]
    assert scheduled == plain and all(i["loop"] is None for i in plain)
    assert (item["schedule"], item["enabled"]) == ("charger_status", True)
    assert item["current"] == {"cron": "", "text": "5분마다", "notes": []}
    assert item["next_run_at"] == "2026-12-23T14:00:00.000+09:00"
    assert item["loop"] == {
        "interval_seconds": 300, "calls_today": 120, "calls_limit": 900,
        "last": {
            "started_at": "2026-12-23T13:15:00.000+09:00", "seconds": None,
            "result": "failure", "note": "응답이 늦음",
        },
    }
    assert item["last_run"] is None and item["crowded_runs"] is None and item["problem"] is None
    assert item["allowed_actions"] == [] and item["edit"]["editable"] == []

    world.calls.clear()
    detail = await _get(console, "/collections/charger_status")
    assert world.calls == []  # 상세는 Dagster를 읽지 않는다.
    assert detail["collection"] == item and detail["about"]["source"] == "기관"
    assert len(detail["loop_runs"]) == 30 and detail["loop_runs"][0] == item["loop"]["last"]

    # 회차를 그리지 않고 한 줄로만 넣으며 겹침에는 세지 않는다.
    before = await _get(world.console(), "/collections/timeline")
    after = await _get(console, "/collections/timeline")
    assert before["loops"] == [] and after["loops"] == [{
        "schedule": "charger_status", "label": "충전기 상태", "interval_seconds": 300,
        "enabled": True,
    }]
    assert (after["rows"], after["counts"]) == (before["rows"], before["counts"])
    await _get(console, "/collections/charger_status/preview?cron=0 3 * * *", 409)
    refused = await console.execute(ACCESS, _request("charger_status", "0 3 * * *"))
    assert (refused.result, refused.code) == ("rejected", "NOT_FOUND")


async def test_loop_collection_shows_the_interval_it_runs_at_now(world: World) -> None:
    async def slower() -> LoopState:
        return LoopState(enabled=True, interval=timedelta(minutes=8))

    console = world.console(catalog=WITH_LOOP, loops={"charger_status": slower})
    item = (await _get(console, "/collections"))["items"][-1]
    assert (item["current"]["text"], item["default"]["text"]) == ("8분마다", "5분마다")
    assert item["loop"]["interval_seconds"] == 480 and item["matches_recommended"] is True
    [line] = (await _get(console, "/collections/timeline"))["loops"]
    assert line["interval_seconds"] == 480


async def test_loop_runs_left_running_are_sent_as_recorded_newest_first(world: World) -> None:
    first = datetime(2026, 12, 23, 1, 0, tzinfo=UTC)

    async def state() -> LoopState:
        return LoopState(enabled=True, runs=[
            LoopRun(started_at=first + timedelta(minutes=5 * i), result=result)
            for i, result in enumerate(("success", "running", "success", "running"))
        ])

    console = world.console(catalog=WITH_LOOP, loops={"charger_status": state})
    detail = await _get(console, "/collections/charger_status")
    assert [(run["started_at"][11:16], run["result"]) for run in detail["loop_runs"]] == [
        ("10:15", "running"), ("10:10", "success"), ("10:05", "running"), ("10:00", "success"),
    ]


async def test_loop_collection_stays_when_dagster_or_its_record_fails(world: World) -> None:
    async def off() -> LoopState:
        return LoopState(enabled=False, next_run_at=datetime(2026, 12, 23, tzinfo=UTC))

    async def broken() -> LoopState:
        raise TimeoutError

    async def down(*_: object, **__: object) -> dict[str, object]:
        raise ConnectionError

    console = world.console(catalog=WITH_LOOP, loops={"charger_status": off}, graphql=down)
    item = (await _get(console, "/collections"))["items"][-1]
    assert item["enabled"] is False and item["next_run_at"] is None
    assert item["loop"]["last"] is None and item["problem"] is None

    item = (await _get(
        world.console(catalog=WITH_LOOP, loops={"charger_status": broken}), "/collections"
    ))["items"][-1]
    assert item["enabled"] is None and item["problem"] == "실행 기록을 읽지 못했습니다."
    assert item["current"]["text"] == "5분마다"
    for wrong in ({"catalog": WITH_LOOP}, {"loops": {"charger_status": off}}):
        with pytest.raises(ValueError, match="charger_status"):
            world.console(**wrong)


async def test_unreadable_targets_hide_only_their_numbers(world: World) -> None:
    async def broken() -> CollectionTargets:
        raise TimeoutError

    console = world.console(catalog=WITH_SENSOR, targets={"channel_scan": broken})
    item = (await _get(console, "/collections"))["items"][-1]
    assert item["targets"] == dict.fromkeys(item["targets"]) and item["enabled"] is None
    assert item["current"]["notes"] == [] and item["last_run"]["status"] == "SUCCESS"
    with pytest.raises(ValueError, match="channel_scan"):
        world.console(catalog=WITH_SENSOR)
    with pytest.raises(ValueError, match="channel_scan"):
        world.console(targets={"channel_scan": broken})


async def test_fixed_interval_needs_no_targets(world: World) -> None:
    catalog = replace(WITH_SENSOR, sensors=(replace(SCAN, interval=timedelta(minutes=10)),))
    assert check_collections(catalog) == []
    item = (await _get(world.console(catalog=catalog), "/collections"))["items"][-1]
    assert item["current"] == {"cron": "", "text": "10분마다", "notes": []}
    assert (item["targets"]["interval_seconds"], item["targets"]["count"]) == (600, None)
    assert item["problem"] is None and item["edit"]["locked_reason"] == "코드나 설정에 정해 둔 간격"

    async def broken() -> CollectionTargets:
        raise TimeoutError

    console = world.console(catalog=catalog, targets={"channel_scan": broken})
    item = (await _get(console, "/collections"))["items"][-1]
    assert item["targets"]["interval_seconds"] == 600
    assert item["problem"] == "대상을 읽지 못했습니다."
    with pytest.raises(ValueError, match="other"):
        world.console(catalog=catalog, targets={"other": broken})


async def test_reason_for_no_targets(world: World) -> None:
    async def off() -> CollectionTargets:
        return CollectionTargets(count=0, due=0, none_reason="인증키를 넣지 않음")

    console = world.console(catalog=WITH_SENSOR, targets={"channel_scan": off})
    item = (await _get(console, "/collections"))["items"][-1]
    assert (item["targets"]["count"], item["targets"]["none_reason"]) == (0, "인증키를 넣지 않음")


@pytest.mark.parametrize(("seconds", "ago", "why"), [
    (4, 3600, "too_short"), (600, 3600, "missed"), (100, 5, None),
])
async def test_list_says_why_the_last_run_has_no_load(
    world: World, seconds: int, ago: int, why: str | None,
) -> None:
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)
    end = now - timedelta(seconds=ago)
    world.last = dict.fromkeys(
        ("ferry_job", "source_scan"), (end - timedelta(seconds=seconds), end)
    )

    async def targets() -> CollectionTargets:
        return CollectionTargets(count=1, due=0)

    console = world.console(
        catalog=WITH_SENSOR, targets={"channel_scan": targets},
        now=lambda: datetime(2026, 12, 22, 18, 0),  # 시간대를 뗀 한국 시각
    )

    async def shown() -> list[str | None]:
        items = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
        return [items[name]["last_run_unmeasured"] for name in ("ferry", "channel_scan")]

    assert await shown() == [None, None]  # 아직 아무것도 재지 않은 앱
    # 자주 도는 작업의 최근 30개만 보면 재기 시작한 때를 몇 시간 전으로 잘못 안다.
    rows = [_load(f"often-{i}", 0) | {
        "job_name": "often", "started_at": end + timedelta(minutes=1) - timedelta(minutes=5 * i),
    } for i in range(1, 60)]
    async with world.engine.begin() as conn:
        await conn.execute(insert(world.loads[0]), rows)
    assert await shown() == [why, why]


async def test_interval_from_settings_is_checked_when_the_console_is_made(world: World) -> None:
    for wrong in (600, timedelta(0)):
        catalog = replace(WITH_SENSOR, sensors=(replace(SCAN, interval=wrong),))
        with pytest.raises(ValueError, match="channel_scan"):
            world.console(catalog=catalog)


async def test_run_measured_only_at_its_end_is_not_a_record(world: World) -> None:
    """프로세스가 끝나는 순간에 잰 실행은 메모리가 0이다. 평소 값과 목록에 넣지 않는다."""
    async with world.engine.begin() as conn:
        for run_id, days, rss in (("ended", 1, 0), ("whole", 2, 7_000)):
            await conn.execute(insert(world.loads[0]).values(
                _load(run_id, days) | {"peak_rss_bytes": rss}
            ))
    items = {i["schedule"]: i for i in (await _get(world.console(), "/collections"))["items"]}
    assert items["ferry"]["last_load"]["run_id"] == "whole"
    detail = await _get(world.console(), "/collections/ferry")
    assert [row["run_id"] for row in detail["loads"]] == ["whole"]


@pytest.mark.parametrize("wrong", [
    {"next_check_at": "03:10"}, {"min_interval": 3600}, {"count": -1}, {"due": None}, None,
    {"none_reason": "꺼 둠"}, {"count": 0, "none_reason": " "},
    {"count": 0, "none_reason": "가\n나"},
])
async def test_wrong_targets_hide_only_their_numbers(world: World, wrong: Any) -> None:
    async def targets() -> Any:
        if wrong is None:
            return {"count": 1}
        return CollectionTargets(**{"count": 1, "due": 0, **wrong})

    console = world.console(catalog=WITH_SENSOR, targets={"channel_scan": targets})
    items = (await _get(console, "/collections"))["items"]
    assert items[-1]["targets"] == dict.fromkeys(items[-1]["targets"]) and len(items) > 1


async def test_a_time_without_a_zone_blanks_only_that_time(world: World) -> None:
    async def targets() -> CollectionTargets:
        return CollectionTargets(count=3, due=0, next_check_at=datetime(2026, 12, 23, 3, 10))

    console = world.console(catalog=WITH_SENSOR, targets={"channel_scan": targets})
    items = (await _get(console, "/collections"))["items"]
    assert items[-1]["targets"]["next_check_at"] is None and len(items) > 1
    assert (items[-1]["targets"]["count"], items[-1]["targets"]["due"]) == (3, 0)


async def test_a_read_that_never_ends_is_tried_again() -> None:
    calls = []

    async def read() -> int:
        calls.append(1)
        if len(calls) == 1:
            await asyncio.Event().wait()
        return 7

    latest: Any = collection_console._Latest(0, wait=0.2, limit=0.05)
    assert await latest.get(read) is None
    assert await latest.get(read) == 7


async def test_apps_with_only_schedules_ask_nothing_new(world: World) -> None:
    await _get(world.console(), "/collections")
    assert "OpsSensors" not in world.calls


async def test_screen_shows_the_last_answer_while_dagster_is_slow(world: World) -> None:
    console = world.console()
    first = await _get(console, "/collections")
    answer = console._graphql

    async def slow(query: str, variables: dict[str, object]) -> dict[str, Any]:
        await asyncio.sleep(30)
        return await answer(query, variables)

    console._graphql = slow
    for cache in (console._schedules, console._last, console._seconds, console._together):
        cache._due = 0.0
    began = monotonic()
    assert (await _get(console, "/collections"))["items"] == first["items"]
    assert monotonic() - began < 1

    # 읽지 못한다고 알게 된 뒤에는 오래된 목록을 지금 것처럼 보이지 않는다.
    async def down(_query: str, _variables: dict[str, object]) -> dict[str, Any]:
        raise TimeoutError

    console._graphql = down
    console._schedules.clear()
    await _get(console, "/collections/timeline", 503)


async def test_an_unknown_next_run_says_why(world: World) -> None:
    """Dagster에 없는 일정과 지금 읽지 못한 때를 나눈다."""

    async def seen(console: CollectionConsole) -> dict[str, tuple[bool, str | None]]:
        items = (await _get(console, "/collections"))["items"]
        return {i["schedule"]: (i["next_run_at"] is None, i["next_run_missing"]) for i in items}

    assert (await seen(world.console()))["ferry"] == (False, None)
    world.stopped.add("ferry")
    assert (await seen(world.console()))["ferry"] == (True, None)

    async def without_ferry(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        answer = await world.graphql(query, variables)
        for node in answer["data"].get("repositoriesOrError", {}).get("nodes", []):
            node["schedules"] = [s for s in node["schedules"] if s["name"] != "ferry"]
        return answer

    found = await seen(world.console(graphql=without_ferry))
    assert found.pop("ferry") == (True, "not_registered")
    assert {why for _, why in found.values()} == {None}
    world.missing = True
    assert (await seen(world.console()))["ferry"] == (True, "unread")

    async def down(_query: str, _variables: dict[str, Any]) -> dict[str, Any]:
        raise ConnectionError

    assert (await seen(world.console(graphql=down)))["ferry"] == (True, "unread")


async def test_warm_reads_what_the_first_screen_needs(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    console = world.console()
    await console.warm()
    world.calls.clear()
    assert (await _get(console, "/collections"))["items"]
    assert (await _get(console, "/collections/timeline"))["rows"]
    assert world.calls == []

    async def down(_query: str, _variables: dict[str, Any]) -> dict[str, Any]:
        raise ConnectionError

    monkeypatch.setattr(collection_console, "_WARM_AGAIN", (0.01, 0.01))
    await world.console(graphql=down).warm()

    # 걸린 시간만 처음에 읽지 못했으면 다시 읽어 겹침까지 세어 둔다.
    failed = []

    async def late(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "OpsRunSeconds" in query and not failed:
            failed.append(True)
            raise TimeoutError
        return await world.graphql(query, variables)

    console = world.console(graphql=late)
    monkeypatch.setattr(console._seconds, "_seconds", 0)  # 실패한 뒤 바로 다시 읽는다.
    await console.warm()
    items = (await _once(console, "/collections"))["items"]
    assert failed and not any(item["overlap_pending"] for item in items)


async def test_slow_screens_log_where_the_time_went(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    console = world.console()
    with caplog.at_level("INFO"):
        await _get(console, "/collections")
        assert "느립니다" not in caplog.text
        monkeypatch.setattr(collection_console, "_SLOW_SECONDS", 0)
        await _once(world.console(), "/collections")
    [line] = [m for m in caplog.messages if "느립니다" in m]
    assert all(step in line for step in ("schedules", "run_seconds", "last_runs", "db", "build"))


async def test_the_list_does_not_wait_for_the_overlap(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """걸린 시간이 늦게 오거나 계산이 길어도 목록은 바로 보이고, 겹침은 세는 중이라고 적는다."""
    world.stopped = {"landslide"}
    world.lengths = {"rest_job": [1800.0] * 3}  # 기록이 모자란 수집도 응답 안에서 세지 않는다.
    ready, finish = asyncio.Event(), threading.Event()

    async def late(query: str, variables: dict[str, object]) -> dict[str, Any]:
        if "OpsRunSeconds" in query:
            await ready.wait()
        return await world.graphql(query, variables)

    console = world.console(graphql=late)
    real = console._forecast_all

    def slow(*args: Any) -> Any:
        finish.wait()
        return real(*args)

    monkeypatch.setattr(console, "_forecast_all", slow)

    async def seen() -> dict[str, Any]:
        began = monotonic()
        items = (await _once(console, "/collections"))["items"]
        assert monotonic() - began < 1
        return {i["schedule"]: i for i in items}

    def waiting(items: dict[str, Any]) -> None:
        for name in ("ferry", "rest"):
            assert items[name]["overlap_pending"] and items[name]["next_run_at"]
            assert items[name]["crowded_runs"] is items[name]["crowd"] is None
        assert not items["landslide"]["overlap_pending"]  # 꺼 둔 수집은 세지 않는다.

    waiting(await seen())
    ready.set()
    for _ in range(200):  # 다시 묻지 않아도 뒤에서 마저 읽고 세기 시작한다.
        if console._looking is not None:
            break
        await asyncio.sleep(0.01)
    waiting(await seen())
    finish.set()
    found = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    assert (found["ferry"]["crowded_runs"], found["rest"]["often"]["runs"]) == (4, 3)
    assert not any(i["overlap_pending"] for i in found.values())
    alone = (await _get(console, "/collections/rest"))["collection"]
    assert alone["crowded_runs"] == found["rest"]["crowded_runs"] == len(console._crowded(
        console._planned, "rest", collection_console._midnight(NOW)
    ))


async def test_resumed_schedules_do_not_show_an_expired_pause(world: World) -> None:
    """배포 중 전부 꺼진 이 앱의 일정은 다른 앱이 켜져 있어도 다시 확인한다."""
    world.stopped = set(CATALOG.schedules)
    ready = asyncio.Event()
    ready.set()

    async def read(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "repositoriesOrError" in query:
            await ready.wait()
        return await world.graphql(query, variables)

    console = world.console(graphql=read)
    await console.warm()
    await _idle(console)

    async def ferry() -> dict[str, Any]:
        data = await _once(console, "/collections")
        return next(item for item in data["items"] if item["schedule"] == "ferry")

    assert (await ferry())["enabled"] is False
    world.stopped.clear()
    console._schedules._due = 0
    ready.clear()
    try:
        first = await asyncio.wait_for(ferry(), timeout=3)
    finally:
        ready.set()
    await console._schedules.settle(0)
    assert first["enabled"] is None and first["next_run_missing"] == "unread"
    assert first["overlap_pending"] and first["crowded_runs"] is None
    assert (await ferry())["enabled"] is True
    await _idle(console)


async def test_turning_many_schedules_on_counts_one_at_a_time(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """미리 센 뒤에 일정을 차례로 켜도 첫 목록은 기다리지 않고, 계산은 한 번에 하나만 돈다."""
    names = [f"x{i}" for i in range(6)]
    world.others = [_schedule(name, f"{i * 7} */3 * * *", {}) for i, name in enumerate(names)]
    for node in world.others:
        node["scheduleState"] = {"status": "STOPPED"}
    world.stopped = {"ferry", "rest"}
    console = world.console()
    await console.warm()
    await _idle(console)
    seen, real = {"now": 0, "most": 0, "done": 0}, console._forecast_all

    def counted(server: Any, now: Any, stop: Any) -> Any:
        seen["now"] += 1
        seen["most"] = max(seen["most"], seen["now"])
        try:
            for _ in range(20):
                sleep(0.01)
                if stop():
                    raise ForecastStopped
            found = real(server, now, stop)
            seen["done"] += 1
            return found
        finally:
            seen["now"] -= 1

    monkeypatch.setattr(console, "_forecast_all", counted)
    world.stopped = set()
    for node in world.others:
        node["scheduleState"] = {"status": "RUNNING"}
        console._schedules.clear()
        began = monotonic()
        items = {i["schedule"]: i for i in (await _once(console, "/collections"))["items"]}
        assert monotonic() - began < 1
        assert items["ferry"]["enabled"] and items["ferry"]["overlap_pending"]
        assert items["ferry"]["crowded_runs"] is None
    last = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    assert seen == {"now": 0, "most": 1, "done": 1}
    fresh = {i["schedule"]: i for i in (await _get(world.console(), "/collections"))["items"]}
    for name in ("ferry", "rest"):
        assert last[name]["crowded_runs"] == fresh[name]["crowded_runs"]
        assert last[name]["crowd"] == fresh[name]["crowd"]


async def test_a_failed_count_is_not_shown_as_still_counting(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def ferry(console: CollectionConsole) -> tuple[bool, int | None]:
        items = (await _get(console, "/collections"))["items"]
        [item] = [i for i in items if i["schedule"] == "ferry"]
        return item["overlap_pending"], item["crowded_runs"]

    console, real, tried = world.console(), CollectionConsole._forecast_all, [0]

    def broken(*_args: Any) -> Any:
        tried[0] += 1
        raise ValueError

    monkeypatch.setattr(console, "_forecast_all", broken)
    assert await ferry(console) == await ferry(console) == (False, None)
    assert tried == [1]  # 화면을 읽을 때마다 다시 세지 않는다.
    monkeypatch.setattr(console, "_forecast_all", partial(real, console))
    assert console._failed is not None
    console._failed = console._failed[0], 0.0
    await _once(console, "/collections")
    assert console._looking is None or await asyncio.wait({console._looking})
    assert await ferry(console) == (False, 4)

    # 재료를 읽지 못한 때도 같다. 다시 읽히면 센다.
    limits, world.limits = world.limits, TimeoutError()
    console = world.console()
    assert await ferry(console) == (False, None)
    world.limits, console._limits._due = limits, 0.0
    await _once(console, "/collections")
    assert console._preparing is not None
    await asyncio.wait({console._preparing})
    assert await ferry(console) == (False, 4)


async def test_a_new_limit_is_not_answered_with_the_old_count(
    world: World, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """동시 실행 제한만 바뀌어도 다시 셀 때까지는 옛 답을 보이지 않는다."""
    console = world.console()
    await _get(console, "/collections")
    await _idle(console)
    finish, real = threading.Event(), console._forecast_all

    def slow(*args: Any) -> Any:
        finish.wait()
        return real(*args)

    monkeypatch.setattr(console, "_forecast_all", slow)
    world.limits = {**world.limits, "runQueueConfig": {
        "maxConcurrentRuns": 9, "tagConcurrencyLimitsYaml": None,
    }}
    console._limits._due = 0.0
    await _once(console, "/collections")
    assert console._limits._task is None or await asyncio.wait({console._limits._task})
    ferry = {i["schedule"]: i for i in (await _once(console, "/collections"))["items"]}["ferry"]
    assert ferry["overlap_pending"] and ferry["crowded_runs"] is None
    finish.set()
    found = {i["schedule"]: i for i in (await _get(console, "/collections"))["items"]}
    fresh = {i["schedule"]: i for i in (await _get(world.console(), "/collections"))["items"]}
    assert found["ferry"]["crowded_runs"] == fresh["ferry"]["crowded_runs"] == 0


async def test_recent_overlap_says_it_is_still_being_read(world: World) -> None:
    ready, fail = asyncio.Event(), [False]

    async def late(query: str, variables: dict[str, object]) -> dict[str, Any]:
        if "OpsRunHistory" in query:
            if fail[0]:
                raise TimeoutError
            await ready.wait()
        return await world.graphql(query, variables)

    async def seen(console: CollectionConsole, *, once: bool) -> set[bool]:
        read = _once if once else _get
        items = (await read(console, "/collections"))["items"]
        return {i["recent_together_pending"] for i in items if i["enabled"]}

    console = world.console(graphql=late)
    assert await seen(console, once=True) == {True}
    ready.set()
    assert await seen(console, once=False) == {False}
    fail[0] = True  # 읽지 못한 때는 세는 중이라고 하지 않는다.
    assert await seen(world.console(graphql=late), once=False) == {False}


@pytest.mark.parametrize("fault", [
    "missing", "metadata", "duplicate", "revision", "source", "default", "cron", "invalid",
])
async def test_apply_needs_the_exact_loaded_schedule(
    world: World, monkeypatch: pytest.MonkeyPatch, fault: str,
) -> None:
    original = world._data

    async def changed(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        data = await original(query, variables)
        if not world.crons or "repositoriesOrError" not in data:
            return data
        nodes = data["repositoriesOrError"]["nodes"]
        rows = nodes[0]["schedules"]
        row = next(item for item in rows if item["name"] == "ferry")
        if fault == "missing":
            rows.remove(row)
            nodes[1]["schedules"].append(row)
        elif fault == "duplicate":
            rows.append(row)
        elif fault == "metadata":
            row["metadataEntries"] = []
        elif fault == "cron":
            row["cronSchedule"] = "0 2 * * *"
        else:
            label, value = {
                "revision": (REVISION_KEY, "0"), "source": (SOURCE_KEY, "default"),
                "default": (DEFAULT_CRON_KEY, "10 3 * * *"), "invalid": (SOURCE_KEY, "invalid"),
            }[fault]
            if fault == "invalid":
                row["cronSchedule"] = CATALOG.schedules["ferry"]
            next(m for m in row["metadataEntries"] if m["label"] == label)["text"] = value
        return data

    monkeypatch.setattr(world, "_data", changed)
    console = world.console()
    done = await console.execute(ACCESS, _request("ferry", RECOMMENDED))
    assert done.result == "accepted" and done.asynchronous
    assert done.effect and not done.effect["applied"]
    saved = (await world.read())["ferry"]
    assert not saved.applied and saved.applied_cron is None
    item = (await _get(console, "/collections/ferry"))["collection"]
    assert not item["applied"]
    monkeypatch.setattr(world, "_data", original)
    assert console._applier is not None
    await console._applier.reconcile()
    assert (await world.read())["ferry"].applied_cron == RECOMMENDED


async def test_locked_explicit_default_is_rejected_but_old_override_can_clear(world: World) -> None:
    console = world.console()
    default = "20 4 2-8 1,7 *"
    refused = await console.execute(ACCESS, _request("amenity", default))
    assert refused.code == "SCHEDULE_LOCKED"
    assert not await world.read()
    async with world.engine.begin() as conn:
        await conn.run_sync(lambda c: save_setting(
            c, world.table, schedule="amenity", cron="20 5 2-8 1,7 *", base_cron=default,
            expected_revision=0, actor="kim", reason="이전 값",
        ))
    cleared = await console.execute(ACCESS, _request("amenity", None, 1))
    assert cleared.effect and cleared.effect["applied"]
    row = (await world.read())["amenity"]
    assert row.cron is None and row.applied_cron == default


async def test_later_save_cannot_confirm_the_first_request(world: World) -> None:
    async def supersede(schedule: str, revision: int, cron: str) -> None:
        async with world.engine.begin() as conn:
            await conn.run_sync(lambda c: save_setting(
                c, world.table, schedule=schedule, cron=cron, base_cron="45 */4 * * *",
                expected_revision=revision, actor="lee", reason="동시 변경",
            ))
        await world.mark(schedule, revision + 1, cron)

    console = world.console(applier=ScheduleApplier(
        world.graphql, location="ours", read=world.read, mark=supersede,
    ))
    done = await console.execute(ACCESS, _request("ferry", RECOMMENDED))
    assert done.effect and not done.effect["applied"] and done.asynchronous
    assert (await world.read())["ferry"].applied_revision == 2


@pytest.mark.parametrize("missing", [True, False])
async def test_ready_checks_the_target_before_saving(
    world: World, monkeypatch: pytest.MonkeyPatch, missing: bool,
) -> None:
    original = world._data

    async def partial(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        data = await original(query, variables)
        if "repositoriesOrError" in data:
            rows = data["repositoriesOrError"]["nodes"][0]["schedules"]
            row = next(item for item in rows if item["name"] == "ferry")
            if missing:
                rows.remove(row)
            else:
                row["metadataEntries"] = []
        return data

    monkeypatch.setattr(world, "_data", partial)
    done = await world.console().execute(ACCESS, _request("ferry", RECOMMENDED))
    assert done.code == "LOCATION_LOAD_FAILED"
    assert not await world.read()
    assert "OpsReloadLocation" not in world.calls
