# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""RequestIdMiddleware·RequestLogMiddleware 단위 시험(DB 없음)."""

from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI, WebSocket
from starlette.testclient import TestClient

from kortravelcommon.ops.request_id import (
    RequestIdLogFilter,
    RequestIdMiddleware,
    current_request_id,
    is_valid_request_id,
)
from kortravelcommon.ops.request_log import RequestLogMiddleware, should_record

UUID7 = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"
ULID = "01HZX3JQ5P8M0V9R6T2W4Y7K1C"


class ListSink:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def submit(self, record: dict) -> None:
        self.records.append(record)


def _app(**kw) -> tuple[FastAPI, ListSink]:
    app = FastAPI()
    seen: dict = {}

    @app.get("/v1/ops/runs/{run_id}")
    async def run(run_id: str) -> dict:
        logging.getLogger("t").warning("in handler")
        return {"rid": current_request_id(), "run": run_id}

    @app.post("/v1/ops/actions")
    async def act() -> dict:
        return {}

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_text(current_request_id() or "")
        await websocket.close()

    sink = ListSink()
    app.add_middleware(RequestLogMiddleware, sink=sink, client_key=b"k" * 32, roll=lambda: 0.99)
    app.add_middleware(RequestIdMiddleware, **kw)
    app.state.seen = seen
    return app, sink


@pytest.mark.parametrize(
    "value,ok",
    [(UUID7, True), ("6f1c2a3b-4d5e-4f60-8a7b-9c0d1e2f3a4b", True), (ULID, True),
     ("018f6b2e-7c1a-1d3e-9a4b-2f1c0e5d8a77", False), ("U" * 26, False), ("", False),
     (None, False), ("018f6b2e 7c1a", False),
     (UUID7 + "\n", False), (ULID + "\n", False)],  # `$`는 끝 줄바꿈을 받는다 — fullmatch
)
def test_m41_format(value, ok) -> None:
    assert is_valid_request_id(value) is ok


def test_reuses_trusted_valid_id_and_replaces_response_header() -> None:
    app, sink = _app(trust_incoming=True)
    with TestClient(app) as client:
        r = client.get("/v1/ops/runs/r1", headers={"X-Request-ID": UUID7})
        assert r.headers["x-request-id"] == UUID7 and r.json()["rid"] == UUID7
        r = client.get("/v1/ops/runs/r1", headers={"X-Request-ID": "not valid"})
        rid = r.headers["x-request-id"]
        assert rid != "not valid" and is_valid_request_id(rid) and r.json()["rid"] == rid
    assert current_request_id() is None  # contextvar가 새지 않는다


def test_untrusted_peer_gets_fresh_id() -> None:
    app, _ = _app(trust_incoming=lambda scope: scope["client"][0] == "203.0.113.9")
    with TestClient(app) as client:  # TestClient peer = testclient
        r = client.get("/v1/ops/runs/r1", headers={"X-Request-ID": UUID7})
        assert r.headers["x-request-id"] != UUID7
    app, _ = _app()  # 기본은 믿지 않는다(리뷰 A-12)
    with TestClient(app) as client:
        assert client.get("/v1/ops/runs/r1",
                          headers={"X-Request-ID": UUID7}).headers["x-request-id"] != UUID7


def test_websocket_and_log_filter() -> None:
    app, _ = _app(trust_incoming=True)
    with TestClient(app) as client, client.websocket_connect(
        "/ws", headers={"X-Request-ID": ULID}
    ) as ws:
        assert ws.receive_text() == ULID
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "m", None, None)
    assert RequestIdLogFilter().filter(record) and record.request_id == "-"


def test_request_log_sampling_route_template_and_client_hmac() -> None:
    app, sink = _app()
    with TestClient(app) as client:
        client.get("/v1/ops/runs/r1", headers={"X-Request-ID": UUID7})  # GET 표본 탈락(roll .99)
        client.post("/v1/ops/actions")  # 쓰기는 전부
        client.get("/nope")  # 404 오류는 전부
    assert [(r["method"], r["route"], r["status"]) for r in sink.records] == [
        ("POST", "/v1/ops/actions", 200), ("GET", "<unmatched>", 404)]
    rec = sink.records[0]
    assert is_valid_request_id(rec["request_id"]) and rec["client"] and "testclient" not in (
        rec["client"])
    assert should_record("GET", 200, 1500, sample_rate=0, slow_ms=1000, roll=0.5)
    assert should_record("GET", 200, 5, sample_rate=0.1, slow_ms=1000, roll=0.05)
    assert not should_record("GET", 200, 5, sample_rate=0.1, slow_ms=1000, roll=0.5)
    with pytest.raises(ValueError):
        RequestLogMiddleware(app, sink=ListSink(), client_key=b"short")


def test_request_log_route_includes_router_prefix_and_mount() -> None:
    """prefix 붙은 APIRouter(FastAPI 지연 include)·Mount 아래 앱 모두 외부 경로 템플릿."""
    from fastapi import APIRouter

    def _router() -> APIRouter:
        router = APIRouter()

        @router.post("/ops/runs/{run_id}/cancel")
        async def cancel(run_id: str) -> dict:
            return {"run": run_id}

        return router

    app = FastAPI()
    app.include_router(_router(), prefix="/v1")
    sub = FastAPI()
    sub.include_router(_router(), prefix="/api")
    app.mount("/v2", sub)
    same = FastAPI()
    same.include_router(_router(), prefix="/v3")
    app.mount("/v3", same)  # 접두사가 겹쳐도 붙인다(/v3/v3/…)
    sink = ListSink()
    app.add_middleware(RequestLogMiddleware, sink=sink, client_key=b"k" * 32, roll=lambda: 0.99)
    with TestClient(app) as client:
        assert client.post("/v1/ops/runs/r1/cancel").status_code == 200
        assert client.post("/v2/api/ops/runs/r2/cancel").status_code == 200
        assert client.post("/v3/v3/ops/runs/r3/cancel").status_code == 200
    assert [r["route"] for r in sink.records] == [
        "/v1/ops/runs/{run_id}/cancel", "/v2/api/ops/runs/{run_id}/cancel",
        "/v3/v3/ops/runs/{run_id}/cancel"]
