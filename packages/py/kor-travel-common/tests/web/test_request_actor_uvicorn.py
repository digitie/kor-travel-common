# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""한 연결의 다음 요청에 앞 요청의 호출자 이름이 남지 않는지 실제 uvicorn으로 본다.

uvicorn은 응답의 마지막 조각을 보내는 도중에 다음 요청의 작업을 만든다. 그 작업은 앞 요청의 context를
물려받는다. ASGI를 직접 부르는 시험에서는 이 순서가 나오지 않는다.
"""

from __future__ import annotations

import contextlib
import socket
import threading
import time
from collections.abc import Iterator

import pytest
from fastapi import Depends, FastAPI, Response

from kortravelcommon.ops.context import actor_var
from kortravelcommon.ops.request_id import RequestIdMiddleware
from kortravelcommon.ops.request_log import RequestLogMiddleware
from kortravelcommon.service_tokens import ServiceKey
from kortravelcommon.web.service_tokens import service_token_dependency

uvicorn = pytest.importorskip("uvicorn")

HEADER = "X-App-Service-Token"
KEY = "new-fedcba9876543210fedcba9876543210"


@contextlib.contextmanager
def serve(app: FastAPI, http: str) -> Iterator[tuple[str, int]]:
    config = uvicorn.Config(app, host="127.0.0.1", port=0, http=http, log_level="warning", lifespan="off")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        limit = time.monotonic() + 10
        while not server.started:
            assert thread.is_alive() and time.monotonic() < limit
            time.sleep(0.01)
        yield server.servers[0].sockets[0].getsockname()[:2]
    finally:
        server.should_exit = True
        thread.join(10)
        assert not thread.is_alive()


def request(path: str, *headers: str) -> bytes:
    return "\r\n".join([f"GET {path} HTTP/1.1", "Host: test", *headers, "", ""]).encode()


def read(connection: socket.socket, until: int) -> bytes:
    """응답 ``until``개를 다 읽는다."""
    data = b""
    while data.count(b"HTTP/1.1 200") < until or not data.endswith(b"end"):
        part = connection.recv(65536)
        assert part, "연결이 먼저 끊겼습니다"
        data += part
    return data


@pytest.mark.parametrize("http", ["h11", "httptools"])
@pytest.mark.parametrize("order", ["request_id", "request_log", "log_outside_id"])
@pytest.mark.parametrize(("size", "together"), [(10, True), (300_000, True), (300_000, False), (10, False)])
def test_the_next_request_on_the_connection_starts_without_a_name(http, order, size, together):
    if http == "httptools":
        pytest.importorskip("httptools")
    seen: list[tuple[str, str | None]] = []
    logged: list[tuple[str, str | None]] = []

    class Sink:
        def submit(self, row):
            logged.append((row["route"], row["actor"]))

    app = FastAPI()
    require = service_token_dependency([ServiceKey("exports", KEY, actor="service:pinvi")], header=HEADER)

    @app.get("/inside", dependencies=[Depends(require)])
    async def inside():
        seen.append(("/inside", actor_var.get()))
        return Response(b"x" * size + b"end")

    @app.get("/open")
    async def is_open():
        seen.append(("/open", actor_var.get()))
        return Response(b"end")

    log = {"sink": Sink(), "client_key": b"k" * 32, "sample_rate": 1.0}
    if order == "log_outside_id":
        app.add_middleware(RequestIdMiddleware)
        app.add_middleware(RequestLogMiddleware, **log)
    else:
        app.add_middleware(RequestLogMiddleware, **log)
        if order == "request_id":
            app.add_middleware(RequestIdMiddleware)

    first, second = request("/inside", f"{HEADER}: {KEY}"), request("/open")
    with serve(app, http) as address, socket.create_connection(address, timeout=10) as connection:
        if together:
            connection.sendall(first + second)
            time.sleep(0.05)  # 받는 쪽이 늦어 서버가 보내기를 기다리게 한다
            read(connection, 2)
        else:
            connection.sendall(first)
            read(connection, 1)
            connection.sendall(second)
            read(connection, 1)
    assert seen == [("/inside", "service:pinvi"), ("/open", None)]
    assert logged == [("/inside", "service:pinvi"), ("/open", None)]
