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
    batch=10, per_recipient=(RateLimit(2, timedelta(minutes=1)),), per_channel=(),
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
    roomy = replace(LIMITS, per_recipient=(RateLimit(10, timedelta(minutes=1)),))
    assert len(await _claim(ledger, cfg, roomy)) == 3


async def test_batch_rank_order_keeps_one_recipient_from_starving_others(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 6)
    await _put(ledger, cfg, "chat:b", 1)
    await _put(ledger, cfg, "chat:c", 1)
    limits = replace(LIMITS, batch=3, per_recipient=())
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
    limits = replace(LIMITS, per_recipient=())
    for attempt in (1, 2, 3):
        (message,) = await _claim(ledger, cfg, limits)
        assert message.attempt == attempt
        # worker가 결과를 남기지 못하고 죽은 뒤 lease가 지났다.
        await _exec_all(ledger.admin, [f"UPDATE {table} SET scheduled_at = now() - interval '1s'"])
    assert await _claim(ledger, cfg, limits) == []
    assert (await _rows(ledger, cfg))[0][:4] == ("chat:a", "failed", 3, "DELIVERY_LEASE_EXPIRED")
    # lease 없이 시도를 다 쓴 행은 다른 코드로 닫는다(정책의 max_attempts를 낮춘 경우).
    await _put(ledger, cfg, "chat:b", 1)
    (claimed,) = await _claim(ledger, cfg, limits)
    await _finish(ledger, cfg, claimed, SendOutcome(error_code="X"),
                  replace(limits, max_attempts=5))
    await _exec_all(ledger.admin, [f"UPDATE {table} SET scheduled_at = now() - interval '1s' "
                                   "WHERE recipient = 'chat:b'"])
    assert await _claim(ledger, cfg, replace(limits, max_attempts=1)) == []
    assert (await _rows(ledger, cfg))[1][:4] == ("chat:b", "failed", 1, "ATTEMPTS_EXHAUSTED")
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
    limits = replace(LIMITS, per_recipient=(), per_channel=(RateLimit(2, timedelta(minutes=1)),))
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
    assert (result.claimed, result.sent, result.failed, result.retried) == (3, 1, 0, 2)
    statuses = {row[0]: row[1:4] for row in await _rows(ledger, cfg)}
    assert statuses["chat:b"] == ("pending", 1, "SEND_ERROR")  # 예외는 재시도한다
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


async def test_past_expiry_does_not_break_caller_transaction(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1, expires_at=datetime.now(UTC) - timedelta(minutes=1))
    assert await _claim(ledger, cfg) == []
    assert (await _rows(ledger, cfg))[0][:4] == ("chat:a", "expired", 0, "EXPIRED")


async def test_stopping_releases_unsent_claims_without_burning_attempts(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    await _put(ledger, cfg, "chat:b", 1)
    await _put(ledger, cfg, "chat:c", 1)
    sent = []

    async def send(message):
        sent.append(message.recipient)
        return SendOutcome()

    result = await process_outbox(ledger.app, cfg, LIMITS, channel="telegram", send=send,
                                  stopping=lambda: len(sent) >= 1)
    assert (result.claimed, result.sent, result.released) == (3, 1, 2)
    rows = {row[0]: row[1:5] for row in await _rows(ledger, cfg)}
    assert rows["chat:b"] == ("pending", 0, None, False)
    assert len(await _claim(ledger, cfg)) == 2  # 바로 다시 예약된다


async def test_cancel_releases_claims(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 2)

    async def send(message):
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await process_outbox(ledger.app, cfg, LIMITS, channel="telegram", send=send)
    rows = sorted(row[1:5] for row in await _rows(ledger, cfg))
    # 전송 중이던 건은 시도를 쓴 채 lease를 유지하고, 시작하지 않은 건만 돌려준다.
    assert rows == [("pending", 0, None, False), ("pending", 1, None, True)]


async def test_renewed_lease_prevents_second_worker_double_send(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    limits = replace(LIMITS, lease=timedelta(seconds=1))
    (message,) = await _claim(ledger, cfg, limits)
    await asyncio.sleep(1.2)  # 첫 worker가 늦어 lease가 지났다
    (again,) = await _claim(ledger, cfg, limits)
    assert again.id == message.id and again.claim_token != message.claim_token
    from kortravelcommon.ops.outbox import renew_lease

    async with ledger.app.begin() as conn:
        assert not await renew_lease(conn, cfg, limits, message)  # 옛 worker는 보내지 않는다
        assert await renew_lease(conn, cfg, limits, again)


async def test_on_result_runs_in_finish_transaction(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    seen = []

    async def send(message):
        return SendOutcome(error_code="TELEGRAM_FORBIDDEN", permanent=True)

    async def on_result(conn, message, outcome, status):
        seen.append((message.recipient, outcome.error_code, status))
        value = await conn.scalar(text(
            f"SELECT status FROM {cfg.q('ops_outbox')} WHERE id = :id"), {"id": message.id})
        assert value == "failed"

    await process_outbox(ledger.app, cfg, LIMITS, channel="telegram", send=send,
                         on_result=on_result)
    assert seen == [("chat:a", "TELEGRAM_FORBIDDEN", "failed")]


async def test_multiple_recipient_windows(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 5)
    limits = replace(LIMITS, per_recipient=(RateLimit(1, timedelta(seconds=1)),
                                            RateLimit(3, timedelta(minutes=1))))
    for _ in range(3):
        (message,) = await _claim(ledger, cfg, limits)
        assert await _finish(ledger, cfg, message, SendOutcome(), limits) == "sent"
        assert await _claim(ledger, cfg, limits) == []  # 초당 1건
        await asyncio.sleep(1.05)
    assert await _claim(ledger, cfg, limits) == []  # 분당 3건


async def test_on_result_failure_keeps_send_record(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)
    sent = []

    async def send(message):
        sent.append(message.id)
        return SendOutcome()

    async def on_result(conn, message, outcome, status):
        await conn.execute(text(f"UPDATE {cfg.q('ops_outbox')} SET attempts = 99"))  # 제약 위반

    result = await process_outbox(ledger.app, cfg, LIMITS, channel="telegram", send=send,
                                  on_result=on_result)
    assert result.sent == 1
    assert (await _rows(ledger, cfg))[0][:3] == ("chat:a", "sent", 1)
    assert await _claim(ledger, cfg) == [] and len(sent) == 1


async def test_non_outcome_return_is_contract_failure(outbox):
    ledger, cfg, _ = outbox
    await _put(ledger, cfg, "chat:a", 1)

    async def send(message):
        return "ok"

    await process_outbox(ledger.app, cfg, LIMITS, channel="telegram", send=send)
    assert (await _rows(ledger, cfg))[0][1:4] == ("failed", 1, "SEND_CONTRACT")
