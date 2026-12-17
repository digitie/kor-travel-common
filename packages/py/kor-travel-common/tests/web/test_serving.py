# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""ETag/304, 직렬화 offload, Server-Timing, 결과 캐시, warmup."""

from __future__ import annotations

import asyncio
import gzip
import json
import logging

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from kortravelcommon.web import timing  # noqa: E402
from kortravelcommon.web.conditional import (  # noqa: E402
    NotModified,
    etag_matches,
    not_modified_handler,
    raise_if_not_modified,
    weak_etag,
)
from kortravelcommon.web.offload import (  # noqa: E402
    accept_encoding,
    accepts_gzip,
    render_json,
    respond,
)
from kortravelcommon.web.result_cache import ResultCache, cache_key  # noqa: E402
from kortravelcommon.web.warmup import (  # noqa: E402
    RequestActivity,
    RequestActivityMiddleware,
    StartupWarmup,
    WarmupState,
    WarmupStep,
    readiness_status,
    stop_warmup,
)


def test_weak_etag_is_deterministic_and_versioned() -> None:
    a = weak_etag({"b": 1, "a": [1, 2]}, "page", version="v1")
    assert a == weak_etag({"a": [1, 2], "b": 1}, "page", version="v1")
    assert a != weak_etag({"a": [1, 2], "b": 1}, "page", version="v2")
    assert a.startswith('W/"')
    with pytest.raises(TypeError):
        weak_etag({1, 2})
    with pytest.raises(ValueError):
        weak_etag(float("nan"))


@pytest.mark.parametrize(
    ("header", "matches"),
    [(None, False), ("", False), ('"x"', True), ('W/"x"', True), ('"y", W/"x"', True),
     ("*", True), ('"y"', False)],
)
def test_etag_matches_weak_comparison(header, matches) -> None:
    assert etag_matches(header, 'W/"x"') is matches


class Item(BaseModel):
    name: str


def _offload_app(loads: list[int]) -> FastAPI:
    app = FastAPI()
    app.add_exception_handler(NotModified, not_modified_handler)

    @app.get("/items")
    async def items(request: Request, size: int = 1):
        etag = weak_etag("items", size)
        raise_if_not_modified(request, etag, {"cache-control": "no-store"})
        encoding = accept_encoding(request)

        def work():
            loads.append(size)
            return render_json(list[Item], [Item(name="x" * size)], accept_encoding=encoding,
                               etag=etag, headers={"cache-control": "no-store"})

        return await respond(work)

    @app.get("/late")
    async def late(request: Request):
        def work():
            raise NotModified('W/"late"')

        return await respond(work)

    return app


def test_offload_render_gzip_and_304_before_body() -> None:
    loads: list[int] = []
    client = TestClient(_offload_app(loads))
    small = client.get("/items", headers={"accept-encoding": "gzip"})
    assert small.json() == [{"name": "x"}] and "content-encoding" not in small.headers
    assert small.headers["vary"] == "Accept-Encoding"
    big = client.get("/items?size=5000", headers={"accept-encoding": "gzip"})
    assert big.headers["content-encoding"] == "gzip"
    assert big.json()[0]["name"] == "x" * 5000
    etag = big.headers["etag"]
    before = list(loads)
    again = client.get("/items?size=5000", headers={"if-none-match": etag})
    assert again.status_code == 304 and again.content == b""
    assert again.headers["etag"] == etag and again.headers["cache-control"] == "no-store"
    assert again.headers["vary"] == "Accept-Encoding"
    assert loads == before
    late = client.get("/late")
    assert late.status_code == 304 and late.headers["vary"] == "Accept-Encoding"


@pytest.mark.parametrize(
    ("header", "ok"),
    [("gzip", True), ("gzip;q=0", False), ("br, gzip;q=0.5", True), ("*", True),
     ("*;q=0", False), ("gzip;q=0, *", False), ("identity", False), ("gzip;q=x", False)],
)
def test_accepts_gzip(header: str, ok: bool) -> None:
    assert accepts_gzip(header) is ok


def test_render_json_gzip_is_deterministic() -> None:
    payload, headers = render_json(dict, {"a": "b" * 2000}, accept_encoding="gzip")
    again, _ = render_json(dict, {"a": "b" * 2000}, accept_encoding="gzip")
    assert payload == again and headers["content-encoding"] == "gzip"
    assert json.loads(gzip.decompress(payload)) == {"a": "b" * 2000}


def test_server_timing_header_counters_and_slow_log(caplog: pytest.LogCaptureFixture) -> None:
    samples: list[timing.RequestSample] = []
    app = FastAPI()
    app.add_middleware(
        timing.ServerTimingMiddleware, slow_threshold_ms=10_000,
        path_thresholds_ms={"/v1/slow": 0}, always_log_prefixes=("/v1/export/",),
        always_label="export_request", on_complete=samples.append, header=True,
        counters=("page_builds", "fingerprint_calculations"),
    )

    @app.get("/v1/items/{item_id}")
    async def item(item_id: str) -> dict:
        timing.count("page_builds")
        timing.count("page_builds")
        return {}

    @app.get("/v1/slow")
    async def slow() -> dict:
        return {}

    @app.get("/v1/export/a")
    async def export() -> dict:
        return {}

    client = TestClient(app)
    with caplog.at_level(logging.WARNING, logger=timing.__name__):
        header = client.get("/v1/items/secret-id").headers["server-timing"]
        client.get("/v1/slow")
        client.get("/v1/export/a")
    assert header.startswith("app;dur=") and 'page_builds;desc="2"' in header
    assert header.endswith('page_builds;desc="2", fingerprint_calculations;desc="0"')
    assert samples[1].timing.counters == {"page_builds": 0, "fingerprint_calculations": 0}
    assert [s.route for s in samples] == ["/v1/items/{item_id}", "/v1/slow", "/v1/export/a"]
    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) == 2
    assert messages[0].startswith("slow_request route=/v1/slow")
    assert messages[1].startswith("export_request route=/v1/export/a")
    assert all("secret-id" not in m for m in messages)
    with pytest.raises(ValueError):
        timing.ServerTimingMiddleware(app, slow_threshold_ms=-1)
    with pytest.raises(ValueError):
        timing.ServerTimingMiddleware(app, counters=("페이지",))


def test_server_timing_header_off_by_default_and_callback_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken(sample) -> None:
        raise RuntimeError("SELECT secret FROM dsn")

    app = FastAPI()
    app.add_middleware(timing.ServerTimingMiddleware, on_complete=broken)

    @app.get("/x")
    async def x() -> dict:
        return {}

    with caplog.at_level(logging.WARNING, logger=timing.__name__):
        response = TestClient(app).get("/x")
    assert response.status_code == 200 and "server-timing" not in response.headers
    assert "type=RuntimeError" in caplog.text and "secret" not in caplog.text
    assert not any(r.exc_info for r in caplog.records)


def test_observe_engine_ignores_double_without_sync_engine() -> None:
    class Double:
        sync_engine = None

    timing.observe_engine(Double())


def test_count_outside_request_and_bad_name() -> None:
    timing.count("x")  # no-op
    with pytest.raises(ValueError):
        timing.count('bad"name')
    with pytest.raises(ValueError):
        timing.count("페이지")


def test_observe_engine_counts_statements() -> None:
    from sqlalchemy import create_engine, text

    engine = create_engine("sqlite://")
    timing.observe_engine(engine)
    timing.observe_engine(engine)  # 두 번 걸어도 한 번만 센다
    app = FastAPI()
    app.add_middleware(timing.ServerTimingMiddleware, header=True)

    @app.get("/q")
    def query() -> dict:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            connection.execute(text("SELECT 2"))
        return {}

    header = TestClient(app).get("/q").headers["server-timing"]
    assert 'sql_count;desc="2"' in header


def test_cache_key_includes_release_and_ignores_option_order() -> None:
    a = cache_key("geocode", "r1", q="서울", limit=5)
    assert a == cache_key("geocode", "r1", limit=5, q="서울")
    assert a != cache_key("geocode", "r2", q="서울", limit=5)
    assert a.startswith("geocode:r1:")
    with pytest.raises(ValueError):
        cache_key("geocode", "", q="x")


def test_result_cache_hit_coalesce_ttl_and_isolation() -> None:
    clock = [0.0]
    outcomes: list[str] = []
    cache: ResultCache[dict] = ResultCache(
        10_000, ttl_seconds=10, clock=lambda: clock[0], on_outcome=outcomes.append,
        cacheable=lambda value: value.get("status") == "OK",
    )
    calls = 0

    async def loader() -> dict:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return {"status": "OK", "items": (calls,)}

    async def scenario() -> None:
        first, second = await asyncio.gather(
            cache.get_or_load("k", loader), cache.get_or_load("k", loader),
        )
        assert calls == 1 and first[0] == second[0] and (first[1], second[1]) == (False, True)
        assert first[0]["items"] == [1]  # 첫 요청도 decode한 값(tuple→list)을 받는다
        assert first[0] is not second[0]
        first[0]["items"].append("mutated")
        hit, from_cache = await cache.get_or_load("k", loader)
        assert from_cache and hit == {"status": "OK", "items": [1]}
        clock[0] = 11
        await cache.get_or_load("k", loader)
        assert calls == 2

        async def degraded() -> dict:
            return {"status": "PARTIAL"}

        await cache.get_or_load("d", degraded)
        await cache.get_or_load("d", degraded)
        assert "hit" not in outcomes[-2:]
        cache.clear()
        assert cache.size_bytes == 0 and len(cache) == 0
        await cache.aclose()

    asyncio.run(scenario())
    assert outcomes[:3] == ["miss", "coalesced", "hit"]


def test_result_cache_budget_eviction_and_bypass() -> None:
    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(2_000)
        for key in ("a", "b", "c", "d", "e"):
            await cache.get_or_load(key, lambda key=key: _value(key, 300))
        assert cache.size_bytes <= 2_000 and len(cache) < 5
        _, cached = await cache.get_or_load("e", lambda: _value("e", 300))
        assert cached
        huge: ResultCache[dict] = ResultCache(100)
        await huge.get_or_load("h", lambda: _value("h", 500))
        assert len(huge) == 0
        off: ResultCache[dict] = ResultCache(0)
        _, cached = await off.get_or_load("x", lambda: _value("x", 1))
        assert not cached

    asyncio.run(scenario())


async def _value(key: str, size: int) -> dict:
    return {"k": key, "pad": "x" * size}


def test_result_cache_cancels_load_when_all_waiters_leave() -> None:
    started = asyncio.Event

    async def scenario() -> None:
        began = started()
        cancelled = started()

        async def slow() -> dict:
            began.set()
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled.set()
                raise
            return {}

        cache: ResultCache[dict] = ResultCache(10_000)
        waiter = asyncio.create_task(cache.get_or_load("k", slow))
        await began.wait()
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        await asyncio.wait_for(cancelled.wait(), 1)

    asyncio.run(scenario())


def test_warmup_runs_steps_and_readiness() -> None:
    async def scenario() -> WarmupState:
        state = WarmupState()
        assert state.ready and readiness_status(state) == 200

        async def ok() -> None:
            await asyncio.sleep(0)

        async def chunked():
            return "ok", (15, 120)

        async def broken() -> None:
            raise RuntimeError("SELECT secret")

        warmup = StartupWarmup(
            [WarmupStep("connections", ok, fatal=True), WarmupStep("markers", chunked),
             WarmupStep("detail", broken), WarmupStep("tail", ok)],
            state=state,
        )
        task = warmup.start()
        assert not state.ready and readiness_status(state) == 503
        await task
        return state

    state = asyncio.run(scenario())
    body = state.readiness()
    assert body["ready"] and body["warm"] == "done" and body["reason"] is None
    assert [(s["name"], s["outcome"]) for s in body["steps"]] == [
        ("connections", "ok"), ("markers", "ok"), ("detail", "failed"), ("tail", "ok"),
    ]
    assert body["steps"][1]["warmed"] == 15 and body["steps"][1]["planned"] == 120
    assert "secret" not in json.dumps(body)
    assert readiness_status(state, True, False) == 503
    assert state.readiness(True, False)["ready"] is False
    with pytest.raises(TypeError):
        readiness_status(state, object())  # type: ignore[arg-type]


def _skip_reasons(steps, **kwargs) -> WarmupState:
    async def scenario() -> WarmupState:
        state = WarmupState()
        await StartupWarmup(steps, state=state, **kwargs).start()
        return state

    return asyncio.run(scenario())


def test_warmup_fatal_budget_and_busy() -> None:
    async def fail() -> None:
        raise ConnectionError

    async def ok() -> None:
        return None

    async def hang() -> None:
        await asyncio.sleep(5)

    async def malformed():
        return ("ok", 3)

    bad = _skip_reasons([WarmupStep("m", malformed), WarmupStep("x", ok)])
    assert bad.status == "done" and [s.outcome for s in bad.steps] == ["failed", "ok"]
    fatal = _skip_reasons([WarmupStep("c", fail, fatal=True), WarmupStep("x", ok)])
    assert (fatal.status, fatal.reason) == ("skipped", "error")
    assert [s.outcome for s in fatal.steps] == ["failed", "skipped"]
    budget = _skip_reasons([WarmupStep("h", hang), WarmupStep("x", ok)], budget_seconds=0.05)
    assert budget.reason == "budget" and [s.outcome for s in budget.steps] == ["failed", "skipped"]
    busy = _skip_reasons([WarmupStep("x", ok)], busy=lambda: True)
    assert busy.reason == "busy" and busy.steps[0].outcome == "skipped"
    with pytest.raises(ValueError):
        StartupWarmup([WarmupStep("x", ok), WarmupStep("x", ok)], state=WarmupState())


def test_warmup_shutdown() -> None:
    async def scenario() -> WarmupState:
        state = WarmupState()

        async def hang() -> None:
            await asyncio.sleep(5)

        task = StartupWarmup([WarmupStep("h", hang)], state=state).start()
        await asyncio.sleep(0.01)
        await stop_warmup(task, grace_seconds=1)
        await stop_warmup(None)
        return state

    state = asyncio.run(scenario())
    assert (state.status, state.reason) == ("skipped", "shutdown")


def test_request_activity_middleware() -> None:
    activity = RequestActivity()
    seen: list[int] = []
    app = FastAPI()
    app.add_middleware(RequestActivityMiddleware, activity=activity, path_prefixes=("/v1/",))

    @app.get("/v1/x")
    async def x() -> dict:
        seen.append(activity.active)
        return {}

    @app.get("/ready")
    async def ready() -> dict:
        seen.append(activity.active)
        return {}

    client = TestClient(app)
    client.get("/v1/x")
    client.get("/ready")
    assert seen == [1, 0] and activity.active == 0
