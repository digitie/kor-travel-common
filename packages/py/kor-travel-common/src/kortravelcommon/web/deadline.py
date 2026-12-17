# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/export_guard.py
# Modified: 2026-12-17 — 상한 초과 응답과 단계 표시를 주입받고 handler 범위 읽기 마감을 더했다.
"""handler 전체 상한 route.

:func:`deadline_route`는 의존성 해석을 포함한 handler를 ``seconds`` 안에 끝내고, 넘으면 앱이 준
예외(보통 503 problem)를 올린다. 앞단 소비자의 read timeout보다 먼저 code 있는 503을 주려는
것이다. pool checkout의 pre-ping·멈춘 문장처럼 connect·pool 상한이 덮지 못하는 대기도 끊는다.
handler가 :func:`mark_phase`로 표시한 단계가 콜백에 넘어가 사유 code를 가를 수 있다(예: 본문
구성 중이면 ``PREPARE_TIMEOUT``).

``read_seconds``를 주면 같은 범위에서만 :data:`~kortravelcommon.web.read_budget.READ_DEADLINE`을
건다. handler가 끝나면 되돌리므로 응답 뒤 background·stream 본문이 지난 마감을 물려받지 않는다.
stream 본문 전송은 handler 반환 뒤라 두 상한 모두 밖이다(원천과 같다).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from fastapi import Request, Response
from fastapi.routing import APIRoute

from .read_budget import read_deadline

__all__ = ["current_phase", "deadline_route", "mark_phase"]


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


def deadline_route(
    seconds: float, *, on_timeout: OnTimeout, read_seconds: float | None = None,
) -> type[APIRoute]:
    """handler를 ``seconds`` 안에 끝내는 ``APIRoute`` class를 만든다.

    ``APIRouter(route_class=deadline_route(25, on_timeout=...))``로 쓴다. ``on_timeout(request,
    phase)``가 돌려준 예외를 ``raise ... from TimeoutError``로 올린다. handler 안에서 난
    ``TimeoutError``(예: DB 접속 timeout)는 상한 초과가 아니므로 그대로 올라간다.
    ``read_seconds``는 handler 범위 읽기 마감이다(보통 ``seconds``보다 조금 짧게).
    """
    if not seconds > 0:
        raise ValueError("seconds는 양수여야 합니다.")
    if read_seconds is not None and not read_seconds > 0:
        raise ValueError("read_seconds는 양수여야 합니다.")

    class DeadlineRoute(APIRoute):
        def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
            original = super().get_route_handler()

            async def run(request: Request) -> Response:
                if read_seconds is None:
                    return await original(request)
                with read_deadline(read_seconds):
                    return await original(request)

            async def handler(request: Request) -> Response:
                phase = _Phase()
                reset_point = _PHASE.set(phase)
                deadline = asyncio.timeout(seconds)
                try:
                    async with deadline:
                        return await run(request)
                except TimeoutError as exc:
                    if not deadline.expired():
                        raise
                    raise on_timeout(request, phase.name) from exc
                finally:
                    _PHASE.reset(reset_point)

            return handler

    DeadlineRoute.__name__ = DeadlineRoute.__qualname__ = f"DeadlineRoute{int(seconds * 1000)}ms"
    return DeadlineRoute
