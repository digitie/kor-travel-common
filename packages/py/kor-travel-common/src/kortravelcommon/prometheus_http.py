# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""HTTP 계측과 scrape 밖의 gauge 갱신. 지표·레지스트리·DB 세션은 앱이 소유한다."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from itertools import product
from time import perf_counter
from typing import Any, Protocol, TypeVar

__all__ = [
    "HttpObservation",
    "escape_label_value",
    "gauge_refresh_loop",
    "initialize_closed_labels",
    "instrument_http",
    "metric_method",
    "metric_route",
    "status_class",
]

_LOG = logging.getLogger(__name__)
_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})


def escape_label_value(value: str) -> str:
    """Prometheus 텍스트의 따옴표 안에 넣을 원본 라벨 값을 한 번만 이스케이프한다.

    수동 렌더러용이다. 라벨의 허용 범위는 앱이 정하고 클라이언트 라이브러리에
    넘기는 값에는 사용하지 않는다.
    """
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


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


def status_class(status_code: int) -> str:
    """HTTP 상태 코드를 ``"2xx"``·``"5xx"`` 꼴 라벨로(100~599 밖은 ``"other"``).

    경보 규칙이 ``status_class="5xx"``로 고르는 라벨이다(weather ``ktw_http_requests_total``).
    """
    if isinstance(status_code, bool) or not isinstance(status_code, int):
        return "other"
    return f"{status_code // 100}xx" if 100 <= status_code <= 599 else "other"


def initialize_closed_labels(
    metric: Any,
    values: Mapping[str, Iterable[str]] | Iterable[str | Sequence[str] | Mapping[str, str]],
) -> int:
    """닫힌 라벨 집합의 counter·gauge child를 시작 시 0으로 만든다. 만든 child 수를 돌려준다.

    ``increase()``·``rate()``는 첫 sample이 1인 새 시계열을 "증가 없음"으로 읽는다 — 사건이 일어날
    때 처음 만들어지는 child는 첫 사건(재시작 뒤 첫 사건도)에 경보를 울리지 못한다. 값이 코드에
    열거되는 라벨(원인 코드·reason·issue)은 ``metric.labels(...)``를 미리 불러 0으로 내보낸다.
    그 지표를 내보내는 **모든 프로세스**에서 불러야 한다(API와 수집 worker는 각자 registry다).

    ``values``는 둘 중 하나다.

    - ``{"label": ["a", "b"], …}`` — 라벨별 값의 곱(데카르트 곱)으로 child를 만든다.
    - child 목록 — 원소가 문자열이면 라벨 하나, 시퀀스면 위치 인자, 매핑이면 이름 인자다.

    열린 라벨(``route``·사용자 값)에는 쓰지 않는다. 이미 있는 child는 값을 바꾸지 않는다.
    """
    if isinstance(values, Mapping):
        names = list(values)
        axes = []
        for name in names:
            axis = values[name]
            if isinstance(axis, (str, bytes)):
                raise ValueError(f"{name}: 값 목록이어야 합니다(문자열 하나가 아님).")
            axes.append(tuple(axis))
        children: list[Any] = [dict(zip(names, combo, strict=True)) for combo in product(*axes)]
    else:
        children = list(values)
    for child in children:
        if isinstance(child, str):
            metric.labels(child)
        elif isinstance(child, Mapping):
            metric.labels(**child)
        else:
            metric.labels(*child)
    return len(children)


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


async def instrument_http[R: _Response](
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
async def gauge_refresh_loop[Snapshot](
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
