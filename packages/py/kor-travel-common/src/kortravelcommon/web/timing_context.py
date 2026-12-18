# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/read_timing.py
# Modified: 2026-12-18 — ``web.timing``에서 Starlette 없는 계수 문맥을 떼고
#   분리 적재 비용을 맡은 요청에 넘기는 API를 더했다.
"""요청 비용 계수 문맥 — Starlette 없이 import한다.

:class:`RequestTiming`·:func:`current_timing`·:func:`count`·:func:`observe_engine`·
:func:`observe_native_statement`는 ``web.timing``이 그대로 다시 내보낸다(같은 객체). 미들웨어가
필요 없는 곳(라이브러리 client·Dagster resource·``web.result_cache``)은 이 모듈만 import한다.

**분리 적재(detached load)**: 요청 밖 task(빈 ``contextvars`` 문맥)에서 도는 적재 — 예: 결과 캐시의
합쳐진 적재 — 는 요청의 :class:`RequestTiming`을 물려받지 않는다. 그대로 두면 그 SQL은 어느 요청에도
잡히지 않아 적재를 부른 요청의 느린 요청 표본이 ``sql_count=0``이 된다. 그래서:

1. 적재를 시작하는 쪽이 :func:`detached_context`로 문맥을 만든다. 호출자가 관측 중이면 적재 전용
   새 :class:`RequestTiming`을 건 빈 문맥이고, 아니면 그냥 빈 문맥이다(요청 밖에서는 세지 않는다).
2. 적재가 끝나면 **한 요청만** :func:`credit_load`로 그 계수(문장·SQL 시간·pool·앱 계수)를 자기
   계수에 더하고 ``cache_loads``·``cache_load_seconds``를 올린다. 누가 받는지는 적재 쪽 규칙이다
   (``web.result_cache``: 적재를 시작한 요청, 그 요청이 먼저 떠났으면 끝을 본 첫 대기 요청).
3. 나머지 대기 요청은 :func:`record_load_wait`로 ``cache_waits``·``cache_wait_seconds``만 올린다.
   SQL은 더하지 않는다 — 같은 SQL을 여러 요청에 세면 합계가 부풀어 오른다.

그래서 표본을 읽는 쪽은 ``cache_waits > 0``이면 "SQL 0은 다른 요청이 대신 적재해서"로 읽는다.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import Context, ContextVar
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

__all__ = [
    "RequestTiming",
    "count",
    "credit_load",
    "current_timing",
    "detached_context",
    "observe_engine",
    "observe_native_statement",
    "record_load_wait",
]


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
    #: 이 요청이 비용을 넘겨받은 분리 적재 수와 그 적재의 벽시계 합. 적재의 문장·SQL·pool·앱 계수는
    #: 위 필드에 이미 더해져 있다.
    cache_loads: int = 0
    cache_load_seconds: float = 0.0
    #: 다른 요청이 비용을 받은 분리 적재를 기다린 수와 기다린 시간. 그 적재의 SQL은 여기 없다.
    cache_waits: int = 0
    cache_wait_seconds: float = 0.0

    def absorb(self, other: RequestTiming) -> None:
        """``other``의 문장·SQL·pool·앱 계수를 더한다(분리 적재 표시 필드도 더한다)."""
        self.statements += other.statements
        self.sql_seconds += other.sql_seconds
        self.pool_wait_seconds += other.pool_wait_seconds
        self.pool_checkouts += other.pool_checkouts
        self.pool_connects += other.pool_connects
        if other.pool_checkedout is not None:
            self.pool_checkedout = max(other.pool_checkedout, self.pool_checkedout or 0)
        for name, value in other.counters.items():
            self.counters[name] = self.counters.get(name, 0) + value
        self.cache_loads += other.cache_loads
        self.cache_load_seconds += other.cache_load_seconds
        self.cache_waits += other.cache_waits
        self.cache_wait_seconds += other.cache_wait_seconds


_CURRENT: ContextVar[RequestTiming | None] = ContextVar("kortravel_request_timing", default=None)


def current_timing() -> RequestTiming | None:
    return _CURRENT.get()


def _check_counter(name: str) -> None:
    if not (name.isascii() and name.isidentifier()):
        raise ValueError(f"계수 이름은 ASCII 식별자여야 합니다: {name!r}")


def detached_context() -> tuple[Context, RequestTiming | None]:
    """분리 적재용 빈 문맥과 그 적재의 계수.

    호출자가 요청 관측 중이면 새 :class:`RequestTiming`을 건 빈 문맥과 그 계수를, 아니면 빈 문맥과
    ``None``을 준다. 호출자의 다른 ``ContextVar``(읽기 마감 등)는 물려주지 않는다.
    """
    context = Context()
    if _CURRENT.get() is None:
        return context, None
    timing = RequestTiming()
    context.run(_CURRENT.set, timing)
    return context, timing


def credit_load(load: RequestTiming, seconds: float) -> None:
    """분리 적재 ``load``의 비용을 현재 요청 계수에 더한다(``cache_loads`` +1). 요청 밖이면 no-op.

    한 적재는 한 요청에만 넘긴다 — 누가 받는지는 호출자(적재 쪽)가 정한다. 그 시점의 값을 더하므로
    취소된 적재는 그때까지 센 만큼이다.
    """
    timing = _CURRENT.get()
    if timing is None or timing is load:
        return
    timing.absorb(load)
    timing.cache_loads += 1
    timing.cache_load_seconds += seconds


def record_load_wait(seconds: float) -> None:
    """다른 요청이 비용을 받는 분리 적재를 기다렸음을 남긴다(``cache_waits`` +1).

    요청 밖이면 no-op.
    """
    timing = _CURRENT.get()
    if timing is not None:
        timing.cache_waits += 1
        timing.cache_wait_seconds += seconds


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
