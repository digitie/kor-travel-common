# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""HTTP 계측과 scrape 밖의 gauge 갱신. 지표·레지스트리·DB 세션은 앱이 소유한다."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Protocol, TypeVar

__all__ = [
    "HttpObservation",
    "gauge_refresh_loop",
    "instrument_http",
    "metric_method",
    "metric_route",
]

_LOG = logging.getLogger(__name__)
_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})


def metric_method(method: str) -> str:
    """임의의 HTTP 메서드가 새 시계열을 만들지 않게 한다."""
    name = method.upper()
    return name if name in _METHODS else "other"


def metric_route(
    scope: Mapping[str, Any], *, unmatched: str = "__unmatched__", include_root: bool = False
) -> str:
    """FastAPI의 include_router 접두사가 반영된 템플릿을 우선한다.

    path·query_string은 사용하지 않는다. 접두사가 필요한 앱도 동적 Mount에서
    식별자가 포함되는 root_path 대신 서버가 정한 app_root_path만 쓴다.
    """
    fastapi = scope.get("fastapi")
    if isinstance(fastapi, Mapping):
        path = getattr(fastapi.get("effective_route_context"), "path", None)
        if isinstance(path, str) and path:
            return path
    path = getattr(scope.get("route"), "path", None)
    if not isinstance(path, str) or not path:
        return unmatched
    if include_root:
        root = scope.get("app_root_path", scope.get("root_path"))
        if isinstance(root, str):
            prefix = root.rstrip("/")
            if prefix and path != prefix and not path.startswith(prefix + "/"):
                return prefix + path
    return path


class _Response(Protocol):
    @property
    def status_code(self) -> int: ...


_R = TypeVar("_R", bound=_Response)
_Snapshot = TypeVar("_Snapshot")


@dataclass(frozen=True, slots=True)
class HttpObservation:
    method: str
    status_code: int
    duration_seconds: float
    exception_type: str | None


async def instrument_http(
    method: str,
    call: Callable[[], Awaitable[_R]],
    observe: Callable[[HttpObservation, _R | None], None],
    *,
    in_progress: Callable[[str, int], None] | None = None,
) -> _R:
    """라우팅 뒤 한 번 기록한다. 계측 오류가 응답·예외·취소를 바꾸지 않는다."""
    method = metric_method(method)
    start = perf_counter()
    active = False
    if in_progress is not None:
        try:
            in_progress(method, 1)
            active = True
        except Exception:
            _LOG.exception("HTTP in-flight increment failed")
    response = None
    error = None
    try:
        response = await call()
        return response
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        try:
            status = response.status_code if response is not None else 500
            sample = HttpObservation(method, status, max(0.0, perf_counter() - start), error)
            observe(sample, response)
        except Exception:
            _LOG.exception("HTTP observation failed")
        finally:
            if active and in_progress is not None:
                try:
                    in_progress(method, -1)
                except Exception:
                    _LOG.exception("HTTP in-flight decrement failed")


@asynccontextmanager
async def gauge_refresh_loop(
    load: Callable[[], Awaitable[_Snapshot]],
    publish: Callable[[_Snapshot], None],
    *,
    interval_seconds: float,
    timeout_seconds: float,
    on_failure: Callable[[], None],
) -> AsyncIterator[None]:
    """수명 주기마다 단일 작업으로 즉시 갱신하고 완료 후 다음 주기까지 기다린다.

    세션 정리까지 성공한 스냅샷만 publish에 넘긴다. 게시 중에는 양보하지 않는다.
    실패·시간 초과 시 기존 값은 남기고 실패 상태만 표시한다.
    """
    for seconds in (interval_seconds, timeout_seconds):
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("refresh interval and timeout must be positive and finite")

    async def run() -> None:
        while True:
            try:
                async with asyncio.timeout(timeout_seconds) as deadline:
                    snapshot = await load()
                if deadline.expired():
                    raise TimeoutError("gauge refresh deadline exceeded")
                if asyncio.current_task().cancelling():
                    return
                publish(snapshot)
            except Exception:
                _LOG.exception("Prometheus gauge refresh failed")
                try:
                    on_failure()
                except Exception:
                    _LOG.exception("Prometheus failure indicator update failed")
            await asyncio.sleep(interval_seconds)

    task = asyncio.create_task(run(), name="prometheus-gauge-refresh")
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
