# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/read_timing.py
# Modified: 2026-12-17 — 앱별 계수를 이름으로 받고 임계·항상 기록 경로·완료 콜백을 주입받게 했다.
# Modified: 2026-12-18 — 계수 문맥을 Starlette 없는 ``timing_context``로 옮기고
#   분리 적재 표시를 로그에 더했다.
"""요청 비용 관측: ``Server-Timing`` 헤더와 느린 요청 한 줄 로그.

본문·질의·매개변수·실제 경로 값(ID·query)은 남기지 않는다. route template와 비용만 남긴다.

``Server-Timing`` 필드(순서 고정, 앱 계수는 뒤에 붙는다):
``app;dur`` 전체 · ``sql;dur`` 문장 왕복 합 · ``sql_count;desc`` 문장 수 · ``cpu;dur`` 프로세스
CPU(모든 thread) · ``pool;dur`` pool checkout 대기 합 · ``loop_cpu;dur`` event loop thread CPU ·
``<계수>;desc``. ``counters=``로 미리 등록한 계수는 0이어도 등록 순서대로 싣고, 그 밖의 계수는
처음 센 순서로 뒤에 붙는다.

헤더는 기본으로 끈다(``header=False``). ``sql_count``·``pool``은 결과 캐시 적중·내부 부하를 공개
client에 드러내므로, 내부 소비자(서비스 간 호출)용 경로에서만 켜거나 edge에서 지운다.

로그는 ``slow_threshold_ms`` 이상이거나 ``always_log_prefixes`` 경로일 때 WARNING 한 줄이다(운영
uvicorn은 앱 logger에 handler가 없어 WARNING 미만은 버려진다). ``on_complete``를 주면 같은 값을
:class:`RequestSample`로 넘긴다 — 표본 저장(geo ``slow_observability``)·지표는 앱 몫이다.

:func:`observe_engine`은 SQLAlchemy engine에 문장·pool 계수 listener를 건다. 요청 밖(수집·CLI)
에서는 아무것도 세지 않는다.

계수 문맥(:class:`RequestTiming`·:func:`count`·:func:`observe_engine` 등)은 Starlette
없이 import하는 ``web.timing_context``가 정본이고 이 모듈은 같은 객체를 다시 내보낸다.
미들웨어가 필요 없는 곳은 ``web.timing_context``를 쓴다. 결과 캐시처럼 요청 밖 task에서 도는
적재의 비용은 적재를 맡은 요청이 넘겨받고(``cache_loads``·``cache_load_ms``), 그 적재를
기다리기만 한 요청은 ``cache_waits``·``cache_wait_ms``로 표시된다 — 로그 줄은 이 값이 0이
아닐 때만 끝에 붙인다. ``Server-Timing`` 헤더는 그대로다.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter, process_time, thread_time

from starlette.routing import Mount
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# 계수 문맥은 Starlette 없는 ``timing_context``가 정본이다. 같은 객체를 다시 내보낸다.
from .timing_context import (
    _CURRENT,
    RequestTiming,
    _check_counter,
    count,
    credit_load,
    current_timing,
    detached_context,
    observe_engine,
    observe_native_statement,
    record_load_wait,
)

__all__ = [
    "RequestSample",
    "RequestTiming",
    "ServerTimingMiddleware",
    "count",
    "credit_load",
    "current_timing",
    "detached_context",
    "observe_engine",
    "observe_native_statement",
    "record_load_wait",
    "route_label",
]

logger = logging.getLogger(__name__)


def route_label(scope: Scope) -> str:
    """로그용 route template. 실제 경로 값은 쓰지 않는다. 라우터가 못 고른 요청은 ``unmatched``."""
    route = scope.get("route")
    path = getattr(route, "path", None)
    if path:
        return f"{path}/*" if isinstance(route, Mount) else path
    if isinstance(route, Mount):
        return "/*"
    return "unmatched"


def _cache_fields(timing: RequestTiming) -> list[str]:
    fields = []
    if timing.cache_loads:
        fields += [f"cache_loads={timing.cache_loads}",
                   f"cache_load_ms={timing.cache_load_seconds * 1000:.3f}"]
    if timing.cache_waits:
        fields += [f"cache_waits={timing.cache_waits}",
                   f"cache_wait_ms={timing.cache_wait_seconds * 1000:.3f}"]
    return fields


@dataclass(frozen=True, slots=True)
class RequestSample:
    route: str
    method: str
    status: int | str
    started_at: datetime
    duration_ms: float
    cpu_ms: float
    loop_cpu_ms: float
    timing: RequestTiming
    slow: bool
    error: str
    inflight_start: int
    inflight_end: int


class ServerTimingMiddleware:
    """요청마다 :class:`RequestTiming`을 열고 ``Server-Timing``을 싣고 느린 요청을 남긴다."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        slow_threshold_ms: float = 1000,
        path_thresholds_ms: Mapping[str, float] | None = None,
        always_log_prefixes: Iterable[str] = (),
        header: bool = False,
        counters: Iterable[str] = (),
        always_label: str = "request_logged",
        on_complete: Callable[[RequestSample], None] | None = None,
    ) -> None:
        if slow_threshold_ms < 0 or any(v < 0 for v in (path_thresholds_ms or {}).values()):
            raise ValueError("임계는 0 이상이어야 합니다.")
        self.app = app
        self.slow_threshold_ms = slow_threshold_ms
        # 긴 접두어가 먼저 맞게 정렬한다.
        self.path_thresholds = sorted(
            (path_thresholds_ms or {}).items(), key=lambda item: len(item[0]), reverse=True,
        )
        self.always_log_prefixes = tuple(always_log_prefixes)
        self.header = header
        self.counters = tuple(counters)
        for name in self.counters:
            _check_counter(name)
        self.always_label = always_label
        self.on_complete = on_complete
        self._inflight = 0

    def _threshold(self, path: str) -> float:
        for prefix, value in self.path_thresholds:
            if path.startswith(prefix):
                return value
        return self.slow_threshold_ms

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        timing = RequestTiming(counters=dict.fromkeys(self.counters, 0))
        reset_point = _CURRENT.set(timing)
        self._inflight += 1
        inflight_start = self._inflight
        started_at = datetime.now(UTC)
        started, cpu_started, loop_started = perf_counter(), process_time(), thread_time()
        status: int | str = "none"
        error = "none"

        async def timed_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                if self.header:
                    fields = [
                        f"app;dur={(perf_counter() - started) * 1000:.3f}",
                        f"sql;dur={timing.sql_seconds * 1000:.3f}",
                        f'sql_count;desc="{timing.statements}"',
                        f"cpu;dur={(process_time() - cpu_started) * 1000:.3f}",
                        f"pool;dur={timing.pool_wait_seconds * 1000:.3f}",
                        f"loop_cpu;dur={(thread_time() - loop_started) * 1000:.3f}",
                        *(f'{name};desc="{value}"' for name, value in timing.counters.items()),
                    ]
                    message = {**message, "headers": [
                        *message.get("headers", []),
                        (b"server-timing", ", ".join(fields).encode("ascii")),
                    ]}
            await send(message)

        try:
            await self.app(scope, receive, timed_send)
        except BaseException as exc:
            # 예외 메시지는 SQL·접속정보를 담을 수 있어 class 이름만 남긴다.
            error = type(exc).__name__
            if status == "none" and isinstance(exc, Exception):
                status = 500
            raise
        finally:
            self._inflight -= 1
            _CURRENT.reset(reset_point)
            self._finish(scope, timing, started_at, started, cpu_started, loop_started,
                         status, error, inflight_start)

    def _finish(self, scope: Scope, timing: RequestTiming, started_at: datetime, started: float,
                cpu_started: float, loop_started: float, status: int | str, error: str,
                inflight_start: int) -> None:
        path = str(scope.get("path", ""))
        duration = (perf_counter() - started) * 1000
        slow = duration >= self._threshold(path)
        always = bool(self.always_log_prefixes) and path.startswith(self.always_log_prefixes)
        if not (slow or always or self.on_complete is not None):
            return
        sample = RequestSample(
            route=route_label(scope), method=str(scope.get("method", "-")), status=status,
            started_at=started_at, duration_ms=duration,
            cpu_ms=(process_time() - cpu_started) * 1000,
            loop_cpu_ms=(thread_time() - loop_started) * 1000, timing=timing, slow=slow,
            error=error, inflight_start=inflight_start, inflight_end=self._inflight,
        )
        if slow or always:
            counters = " ".join(
                [f"{k}={v}" for k, v in timing.counters.items()] + _cache_fields(timing),
            )
            logger.warning(
                "%s route=%s method=%s status=%s start=%s duration_ms=%.3f sql_count=%s "
                "sql_ms=%.3f cpu_ms=%.3f loop_cpu_ms=%.3f pool_ms=%.3f pool_checkouts=%s "
                "pool_connects=%s pool_checkedout=%s inflight_start=%s inflight_end=%s error=%s%s",
                "slow_request" if slow else self.always_label, sample.route, sample.method,
                status, started_at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                duration, timing.statements, timing.sql_seconds * 1000, sample.cpu_ms,
                sample.loop_cpu_ms, timing.pool_wait_seconds * 1000, timing.pool_checkouts,
                timing.pool_connects,
                "none" if timing.pool_checkedout is None else timing.pool_checkedout,
                inflight_start, self._inflight, error, f" {counters}" if counters else "",
            )
        if self.on_complete is not None:
            try:
                self.on_complete(sample)
            except Exception:
                # 원문·traceback은 SQL·DSN을 담을 수 있어 종류만 남긴다.
                logger.warning("요청 관측 콜백 실패 type=%s", sys.exc_info()[0].__name__)  # type: ignore[union-attr]
