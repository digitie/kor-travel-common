# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""outbox 값 검증·DDL·Telegram 전송기 단위 시험(DB 없음)."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from kortravelcommon.ops.events import LedgerConfig
from kortravelcommon.ops.outbox import (
    ClaimedMessage,
    OutboxMessage,
    RateLimit,
    SendLimits,
    SendOutcome,
    TelegramDestination,
    TelegramOutboxSender,
    outbox_upgrade_sql,
    telegram_send_message,
)

BOT = "123456789:fake_" + "a" * 30


def test_message_validation():
    OutboxMessage("telegram", "user:1", "trip.created", {"text": "x"})
    with pytest.raises(ValueError):
        OutboxMessage("Telegram", "user:1", "c", {})
    with pytest.raises(ValueError):
        OutboxMessage("telegram", "", "c", {})
    with pytest.raises(ValueError):
        OutboxMessage("telegram", "r", "C!", {})
    with pytest.raises(ValueError):
        OutboxMessage("telegram", "r", "c", {}, not_before=datetime(2026, 1, 1))
    now = datetime.now(UTC)
    with pytest.raises(ValueError):
        OutboxMessage("telegram", "r", "c", {}, not_before=now, expires_at=now)


def test_limits_and_outcome_validation():
    limits = SendLimits(retry_delays=(10, 20))
    assert [limits.retry_delay(n) for n in (1, 2, 3, 9)] == [10, 20, 20, 20]
    for bad in (
        {"batch": 0}, {"lease": timedelta(0)}, {"retry_delays": ()}, {"max_attempts": 21},
        {"lock_key": 2**31}, {"per_recipient": (RateLimit(1, timedelta(seconds=1)),) * 5},
    ):
        with pytest.raises(ValueError):
            SendLimits(**bad)
    with pytest.raises(ValueError):
        RateLimit(0, timedelta(seconds=1))
    with pytest.raises(ValueError):
        RateLimit(1, timedelta(days=2))
    with pytest.raises(ValueError):
        SendOutcome(error_code="bad code")
    with pytest.raises(ValueError):
        SendOutcome(retry_after=3)
    with pytest.raises(ValueError):
        SendOutcome(error_code="X", retry_after=float("inf"))
    with pytest.raises(ValueError):
        SendOutcome(skipped=True, permanent=True)


def test_upgrade_sql_grants_and_role_separation():
    cfg = LedgerConfig(namespace_key=7, runtime_roles=("rt",), maintenance_roles=("mt",))
    sql = "\n".join(outbox_upgrade_sql(cfg))
    assert "CREATE TABLE ops.ops_outbox" in sql
    assert 'GRANT SELECT, INSERT ON TABLE ops.ops_outbox TO "rt"' in sql
    assert 'GRANT SELECT, DELETE ON TABLE ops.ops_outbox TO "mt"' in sql
    assert "DELETE ON TABLE ops.ops_outbox TO \"rt\"" not in sql
    with pytest.raises(ValueError):
        outbox_upgrade_sql(LedgerConfig(namespace_key=7, runtime_roles=("a",),
                                        maintenance_roles=("a",)))


def _claimed():
    return ClaimedMessage(uuid.uuid4(), "telegram", "chat:-1", "c", {"text": "hi"}, 1,
                          uuid.uuid4())


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (200, {"ok": True}, SendOutcome()),
        (429, {"ok": False, "parameters": {"retry_after": 17}},
         SendOutcome(error_code="TELEGRAM_RATE_LIMITED", retry_after=17.0)),
        (429, {"ok": False}, SendOutcome(error_code="TELEGRAM_RATE_LIMITED")),
        (403, {"ok": False}, SendOutcome(error_code="TELEGRAM_FORBIDDEN", permanent=True)),
        (400, {"ok": False}, SendOutcome(error_code="TELEGRAM_BAD_REQUEST", permanent=True)),
        (502, {}, SendOutcome(error_code="TELEGRAM_HTTP_502")),
        (200, {"ok": False}, SendOutcome(error_code="TELEGRAM_REJECTED", permanent=True)),
        (302, {}, SendOutcome(error_code="TELEGRAM_HTTP_302")),
    ],
)
async def test_telegram_send_outcomes(status, body, expected):
    def handler(request):
        assert request.url.host == "api.telegram.org"
        return httpx.Response(status, json=body, headers={"location": "https://x.invalid"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        outcome = await telegram_send_message(client, bot_key=BOT, chat_id="-1", text="t")
    assert outcome == expected


@pytest.mark.anyio
async def test_telegram_network_error_is_retryable_and_hooks_rejected(caplog):
    def boom(request):
        raise httpx.ConnectError("down", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(boom)) as client:
        with caplog.at_level(logging.INFO, logger="httpx"):
            outcome = await telegram_send_message(client, bot_key=BOT, chat_id="-1", text="t")
    assert outcome == SendOutcome(error_code="TELEGRAM_NETWORK")
    assert BOT not in caplog.text

    async def hook(_):
        pytest.fail("hook에 봇 경로가 전달되었습니다.")

    async with httpx.AsyncClient(event_hooks={"request": [hook]}) as client:
        outcome = await telegram_send_message(client, bot_key=BOT, chat_id="-1", text="t")
    assert outcome == SendOutcome(error_code="TELEGRAM_CLIENT_HOOKS", permanent=True)


def test_destination_validation_hides_token():
    destination = TelegramDestination(BOT, "-1", "hi")
    assert BOT not in repr(destination)
    with pytest.raises(ValueError):
        TelegramDestination("bad", "-1", "hi")
    with pytest.raises(ValueError):
        TelegramDestination(BOT, "-1", "x" * 4097)


@pytest.mark.anyio
async def test_bad_token_never_sent():
    def handler(request):
        pytest.fail("잘못된 토큰으로 요청했습니다.")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        outcome = await telegram_send_message(client, bot_key="1:short", chat_id="-1", text="t")
    assert outcome == SendOutcome(error_code="TELEGRAM_BAD_TOKEN", permanent=True)


@pytest.mark.anyio
async def test_sender_resolves_destination_and_skips():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    async def resolve(message):
        if message.payload.get("text") == "none":
            return None
        if message.payload.get("text") == "long":
            return TelegramDestination(BOT, "-1", "x" * 5000)
        if message.payload.get("text") == "expired":
            return SendOutcome(skipped=True, error_code="SCHEDULE_EXPIRED")
        return TelegramDestination(BOT, "-100", message.payload["text"], thread_id=5)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        sender = TelegramOutboxSender(client, resolve)
        assert await sender(_claimed()) == SendOutcome()
        skipped = ClaimedMessage(uuid.uuid4(), "telegram", "r", "c", {"text": "none"}, 1,
                                 uuid.uuid4())
        assert await sender(skipped) == SendOutcome(skipped=True, error_code="NO_DESTINATION")
        expired = ClaimedMessage(uuid.uuid4(), "telegram", "r", "c", {"text": "expired"}, 1,
                                 uuid.uuid4())
        assert await sender(expired) == SendOutcome(skipped=True, error_code="SCHEDULE_EXPIRED")
        long = ClaimedMessage(uuid.uuid4(), "telegram", "r", "c", {"text": "long"}, 1,
                              uuid.uuid4())
        assert await sender(long) == SendOutcome(error_code="TELEGRAM_BAD_DESTINATION",
                                                 permanent=True)
    assert sent == [{"chat_id": "-100", "text": "hi", "disable_web_page_preview": True,
                     "message_thread_id": 5}]


@pytest.mark.anyio
async def test_sender_api_base():
    urls = []

    def handler(request):
        urls.append((request.url.host, request.url.path))
        return httpx.Response(200, json={"ok": True})

    async def resolve(message):
        return TelegramDestination(BOT, "-1", "hi")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        sender = TelegramOutboxSender(client, resolve, api_base="http://bot-api.example.test:8081")
        assert await sender(_claimed()) == SendOutcome()
    assert urls == [("bot-api.example.test", f"/bot{BOT}/sendMessage")]
    with pytest.raises(ValueError):
        TelegramOutboxSender(httpx.AsyncClient(), resolve, api_base="https://x.test/?k=1")
