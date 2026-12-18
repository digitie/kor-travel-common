# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""결과 캐시 분리 적재의 요청 계수 귀속(``web.timing_context`` + ``web.result_cache``)."""

from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Any

import pytest

from kortravelcommon.web import timing_context
from kortravelcommon.web.result_cache import ResultCache
from kortravelcommon.web.timing_context import (
    _CURRENT,
    RequestTiming,
    count,
    credit_load,
    current_timing,
    detached_context,
    observe_native_statement,
    record_load_wait,
)

Loader = Callable[[], Awaitable[dict]]


async def _request(cache: ResultCache[dict], key: str, loader: Loader,
                   timing: RequestTiming | None = None) -> tuple[RequestTiming, Any]:
    """관측 중인 요청 하나를 흉내 낸다(task마다 문맥이 따로라 서로 새지 않는다)."""
    timing = timing if timing is not None else RequestTiming()
    restore = _CURRENT.set(timing)
    try:
        return timing, await cache.get_or_load(key, loader)
    except Exception as exc:  # 적재 예외도 계수를 닫는지 본다
        return timing, exc
    finally:
        _CURRENT.reset(restore)


def _sql_loader(gate: asyncio.Event, started: asyncio.Event, *, statements: int = 2,
                fail: bool = False) -> Loader:
    async def load() -> dict:
        started.set()
        with observe_native_statement():
            await asyncio.sleep(0.01)
        await gate.wait()
        for _ in range(statements - 1):
            with observe_native_statement():
                pass
        count("page_builds")
        if fail:
            raise RuntimeError("적재 실패")
        return {"v": 1}

    return load


def test_owner_gets_load_cost_and_many_waiters_get_wait_marker() -> None:
    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)
        gate, started = asyncio.Event(), asyncio.Event()
        loader = _sql_loader(gate, started)
        owner = asyncio.create_task(_request(cache, "k", loader))
        await started.wait()
        waiters = [asyncio.create_task(_request(cache, "k", loader)) for _ in range(50)]
        await asyncio.sleep(0.01)
        gate.set()
        (owner_timing, (value, shared)), *rest = await asyncio.gather(owner, *waiters)
        assert value == {"v": 1} and shared is False
        assert owner_timing.statements == 2 and owner_timing.sql_seconds >= 0.01
        assert owner_timing.counters == {"page_builds": 1}
        assert owner_timing.cache_loads == 1 and owner_timing.cache_load_seconds >= 0.01
        assert owner_timing.cache_waits == 0 and owner_timing.cache_wait_seconds == 0
        for waiter_timing, (waiter_value, waiter_shared) in rest:
            assert waiter_value == {"v": 1} and waiter_shared is True
            assert waiter_timing.statements == 0 and waiter_timing.sql_seconds == 0
            assert waiter_timing.counters == {} and waiter_timing.cache_loads == 0
            assert waiter_timing.cache_waits == 1 and waiter_timing.cache_wait_seconds > 0
        # 같은 SQL을 여러 번 세지 않는다.
        assert sum(t.statements for t, _ in [(owner_timing, None), *rest]) == 2
        # 적중은 적재·대기 어느 쪽도 아니다.
        hit_timing, (_, cached) = await _request(cache, "k", loader)
        assert cached and hit_timing == RequestTiming()

    asyncio.run(scenario())


def test_load_exception_still_credits_owner_and_marks_waiters() -> None:
    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)
        gate, started = asyncio.Event(), asyncio.Event()
        loader = _sql_loader(gate, started, statements=1, fail=True)
        owner = asyncio.create_task(_request(cache, "k", loader))
        await started.wait()
        waiter = asyncio.create_task(_request(cache, "k", loader))
        await asyncio.sleep(0)
        gate.set()
        (owner_timing, owner_error), (waiter_timing, waiter_error) = await asyncio.gather(
            owner, waiter,
        )
        assert isinstance(owner_error, RuntimeError) and isinstance(waiter_error, RuntimeError)
        assert owner_timing.statements == 1 and owner_timing.counters == {"page_builds": 1}
        assert owner_timing.cache_loads == 1 and owner_timing.cache_waits == 0
        assert waiter_timing.statements == 0 and waiter_timing.cache_waits == 1
        assert len(cache) == 0

    asyncio.run(scenario())


def test_owner_leaving_early_hands_cost_to_exactly_one_waiter() -> None:
    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)
        gate, started = asyncio.Event(), asyncio.Event()
        loader = _sql_loader(gate, started)
        owner_timing = RequestTiming()
        owner = asyncio.create_task(_request(cache, "k", loader, owner_timing))
        await started.wait()
        waiters = [asyncio.create_task(_request(cache, "k", loader)) for _ in range(5)]
        await asyncio.sleep(0)
        owner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await owner
        # owner는 SQL 없이 대기 표시만 남는다(비용은 남은 요청 몫).
        assert owner_timing.statements == 0 and owner_timing.cache_loads == 0
        assert owner_timing.cache_waits == 1
        gate.set()
        results = await asyncio.gather(*waiters)
        credited = [t for t, _ in results if t.cache_loads]
        assert len(credited) == 1
        assert credited[0].statements == 2 and credited[0].counters == {"page_builds": 1}
        others = [t for t, _ in results if not t.cache_loads]
        assert len(others) == 4
        assert all(t.statements == 0 and t.cache_waits == 1 for t in others)
        assert all(value == {"v": 1} for _, (value, _) in results)

    asyncio.run(scenario())


def test_everyone_leaving_credits_partial_load_to_last_request() -> None:
    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)
        gate, started = asyncio.Event(), asyncio.Event()  # gate는 열지 않는다
        loader = _sql_loader(gate, started)
        first_timing, last_timing = RequestTiming(), RequestTiming()
        first = asyncio.create_task(_request(cache, "k", loader, first_timing))
        await started.wait()
        await asyncio.sleep(0.02)  # 첫 문장이 끝나게
        last = asyncio.create_task(_request(cache, "k", loader, last_timing))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        last.cancel()
        with pytest.raises(asyncio.CancelledError):
            await last
        assert first_timing.cache_loads == 0 and first_timing.cache_waits == 1
        assert last_timing.cache_loads == 1 and last_timing.statements == 1
        assert last_timing.cache_waits == 0
        await cache.aclose()

    asyncio.run(scenario())


def test_without_active_timing_nothing_is_counted() -> None:
    seen: list[RequestTiming | None] = []

    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)

        async def loader() -> dict:
            seen.append(current_timing())
            with observe_native_statement():
                pass
            count("page_builds")
            return {"v": 1}

        assert await cache.get_or_load("a", loader) == ({"v": 1}, False)
        assert current_timing() is None
        # 관측하지 않는 owner에 관측 중인 요청이 합쳐지면 대기 표시만 받는다.
        gate, started = asyncio.Event(), asyncio.Event()
        slow = _sql_loader(gate, started)
        owner = asyncio.create_task(cache.get_or_load("b", slow))
        await started.wait()
        waiter = asyncio.create_task(_request(cache, "b", slow))
        await asyncio.sleep(0)
        gate.set()
        await owner
        waiter_timing, _ = await waiter
        assert waiter_timing.statements == 0 and waiter_timing.cache_loads == 0
        assert waiter_timing.cache_waits == 1
        # 요청 밖 호출은 아무 것도 남기지 않는다.
        record_load_wait(1.0)
        credit_load(RequestTiming(statements=3), 1.0)

    asyncio.run(scenario())
    assert seen == [None]


def test_no_leakage_between_unrelated_requests_and_context() -> None:
    marker: ContextVar[str | None] = ContextVar("marker", default=None)

    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)
        gates = {k: (asyncio.Event(), asyncio.Event()) for k in ("a", "b")}
        loaders = {
            "a": _sql_loader(*gates["a"], statements=2),
            "b": _sql_loader(*gates["b"], statements=5),
        }
        seen_marker: list[str | None] = []

        async def tagged(key: str) -> tuple[RequestTiming, Any]:
            marker.set(f"request-{key}")

            async def load() -> dict:
                seen_marker.append(marker.get())
                return await loaders[key]()

            return await _request(cache, key, load)

        async def unrelated() -> RequestTiming:
            timing = RequestTiming()
            _CURRENT.set(timing)
            await gates["a"][1].wait()
            with observe_native_statement():
                await asyncio.sleep(0.01)
            return timing

        a, b, own = (asyncio.create_task(tagged("a")), asyncio.create_task(tagged("b")),
                     asyncio.create_task(unrelated()))
        await gates["a"][1].wait()
        await gates["b"][1].wait()
        # 적재 중에는 owner 계수에 아무것도 오르지 않는다(끝나야 한 번에 넘어간다).
        await asyncio.sleep(0.02)
        gates["a"][0].set()
        gates["b"][0].set()
        (a_timing, _), (b_timing, _), own_timing = await asyncio.gather(a, b, own)
        assert (a_timing.statements, a_timing.cache_loads) == (2, 1)
        assert (b_timing.statements, b_timing.cache_loads) == (5, 1)
        assert own_timing.statements == 1 and own_timing.cache_loads == 0
        assert own_timing.cache_waits == 0
        # 적재는 여전히 빈 문맥이다 — 요청의 다른 ContextVar를 물려받지 않는다.
        assert seen_marker == [None, None]

    asyncio.run(scenario())


def test_detached_context_and_absorb() -> None:
    context, load = detached_context()
    assert load is None and context.run(current_timing) is None
    owner = RequestTiming(pool_checkedout=2, counters={"a": 1})
    restore = _CURRENT.set(owner)
    try:
        context, load = detached_context()
        assert load is not None and load is not owner
        assert context.run(current_timing) is load
        context.run(count, "a")
        context.run(count, "b", 2)
        load.statements, load.sql_seconds, load.pool_checkedout = 3, 0.5, 5
        load.pool_wait_seconds, load.pool_checkouts, load.pool_connects = 0.1, 1, 1
        assert owner.counters == {"a": 1}  # 적재 중에는 owner에 새지 않는다
        credit_load(load, 0.7)
        credit_load(owner, 1.0)  # 자기 자신은 더하지 않는다
        record_load_wait(0.2)
    finally:
        _CURRENT.reset(restore)
    assert owner.statements == 3 and owner.sql_seconds == 0.5
    assert owner.pool_checkedout == 5 and owner.pool_checkouts == 1 and owner.pool_connects == 1
    assert owner.counters == {"a": 2, "b": 2}
    assert (owner.cache_loads, owner.cache_load_seconds) == (1, 0.7)
    assert (owner.cache_waits, owner.cache_wait_seconds) == (1, 0.2)


def test_context_modules_import_without_starlette() -> None:
    code = (
        "import sys; import kortravelcommon.web.timing_context, kortravelcommon.web.result_cache;"
        " bad = {'starlette', 'fastapi', 'sqlalchemy'} & set(sys.modules);"
        " assert not bad, bad"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_timing_reexports_the_same_context_objects() -> None:
    pytest.importorskip("starlette")
    from kortravelcommon.web import timing

    for name in ("RequestTiming", "count", "current_timing", "observe_engine",
                 "observe_native_statement", "credit_load", "detached_context",
                 "record_load_wait", "_CURRENT"):
        assert getattr(timing, name) is getattr(timing_context, name)


def test_middleware_samples_attribute_load_sql_to_owner(caplog: pytest.LogCaptureFixture) -> None:
    pytest.importorskip("fastapi")
    httpx = pytest.importorskip("httpx")
    from fastapi import FastAPI
    from sqlalchemy import create_engine, text

    from kortravelcommon.web import timing

    engine = create_engine("sqlite://")
    timing.observe_engine(engine)
    samples: list[timing.RequestSample] = []
    app = FastAPI()
    app.add_middleware(timing.ServerTimingMiddleware, slow_threshold_ms=0,
                       on_complete=samples.append)

    async def scenario() -> None:
        cache: ResultCache[dict] = ResultCache(10_000)
        gate, started = asyncio.Event(), asyncio.Event()

        async def load() -> dict:
            started.set()
            await gate.wait()
            with engine.connect() as connection:
                for n in range(3):
                    connection.execute(text(f"SELECT {n}"))
            return {"v": 1}

        @app.get("/q")
        async def query() -> dict:
            value, _ = await cache.get_or_load("k", load)
            return value

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            first = asyncio.create_task(client.get("/q"))
            await started.wait()
            rest = [asyncio.create_task(client.get("/q")) for _ in range(4)]
            await asyncio.sleep(0.02)
            gate.set()
            responses = await asyncio.gather(first, *rest)
        assert all(r.status_code == 200 and r.json() == {"v": 1} for r in responses)

    with caplog.at_level(logging.WARNING, logger=timing.__name__):
        asyncio.run(scenario())
    owners = [s for s in samples if s.timing.cache_loads]
    waiters = [s for s in samples if s.timing.cache_waits]
    assert len(samples) == 5 and len(owners) == 1 and len(waiters) == 4
    assert owners[0].timing.statements == 3 and owners[0].timing.pool_checkouts == 1
    assert all(s.timing.statements == 0 and s.timing.pool_checkouts == 0 for s in waiters)
    lines = [r.getMessage() for r in caplog.records if "slow_request" in r.getMessage()]
    assert sum("cache_loads=1 cache_load_ms=" in line for line in lines) == 1
    assert sum("cache_waits=1 cache_wait_ms=" in line for line in lines) == 4
