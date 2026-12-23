# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""P0b 통합 시험(PostgreSQL 18): 동작 멱등 저장소·로그 handler·요청/호출 로그 writer."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI, Request
from opspg import drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from kortravelcommon.callers import Caller
from kortravelcommon.ops.action_store import ActionStore
from kortravelcommon.ops.calllog import QueueCallSink, bind_call_context, build_call_record
from kortravelcommon.ops.log_handler import OpsLogHandler, ops_log_writer
from kortravelcommon.ops.request_id import RequestIdMiddleware, actor_var
from kortravelcommon.ops.request_log import (
    RequestLogMiddleware,
    request_log_caller_downgrade_sql,
    request_log_caller_sql,
    request_log_writer,
)
from kortravelcommon.ops.store import call_log_writer, store_downgrade_sql
from kortravelcommon.web.callers import note_caller

pytestmark = [pytest.mark.pg, pytest.mark.anyio]

AID = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"
FKEY = b"f" * 32
AID2 = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a78"
BODY = {"action": "run.reexecute", "target": {"kind": "run", "id": "r1"},
        "reason": "상위 API 복구 token=abc123", "confirm_text": None, "params": {},
        "dry_run": False}


@pytest.fixture
async def led(admin_engine):
    ledger = await make_ledger(admin_engine, store=True, maintenance=False)
    try:
        yield ledger
    finally:
        await drop_ledger(ledger)


async def _rows(led, sql: str) -> list:
    async with led.admin.connect() as conn:
        return list((await conn.execute(text(sql.format(s=led.schema)))).all())


async def _action_events(led) -> list[dict]:
    rows = await _rows(led, "SELECT data FROM {s}.ops_event WHERE topic = 'action' ORDER BY seq")
    return [json.loads(r[0]) if isinstance(r[0], str) else r[0] for r in rows]


@asynccontextmanager
async def _reject_ledger_event(led, key: str):
    """임시 스키마의 최종 원장 INSERT만 거부해 커밋 시점의 지연 트리거를 실패시킨다."""
    async with led.admin.begin() as conn:
        literal = await conn.scalar(text("SELECT quote_literal(CAST(:key AS text))"), {"key": key})
        await conn.execute(text(
            f"ALTER TABLE {led.schema}.ops_event ADD CONSTRAINT reject_ledger_event "
            f"CHECK (key <> {literal})"
        ))
    with pytest.raises(DBAPIError, match="reject_ledger_event") as error:
        yield
    assert error.value.orig.sqlstate == "23514"
    async with led.admin.begin() as conn:
        await conn.execute(text(
            f"ALTER TABLE {led.schema}.ops_event DROP CONSTRAINT reject_ledger_event"
        ))
    for table in ("ops_event", "ops_event_pending", "ops_event_txmark"):
        assert not await _rows(led, "SELECT 1 FROM {s}." + table)


async def test_action_store_new_complete_replay_and_event(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    begin = await store.begin(actor="admin", action_id=AID, body=BODY, tier=1, request_id="req-1")
    assert begin.kind == "new"
    record = await store.complete(actor="admin", action_id=AID, token=begin.token,
                                  result="accepted", http_status=202, effect={"run_id": "r2"})
    assert record is not None and record.result == "accepted" and record.effect == {"run_id": "r2"}
    again = await store.begin(actor="admin", action_id=AID, body=BODY, tier=1)
    assert again.kind == "replay" and again.record.http_status == 202  # 같은 HTTP 상태로 재생
    assert again.record.reason is not None and "abc123" not in again.record.reason  # 저장 전 가림
    events = await _action_events(led)
    assert [(e["action_id"], e["result"], e["target"]["id"]) for e in events] == [
        (AID, "accepted", "r1")]
    # 다른 actor의 키는 보이지 않는다(404), 같은 키라도 actor별로 따로다
    assert await store.get("other", AID) is None
    assert (await store.begin(actor="other", action_id=AID, body=BODY, tier=1)).kind == "new"
    # 같은 키·다른 본문 → 409 KEY_MISMATCH
    changed = {**BODY, "target": {"kind": "run", "id": "r9"}}
    assert (await store.begin(actor="admin", action_id=AID, body=changed, tier=1)).kind == (
        "mismatch")


async def test_action_completion_rolls_back_when_ledger_write_fails(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    attempt = await store.begin(actor="admin", action_id=AID, body=BODY, tier=1)
    before = await _rows(led, "SELECT * FROM {s}.ops_action")
    assert len(before) == 1 and attempt.kind == "new"

    async def complete():
        return await store.complete(
            actor="admin", action_id=AID, token=attempt.token, result="accepted",
            http_status=202, effect={"run_id": "r2"},
        )

    async with _reject_ledger_event(led, f"admin:{AID}"):
        await complete()
    # 완료 전이 전체가 취소되어 최초 lease와 시도 토큰으로 다시 확정할 수 있다.
    assert await _rows(led, "SELECT * FROM {s}.ops_action") == before
    assert (await complete()).result == "accepted"
    assert [event["action_id"] for event in await _action_events(led)] == [AID]


async def test_filtered_get_does_not_lock_or_expire_a_denied_action(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    await store.begin(actor="a", action_id=AID2, body={**BODY, "action": "unknown"}, tier=1)
    await asyncio.sleep(1.1)
    allowed = frozenset({"run.reexecute", "unknown"})
    denied = frozenset({"sensor.start"})
    # 다른 트랜잭션이 행을 잡고 있어도 권한 없는 조회는 잠금을 기다리지 않는다.
    async with led.admin.begin() as conn:
        await conn.execute(text(f"SELECT * FROM {led.schema}.ops_action FOR UPDATE"))
        async with asyncio.timeout(2):
            assert await store.get("a", AID, allowed_actions=frozenset()) is None
            assert await store.get("a", AID, allowed_actions=denied) is None
            assert await store.get("b", AID, allowed_actions=allowed) is None
            assert await store.get("a", AID2, allowed_actions=allowed) is None
    assert await _rows(led, "SELECT state, result FROM {s}.ops_action") == [
        ("in_progress", None), ("in_progress", None),
    ]
    assert not await _action_events(led)

    first, second = await asyncio.gather(*(
        store.get("a", AID, allowed_actions=allowed) for _ in range(2)
    ))
    assert first == second and first.result == "unknown"
    assert await store.get("a", AID, allowed_actions=denied) is None
    assert [event["result"] for event in await _action_events(led)] == ["unknown"]
    # 필터를 생략한 기존 소비자의 자체 동작은 계속 읽을 수 있다.
    assert (await store.get("a", AID2)).action == "unknown"


async def test_action_store_concurrent_same_key_one_wins(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    results = await asyncio.gather(*(
        store.begin(actor="admin", action_id=AID, body=BODY, tier=1) for _ in range(6)))
    kinds = sorted(r.kind for r in results)
    assert kinds == ["in_progress"] * 5 + ["new"]


async def test_action_store_lease_expiry_unknown_and_recover(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    first = await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    assert first.kind == "new"
    await asyncio.sleep(1.3)  # 처리 프로세스가 멈췄다
    begin = await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    assert begin.kind == "replay" and begin.record.result == "unknown"
    assert begin.record.http_status == 202
    recover = await store.reopen_for_recover("a", AID)
    assert recover is not None and await store.reopen_for_recover("a", AID) is None
    # 리뷰 A-1(fencing): recover 뒤 늦게 끝난 옛 시도는 덮어쓰지 못한다
    with pytest.raises(LookupError):
        await store.complete(actor="a", action_id=AID, token=first.token, result="accepted",
                             http_status=200, effect={"run_id": "from-A"})
    done = await store.complete(actor="a", action_id=AID, token=recover, result="accepted",
                                http_status=202, effect={"run_id": "from-R"})
    assert done is not None and done.effect == {"run_id": "from-R"} and done.attempt == 2
    assert [e["result"] for e in await _action_events(led)] == ["unknown", "accepted"]
    # get도 lease 만료 in_progress를 unknown으로 확정한다
    assert (await store.begin(actor="a", action_id=AID2, body=BODY, tier=1)).kind == "new"
    await asyncio.sleep(1.3)
    got = await store.get("a", AID2)
    assert got is not None and got.result == "unknown"


async def test_action_store_late_result_of_same_attempt_and_renew(led) -> None:
    """리뷰 A-3: renew로 lease 연장, 만료로 unknown이 된 같은 시도는 실제 결과로 확정."""
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    b = await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    await asyncio.sleep(0.6)
    assert await store.renew(actor="a", action_id=AID, token=b.token)
    await asyncio.sleep(0.6)
    assert (await store.begin(actor="a", action_id=AID, body=BODY, tier=1)).kind == "in_progress"
    await asyncio.sleep(1.2)
    assert (await store.get("a", AID)).result == "unknown"
    assert not await store.renew(actor="a", action_id=AID, token=b.token)
    late = await store.complete(actor="a", action_id=AID, token=b.token, result="accepted",
                                http_status=200, effect={"run_id": "r7"})
    assert late is not None and late.result == "accepted"
    with pytest.raises(ValueError):  # 결과와 HTTP 상태가 맞아야 한다
        await store.complete(actor="a", action_id=AID, token=b.token, result="unknown",
                             http_status=200)


async def test_action_store_rejected_after_recover_keeps_audit(led) -> None:
    """리뷰 A-2: recover 시도의 rejected는 행을 지우지 않고 unknown으로 되돌린다."""
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    await asyncio.sleep(1.3)
    await store.get("a", AID)
    token = await store.reopen_for_recover("a", AID)
    assert await store.complete(actor="a", action_id=AID, token=token, result="rejected",
                                http_status=403) is None
    kept = await store.get("a", AID)
    assert kept is not None and kept.result == "unknown" and kept.attempt == 2
    changed = {**BODY, "target": {"kind": "run", "id": "other"}}
    assert (await store.begin(actor="a", action_id=AID, body=changed, tier=1)).kind == "mismatch"


async def test_action_store_rejected_is_not_stored(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    b = await store.begin(actor="a", action_id=AID, body=BODY, tier=2)
    assert b.kind == "new"
    assert await store.complete(actor="a", action_id=AID, token=b.token, result="rejected",
                                http_status=422) is None
    fixed = {**BODY, "reason": "고친 사유입니다"}
    b2 = await store.begin(actor="a", action_id=AID, body=fixed, tier=2)
    assert b2.kind == "new"
    assert await _action_events(led) == []
    with pytest.raises(ValueError):
        await store.complete(actor="a", action_id=AID, token=b2.token, result="weird",
                             http_status=200)


async def test_action_store_privileges_protect_audit_columns(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    async with led.app.connect() as conn:
        with pytest.raises((ProgrammingError, DBAPIError)) as info:
            await conn.execute(text(f"UPDATE {led.schema}.ops_action SET actor = 'x'"))
        assert "permission denied" in str(info.value)


async def test_ops_log_handler_writes_rows_and_log_tail_in_one_tx(led) -> None:
    handler = OpsLogHandler()
    handler.start(ops_log_writer(led.app, led.cfg), flush_seconds=0.05)
    logger = logging.getLogger("kortravelmap.providers.kma")
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    try:
        token = actor_var.set("u-1")
        with bind_call_context(request_id="req-9", run_id="run-9"):
            logger.info("버려진다(WARNING 미만)")
            logger.warning("호출 실패 https://h.test/?serviceKey=SECRET",
                           extra={"event": "provider.fetch_failed", "ops_detail": {"token": "t"}})
            try:
                raise RuntimeError("boom password=hunter2")
            except RuntimeError:
                logger.exception("예외")
        actor_var.reset(token)
        own = logging.getLogger("kortravelcommon.ops.live")
        own.addHandler(handler)
        own.error("자기 로그는 받지 않는다")
        own.removeHandler(handler)
        await asyncio.sleep(0.3)
    finally:
        logger.removeHandler(handler)
        await handler.stop()
    rows = await _rows(led, "SELECT l.level, l.event, l.message, l.request_id, l.run_id, "
                            "l.actor, l.detail::text FROM {s}.ops_log l JOIN {s}.ops_event e "
                            "ON e.key = l.log_id ORDER BY e.seq")
    assert [(r[0], r[1]) for r in rows] == [("WARNING", "provider.fetch_failed"), ("ERROR", None)]
    assert "SECRET" not in rows[0][2] and "hunter2" not in rows[1][2]
    assert "RuntimeError" in rows[1][2]
    assert rows[0][3:6] == ("req-9", "run-9", "u-1") and "[REDACTED]" in rows[0][6]
    tail = await _rows(led, "SELECT key, data->>'level' FROM {s}.ops_event "
                            "WHERE topic = 'log.tail' ORDER BY seq")
    ids = await _rows(led, "SELECT log_id FROM {s}.ops_log")
    assert sorted(t[0] for t in tail) == sorted(i[0] for i in ids)
    assert [t[1] for t in tail] == ["WARNING", "ERROR"]
    assert handler.dropped == 0


async def test_log_batch_rolls_back_when_second_tail_event_fails(led) -> None:
    handler = OpsLogHandler()
    batch = [
        handler.build_record(logging.LogRecord("test", level, __file__, 1, "시험", (), None))
        for level in (logging.WARNING, logging.ERROR)
    ]
    write = ops_log_writer(led.app, led.cfg)
    async with _reject_ledger_event(led, batch[1]["log_id"]):
        await write(batch)
    assert not await _rows(led, "SELECT 1 FROM {s}.ops_log")

    await write(batch)
    ids = [row["log_id"] for row in batch]
    tail = await _rows(led, "SELECT key FROM {s}.ops_event WHERE topic = 'log.tail' ORDER BY seq")
    assert [row[0] for row in tail] == ids
    logs = await _rows(led, "SELECT log_id FROM {s}.ops_log ORDER BY log_id")
    assert [row[0] for row in logs] == sorted(ids)


async def test_request_middleware_sampling_reaches_postgres(led) -> None:
    app = FastAPI()
    route = "/v1/ops/runs/{run_id}"

    @app.get(route)
    async def run(run_id: str):
        return {"id": run_id}

    @app.post("/v1/ops/actions")
    async def action():
        return {"ok": True}

    # 같은 GET의 표본 포함·제외와, 높은 난수에도 항상 남는 쓰기·오류를 구분한다.
    rolls = iter((0.05, 0.10, 0.99, 0.99))
    sink = QueueCallSink(request_log_writer(led.app, led.cfg))
    app.add_middleware(
        RequestLogMiddleware, sink=sink, client_key=FKEY, sample_rate=0.1,
        slow_ms=60_000, roll=rolls.__next__,
    )
    app.add_middleware(RequestIdMiddleware)
    peer = "192.0.2.7"
    transport = httpx.ASGITransport(app=app, client=(peer, 40000))
    sink.start()
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            included = await client.get("/v1/ops/runs/private-run?token=private")
            excluded = await client.get("/v1/ops/runs/other")
            write = await client.post("/v1/ops/actions")
            error = await client.get("/missing/private")
    finally:
        await sink.stop()

    assert [r.status_code for r in (included, excluded, write, error)] == [200, 200, 200, 404]
    assert sink.written == 3 and sink.dropped == 0
    rows = await _rows(
        led, "SELECT request_id, method, route, status, client FROM {s}.ops_request_log",
    )
    assert excluded.headers["x-request-id"] not in {row[0] for row in rows}
    mac = hmac.new(FKEY, peer.encode(), hashlib.sha256).hexdigest()[:32]
    assert {tuple(row) for row in rows} == {
        (included.headers["x-request-id"], "GET", route, 200, mac),
        (write.headers["x-request-id"], "POST", "/v1/ops/actions", 200, mac),
        (error.headers["x-request-id"], "GET", "<unmatched>", 404, mac),
    }


async def test_request_log_records_who_called_only_after_the_columns_exist(led) -> None:
    callers = {
        "server": Caller("server", "exports", frozenset({"ops:read"}), "service:pinvi", "next"),
        "external": Caller("external", "7", frozenset({"public:read"}), "external:7"),
    }

    async def send(kinds, **options) -> None:
        app = FastAPI()

        @app.get("/v1/{kind}")
        async def read(kind: str, request: Request):
            if kind in callers:
                note_caller(request, callers[kind])
            return {}

        sink = QueueCallSink(request_log_writer(led.app, led.cfg, **options))
        app.add_middleware(RequestLogMiddleware, sink=sink, client_key=FKEY, sample_rate=1,
                           slow_ms=60_000, **options)
        app.add_middleware(RequestIdMiddleware)
        transport = httpx.ASGITransport(app=app)
        sink.start()
        try:
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                for kind in kinds:
                    assert (await client.get(f"/v1/{kind}")).status_code == 200
        finally:
            await sink.stop()
        assert (sink.written, sink.dropped) == (len(kinds), 0)

    async def apply(statements) -> None:
        async with led.admin.begin() as conn:
            for statement in statements:
                await conn.execute(text(statement))

    await apply(request_log_caller_sql(led.cfg))
    await apply(request_log_caller_sql(led.cfg))  # 다시 돌려도 된다
    await send(("server", "external", "nobody"), callers=True)
    rows = await _rows(
        led, "SELECT actor, caller_kind, caller_scopes FROM {s}.ops_request_log",
    )
    assert {(actor, kind, tuple(scopes or ())) for actor, kind, scopes in rows} == {
        ("service:pinvi", "server", ("ops:read",)),
        ("external:7", "external", ("public:read",)),
        (None, None, ()),
    }
    # 옛 이미지의 쓰기도 새 열이 있는 표에 그대로 된다. 되돌린 뒤에도 된다.
    await send(("server",))
    await apply(request_log_caller_downgrade_sql(led.cfg))
    await send(("server",))


async def test_request_and_call_log_writers_and_privileges(led) -> None:
    sink = QueueCallSink(call_log_writer(led.app, led.cfg), flush_seconds=0.05)
    rsink = QueueCallSink(request_log_writer(led.app, led.cfg), flush_seconds=0.05)
    sink.start()
    rsink.start()
    sink.submit(build_call_record(target="data-go-kr", method="get", status=429,
                                  url="https://u:pw@h.test/x?serviceKey=K", started=0, ended=0.5))
    rsink.submit({"request_log_id": "r_1", "request_id": "req-1",
                  "at": "2026-12-12T10:00:00.000+09:00", "method": "GET",
                  "route": "/v1/ops/runs/{run_id}", "status": 200, "duration_ms": 12,
                  "actor": None, "client": "abc", "bytes_out": 10, "error_code": None})
    await asyncio.sleep(0.3)
    await sink.stop()
    await rsink.stop()
    assert sink.written == 1 and rsink.written == 1
    call = await _rows(led, "SELECT target, status, url FROM {s}.ops_call_log")
    assert call[0][:2] == ("data-go-kr", 429) and "pw" not in call[0][2]
    assert "serviceKey=[REDACTED]" in call[0][2]  # 리뷰 B-17
    assert (await _rows(led, "SELECT route FROM {s}.ops_request_log"))[0][0] == (
        "/v1/ops/runs/{run_id}")
    # runtime 역할은 로그를 지우지 못한다(보존 삭제는 maintenance 역할)
    for table in ("ops_log", "ops_request_log", "ops_call_log"):
        async with led.app.connect() as conn:
            with pytest.raises((ProgrammingError, DBAPIError)) as info:
                await conn.execute(text(f"DELETE FROM {led.schema}.{table}"))
            assert "permission denied" in str(info.value)
    assert store_downgrade_sql(led.cfg)[0].startswith("DROP TABLE IF EXISTS")


async def test_action_store_redacts_effect_params_and_guards_audit(led) -> None:
    """리뷰 B-2·B-3·B-4·B-12·B-15: effect·params 가림, 감사 행 보호, 이벤트 키, recover 기록."""
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    body = {**BODY, "params": {"hours": 24, "api_key": "zzz"}}
    b = await store.begin(actor="a", action_id=AID, body=body, tier=2)
    rec = await store.complete(actor="a", action_id=AID, token=b.token, result="blocked",
                               http_status=409, reason_code="COOLDOWN",
                               effect={"detail": "https://h.test/?token=SECRET"})
    assert "SECRET" not in json.dumps(rec.effect) and rec.params == {"hours": 24,
                                                                      "api_key": "[REDACTED]"}
    with pytest.raises(ValueError):
        await store.complete(actor="a", action_id=AID, token=b.token, result="blocked",
                             http_status=409, reason_code="raw message")
    keys = await _rows(led, "SELECT key FROM {s}.ops_event WHERE topic = 'action'")
    assert keys == [(f"a:{AID}",)]
    async with led.app.connect() as conn:  # 완료된 감사 행은 runtime이 지우지 못한다
        with pytest.raises(DBAPIError) as info:
            await conn.execute(text(f"DELETE FROM {led.schema}.ops_action"))
        assert "지울 수 없다" in str(info.value)
    b2 = await store.begin(actor="a", action_id=AID2, body=BODY, tier=1)
    await asyncio.sleep(1.3)
    await store.get("a", AID2)
    assert await store.reopen_for_recover("a", AID2, request_id="req-recover")
    got = await store.get("a", AID2)
    assert got.recovered_request_id == "req-recover" and got.effect is None and b2.token


async def test_audit_guard_blocks_attempt_reset_and_expired_delete(led) -> None:
    """리뷰 B R-1: unknown·recover 시도를 attempt=1로 되돌려 지우거나 만료 시도를 지울 수 없다."""
    from kortravelcommon.ops.action_store import params_need_operator

    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    await asyncio.sleep(1.3)
    async with led.app.connect() as conn:  # lease 만료 첫 시도는 직접 지우지 못한다
        with pytest.raises(DBAPIError):
            await conn.execute(text(f"DELETE FROM {led.schema}.ops_action"))
    async with led.app.connect() as conn:  # 만료된 lease를 되살려 지우는 길도 막힌다
        with pytest.raises(DBAPIError):
            await conn.execute(text(
                f"UPDATE {led.schema}.ops_action SET lease_until = now() + interval '1 hour'"))
    rec = await store.get("a", AID)
    assert rec.result == "unknown" and not params_need_operator(rec)
    reset = (f"UPDATE {led.schema}.ops_action SET state = 'in_progress', result = NULL, "
             "http_status = NULL, attempt = 1, attempt_token = gen_random_uuid(), "
             "lease_until = now() + interval '1 minute'")
    async with led.app.connect() as conn:
        with pytest.raises(DBAPIError) as info:
            await conn.execute(text(reset))
        assert "허용되지 않는 상태 전이" in str(info.value)
    assert await store.reopen_for_recover("a", AID)
    async with led.app.connect() as conn:  # recover 시도(attempt 2)도 1로 되돌릴 수 없다
        with pytest.raises(DBAPIError):
            await conn.execute(text(f"UPDATE {led.schema}.ops_action SET attempt = 1"))
    from kortravelcommon.ops.store import store_upgrade_sql

    with pytest.raises(ValueError):  # runtime·정비 역할 겹침 거절(N-3)
        store_upgrade_sql(type(led.cfg)(namespace_key=1, schema="x", runtime_roles=("r",),
                                        maintenance_roles=("r",)))
    secret = {**BODY, "params": {"api_key": "a"}}
    b = await store.begin(actor="a", action_id=AID2, body=secret, tier=1)
    await store.complete(actor="a", action_id=AID2, token=b.token, result="accepted",
                         http_status=200)
    # N-1: 가린 값만 다른 본문도 HMAC 원문 지문으로 mismatch, N-2: 가린 params는 재전송 불가
    other = {**BODY, "params": {"api_key": "b"}}
    assert (await store.begin(actor="a", action_id=AID2, body=other, tier=1)).kind == "mismatch"
    assert params_need_operator(await store.get("a", AID2))


async def test_rejected_after_lease_expiry_falls_back_to_unknown(led) -> None:
    """리뷰 A N-5: lease 만료 뒤 첫 시도의 rejected는 삭제 대신 unknown으로(500 아님)."""
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    b = await store.begin(actor="a", action_id=AID, body=BODY, tier=2)
    await asyncio.sleep(1.3)
    assert await store.complete(actor="a", action_id=AID, token=b.token, result="rejected",
                                http_status=422) is None
    assert (await store.get("a", AID)).result == "unknown"


async def test_resolve_unknown_by_requery_is_distinct_from_recover(led) -> None:
    """unknown을 재실행 없이 재조회로 확정 — 시도 그대로, resolved_by=requery, 늦은 옛 시도 차단."""
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    first = await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    # 아직 lease 안 — 재조회 확정 대상이 아니다
    assert await store.resolve_unknown("a", AID, result="accepted", http_status=200) is None
    await asyncio.sleep(1.3)
    with pytest.raises(ValueError):
        await store.resolve_unknown("a", AID, result="unknown", http_status=202)
    assert await store.resolve_unknown("other", AID, result="accepted", http_status=200) is None
    rec = await store.resolve_unknown("a", AID, result="accepted", http_status=200,
                                      effect={"run_status": "CANCELED"}, request_id="req-q")
    assert rec is not None and rec.result == "accepted" and rec.attempt == 1
    assert rec.resolved_by == "requery" and rec.resolved_request_id == "req-q"
    assert rec.recovered_request_id is None
    # 이미 확정 — 다시 확정·recover·옛 시도의 늦은 결과 모두 거절
    assert await store.resolve_unknown("a", AID, result="blocked", http_status=409) is None
    assert await store.reopen_for_recover("a", AID) is None
    with pytest.raises(LookupError):
        await store.complete(actor="a", action_id=AID, token=first.token, result="accepted",
                             http_status=200)
    events = await _action_events(led)
    assert [(e["result"], e.get("resolution")) for e in events] == [
        ("unknown", None), ("accepted", "requery")]


async def test_purge_finalizes_stuck_attempts_and_keeps_live_ones(led) -> None:
    """보존 기간을 넘긴 채 lease가 끝난 in_progress가 ops_action purge 전체를 실패시키지 않는다."""
    from datetime import timedelta

    from opspg import _app_engine

    from kortravelcommon.ops.purge import purge_older_than

    short = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    live = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=3600)
    await short.begin(actor="a", action_id=AID, body=BODY, tier=1)  # 죽은 프로세스의 시도
    b = await short.begin(actor="a", action_id=AID2, body=BODY, tier=1)
    await short.complete(actor="a", action_id=AID2, token=b.token, result="accepted",
                         http_status=200)
    aid3 = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a79"
    await live.begin(actor="a", action_id=aid3, body=BODY, tier=1)  # 아직 진행 중
    await asyncio.sleep(1.3)
    owner = _app_engine(led.owner)  # 보존 삭제 권한(표 소유자 = 정비 경로)
    try:
        deleted = await purge_older_than(owner, f"{led.schema}.ops_action", "created_at",
                                         timedelta(seconds=0))
    finally:
        await owner.dispose()
    assert deleted == 2
    left = await _rows(led, "SELECT action_id::text, state FROM {s}.ops_action")
    assert left == [(aid3, "in_progress")]


async def test_store_patch_sql_upgrades_dev8_schema_idempotently(led) -> None:
    from opspg import _exec_all

    from kortravelcommon.ops.store import store_patch_sql

    await _exec_all(led.admin, [
        f"ALTER TABLE {led.schema}.ops_action DROP COLUMN resolved_by",
        f"ALTER TABLE {led.schema}.ops_action DROP COLUMN resolved_request_id",
    ], role=led.owner)
    await _exec_all(led.admin, store_patch_sql(led.cfg) + store_patch_sql(led.cfg),
                    role=led.owner)
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    await asyncio.sleep(1.3)
    rec = await store.resolve_unknown("a", AID, result="unchanged", http_status=200)
    assert rec is not None and rec.resolved_by == "requery"


async def test_maintenance_role_can_only_finalize_expired_attempts(led) -> None:
    """리뷰 F7·B2: 정비 역할 UPDATE는 만료 시도의 unknown 확정만 — 결과 위조·살아 있는 시도 금지."""
    import dataclasses
    from datetime import timedelta

    from opspg import _app_engine, _exec_all

    from kortravelcommon.ops.purge import purge_older_than
    from kortravelcommon.ops.store import store_patch_sql

    mt = led.runtime.replace("kt_rt_", "kt_mt_")
    await _exec_all(led.admin, [f'CREATE ROLE "{mt}" NOLOGIN'])
    cfg = dataclasses.replace(led.cfg, maintenance_roles=(mt,))
    await _exec_all(led.admin, store_patch_sql(cfg), role=led.owner)
    short = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    live = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=3600)
    await short.begin(actor="a", action_id=AID, body=BODY, tier=1)
    await live.begin(actor="a", action_id=AID2, body=BODY, tier=1)
    await asyncio.sleep(1.3)
    maint = _app_engine(mt)
    try:
        async with maint.connect() as conn:  # 살아 있는 시도를 accepted로 위조할 수 없다
            with pytest.raises(DBAPIError):
                await conn.execute(text(
                    f"UPDATE {led.schema}.ops_action SET state = 'done', result = 'accepted', "
                    f"http_status = 200 WHERE action_id = '{AID2}'"))
        deleted = await purge_older_than(maint, f"{led.schema}.ops_action", "created_at",
                                         timedelta(seconds=0))
        assert deleted == 1
        async with maint.connect() as conn:  # 끝난 기록을 다시 쓰지도 못한다
            await conn.execute(text(f"SELECT 1 FROM {led.schema}.ops_action"))
    finally:
        await maint.dispose()
        await _exec_all(led.admin, [f'DROP OWNED BY "{mt}"', f'DROP ROLE "{mt}"'])
    assert await _rows(led, "SELECT action_id::text, state FROM {s}.ops_action") == [
        (AID2, "in_progress")]
