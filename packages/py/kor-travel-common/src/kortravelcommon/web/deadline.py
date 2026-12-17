# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/export_guard.py
# Derived-From: kor-travel-weather@b54d0535 src/kortravelweather/read_deadline.py
# Derived-From: kor-travel-map@b4489a1d7 src/kortravelmap/infra/public_read_budget.py
# Modified: 2026-12-17 — handler 상한·읽기 마감·문장 상한·pool 대기 축소를 한 계약으로 묶었다.
"""요청의 시간 경계 두 가지.

1. **handler 전체 상한**(:func:`deadline_route`): 의존성 해석을 포함한 handler를 ``seconds``
   안에 끝내고, 넘으면 앱이 준 예외(보통 503 problem)를 올린다. 앞단 소비자의 read timeout보다
   먼저 code 있는 503을 주려는 것이다. pool checkout의 pre-ping·멈춘 문장처럼 connect·pool
   상한이 덮지 못하는 대기도 끊는다. handler가 :func:`mark_phase`로 표시한 단계가 timeout
   콜백에 넘어가 사유 code를 가를 수 있다(예: 본문 구성 중이면 ``PREPARE_TIMEOUT``).
2. **읽기 마감**(:func:`read_deadline`): 요청 도착 시각에서 센 monotonic 마감을 문맥에 싣는다.
   :func:`apply_statement_budget`이 남은 시간을 transaction 범위 ``statement_timeout``·
   ``lock_timeout``으로 걸고, :class:`DeadlineAsyncQueuePool`·:class:`DeadlineQueuePool`이
   pool 대기를 남은 시간으로 줄인다. 마감이 없는 문맥(Dagster·CLI·관리)은 아무것도 바뀌지 않는다.

남은 시간이 여유(``margin_seconds``) 이하이면 SQL을 보내지 않고 :class:`ReadBudgetExceeded`를
올린다. 앱이 그것을 503(예: ``READ_TIMEOUT``)으로 바꾼다. 문장 상한은 바닥(``floor_ms``)
아래로 내리지 않는다 — PostgreSQL에서 0은 "상한 없음"이다.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic
from typing import Any, Protocol

from fastapi import Request, Response
from fastapi.routing import APIRoute
from sqlalchemy import text
from sqlalchemy.pool import AsyncAdaptedQueuePool, QueuePool

__all__ = [
    "READ_DEADLINE",
    "DeadlineAsyncQueuePool",
    "DeadlineQueuePool",
    "ReadBudgetExceeded",
    "apply_statement_budget",
    "current_phase",
    "deadline_route",
    "mark_phase",
    "read_deadline",
    "remaining_read_seconds",
    "statement_timeout_ms",
]

#: 요청 읽기 마감(``time.monotonic()`` 기준 절대 초). 없으면 None.
READ_DEADLINE: ContextVar[float | None] = ContextVar("kortravel_read_deadline", default=None)
_SET_LIMITS_SQL = text(
    "SELECT set_config('statement_timeout', :statement, true),"
    " set_config('lock_timeout', :lock, true)"
)


class ReadBudgetExceeded(TimeoutError):
    """읽기 마감이 지났거나 여유 이하만 남았다. SQL을 보내기 전에 올린다."""


@dataclass
class _Phase:
    name: str | None = None


_PHASE: ContextVar[_Phase | None] = ContextVar("kortravel_deadline_phase", default=None)


def mark_phase(name: str) -> None:
    """지금 요청이 ``name`` 단계에 들어갔음을 표시한다. :func:`deadline_route` 밖이면 no-op."""
    phase = _PHASE.get()
    if phase is not None:
        phase.name = name


def current_phase() -> str | None:
    phase = _PHASE.get()
    return None if phase is None else phase.name


OnTimeout = Callable[[Request, str | None], Exception]


def deadline_route(seconds: float, *, on_timeout: OnTimeout) -> type[APIRoute]:
    """handler를 ``seconds`` 안에 끝내는 ``APIRoute`` class를 만든다.

    ``APIRouter(route_class=deadline_route(25, on_timeout=...))``로 쓴다. ``on_timeout(request,
    phase)``가 돌려준 예외를 ``raise ... from TimeoutError``로 올린다. handler 안에서 난
    ``TimeoutError``(예: DB 접속 timeout)는 상한 초과가 아니므로 그대로 올라간다.
    """
    if not seconds > 0:
        raise ValueError("seconds는 양수여야 합니다.")

    class DeadlineRoute(APIRoute):
        def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
            original = super().get_route_handler()

            async def handler(request: Request) -> Response:
                phase = _Phase()
                token = _PHASE.set(phase)
                deadline = asyncio.timeout(seconds)
                try:
                    async with deadline:
                        return await original(request)
                except TimeoutError as exc:
                    if not deadline.expired():
                        raise
                    raise on_timeout(request, phase.name) from exc
                finally:
                    _PHASE.reset(token)

            return handler

    DeadlineRoute.__name__ = DeadlineRoute.__qualname__ = f"DeadlineRoute{int(seconds * 1000)}ms"
    return DeadlineRoute


@contextmanager
def read_deadline(seconds: float) -> Iterator[float]:
    """지금부터 ``seconds`` 뒤를 읽기 마감으로 둔다. 바깥 마감이 더 이르면 그것을 유지한다."""
    if not seconds > 0:
        raise ValueError("seconds는 양수여야 합니다.")
    outer = READ_DEADLINE.get()
    value = monotonic() + seconds
    if outer is not None:
        value = min(value, outer)
    token = READ_DEADLINE.set(value)
    try:
        yield value
    finally:
        READ_DEADLINE.reset(token)


def remaining_read_seconds(deadline: float | None = None) -> float | None:
    """남은 시간(초). ``deadline``을 생략하면 :data:`READ_DEADLINE`. 마감이 없으면 None."""
    value = READ_DEADLINE.get() if deadline is None else deadline
    return None if value is None else value - monotonic()


def statement_timeout_ms(
    deadline: float | None = None,
    *,
    margin_seconds: float = 0.3,
    floor_ms: int = 250,
    cap_seconds: float | None = None,
) -> int | None:
    """남은 시간에서 유도한 문장 상한(ms). 마감이 없으면 None.

    상한 = 남은 시간 − ``margin_seconds``(취소 응답과 503 직렬화가 돌아올 여유), 바닥 ``floor_ms``.
    ``cap_seconds``가 있으면 그보다 길게 걸지 않는다(warmup처럼 문장마다 짧게 끊을 때).
    """
    remaining = remaining_read_seconds(deadline)
    if remaining is None:
        return None
    if remaining <= margin_seconds:
        raise ReadBudgetExceeded("읽기 마감이 지났습니다.")
    budget = remaining - margin_seconds
    if cap_seconds is not None:
        budget = min(budget, cap_seconds)
    return max(floor_ms, int(budget * 1000))


class _Executes(Protocol):
    async def execute(self, statement: Any, parameters: Any = ..., /) -> Any: ...


async def apply_statement_budget(
    executor: _Executes,
    deadline: float | None = None,
    *,
    lock_timeout_ms: int | None = 2000,
    margin_seconds: float = 0.3,
    floor_ms: int = 250,
    cap_seconds: float | None = None,
) -> int | None:
    """남은 시간을 이 transaction의 ``statement_timeout``(과 ``lock_timeout``)으로 건다.

    ``executor``는 ``AsyncSession`` 또는 ``AsyncConnection``이다. 마감이 없으면 no-op(None).
    ``set_config(..., true)``라 transaction이 끝나면 사라져 pool 연결에 남지 않는다. 값은 bind로
    넘긴다 — 값마다 다른 SQL 문자열이 driver의 prepared statement 캐시를 밀어내지 않게 한다.
    ``lock_timeout``은 문장 상한보다 길게 걸지 않는다. ``None``이면 지금 값(설정 기본)을 유지한다.
    """
    timeout = statement_timeout_ms(
        deadline, margin_seconds=margin_seconds, floor_ms=floor_ms, cap_seconds=cap_seconds,
    )
    if timeout is None:
        return None
    lock = "" if lock_timeout_ms is None else f"{min(timeout, lock_timeout_ms)}ms"
    if lock:
        await executor.execute(_SET_LIMITS_SQL, {"statement": f"{timeout}ms", "lock": lock})
    else:
        await executor.execute(
            text("SELECT set_config('statement_timeout', :statement, true)"),
            {"statement": f"{timeout}ms"},
        )
    return timeout


class _DeadlineTimeout:
    """pool의 checkout 대기 상한을 :data:`READ_DEADLINE`까지 줄인다.

    공유 pool의 기준값은 바꾸지 않는다. 마감이 없는 문맥(수집·관리)은 기준값 그대로다.
    """

    _kortravel_baseline_timeout: float

    @property
    def _timeout(self) -> float:
        deadline = READ_DEADLINE.get()
        baseline = self._kortravel_baseline_timeout
        if deadline is None:
            return baseline
        return min(baseline, max(0.0, deadline - monotonic()))

    @_timeout.setter
    def _timeout(self, value: float) -> None:
        self._kortravel_baseline_timeout = value


class DeadlineQueuePool(_DeadlineTimeout, QueuePool):
    """동기 engine용. ``create_engine(..., poolclass=DeadlineQueuePool)``."""


class DeadlineAsyncQueuePool(_DeadlineTimeout, AsyncAdaptedQueuePool):
    """async engine용. ``create_async_engine(..., poolclass=DeadlineAsyncQueuePool)``."""
