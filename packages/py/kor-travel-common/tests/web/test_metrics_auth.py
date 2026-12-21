# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""지표 전용 Bearer 의존성: fail-closed, 상수 시간 비교, 토큰 비노출."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from kortravelcommon.web import metrics_auth  # noqa: E402
from kortravelcommon.web.metrics_auth import (  # noqa: E402
    bearer_metrics_dependency,
    is_usable_metrics_token,
    require_usable_metrics_token,
)

GOOD = "m" * 40


def _client(token) -> TestClient:
    app = FastAPI()

    @app.get("/metrics", dependencies=[Depends(bearer_metrics_dependency(token))])
    def metrics() -> str:
        return "ok"

    return TestClient(app)


def test_accepts_only_the_exact_bearer_token():
    client = _client(GOOD)
    assert client.get("/metrics", headers={"Authorization": f"Bearer {GOOD}"}).status_code == 200
    assert client.get("/metrics", headers={"Authorization": f"bearer {GOOD}"}).status_code == 200
    for header in (f"Bearer {GOOD}x", f"Bearer {GOOD[:-1]}", "Bearer ", "Basic " + GOOD, GOOD, ""):
        response = client.get("/metrics", headers={"Authorization": header} if header else {})
        assert response.status_code == 401, header
        assert response.headers["www-authenticate"] == "Bearer"
        assert GOOD not in response.text


@pytest.mark.parametrize("token", [None, "", "short", "m" * 31, " " + "m" * 40, "토" * 40, "m" * 20 + " " + "m" * 20])
def test_unusable_configured_token_fails_closed_even_with_a_matching_header(token):
    client = _client(token)
    attempts = [{}] + ([{"Authorization": f"Bearer {token}"}] if str(token).isascii() else [])
    for headers in attempts:
        assert client.get("/metrics", headers=headers).status_code == 404


def test_token_is_read_per_request_and_min_length_is_configurable():
    current = {"value": None}
    app = FastAPI()

    @app.get("/m", dependencies=[Depends(bearer_metrics_dependency(lambda: current["value"], min_length=8))])
    def metrics() -> str:
        return "ok"

    client = TestClient(app)
    assert client.get("/m").status_code == 404
    current["value"] = "abcd1234"
    assert client.get("/m", headers={"Authorization": "Bearer abcd1234"}).status_code == 200
    current["value"] = "abc"
    assert client.get("/m", headers={"Authorization": "Bearer abc"}).status_code == 404


def test_disabled_status_is_configurable():
    app = FastAPI()

    @app.get("/m", dependencies=[Depends(bearer_metrics_dependency(None, disabled_status=403))])
    def metrics() -> str:
        return "ok"

    assert TestClient(app).get("/m").status_code == 403


def test_comparison_is_constant_time_helper(monkeypatch):
    calls = []
    real = metrics_auth.constant_time_equal

    def spy(actual, expected):
        calls.append((actual, expected))
        return real(actual, expected)

    monkeypatch.setattr(metrics_auth, "constant_time_equal", spy)
    _client(GOOD).get("/metrics", headers={"Authorization": "Bearer nope"})
    assert calls == [("nope", GOOD)]


def test_startup_validation_never_echoes_the_value():
    assert is_usable_metrics_token(GOOD) and not is_usable_metrics_token(None)
    assert require_usable_metrics_token(GOOD) == GOOD
    with pytest.raises(ValueError) as raised:
        require_usable_metrics_token("secret-but-short", name="TRANSPORT_METRICS_TOKEN")
    assert "secret-but-short" not in str(raised.value)
    assert "TRANSPORT_METRICS_TOKEN" in str(raised.value)


@pytest.mark.parametrize("other", ["Bearer wrong", f"Bearer {GOOD}"])
def test_duplicate_authorization_never_chooses_the_first_value(other):
    client = _client(GOOD)
    for values in [(f"Bearer {GOOD}", other), (other, f"Bearer {GOOD}")]:
        response = client.get("/metrics", headers=[("Authorization", v) for v in values])
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert GOOD not in response.text


def test_bearer_comparison_does_not_choose_fallback_or_normalize_control_characters():
    from starlette.requests import Request

    def matches(value):
        headers = [(b"authorization", value), (b"x-metrics-token", GOOD.encode())]
        return metrics_auth.matches_metrics_bearer(Request({"type": "http", "headers": headers}), GOOD)

    assert matches(b"bEaReR  " + GOOD.encode() + b"\t")
    assert not matches(b"Basic " + GOOD.encode())
    for suffix in (b"\xa0", b"\n", b"\r", b"\x00", b",Bearer invalid"):
        assert not matches(b"Bearer " + GOOD.encode() + suffix)


def test_configurable_length_does_not_enable_empty_credentials():
    assert not is_usable_metrics_token("", min_length=0)
    assert not is_usable_metrics_token("", min_length=-1)


def test_direct_comparison_and_dependency_share_configured_minimum():
    from starlette.requests import Request

    request = Request({"type": "http", "headers": [(b"authorization", b"Bearer short")]})
    assert not metrics_auth.matches_metrics_bearer(request, None)
    assert not metrics_auth.matches_metrics_bearer(request, "short")
    assert metrics_auth.matches_metrics_bearer(request, "short", min_length=5)
