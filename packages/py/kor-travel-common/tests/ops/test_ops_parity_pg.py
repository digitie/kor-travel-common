# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""parity §3.1 통합 시험(PostgreSQL 18): 대상별 감사 이력·운영자 확정·patch 멱등·되돌리기."""

from __future__ import annotations

import asyncio
import json

import pytest
from opspg import _exec_all, drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from kortravelcommon.ops.action_store import OPERATOR_NOT_APPLIED, ActionStore
from kortravelcommon.ops.store import (
    _guard_function_sql,
    store_patch_downgrade_sql,
    store_patch_sql,
)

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
    mine, more = await store.list_for_target(
        "schedule", "sync_hourly", allowed_actions=allowed, actor="b", limit=1,
    )
    assert [r.action_id for r in mine] == [IDS[3]] and more is None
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


async def _store_shape(led) -> dict:
    """`ops_action`의 열·제약·색인·감사 보호 함수 정의(열 순서는 보지 않는다)."""
    columns = await _rows(
        led,
        "SELECT attname FROM pg_attribute WHERE attrelid = '{s}.ops_action'::regclass "
        "AND attnum > 0 AND NOT attisdropped ORDER BY attname",
    )
    constraints = await _rows(
        led,
        "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = '{s}.ops_action'::regclass ORDER BY conname",
    )
    indexes = await _rows(
        led, "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = '{s}' "
        "AND tablename = 'ops_action' ORDER BY indexname",
    )
    grants = await _rows(
        led,
        "SELECT column_name, grantee, privilege_type FROM information_schema.column_privileges "
        "WHERE table_schema = '{s}' AND table_name = 'ops_action' AND grantee LIKE 'kt%' "
        "ORDER BY 1, 2, 3",
    )
    function = await _rows(
        led, "SELECT prosrc FROM pg_proc WHERE oid = '{s}.ops_action_guard'::regproc"
    )
    return {
        "columns": [r[0] for r in columns],
        "constraints": [tuple(r) for r in constraints],
        "indexes": [tuple(r) for r in indexes],
        "function": function[0][0],
        "grants": [tuple(r) for r in grants],
    }


async def test_patch_downgrade_reverses_parity_and_patch_reapplies(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    await _done(store, "a", IDS[0], body(), "unknown")
    await _done(store, "a", IDS[1], body(), "unknown")
    current = await _store_shape(led)
    down = store_patch_downgrade_sql(led.cfg)
    await _exec_all(led.admin, down + down, role=led.owner)  # 여러 번 실행해도 같다
    old = await _store_shape(led)
    assert "resolution_actor" not in old["columns"] and "resolution_reason" not in old["columns"]
    assert {"resolved_by", "resolved_request_id"} <= set(old["columns"])  # dev10 열은 남는다
    assert "ops_action_target_idx" not in [name for name, _ in old["indexes"]]
    constraints = dict(old["constraints"])
    assert "ops_action_operator_resolution" not in constraints
    assert constraints["ops_action_resolved_by_check"] == (
        "CHECK ((resolved_by = 'requery'::text))")
    guard = _guard_function_sql(led.cfg, operator_resolution=False)
    assert old["function"] == guard.split("$fn$")[1]  # 1.6 정의(바이트 고정은 test_sql_freeze)
    assert {name for name, _ in old["indexes"]} == {
        name for name, _ in current["indexes"]} - {"ops_action_target_idx"}
    assert set(old["constraints"]) == set(current["constraints"]) - {
        c for c in current["constraints"]
        if c[0] in ("ops_action_operator_resolution", "ops_action_resolved_by_check")
    } | {("ops_action_resolved_by_check", constraints["ops_action_resolved_by_check"])}
    assert old["grants"] == [g for g in current["grants"] if not g[0].startswith("resolution_")]
    # dev10 모양에서 runtime 역할의 재조회 확정은 되고, 운영자 확정 값은 제약이 막는다.
    async with led.app.begin() as conn:
        await conn.execute(text(
            f"UPDATE {led.schema}.ops_action SET result = 'accepted', http_status = 200, "
            f"resolved_by = 'requery', resolved_request_id = 'req-q' WHERE action_id = '{IDS[0]}'"
        ))
    with pytest.raises(DBAPIError) as rejected:
        async with led.app.begin() as conn:
            await conn.execute(text(
                f"INSERT INTO {led.schema}.ops_action (actor, action_id, action, target_kind, "
                "target_id, tier, request_fingerprint, state, result, resolved_by) VALUES "
                f"('a', '{IDS[2]}', 'schedule.set_cron', 'schedule', 'sync_hourly', 2, 'fp', "
                "'done', 'accepted', 'operator')"
            ))
    assert rejected.value.orig.sqlstate == "23514"
    # 다시 패치하면 열 순서만 빼고 원래 모양이다.
    await _exec_all(led.admin, store_patch_sql(led.cfg), role=led.owner)
    assert await _store_shape(led) == current
    state, rec = await store.resolve_by_operator(
        "a", IDS[1], resolver="op", resolution="applied", reason="확인했다",
        targets={"schedule.set_cron": "schedule"},
    )
    assert state == "resolved" and rec is not None and rec.resolution_actor == "op"
    kept = await store.get("a", IDS[0])
    assert kept is not None and kept.resolved_by == "requery"


async def test_patch_downgrade_refuses_to_drop_operator_resolutions(led) -> None:
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY)
    await _done(store, "a", IDS[0], body(), "unknown")
    state, _ = await store.resolve_by_operator(
        "a", IDS[0], resolver="op", resolution="applied", reason="확인했다",
        targets={"schedule.set_cron": "schedule"},
    )
    assert state == "resolved"
    before = await _store_shape(led)
    with pytest.raises(DBAPIError) as refused:
        await _exec_all(led.admin, store_patch_downgrade_sql(led.cfg), role=led.owner)
    assert refused.value.orig.sqlstate == "55000"
    assert await _store_shape(led) == before
    rec = await store.get("a", IDS[0])
    assert rec is not None and rec.resolved_by == "operator" and rec.resolution_actor == "op"


def _names(record) -> tuple[str | None, bool]:
    return record.actor_name, record.lease_expired


async def test_the_account_name_stays_from_request_to_result(led) -> None:
    """결과를 적지 못하고 끊겨도, 확정하거나 다시 시도해도 누가 했는지 남는다."""
    store = ActionStore(led.app, led.cfg, fingerprint_key=FKEY, lease_seconds=1)
    allowed = frozenset({"schedule.set_cron"})

    async def listed() -> dict:
        records, _ = await store.list_for_target(
            "schedule", "sync_hourly", allowed_actions=allowed
        )
        return {r.action_id: r for r in records}

    async def begin(aid: str, name: str | None = "kim") -> str:
        begun = await store.begin(
            actor="u_01", action_id=aid, body=body(), tier=2, actor_name=name
        )
        assert begun.token is not None
        return begun.token

    done, lost, again, plain = IDS[:4]
    for aid, effect in ((done, {"revision": 1}), (plain, None)):
        token = await begin(aid)
        await store.complete(
            actor="u_01", action_id=aid, token=token, result="accepted", http_status=200,
            effect=effect,
        )
    await begin(lost)
    await begin(again)
    await begin(nameless := IDS[4], None)
    assert _names((await listed())[lost]) == ("kim", False)
    await asyncio.sleep(1.2)
    seen = await listed()
    assert _names(seen[lost]) == ("kim", True) and seen[lost].state == "in_progress"
    assert _names(seen[nameless]) == (None, True) and seen[nameless].effect is None
    assert seen[done].effect == {"revision": 1, "actor_name": "kim"}
    assert seen[plain].actor_name == "kim"
    _, resolved = await store.resolve_by_operator(
        "u_01", lost, resolver="lee", resolution="applied", reason="대상에서 확인",
        targets={"schedule.set_cron": "schedule"},
    )
    assert resolved is not None and _names(resolved) == ("kim", False)
    assert (await store.get("u_01", again)).result == "unknown"
    token = await store.reopen_for_recover("u_01", again)
    assert _names((await listed())[again]) == ("kim", False)
    ended = await store.complete(
        actor="u_01", action_id=again, token=token, result="blocked", http_status=409,
        reason_code="NOPE",
    )
    assert ended is not None and ended.actor_name == "kim"
