# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7 src/kortravelmap/infra/public_read_budget.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Derived-From: kor-travel-weather@b54d0535 src/kortravelweather/read_deadline.py
# Derived-From: kor-travel-weather@b54d0535 packages/kor-travel-weather-api/src/kortravelweather_api/read_limits.py
# Modified: 2026-12-17 — 문맥 마감·문장 상한 계산(동기·비동기)과 마감 연동 pool을 FastAPI 없이 쓰게 묶었다.
"""요청 읽기 마감과 거기서 유도한 문장 상한. FastAPI를 import하지 않는다(SQLAlchemy만).

앱 core(infra·repository)가 쓰는 계층이라 웹 프레임워크에 의존하지 않는다. handler 범위에
마감을 거는 일은 :func:`kortravelcommon.web.deadline.deadline_route`(``read_seconds=``)가 한다.

- 마감은 ``time.monotonic()`` 기준 절대 초다. :data:`READ_DEADLINE` 문맥 값이나 호출자가 직접
  넘긴 값(예: Map처럼 ``session.info``에 실은 값)을 쓴다.
- 문장 상한 = 남은 시간 − ``margin_seconds``(취소 응답과 503 직렬화가 돌아올 여유), 바닥
  ``floor_ms``(PostgreSQL에서 0은 "상한 없음"이다). 여유 이하만 남으면 SQL을 보내기 전에
  :class:`ReadBudgetExceeded`를 올린다. 앱이 그것을 503(예: ``READ_TIMEOUT``)으로 바꾼다.
- 상한은 ``set_config(..., true)``로 transaction 범위에만 건다. pool 연결에 남지 않는다. 값은
  bind로 넘긴다 — 값마다 다른 SQL 문자열이 driver의 prepared statement 캐시를 밀어내지 않게 한다.
- :class:`DeadlineQueuePool`·:class:`DeadlineAsyncQueuePool`은 checkout 대기를 남은 시간까지
  줄인다. 공유 pool의 기준값은 바꾸지 않는다.

**문맥 상속 주의**: ``asyncio.create_task``·``BackgroundTasks``·응답 뒤에 정리되는 yield 의존성
아래에서 시작한 작업은 :data:`READ_DEADLINE`을 물려받는다. 요청이 끝난 뒤 지난 마감을 보면
pool 대기 0·즉시 :class:`ReadBudgetExceeded`가 된다. 마감은 handler 범위에서만 건다.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from typing import Any, Final, Protocol

from sqlalchemy import text
from sqlalchemy.pool import AsyncAdaptedQueuePool, QueuePool

__all__ = [
    "CONTEXT",
    "READ_DEADLINE",
    "DeadlineAsyncQueuePool",
    "DeadlineQueuePool",
    "ReadBudgetExceeded",
    "apply_statement_budget",
    "apply_statement_budget_sync",
    "read_deadline",
    "remaining_read_seconds",
    "statement_budget_params",
    "statement_timeout_ms",
]

#: 요청 읽기 마감(``time.monotonic()`` 기준 절대 초). 없으면 None.
READ_DEADLINE: ContextVar[float | None] = ContextVar("kortravel_read_deadline", default=None)


class _Unset:
    __slots__ = ()


#: "문맥 값을 쓴다"는 표시. ``None``(마감 없음)과 구분한다.
CONTEXT: Final = _Unset()

_LIMITS_SQL = text(
    "SELECT set_config('statement_timeout', :statement, true),"
    " set_config('lock_timeout', :lock, true)"
)
_STATEMENT_SQL = text("SELECT set_config('statement_timeout', :statement, true)")


class ReadBudgetExceeded(Exception):
    """읽기 마감이 지났거나 여유 이하만 남았다. SQL을 보내기 전에 올린다.

    ``TimeoutError``가 아니다 — 남은 시간은 줄기만 하므로 재시도해도 소용없고, ``except
    TimeoutError`` 재시도·흡수 경로가 이 예외를 삼키지 않게 한다.
    """


@contextmanager
def read_deadline(seconds: float) -> Iterator[float]:
    """지금부터 ``seconds`` 뒤를 마감으로 둔다. 바깥 마감이 더 이르면 그것을 유지한다.

    async 문맥(handler·async 의존성)에서 연다. 동기 의존성처럼 진입·정리가 서로 다른 문맥
    복사본에서 돌면 원래 값으로 되돌릴 수 없어 None으로 지운다.
    """
    if not seconds > 0:
        raise ValueError("seconds는 양수여야 합니다.")
    outer = READ_DEADLINE.get()
    value = monotonic() + seconds
    if outer is not None:
        value = min(value, outer)
    reset_point = READ_DEADLINE.set(value)
    try:
        yield value
    finally:
        try:
            READ_DEADLINE.reset(reset_point)
        except ValueError:
            READ_DEADLINE.set(None)


def _deadline(deadline: float | None | _Unset) -> float | None:
    return READ_DEADLINE.get() if isinstance(deadline, _Unset) else deadline


def remaining_read_seconds(deadline: float | None | _Unset = CONTEXT) -> float | None:
    """남은 시간(초). 기본은 :data:`READ_DEADLINE`. ``None``을 넘기면 "마감 없음"이다."""
    value = _deadline(deadline)
    return None if value is None else value - monotonic()


def statement_timeout_ms(
    deadline: float | None | _Unset = CONTEXT,
    *,
    margin_seconds: float = 0.3,
    floor_ms: int = 250,
    cap_seconds: float | None = None,
) -> int | None:
    """남은 시간에서 유도한 문장 상한(ms). 마감이 없으면 None.

    ``deadline``을 생략하면 :data:`READ_DEADLINE`, ``None``이면 마감 없음(문맥을 보지 않는다).
    ``cap_seconds``가 있으면 그보다 길게 걸지 않는다(warmup처럼 문장마다 짧게 끊을 때).
    """
    if floor_ms < 1:
        raise ValueError("floor_ms는 1 이상이어야 합니다(0은 상한 없음).")
    remaining = remaining_read_seconds(deadline)
    if remaining is None:
        return None
    if remaining <= margin_seconds:
        raise ReadBudgetExceeded("읽기 마감이 지났습니다.")
    budget = remaining - margin_seconds
    if cap_seconds is not None:
        budget = min(budget, cap_seconds)
    return max(floor_ms, int(budget * 1000))


def statement_budget_params(
    deadline: float | None | _Unset = CONTEXT,
    *,
    lock_timeout_ms: int | None = 2000,
    margin_seconds: float = 0.3,
    floor_ms: int = 250,
    cap_seconds: float | None = None,
) -> tuple[Any, dict[str, str]] | None:
    """``(SQL, bind 값)`` 또는 마감이 없으면 None. 동기·비동기 실행을 앱이 고를 때 쓴다.

    ``lock_timeout``은 문장 상한보다 길게 걸지 않는다. ``None``이면 지금 값(설정 기본)을 둔다.
    """
    if lock_timeout_ms is not None and lock_timeout_ms < 1:
        raise ValueError("lock_timeout_ms는 1 이상이어야 합니다(0은 상한 없음).")
    timeout = statement_timeout_ms(
        deadline, margin_seconds=margin_seconds, floor_ms=floor_ms, cap_seconds=cap_seconds,
    )
    if timeout is None:
        return None
    if lock_timeout_ms is None:
        return _STATEMENT_SQL, {"statement": f"{timeout}ms"}
    return _LIMITS_SQL, {"statement": f"{timeout}ms", "lock": f"{min(timeout, lock_timeout_ms)}ms"}


class _AsyncExecutes(Protocol):
    async def execute(self, statement: Any, parameters: Any = ..., /) -> Any: ...


class _Executes(Protocol):
    def execute(self, statement: Any, parameters: Any = ..., /) -> Any: ...


def _timeout_of(params: dict[str, str]) -> int:
    return int(params["statement"].removesuffix("ms"))


async def apply_statement_budget(
    executor: _AsyncExecutes, deadline: float | None | _Unset = CONTEXT, **options: Any,
) -> int | None:
    """``AsyncSession``·``AsyncConnection``의 지금 transaction에 상한을 건다. 건 ms를 돌려준다."""
    planned = statement_budget_params(deadline, **options)
    if planned is None:
        return None
    await executor.execute(*planned)
    return _timeout_of(planned[1])


def apply_statement_budget_sync(
    executor: _Executes, deadline: float | None | _Unset = CONTEXT, **options: Any,
) -> int | None:
    """동기 ``Connection``·``Session``용(예: ``after_begin`` listener). 건 ms를 돌려준다."""
    planned = statement_budget_params(deadline, **options)
    if planned is None:
        return None
    executor.execute(*planned)
    return _timeout_of(planned[1])


class _DeadlineTimeout:
    """pool의 checkout 대기 상한을 :data:`READ_DEADLINE`까지 줄인다(기준값은 그대로)."""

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

    def recreate(self) -> Any:
        # QueuePool.recreate()는 timeout=self._timeout을 넘긴다. 마감 문맥 안의 dispose가 줄어든
        # 값을 새 pool의 기준값으로 굳히지 않게, 재생성 동안 문맥 마감을 지운다.
        reset_point = READ_DEADLINE.set(None)
        try:
            return super().recreate()  # type: ignore[misc]
        finally:
            READ_DEADLINE.reset(reset_point)


class DeadlineQueuePool(_DeadlineTimeout, QueuePool):
    """동기 engine용. ``create_engine(..., poolclass=DeadlineQueuePool)``."""


class DeadlineAsyncQueuePool(_DeadlineTimeout, AsyncAdaptedQueuePool):
    """async engine용. ``create_async_engine(..., poolclass=DeadlineAsyncQueuePool)``."""
