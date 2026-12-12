# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""P0b 통합 시험(PostgreSQL 18): 동작 멱등 저장소·로그 handler·요청/호출 로그 writer."""

from __future__ import annotations

import asyncio
import json
import logging

import pytest
from opspg import drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from kortravelcommon.ops.action_store import ActionStore
from kortravelcommon.ops.calllog import QueueCallSink, bind_call_context, build_call_record
from kortravelcommon.ops.log_handler import OpsLogHandler, ops_log_writer
from kortravelcommon.ops.request_id import actor_var
from kortravelcommon.ops.request_log import request_log_writer
from kortravelcommon.ops.store import call_log_writer, store_downgrade_sql

pytestmark = [pytest.mark.pg, pytest.mark.anyio]

AID = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"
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


async def test_action_store_new_complete_replay_and_event(led) -> None:
    store = ActionStore(led.app, led.cfg)
    begin = await store.begin(actor="admin", action_id=AID, body=BODY, tier=1, request_id="req-1")
    assert begin.kind == "new"
    record = await store.complete(actor="admin", action_id=AID, result="accepted",
                                  http_status=202, effect={"run_id": "r2"})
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


async def test_action_store_concurrent_same_key_one_wins(led) -> None:
    store = ActionStore(led.app, led.cfg)
    results = await asyncio.gather(*(
        store.begin(actor="admin", action_id=AID, body=BODY, tier=1) for _ in range(6)))
    kinds = sorted(r.kind for r in results)
    assert kinds == ["in_progress"] * 5 + ["new"]


async def test_action_store_lease_expiry_unknown_and_recover(led) -> None:
    store = ActionStore(led.app, led.cfg, lease_seconds=1)
    assert (await store.begin(actor="a", action_id=AID, body=BODY, tier=1)).kind == "new"
    await asyncio.sleep(1.3)  # 처리 프로세스가 죽었다
    begin = await store.begin(actor="a", action_id=AID, body=BODY, tier=1)
    assert begin.kind == "replay" and begin.record.result == "unknown"
    assert begin.record.http_status == 202
    with pytest.raises(LookupError):  # 확정된 뒤 늦은 complete는 덮어쓰지 않는다
        await store.complete(actor="a", action_id=AID, result="accepted", http_status=200)
    assert await store.reopen_for_recover("a", AID)
    assert not await store.reopen_for_recover("a", AID)  # unknown만 다시 연다
    done = await store.complete(actor="a", action_id=AID, result="accepted", http_status=200)
    assert done is not None and done.result == "accepted"
    assert [e["result"] for e in await _action_events(led)] == ["unknown", "accepted"]
    # get도 lease 만료 in_progress를 unknown으로 확정한다
    assert (await store.begin(actor="a", action_id=AID2, body=BODY, tier=1)).kind == "new"
    await asyncio.sleep(1.3)
    got = await store.get("a", AID2)
    assert got is not None and got.result == "unknown"


async def test_action_store_rejected_is_not_stored(led) -> None:
    store = ActionStore(led.app, led.cfg)
    assert (await store.begin(actor="a", action_id=AID, body=BODY, tier=2)).kind == "new"
    assert await store.complete(actor="a", action_id=AID, result="rejected",
                                http_status=422) is None
    fixed = {**BODY, "reason": "고친 사유입니다"}
    assert (await store.begin(actor="a", action_id=AID, body=fixed, tier=2)).kind == "new"
    assert await _action_events(led) == []
    with pytest.raises(ValueError):
        await store.complete(actor="a", action_id=AID, result="weird", http_status=200)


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
        logging.getLogger("kortravelcommon.ops.live").error("자기 로그는 받지 않는다")
        await asyncio.sleep(0.3)
    finally:
        logger.removeHandler(handler)
        await handler.stop()
    rows = await _rows(led, "SELECT level, event, message, request_id, run_id, actor, detail::text "
                            "FROM {s}.ops_log ORDER BY at")
    assert [(r[0], r[1]) for r in rows] == [("WARNING", "provider.fetch_failed"), ("ERROR", None)]
    assert "SECRET" not in rows[0][2] and "hunter2" not in rows[1][2]
    assert "RuntimeError" in rows[1][2]
    assert rows[0][3:6] == ("req-9", "run-9", "u-1") and "[REDACTED]" in rows[0][6]
    tail = await _rows(led, "SELECT key, data->>'level' FROM {s}.ops_event "
                            "WHERE topic = 'log.tail' ORDER BY seq")
    ids = await _rows(led, "SELECT log_id FROM {s}.ops_log ORDER BY at")
    assert [t[0] for t in tail] == [i[0] for i in ids] and [t[1] for t in tail] == [
        "WARNING", "ERROR"]
    assert handler.dropped == 0


async def test_request_and_call_log_writers_and_privileges(led) -> None:
    sink = QueueCallSink(call_log_writer(led.app, led.cfg), flush_seconds=0.05)
    rsink = QueueCallSink(request_log_writer(led.app, led.cfg), flush_seconds=0.05)
    sink.start()
    rsink.start()
    sink.submit(build_call_record(target="data-go-kr", method="get", status=429,
                                  url="https://u:pw@h.test/x?serviceKey=K", started=0, ended=0.5))
    rsink.submit({"request_id": "req-1", "at": "2026-12-12T10:00:00.000+09:00", "method": "GET",
                  "route": "/v1/ops/runs/{run_id}", "status": 200, "duration_ms": 12,
                  "actor": None, "client": "abc", "bytes_out": 10, "error_code": None})
    await asyncio.sleep(0.3)
    await sink.stop()
    await rsink.stop()
    assert sink.written == 1 and rsink.written == 1
    call = await _rows(led, "SELECT target, status, url FROM {s}.ops_call_log")
    assert call[0][:2] == ("data-go-kr", 429) and "pw" not in call[0][2] and "K&" not in call[0][2]
    assert (await _rows(led, "SELECT route FROM {s}.ops_request_log"))[0][0] == (
        "/v1/ops/runs/{run_id}")
    # runtime 역할은 로그를 지우지 못한다(보존 삭제는 maintenance 역할)
    for table in ("ops_log", "ops_request_log", "ops_call_log"):
        async with led.app.connect() as conn:
            with pytest.raises((ProgrammingError, DBAPIError)) as info:
                await conn.execute(text(f"DELETE FROM {led.schema}.{table}"))
            assert "permission denied" in str(info.value)
    assert store_downgrade_sql(led.cfg)[0].startswith("DROP TABLE IF EXISTS")
