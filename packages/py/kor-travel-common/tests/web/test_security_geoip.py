# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""보안 헤더, client IP 해석, 국내 IP 게이트."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI, WebSocket  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from kortravelcommon.web.client_ip import (  # noqa: E402
    client_ip_from_forwarded,
    is_open_path,
    parse_ip,
    parse_networks,
)
from kortravelcommon.web.geoip import GeoIpGateMiddleware, classify_ip  # noqa: E402
from kortravelcommon.web.security_headers import (  # noqa: E402
    SecurityHeadersMiddleware,
    apply_security_headers,
)


def _headers_app(**kwargs) -> FastAPI:
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware, **kwargs)

    @app.get("/v1/x")
    async def x() -> JSONResponse:
        return JSONResponse({}, headers={"X-Frame-Options": "SAMEORIGIN"})

    return app


def test_security_headers_setdefault_csp_bypass_and_hsts() -> None:
    client = TestClient(_headers_app(extra={"Permissions-Policy": "geolocation=(self)"}))
    response = client.get("/v1/x")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "SAMEORIGIN"
    assert response.headers["permissions-policy"] == "geolocation=(self)"
    assert response.headers["content-security-policy"].startswith("default-src 'none'")
    assert "strict-transport-security" not in response.headers
    assert "content-security-policy" not in client.get("/docs").headers
    spoofed = client.get("/v1/x", headers={"X-Forwarded-Proto": "https"})
    assert "strict-transport-security" not in spoofed.headers
    secure = TestClient(_headers_app(), base_url="https://testserver").get("/v1/x")
    assert "strict-transport-security" in secure.headers
    forced = TestClient(_headers_app(force_hsts=True)).get("/v1/x")
    assert "strict-transport-security" in forced.headers


def test_security_headers_when_app_omits_headers_key() -> None:
    async def bare(scope, receive, send) -> None:
        await send({"type": "http.response.start", "status": 200})
        await send({"type": "http.response.body", "body": b"ok"})

    response = TestClient(SecurityHeadersMiddleware(bare)).get("/x")
    assert response.status_code == 200 and response.headers["x-frame-options"] == "DENY"


def test_apply_security_headers_for_error_handler() -> None:
    response = JSONResponse({}, status_code=500)
    apply_security_headers(response, path="/v1/x", secure_transport=False)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in response.headers


TRUSTED = parse_networks(["198.51.100.0/24"])


@pytest.mark.parametrize(
    ("peer", "xff", "expected"),
    [
        ("203.0.113.9", "1.2.3.4", "203.0.113.9"),
        ("198.51.100.2", None, "198.51.100.2"),
        ("198.51.100.2", "6.6.6.6, 1.2.3.4", "1.2.3.4"),
        ("198.51.100.2", "1.2.3.4, 198.51.100.5", "1.2.3.4"),
        ("198.51.100.2", "6.6.6.6, garbage, 198.51.100.5", ""),
        ("::ffff:198.51.100.2", "1.2.3.4:51234, ::ffff:198.51.100.5", "1.2.3.4"),
        ("::ffff:203.0.113.9", "1.2.3.4", "203.0.113.9"),
        ("testclient", "1.2.3.4", "testclient"),
    ],
)
def test_client_ip_from_forwarded(peer: str, xff: str | None, expected: str) -> None:
    assert client_ip_from_forwarded(peer, xff, TRUSTED) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    # `@kor-travel/ui`의 admin-request 시험과 같은 표다.
    [
        ("203.0.113.9", "203.0.113.9"),
        (" 203.0.113.9:51234 ", "203.0.113.9"),
        ("2001:DB8:0:0:0:0:0:1", "2001:db8::1"),
        ("[2001:db8::1]", "2001:db8::1"),
        ("[2001:db8::1]:51234", "2001:db8::1"),
        ("2001:db8::2%eth0", "2001:db8::2"),
        ("::ffff:203.0.113.9", "203.0.113.9"),
        ("[::FFFF:cb00:7109]:80", "203.0.113.9"),
        ("::", "::"),
        ("::1", "::1"),
        ("1::", "1::"),
        ("1:2:3:4:5:6:7:8", "1:2:3:4:5:6:7:8"),
        *[(raw, None) for raw in (
            None, "", "unknown", "256.1.1.1", "1.2.3", "01.2.3.4", "1.2.3.4.", "1.2.3.4%eth0",
            "[1.2.3.4]", "[::1", "[::1]x", "1:2:3:4:5:6:7:8:9", "2001:db8::1/64",
            "::1]/@example.test[",
        )],
    ],
)
def test_parse_ip(raw: str | None, expected: str | None) -> None:
    ip = parse_ip(raw)
    assert (ip if ip is None else str(ip)) == expected


def test_parse_networks_and_open_path() -> None:
    assert parse_networks(["::ffff:198.51.100.0/120", "::/0"]) == parse_networks(
        ["198.51.100.0/24", "::/0"]
    )
    assert is_open_path("/v1/health/x", ["/v1/health"])
    assert not is_open_path("/v1/healthz", ["/v1/health"])
    assert not is_open_path("/v1/x", ["/"])
    with pytest.raises(ValueError):
        parse_networks(["not-a-cidr"])


class _Reader:
    def __init__(self, table: dict[str, str | None], *, fail: bool = False) -> None:
        self.table, self.fail = table, fail

    def country_code(self, ip: str) -> str | None:
        if self.fail:
            raise OSError("db")
        return self.table.get(ip)


@pytest.mark.parametrize(
    ("ip", "mode", "reader", "reason"),
    [
        ("1.2.3.4", "off", None, "gate_off"),
        ("bad", "strict", None, "invalid_client_ip"),
        ("192.0.2.1", "strict", None, "internal_ip"),
        ("1.2.3.4", "strict", None, "geoip_db_unavailable"),
        ("1.2.3.4", "strict", _Reader({"1.2.3.4": "KR"}), "kr_public_ip"),
        ("1.2.3.4", "strict", _Reader({"1.2.3.4": "US"}), "non_kr_public_ip"),
        ("1.2.3.4", "strict", _Reader({}, fail=True), "geoip_lookup_failed"),
        ("1.2.3.4", "permissive", _Reader({"1.2.3.4": "US"}), "permissive_non_kr"),
        ("1.2.3.4", "permissive", None, "permissive_geoip_unavailable"),
    ],
)
def test_classify_ip(ip, mode, reader, reason) -> None:
    assert classify_ip(ip, reader=reader, mode=mode).reason == reason


def test_classify_ip_lists_take_precedence() -> None:
    reader = _Reader({"1.2.3.4": "KR", "5.6.7.8": "US"})
    deny = parse_networks(["1.2.3.0/24", "192.0.2.0/24"])
    allow = parse_networks(["5.6.7.0/24"])
    denied = classify_ip("1.2.3.4", reader=reader, mode="strict", deny_cidrs=deny)
    assert denied.reason == "denylist"
    assert classify_ip("192.0.2.9", reader=reader, mode="strict", deny_cidrs=deny).reason == (
        "denylist"
    )
    assert classify_ip("5.6.7.8", reader=reader, mode="strict", allow_cidrs=allow).allowed


def _gate_app(**kwargs) -> tuple[FastAPI, list]:
    denied: list = []

    async def on_deny(scope, decision) -> None:
        denied.append((scope["type"], decision.reason))

    app = FastAPI()
    app.add_middleware(
        GeoIpGateMiddleware, reader=_Reader({"1.2.3.4": "KR", "8.8.8.8": "US"}),
        trusted_proxies=TRUSTED, open_paths=("/health",), on_deny=on_deny, **kwargs,
    )

    @app.get("/v1/x")
    async def x() -> dict:
        return {"ok": True}

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    @app.websocket("/ws")
    async def ws(socket: WebSocket) -> None:
        await socket.accept()
        await socket.send_text("hi")
        await socket.close()

    return app, denied


def test_geoip_gate_http_and_websocket() -> None:
    app, denied = _gate_app()
    client = TestClient(app, client=("198.51.100.2", 5000))
    assert client.get("/v1/x", headers={"x-forwarded-for": "1.2.3.4"}).status_code == 200
    response = client.get("/v1/x", headers={"x-forwarded-for": "8.8.8.8"})
    assert response.status_code == 403
    assert response.json()["code"] == "GEOIP_DENIED"
    assert response.json()["reason"] == "non_kr_public_ip"
    assert "8.8.8.8" not in response.text
    assert client.get("/health", headers={"x-forwarded-for": "8.8.8.8"}).status_code == 200
    with client.websocket_connect("/ws", headers={"x-forwarded-for": "1.2.3.4"}) as socket:
        assert socket.receive_text() == "hi"
    # starlette TestClient는 websocket.http.response 확장을 지원하면 403 거절 응답 예외를 낸다.
    with pytest.raises(Exception) as rejected:  # noqa: B017
        with client.websocket_connect("/ws", headers={"x-forwarded-for": "8.8.8.8"}) as socket:
            socket.receive_text()
    assert isinstance(rejected.value, WebSocketDisconnect) or (
        getattr(rejected.value, "status_code", None) == 403
    )
    assert denied == [("http", "non_kr_public_ip"), ("websocket", "non_kr_public_ip")]


def test_geoip_gate_on_deny_failure_still_denies() -> None:
    async def broken(scope, decision) -> None:
        raise RuntimeError("audit")

    app = FastAPI()
    app.add_middleware(GeoIpGateMiddleware, reader=None, on_deny=broken)

    @app.get("/v1/x")
    async def x() -> dict:
        return {}

    client = TestClient(app, client=("8.8.8.8", 5000))
    assert client.get("/v1/x").status_code == 403
