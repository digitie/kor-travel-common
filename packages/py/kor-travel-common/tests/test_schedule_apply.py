# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""저장한 주기의 반영과 공유 Dagster 일정 읽기 시험."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

pytest.importorskip("pydantic")

from kortravelcommon import schedule_apply
from kortravelcommon.cron_period import cron_key
from kortravelcommon.dagster_schedule_settings import DEFAULT_CRON_KEY, REVISION_KEY, SOURCE_KEY
from kortravelcommon.schedule_apply import (
    RunSeconds,
    ScheduleApplier,
    ScheduleReloadError,
    differences,
    read_last_runs,
    read_run_seconds,
    read_schedules,
    read_together,
    server_jobs,
)
from kortravelcommon.schedule_settings import ScheduleSetting

DEFAULT = "0 3 * * *"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _setting(cron: str | None, revision: int, applied: int | None = None) -> ScheduleSetting:
    now = datetime.now(UTC)
    return ScheduleSetting("ferry", cron, DEFAULT, revision, cron, applied, now, now, "kim", "x")


class FakeDagster:
    """다시 읽으면 저장한 값을 싣는 코드 위치 하나와 다른 앱 하나."""

    def __init__(self) -> None:
        self.stored: dict[str, ScheduleSetting] = {}
        self.loaded = (DEFAULT, 0, "default")
        self.reloads = 0
        self.broken = False
        self.sticky = False
        self.marks: list[tuple[str, int, str]] = []

    async def graphql(self, query: str, variables: dict[str, object]) -> dict[str, object]:
        if "reloadRepositoryLocation" in query:
            assert variables == {"name": "ours"}
            self.reloads += 1
            if not self.broken and not self.sticky:
                row = self.stored.get("ferry")
                self.loaded = (
                    (DEFAULT, 0, "default") if row is None
                    else (row.cron or DEFAULT, row.revision, "setting")
                )
            kind = "PythonError" if self.broken else "RepositoryLocation"
            return {"change": {"locationOrLoadError": {"__typename": kind}}}
        if "OpsRunSeconds" in query:
            runs = [{"startTime": 0.0, "endTime": float(s)} for s in (60, 60, 60, 600)]
            runs.append({"startTime": None, "endTime": None})
            return {"r0": {"results": runs}, "r1": {"results": []}}
        cron, revision, source = self.loaded
        meta = {DEFAULT_CRON_KEY: DEFAULT, SOURCE_KEY: source, REVISION_KEY: str(revision)}
        nodes = [_node("theirs", "weather", "5 * * * *", {}, status="RUNNING")]
        if not self.broken:
            nodes.append(_node("ours", "ferry", cron, meta))
        return {"repositoriesOrError": {"__typename": "RepositoryConnection", "nodes": nodes}}

    async def read(self) -> dict[str, ScheduleSetting]:
        return self.stored

    async def mark(self, schedule: str, revision: int, cron: str) -> None:
        self.marks.append((schedule, revision, cron))

    def applier(self, **kwargs: object) -> ScheduleApplier:
        return ScheduleApplier(
            self.graphql, location="ours", read=self.read, mark=self.mark, **kwargs
        )


def _node(location: str, name: str, cron: str, meta: dict[str, str], status: str = "RUNNING"):  # noqa: ANN202
    return {
        "name": "__repository__", "location": {"name": location},
        "schedules": [{
            "name": name, "cronSchedule": cron, "executionTimezone": "Asia/Seoul",
            "pipelineName": name + "_job", "scheduleState": {"status": status},
            "metadataEntries": [{"label": k, "text": v} for k, v in meta.items()],
        }],
    }


@pytest.mark.anyio
async def test_apply_reloads_once_and_marks_the_loaded_value() -> None:
    dagster = FakeDagster()
    applier = dagster.applier()
    assert await applier.ready()
    assert await applier.apply() == [] and dagster.reloads == 0
    dagster.stored["ferry"] = _setting("5 4 * * *", 1)
    assert await applier.apply() == [] and dagster.reloads == 1
    assert dagster.marks == [("ferry", 1, "5 4 * * *")]
    dagster.stored["ferry"] = _setting(None, 2, applied=1)
    assert await applier.apply() == []
    assert dagster.marks[-1] == ("ferry", 2, DEFAULT)


@pytest.mark.anyio
async def test_failed_reload_keeps_the_saved_value_and_is_reported() -> None:
    dagster = FakeDagster()
    dagster.stored["ferry"] = _setting("5 4 * * *", 1)
    dagster.broken = True
    assert not await dagster.applier().ready()
    with pytest.raises(ScheduleReloadError):
        await dagster.applier().apply()
    dagster.broken, dagster.sticky = False, True
    assert await dagster.applier().apply() == ["ferry"]
    assert dagster.marks == []


@pytest.mark.anyio
async def test_reconcile_waits_backs_off_and_alerts_once() -> None:
    dagster, now, alerts = FakeDagster(), [0.0], []

    async def alert(location: str) -> None:
        alerts.append(location)

    applier = dagster.applier(clock=lambda: now[0], on_failure=alert)
    dagster.stored["ferry"] = _setting("5 4 * * *", 1)
    dagster.broken = True
    for minute in range(120):
        now[0] = minute * 60.0
        await applier.reconcile()
        if minute == 1:
            assert dagster.reloads == 0
    assert alerts == ["ours"] and 5 <= dagster.reloads <= 8
    dagster.broken = False
    now[0] += 4000
    await applier.reconcile()
    assert dagster.marks == [("ferry", 1, "5 4 * * *")]
    before = dagster.reloads
    now[0] += 4000
    await applier.reconcile()
    assert dagster.reloads == before


@pytest.mark.anyio
async def test_invalid_saved_value_is_not_retried() -> None:
    dagster = FakeDagster()
    dagster.stored["ferry"] = _setting("* * * * *", 4)
    dagster.loaded = (DEFAULT, 4, "invalid")
    loaded = await read_schedules(dagster.graphql)
    assert differences(loaded, dagster.stored, location="ours") == []
    assert await dagster.applier().apply() == [] and dagster.marks == []


@pytest.mark.anyio
async def test_server_jobs_include_other_apps() -> None:
    dagster = FakeDagster()
    loaded = await read_schedules(dagster.graphql)
    seconds = await read_run_seconds(dagster.graphql, loaded)
    assert seconds == {("ours", "ferry_job"): RunSeconds(60.0, 600.0)}
    jobs, skipped = server_jobs(loaded, seconds, memory={"ferry_job": 7}, location="ours")
    assert {(j.app, j.seconds, j.memory_bytes) for j in jobs} == {
        ("ours", 600.0, 7), ("theirs", 300.0, None),
    }
    assert skipped == []
    assert len(server_jobs(loaded, seconds, timezone="UTC")[1]) == 2


def test_cron_list_from_graphql() -> None:
    assert cron_key("['0 1 * * *', '0 2 * * *']") == '["0 1 * * *", "0 2 * * *"]'
    assert cron_key(["0 1 * * *"]) == cron_key(" 0 1  * * *") == "0 1 * * *"


@pytest.mark.anyio
async def test_queries_match_the_installed_dagster_schema() -> None:
    pytest.importorskip("dagster_graphql")
    from dagster_graphql.schema import create_schema
    from graphql import parse, validate

    schema = create_schema().graphql_schema
    seen: list[str] = []

    async def capture(query: str, _variables: dict[str, object]) -> dict[str, object]:
        seen.append(query)
        return {}

    loaded = await read_schedules(FakeDagster().graphql)
    await read_run_seconds(capture, loaded)
    await read_last_runs(capture, loaded, location="ours")
    await read_together(capture, {"a": (1.0, 2.0)})
    for query in (*seen, schedule_apply._SCHEDULES, schedule_apply._ACTIVE, schedule_apply._RELOAD):
        assert validate(schema, parse(query)) == []


@pytest.mark.anyio
async def test_together_counts_long_runs_and_hides_what_it_could_not_read() -> None:
    def run(name: str, start: float, end: float | None) -> dict[str, object]:
        return {"runId": name, "startTime": start, "endTime": end}

    async def graphql(_query: str, variables: dict[str, object]) -> dict[str, object]:
        assert variables["f0"] == {"updatedAfter": 100.0, "createdBefore": 200.0}
        return {
            # 며칠 전에 시작해 아직 도는 실행도 센다.
            "active": {"results": [run("long", -500_000.0, None)]},
            "f0": {"results": [run("a", 100.0, 200.0), run("b", 150.0, 160.0),
                               run("c", 170.0, 300.0), run("before", 0.0, 90.0)]},
            "f1": {"results": [run(str(i), 100.0, 200.0) for i in range(5)]},
        }

    found = await read_together(graphql, {"a": (100.0, 200.0), "crowd": (100.0, 200.0)}, limit=5)
    assert found == {"a": 3}
