# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/export_guard.py
# Modified: 2026-12-17 — 경로 접두어·분류·code·본문을 주입받게 하고 사건 로그 창을 분리했다.
"""응답 시작 전에 올라온 일시 DB 오류를 503 problem으로 바꾸는 순수 ASGI 미들웨어.

앱 전체 exception handler를 DB 예외 class에 등록하지 않는 이유: Starlette는 이미 시작된
stream(예: SSE·MCP)에서 handler가 잡은 예외를 ``RuntimeError("Caught handled exception, but
response already started.")``로 바꾼다. 이 미들웨어는 ``http.response.start``가 나가기 전에만
바꾸고 그 뒤에는 원래 예외를 그대로 올린다.

가장 안쪽(라우터 바로 바깥)에 둔다. 바깥쪽 미들웨어(요청 로그·Server-Timing)가 503을 본다.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable
from http import HTTPStatus
from time import monotonic
from typing import Any

from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .db_errors import is_transient_db_error, sqlstate, transient_cause
from .problems import problem_response

__all__ = [
    "DEFAULT_TRANSIENT_DB_DETAIL",
    "OutageLog",
    "TransientDbMiddleware",
]

DEFAULT_TRANSIENT_DB_DETAIL = "데이터베이스에 잠시 연결할 수 없습니다. 잠시 후 다시 요청하세요."
logger = logging.getLogger(__name__)


class OutageLog:
    """같은 사건의 반복 로그를 줄인다. 창의 첫 건은 ERROR, 창 안의 나머지는 WARNING이다.

    ERROR 줄에는 직전 창에서 WARNING으로 남긴 건수(``repeated_in_previous_window``)를 붙인다.
    """

    def __init__(self, *, window_seconds: float = 60.0, log: logging.Logger | None = None) -> None:
        if window_seconds <= 0:
            raise ValueError("window_seconds는 양수여야 합니다.")
        self._window = window_seconds
        self._log = log or logger
        self._lock = threading.Lock()
        self._started: float | None = None
        self._repeated = 0

    def record(self, message: str, *args: Any) -> int:
        """한 건을 남기고 쓴 로그 level을 돌려준다."""
        now = monotonic()
        with self._lock:
            if self._started is None or now - self._started >= self._window:
                repeated, self._repeated, self._started = self._repeated, 0, now
                level = logging.ERROR
            else:
                self._repeated += 1
                repeated, level = 0, logging.WARNING
        self._log.log(level, message + " repeated_in_previous_window=%d", *args, repeated)
        return level


RenderTransient = Callable[[str, BaseException], Response]


class TransientDbMiddleware:
    """``path_prefixes`` 아래에서만, 응답 시작 전 일시 DB 오류를 503으로 바꾼다.

    - ``classify``: 기본 :func:`~kortravelcommon.web.db_errors.is_transient_db_error`.
    - ``code``·``retry_after``·``detail``: 기본 503 problem 본문의 값.
    - ``render``: 앱 고유 봉투가 필요할 때 ``(path, exc) -> Response``를 준다.
    - ``path_prefixes``가 비면 모든 HTTP 경로에 적용한다.

    로그에는 예외 종류·원인 종류·errno·SQLSTATE·경로만 남긴다(SQL·DSN·드라이버 문장 없음).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        path_prefixes: Iterable[str] = (),
        classify: Callable[[BaseException], bool] = is_transient_db_error,
        code: str | None = "TRANSIENT_DB",
        retry_after: float = 15,
        detail: str = DEFAULT_TRANSIENT_DB_DETAIL,
        render: RenderTransient | None = None,
        outage_log: OutageLog | None = None,
    ) -> None:
        self.app = app
        self.path_prefixes = tuple(path_prefixes)
        self.classify = classify
        self.code = code
        self.retry_after = retry_after
        self.detail = detail
        self.render = render
        self.outage_log = outage_log or OutageLog()

    def _applies(self, path: str) -> bool:
        return not self.path_prefixes or path.startswith(self.path_prefixes)

    def response_for(self, path: str, exc: BaseException) -> Response:
        self.outage_log.record(
            "database unavailable mapped to 503 type=%s cause=%s sqlstate=%s path=%s",
            type(exc).__qualname__, transient_cause(exc), sqlstate(exc), path,
        )
        if self.render is not None:
            return self.render(path, exc)
        return problem_response(
            status=int(HTTPStatus.SERVICE_UNAVAILABLE), detail=self.detail, instance=path,
            code=self.code, retry_after=self.retry_after,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = str(scope.get("path", ""))
        if scope["type"] != "http" or not self._applies(path):
            await self.app(scope, receive, send)
            return
        started = False

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            if started or not self.classify(exc):
                raise
            await self.response_for(path, exc)(scope, receive, send)
