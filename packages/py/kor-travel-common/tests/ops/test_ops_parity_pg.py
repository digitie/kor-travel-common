# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""parity §3.1 통합 시험(PostgreSQL 18): 대상별 감사 이력·운영자 확정·patch 멱등."""

from __future__ import annotations

import asyncio
import json

import pytest
from opspg import _exec_all, drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from kortravelcommon.ops.action_store import OPERATOR_NOT_APPLIED, ActionStore
from kortravelcommon.ops.store import store_patch_sql

pytestmark = [pytest.mark.pg, pytest.mark.anyio]

FKEY = b"f" * 32
IDS = [f"018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a{n:02d}" for n in range(70, 80)]


def body(target: str = "sync_hourly", action: str = "schedule.set_cron") -> dict:
    return {
        "action": action,
        "target": {"kind": "schedule", "id": target},
        "reason": "야간 부하 token=abc123",
        "confirm_text": None,
        "params": {"cron": "*/30 * * * *"},
        "dry_run": False,
    }


@pytest.fixture
async def led(admin_engine):
    ledger = await make_ledger(admin_engine, store=True, maintenance=False)
    try:
        yield ledger
    finally:
        await drop_ledger(ledger)


async def _done(store: ActionStore, actor: str, aid: str, payload: dict, result: str = "accepted"):
    b = await store.begin(actor=actor, action_id=aid, body=payload, tier=2)
    status = {"accepted": 200, "unknown": 202, "blocked": 409}[result]
    return await store.complete(
        actor=actor, action_id=aid, token=b.token, result=result, http_status=status
    )


async def test_list_for_target_pages_newest_first_and_filters(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    for aid in IDS[:3]:
        await _done(store, "a", aid, body())
    await _done(store, "b", IDS[3], body())  # 다른 actor도 보인다(권한은 동작 기준)
    await _done(store, "a", IDS[4], body("other"))  # 다른 대상
    await _done(store, "a", IDS[5], body(action="schedule.stop") | {"params": {}})
    allowed = frozenset({"schedule.set_cron", "schedule.stop", "x.map.preview"})
    first, nxt = await store.list_for_target(
        "schedule", "sync_hourly", allowed_actions=allowed, limit=3
    )
    assert [r.action_id for r in first] == [IDS[5], IDS[3], IDS[2]]
    assert nxt is not None
    second, nxt2 = await store.list_for_target(
        "schedule", "sync_hourly", allowed_actions=allowed, limit=3, before=nxt
    )
    assert [r.action_id for r in second] == [IDS[1], IDS[0]] and nxt2 is None
    only_cron, _ = await store.list_for_target(
        "schedule",
        "sync_hourly",
        allowed_actions=frozenset({"schedule.set_cron"}),
        limit=10,
    )
    assert len(only_cron) == 4
    assert all("[REDACTED]" in (r.reason or "") for r in only_cron)
    assert (
        await store.list_for_target("schedule", "sync_hourly", allowed_actions=frozenset({"nope"}))
    )[0] == []


async def test_operator_resolves_unknown_once_with_audit(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    allowed = {"schedule.set_cron": "schedule"}
    await _done(store, "a", IDS[0], body(), "unknown")
    await _done(store, "a", IDS[1], body(), "accepted")
    # 진행 중(lease 안)은 확정하지 않는다
    await store.begin(actor="a", action_id=IDS[2], body=body(), tier=2)
    state, _ = await store.resolve_by_operator(
        "a",
        IDS[2],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets=allowed,
    )
    assert state == "in_progress"
    state, _ = await store.resolve_by_operator(
        "a",
        IDS[1],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets=allowed,
    )
    assert state == "not_unknown"
    state, _ = await store.resolve_by_operator(
        "a",
        IDS[0],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets={"schedule.stop": "schedule"},
    )
    assert state == "not_found"
    state, rec = await store.resolve_by_operator(
        "a",
        IDS[0],
        resolver="op2",
        resolution="not_applied",
        reason="cron 그대로 password=x1",
        targets=allowed,
        request_id="req-r",
    )
    assert state == "resolved" and rec is not None
    assert (rec.result, rec.http_status, rec.reason_code) == ("blocked", 409, OPERATOR_NOT_APPLIED)
    assert rec.resolved_by == "operator" and rec.resolution_actor == "op2"
    assert "x1" not in (rec.resolution_reason or "") and rec.actor == "a"
    again, _ = await store.resolve_by_operator(
        "a",
        IDS[0],
        resolver="op",
        resolution="applied",
        reason="다시 확인",
        targets=allowed,
    )
    assert again == "not_unknown"
    # lease가 끝난 in_progress는 unknown으로 바꾼 뒤 확정한다
    await asyncio.sleep(1.3)
    state, rec = await store.resolve_by_operator(
        "a",
        IDS[2],
        resolver="op",
        resolution="applied",
        reason="Dagster에서 확인",
        targets=allowed,
    )
    assert state == "resolved" and rec is not None and rec.result == "accepted"
    rows = await _rows(led, "SELECT data FROM {s}.ops_event WHERE topic = 'action' ORDER BY seq")
    data = [json.loads(r[0]) if isinstance(r[0], str) else r[0] for r in rows]
    resolutions = [d.get("resolution") for d in data]
    assert resolutions.count("operator") == 2


async def _rows(led, sql: str) -> list:
    async with led.admin.connect() as conn:
        return list((await conn.execute(text(sql.format(s=led.schema)))).all())


async def test_guard_blocks_forged_operator_marks(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    await _done(store, "a", IDS[0], body())
    async with led.app.begin() as conn:
        with pytest.raises(DBAPIError):
            await conn.execute(
                text(
                    f"UPDATE {led.schema}.ops_action SET resolved_by = 'operator', "
                    "resolution_actor = 'x' WHERE action_id = CAST(:aid AS uuid)"
                ),
                {"aid": IDS[0]},
            )


async def test_patch_sql_adds_operator_columns_idempotently(led) -> None:
    await _exec_all(
        led.admin,
        [
            f"ALTER TABLE {led.schema}.ops_action DROP COLUMN resolution_actor",
            f"ALTER TABLE {led.schema}.ops_action DROP COLUMN resolution_reason",
            f"ALTER TABLE {led.schema}.ops_action DROP CONSTRAINT ops_action_resolved_by_check",
            f"ALTER TABLE {led.schema}.ops_action ADD CONSTRAINT ops_action_resolved_by_check "
            "CHECK (resolved_by IN ('requery'))",
            f"DROP INDEX {led.schema}.ops_action_target_idx",
        ],
        role=led.owner,
    )
    await _exec_all(led.admin, store_patch_sql(led.cfg) + store_patch_sql(led.cfg), role=led.owner)
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    await _done(store, "a", IDS[0], body(), "unknown")
    state, rec = await store.resolve_by_operator(
        "a",
        IDS[0],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets={"schedule.set_cron": "schedule"},
    )
    assert state == "resolved" and rec is not None and rec.resolved_by == "operator"
    index = await _rows(
        led,
        "SELECT 1 FROM pg_indexes WHERE schemaname = '{s}' AND indexname = 'ops_action_target_idx'",
    )
    assert index == [(1,)]


async def test_resolve_keys_by_actor_kind_and_skips_dry_run(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    allowed = {"schedule.set_cron": "schedule"}
    await _done(store, "a", IDS[0], body(), "unknown")
    await _done(store, "b", IDS[0], body(), "unknown")  # 같은 키를 다른 actor가 써도 막히지 않는다
    state, rec = await store.resolve_by_operator(
        "b",
        IDS[0],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets=allowed,
    )
    assert state == "resolved" and rec is not None and rec.actor == "b"
    # 대상 kind가 다르면 바꾸지 않는다
    wrong, _ = await store.resolve_by_operator(
        "a",
        IDS[0],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets={"schedule.set_cron": "sensor"},
    )
    assert wrong == "not_found"
    acts = frozenset({"schedule.set_cron"})
    assert await store.find_unresolved("schedule", "sync_hourly", actions=acts) == ("a", IDS[0])
    assert await store.find_unresolved("schedule", "sync_hourly", actions=frozenset()) is None
    dry = body() | {"dry_run": True}
    await _done(store, "a", IDS[1], dry, "unknown")
    state, _ = await store.resolve_by_operator(
        "a",
        IDS[1],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets=allowed,
    )
    assert state == "dry_run"
    await store.resolve_by_operator(
        "a",
        IDS[0],
        resolver="op",
        resolution="applied",
        reason="확인했다",
        targets=allowed,
    )
    # dry-run은 세지 않는다
    assert await store.find_unresolved("schedule", "sync_hourly", actions=acts) is None
