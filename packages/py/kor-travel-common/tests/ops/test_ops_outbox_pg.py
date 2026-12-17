# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 PostgreSQL에서 outbox 적재·예약·한도·lease·보존 정리를 확인한다."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from opspg import _app_engine, _exec_all, drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from kortravelcommon.ops.failure_store import failure_store_upgrade_sql
from kortravelcommon.ops.outbox import (
    OutboxMessage,
    RateLimit,
    SendLimits,
    SendOutcome,
    claim_messages,
    enqueue,
    finish_message,
    outbox_downgrade_sql,
    outbox_upgrade_sql,
    process_outbox,
    purge_outbox,
)

pytestmark = [pytest.mark.anyio, pytest.mark.pg]

LIMITS = SendLimits(
    batch=10, per_recipient=RateLimit(2, timedelta(minutes=1)), per_channel=None,
    retry_delays=(60,), max_attempts=3,
)


@pytest.fixture
async def outbox(admin_engine):
    ledger = await make_ledger(admin_engine, maintenance=False)
    maintenance = ledger.runtime + "_maint"
    cfg = replace(ledger.cfg, maintenance_roles=(maintenance,))
    await _exec_all(ledger.admin, [f'CREATE ROLE "{maintenance}" NOLOGIN'])
    await _exec_all(
        ledger.admin, failure_store_upgrade_sql(cfg) + outbox_upgrade_sql(cfg), role=ledger.owner
    )
    sweeper = _app_engine(maintenance)
    try:
        yield ledger, cfg, sweeper
    finally:
        await sweeper.dispose()
        await drop_ledger(ledger)
        await _exec_all(
            ledger.admin, [f'DROP OWNED BY "{maintenance}"', f'DROP ROLE "{maintenance}"']
        )


async def _put(ledger, cfg, recipient, n=1, **kwargs):
    ids = []
    async with ledger.app.begin() as conn:
        for i in range(n):
            ids.append(await enqueue(conn, cfg, OutboxMessage(
                "telegram", recipient, "test.msg", {"text": f"{recipient}-{i}"}, **kwargs)))
    return ids


async def _claim(ledger, cfg, limits=LIMITS):
    async with ledger.app.begin() as conn:
        return await claim_messages(conn, cfg, limits, channel="telegram")


async def _finish(ledger, cfg, message, outcome, limits=LIMITS):
    async with ledger.app.begin() as conn:
        return await finish_message(conn, cfg, limits, message, outcome)


async def _rows(ledger, cfg):
    async with ledger.admin.connect() as conn:
        result = await conn.execute(text(
            f"SELECT recipient, status, attempts, error_code, claim_token IS NOT NULL AS leased, "
            f"scheduled_at > now() AS later FROM {cfg.q('ops_outbox')} "
            "ORDER BY recipient, created_at"))
        return [tuple(row) for row in result]


async def test_enqueue_dedupes_in_caller_transaction(outbox):
    ledger, cfg, _ = outbox
    first = await _put(ledger, cfg, "chat:a", dedupe_key="k1")
    again = await _put(ledger, cfg, "chat:a", dedupe_key="k1")
    assert first[0] is not None and again == [None]
    # 다른 채널은 같은 키를 따로 쓴다.
    async with ledger.app.begin() as conn:
        other = await enqueue(conn, cfg, OutboxMessage("email", "chat:a", "c", {}, dedupe_key="k1"))
    assert other is not None
    # 호출자 rollback이면 남지 않는다.
    async with ledger.app.connect() as conn:
        trans = await conn.begin()
        await enqueue(conn, cfg, OutboxMessage("telegram", "chat:b", "c", {}))
        await trans.rollback()
    assert [r[0] for r in await _rows(ledger, cfg)] == ["chat:a", "chat:a"]
    with pytest.raises(ValueError):
        async with ledger.app.begin() as conn:
            await enqueue(conn, cfg, OutboxMessage("telegram", "r", "c", {"t": "x" * 70000}))


async def test_fair_claim_respects_recipient_cap_and_leases(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 5)
    await _put(ledger, cfg, "chat:b", 1)
    claimed = await _claim(ledger, cfg)
    assert sorted(m.recipient for m in claimed) == ["chat:a", "chat:a", "chat:b"]
    assert all(m.attempt == 1 for m in claimed)
    # 진행 중 lease도 창 안의 건수다. 같은 수신자는 더 예약되지 않는다.
    assert await _claim(ledger, cfg) == []
    for message in claimed:
        assert await _finish(ledger, cfg, message, SendOutcome()) == "sent"
    # 보낸 2건이 1분 창 안에 있으므로 a는 여전히 막힌다.
    assert await _claim(ledger, cfg) == []
    roomy = replace(LIMITS, per_recipient=RateLimit(10, timedelta(minutes=1)))
    assert len(await _claim(ledger, cfg, roomy)) == 3


async def test_batch_rank_order_keeps_one_recipient_from_starving_others(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 6)
    await _put(ledger, cfg, "chat:b", 1)
    await _put(ledger, cfg, "chat:c", 1)
    limits = replace(LIMITS, batch=3, per_recipient=None)
    claimed = await _claim(ledger, cfg, limits)
    assert sorted(m.recipient for m in claimed) == ["chat:a", "chat:b", "chat:c"]


async def test_finish_retry_permanent_skip_and_stale_lease(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    await _put(ledger, cfg, "chat:b", 1)
    await _put(ledger, cfg, "chat:c", 1)
    by = {m.recipient: m for m in await _claim(ledger, cfg)}
    retry = SendOutcome(error_code="TELEGRAM_RATE_LIMITED", retry_after=600)
    assert await _finish(ledger, cfg, by["chat:a"], retry) == "pending"
    assert await _finish(ledger, cfg, by["chat:b"], SendOutcome(
        error_code="TELEGRAM_FORBIDDEN", permanent=True)) == "failed"
    assert await _finish(ledger, cfg, by["chat:c"], SendOutcome(skipped=True)) == "skipped"
    # 같은 lease의 두 번째 결과는 버린다.
    assert await _finish(ledger, cfg, by["chat:a"], SendOutcome()) is None
    rows = await _rows(ledger, cfg)
    assert rows == [
        ("chat:a", "pending", 1, "TELEGRAM_RATE_LIMITED", False, True),
        ("chat:b", "failed", 1, "TELEGRAM_FORBIDDEN", False, False),
        ("chat:c", "skipped", 1, None, False, False),
    ]
    async with ledger.admin.connect() as conn:
        delay = await conn.scalar(text(
            f"SELECT extract(epoch FROM scheduled_at - now()) FROM {cfg.q('ops_outbox')} "
            "WHERE recipient = 'chat:a'"))
    assert 590 < delay <= 600  # retry_after가 정책 간격(60초)보다 길다


async def test_lease_expiry_reclaims_and_exhaustion_fails(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    table = cfg.q("ops_outbox")
    limits = replace(LIMITS, per_recipient=None)
    for attempt in (1, 2, 3):
        (message,) = await _claim(ledger, cfg, limits)
        assert message.attempt == attempt
        # worker가 결과를 남기지 못하고 죽은 뒤 lease가 지났다.
        await _exec_all(ledger.admin, [f"UPDATE {table} SET scheduled_at = now() - interval '1s'"])
    assert await _claim(ledger, cfg, limits) == []
    assert (await _rows(ledger, cfg))[0][:4] == ("chat:a", "failed", 3, "DELIVERY_LEASE_EXPIRED")
    # 옛 lease의 늦은 결과는 덮어쓰지 않는다.
    assert await _finish(ledger, cfg, message, SendOutcome(), limits) is None


async def test_expired_messages_close_without_sending(outbox):
    ledger, cfg, _ = outbox
    soon = datetime.now(UTC) + timedelta(seconds=1)
    await _put(ledger, cfg, "chat:a", 1, expires_at=soon)
    await asyncio.sleep(1.2)
    assert await _claim(ledger, cfg) == []
    assert (await _rows(ledger, cfg))[0][:4] == ("chat:a", "expired", 0, "EXPIRED")
    # 아직 전송 가능 시각 전인 행은 예약하지 않는다.
    await _put(ledger, cfg, "chat:b", 1, not_before=datetime.now(UTC) + timedelta(hours=1))
    assert await _claim(ledger, cfg) == []


async def test_channel_budget_shares_alert_deliveries(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 3)
    await _exec_all(ledger.admin, [
        f"INSERT INTO {cfg.q('ops_failure_signature')} (signature, kind, job_key, components, "
        "first_seen_at, last_seen_at, count_total, last_run_id) VALUES "
        "('v1:x', 'v1', 'j', '{}'::jsonb, now(), now(), 1, 'r1')",
        f"INSERT INTO {cfg.q('ops_alert_delivery')} (signature, run_id, channel, job_key, status, "
        "attempts, sent_at) VALUES ('v1:x', 'r1', 'telegram', 'j', 'sent', 1, now()), "
        "('v1:x', 'r2', 'telegram', 'j', 'sent', 1, now() - interval '1 hour')",
    ])
    limits = replace(LIMITS, per_recipient=None, per_channel=RateLimit(2, timedelta(minutes=1)))
    shared = replace(limits, share_alert_budget=True)
    # 1분 창의 경보 1건이 예산 2 중 1을 쓴다.
    assert len(await _claim(ledger, cfg, shared)) == 1
    # 진행 중 lease 1 + 경보 1 = 예산 소진.
    assert await _claim(ledger, cfg, shared) == []
    # 경보를 세지 않으면 lease 1건만 쓴 상태다.
    assert len(await _claim(ledger, cfg, limits)) == 1


async def test_concurrent_claims_never_exceed_recipient_cap(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 20)
    results = await asyncio.gather(*(_claim(ledger, cfg) for _ in range(8)))
    ids = [m.id for batch in results for m in batch]
    assert len(ids) == len(set(ids)) == 2


async def test_process_outbox_records_each_result(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    await _put(ledger, cfg, "chat:b", 1)
    await _put(ledger, cfg, "chat:c", 1)

    async def send(message):
        if message.recipient == "chat:b":
            raise RuntimeError("payload 손상")
        if message.recipient == "chat:c":
            return SendOutcome(error_code="TELEGRAM_NETWORK")
        return SendOutcome()

    result = await process_outbox(ledger.app, cfg, LIMITS, channel="telegram", send=send)
    assert (result.claimed, result.sent, result.failed, result.retried) == (3, 1, 1, 1)
    statuses = {row[0]: row[1:4] for row in await _rows(ledger, cfg)}
    assert statuses["chat:b"] == ("failed", 1, "SEND_ERROR")
    assert statuses["chat:c"] == ("pending", 1, "TELEGRAM_NETWORK")


async def test_purge_blanks_then_deletes_and_role_boundaries(outbox):
    ledger, cfg, sweeper = outbox
    await _put(ledger, cfg, "chat:a", 2, dedupe_key=None)
    for message in await _claim(ledger, cfg):
        await _finish(ledger, cfg, message, SendOutcome())
    await _put(ledger, cfg, "chat:b", 1)
    table = cfg.q("ops_outbox")
    await _exec_all(ledger.admin, [
        f"UPDATE {table} SET finished_at = now() - interval '10 days', "
        "sent_at = now() - interval '10 days' WHERE status = 'sent'"])
    with pytest.raises(DBAPIError):
        async with ledger.app.begin() as conn:
            await conn.execute(text(f"DELETE FROM {table}"))
    blanked, deleted = await purge_outbox(
        sweeper, cfg, payload_keep=timedelta(days=1), row_keep=timedelta(days=30))
    assert (blanked, deleted) == (2, 0)
    async with ledger.admin.connect() as conn:
        payloads = (await conn.execute(text(
            f"SELECT payload::text, payload_purged_at IS NOT NULL FROM {table} "
            "ORDER BY recipient"))).all()
    assert [tuple(p) for p in payloads] == [("{}", True), ("{}", True),
                                            ('{"text": "chat:b-0"}', False)]
    blanked, deleted = await purge_outbox(
        sweeper, cfg, payload_keep=timedelta(days=1), row_keep=timedelta(days=5))
    assert (blanked, deleted) == (0, 2)
    assert [r[0] for r in await _rows(ledger, cfg)] == ["chat:b"]  # pending은 남는다
    with pytest.raises(ValueError):
        await purge_outbox(sweeper, cfg, payload_keep=timedelta(days=2), row_keep=timedelta(1))
    await _exec_all(ledger.admin, outbox_downgrade_sql(cfg), role=ledger.owner)
