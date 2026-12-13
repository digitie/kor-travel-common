# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 PostgreSQL에서 실패 기록·대기열·역할 경계를 확인한다."""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace

import pytest
from opspg import _app_engine, _exec_all, drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from kortravelcommon.ops.alert_delivery import claim_alerts, finish_alert
from kortravelcommon.ops.dagster_bridge import BridgeRun
from kortravelcommon.ops.failure_store import (
    FailureObservation,
    failure_store_downgrade_sql,
    failure_store_upgrade_sql,
    record_run_finished,
)
from kortravelcommon.ops.signature import FailureComponents

pytestmark = [pytest.mark.anyio, pytest.mark.pg]


@pytest.fixture
async def failures(admin_engine):
    ledger = await make_ledger(admin_engine, maintenance=False)
    maintenance = ledger.runtime + "_maint"
    cfg = replace(ledger.cfg, maintenance_roles=(maintenance,))
    await _exec_all(ledger.admin, [f'CREATE ROLE "{maintenance}" NOLOGIN'])
    await _exec_all(ledger.admin, failure_store_upgrade_sql(cfg), role=ledger.owner)
    sweeper = _app_engine(maintenance)
    try:
        yield ledger, cfg, sweeper
    finally:
        await sweeper.dispose()
        await drop_ledger(ledger)
        await _exec_all(
            ledger.admin, [f'DROP OWNED BY "{maintenance}"', f'DROP ROLE "{maintenance}"']
        )


def _run(run_id, at, status="FAILURE", job="sync"):
    return BridgeRun(run_id, "project", job, status, at, at - 1, at)


def _observation(job="sync", reason="STEP_FAILURE"):
    return FailureObservation(
        FailureComponents("project", job, reason, "download", "ValueError"),
        "Bearer synthetic-test-value\n샘플 오류",
    )


async def _record(ledger, cfg, run, observation=None):
    async with ledger.app.begin() as conn:
        return await record_run_finished(conn, cfg, run, failure=observation, alerts_enabled=True)


async def test_dedup_group_resolution_and_late_observations(failures):
    ledger, cfg, _ = failures
    now = time.time()
    first = _run("first", now - 3)
    assert sorted(
        await asyncio.gather(*[_record(ledger, cfg, first, _observation()) for _ in range(2)])
    ) == [False, True]
    assert await _record(ledger, cfg, _run("second", now - 2), _observation())
    assert await _record(ledger, cfg, _run("success", now - 1, "SUCCESS"))
    assert await _record(ledger, cfg, _run("late", now - 4), _observation())
    assert await _record(ledger, cfg, _run("late-new", now - 4), _observation(reason="PARSE"))
    assert await _record(ledger, cfg, _run("again", now), _observation())
    async with ledger.app.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    f"SELECT state, count_total, last_run_id, sample_message "
                    f"FROM {cfg.q('ops_failure_signature')} "
                    "ORDER BY count_total DESC"
                )
            )
        ).all()
        assert tuple(rows[0][:3]) == ("open", 4, "again")
        assert "synthetic-test-value" not in rows[0].sample_message
        assert tuple(rows[1][:3]) == ("resolved", 1, "late-new")
        assert (
            await conn.execute(
                text(f"SELECT run_id FROM {cfg.q('ops_alert_delivery')} ORDER BY created_at")
            )
        ).scalars().all() == ["first", "again"]


async def test_canceled_infra_and_transaction_rollback(failures):
    ledger, cfg, _ = failures
    now = time.time()
    assert await _record(ledger, cfg, _run("manual", now, "CANCELED"))
    assert await _record(
        ledger,
        cfg,
        _run("bounded", now, "CANCELED"),
        replace(_observation(reason="CANCELED"), canceled_by_max_runtime=True),
    )
    assert await _record(ledger, cfg, _run("worker1", now), _observation(reason="START_TIMEOUT"))
    assert await _record(
        ledger,
        cfg,
        _run("worker2", now + 1, job="other"),
        _observation(job="other", reason="START_TIMEOUT"),
    )
    assert await _record(ledger, cfg, _run("success", now + 2, "SUCCESS"))
    with pytest.raises(RuntimeError, match="rollback"):
        async with ledger.app.begin() as conn:
            await record_run_finished(conn, cfg, _run("reverted", now))
            raise RuntimeError("rollback")
    async with ledger.app.connect() as conn:
        assert (
            await conn.execute(
                text(
                    f"SELECT state, count_total FROM {cfg.q('ops_failure_signature')} "
                    "WHERE kind = 'infra'"
                )
            )
        ).one() == ("open", 2)
        assert (
            await conn.execute(
                text(f"SELECT run_id FROM {cfg.q('ops_alert_delivery')} ORDER BY run_id")
            )
        ).scalars().all() == ["bounded", "worker1"]
        assert (
            await conn.execute(
                text(f"SELECT count(*) FROM {cfg.q('ops_run_summary')} WHERE run_id = 'reverted'")
            )
        ).scalar_one() == 0
        assert (
            await conn.execute(
                text(f"SELECT count(*) FROM {cfg.q('ops_event')} WHERE topic = 'failure.signature'")
            )
        ).scalar_one() == 6


async def test_claim_lease_retry_cap_and_role_separation(failures):
    ledger, cfg, sweeper = failures
    await _record(ledger, cfg, _run("first", time.time()), _observation())
    table = cfg.q("ops_alert_delivery")

    async def claim():
        async with ledger.app.begin() as conn:
            return await claim_alerts(conn, cfg)

    async def expire():
        await _exec_all(
            ledger.admin, [f"UPDATE {table} SET next_attempt_at = now() - interval '1 second'"]
        )

    claims = await asyncio.gather(claim(), claim())
    [first] = [item for batch in claims for item in batch]
    assert first.attempt == 1
    await expire()
    [second] = await claim()
    async with ledger.app.begin() as conn:
        assert not await finish_alert(conn, cfg, first, error_code=None)
        assert await finish_alert(conn, cfg, second, error_code="TELEGRAM_HTTP_503")
        retry_at = (
            await conn.execute(text(f"SELECT next_attempt_at - now() FROM {table}"))
        ).scalar_one()
        assert 590 <= retry_at.total_seconds() <= 600
    for attempt in (3, 4, 5):
        await expire()
        [leased] = await claim()
        assert leased.attempt == attempt
    await expire()
    assert await claim() == []
    async with ledger.app.connect() as conn:
        assert (
            await conn.execute(text(f"SELECT status, error_code, next_attempt_at FROM {table}"))
        ).one() == ("failed", "DELIVERY_LEASE_EXPIRED", None)
        assert (
            await conn.execute(
                text(
                    f"SELECT data #>> '{{delivery,error_code}}' FROM {cfg.q('ops_event')} "
                    "WHERE topic = 'failure.signature' ORDER BY seq DESC LIMIT 1"
                )
            )
        ).scalar_one() == "DELIVERY_LEASE_EXPIRED"
    with pytest.raises(ProgrammingError, match="permission denied"):
        await _exec_all(ledger.app, [f"DELETE FROM {table}"])
    with pytest.raises(ProgrammingError, match="permission denied"):
        await _exec_all(sweeper, [f"UPDATE {table} SET status = 'sent'"])
    await _exec_all(sweeper, [f"DELETE FROM {table}"])
    await _exec_all(ledger.admin, failure_store_downgrade_sql(cfg), role=ledger.owner)
    async with ledger.app.connect() as conn:
        assert (
            await conn.execute(text(f"SELECT count(*) FROM {cfg.q('ops_event')}"))
        ).scalar_one() == 3


async def test_older_failure_after_two_successes_stays_resolved(failures):
    ledger, cfg, _ = failures
    now = time.time()
    first = replace(_observation(), sample_message="sample" + chr(0) + " value")
    await _record(ledger, cfg, _run("first-null", now - 4), first)
    await _record(ledger, cfg, _run("success-first", now - 3, "SUCCESS"))
    await _record(ledger, cfg, _run("success-latest", now - 1, "SUCCESS"))
    # 실행 요약 보존 기간이 끝나도 묶음에는 마지막 성공 시각이 남는다.
    await _exec_all(ledger.admin, [f"DELETE FROM {cfg.q('ops_run_summary')}"])
    await _record(ledger, cfg, _run("late-failure", now - 2), _observation())
    async with ledger.app.connect() as conn:
        assert (
            await conn.execute(
                text(f"SELECT state, count_total FROM {cfg.q('ops_failure_signature')}")
            )
        ).one() == ("resolved", 2)
        assert (
            await conn.execute(text(f"SELECT run_id FROM {cfg.q('ops_alert_delivery')}"))
        ).scalars().all() == ["first-null"]


async def test_locked_expired_alert_does_not_block_another_signature(failures):
    ledger, cfg, _ = failures
    now = time.time()
    await _record(ledger, cfg, _run("held", now), _observation())
    await _record(ledger, cfg, _run("available", now, job="other"), _observation(job="other"))
    delivery = cfg.q("ops_alert_delivery")
    await _exec_all(
        ledger.admin,
        [f"UPDATE {delivery} SET attempts = 5, next_attempt_at = now() WHERE run_id = 'held'"],
    )
    async with ledger.app.begin() as held:
        await held.execute(text(f"SELECT 1 FROM {delivery} WHERE run_id = 'held' FOR UPDATE"))
        async with ledger.app.begin() as other:
            await other.exec_driver_sql("SET LOCAL lock_timeout = '100ms'")
            [claim] = await claim_alerts(other, cfg)
            assert claim.run_id == "available"


def test_failure_store_rejects_shared_role():
    from kortravelcommon.ops.events import LedgerConfig

    with pytest.raises(ValueError, match="역할"):
        failure_store_upgrade_sql(
            LedgerConfig(namespace_key=1, runtime_roles=("shared",), maintenance_roles=("shared",))
        )


@pytest.mark.parametrize("delivery_first", [False, True])
@pytest.mark.parametrize("retry", [False, True])
async def test_signature_commit_order(failures, delivery_first, retry):
    ledger, cfg, _ = failures
    now = time.time()
    await _record(ledger, cfg, _run("one", now - 2), _observation())
    async with ledger.app.begin() as conn:
        [alert] = await claim_alerts(conn, cfg)

    if retry:
        async with ledger.app.begin() as conn:
            assert await finish_alert(conn, cfg, alert, error_code="TELEGRAM_HTTP_503")
        await _exec_all(ledger.admin, [
            f"UPDATE {cfg.q('ops_alert_delivery')} SET next_attempt_at = now()"
        ])
        async with ledger.app.begin() as conn:
            [alert] = await claim_alerts(conn, cfg)
            assert alert.attempt == 2

    async def deliver(conn):
        assert await finish_alert(conn, cfg, alert, error_code=None)

    async def observe(conn):
        assert await record_run_finished(
            conn, cfg, _run("two", now), failure=_observation(), alerts_enabled=True
        )

    first, second = (deliver, observe) if delivery_first else (observe, deliver)
    async with ledger.app.connect() as other:
        pid = await other.scalar(text("SELECT pg_backend_pid()"))
        await other.commit()
        async with ledger.app.begin() as conn:
            await first(conn)
            task = asyncio.create_task(second(other))
            # 두 번째 쓰기가 잠금 대기 중이거나 이미 끝났을 때 첫 번째를 커밋한다.
            async with asyncio.timeout(5):
                while not task.done():
                    if await conn.scalar(
                        text("SELECT pg_backend_pid() = ANY(pg_blocking_pids(:pid))"), {"pid": pid}
                    ):
                        break
                    await asyncio.sleep(0.01)
        await asyncio.wait_for(task, 5)
        await other.commit()
        rows = (await other.execute(text(
            f"SELECT data FROM {cfg.q('ops_event')} WHERE topic = 'failure.signature' ORDER BY seq"
        ))).scalars().all()
    counts = [row["count_total"] for row in rows]
    assert counts == sorted(counts)
    assert counts[-2:] == [1 if delivery_first else 2, 2]
    assert rows[-1]["delivery"]["status"] == "sent"


async def test_expiration_skips_busy_signature_and_reads_committed_count(failures):
    ledger, cfg, _ = failures
    now = time.time()
    await _record(ledger, cfg, _run("one", now - 2), _observation())
    await _exec_all(ledger.admin, [
        f"UPDATE {cfg.q('ops_alert_delivery')} SET attempts = 5, next_attempt_at = now()"
    ])
    async with ledger.app.begin() as conn:
        await record_run_finished(conn, cfg, _run("two", now), failure=_observation())
        async with ledger.app.begin() as other:
            await other.exec_driver_sql("SET LOCAL lock_timeout = '200ms'")
            assert await claim_alerts(other, cfg) == []
            assert await other.scalar(
                text(f"SELECT status FROM {cfg.q('ops_alert_delivery')}")
            ) == "pending"
    async with ledger.app.begin() as conn:
        assert await claim_alerts(conn, cfg) == []
    async with ledger.app.connect() as conn:
        last = await conn.scalar(
            text(f"SELECT data FROM {cfg.q('ops_event')} ORDER BY seq DESC LIMIT 1")
        )
        assert last["delivery"]["status"] == "failed"
        assert last["count_total"] == 2
