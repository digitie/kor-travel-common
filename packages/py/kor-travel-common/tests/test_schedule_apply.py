# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""저장한 주기의 반영과 공유 Dagster 일정 읽기 시험."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from itertools import permutations, product
from types import SimpleNamespace

import pytest

pytest.importorskip("pydantic")

from kortravelcommon import schedule_apply
from kortravelcommon.cron_period import cron_key
from kortravelcommon.dagster_ops import GraphQLResponseError, GraphQLShapeError
from kortravelcommon.dagster_schedule_settings import (
    DEFAULT_CRON_KEY,
    REGULAR_CRON_KEY,
    REVISION_KEY,
    SOURCE_KEY,
)
from kortravelcommon.schedule_apply import (
    RunLimits,
    RunSeconds,
    ScheduleApplier,
    ScheduleReloadError,
    differences,
    most_together,
    read_last_runs,
    read_run_history,
    read_run_limits,
    read_run_seconds,
    read_schedules,
    read_sensors,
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
        return {"data": await self._data(query, variables)}

    async def _data(self, query: str, variables: dict[str, object]) -> dict[str, object]:
        if "reloadRepositoryLocation" in query:
            assert variables == {"name": "ours"}
            self.reloads += 1
            if not self.broken and not self.sticky:
                row = self.stored.get("ferry")
                self.loaded = (
                    (DEFAULT, 0, "default") if row is None
                    else (row.cron or DEFAULT, row.revision, "setting" if row.cron else "default")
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
@pytest.mark.parametrize("recovery", ["apply", "reload", "reconcile"])
@pytest.mark.parametrize("recovered_at", [840, 1800])
async def test_recovery_resets_delay_and_alert_before_next_tick(
    recovery: str, recovered_at: int,
) -> None:
    dagster = FakeDagster()
    alerts: list[int] = []
    now = 0

    async def alert(location: str) -> None:
        assert location == "ours"
        alerts.append(now)

    applier = dagster.applier(clock=lambda: float(now), on_failure=alert)
    dagster.stored["ferry"] = _setting("5 4 * * *", 1)
    dagster.broken = True
    for tick in range(0, recovered_at, 60):
        now = tick
        await applier.reconcile()
    assert alerts == ([840] if recovered_at == 1800 else [])
    now = recovered_at
    dagster.broken = False
    await getattr(applier, recovery)()
    assert len(dagster.marks) == 1

    alerts.clear()
    dagster.stored["ferry"] = _setting("5 5 * * *", 2)
    dagster.broken = True
    attempts = []
    for now in range(recovered_at + 60, recovered_at + 2000, 60):
        before = dagster.reloads
        await applier.reconcile()
        if dagster.reloads > before:
            attempts.append(now - recovered_at)
    assert attempts == [180, 420, 900, 1860]
    assert alerts == [recovered_at + 900]


@pytest.mark.anyio
async def test_invalid_saved_value_is_not_retried() -> None:
    dagster = FakeDagster()
    dagster.stored["ferry"] = _setting("* * * * *", 4)
    dagster.loaded = (DEFAULT, 4, "invalid")
    loaded = await read_schedules(dagster.graphql)
    assert differences(loaded, dagster.stored, location="ours") == []
    assert await dagster.applier().apply() == ["ferry"]
    assert not dagster.marks and not dagster.reloads


@pytest.mark.anyio
async def test_server_jobs_include_other_apps() -> None:
    dagster = FakeDagster()
    loaded = await read_schedules(dagster.graphql)
    seconds = await read_run_seconds(dagster.graphql, loaded)
    assert seconds == {
        ("ours", "ferry_job"): RunSeconds(60.0, 600.0, samples=(60.0, 60.0, 60.0, 600.0)),
    }
    jobs, skipped = server_jobs(loaded, seconds)
    assert {(j.app, j.seconds, j.long_seconds) for j in jobs} == {
        ("ours", 60.0, 600.0), ("theirs", 300.0, 300.0),
    }
    assert skipped == []
    assert len(server_jobs(loaded, seconds, timezone="UTC")[1]) == 2


def test_cron_list_from_graphql() -> None:
    assert cron_key("['0 1 * * *', '0 2 * * *']") == '["0 1 * * *", "0 2 * * *"]'
    assert cron_key(["0 1 * * *"]) == cron_key(" 0 1  * * *") == "0 1 * * *"


@pytest.mark.anyio
async def test_values_another_app_wrote_wrong_do_not_break_the_list() -> None:
    def node(name: str, cron: str, **meta: str) -> dict[str, object]:
        return _node("theirs", name, cron, {f"kortravel/{k}": v for k, v in meta.items()})

    nodes = [
        node("regular", "0 * * * *", regular_cron="99 * * * *", revision="²", cadence="?"),
        node("listed", "0 * * * *", regular_cron="[broken"),
        node("cron", "['0 0 31 2 1', broken"), node("fine", "5 * * * *", regular_cron="5 0 * * *"),
    ]

    async def graphql(_query: str, _variables: dict[str, object]) -> dict[str, object]:
        return {"data": {"repositoriesOrError": {
            "__typename": "RepositoryConnection", "nodes": nodes,
        }}}

    found = {item.name: item for item in await read_schedules(graphql)}
    assert {name: set(item.unreadable) for name, item in found.items()} == {
        "regular": {"regular_cron"}, "listed": {"regular_cron"}, "cron": {"cron"}, "fine": set(),
    }
    assert found["regular"].revision is None
    jobs, skipped = server_jobs(list(found.values()), {})
    # 정기 시각을 모르면 모든 회차를 세고, cron을 모르면 계산에서 뺀다.
    assert {job.name: job.cron for job in jobs} == {
        "regular": "0 * * * *", "listed": "0 * * * *", "fine": "5 0 * * *",
    }
    assert [item.name for item in skipped] == ["cron"]


@pytest.mark.anyio
async def test_queries_match_the_installed_dagster_schema() -> None:
    pytest.importorskip("dagster_graphql")
    from dagster_graphql.schema import create_schema
    from graphql import parse, validate

    schema = create_schema().graphql_schema
    seen: list[str] = []
    asked: list[dict[str, object]] = []

    async def capture(query: str, variables: dict[str, object]) -> dict[str, object]:
        seen.append(query)
        asked.append(variables)
        return {"data": answers.get(query, {})}

    answers = {
        schedule_apply._LIMITS: {"instance": {
            "runQueueConfig": None, "poolConfig": None, "concurrencyLimits": [],
        }},
        schedule_apply._HISTORY: {"runs": {"__typename": "Runs", "results": []}},
    }

    loaded = await read_schedules(FakeDagster().graphql)
    await read_run_seconds(capture, loaded)
    await read_last_runs(capture, loaded, location="ours", others=["scan"])
    assert "scan" in str(asked[-1])
    with pytest.raises(ValueError, match="감지기"):
        await read_sensors(capture, location="ours")
    await read_together(capture, {"a": (1.0, 2.0)})
    assert await read_run_limits(capture) == RunLimits()
    assert await read_run_history(capture, since=0.0) == []
    for query in (*seen, schedule_apply._SCHEDULES, schedule_apply._ACTIVE, schedule_apply._RELOAD):
        assert validate(schema, parse(query)) == []


@pytest.mark.anyio
async def test_together_counts_long_runs_and_hides_what_it_could_not_read() -> None:
    def run(name: str, start: float, end: float | None) -> dict[str, object]:
        return {"runId": name, "startTime": start, "endTime": end}

    async def graphql(_query: str, variables: dict[str, object]) -> dict[str, object]:
        assert variables["f0"] == {"updatedAfter": 100.0, "createdBefore": 200.0}
        return {"data": {
            # 며칠 전에 시작해 아직 도는 실행도 센다.
            "active": {"results": [run("long", -500_000.0, None)]},
            "f0": {"results": [run("a", 100.0, 200.0), run("b", 150.0, 160.0),
                               run("c", 170.0, 300.0), run("before", 0.0, 90.0)]},
            "f1": {"results": [run(str(i), 100.0, 200.0) for i in range(5)]},
        }}

    found = await read_together(graphql, {"a": (100.0, 200.0), "crowd": (100.0, 200.0)}, limit=5)
    assert found == {"a": 3}


@pytest.mark.anyio
async def test_limits_become_slots_of_the_jobs_they_hold() -> None:
    answer = {"instance": {
        "runQueueConfig": {"maxConcurrentRuns": 5, "tagConcurrencyLimitsYaml": """
- {key: dagster/code_location, limit: 2, value: ours}
- {key: group, limit: 1, value: slow}
- key: tenant
  limit: 1
  value: {applyLimitPerUniqueValue: true}
- {key: heavy, limit: 3}
"""},
        "poolConfig": {"poolGranularity": "run", "defaultPoolLimit": 1},
        "concurrencyLimits": [{"concurrencyKey": "db", "limit": 2}],
    }}

    async def graphql(_query: str, _variables: dict[str, object]) -> dict[str, object]:
        return {"data": answer}

    limits = await read_run_limits(graphql)
    assert limits.total == 5
    tags = {"dagster/code_location": "ours", "group": "slow", "tenant": "a", "heavy": "yes"}
    assert dict(limits.slots(tags, ["db", "other"])) == {
        "dagster/code_location=ours": 2, "group=slow": 1, "tenant 값마다 a": 1, "heavy": 3,
        "pool db": 2, "pool other": 1,
    }
    assert limits.slots({"dagster/code_location": "theirs", "group": "fast"}, []) == ()

    # op 단위 pool은 실행이 시작한 뒤에 기다린다. -1은 제한이 없다는 뜻이다.
    answer["instance"]["poolConfig"]["poolGranularity"] = "op"
    answer["instance"]["runQueueConfig"]["maxConcurrentRuns"] = -1
    limits = await read_run_limits(graphql)
    assert limits.total is None and limits.slots({}, ["db"]) == ()


@pytest.mark.parametrize("listed", list(permutations((
    {"key": "team", "limit": 2},
    {"key": "team", "value": "a", "limit": 1},
    {"key": "team", "value": {"applyLimitPerUniqueValue": True}, "limit": 1},
    {"key": "team", "value": "a", "limit": 3},
), 3)))
def test_limits_on_the_same_tag_hold_like_the_real_queue(
    listed: tuple[dict[str, object], ...]
) -> None:
    """같은 tag에 제한이 여럿이어도 Dagster의 대기열과 같은 때에 줄을 선다."""
    tags = pytest.importorskip("dagster._utils.tags")
    limits = RunLimits(tags=tuple(
        (str(item["key"]), value if isinstance(value := item.get("value"), str) else None,
         isinstance(value, dict), int(str(item["limit"])))
        for item in listed
    ))
    kinds = ({"team": "a"}, {"team": "b"}, {})
    for running in product(kinds, repeat=3):
        counter = tags.TagConcurrencyLimitsCounter(list(listed), [])
        used: Counter[str] = Counter()
        for run in running:
            counter.update_counters_with_launched_item(SimpleNamespace(tags=run))
            used.update(name for name, _ in limits.slots(run, []))
        for run in kinds:
            full = any(used[name] >= size for name, size in limits.slots(run, []))
            assert full == counter.is_blocked(SimpleNamespace(tags=run)), (listed, running, run)


@pytest.mark.anyio
async def test_a_schedule_that_names_its_own_job_does_the_work_itself() -> None:
    dagster = FakeDagster()
    plain = await read_schedules(dagster.graphql)
    own = {(s.location, s.name): s.job_name for s in plain}
    assert await read_schedules(dagster.graphql, work_jobs=own) == plain


@pytest.mark.anyio
async def test_only_regular_times_are_planned() -> None:
    nodes = [
        _node("ours", "fuel", "0,15 0,8,16 * * *", {REGULAR_CRON_KEY: "0 0,8,16 * * *"}),
        _node("ours", "short", "15 2 * * *", {}),
        _node("ours", "short_catch_up", "15 3,4 * * *", {}),
        _node("ours", "alone_catch_up", "15 5 * * *", {}),
    ]
    for schedule in nodes[2]["schedules"]:
        schedule["pipelineName"] = "short_job"

    async def graphql(_query: str, _variables: dict[str, object]) -> dict[str, object]:
        merged = {**nodes[0], "schedules": [s for node in nodes for s in node["schedules"]]}
        return {"data": {"repositoriesOrError": {
            "__typename": "RepositoryConnection", "nodes": [merged],
        }}}

    jobs, _ = server_jobs(await read_schedules(graphql), {})
    assert {job.name: job.cron for job in jobs} == {
        "fuel": "0 0,8,16 * * *", "short": "15 2 * * *", "alone_catch_up": "15 5 * * *",
    }


@pytest.mark.anyio
async def test_history_is_read_page_by_page() -> None:
    rows = [
        {"runId": str(i), "pipelineName": f"job{i % 3}", "startTime": float(i),
         "endTime": None if i == 6 else i + 2.5,
         "repositoryOrigin": {"repositoryLocationName": "ours"}}
        for i in range(7)
    ]

    async def graphql(_query: str, variables: dict[str, object]) -> dict[str, object]:
        start = 0 if variables["cursor"] is None else int(str(variables["cursor"])) + 1
        return {"data": {"runs": {"__typename": "Runs", "results": rows[start:start + 3]}}}

    runs = await read_run_history(graphql, since=0.0, page=3)
    assert len(runs) == 6
    # 3초 간격이 아니라 1초마다 시작해 2.5초씩 도니 셋이 함께 돈다.
    assert most_together(runs) == {("ours", f"job{i}"): 3 for i in range(3)}
    with pytest.raises(ValueError, match="너무 많아"):
        await read_run_history(graphql, since=0.0, page=3, pages=1)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("body", "error"),
    [
        ({"repositoriesOrError": {"__typename": "RepositoryConnection", "nodes": []}},
         GraphQLShapeError),
        ({"data": {"repositoriesOrError": {"__typename": "RepositoryConnection", "nodes": []}},
          "errors": [{"message": "일부 실패"}]}, GraphQLResponseError),
        ({"data": None, "errors": [{"message": "실패"}]}, GraphQLResponseError),
        ({"data": None}, GraphQLResponseError),
    ],
)
async def test_wrong_and_partial_responses_are_errors(
    body: dict[str, object], error: type[Exception]
) -> None:
    async def graphql(_query: str, _variables: dict[str, object]) -> dict[str, object]:
        return body

    with pytest.raises(error) as caught:
        await read_schedules(graphql)
    if error is GraphQLShapeError:
        assert "data 안쪽만" in str(caught.value)


@pytest.mark.anyio
async def test_retired_settings_are_not_reloaded_but_missing_active_ones_are() -> None:
    dagster = FakeDagster()
    dagster.stored["retired"] = _setting("5 4 * * *", 1)
    applier = dagster.applier()
    applier.manage({"ferry": DEFAULT})
    assert await applier.apply() == []
    assert not dagster.reloads
    applier.manage({"ferry": DEFAULT, "retired": DEFAULT})
    assert await applier.apply() == ["retired"]
    assert dagster.reloads == 1
    assert not dagster.marks
