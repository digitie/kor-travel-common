# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""P0 실측(설계 §5.7·§13): 원장 잠금 보유·대기, WAL fsync, 브리지 catch-up 500 이벤트의
subtransaction 수, RR fallback 비용, tail·재전송 조회 비용.

수치는 실행한 장비의 값이다(n150급 실측이 아니다). `KT_OPS_MEASURE_OUT`에 경로를 주면 JSON으로
남기고, 항상 `OPS-MEASURE` 줄로 출력한다(`pytest -s`). 판정 단언은 정확성(빈틈·중복·
subtransaction 수)만 하고 시간 상한은 단언하지 않는다(장비 의존 — 실측 기록이 수용 기준이다).
"""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import time
from datetime import datetime

import pytest
from fakedagster import FakeDagster
from sqlalchemy import event, text
from sqlalchemy.pool import NullPool

from kortravelcommon.ops.dagster_bridge import DagsterBridge
from kortravelcommon.ops.events import emit_event

pytestmark = [pytest.mark.pg, pytest.mark.anyio]

RESULTS: dict[str, object] = {}


def _record(name: str, value: object) -> None:
    RESULTS[name] = value
    print(f"OPS-MEASURE {name} {json.dumps(value, ensure_ascii=False)}")
    out = os.environ.get("KT_OPS_MEASURE_OUT")
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(RESULTS, fh, ensure_ascii=False, indent=2)


def _pct(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))], 3)


def _summary(values_ms: list[float]) -> dict[str, float]:
    return {"n": len(values_ms), "p50_ms": _pct(values_ms, 0.5), "p99_ms": _pct(values_ms, 0.99),
            "max_ms": round(max(values_ms), 3), "mean_ms": round(statistics.mean(values_ms), 3)}


# 이 연결이 만든 하위 트랜잭션만 센다. 서버의 다음 xid로 세면 autovacuum의 것이 섞인다.
# commit 때 도는 trigger를 먼저 돌린 뒤 읽는다. 64개까지만 세고 넘으면 두 번째 값이 참이다.
_APPLY_NOW = "SET CONSTRAINTS ALL IMMEDIATE"
_SUBXACTS = (
    "SELECT s.subxact_count, s.subxact_overflowed "
    "FROM pg_stat_get_backend_idset() AS b(id), pg_stat_get_backend_subxact(b.id) AS s "
    "WHERE pg_stat_get_backend_pid(b.id) = pg_backend_pid()"
)


async def _wal_io(admin) -> dict[str, float] | None:
    """PostgreSQL 18 `pg_stat_io`의 WAL 행(object='wal')."""
    async with admin.connect() as conn:
        row = (await conn.execute(text(
            "SELECT sum(fsyncs)::float8, sum(fsync_time)::float8 FROM pg_stat_io "
            "WHERE object = 'wal'"))).one()
    if row[0] is None:
        return None
    return {"fsyncs": row[0], "fsync_time_ms": row[1] or 0.0}


async def _producer_round(led, producers: int, per: int, *, emit: bool) -> tuple[list, list]:
    """commit 지연과 (emit 시) 잠금 보유 추정치 = commit 반환 시각 − 반영 행 created_at."""
    commit_ms: list[float] = []
    holds: list[tuple[str, float]] = []

    async def one(i: int) -> None:
        for n in range(per):
            key = f"m{i}-{n}-{time.monotonic_ns()}"
            async with led.app.connect() as conn:
                await conn.begin()
                if emit:
                    await emit_event(conn, led.schema, topic="m.t", key=key, kind="k",
                                     data={"n": n})
                else:
                    await conn.execute(text(f"INSERT INTO {led.schema}.m_base (k) VALUES (:k)"),
                                       {"k": key})
                t0 = time.perf_counter()
                await conn.commit()
                commit_ms.append((time.perf_counter() - t0) * 1000)
                if emit:
                    holds.append((key, time.time()))

    await asyncio.gather(*(one(i) for i in range(producers)))
    hold_ms: list[float] = []
    if emit:
        async with led.admin.connect() as conn:
            rows = dict((await conn.execute(text(
                f"SELECT key, extract(epoch FROM created_at) FROM {led.schema}.ops_event "
                "WHERE topic = 'm.t'"))).all())
        hold_ms = [(t - float(rows[k])) * 1000 for k, t in holds if k in rows]
    return commit_ms, hold_ms


async def test_measure_ledger_lock_and_wal(ledger) -> None:
    if os.environ.get("KT_OPS_MEASURE_IO_TIMING") == "1":  # 일회용 DB(CI service)에서만
        async with ledger.admin.connect() as conn:
            conn = await conn.execution_options(isolation_level="AUTOCOMMIT")
            await conn.execute(text("ALTER SYSTEM SET track_wal_io_timing = on"))
            await conn.execute(text("SELECT pg_reload_conf()"))
        await asyncio.sleep(0.5)
    async with ledger.admin.begin() as conn:
        await conn.execute(text(f'SET LOCAL ROLE "{ledger.owner}"'))
        await conn.execute(text(f"CREATE TABLE {ledger.schema}.m_base (k text)"))
        await conn.execute(text(f'GRANT INSERT ON {ledger.schema}.m_base TO "{ledger.runtime}"'))
    for producers, per in ((1, 200), (8, 50)):
        base, _ = await _producer_round(ledger, producers, per, emit=False)
        wal0 = await _wal_io(ledger.admin)
        commit, hold = await _producer_round(ledger, producers, per, emit=True)
        wal1 = await _wal_io(ledger.admin)
        result = {"baseline_commit": _summary(base), "emit_commit": _summary(commit),
                  "lock_hold_estimate": _summary(hold)}
        if producers > 1:
            # 대기 ≈ emit commit − 보유(같은 transaction의 commit 시작 → 잠금 획득)
            result["lock_wait_estimate_p99_ms"] = round(
                max(0.0, result["emit_commit"]["p99_ms"] - result["lock_hold_estimate"]["p50_ms"]),
                3)
        timed = wal0 and wal1 and wal1["fsync_time_ms"] > wal0["fsync_time_ms"]
        if wal0 and wal1 and wal1["fsyncs"] > wal0["fsyncs"] and not timed:
            result["wal_fsync"] = {"fsyncs": int(wal1["fsyncs"] - wal0["fsyncs"]),
                                   "mean_ms": "NOT_RUN(track_wal_io_timing 꺼짐)"}
        elif wal0 and wal1 and wal1["fsyncs"] > wal0["fsyncs"]:
            n = wal1["fsyncs"] - wal0["fsyncs"]
            result["wal_fsync"] = {"fsyncs": int(n), "mean_ms": round(
                (wal1["fsync_time_ms"] - wal0["fsync_time_ms"]) / n, 4),
                "p99": "NOT_RUN(누적 카운터만 있음 — 분포 없음)"}
        else:
            result["wal_fsync"] = "NOT_RUN(pg_stat_io에 WAL fsync 증가 없음)"
        _record(f"ledger_commit_{producers}x{per}", result)


def _bridge(led, fake) -> DagsterBridge:
    from opspg import DSN
    from sqlalchemy.ext.asyncio import create_async_engine

    leader_engine = create_async_engine(DSN, poolclass=NullPool)

    @event.listens_for(leader_engine.sync_engine, "connect")
    def _role(dbapi_conn, _r):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute(f'SET ROLE "{led.runtime}"')
        cur.close()
        dbapi_conn.commit()

    return DagsterBridge(engine=led.app, leader_engine=leader_engine, cfg=led.cfg, graphql=fake,
                         code_locations=("loc",), page_limit=500)


async def test_measure_bridge_catch_up_500_events(ledger) -> None:
    fake = FakeDagster()
    bridge = _bridge(ledger, fake)
    samples = []
    subxacts: list[tuple[int, bool]] = []

    def before_commit(conn) -> None:  # noqa: ANN001
        conn.exec_driver_sql(_APPLY_NOW)
        subxacts.append(tuple(conn.exec_driver_sql(_SUBXACTS).one()))

    try:
        assert await bridge.ensure_leader()
        event.listen(ledger.app.sync_engine, "commit", before_commit)
        for n in range(3):
            fake.add_run(f"r{n}", location="loc", job="j", status="SUCCESS", t=time.time())
            for i in range(250):
                fake.add_event(f"r{n}", "STEP_START", f"s{i}", 1_000 + i)
                fake.add_event(f"r{n}", "STEP_SUCCESS", f"s{i}", 2_000 + i)
            stats = await bridge.poll_once()
            assert stats is not None and stats.step_events == 500
            samples.append(stats.commit_seconds)
        async with ledger.admin.connect() as conn:
            row = (await conn.execute(text(
                f"SELECT count(*), extract(epoch FROM max(created_at) - min(created_at)) * 1000 "
                f"FROM {ledger.schema}.ops_event WHERE key LIKE 'r0%' OR data->>'run_id' = 'r0'"
            ))).one()
        assert row[0] == 501
        _record("bridge_catch_up_500", {
            "events": int(row[0]), "subtransactions": max(count for count, _ in subxacts),
            "apply_insert_span_ms": round(float(row[1]), 3),
            "fenced_tx_seconds": [round(t, 4) for t in samples]})
        assert len(subxacts) >= 3
        assert set(subxacts) == {(0, False)}, "RC 경로는 subtransaction을 만들지 않아야 한다"
    finally:
        if event.contains(ledger.app.sync_engine, "commit", before_commit):
            event.remove(ledger.app.sync_engine, "commit", before_commit)
        await bridge.step_down()
        await bridge.leader_engine.dispose()


async def test_measure_rr_dedupe_fallback_subtransactions(ledger) -> None:
    async def rr_round(conflict: bool) -> tuple[int, bool, float]:
        tag = f"{conflict}-{time.monotonic_ns()}"
        async with ledger.app.connect() as rr:
            rr = await rr.execution_options(isolation_level="REPEATABLE READ")
            tx = await rr.begin()
            await rr.execute(text(f"SELECT 1 FROM {ledger.schema}.ops_event LIMIT 1"))
            if conflict:
                async with ledger.app.begin() as rc:
                    await emit_event(rc, ledger.schema, topic="t", key="c", kind="k", data={},
                                     dedupe_key=f"{tag}-250")
            for i in range(500):
                await emit_event(rr, ledger.schema, topic="t", key=str(i), kind="k", data={},
                                 dedupe_key=f"{tag}-{i}")
            t0 = time.perf_counter()
            await rr.execute(text(_APPLY_NOW))
            count, overflowed = (await rr.execute(text(_SUBXACTS))).one()
            await tx.commit()
            return count, overflowed, (time.perf_counter() - t0) * 1000

    clean = await rr_round(False)
    conflict = await rr_round(True)
    _record("rr_500_events", {
        name: {"subtransactions": count, "over_64": overflowed, "commit_ms": round(ms, 3)}
        for name, (count, overflowed, ms) in
        (("no_conflict", clean), ("one_conflict_fallback", conflict))})
    assert clean[:2] == (1, False)  # 시도 블록 하나
    assert conflict[1]  # fallback은 행마다 subxact라 64개를 넘는다 — 드문 경로여야 하는 이유


async def test_measure_tail_and_replay_query_cost(ledger) -> None:
    async with ledger.admin.begin() as conn:
        await conn.execute(text(f'SET LOCAL ROLE "{ledger.owner}"'))
        await conn.execute(text(
            f"INSERT INTO {ledger.schema}.ops_event (seq, topic, key, kind, data, created_at) "
            "SELECT g, (ARRAY['dagster.run','dagster.step','log.tail','action'])[1 + g % 4], "
            "'k' || g, 'k', jsonb_build_object('run_id', 'r' || (g % 100)), now() "
            "FROM generate_series(1, 100000) g"))
        await conn.execute(text(f"ANALYZE {ledger.schema}.ops_event"))
    plans = {}
    queries = {
        "tail_idle": (f"SELECT seq FROM {ledger.schema}.ops_event WHERE seq > 100000 "
                      "ORDER BY seq LIMIT 500"),
        "tail_batch": (f"SELECT seq, topic, key, kind, data FROM {ledger.schema}.ops_event "
                       "WHERE seq > 99500 ORDER BY seq LIMIT 500"),
        "replay_topic_1000": (f"SELECT seq FROM {ledger.schema}.ops_event WHERE seq > 96000 "
                              "AND topic = 'dagster.run' AND seq <= 100000 ORDER BY seq "
                              "LIMIT 1001"),
        "live_cursor": (f"SELECT GREATEST(COALESCE((SELECT max(seq) FROM {ledger.schema}."
                        f"ops_event), 0), (SELECT purged_through FROM {ledger.schema}."
                        "ops_event_watermark WHERE id = 1))"),
    }
    async with ledger.app.connect() as conn:
        for name, sql in queries.items():
            plan = (await conn.execute(text(
                f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"))).scalar()
            plan = plan if isinstance(plan, list) else json.loads(plan)
            top = plan[0]
            plans[name] = {"execution_ms": round(top["Execution Time"], 3),
                           "shared_hit": top["Plan"].get("Shared Hit Blocks"),
                           "shared_read": top["Plan"].get("Shared Read Blocks"),
                           "node": top["Plan"]["Node Type"]}
    _record("query_cost_100k_rows", {"rows": 100000, "at": datetime.now().isoformat(), **plans})
