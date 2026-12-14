# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""서명 정책 경계·선점 커밋·전송 실패·이전 회차 결과를 외부 연결 없이 검증한다."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from kortravelcommon.ops.alert_delivery import TelegramPolicy, telegram_request
from kortravelcommon.ops.events import LedgerConfig
from kortravelcommon.ops.failure_processor import DeliveryResult, process_alerts, transition
from kortravelcommon.ops.grouped_alerts import queue_group_alert, sweep_groups

NOW = datetime(2026, 12, 14, tzinfo=UTC)
HOUR = timedelta(hours=1)


@pytest.mark.parametrize(
    "state,options,expected",
    [
        (None, {}, ("open", True)),
        ("open", {"strict_window": True}, ("open", False)),
        ("open", {}, ("open", True)),
        ("open", {"repeat_open": False}, ("open", False)),
        ("open", {"repeat_open": False, "reminder": HOUR}, ("open", True)),
        ("acked", {"reopened": True}, ("acked", False)),
        ("muted", {"mute_until": NOW}, ("open", True)),
        ("open", {"mute_until": NOW + HOUR}, ("muted", False)),
        ("resolved", {"superseded": True}, ("resolved", False)),
        ("resolved", {"strict_window": True, "reopened": True}, ("open", True)),
    ],
)
def test_transition(state, options, expected):
    change = transition(state, now=NOW, last_alert=NOW - HOUR, manual=False, **options)
    assert (change.state, change.alert) == expected
    assert not transition(state, now=NOW, last_alert=None, manual=True, **options).alert


def test_retry_schedule():
    failed = DeliveryResult("HTTP_429")
    assert [failed.retry_after(i, 5) for i in range(1, 6)] == [
        timedelta(minutes=5), timedelta(minutes=10), timedelta(minutes=20),
        timedelta(minutes=40), None,
    ]
    assert failed.retry_after(6, 7) == HOUR
    assert DeliveryResult(None).retry_after(1, 5) is None


class Engine:
    def __init__(self):
        self.commits = 0
        self.active = False
        self.execute = AsyncMock()

    @asynccontextmanager
    async def begin(self):
        assert not self.active
        self.active = True
        try:
            yield self
            self.commits += 1
        finally:
            self.active = False


@pytest.mark.anyio
async def test_claim_commit_required_and_stop_leaves_rest_to_lease():
    engine = Engine()
    send = AsyncMock(return_value="HTTP_429")
    finish = AsyncMock(return_value=True)
    claim = AsyncMock(return_value=["first", "second"])
    with pytest.raises(RuntimeError, match="commit"):
        @asynccontextmanager
        async def broken():
            yield engine
            raise RuntimeError("commit")

        await process_alerts(SimpleNamespace(begin=broken), claim, send, finish)
    send.assert_not_awaited()
    results = await process_alerts(
        engine, claim, send, finish, stopping=lambda: engine.commits >= 2,
    )
    assert results == [DeliveryResult("HTTP_429")]
    finish.assert_awaited_once_with(engine, "first", results[0])
    send.assert_awaited_once_with("first")


@pytest.mark.anyio
@pytest.mark.parametrize("schema,updated", [("ops", 1), ("ops_console", 0)])
async def test_group_attempt_guard_and_commit_before_io(schema, updated):
    engine = Engine()
    cfg = LedgerConfig(namespace_key=1, schema=schema)
    row = dict(
        delivery_id=4, attempts=2, run_id="r", signature="v1:abc", count_total=3,
        components={"failure_reason": "STEP_FAILURE"}, job_keys=["location:sync"],
    )
    engine.execute.side_effect = [
        None, SimpleNamespace(mappings=lambda: [row]), None, SimpleNamespace(rowcount=updated),
    ]

    async def send(alert):
        assert engine.commits == 1 and not engine.active
        assert alert.attempt == 3
        assert alert.message == "[app] sync · v1:abc\nSTEP_FAILURE\nrun r · 누적 3회"
        return None

    count = await sweep_groups(
        engine, cfg, send, app="app", limit=1, maximum=5, base=timedelta(minutes=5), cap=HOUR,
    )
    assert count == updated
    expire, select, reserve, finish = engine.execute.await_args_list
    assert "DELIVERY_LEASE_EXPIRED" in str(expire.args[0])
    assert f"{schema}.ops_alert_delivery" in str(select.args[0])
    assert "SKIP LOCKED" in str(select.args[0])
    assert reserve.args[1]["delay"] == timedelta(minutes=20)
    assert "attempts = :attempt" in str(finish.args[0])
    assert finish.args[1]["attempt"] == 3


@pytest.mark.anyio
@pytest.mark.parametrize(
    "signature,enabled,status,writes",
    [("infra:test", True, "suppressed", 1), ("v1:abc", False, "disabled", 1),
     ("v1:abc", True, "pending", 2), ("CANCELED:manual:x", True, "disabled", 0)],
)
async def test_group_storage_policy(signature, enabled, status, writes):
    db = Engine()
    result = await queue_group_alert(
        db, LedgerConfig(namespace_key=1), signature=signature, run_id="r", now=NOW,
        muted=False, acked=False, reopened=False, last_alert=None, enabled=enabled,
        coalesce=HOUR, ttl=timedelta(minutes=5),
    )
    assert result == status and db.execute.await_count == writes


@pytest.mark.anyio
@pytest.mark.parametrize(
    "policy,expected",
    [
        (TelegramPolicy(5, 16384, "upper", status_only=True), None),
        (TelegramPolicy(5, 16384, "upper", rejected="TELEGRAM_ERROR"), "TELEGRAM_ERROR"),
        (TelegramPolicy(10, 65536, "class", rejected="TELEGRAM_NOT_OK"), "TELEGRAM_NOT_OK"),
        (TelegramPolicy(5, 65536, "TELEGRAM_UNAVAILABLE"), "TELEGRAM_REJECTED"),
    ],
)
async def test_telegram_response_contracts(policy, expected):
    bot = "1:abc"
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"ok": False}))
    async with httpx.AsyncClient(transport=transport) as client:
        assert await telegram_request(
            client, token=bot, chat_id="-1", message="fixture", policy=policy,
        ) == expected


@pytest.mark.anyio
@pytest.mark.parametrize("schema", ["ops", "ops_console"])
async def test_group_final_lease_expiry_fences_late_success(schema):
    from sqlalchemy import create_engine, text

    cfg = LedgerConfig(namespace_key=1, schema=schema)
    engine = create_engine("sqlite://")
    clock = 100
    with engine.begin() as conn:
        conn.connection.create_function("now", 0, lambda: clock)
        conn.execute(text(f"ATTACH ':memory:' AS {schema}"))
        conn.execute(text(f"""CREATE TABLE {schema}.ops_alert_delivery (
            delivery_id INTEGER, run_id TEXT, channel TEXT, signature TEXT, status TEXT,
            attempts INTEGER, next_attempt_at INTEGER, error_code TEXT, sent_at INTEGER
        )"""))
        conn.execute(text(f"""CREATE TABLE {schema}.ops_failure_signature (
            signature TEXT, components TEXT, job_keys TEXT, count_total INTEGER
        )"""))
        conn.execute(text(f"""INSERT INTO {schema}.ops_failure_signature
            VALUES ('sig', NULL, NULL, 1)"""))
        conn.execute(text(f"""INSERT INTO {schema}.ops_alert_delivery VALUES
            (1, 'r1', 'telegram', 'sig', 'failed', 4, 99, 'HTTP_429', NULL),
            (2, 'r2', 'telegram', 'sig', 'failed', 5, 99, 'HTTP_403', NULL),
            (3, 'r3', 'telegram', 'sig', 'sent', 5, 99, NULL, 95)"""))

    @asynccontextmanager
    async def begin():
        with engine.begin() as db:
            async def execute(statement, params):
                # PostgreSQL 행 잠금 구문과 interval만 메모리 DB에 맞춘다.
                sql = str(statement).replace(" FOR UPDATE SKIP LOCKED", "")
                sql = sql.replace(" FOR UPDATE OF a SKIP LOCKED", "")
                if "delay" in params:
                    params = {**params, "delay": params["delay"].total_seconds()}
                return db.execute(text(sql), params)

            yield SimpleNamespace(execute=execute)

    def state():
        with engine.connect() as db:
            return db.execute(text(f"""SELECT status, attempts, error_code, next_attempt_at
                FROM {schema}.ops_alert_delivery ORDER BY delivery_id""")).all()

    async def sweep(send):
        return await sweep_groups(
            SimpleNamespace(begin=begin), cfg, send, app="app", limit=5, maximum=5,
            base=timedelta(minutes=5), cap=HOUR,
        )

    async def late_success(alert):
        nonlocal clock
        assert alert.attempt == 5
        assert state()[0] == ("pending", 5, None, 3700)
        other = AsyncMock()
        clock = 3699
        assert await sweep(other) == 0
        assert state()[0][0] == "pending"
        clock = 3700
        assert await sweep(other) == 0
        other.assert_not_awaited()
        return None

    assert await sweep(late_success) == 0
    assert state() == [
        ("failed", 5, "DELIVERY_LEASE_EXPIRED", None),
        ("failed", 5, "HTTP_403", 99),
        ("sent", 5, None, 99),
    ]
    engine.dispose()
