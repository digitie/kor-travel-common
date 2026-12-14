# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""원장 통합 시험(실제 PostgreSQL) — 설계 §5.7·§13 P0 수용 기준."""

from __future__ import annotations

import asyncio
import random
import time

import pytest
from opspg import drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from kortravelcommon.ops.events import (
    LedgerConfig,
    emit_event,
    ledger_downgrade_sql,
    ledger_upgrade_sql,
    purge_ledger,
    read_live_cursor,
    read_live_position,
    read_watermark,
)

pytestmark = [pytest.mark.pg, pytest.mark.anyio]


async def _emit(conn, led, key: str, *, topic: str = "t.a", dedupe: str | None = None, **data):
    await emit_event(
        conn, led.schema, topic=topic, key=key, kind="k", data={"key": key, **data},
        dedupe_key=dedupe,
    )


async def _all(led) -> list[tuple[int, str, str | None]]:
    async with led.admin.connect() as conn:
        rows = await conn.execute(
            text(f"SELECT seq, key, dedupe_key FROM {led.schema}.ops_event ORDER BY seq")
        )
        return [(int(r[0]), r[1], r[2]) for r in rows]


async def _count(led, table: str) -> int:
    async with led.admin.connect() as conn:
        sql = text(f"SELECT count(*) FROM {led.schema}.{table}")
        return int((await conn.execute(sql)).scalar())


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        LedgerConfig(namespace_key=1, schema="Bad-Name")
    with pytest.raises(ValueError):
        LedgerConfig(namespace_key=2**31)
    with pytest.raises(ValueError):
        LedgerConfig(namespace_key=1, ledger_key=3, bridge_key=3)
    with pytest.raises(ValueError):
        LedgerConfig(namespace_key=1, runtime_roles=('x"; DROP',))
    with pytest.raises(ValueError):
        LedgerConfig(namespace_key=1, lock_timeout="30s; DROP")
    sql = "\n".join(ledger_upgrade_sql(LedgerConfig(namespace_key=7, runtime_roles=("app",))))
    assert "CACHE 1" in sql and "SECURITY DEFINER" in sql
    assert "SET search_path = pg_catalog, pg_temp" in sql
    assert "DEFERRABLE INITIALLY DEFERRED" in sql
    assert "pg_advisory_xact_lock(7, 1)" in sql
    assert ledger_downgrade_sql(LedgerConfig(namespace_key=7))[0].startswith("DROP TRIGGER")


async def test_commit_rollback_and_savepoint(ledger) -> None:
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "a")
        # transaction 안에서는 원장에 없다(commit 시점 반영).
        assert await _count(ledger, "ops_event") == 0
    async with ledger.app.connect() as conn:
        tx = await conn.begin()
        await _emit(conn, ledger, "rolled-back")
        await tx.rollback()
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "b")
        sp = await conn.begin_nested()
        await _emit(conn, ledger, "in-savepoint")
        await sp.rollback()
        await _emit(conn, ledger, "c")
    async with ledger.app.begin() as conn:
        # 첫 emit(= txmark 행)을 담은 savepoint를 되돌려도 뒤 emit이 반영된다.
        sp = await conn.begin_nested()
        await _emit(conn, ledger, "first-in-sp")
        await sp.rollback()
        await _emit(conn, ledger, "d")
    rows = await _all(ledger)
    assert [k for _, k, _ in rows] == ["a", "b", "c", "d"]
    assert [s for s, _, _ in rows] == sorted(s for s, _, _ in rows)
    assert await _count(ledger, "ops_event_pending") == 0
    assert await _count(ledger, "ops_event_txmark") == 0


async def test_live_cursor_and_watermark(ledger) -> None:
    async with ledger.app.connect() as conn:
        assert await read_live_cursor(conn, ledger.schema) == "0"
        purged, ledger_id = await read_watermark(conn, ledger.schema)
        assert purged == 0 and len(ledger_id) == 36
        assert await read_live_position(conn, ledger.schema) == ("0", ledger_id)
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "x")
    async with ledger.app.connect() as conn:
        cursor = await read_live_cursor(conn, ledger.schema)
        assert int(cursor) == (await _all(ledger))[-1][0]
        assert await read_live_position(conn, ledger.schema) == (cursor, ledger_id)


async def test_oversize_data_is_summarized_not_failed(ledger) -> None:
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "big", blob="x" * 70000)
    async with ledger.admin.connect() as conn:
        data = (await conn.execute(text(f"SELECT data FROM {ledger.schema}.ops_event"))).scalar()
    import json

    data = json.loads(data) if isinstance(data, str) else data
    assert data["truncated"] is True and data["bytes"] > 65536


async def test_emit_redacts_before_storage(ledger) -> None:
    async with ledger.app.begin() as conn:
        await emit_event(
            conn, ledger.schema, topic="t.a", key="r", kind="k",
            data={"token": "abc", "url": "https://h.test/?serviceKey=SECRET&x=1"},
        )
    async with ledger.admin.connect() as conn:
        sql = text(f"SELECT data::text FROM {ledger.schema}.ops_event")
        raw = (await conn.execute(sql)).scalar()
    assert "abc" not in raw and "SECRET" not in raw and "[REDACTED]" in raw


async def test_runtime_role_cannot_bypass(ledger) -> None:
    s = ledger.schema
    forbidden = [
        f"INSERT INTO {s}.ops_event (seq, topic, key, kind, data, created_at) "
        "VALUES (999, 't', 'k', 'k', '{}', now())",
        f"INSERT INTO {s}.ops_event_pending (txid, topic, key, kind, data) "
        "VALUES (1, 't', 'k', 'k', '{}')",
        f"INSERT INTO {s}.ops_event_txmark (txid) VALUES (1)",
        f"SELECT nextval('{s}.ops_event_seq')",
        f"UPDATE {s}.ops_event_watermark SET purged_through = 99",
        f"DELETE FROM {s}.ops_event",
    ]
    for stmt in forbidden:
        async with ledger.app.connect() as conn:
            with pytest.raises((ProgrammingError, DBAPIError)) as info:
                await conn.execute(text(stmt))
            assert "permission denied" in str(info.value)
    async with ledger.app.connect() as conn:  # 읽기는 된다(tailer·live_cursor)
        await conn.execute(text(f"SELECT count(*) FROM {s}.ops_event"))


async def test_concurrent_commits_never_skip_a_seq(ledger) -> None:
    """동시 commit 역전: seq > high_water reader가 commit된 행을 하나도 건너뛰지 않는다."""
    producers, per = 8, 40
    stop = asyncio.Event()
    seen: list[int] = []

    async def producer(i: int) -> None:
        rnd = random.Random(i)
        for n in range(per):
            async with ledger.app.connect() as conn:
                tx = await conn.begin()
                await _emit(conn, ledger, f"p{i}-{n}")
                await asyncio.sleep(rnd.random() * 0.01)  # 할당 순서 ≠ commit 순서를 만든다
                if rnd.random() < 0.1:
                    await tx.rollback()
                else:
                    await tx.commit()

    async def reader() -> None:
        hw = 0
        async with ledger.app.connect() as conn:
            while True:
                # 멈춤 신호는 조회 **전에** 읽는다(snapshot이 마지막 commit 앞이면 한 번 더).
                done = stop.is_set()
                rows = (
                    await conn.execute(
                        text(
                            f"SELECT seq FROM {ledger.schema}.ops_event WHERE seq > :hw "
                            "ORDER BY seq LIMIT 500"
                        ),
                        {"hw": hw},
                    )
                ).all()
                await conn.commit()
                for (seq,) in rows:
                    seen.append(int(seq))
                    hw = int(seq)
                if done and not rows:
                    return
                await asyncio.sleep(0.002)

    reader_task = asyncio.create_task(reader())
    await asyncio.gather(*(producer(i) for i in range(producers)))
    stop.set()
    await reader_task
    committed = [s for s, _, _ in await _all(ledger)]
    assert len(committed) > producers * per * 0.7
    missing = sorted(set(committed) - set(seen))
    assert seen == committed, f"tail reader가 commit된 seq를 건너뛰었다: {missing[:10]}"
    async with ledger.admin.connect() as conn:
        ts = [
            r[0]
            for r in await conn.execute(
                text(f"SELECT created_at FROM {ledger.schema}.ops_event ORDER BY seq")
            )
        ]
    assert ts == sorted(ts), "created_at(clock_timestamp)이 seq 순서와 다르다"


async def test_long_transaction_does_not_block_others(ledger) -> None:
    """긴 transaction이 emit한 채 열려 있어도 다른 생산자의 commit·전달은 막히지 않는다."""
    long_conn = await ledger.app.connect()
    long_tx = await long_conn.begin()
    await _emit(long_conn, ledger, "long")
    latencies = []
    for i in range(5):
        t0 = time.perf_counter()
        async with ledger.app.begin() as conn:
            await _emit(conn, ledger, f"short-{i}")
        latencies.append(time.perf_counter() - t0)
    assert max(latencies) < 1.0
    assert [k for _, k, _ in await _all(ledger)] == [f"short-{i}" for i in range(5)]
    await long_tx.commit()
    await long_conn.close()
    assert [k for _, k, _ in await _all(ledger)][-1] == "long"


async def test_repeatable_read_producer_commits(ledger) -> None:
    """RR 생산자가 다른 생산자의 commit 뒤에도 40001 없이 commit한다(counter 방식의 실패 회피)."""
    async with ledger.app.connect() as rr:
        rr = await rr.execution_options(isolation_level="REPEATABLE READ")
        async with rr.begin():
            await rr.execute(text(f"SELECT count(*) FROM {ledger.schema}.ops_event"))  # snapshot
            await _emit(rr, ledger, "rr-1")
            async with ledger.app.begin() as other:
                await _emit(other, ledger, "rc-commits-first")
            await _emit(rr, ledger, "rr-2")
    assert [k for _, k, _ in await _all(ledger)] == ["rc-commits-first", "rr-1", "rr-2"]


async def test_dedupe_read_committed(ledger) -> None:
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "a", dedupe="d1")
        await _emit(conn, ledger, "a-dup-same-tx", dedupe="d1")
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "a-dup-next-tx", dedupe="d1")
        await _emit(conn, ledger, "b", dedupe="d2")
    assert [(k, d) for _, k, d in await _all(ledger)] == [("a", "d1"), ("b", "d2")]


@pytest.mark.parametrize("isolation", ["REPEATABLE READ", "SERIALIZABLE"])
async def test_dedupe_rr_producer_same_key(ledger, isolation) -> None:
    """RR 생산자 + 같은 dedupe_key: 내 snapshot 뒤에 commit된 충돌은 23505 fallback으로 건너뛴다."""
    async with ledger.app.connect() as rr:
        rr = await rr.execution_options(isolation_level=isolation)
        tx = await rr.begin()
        await rr.execute(text(f"SELECT count(*) FROM {ledger.schema}.ops_event"))  # snapshot
        async with ledger.app.begin() as rc:
            await _emit(rc, ledger, "rc", dedupe="same")
        await _emit(rr, ledger, "rr-dup", dedupe="same")
        await _emit(rr, ledger, "rr-new", dedupe="new")
        await _emit(rr, ledger, "rr-plain")
        try:
            await tx.commit()
        except DBAPIError as exc:  # SERIALIZABLE는 SSI 40001을 받아들인다(설계 §5.7)
            assert isolation == "SERIALIZABLE" and "40001" in str(exc.orig.sqlstate if hasattr(exc.orig, "sqlstate") else exc)  # noqa: E501
            return
    assert [(k, d) for _, k, d in await _all(ledger)] == [
        ("rc", "same"),
        ("rr-new", "new"),
        ("rr-plain", None),
    ]
    assert await _count(ledger, "ops_event_pending") == 0


async def test_purge_is_seq_based_and_watermark_first(ledger) -> None:
    for i in range(30):
        async with ledger.app.begin() as conn:
            await _emit(conn, ledger, f"e{i}")
    rows = await _all(ledger)
    cutoff_seq = rows[19][0]
    async with ledger.admin.begin() as conn:  # 앞 20개를 25시간 전으로
        await conn.execute(
            text(
                f"UPDATE {ledger.schema}.ops_event SET created_at = now() - interval '25 hours' "
                "WHERE seq <= :s"
            ),
            {"s": cutoff_seq},
        )
    # 재전송 RR transaction이 삭제 전에 snapshot을 잡았으면 전체를 본다(조용한 누락 없음).
    async with ledger.app.connect() as replay:
        replay = await replay.execution_options(isolation_level="REPEATABLE READ")
        async with replay.begin():
            purged_before, _ = await read_watermark(replay, ledger.schema)
            purged, deleted = await purge_ledger(ledger.app, ledger.schema, batch=7)
            visible = (
                await replay.execute(
                    text(f"SELECT count(*) FROM {ledger.schema}.ops_event WHERE seq > 0")
                )
            ).scalar()
    assert purged_before == 0 and visible == 30
    assert purged == cutoff_seq and deleted == 20
    async with ledger.app.connect() as conn:
        purged_now, _ = await read_watermark(conn, ledger.schema)
        assert purged_now == cutoff_seq
        assert int(await read_live_cursor(conn, ledger.schema)) == rows[-1][0]
    assert [k for _, k, _ in await _all(ledger)] == [f"e{i}" for i in range(20, 30)]
    # watermark는 단조: 보존을 늘려도 내려가지 않는다.
    purged2, deleted2 = await purge_ledger(
        ledger.app, ledger.schema, keep=__import__("datetime").timedelta(days=30)
    )
    assert purged2 == cutoff_seq and deleted2 == 0


async def test_empty_ledger_cursor_after_full_purge(ledger) -> None:
    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "only")
    async with ledger.admin.begin() as conn:
        await conn.execute(
            text(f"UPDATE {ledger.schema}.ops_event SET created_at = now() - interval '2 days'")
        )
    purged, _ = await purge_ledger(ledger.app, ledger.schema)
    async with ledger.app.connect() as conn:
        # 원장이 비어도 cursor는 purged_through — reset 무한 반복이 없다.
        assert await read_live_cursor(conn, ledger.schema) == str(purged)
        _, ledger_id = await read_watermark(conn, ledger.schema)
        assert await read_live_position(conn, ledger.schema) == (str(purged), ledger_id)


# 458형 once-deferred trigger와의 교착(설계 §5.7 "원장 잠금은 마지막 잠금") -----------------
async def _install_458(led) -> None:
    """Map 458형: statement trigger는 표식만, once-deferred trigger가 topic 행을 잠근다."""
    s = led.schema
    stmts = [
        f"CREATE TABLE {s}.topic_rev (topic text PRIMARY KEY, rev bigint NOT NULL)",
        f"INSERT INTO {s}.topic_rev VALUES ('jobs', 0)",
        f"CREATE TABLE {s}.domain (id bigserial PRIMARY KEY, sleep_s float8 NOT NULL DEFAULT 0)",
        f"CREATE TABLE {s}.topic_pending (txid bigint PRIMARY KEY, sleep_s float8 NOT NULL)",
        f"""CREATE FUNCTION {s}.mark_pending() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO {s}.topic_pending
  SELECT pg_current_xact_id()::text::bigint, max(sleep_s) FROM new_rows
  ON CONFLICT (txid) DO NOTHING;
  RETURN NULL;
END $$""",
        f"""CREATE TRIGGER domain_mark AFTER INSERT ON {s}.domain
  REFERENCING NEW TABLE AS new_rows FOR EACH STATEMENT EXECUTE FUNCTION {s}.mark_pending()""",
        f"""CREATE FUNCTION {s}.apply_topic() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  UPDATE {s}.topic_rev SET rev = rev + 1 WHERE topic = 'jobs';
  PERFORM pg_sleep(NEW.sleep_s);
  DELETE FROM {s}.topic_pending WHERE txid = NEW.txid;
  RETURN NULL;
END $$""",
        f"""CREATE CONSTRAINT TRIGGER trg_topic_pending_apply AFTER INSERT ON {s}.topic_pending
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION {s}.apply_topic()""",
        f'GRANT USAGE ON SCHEMA {s} TO "{led.runtime}"',
        f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {s} TO "{led.runtime}"',
        f'GRANT USAGE ON ALL SEQUENCES IN SCHEMA {s} TO "{led.runtime}"',
    ]
    async with led.admin.begin() as conn:
        await conn.execute(text(f'SET LOCAL ROLE "{led.owner}"'))
        for stmt in stmts:
            await conn.execute(text(stmt))


async def _crossed_commits(led, *, immediate: bool = False) -> list[BaseException | None]:
    """B: domain(→topic 잠금, 1초 유지) 먼저 commit 시작, A: emit을 먼저 queue한 뒤 domain."""

    async def tx_b() -> None:
        async with led.app.begin() as conn:
            await conn.execute(text(f"INSERT INTO {led.schema}.domain (sleep_s) VALUES (1.0)"))
            if immediate:
                # Map ADR-065 receipt 경로: topic 행을 transaction 중간에 먼저 잡는다.
                await conn.execute(
                    text(f"SET CONSTRAINTS {led.schema}.trg_topic_pending_apply IMMEDIATE")
                )
            await _emit(conn, led, "b")

    async def tx_a() -> None:
        await asyncio.sleep(0.3)
        async with led.app.begin() as conn:
            await _emit(conn, led, "a")  # 원장 표식이 458 표식보다 먼저 deferred 줄에 선다
            await conn.execute(text(f"INSERT INTO {led.schema}.domain (sleep_s) VALUES (0)"))

    return list(await asyncio.gather(tx_b(), tx_a(), return_exceptions=True))


def _is_deadlock(exc: BaseException | None) -> bool:
    return exc is not None and "deadlock detected" in str(exc)


async def test_once_deferred_lock_negative_control_deadlocks(admin_engine) -> None:
    """원장 trigger가 미루지 않으면(once-deferred와 같은 깊이) 엇갈린 잠금 순서로 40P01이 난다."""
    led = await make_ledger(
        admin_engine,
        patch=lambda s: s.replace("IF NEW.requeue_count < 2 THEN", "IF NEW.requeue_count < 0 THEN"),
    )
    try:
        await _install_458(led)
        results = await _crossed_commits(led)
        assert any(_is_deadlock(r) for r in results), results
    finally:
        await drop_ledger(led)


@pytest.mark.parametrize("immediate", [False, True])
async def test_twice_deferred_ledger_lock_is_last_no_deadlock(admin_engine, immediate) -> None:
    led = await make_ledger(admin_engine)
    try:
        await _install_458(led)
        results = await _crossed_commits(led, immediate=immediate)
        assert results == [None, None], results
        assert sorted(k for _, k, _ in await _all(led)) == ["a", "b"]
        async with led.admin.connect() as conn:
            rev = (
                await conn.execute(text(f"SELECT rev FROM {led.schema}.topic_rev"))
            ).scalar()
        assert rev == 2
    finally:
        await drop_ledger(led)


async def test_purge_keep_is_clamped_to_one_hour(ledger) -> None:
    """리뷰 A-9: runtime 역할이 0·음수 보존으로 원장 전체를 지우지 못한다."""
    import datetime as dt

    async with ledger.app.begin() as conn:
        await _emit(conn, ledger, "fresh")
    purged, deleted = await purge_ledger(ledger.app, ledger.schema, keep=dt.timedelta(0))
    assert (purged, deleted) == (0, 0)
    async with ledger.app.begin() as conn:
        n = (await conn.execute(text(
            f"SELECT {ledger.schema}.ops_event_advance_watermark(interval '-100 years')"))).scalar()
    assert n == 0 and [k for _, k, _ in await _all(ledger)] == ["fresh"]
