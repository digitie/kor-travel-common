# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""동시성 입장 제한과 고정 창 요청 수 제한."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")

import httpx  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from kortravelcommon.web.admission import (  # noqa: E402
    AdmissionController,
    AdmissionEvent,
    AdmissionMiddleware,
)
from kortravelcommon.web.rate_limit import (  # noqa: E402
    MemoryRateLimitBackend,
    PostgresRateLimitBackend,
    RateLimitHit,
    RateLimitMiddleware,
    RateLimitRule,
    bucket_hash,
    fixed_window,
    rate_limit_table_ddl,
)

KEY = b"k"  # bucket 해시 시험용 고정 키


def test_controller_rejects_bad_limits_and_double_release() -> None:
    with pytest.raises(ValueError):
        AdmissionController({"a": 0})
    controller = AdmissionController({"a": 1})
    with pytest.raises(RuntimeError):
        controller.release("a")


def test_controller_timeout_and_snapshot() -> None:
    async def scenario() -> None:
        controller = AdmissionController({"a": 1})
        assert await controller.acquire("a", timeout=0)
        assert not await controller.acquire("a", timeout=0)
        assert not await controller.acquire("a", timeout=0.01)
        snap = controller.snapshots()[0]
        assert (snap.in_use, snap.available, snap.utilization) == (1, 0, 1.0)
        controller.release("a")
        assert controller.snapshots()[0].in_use == 0
        assert await controller.acquire("a", timeout=0.01)

    asyncio.run(scenario())


def _admission_app(controller: AdmissionController, events: list[AdmissionEvent]) -> FastAPI:
    app = FastAPI()
    gate = asyncio.Event()

    def scopes_for(scope) -> tuple[str, ...]:
        path = scope["path"]
        if path.startswith("/dataset"):
            return ("dataset",)
        if path.startswith("/geo"):
            return ("geocode", "address")
        return ()

    app.add_middleware(
        AdmissionMiddleware, controller=controller, scopes_for=scopes_for, timeout_seconds=0.05,
        on_event=events.append,
    )

    @app.get("/geo")
    async def geo() -> dict:
        await gate.wait()
        return {"ok": True}

    @app.get("/geo/stream")
    async def stream() -> StreamingResponse:
        async def body():
            yield b"a"
            await gate.wait()
            yield b"b"

        return StreamingResponse(body())

    @app.get("/free")
    async def free() -> dict:
        return {"ok": True}

    app.state.gate = gate
    return app


def test_admission_middleware_rejects_when_saturated_and_releases_after_body() -> None:
    async def scenario() -> None:
        controller = AdmissionController({"geocode": 1, "address": 5})
        events: list[AdmissionEvent] = []
        app = _admission_app(controller, events)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            first = asyncio.create_task(client.get("/geo/stream"))
            for _ in range(50):
                await asyncio.sleep(0.01)
                if controller.snapshots()[0].in_use == 1:
                    break
            rejected = await client.get("/geo")
            assert rejected.status_code == 503
            assert rejected.headers["retry-after"] == "1"
            assert rejected.headers["cache-control"] == "no-store"
            assert rejected.json()["code"] == "OVERLOADED" and rejected.json()["scope"] == "geocode"
            assert (await client.get("/free")).status_code == 200
            app.state.gate.set()
            assert (await first).text == "ab"
        assert all(snap.in_use == 0 for snap in controller.snapshots())
        outcomes = [(e.scope, e.outcome) for e in events]
        assert ("geocode", "rejected") in outcomes
        assert outcomes.count(("address", "finished")) == 1
        assert outcomes.count(("geocode", "finished")) == 1

    asyncio.run(scenario())


def test_admission_callback_failure_does_not_leak_slots() -> None:
    async def scenario() -> None:
        controller = AdmissionController({"geocode": 2, "address": 2})

        def broken(event: AdmissionEvent) -> None:
            raise RuntimeError("metrics")

        app = FastAPI()
        app.add_middleware(
            AdmissionMiddleware, controller=controller, scopes_for=lambda s: ("geocode", "address"),
            timeout_seconds=0.05, on_event=broken, route_for=lambda s: "/geo",
        )

        @app.get("/geo")
        async def geo() -> dict:
            return {}

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            codes = [(await client.get("/geo")).status_code for _ in range(4)]
        assert codes == [200, 200, 200, 200]
        assert all(s.in_use == 0 for s in controller.snapshots())

    asyncio.run(scenario())


def test_admission_releases_earlier_scope_when_later_rejected() -> None:
    async def scenario() -> None:
        controller = AdmissionController({"geocode": 2, "address": 1})
        assert await controller.acquire("address")
        app = _admission_app(controller, [])
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            response = await client.get("/geo")
        assert response.status_code == 503 and response.json()["scope"] == "address"
        assert dict((s.scope, s.in_use) for s in controller.snapshots()) == {
            "geocode": 0, "address": 1,
        }

    asyncio.run(scenario())


def test_fixed_window_and_hash() -> None:
    now = datetime(2026, 12, 17, 0, 0, 59, 500000, tzinfo=UTC)
    window = fixed_window(now, 60)
    assert window.start == datetime(2026, 12, 17, tzinfo=UTC)
    assert window.expires_at - window.start == timedelta(seconds=120)
    assert window.retry_after(now) == 1
    with pytest.raises(ValueError):
        fixed_window(now.replace(tzinfo=None), 60)
    first = bucket_hash("s", "login", "ip:1.2.3.4")
    assert first == bucket_hash(b"s", "login", "ip:1.2.3.4")
    assert first != bucket_hash("s", "search", "ip:1.2.3.4")
    assert "1.2.3.4" not in first
    with pytest.raises(ValueError):
        bucket_hash("", "login", "x")


def test_memory_backend_counts_and_expires() -> None:
    clock = [datetime(2026, 12, 17, tzinfo=UTC)]
    backend = MemoryRateLimitBackend()

    async def hit(start: datetime) -> int:
        return await backend.hit(
            bucket_hash="h", limit_name="r", window_start=start,
            expires_at=start + timedelta(seconds=120),
        )

    async def scenario() -> None:
        start = clock[0]
        assert [await hit(start) for _ in range(3)] == [1, 2, 3]
        assert await hit(start + timedelta(seconds=180)) == 1
        assert len(backend._counts) == 1

    asyncio.run(scenario())


def _rate_app(backend, *, fail_open: bool = True, store_timeout: float = 1.0) -> FastAPI:
    app = FastAPI()
    rule = RateLimitRule("search", limit=2, window_seconds=60)

    async def resolve(request):
        if request.url.path == "/health":
            return None
        limit = 3 if request.headers.get("x-vip") else None
        return RateLimitHit(rule, "ip:" + request.client.host, limit=limit)

    app.add_middleware(
        RateLimitMiddleware, resolve=resolve, backend=backend, secret=KEY,
        fail_open=fail_open, store_timeout_seconds=store_timeout,
    )

    @app.get("/search")
    async def search() -> dict:
        return {"ok": True}

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    return app


def test_rate_limit_middleware_limits_and_overrides() -> None:
    client = TestClient(_rate_app(MemoryRateLimitBackend()))
    assert [client.get("/search").status_code for _ in range(2)] == [200, 200]
    limited = client.get("/search")
    assert limited.status_code == 429
    body = limited.json()
    assert body["code"] == "RATE_LIMITED" and body["limit"] == 2 and body["window_seconds"] == 60
    assert 1 <= int(limited.headers["retry-after"]) <= 60
    assert client.get("/health").status_code == 200
    vip = TestClient(_rate_app(MemoryRateLimitBackend()))
    assert [vip.get("/search", headers={"x-vip": "1"}).status_code for _ in range(4)] == [
        200, 200, 200, 429,
    ]


class _BrokenBackend:
    async def hit(self, **_: object) -> int:
        raise OperationalError("INSERT", {}, Exception("down"))


class _SlowBackend:
    async def hit(self, **_: object) -> int:
        await asyncio.sleep(5)
        return 1


def test_rate_limit_slow_store_is_treated_as_unavailable() -> None:
    closed = TestClient(_rate_app(_SlowBackend(), fail_open=False, store_timeout=0.05))
    assert closed.get("/search").status_code == 503


def test_rate_limit_fail_open_is_required() -> None:
    with pytest.raises(TypeError):
        RateLimitMiddleware(  # type: ignore[call-arg]
            FastAPI(), resolve=lambda r: None, backend=MemoryRateLimitBackend(), secret=KEY,
        )


def test_rate_limit_store_failure_fail_open_and_closed() -> None:
    assert TestClient(_rate_app(_BrokenBackend())).get("/search").status_code == 200
    closed = TestClient(_rate_app(_BrokenBackend(), fail_open=False)).get("/search")
    assert closed.status_code == 503 and closed.json()["code"] == "RATE_LIMIT_UNAVAILABLE"


def test_rate_limit_rule_and_table_validation() -> None:
    with pytest.raises(ValueError):
        RateLimitRule("x", limit=0)
    assert "CREATE TABLE IF NOT EXISTS app.rate_limit_buckets" in rate_limit_table_ddl(
        "app.rate_limit_buckets"
    )
    with pytest.raises(ValueError):
        rate_limit_table_ddl("x; DROP TABLE y")
    with pytest.raises(ValueError):
        PostgresRateLimitBackend(object(), table="bad name")  # type: ignore[arg-type]
