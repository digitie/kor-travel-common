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


def test_status_class_buckets_http_codes():
    from kortravelcommon.prometheus_http import status_class

    assert [status_class(code) for code in (200, 204, 301, 404, 500, 503, 599)] == [
        "2xx", "2xx", "3xx", "4xx", "5xx", "5xx", "5xx"
    ]
    assert [status_class(code) for code in (0, 99, 600, -1, True, "500")] == ["other"] * 6


def test_initialize_closed_labels_creates_zero_children():
    from prometheus_client import CollectorRegistry, Counter, generate_latest

    from kortravelcommon.prometheus_http import initialize_closed_labels

    registry = CollectorRegistry()
    counter = Counter("app_issues_total", "issues", ("kind", "code"), registry=registry)
    created = initialize_closed_labels(counter, {"kind": ["a", "b"], "code": ["X", "Y", "Z"]})
    assert created == 6
    text = generate_latest(registry).decode()
    for kind in "ab":
        for code in "XYZ":
            assert f'app_issues_total{{code="{code}",kind="{kind}"}} 0.0' in text

    single = Counter("single_total", "s", ("issue",), registry=registry)
    assert initialize_closed_labels(single, ["one", "two"]) == 2
    pair = Counter("pair_total", "p", ("a", "b"), registry=registry)
    assert initialize_closed_labels(pair, [("x", "y"), {"a": "q", "b": "r"}]) == 2
    text = generate_latest(registry).decode()
    assert 'single_total{issue="two"} 0.0' in text
    assert 'pair_total{a="x",b="y"} 0.0' in text
    assert 'pair_total{a="q",b="r"} 0.0' in text


def test_initialize_closed_labels_keeps_existing_values_and_rejects_bare_strings():
    from prometheus_client import CollectorRegistry, Counter, generate_latest

    from kortravelcommon.prometheus_http import initialize_closed_labels

    registry = CollectorRegistry()
    counter = Counter("seen_total", "s", ("issue",), registry=registry)
    counter.labels("one").inc(3)
    initialize_closed_labels(counter, ["one"])
    assert 'seen_total{issue="one"} 3.0' in generate_latest(registry).decode()
    with pytest.raises(ValueError):
        initialize_closed_labels(counter, {"issue": "one"})


def test_manual_labels_escape_once_without_adding_another_sample():
    from kortravelcommon.prometheus_http import escape_label_value

    raw = '한글\\n"\nother_metric 1\\'
    assert escape_label_value(raw) == '한글\\\\n\\"\\nother_metric 1\\\\'
    assert escape_label_value("/items/{id}") == "/items/{id}"
