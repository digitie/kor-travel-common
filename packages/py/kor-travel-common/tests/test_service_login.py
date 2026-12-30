# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import asyncio
import secrets
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import URL

from kortravelcommon.service_login import google, install
from kortravelcommon.service_login.settings import Settings
from kortravelcommon.service_login.store import StoreUnavailable, _url


@pytest.mark.parametrize(
    "group,client,other", [("transport", "ev", "forest"), ("forest", "forest", "fuel")]
)
def test_no_configuration_keeps_host_available(monkeypatch, group, client, other):
    monkeypatch.delenv(group.upper() + "_MAP_AUTH_DATABASE_URL", raising=False)
    app = FastAPI()
    app.get("/health")(lambda: {"alive": True})
    install(app, group=group)
    with pytest.raises(ValueError):
        install(app, group=group)
    with TestClient(app) as browser:
        assert browser.get("/health").json() == {"alive": True}
        for name, status in ((client, 503), (other, 401)):
            response = browser.post(f"/map-auth/{name}/start", json={})
            assert response.status_code == status
            assert response.content == b""
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["referrer-policy"] == "no-referrer"
        assert browser.get("/auth/oauth/google/callback?state=invalid").status_code == 401


def test_service_secret_and_db_scope(monkeypatch):
    key = secrets.token_urlsafe()
    proof = secrets.token_urlsafe()
    db = URL.create("postgresql+asyncpg", "forest_auth", key, "localhost", database="forest_auth")
    for k, v in dict(
        GOOGLE_CLIENT_ID="id",
        GOOGLE_CLIENT_SECRET=key,
        PKCE_SECRET=proof,
        DATABASE_URL=db.render_as_string(hide_password=False),
    ).items():
        monkeypatch.setenv("TRANSPORT_MAP_AUTH_" + k, v)
    config = Settings.load("transport")
    assert key not in repr(config)
    with pytest.raises(StoreUnavailable):
        _url(config)
    assert config.redirect_uri("fuel").startswith("https://fuel-api.")
    assert config.target("ev").startswith("https://ev.")
    monkeypatch.setenv("TRANSPORT_MAP_AUTH_DOMAIN", "invalid.test/redirect")
    with pytest.raises(ValueError):
        Settings.load("transport")


@pytest.mark.parametrize(
    "verified,email",
    [
        (1, "user@example.com"),
        (False, "user@example.com"),
        (True, "bad"),
        (True, " user@example.com"),
    ],
)
def test_rejected_identity(verified, email):
    with pytest.raises(ValueError, match="invalid Google identity"):
        google.verified_identity(dict(sub="user", email=email, email_verified=verified))


@pytest.mark.parametrize("phase", ["token", "userinfo", "valid"])
def test_google_only_uses_pinned_endpoints(phase):
    visited = []
    key = secrets.token_urlsafe()
    value = secrets.token_urlsafe()

    def send(request):
        visited.append(request.url.host)
        if request.url.host == "oauth2.googleapis.com":
            assert parse_qs(request.content.decode())["code_verifier"] == ["proof"]
            if phase != "token":
                return httpx.Response(200, json={"access_token": value})
        else:
            assert request.headers["authorization"] == f"Bearer {value}"
            if phase == "valid":
                return httpx.Response(
                    200, json=dict(sub="id", email="test@example.com", email_verified=True)
                )
        return httpx.Response(307, headers={"location": "https://other.example.org/"})

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(send), follow_redirects=True
        ) as http:
            return await google.exchange_userinfo(
                client=http,
                code="grant",
                verifier="proof",
                client_id="client",
                client_secret=key,
                redirect_uri="https://example.org/return",
            )

    if phase == "valid":
        assert google.verified_identity(asyncio.run(run())).sub == "id"
    else:
        with pytest.raises(ValueError):
            asyncio.run(run())
    assert visited == ["oauth2.googleapis.com"] + (
        [] if phase == "token" else ["openidconnect.googleapis.com"]
    )
