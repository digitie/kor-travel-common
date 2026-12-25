# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""바뀐 실행만 읽어 더한 기록이 작업마다 새로 읽은 것과 같은지."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

import pytest

from kortravelcommon import run_records
from kortravelcommon.run_records import RunRecords
from kortravelcommon.schedule_apply import (
    LoadedSchedule,
    most_together,
    read_last_runs,
    read_run_history,
    read_run_seconds,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@dataclass
class Dagster:
    """실행 기록을 가진 Dagster. 바뀐 때도 함께 둔다."""

    clock: float = 1_000_000.0
    runs: list[dict[str, Any]] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    fail: bool = False

    def add(self, job: str, status: str = "QUEUED", location: str = "ours") -> dict[str, Any]:
        run = {
            "runId": f"r{len(self.runs)}", "pipelineName": job, "status": status,
            "creationTime": self.clock, "startTime": None, "endTime": None, "allPools": [job],
            "repositoryOrigin": {"repositoryLocationName": location}, "updated": self.clock,
        }
        self.runs.append(run)
        return run

    def move(self, run: dict[str, Any], status: str) -> None:
        run["status"], run["updated"] = status, self.clock
        if status == "STARTED":
            run["startTime"] = self.clock
        elif status in ("SUCCESS", "FAILURE"):
            run["endTime"] = self.clock

    async def graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(query.split("(")[0].split()[1])
        if self.fail:
            raise ConnectionError
        newest = [dict(run) for run in reversed(self.runs)]
        if "$filter" in query:
            rows = [r for r in newest if r["updated"] > variables["filter"]["updatedAfter"]]
            if variables["cursor"] is not None:
                rows = rows[[r["runId"] for r in rows].index(variables["cursor"]) + 1:]
            return {"data": {"runs": {
                "__typename": "Runs", "results": rows[:variables["limit"]],
            }}}
        limit = 1 if "OpsLastRuns" in query else 20
        return {"data": {name.replace("f", "r"): {"results": [
            r for r in newest
            if r["pipelineName"] == asked["pipelineName"]
            and r["repositoryOrigin"]["repositoryLocationName"] == asked["tags"][0]["value"]
            and r["status"] in asked.get("statuses", (r["status"],))
        ][:limit]} for name, asked in variables.items()}}

    def records(self, **options: Any) -> RunRecords:
        return RunRecords(self.graphql, now=lambda: self.clock, **options)


JOBS = [("ours", "a"), ("ours", "b"), ("theirs", "a"), ("theirs", "never")]


def _schedule(location: str, job: str) -> LoadedSchedule:
    return LoadedSchedule(
        location=location, repository="r", name=job, job_name=job, cron="0 0 * * *",
        timezone="Asia/Seoul", running=True, default_cron=None, source=None, revision=None,
    )


async def _same(dagster: Dagster, records: RunRecords, days: float) -> None:
    """작업마다 새로 읽은 답과 견준다."""
    schedules = [_schedule(*key) for key in JOBS]
    assert await records.seconds(JOBS) == await read_run_seconds(dagster.graphql, schedules)
    last = await records.last(JOBS)
    for location in ("ours", "theirs"):
        fresh = await read_last_runs(dagster.graphql, schedules, location=location)
        mine = {job: run for (where, job), run in last.items() if where == location}
        assert {job: run["runId"] for job, run in mine.items()} == {
            job: run["runId"] for job, run in fresh.items()
        }
        assert [r["status"] for r in mine.values()] == [r["status"] for r in fresh.values()]
    since = dagster.clock - days * 86400
    fresh_past = await read_run_history(dagster.graphql, since=since)
    assert set(await records.history()) == {run for run in fresh_past if run.end > since}


@pytest.mark.anyio
@pytest.mark.parametrize("seed", range(12))
async def test_adding_changes_equals_reading_everything_again(seed: int) -> None:
    rng, dagster = random.Random(seed), Dagster()
    going: list[dict[str, Any]] = []
    records = dagster.records(page=7, pages=1000, history=86400)
    for step in range(400):
        dagster.clock += rng.choice([1, 20, 400, 3000])
        if rng.random() < 0.5:
            going.append(dagster.add(*rng.choice(["a", "b"]), location=rng.choice(
                ["ours", "theirs"]
            )))
        for run in rng.sample(going, min(len(going), rng.randrange(3))):
            dagster.move(run, "STARTED" if run["status"] == "QUEUED" else rng.choice(
                ["SUCCESS", "SUCCESS", "FAILURE"]
            ))
            if run["status"] in ("SUCCESS", "FAILURE"):
                going.remove(run)
        if step % 9 == 0:
            await _same(dagster, records, 1)


@pytest.mark.anyio
async def test_jobs_are_asked_one_by_one_only_once() -> None:
    dagster = Dagster()
    dagster.move(run := dagster.add("a"), "STARTED")
    dagster.clock += 60
    dagster.move(run, "SUCCESS")
    records = dagster.records()
    await records.last(JOBS)
    await records.seconds(JOBS)
    assert dagster.calls == ["OpsLastRuns", "OpsRunSeconds"]
    dagster.calls.clear()
    # 바로 다시 물으면 읽지 않고, 나중에 물으면 바뀐 것만 읽는다.
    await records.last(JOBS)
    assert dagster.calls == []
    dagster.clock += 60
    await records.last(JOBS)
    await records.seconds(JOBS)
    assert dagster.calls == ["OpsRunChanges"]
    # 새로 생긴 작업만 따로 묻는다.
    await records.last([*JOBS, ("ours", "new")])
    assert dagster.calls == ["OpsRunChanges", "OpsLastRuns"]


@pytest.mark.anyio
async def test_too_many_changes_start_over_and_failures_keep_the_records() -> None:
    dagster = Dagster()
    records = dagster.records(page=5, pages=2)
    await _same(dagster, records, 3)
    for _ in range(30):
        dagster.clock += 60
        dagster.move(run := dagster.add("a"), "STARTED")
        dagster.clock += 60
        dagster.move(run, "SUCCESS")
    await _same(dagster, records, 3)
    assert dagster.calls.count("OpsRunSeconds") == 4  # 견주느라 읽은 둘과, 처음과 다시 읽은 것.
    dagster.clock += 60
    dagster.fail = True
    with pytest.raises(ConnectionError):
        await records.last(JOBS)
    dagster.fail = False
    dagster.move(dagster.add("b"), "STARTED")
    await _same(dagster, records, 3)


@pytest.mark.anyio
async def test_an_ended_run_does_not_go_back() -> None:
    dagster = Dagster()
    records = dagster.records()
    records._merge({("ours", "a"): [dagster.add("a", "SUCCESS")]})
    late = {**dagster.runs[0], "status": "STARTED"}
    records._merge({("ours", "a"): [late]})
    assert (await records.last([("ours", "a")]))["ours", "a"]["status"] == "SUCCESS"


@pytest.mark.anyio
async def test_a_run_whose_end_changes_later_is_counted_once() -> None:
    dagster = Dagster()
    dagster.move(run := dagster.add("a"), "STARTED")
    dagster.clock += 60
    dagster.move(run, "FAILURE")
    records = dagster.records()
    await records.history()
    dagster.clock += 60
    dagster.move(run, "FAILURE")  # 감시가 실패로 적은 뒤 프로세스가 끝을 다시 적었다.
    past = await records.history()
    assert [item.end for item in past] == [dagster.clock]
    assert most_together(past) == {("ours", "a"): 1}


@pytest.mark.anyio
async def test_queries_match_the_installed_dagster_schema() -> None:
    pytest.importorskip("dagster_graphql")
    from dagster_graphql.schema import create_schema
    from graphql import parse, validate

    schema, seen = create_schema().graphql_schema, [run_records._CHANGED]

    async def capture(query: str, _variables: dict[str, object]) -> dict[str, object]:
        seen.append(query)
        return {"data": {}}

    records = RunRecords(capture)
    await records.last(JOBS)
    await records.seconds(JOBS)
    assert len(seen) == 3
    for query in seen:
        assert validate(schema, parse(query)) == []


@pytest.mark.anyio
async def test_what_was_read_before_a_failure_is_kept() -> None:
    """묶음 하나가 실패해도 앞에서 읽은 작업은 다시 묻지 않는다. 답은 한 번에 읽은 것과 같다."""
    dagster, asked = Dagster(), []
    jobs = [("ours", f"job{i:02}") for i in range(45)]
    for _, job in jobs:
        run = dagster.add(job, "STARTED")
        dagster.move(run, "STARTED")
        dagster.clock += 60
        dagster.move(run, "SUCCESS")
    down = [True]

    async def graphql(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "OpsRunSeconds" in query:
            asked.append(len(variables))
            if down[0] and len(asked) == 3:
                raise ConnectionError
        return await dagster.graphql(query, variables)

    records = RunRecords(graphql, now=lambda: dagster.clock)
    with pytest.raises(ConnectionError):
        await records.seconds(jobs)
    down[0] = False
    found = await records.seconds(jobs)
    assert asked == [20, 20, 5, 5]
    assert found == await dagster.records().seconds(jobs) and len(found) == 45
