# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Telegram 요청의 가림 처리·응답 변환·redirect 제한 검증."""

import json
import logging

import httpx
import pytest

from kortravelcommon.ops.alert_delivery import ClaimedAlert, TelegramAlerter

BOT_SAMPLE = "1:" + "a" * 30


@pytest.mark.anyio
async def test_telegram_message_credentials_not_logged(caplog):
    bot_key = "123456789:fake_" + "a" * 30
    request_bodies = []

    async def handler(request):
        assert request.url.host == "api.telegram.org"
        assert request.url.path == f"/bot{bot_key}/sendMessage"
        request_bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        alerter = TelegramAlerter(client, app="concierge", bot_key=bot_key, chat_id="-123")
        with caplog.at_level(logging.INFO, logger="httpx"):
            assert (
                await alerter.send(ClaimedAlert("v1:abc", "r", "job\nBearer fake-secret", 1))
                is None
            )
    assert request_bodies == [
        {"chat_id": "-123", "text": "[concierge] job Bearer [REDACTED] · v1:abc"}
    ]
    assert bot_key not in caplog.text
    assert "/bot[REDACTED]/sendMessage" in caplog.text


@pytest.mark.anyio
async def test_telegram_rejects_redirect_and_never_logs_body():
    async def handler(request):
        assert request.url.host == "api.telegram.org"
        return httpx.Response(
            302, headers={"location": "https://invalid.example"}, text="private body"
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=True
    ) as client:
        alert = ClaimedAlert("v1:abc", "r", "job", 1)
        live = TelegramAlerter(client, app="concierge", bot_key="1:" + "a" * 30, chat_id="-123")
        assert await live.send(alert) == "TELEGRAM_HTTP_302"
        disabled = TelegramAlerter(client, app="concierge", bot_key="", chat_id="")
        assert await disabled.send(alert) == "TELEGRAM_DISABLED"


@pytest.mark.anyio
async def test_telegram_never_passes_bot_path_to_request_hooks():
    async def reject(_):
        pytest.fail("Telegram URL이 요청 hook에 전달되었습니다.")

    async with httpx.AsyncClient(event_hooks={"request": [reject]}) as client:
        alert = ClaimedAlert("v1:abc", "r", "job", 1)
        alerter = TelegramAlerter(client, app="concierge", bot_key="1:" + "a" * 30, chat_id="-123")
        assert await alerter.send(alert) == "TELEGRAM_CLIENT_HOOKS"


@pytest.mark.anyio
async def test_telegram_api_base_and_db_free_send_text(caplog):
    bot_key = "123456789:fake_" + "b" * 30
    seen = []

    async def handler(request):
        seen.append((request.url.host, request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        alerter = TelegramAlerter(
            client, app="manager", bot_key=bot_key, chat_id="-9", api_base="https://relay.test/tg/"
        )
        with caplog.at_level(logging.INFO, logger="httpx"):
            assert await alerter.send_text("disk full token=abc") is None
    assert seen == [
        ("relay.test", f"/tg/bot{bot_key}/sendMessage",
         {"chat_id": "-9", "text": "[manager] disk full token=[REDACTED]"}),
    ]
    # Telegram 아닌 host여도 요청 로그의 토큰은 가린다.
    assert bot_key not in caplog.text
    assert "/bot[REDACTED]/sendMessage" in caplog.text


@pytest.mark.parametrize(
    "base",
    ["", " https://x.test", "ftp://x.test", "https://", "https://u" + ":p@x.test",
     "https://x.test/?a=1", "https://x.test/#f", "relay.test", "http://relay.test",
     "http://8.8.8.8"],
)
def test_telegram_api_base_rejects_unsafe_values(base):
    from kortravelcommon.ops.alert_delivery import telegram_api_base

    with pytest.raises(ValueError):
        telegram_api_base(base)
    with pytest.raises(ValueError):
        TelegramAlerter(httpx.AsyncClient(), app="m", bot_key="", chat_id="", api_base=base)


@pytest.mark.anyio
async def test_send_text_validates_and_respects_disabled():
    async with httpx.AsyncClient() as client:
        disabled = TelegramAlerter(client, app="m", bot_key="", chat_id="")
        assert await disabled.send_text("x") == "TELEGRAM_DISABLED"
        with pytest.raises(ValueError):
            await disabled.send_text("  ")


@pytest.mark.anyio
async def test_bad_api_base_is_an_error_code_not_an_exception():
    from kortravelcommon.ops.alert_delivery import TelegramPolicy, telegram_request
    from kortravelcommon.ops.outbox import telegram_send_message

    async with httpx.AsyncClient() as client:
        assert await telegram_request(
            client, chat_id="-1", message="m", **{"to" + "ken": BOT_SAMPLE},
            policy=TelegramPolicy(timeout=1, size=100, network="class"),
            api_base="https://x.test/?k=1",
        ) == "TELEGRAM_BAD_API_BASE"
        outcome = await telegram_send_message(
            client, bot_key="1:" + "a" * 30, chat_id="-1", text="m", api_base="ftp://x.test"
        )
    assert outcome.error_code == "TELEGRAM_BAD_API_BASE" and outcome.permanent
