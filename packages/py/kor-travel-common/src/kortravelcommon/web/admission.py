# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@fa8f1e7b src/kortravelgeo/api/admission.py
# Modified: 2026-12-17 — 경로→scope 판정과 응답·관측을 주입받는 순수 ASGI 미들웨어로 바꿨다.
"""공개 API의 프로세스 안 동시성 입장 제한(backpressure).

scope마다 ``asyncio.Semaphore`` 하나다. 요청 하나가 여러 scope(예: 엔드포인트 scope + 공유
전체 예산)를 차례로 얻고, 전체 대기 상한(``timeout_seconds``)을 그 사이에 나눠 쓴다. 하나라도
상한 안에 못 얻으면 이미 얻은 것을 돌려주고 거절 응답(기본 503 problem ``OVERLOADED`` +
``Retry-After``)을 낸다.

자리는 응답 본문을 다 보낼 때까지 쥔다(``BaseHTTPMiddleware``처럼 ``call_next`` 반환 시점에
놓으면 stream 본문 전송 중에는 자리가 비어 보인다). Starlette ``BackgroundTasks``는 본문 전송
뒤 같은 호출 안에서 돌므로 그 시간도 자리에 포함된다 — 긴 후처리는 background에 두지 않는다.
어떤 경로가 어떤 scope를 쓰는지는 앱이
``scopes_for``로 정한다 — 변경 감지 polling 같은 경로를 공유 예산에서 빼는 결정도 앱 몫이다.

프로세스 안 상한이다. worker가 여럿이면 실효 상한은 worker 수 × limit이다. 여러 worker·노드가
나누는 요청 수 상한은 :mod:`kortravelcommon.web.rate_limit`을 쓴다.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from time import perf_counter
from typing import Literal

from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from .problems import problem_response

logger = logging.getLogger(__name__)

__all__ = [
    "AdmissionController",
    "AdmissionEvent",
    "AdmissionMiddleware",
    "AdmissionScopeSnapshot",
]


@dataclass(frozen=True, slots=True)
class AdmissionScopeSnapshot:
    scope: str
    limit: int
    in_use: int
    available: int
    utilization: float


@dataclass(frozen=True, slots=True)
class AdmissionEvent:
    """관측 콜백 인자. ``wait_seconds``는 accepted·rejected만 의미가 있다."""

    scope: str
    outcome: Literal["accepted", "rejected", "finished"]
    method: str
    path: str
    wait_seconds: float = 0.0
    #: ``route_for``가 준 route template. 지표 라벨에는 ``path``(실제 경로, 무한 cardinality)
    #: 대신 이 값을 쓴다. ``route_for``가 없으면 None.
    route: str | None = None


class AdmissionController:
    """scope별 semaphore. event loop 하나에서만 쓴다(잠금 없는 계수)."""

    def __init__(self, limits: Mapping[str, int]) -> None:
        bad = sorted(scope for scope, limit in limits.items() if limit < 1)
        if bad:
            raise ValueError(f"입장 상한은 1 이상이어야 합니다: {bad}")
        self._limits = dict(limits)
        self._semaphores = {
            scope: asyncio.Semaphore(limit) for scope, limit in self._limits.items()
        }
        self._in_use = dict.fromkeys(self._limits, 0)

    @property
    def scopes(self) -> tuple[str, ...]:
        return tuple(self._limits)

    async def acquire(self, scope: str, *, timeout: float | None = None) -> bool:
        """``timeout``초 안에 자리를 얻으면 True. ``timeout``이 0 이하면 기다리지 않는다."""
        semaphore = self._semaphores[scope]
        if timeout is not None and timeout <= 0:
            if semaphore.locked():
                return False
            await semaphore.acquire()
        elif timeout is None:
            await semaphore.acquire()
        else:
            try:
                async with asyncio.timeout(timeout):
                    await semaphore.acquire()
            except TimeoutError:
                return False
        self._in_use[scope] += 1
        return True

    def release(self, scope: str) -> None:
        if self._in_use[scope] <= 0:
            raise RuntimeError(f"얻지 않은 입장 자리를 돌려주려 했습니다: {scope}")
        self._in_use[scope] -= 1
        self._semaphores[scope].release()

    def snapshots(self) -> tuple[AdmissionScopeSnapshot, ...]:
        result = []
        for scope, limit in self._limits.items():
            in_use = self._in_use[scope]
            result.append(AdmissionScopeSnapshot(
                scope=scope, limit=limit, in_use=in_use, available=max(0, limit - in_use),
                utilization=round(in_use / limit, 4),
            ))
        return tuple(result)


ScopesFor = Callable[[Scope], Sequence[str]]
RenderRejected = Callable[[Scope, str], Response]
OnAdmissionEvent = Callable[[AdmissionEvent], None]


class AdmissionMiddleware:
    """``scopes_for(scope)``가 돌려준 scope를 차례로 얻은 뒤에만 앱을 부른다.

    - ``scopes_for``는 ASGI scope를 받는다(라우팅 전이라 ``scope["route"]``는 아직 없다).
      controller에 없는 scope 이름은 무시한다.
    - ``render``: 앱 고유 봉투가 필요할 때 ``(scope, 거절된 scope 이름) -> Response``.
    - ``on_event``: 지표·로그 콜백. 예외는 종류만 WARNING으로 남기고 삼킨다(자리를 먼저 돌려준다).
    - ``route_for``: 라우팅 전 scope에서 route template을 구한다(지표 라벨용, 라우터를 직접 match).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        controller: AdmissionController,
        scopes_for: ScopesFor,
        timeout_seconds: float,
        status_code: int = 503,
        code: str = "OVERLOADED",
        retry_after: float = 1,
        detail: str = "동시 요청이 많아 지금 처리할 수 없습니다. 잠시 후 다시 요청하세요.",
        render: RenderRejected | None = None,
        on_event: OnAdmissionEvent | None = None,
        route_for: Callable[[Scope], str] | None = None,
    ) -> None:
        if timeout_seconds < 0:
            raise ValueError("timeout_seconds는 0 이상이어야 합니다.")
        self.app = app
        self.controller = controller
        self.scopes_for = scopes_for
        self.timeout_seconds = timeout_seconds
        self.status_code = status_code
        self.code = code
        self.retry_after = retry_after
        self.detail = detail
        self.render = render
        self.on_event = on_event
        self.route_for = route_for

    def _emit(self, event: AdmissionEvent) -> None:
        if self.on_event is None:
            return
        try:
            self.on_event(event)
        except Exception as exc:  # noqa: BLE001 - 관측 결함이 입장·응답을 바꾸지 않는다.
            logger.warning("admission 관측 콜백 실패 type=%s", type(exc).__name__)

    def _rejected(self, scope: Scope, name: str) -> Response:
        if self.render is not None:
            return self.render(scope, name)
        return problem_response(
            status=self.status_code, detail=self.detail, instance=str(scope.get("path", "")),
            code=self.code, retry_after=self.retry_after, headers={"Cache-Control": "no-store"},
            extra={"scope": name},
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        known = set(self.controller.scopes)
        wanted = [name for name in self.scopes_for(scope) if name in known]
        if not wanted:
            await self.app(scope, receive, send)
            return
        method, path = str(scope.get("method", "")), str(scope.get("path", ""))
        route = self.route_for(scope) if self.route_for is not None else None
        acquired: list[str] = []
        deadline = perf_counter() + self.timeout_seconds
        try:
            for name in wanted:
                started = perf_counter()
                ok = await self.controller.acquire(name, timeout=deadline - started)
                waited = perf_counter() - started
                if not ok:
                    self._emit(AdmissionEvent(name, "rejected", method, path, waited, route))
                    await self._rejected(scope, name)(scope, receive, send)
                    return
                acquired.append(name)
                self._emit(AdmissionEvent(name, "accepted", method, path, waited, route))
            await self.app(scope, receive, send)
        finally:
            # 자리를 모두 돌려준 뒤에 관측한다. 콜백이 무엇을 하든 자리는 새지 않는다.
            released = list(reversed(acquired))
            acquired.clear()
            for name in released:
                self.controller.release(name)
            for name in released:
                self._emit(AdmissionEvent(name, "finished", method, path, route=route))
