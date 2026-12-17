# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/read_timing.py
# Modified: 2026-12-17 — 앱별 계수를 이름으로 받고 임계·항상 기록 경로·완료 콜백을 주입받게 했다.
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
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import perf_counter, process_time, thread_time
from typing import Any

from starlette.routing import Mount
from starlette.types import ASGIApp, Message, Receive, Scope, Send

__all__ = [
    "RequestSample",
    "RequestTiming",
    "ServerTimingMiddleware",
    "count",
    "current_timing",
    "observe_engine",
    "observe_native_statement",
    "route_label",
]

logger = logging.getLogger(__name__)


@dataclass
class RequestTiming:
    statements: int = 0
    sql_seconds: float = 0.0
    #: pool에서 연결을 받기까지(대기열 + 새 연결 + pre-ping) 합. SQL 시간 밖 구간이다.
    pool_wait_seconds: float = 0.0
    pool_checkouts: int = 0
    #: 이 요청 중 새로 만든 DB 연결 수. 0이 아니면 연결 수립 비용이 섞인다.
    pool_connects: int = 0
    #: 연결을 받은 직후 pool의 사용 중 연결 수 최댓값(QueuePool 계열만).
    pool_checkedout: int | None = None
    counters: dict[str, int] = field(default_factory=dict)


_CURRENT: ContextVar[RequestTiming | None] = ContextVar("kortravel_request_timing", default=None)


def current_timing() -> RequestTiming | None:
    return _CURRENT.get()


def _check_counter(name: str) -> None:
    if not (name.isascii() and name.isidentifier()):
        raise ValueError(f"계수 이름은 ASCII 식별자여야 합니다: {name!r}")


@contextmanager
def observe_native_statement() -> Iterator[None]:
    """SQLAlchemy cursor hook 밖의 문장(예: driver native COPY)을 같은 요청 계수에 더한다.

    성공한 문장만 시간을 더한다(cursor hook과 같다).
    """
    timing = _CURRENT.get()
    started = perf_counter()
    if timing is not None:
        timing.statements += 1
    yield
    if timing is not None:
        timing.sql_seconds += perf_counter() - started


def count(name: str, amount: int = 1) -> None:
    """앱 계수(예: ``page_builds``)를 올린다. 요청 밖이면 no-op.

    이름은 ASCII 식별자다(헤더에 실린다).
    """
    _check_counter(name)
    timing = _CURRENT.get()
    if timing is not None:
        timing.counters[name] = timing.counters.get(name, 0) + amount


def _wrap_pool(pool: Any) -> None:
    # pool checkout 이벤트는 연결을 받은 뒤에만 와 대기 시작을 모른다. engine은 모든 연결을
    # pool.connect()로 받으므로 그 호출을 감싸 대기열·새 연결·pre-ping을 함께 잰다.
    if getattr(pool, "_kortravel_timing", False):
        return
    connect = pool.connect

    def timed_connect() -> Any:
        timing = _CURRENT.get()
        if timing is None:
            return connect()
        started = perf_counter()
        try:
            return connect()
        finally:
            timing.pool_wait_seconds += perf_counter() - started
            timing.pool_checkouts += 1
            checkedout = getattr(pool, "checkedout", None)
            if callable(checkedout):
                timing.pool_checkedout = max(checkedout(), timing.pool_checkedout or 0)

    pool.connect = timed_connect
    pool._kortravel_timing = True


def observe_engine(engine: Any) -> None:
    """동기 ``Engine`` 또는 ``AsyncEngine``에 계수 listener를 건다(한 번만)."""
    from sqlalchemy import event

    sync_engine = getattr(engine, "sync_engine", engine)
    if sync_engine is None:  # 옵션만 검증하는 시험 대역
        return
    if getattr(sync_engine, "_kortravel_timing", False):
        return
    sync_engine._kortravel_timing = True

    @event.listens_for(sync_engine, "before_cursor_execute")
    def before(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        timing = _CURRENT.get()
        if timing is not None:
            timing.statements += 1
            context._kortravel_timing = (timing, perf_counter())

    @event.listens_for(sync_engine, "after_cursor_execute")
    def after(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        measured = getattr(context, "_kortravel_timing", None)
        if measured is not None:
            timing, started = measured
            timing.sql_seconds += perf_counter() - started

    @event.listens_for(sync_engine, "connect")
    def connected(dbapi_connection, connection_record):  # noqa: ANN001
        timing = _CURRENT.get()
        if timing is not None:
            timing.pool_connects += 1

    @event.listens_for(sync_engine, "engine_disposed")
    def disposed(disposed_engine):  # noqa: ANN001
        _wrap_pool(disposed_engine.pool)

    _wrap_pool(sync_engine.pool)


def route_label(scope: Scope) -> str:
    """로그용 route template. 실제 경로 값은 쓰지 않는다. 라우터가 못 고른 요청은 ``unmatched``."""
    route = scope.get("route")
    path = getattr(route, "path", None)
    if path:
        return f"{path}/*" if isinstance(route, Mount) else path
    if isinstance(route, Mount):
        return "/*"
    return "unmatched"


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
            counters = " ".join(f"{k}={v}" for k, v in timing.counters.items())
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
