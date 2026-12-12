# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""P0 실측(설계 §5.7·§13): 원장 잠금 보유·대기, WAL fsync, 브리지 catch-up 500 이벤트의
subtransaction 수, RR fallback 비용, tail·재전송 조회 비용.

수치는 실행한 장비의 값이다(n150급 실측이 아니다). `KT_OPS_MEASURE_OUT`에 경로를 주면 JSON으로
남기고, 항상 `OPS-MEASURE` 줄로 출력한다(`pytest -s`). 판정 단언은 정확성(빈틈·중복·xid 수)만
하고 시간 상한은 단언하지 않는다(장비 의존 — 실측 기록이 수용 기준이다).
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
from sqlalchemy import text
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


async def _xid_next(admin) -> int:
    async with admin.connect() as conn:  # xid를 할당하지 않는 조회
        return int((await conn.execute(text(
            "SELECT pg_snapshot_xmax(pg_current_snapshot())::text::bigint"))).scalar())


async def _wal_io(admin) -> dict[str, float] | None:
    async with admin.connect() as conn:
        try:  # PG 16+: pg_stat_io의 WAL 행(18은 object='wal')
            row = (await conn.execute(text(
                "SELECT sum(fsyncs)::float8, sum(fsync_time)::float8 FROM pg_stat_io "
                "WHERE object = 'wal'"))).one()
            if row[0] is not None:
                return {"fsyncs": row[0], "fsync_time_ms": row[1] or 0.0}
        except Exception:
            await conn.rollback()
        try:  # PG 14~17: pg_stat_wal
            row = (await conn.execute(text(
                "SELECT wal_sync::float8, wal_sync_time::float8 FROM pg_stat_wal"))).one()
            return {"fsyncs": row[0], "fsync_time_ms": row[1] or 0.0}
        except Exception:
            return None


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
            result["wal_fsync"] = "NOT_RUN(pg_stat_io/pg_stat_wal에 fsync 증가 없음)"
        _record(f"ledger_commit_{producers}x{per}", result)


def _bridge(led, fake) -> DagsterBridge:
    from opspg import DSN
    from sqlalchemy import event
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
    """xid 수는 클러스터 전역 카운터라 다른 활동이 끼면 커질 뿐 작아지지 않는다 → 3회 최솟값."""
    fake = FakeDagster()
    bridge = _bridge(ledger, fake)
    samples = []
    try:
        assert await bridge.ensure_leader()
        for n in range(3):
            fake.add_run(f"r{n}", location="loc", job="j", status="SUCCESS", t=time.time())
            for i in range(250):
                fake.add_event(f"r{n}", "STEP_START", f"s{i}", 1_000 + i)
                fake.add_event(f"r{n}", "STEP_SUCCESS", f"s{i}", 2_000 + i)
            x0 = await _xid_next(ledger.admin)
            stats = await bridge.poll_once()
            x1 = await _xid_next(ledger.admin)
            assert stats is not None and stats.step_events == 500
            samples.append((x1 - x0, stats.commit_seconds))
        async with ledger.admin.connect() as conn:
            row = (await conn.execute(text(
                f"SELECT count(*), extract(epoch FROM max(created_at) - min(created_at)) * 1000 "
                f"FROM {ledger.schema}.ops_event WHERE key LIKE 'r0%' OR data->>'run_id' = 'r0'"
            ))).one()
        assert row[0] == 501
        xids = min(x for x, _ in samples)
        _record("bridge_catch_up_500", {
            "events": int(row[0]), "assigned_xids_min_of_3": xids, "subtransactions": xids - 1,
            "apply_insert_span_ms": round(float(row[1]), 3),
            "fenced_tx_seconds": [round(t, 4) for _, t in samples]})
        assert xids == 1, "RC 경로는 subtransaction을 만들지 않아야 한다"
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()


async def test_measure_rr_dedupe_fallback_subtransactions(ledger) -> None:
    async def rr_round(conflict: bool) -> tuple[int, float]:
        tag = f"{conflict}-{time.monotonic_ns()}"
        x0 = await _xid_next(ledger.admin)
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
            await tx.commit()
            elapsed = (time.perf_counter() - t0) * 1000
        x1 = await _xid_next(ledger.admin)
        return x1 - x0 - (1 if conflict else 0), elapsed

    clean = [await rr_round(False) for _ in range(3)]
    conflict = [await rr_round(True) for _ in range(3)]
    clean_xids, clean_ms = min(clean)
    conflict_xids, conflict_ms = min(conflict)
    _record("rr_500_events", {
        "no_conflict": {"assigned_xids_min_of_3": clean_xids, "subtransactions": clean_xids - 1,
                        "commit_ms": round(clean_ms, 3)},
        "one_conflict_fallback": {"assigned_xids_min_of_3": conflict_xids,
                                  "subtransactions": conflict_xids - 1,
                                  "commit_ms": round(conflict_ms, 3)}})
    assert clean_xids <= 2  # 최상위 + 시도 블록 하나
    assert conflict_xids > 64  # fallback은 행마다 subxact — 드문 경로여야 하는 이유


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
