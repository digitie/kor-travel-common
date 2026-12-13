# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Telegram 요청의 가림 처리·응답 변환·redirect 제한 검증."""

import json
import logging

import httpx
import pytest

from kortravelcommon.ops.alert_delivery import ClaimedAlert, TelegramAlerter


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
