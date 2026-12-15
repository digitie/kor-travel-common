# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster 브리지 시험: 명명 operation 유효성, leader·epoch fencing, 끝난 run 로그 catch-up."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from fakedagster import FakeDagster, _cursor
from opspg import DSN
from sqlalchemy import text
from sqlalchemy.pool import NullPool

from kortravelcommon.ops.dagster_bridge import (
    OPERATIONS,
    DagsterBridge,
    DagsterUnavailable,
    DeferBridgeRun,
    Fenced,
    _overlap_cursor,
)
from kortravelcommon.ops.events import LedgerConfig


def test_named_operations_validate_against_pinned_dagster_schema() -> None:
    pytest.importorskip("dagster_graphql")
    from dagster_graphql.schema import create_schema
    from graphql import parse, validate

    schema = create_schema()
    for name, document in OPERATIONS.items():
        assert name.startswith("KtOps")
        errors = validate(schema.graphql_schema, parse(document))
        assert errors == [], (name, errors)


@pytest.mark.parametrize("limit", [-1, 0, 1001, 2000, True, 12.5])
def test_invalid_event_page_limit_fails_before_graphql(limit) -> None:
    with pytest.raises(ValueError, match="logsForRun page_limit"):
        DagsterBridge(engine=None, leader_engine=None, cfg=None, graphql=None,  # type: ignore[arg-type]
                      code_locations=("test",), page_limit=limit)


@pytest.mark.pg
@pytest.mark.anyio
@pytest.mark.parametrize("limit", [1, 1000])
async def test_event_page_limit_boundaries(ledger, limit: int) -> None:
    fake = FakeDagster()
    fake.add_run("bound", location="kor_travel_map", job="sync", status="STARTED", t=time.time())
    bridge = _bridge(ledger, fake, page_limit=limit, overlap_ids=0)
    try:
        stats = await bridge.poll_once()
        assert stats is not None and stats.run_events == 1
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


def test_overlap_cursor() -> None:
    assert _overlap_cursor(_cursor(1000), 200) == _cursor(800)
    assert _overlap_cursor(_cursor(100), 200) is None
    assert _overlap_cursor(None, 200) is None
    assert _overlap_cursor("opaque", 200) == "opaque"


def _bridge(led, fake, **kw) -> DagsterBridge:
    from sqlalchemy import event
    from sqlalchemy.ext.asyncio import create_async_engine

    leader_engine = create_async_engine(DSN, poolclass=NullPool)

    @event.listens_for(leader_engine.sync_engine, "connect")
    def _role(dbapi_conn, _r):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute(f'SET ROLE "{led.runtime}"')
        cur.close()
        dbapi_conn.commit()

    return DagsterBridge(
        engine=led.app, leader_engine=leader_engine, cfg=led.cfg, graphql=fake,
        code_locations=("kor_travel_map",), **kw,
    )


async def _events(led, topic: str | None = None) -> list[tuple[int, str, str, dict]]:
    import json

    sql = f"SELECT seq, topic, key, data FROM {led.schema}.ops_event"
    if topic:
        sql += f" WHERE topic = '{topic}'"
    async with led.admin.connect() as conn:
        rows = (await conn.execute(text(sql + " ORDER BY seq"))).all()
    return [(int(r[0]), r[1], r[2], json.loads(r[3]) if isinstance(r[3], str) else r[3])
            for r in rows]


@pytest.mark.pg
@pytest.mark.anyio
async def test_leader_election_and_epoch_fencing(ledger) -> None:
    fake = FakeDagster()
    fake.add_run("r1", location="kor_travel_map", job="sync", status="STARTED", t=time.time())
    b1, b2 = _bridge(ledger, fake, leader_id="b1"), _bridge(ledger, fake, leader_id="b2")
    try:
        assert await b1.ensure_leader() and b1.epoch == 1
        assert not await b2.ensure_leader()
        assert await b1.ensure_leader()  # 잠금을 아직 쥐었다
        # leader 세션 유실 → 다른 프로세스가 epoch를 올리고 이어 받는다
        async with ledger.admin.begin() as conn:
            await conn.execute(text(
                "SELECT pg_terminate_backend(pid) FROM pg_locks WHERE locktype = 'advisory' "
                "AND objid = :k AND objsubid = 2 AND classid = :ns"),
                {"k": ledger.cfg.bridge_key, "ns": ledger.cfg.namespace_key})
        assert await b2.ensure_leader() and b2.epoch == 2
        # 옛 leader가 잠금 확인을 건너뛰고 써도 epoch 검사로 rollback된다
        b1.epoch = 1

        async def still_mine() -> bool:
            return True

        b1._holds_lock = still_mine  # type: ignore[method-assign]
        with pytest.raises(Fenced):
            await b1.poll_once()
        assert await _events(ledger) == []
        stats = await b2.poll_once()
        assert stats is not None and stats.run_events == 1
        assert [e[2] for e in await _events(ledger, "dagster.run")] == ["r1"]
    finally:
        await b1.step_down()
        await b2.step_down()
        await b1.leader_engine.dispose()
        await b2.leader_engine.dispose()


@pytest.mark.pg
@pytest.mark.anyio
async def test_finished_run_catch_up_with_persisted_cursor_and_overlap(ledger) -> None:
    fake = FakeDagster()
    now = time.time()
    finished: list[str] = []

    async def on_finished(conn, run) -> None:
        finished.append(run.run_id)

    # 두 주기 사이에 시작·종료한 짧은 run(첫 관측이 이미 SUCCESS)과 다른 앱 run.
    fake.add_run("short", location="kor_travel_map", job="sync", status="SUCCESS", t=now)
    for i in range(250):
        fake.add_event("short", "STEP_START", f"s{i}", 1765502100000 + i)
        fake.add_event("short", "STEP_SUCCESS", f"s{i}", 1765502100500 + i)
    fake.add_run("other", location="kor_travel_geo", job="x", status="FAILURE", t=now)
    bridge = _bridge(ledger, fake, on_run_finished=on_finished, page_limit=100,
                     max_pages_per_run=20)
    try:
        stats = await bridge.poll_once()
        assert stats is not None
        assert (stats.run_events, stats.step_events, stats.finished) == (1, 500, 1)
        assert stats.log_pages == 5
        runs = await _events(ledger, "dagster.run")
        assert [(r[2], r[3]["status"], r[3]["prev_status"]) for r in runs] == [
            ("short", "SUCCESS", None)]
        steps = await _events(ledger, "dagster.step")
        assert len(steps) == 500 and steps[-1][3]["status"] == "SUCCEEDED"
        assert finished == ["short"]
        # 다시 돌아도 중복 이벤트·콜백 없음(끝난 run은 다시 읽지 않는다)
        stats2 = await bridge.poll_once()
        assert stats2 is not None and stats2.run_events == 0 and stats2.step_events == 0
        assert len(await _events(ledger)) == 501 and finished == ["short"]
        async with ledger.admin.connect() as conn:
            row = (await conn.execute(text(
                f"SELECT status, finished, log_cursor FROM {ledger.schema}.ops_bridge_run"))).one()
        assert row[0] == "SUCCESS" and row[1] is True and row[2] == _cursor(500)
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


@pytest.mark.pg
@pytest.mark.anyio
async def test_in_progress_run_reads_new_events_from_overlapped_cursor(ledger) -> None:
    fake = FakeDagster()
    t0 = time.time()
    fake.add_run("live", location="kor_travel_map", job="sync", status="STARTED", t=t0)
    fake.add_event("live", "STEP_START", "fetch", 1)
    bridge = _bridge(ledger, fake)
    try:
        await bridge.poll_once()
        fake.add_event("live", "STEP_UP_FOR_RETRY", "fetch", 2)
        fake.add_event("live", "STEP_FAILURE", "fetch", 3, level="ERROR",
                       error_class="HTTPStatusError")
        await bridge.poll_once()  # run 상태는 그대로지만 진행 중이라 로그를 읽는다
        fake.set_status("live", "FAILURE", t0 + 5)
        stats = await bridge.poll_once()
        assert stats is not None and stats.finished == 1
        steps = [(e[3]["status"], e[3].get("error_class")) for e in await _events(
            ledger, "dagster.step")]
        assert steps == [("RUNNING", None), ("RETRYING", None), ("FAILED", "HTTPStatusError")]
        runs = [(e[3]["prev_status"], e[3]["status"]) for e in await _events(
            ledger, "dagster.run")]
        assert runs == [(None, "STARTED"), ("STARTED", "FAILURE")]
        # 겹쳐 읽기: 두 번째 주기부터 afterCursor가 마지막 storage id − 200(→ 처음부터)였다
        reads = [v for op, v in fake.calls if op == "KtOpsRunEvents"]
        assert reads[1]["afterCursor"] is None
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


@pytest.mark.pg
@pytest.mark.anyio
async def test_truncated_logs_keep_finished_run_open_until_drained(ledger) -> None:
    """리뷰 A-1: 주기당 쪽 상한에 걸린 끝난 run은 로그를 다 읽을 때까지 열린 run으로 남는다."""
    fake = FakeDagster()
    fake.add_run("big", location="kor_travel_map", job="sync", status="FAILURE", t=time.time())
    for i in range(15):
        fake.add_event("big", "STEP_START", f"s{i}", 10 + i)
        fake.add_event("big", "STEP_FAILURE" if i == 14 else "STEP_SUCCESS", f"s{i}", 100 + i)
    finished: list[str] = []

    async def on_finished(conn, run) -> None:
        finished.append(run.run_id)

    bridge = _bridge(ledger, fake, on_run_finished=on_finished, page_limit=10,
                     max_pages_per_run=1, overlap_ids=0)
    with pytest.raises(ValueError):  # 겹쳐 읽기 ≥ 주기당 읽는 양이면 진행하지 못한다
        _bridge(ledger, fake, page_limit=10, max_pages_per_run=1, overlap_ids=10)
    try:
        for _ in range(2):
            stats = await bridge.poll_once()
            assert stats is not None and stats.finished == 0 and finished == []
        stats = await bridge.poll_once()
        assert stats is not None and stats.finished == 1 and finished == ["big"]
        steps = await _events(ledger, "dagster.step")
        assert len(steps) == 30 and steps[-1][3]["status"] == "FAILED"
        await bridge.poll_once()
        assert finished == ["big"]  # 다시 부르지 않는다
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


@pytest.mark.pg
@pytest.mark.anyio
async def test_epoch_failure_releases_lock_and_pool_guard(ledger) -> None:
    """리뷰 A-2·A-3: epoch 갱신이 실패하면 잠금을 내려놓는다. pool 쓰는 leader 엔진은 거절."""
    from sqlalchemy.ext.asyncio import create_async_engine

    pooled = create_async_engine(DSN)
    with pytest.raises(ValueError):
        DagsterBridge(engine=ledger.app, leader_engine=pooled, cfg=ledger.cfg,
                      graphql=FakeDagster(), code_locations=("x",))
    await pooled.dispose()

    class Broken:
        def begin(self):
            raise RuntimeError("pool timeout")

    b1, b2 = _bridge(ledger, FakeDagster()), _bridge(ledger, FakeDagster())
    real = b1.engine
    b1.engine = Broken()  # type: ignore[assignment]
    try:
        with pytest.raises(RuntimeError):
            await b1.ensure_leader()
        assert b1.epoch is None and b1._leader_conn is None
        assert await b2.ensure_leader()  # 잠금이 남아 있지 않다
        b1.engine = real
        assert not await b1.ensure_leader()
    finally:
        await b1.step_down()
        await b2.step_down()
        await b1.leader_engine.dispose()
        await b2.leader_engine.dispose()


@pytest.mark.pg
@pytest.mark.anyio
async def test_runs_limit_truncation_does_not_skip_older_runs(ledger) -> None:
    """리뷰 A-4: 최신순 응답이 상한에 잘리면 cursor는 잘린 쪽의 가장 옛 값까지만 오른다."""
    fake = FakeDagster()
    base = time.time()
    for i in range(3):
        fake.add_run(f"r{i}", location="kor_travel_map", job="sync", status="SUCCESS",
                     t=base + i)
    fake.set_status("r0", "SUCCESS", base + 10)  # 가장 먼저 생성됐지만 가장 늦게 갱신(리뷰 A-4)
    bridge = _bridge(ledger, fake, runs_limit=2)
    try:
        await bridge.poll_once()
        keys = sorted(e[2] for e in await _events(ledger, "dagster.run"))
        assert keys == ["r0", "r1", "r2"]
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


@pytest.mark.pg
@pytest.mark.anyio
async def test_terminal_hint_survives_restart_and_metadata_error(admin_engine) -> None:
    from opspg import _exec_all, drop_ledger, make_ledger

    from kortravelcommon.ops.failure_store import failure_store_upgrade_sql, record_run_finished

    class UnavailableDetail(FakeDagster):
        async def execute(self, operation, variables):
            if operation == "KtOpsTerminalRun":
                raise DagsterUnavailable("BAD_TERMINAL_CURSOR")
            return await super().execute(operation, variables)

    ledger = await make_ledger(admin_engine, maintenance=False)
    await _exec_all(ledger.admin, failure_store_upgrade_sql(ledger.cfg), role=ledger.owner)
    fake = UnavailableDetail()
    now = time.time()
    fake.add_run("large", location="kor_travel_map", job="sync", status="STARTED", t=now)
    for i in range(2_010):
        fake.add_event("large", "ENGINE_EVENT", None, i + 1)
    fake.add_event("large", "STEP_FAILURE", "parse[17]", 2_011, error_class="ValueError")
    fake.add_run("other", location="kor_travel_map", job="next", status="STARTED", t=now)
    fake.add_run("slow", location="kor_travel_map", job="limited", status="CANCELED", t=now)
    fake.add_event("slow", "ENGINE_EVENT", None, 3_000)
    fake.events["slow"][0][1]["message"] = (
        "Canceling due to exceeding maximum runtime of 60 seconds."
    )

    async def finished(conn, run):
        assert run.terminal_details is not None
        await record_run_finished(
            conn,
            ledger.cfg,
            run,
            failure=run.terminal_details.failure,
            alerts_enabled=True,
        )

    settings = dict(
        on_run_finished=finished,
        failure_app_prefixes=(),
        page_limit=500,
        max_pages_per_run=1,
        overlap_ids=0,
    )
    first = _bridge(ledger, fake, **settings)
    next_bridge = _bridge(ledger, fake, **settings)
    try:
        for _ in range(5):
            await first.poll_once()
        await first.step_down()
        fake.set_status("large", "FAILURE", now + 1)
        stats = await next_bridge.poll_once()
        assert stats is not None and stats.finished == 1
        assert {r[2] for r in await _events(ledger, "dagster.run")} == {"large", "other", "slow"}
        async with ledger.app.connect() as conn:
            groups = dict(
                (
                    await conn.execute(
                        text(
                            f"SELECT kind, components ->> 'root_error_class' "
                            f"FROM {ledger.cfg.q('ops_failure_signature')}"
                        )
                    )
                ).all()
            )
            assert groups["v1"] == "ValueError"
            assert groups["canceled_max_runtime"] == ""
            assert (
                await conn.execute(
                    text(
                        f"SELECT count(*) FROM {ledger.cfg.q('ops_bridge_run')} "
                        "WHERE failure_hint IS NOT NULL"
                    )
                )
            ).scalar_one() == 0
    finally:
        for item in (first, next_bridge):
            await item.step_down()
            await item.leader_engine.dispose()
        await drop_ledger(ledger)


_LOCATION = "kor_travel_map"
_ORIGIN = {"repositoryLocationName": _LOCATION, "repositoryName": "__repo__"}
_SCOPE = {"__typename": "Run", "runId": "old", "jobName": "sync", "repositoryOrigin": _ORIGIN}


@pytest.mark.parametrize("repositories", [
    {}, {"other": "__repo__"}, {_LOCATION: " "}, {_LOCATION: None}, {_LOCATION: 1},
    {_LOCATION: " padded"}, {_LOCATION: "__repo__", " ": "unknown"},
])
def test_repository_mapping_fails_closed(repositories):
    with pytest.raises(ValueError, match="repositories"):
        DagsterBridge(
            engine=Mock(), leader_engine=Mock(), cfg=Mock(), graphql=Mock(),
            code_locations=(_LOCATION,), repositories=repositories,
        )


def _offline_bridge(graphql, **kwargs):
    kwargs.setdefault("repositories", {_LOCATION: "__repo__"})
    return DagsterBridge(
        engine=MagicMock(), leader_engine=Mock(pool=Mock(spec=NullPool)),
        cfg=LedgerConfig(namespace_key=1, schema="ops", runtime_roles=("reader",)),
        graphql=graphql, code_locations=(_LOCATION,), **kwargs,
    )


@pytest.mark.anyio
async def test_legacy_bridge_without_repository_keeps_location_only_contract():
    fake = FakeDagster()
    fake.add_run("local", location=_LOCATION, job="sync", status="STARTED", t=100)
    del fake.runs["local"]["repositoryOrigin"]["repositoryName"]
    bridge = _offline_bridge(fake, repositories=None)
    assert [run.run_id for run in await bridge._fetch_runs(0)] == ["local"]
    assert await bridge._owns_stored_run("old", _LOCATION + ":sync")
    assert [name for name, _ in fake.calls] == ["KtOpsRunsUpdatedSince"]


@pytest.mark.anyio
async def test_mixed_page_defers_foreign_events_before_hint():
    fake = FakeDagster()
    for name in ("local", "foreign", "forged"):
        fake.add_run(name, location=_LOCATION, job="sync", status="FAILURE", t=100)
    fake.runs["foreign"]["repositoryOrigin"]["repositoryName"] = "other"
    fake.runs["forged"]["repositoryOrigin"]["repositoryLocationName"] = "other"
    bridge = _offline_bridge(fake, runs_limit=2)
    runs = await bridge._fetch_runs(0)
    assert [r.run_id for r in runs] == ["local"]
    assert fake.calls[1][1]["cursor"] == "foreign"
    fake.add_event("local", "STEP_FAILURE", "foreign", 1)
    fake.events["local"][0][1]["runId"] = "foreign"
    fake.add_event("local", "STEP_START", "local", 2)
    hint = {}
    with pytest.raises(DeferBridgeRun):
        await bridge._fetch_logs("local", None, hint)
    assert not hint
    legacy = _offline_bridge(fake, repositories=None)
    events, cursor, _, _ = await legacy._fetch_logs("local", None, hint)
    assert [event["stepKey"] for event in events] == ["local"]
    assert not hint and cursor == _cursor(2)


def _stored_bridge(execute):
    finished, hub = AsyncMock(), Mock()
    bridge = _offline_bridge(Mock(execute=execute), on_run_finished=finished, hub=hub,
                             failure_app_prefixes=())
    bridge.ensure_leader = AsyncMock(return_value=True)
    bridge.epoch = 1
    stored = Mock()
    stored.all.return_value = [("old", _LOCATION + ":sync", "FAILURE", 1, None, False, None)]
    bridge.engine.connect.return_value.__aenter__.return_value.execute = AsyncMock(
        side_effect=[Mock(scalar_one=lambda: 10), stored]
    )
    write = AsyncMock(return_value=Mock(rowcount=1))
    bridge.engine.begin.return_value.__aenter__.return_value.execute = write
    return bridge, finished, hub, write


@pytest.mark.anyio
@pytest.mark.parametrize("result", [
    None, {"__typename": "RunNotFoundError"}, _SCOPE | {"runId": "another"},
    _SCOPE | {"jobName": "another"}, _SCOPE | {"repositoryOrigin": None},
    _SCOPE | {"repositoryOrigin": _ORIGIN | {"repositoryName": "foreign"}},
    _SCOPE | {"repositoryOrigin": _ORIGIN | {"repositoryLocationName": "foreign"}},
    DagsterUnavailable("offline"), TimeoutError(),
])
async def test_unverified_historical_id_never_reads_logs_or_finishes(result):
    execute = AsyncMock(side_effect=[
        {"runsOrError": {"__typename": "Runs", "results": []}},
        result if isinstance(result, Exception) else {"pipelineRunOrError": result},
    ])
    bridge, finished, hub, write = _stored_bridge(execute)
    stats = await bridge.poll_once()
    assert stats is not None and stats.run_ids == []
    assert stats.finished == stats.log_pages == stats.step_events == stats.run_events == 0
    assert execute.await_count == 2
    assert execute.await_args.args == ("KtOpsBridgeRunScope", {"runId": "old"})
    finished.assert_not_awaited()
    hub.publish_volatile.assert_not_called()
    write.assert_awaited_once()  # 주기 자체의 epoch 확인만 허용한다.
    assert "ops_bridge_state" in str(write.await_args.args[0])


@pytest.mark.anyio
async def test_list_rejection_cannot_be_reversed_by_stored_id():
    foreign = _SCOPE | {"repositoryOrigin": _ORIGIN | {"repositoryName": "other"}}
    execute = AsyncMock(return_value={"runsOrError": {"__typename": "Runs", "results": [foreign]}})
    bridge, finished, hub, write = _stored_bridge(execute)
    stats = await bridge.poll_once()
    assert stats is not None and stats.run_ids == []
    execute.assert_awaited_once()
    finished.assert_not_awaited()
    hub.publish_volatile.assert_not_called()
    write.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize("repository", ["__repo__", "other"])
async def test_historical_scope_and_terminal_detail_must_agree(repository):
    detail = _SCOPE | {
        "repositoryOrigin": _ORIGIN | {"repositoryName": repository},
        "eventConnection": {"events": [], "hasMore": False},
    }
    execute = AsyncMock(side_effect=[
        {"runsOrError": {"__typename": "Runs", "results": []}},
        {"pipelineRunOrError": _SCOPE},
        {"logsForRun": {"__typename": "EventConnection", "events": [], "hasMore": False}},
        {"pipelineRunOrError": detail},
    ])
    bridge, finished, hub, write = _stored_bridge(execute)
    stats = await bridge.poll_once()
    if repository == "other":
        assert stats is not None and stats.run_ids == [] and stats.finished == 0
        write.assert_awaited_once()
        assert "ops_bridge_state" in str(write.await_args.args[0])
        finished.assert_not_awaited()
    else:
        assert stats is not None and stats.run_ids == ["old"] and stats.finished == 1
        finished.assert_awaited_once()
        assert finished.await_args.args[1].terminal_details.failure is not None
    assert [call.args[0] for call in execute.await_args_list] == [
        "KtOpsRunsUpdatedSince", "KtOpsBridgeRunScope", "KtOpsRunEvents", "KtOpsTerminalRun",
    ]
    hub.publish_volatile.assert_not_called()


@pytest.mark.pg
@pytest.mark.anyio
async def test_only_verified_stored_run_resumes_without_list_row(ledger):
    class Historical(FakeDagster):
        async def execute(self, operation, variables):
            if operation == "KtOpsBridgeRunScope":
                self.calls.append((operation, variables))
                run_id = variables["runId"]
                origin = _ORIGIN if run_id == "old" else _ORIGIN | {"repositoryName": "foreign"}
                node = _SCOPE | {"runId": run_id, "repositoryOrigin": origin}
                return {"pipelineRunOrError": node}
            return await super().execute(operation, variables)

    fake = Historical()
    fake.add_run("fresh", location=_LOCATION, job="sync", status="STARTED", t=time.time())
    finished = AsyncMock()
    bridge = _bridge(
        ledger, fake, repositories={_LOCATION: "__repo__"}, on_run_finished=finished,
    )
    table = ledger.cfg.q("ops_bridge_run")
    try:
        async with ledger.app.begin() as db:
            for key in ("foreign", "old", "fresh"):
                await db.execute(
                    text(f"INSERT INTO {table} (run_id,job_key,status) VALUES (:id,:job,:status)"),
                    {"id": key, "job": _LOCATION + ":sync",
                     "status": "STARTED" if key == "fresh" else "FAILURE"},
                )
                fake.events[key] = []
                fake.add_event(key, "STEP_START", "work", 1)
        stats = await bridge.poll_once()
        assert stats is not None and sorted(stats.run_ids) == ["fresh", "old"]
        assert sorted(v["runId"] for op, v in fake.calls if op == "KtOpsBridgeRunScope") == [
            "foreign", "old",
        ]
        assert sorted(v["runId"] for op, v in fake.calls if op == "KtOpsRunEvents") == [
            "fresh", "old",
        ]
        finished.assert_awaited_once()
        assert finished.await_args.args[1].run_id == "old"
        assert sorted(row[2] for row in await _events(ledger)) == ["fresh:work", "old:work"]
        async with ledger.app.connect() as db:
            rows = (await db.execute(text(
                f"SELECT run_id, finished, log_cursor FROM {table} ORDER BY run_id"
            ))).all()
        assert rows == [("foreign", False, None), ("fresh", False, _cursor(3)),
                        ("old", True, _cursor(2))]
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


class _TerminalDagster(FakeDagster):
    mismatch: str | None = None

    async def execute(self, operation, variables):
        if operation == "KtOpsTerminalRun":
            run_id = variables["runId"]
            origin = _ORIGIN if run_id != self.mismatch else _ORIGIN | {"repositoryName": "other"}
            return {"pipelineRunOrError": {
                **_SCOPE, "runId": run_id, "repositoryOrigin": origin,
                "eventConnection": {"events": [], "hasMore": False},
            }}
        return await super().execute(operation, variables)


def _poll_fixture(fake):
    hub, finished = Mock(), AsyncMock()
    bridge = _offline_bridge(
        fake, hub=hub, on_run_finished=finished, failure_app_prefixes=(), overlap_seconds=0,
    )
    bridge.ensure_leader = AsyncMock(return_value=True)
    bridge.epoch = 1
    first = ("retry", _LOCATION + ":sync", "STARTED", 1, _cursor(210), False, {"step": {}})
    known = ("good", _LOCATION + ":sync", "FAILURE", 200, _cursor(212), True, None)

    def reads(after, rows, ids):
        return (Mock(scalar_one=lambda: after), Mock(all=lambda: rows), Mock(all=lambda: ids))

    bridge.engine.connect.return_value.__aenter__.return_value.execute = AsyncMock(
        side_effect=[*reads(10, [first], [first]), *reads(10, [first], [first, known])]
    )
    write = AsyncMock(return_value=Mock(rowcount=1))
    bridge.engine.begin.return_value.__aenter__.return_value.execute = write
    return bridge, finished, hub, write


@pytest.mark.anyio
async def test_terminal_mismatch_isolated_and_retried_from_persisted_cursors():
    fake = _TerminalDagster()
    fake.next_id = 211
    for name, updated in (("retry", 20), ("good", 200)):
        fake.add_run(name, location=_LOCATION, job="sync", status="FAILURE", t=updated)
        fake.add_event(name, "STEP_FAILURE", "work", 100)
    fake.mismatch = "retry"
    bridge, finished, hub, write = _poll_fixture(fake)
    stats = await bridge.poll_once()
    assert stats is not None and stats.run_ids == ["good"]
    assert stats.run_events == stats.step_events == stats.finished == 1
    assert [c.args[1].run_id for c in finished.await_args_list] == ["good"]
    assert [c.args[-1]["run_id"] for c in hub.publish_volatile.call_args_list] == ["good"]
    fence, emitted, upsert = write.await_args_list
    assert fence.args[1]["mu"] is None and fence.args[1]["since"] == 10
    assert [e["key"] for e in emitted.args[1]] == ["good", "good:work"]
    assert [(r["run_id"], r["status"]) for r in upsert.args[1]] == [("good", "FAILURE")]
    assert all(key[0] == "good" for key in bridge._recent_lines)

    fake.mismatch = None
    write.reset_mock()
    stats = await bridge.poll_once()
    assert stats is not None and stats.run_ids == ["retry"]
    assert stats.run_events == stats.step_events == stats.finished == 1
    assert [c.args[1].run_id for c in finished.await_args_list] == ["good", "retry"]
    assert [c.args[-1]["run_id"] for c in hub.publish_volatile.call_args_list] == ["good", "retry"]
    assert [v["afterCursor"] for op, v in fake.calls
            if op == "KtOpsRunEvents" and v["runId"] == "retry"] == [_cursor(10), _cursor(10)]
    fence, emitted, upsert, clear_hint = write.await_args_list
    assert fence.args[1]["mu"] == 200
    assert [e["key"] for e in emitted.args[1]] == ["retry", "retry:work"]
    assert upsert.args[1][0]["log_cursor"] == _cursor(211)
    assert upsert.args[1][0]["status"] == "FAILURE"
    assert clear_hint.args[1] == [{"run_id": "retry", "hint_json": None}]


@pytest.mark.anyio
async def test_commit_failure_does_not_consume_volatile_lines():
    fake = _TerminalDagster()
    fake.next_id = 211
    fake.add_run("retry", location=_LOCATION, job="sync", status="STARTED", t=20)
    for _ in range(2):
        fake.add_event("retry", "STEP_START", "work", 100)
    bridge, _, hub, _ = _poll_fixture(fake)
    bridge.engine.begin.return_value.__aexit__.side_effect = [RuntimeError("commit"), False]
    with pytest.raises(RuntimeError, match="commit"):
        await bridge.poll_once()
    hub.publish_volatile.assert_not_called()
    assert not bridge._recent_lines
    stats = await bridge.poll_once()
    assert stats is not None and stats.run_ids == ["retry"]
    hub.publish_volatile.assert_called_once()
    assert len(bridge._recent_lines) == 1


@pytest.mark.pg
@pytest.mark.anyio
async def test_new_terminal_mismatch_retried_after_newer_successful_commit(admin_engine):
    from opspg import _exec_all, drop_ledger, make_ledger

    from kortravelcommon.ops.failure_store import failure_store_upgrade_sql

    ledger = await make_ledger(admin_engine, maintenance=False)
    fake = _TerminalDagster()
    # 생성 역순으로 보류 대상부터 읽는다. 첫 관측이므로 재시도할 기존 원장 행도 없다.
    for name, updated in (("good", 200), ("retry", 20)):
        fake.add_run(name, location=_LOCATION, job="sync", status="FAILURE", t=updated)
        fake.add_event(name, "STEP_FAILURE", "work", 100)
    fake.mismatch = "retry"
    hub, finished = Mock(), AsyncMock()
    bridge = _bridge(
        ledger, fake, hub=hub, on_run_finished=finished, failure_app_prefixes=(),
        repositories={_LOCATION: "__repo__"}, overlap_seconds=0,
    )
    state = ledger.cfg.q("ops_bridge_state")
    table = ledger.cfg.q("ops_bridge_run")
    try:
        await _exec_all(ledger.admin, failure_store_upgrade_sql(ledger.cfg), role=ledger.owner)
        async with ledger.app.begin() as db:
            await db.execute(text(f"UPDATE {state} SET runs_updated_after = 10"))
        for expected, cutoff in [(["good"], 10), (["good", "retry"], 200)]:
            stats = await bridge.poll_once()
            assert stats is not None and stats.run_ids == [expected[-1]]
            assert [c.args[1].run_id for c in finished.await_args_list] == expected
            assert [c.args[-1]["run_id"] for c in hub.publish_volatile.call_args_list] == expected
            assert [e[2] for e in await _events(ledger, "dagster.run")] == expected
            assert [e[2] for e in await _events(ledger, "dagster.step")] == [
                key + ":work" for key in expected
            ]
            async with ledger.app.connect() as db:
                assert await db.scalar(text(f"SELECT runs_updated_after FROM {state}")) == cutoff
                rows = (await db.execute(text(
                    f"SELECT run_id, status, finished FROM {table} ORDER BY run_id"
                ))).all()
                assert rows == [(key, "FAILURE", True) for key in expected]
            fake.mismatch = None
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()
        await drop_ledger(ledger)
