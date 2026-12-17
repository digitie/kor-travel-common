# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""일시 DB 503 미들웨어, handler 상한 route, 읽기 마감."""

from __future__ import annotations

import asyncio
import logging
import time

import pytest

pytest.importorskip("fastapi")

from fastapi import APIRouter, BackgroundTasks, FastAPI, HTTPException  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from kortravelcommon.web import deadline as dl  # noqa: E402
from kortravelcommon.web.problems import problem_exception_handler, unavailable  # noqa: E402
from kortravelcommon.web.transient_db import OutageLog, TransientDbMiddleware  # noqa: E402


class _Driver(Exception):
    sqlstate = "57P03"


def _transient() -> OperationalError:
    return OperationalError("SELECT 1", {}, _Driver("the database system is starting up"))


def _app(**kwargs) -> FastAPI:
    app = FastAPI()
    app.add_middleware(TransientDbMiddleware, **kwargs)

    @app.get("/v1/export/a")
    async def export() -> None:
        raise _transient()

    @app.get("/v1/other")
    async def other() -> None:
        raise _transient()

    @app.get("/v1/export/stream")
    async def stream() -> StreamingResponse:
        async def body():
            yield b"first"
            raise _transient()

        return StreamingResponse(body())

    @app.get("/v1/export/bug")
    async def bug() -> None:
        raise ValueError("bug")

    return app


def test_transient_db_maps_only_before_response_start_and_in_scope() -> None:
    client = TestClient(_app(path_prefixes=("/v1/export/",)), raise_server_exceptions=False)
    response = client.get("/v1/export/a")
    assert response.status_code == 503
    assert response.headers["retry-after"] == "15"
    body = response.json()
    assert body["code"] == "TRANSIENT_DB" and body["instance"] == "/v1/export/a"
    assert "starting up" not in response.text
    assert client.get("/v1/other").status_code == 500
    assert client.get("/v1/export/bug").status_code == 500
    with pytest.raises(OperationalError):
        TestClient(_app(path_prefixes=("/v1/export/",))).get("/v1/export/stream")


def test_transient_db_custom_render() -> None:
    from starlette.responses import JSONResponse

    app = _app(render=lambda path, exc: JSONResponse({"error": "DB"}, status_code=503))
    response = TestClient(app).get("/v1/other")
    assert response.status_code == 503 and response.json() == {"error": "DB"}


def test_outage_log_windows(caplog: pytest.LogCaptureFixture) -> None:
    log = OutageLog(window_seconds=60)
    with caplog.at_level(logging.WARNING):
        assert log.record("x %s", 1) == logging.ERROR
        assert log.record("x %s", 2) == logging.WARNING
        assert log.record("x %s", 3) == logging.WARNING
    log._started = time.monotonic() - 61
    with caplog.at_level(logging.WARNING):
        assert log.record("x %s", 4) == logging.ERROR
    assert caplog.records[-1].getMessage() == "x 4 repeated_in_previous_window=2"


def test_deadline_route_maps_timeout_with_phase() -> None:
    seen: list[str | None] = []

    def on_timeout(request, phase):
        seen.append(phase)
        code = "PREPARE_TIMEOUT" if phase == "building" else "TRANSIENT_DB"
        return unavailable(code, "상한 초과", retry_after=60)

    router = APIRouter(route_class=dl.deadline_route(0.05, on_timeout=on_timeout))

    @router.get("/slow")
    async def slow(build: bool = False) -> dict:
        if build:
            dl.mark_phase("building")
        await asyncio.sleep(1)
        return {}

    @router.get("/inner")
    async def inner() -> dict:
        raise TimeoutError("connect timeout")

    @router.get("/fast")
    async def fast() -> dict:
        return {"phase": dl.current_phase()}

    app = FastAPI()
    app.add_exception_handler(HTTPException, problem_exception_handler)
    app.include_router(router)
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/slow").json()["code"] == "TRANSIENT_DB"
    assert client.get("/slow?build=true").json()["code"] == "PREPARE_TIMEOUT"
    assert seen == [None, "building"]
    assert client.get("/inner").status_code == 500
    assert client.get("/fast").json() == {"phase": None}
    with pytest.raises(ValueError):
        dl.deadline_route(0, on_timeout=on_timeout)
    with pytest.raises(ValueError):
        dl.deadline_route(1, on_timeout=on_timeout, read_seconds=0)


def test_deadline_route_read_seconds_is_handler_scoped() -> None:
    from kortravelcommon.web.read_budget import READ_DEADLINE, remaining_read_seconds

    seen: dict[str, object] = {}

    def on_timeout(request, phase):
        return unavailable("TRANSIENT_DB", "x", retry_after=1)

    router = APIRouter(route_class=dl.deadline_route(5, on_timeout=on_timeout, read_seconds=2))

    def later() -> None:
        seen["background"] = READ_DEADLINE.get()

    @router.get("/r")
    async def read(tasks: BackgroundTasks) -> dict:
        seen["handler"] = remaining_read_seconds()
        tasks.add_task(later)
        return {}

    @router.get("/sync")
    def read_sync() -> dict:
        seen["sync"] = remaining_read_seconds()
        return {}

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.get("/r").status_code == 200
    assert client.get("/sync").status_code == 200
    assert 1.5 < seen["handler"] <= 2  # type: ignore[operator]
    assert 1.5 < seen["sync"] <= 2  # type: ignore[operator]
    assert seen["background"] is None
