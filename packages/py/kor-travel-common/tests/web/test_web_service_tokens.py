# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
from __future__ import annotations

import asyncio
import logging

import httpx
import pytest
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from kortravelcommon.ops.context import actor_var
from kortravelcommon.ops.request_id import RequestIdMiddleware
from kortravelcommon.ops.request_log import RequestLogMiddleware
from kortravelcommon.service_tokens import ServiceKey, ServiceTokenUsage
from kortravelcommon.web.callers import request_caller
from kortravelcommon.web.service_tokens import (
    default_rejection,
    hidden_rejection,
    service_token_dependency,
)

HEADER = "X-App-Service-Token"
OLD = "old-0123456789abcdef0123456789abcdef"
NEW = "new-fedcba9876543210fedcba9876543210"


def client(keys, *, peer="127.0.0.1", **options) -> TestClient:
    app = FastAPI()
    guard = service_token_dependency(keys, header=HEADER, **options)

    @app.get("/exports", dependencies=[Depends(guard)])
    async def exports(request: Request):
        caller = request_caller(request)
        return {"actor": getattr(request.state, "actor", None), "slot": caller and caller.slot}

    return TestClient(app, client=(peer, 1234))


def test_both_keys_pass_and_the_caller_is_recorded():
    http = client([ServiceKey("exports", OLD, NEW, actor="service:pinvi")])
    for value, slot in ((OLD, "current"), (NEW, "next")):
        response = http.get("/exports", headers={HEADER.lower(): value})
        assert response.json() == {"actor": "service:pinvi", "slot": slot}


@pytest.mark.parametrize(("on_reject", "expected"), [
    (default_rejection, {"none": 401, "wrong": 401, "twice": 401, "closed": 404, "peer": 404, "scope": 403}),
    (hidden_rejection, dict.fromkeys(("none", "wrong", "twice", "closed", "peer", "scope"), 404)),
])
def test_response_codes_stay_what_each_app_answers_today(on_reject, expected):
    keys = [ServiceKey("exports", OLD, scopes=["a:read"])]
    http = client(keys, on_reject=on_reject, networks=["127.0.0.0/8"])
    got = {
        "none": http.get("/exports"),
        "wrong": http.get("/exports", headers={HEADER: "wrong"}),
        "twice": http.get("/exports", headers=[(HEADER, OLD), (HEADER, OLD)]),
        "closed": client([ServiceKey("exports")], on_reject=on_reject).get("/exports", headers={HEADER: OLD}),
        "peer": client(keys, on_reject=on_reject, networks=["127.0.0.0/8"], peer="192.0.2.1").get(
            "/exports", headers={HEADER: OLD, "X-Forwarded-For": "127.0.0.1", "X-Real-IP": "127.0.0.1"}),
        "scope": client(keys, on_reject=on_reject, scope="a:write").get("/exports", headers={HEADER: OLD}),
    }
    assert {name: response.status_code for name, response in got.items()} == expected
    assert all(OLD not in response.text for response in got.values())


def test_hidden_rejection_looks_like_a_missing_route():
    http = client([ServiceKey("exports", OLD)], on_reject=hidden_rejection)
    assert http.get("/exports").content == http.get("/nothing-here").content


def test_app_can_keep_its_own_error_body():
    def mine(rejected):
        return HTTPException(401, {"code": "MINE", "reason": rejected.reason})

    body = client([ServiceKey("exports", OLD)], on_reject=mine).get("/exports").json()
    assert body == {"detail": {"code": "MINE", "reason": "missing"}}


def test_open_only_when_nothing_is_configured():
    assert client([ServiceKey("exports")], allow_unconfigured=True).get("/exports").status_code == 200
    # 값이 있는데 쓸 수 없으면 개발 설정이어도 열지 않는다.
    assert client([ServiceKey("exports", "short")], allow_unconfigured=True).get("/exports").status_code == 404
    assert client([ServiceKey("exports", OLD)], allow_unconfigured=True).get("/exports").status_code == 401


def test_settings_can_change_between_requests():
    state = {"key": None}
    http = client(lambda _request: [ServiceKey("exports", state["key"])], networks=lambda _r: ["127.0.0.1"])
    assert http.get("/exports", headers={HEADER: OLD}).status_code == 404
    state["key"] = OLD
    assert http.get("/exports", headers={HEADER: OLD}).status_code == 200


def test_networks_must_be_a_list():
    with pytest.raises(TypeError):
        service_token_dependency([], header=HEADER, networks="127.0.0.1")


def test_query_and_other_headers_are_not_read():
    http = client([ServiceKey("exports", OLD)])
    assert http.get(f"/exports?{HEADER}={OLD}&token={OLD}").status_code == 401
    assert http.get("/exports", headers={"Authorization": f"Bearer {OLD}"}).status_code == 401


def test_openapi_changes_only_when_named():
    plain = client([ServiceKey("exports", OLD)]).get("/openapi.json").json()
    assert "securitySchemes" not in plain.get("components", {})
    assert "parameters" not in plain["paths"]["/exports"]["get"]
    named = client([ServiceKey("exports", OLD)], scheme_name="ServiceToken").get("/openapi.json")
    assert named.json()["components"]["securitySchemes"] == {
        "ServiceToken": {"type": "apiKey", "in": "header", "name": HEADER}}
    assert named.json()["paths"]["/exports"]["get"]["security"] == [{"ServiceToken": []}]
    assert OLD not in named.text


def test_nothing_logs_the_value(caplog):
    caplog.set_level(logging.DEBUG)
    usage = ServiceTokenUsage("app", ["exports"])
    http = client([ServiceKey("exports", OLD, NEW)], usage=usage)
    for value in (OLD, NEW, "wrong-value-that-was-sent"):
        http.get("/exports", headers={HEADER: value})
    http.get("/exports")
    text = usage.exposition().decode()
    assert 'reason="invalid"} 1' in text and 'reason="missing"} 1' in text
    for value in (OLD, NEW, "wrong-value-that-was-sent"):
        assert value not in caplog.text and value not in text


def test_keys_with_different_scopes_need_a_scope_on_the_route():
    """빠뜨리면 읽기 키로 취소 경로에 들어간다."""
    keys = [ServiceKey("read", OLD, scopes=["ops:read"]), ServiceKey("cancel", NEW, scopes=["ops:cancel"])]
    with pytest.raises(ValueError, match="scope="):
        service_token_dependency(keys, header=HEADER)
    service_token_dependency(keys, header=HEADER, scope="ops:read")
    service_token_dependency(keys[:1], header=HEADER)
    app = FastAPI()
    app.get("/", dependencies=[Depends(service_token_dependency(lambda _request: keys, header=HEADER))])(lambda: None)
    with pytest.raises(ValueError, match="scope="):
        TestClient(app).get("/", headers={HEADER: OLD})


@pytest.mark.parametrize("middleware", ["request_id", "request_log"])
def test_the_caller_does_not_leak_into_the_next_request_on_the_same_connection(middleware):
    # 연결을 재사용하면 다음 요청이 같은 context에서 돌 수 있다. ASGITransport가 그렇게 부른다.
    logged: list[dict] = []

    class Sink:
        def submit(self, row):
            logged.append(row)

    app = FastAPI()
    seen: list[str | None] = []
    require = service_token_dependency(
        [ServiceKey("exports", NEW, actor="service:pinvi")], header=HEADER
    )

    @app.get("/inside", dependencies=[Depends(require)])
    async def inside():
        seen.append(actor_var.get())

    @app.get("/open")
    async def is_open():
        seen.append(actor_var.get())

    if middleware == "request_id":
        app.add_middleware(RequestIdMiddleware)
    else:
        app.add_middleware(RequestLogMiddleware, sink=Sink(), client_key=b"k" * 32, sample_rate=1)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            assert (await client.get("/inside", headers={HEADER: NEW})).is_success
            assert (await client.get("/open")).is_success

    asyncio.run(run())
    assert seen == ["service:pinvi", None]
    assert [row["actor"] for row in logged] in ([], ["service:pinvi", None])
