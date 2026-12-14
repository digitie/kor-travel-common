# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import asyncio
from types import SimpleNamespace

import pytest

from kortravelcommon.prometheus_http import (
    gauge_refresh_loop,
    instrument_http,
    metric_method,
    metric_route,
)


def test_only_templates_and_bounded_methods_become_labels():
    scope = {"path": "/secret/42", "root_path": "/tenant/42", "query_string": b"key=42"}
    assert metric_route(scope, unmatched="/unmatched") == "/unmatched"
    scope["route"] = SimpleNamespace(path="/items/{id}")
    assert metric_route(scope) == "/items/{id}"
    scope["app_root_path"] = "/proxy"
    assert metric_route(scope, include_root=True) == "/proxy/items/{id}"
    scope["route"] = SimpleNamespace(path="/proxy/items/{id}")
    assert metric_route(scope, include_root=True) == "/proxy/items/{id}"
    scope["fastapi"] = {"effective_route_context": SimpleNamespace(path="/v1/items/{id}")}
    assert metric_route(scope) == "/v1/items/{id}"
    assert metric_method("patch") == "PATCH"
    assert {metric_method(f"X-{n}") for n in range(500)} == {"other"}


@pytest.mark.parametrize("error", [None, RuntimeError(), asyncio.CancelledError()])
def test_http_observation_never_replaces_result_or_leaks_in_flight(error):
    response = SimpleNamespace(status_code=204)
    seen, changes = [], []

    async def call():
        if error is not None:
            raise error
        return response

    def observe(sample, result):
        seen.append((sample, result))
        raise ValueError("broken exporter")

    def change(method, delta):
        changes.append((method, delta))

    request = instrument_http("nonce", call, observe, in_progress=change)
    if error is None:
        assert asyncio.run(request) is response
    else:
        with pytest.raises(type(error)) as caught:
            asyncio.run(request)
        assert caught.value is error
    assert changes == [("other", 1), ("other", -1)]
    [(sample, result)] = seen
    assert sample.method == "other" and sample.duration_seconds >= 0
    assert sample.status_code == (204 if error is None else 500)
    assert sample.exception_type == ("RuntimeError" if isinstance(error, RuntimeError) else None)
    assert result is (response if error is None else None)


def test_refresh_is_serial_retries_timeout_and_joins_on_shutdown():
    async def exercise():
        events = []
        recovered = asyncio.Event()

        async def refresh():
            attempt = events.count("start")
            events.append("start")
            try:
                if attempt == 0:
                    raise RuntimeError("db")
                if attempt == 1:
                    await asyncio.Event().wait()
                if attempt == 2:
                    return 42
                recovered.set()
                await asyncio.Event().wait()
            finally:
                events.append("end")

        async with gauge_refresh_loop(
            refresh,
            events.append,
            interval_seconds=0.001,
            timeout_seconds=0.05,
            on_failure=lambda: events.append("failed"),
        ):
            await asyncio.wait_for(recovered.wait(), timeout=2)
        assert events == ["start", "end", "failed"] * 2 + [
            "start", "end", 42, "start", "end",
        ]

    asyncio.run(exercise())


def test_overdue_load_never_publishes_even_when_cancellation_is_suppressed():
    async def exercise():
        failed = asyncio.Event()
        published = []

        async def refresh():
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                return 42

        async with gauge_refresh_loop(
            refresh, published.append, interval_seconds=60, timeout_seconds=0.01,
            on_failure=failed.set,
        ):
            await asyncio.wait_for(failed.wait(), timeout=2)
        assert published == []

    asyncio.run(exercise())
