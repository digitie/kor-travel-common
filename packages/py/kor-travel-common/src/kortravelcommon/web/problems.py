# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/core/problems.py
# Modified: 2026-12-17 — 앱별 code 열거와 수집 상태 계산을 빼고 본문·Retry-After만 남겼다.
"""RFC 7807 problem 본문과 기계 판독 사유 ``code``·``Retry-After``.

본문은 ``type/title/status/detail/instance`` problem+json이다. 가산 확장 멤버 ``code``
(UPPER_SNAKE 문자열)는 있을 때만 싣는다. ``code``가 없는 본문은 바이트까지 예전과 같으므로
소비자는 ``code``가 없거나 모르는 값이면 기존 동작으로 돌아간다.

``code`` 값과 code별 ``Retry-After``는 앱이 정한다(``StrEnum``을 권한다). 이 모듈은 code
목록을 갖지 않는다. ``Retry-After``는 힌트다 — 소비자가 정기 polling을 멈출 근거가 아니다.

앱 고유 오류 봉투(예: ``{"error": {...}}``)를 쓰는 앱은 :class:`ProblemException`의
``code``·``retry_after``만 읽어 자기 봉투로 옮기면 된다.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

__all__ = [
    "PROBLEM_MEDIA_TYPE",
    "ProblemException",
    "problem_body",
    "problem_exception_handler",
    "problem_response",
    "retry_after_seconds",
    "status_phrase",
    "too_many_requests",
    "unavailable",
]

PROBLEM_MEDIA_TYPE = "application/problem+json"
_logger = logging.getLogger(__name__)


def status_phrase(status: int) -> str:
    """HTTP 상태 문구. 표준에 없는 상태(예: 499)는 ``"Error"``."""
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Error"


def retry_after_seconds(seconds: float) -> int:
    """``Retry-After`` 정수 초. 0 이하·소수는 1 이상 정수로 올린다(0은 "즉시 다시"로 읽힌다)."""
    return max(1, int(-(-seconds // 1)))


def problem_body(
    *,
    status: int,
    detail: Any,
    instance: str,
    title: str | None = None,
    code: str | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """RFC 7807 본문. ``title``을 생략하면 HTTP 상태 문구다. ``code``는 있을 때만 싣는다.

    ``extra``는 표준 멤버와 ``code``를 덮어쓸 수 없다(같은 이름이면 ``ValueError``).
    """
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": title if title is not None else status_phrase(status),
        "status": status,
        "detail": detail,
        "instance": instance,
    }
    if code is not None:
        body["code"] = str(code)
    if extra:
        clash = sorted(set(extra) & {*body, "code"})
        if clash:
            raise ValueError(f"problem 확장 멤버가 표준 멤버를 덮어씁니다: {clash}")
        body.update(extra)
    return body


def problem_response(
    *,
    status: int,
    detail: Any,
    instance: str,
    code: str | None = None,
    retry_after: float | None = None,
    headers: Mapping[str, str] | None = None,
    title: str | None = None,
    extra: Mapping[str, Any] | None = None,
) -> JSONResponse:
    """problem+json 응답. ``retry_after``가 있으면 ``Retry-After`` 헤더를 싣는다."""
    merged = dict(headers or {})
    if retry_after is not None:
        merged["Retry-After"] = str(retry_after_seconds(retry_after))
    return JSONResponse(
        status_code=status,
        media_type=PROBLEM_MEDIA_TYPE,
        headers=merged,
        content=problem_body(
            status=status, title=title, detail=detail, instance=instance, code=code, extra=extra,
        ),
    )


class ProblemException(HTTPException):
    """``code``와 ``Retry-After``를 싣는 ``HTTPException``.

    :func:`problem_exception_handler`가 본문에 ``code``를 더한다. 앱 고유 handler는
    ``exc.code``·``exc.retry_after``를 읽는다. ``Retry-After`` 헤더는 handler와 관계없이
    ``exc.headers``에 이미 들어 있다.
    """

    def __init__(
        self,
        status_code: int,
        detail: Any,
        *,
        code: str | None = None,
        retry_after: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        merged = dict(headers or {})
        seconds = None if retry_after is None else retry_after_seconds(retry_after)
        if seconds is not None:
            merged["Retry-After"] = str(seconds)
        super().__init__(status_code=status_code, detail=detail, headers=merged or None)
        self.code = None if code is None else str(code)
        self.retry_after = seconds


def unavailable(code: str, detail: str, *, retry_after: float) -> ProblemException:
    """503 + ``code`` + ``Retry-After``. 호출자는 ``raise unavailable(...)``로 쓴다."""
    return ProblemException(503, detail, code=code, retry_after=retry_after)


def too_many_requests(code: str, detail: str, *, retry_after: float) -> ProblemException:
    """429 + ``code`` + ``Retry-After``."""
    return ProblemException(429, detail, code=code, retry_after=retry_after)


async def problem_exception_handler(request: Request, exc: Exception) -> Response:
    """``HTTPException``을 problem+json으로 바꾸는 handler.

    ``app.add_exception_handler(HTTPException, problem_exception_handler)``(starlette의
    ``HTTPException``에 등록하면 404·405도 같은 형식이 된다). :class:`ProblemException`이면
    ``code``를 싣는다. 상세 문장은 예외의 ``detail`` 그대로이며 원문 예외는 싣지 않는다.
    204·304는 본문 없이 헤더만 낸다(starlette 기본 handler와 같다).

    ``code``가 있으면 status·code·경로·detail을 남긴다(5xx는 WARNING, 그 밖은 INFO). detail은
    앱이 쓴 문장이다.
    """
    status = getattr(exc, "status_code", 500)
    headers = getattr(exc, "headers", None) or {}
    if status in (204, 304):
        return Response(status_code=status, headers=headers)
    detail = getattr(exc, "detail", None)
    if detail is None:
        detail = status_phrase(status)
    code = getattr(exc, "code", None)
    if code is not None:
        _logger.log(
            logging.WARNING if status >= 500 else logging.INFO,
            "problem response status=%s code=%s path=%s detail=%s",
            status, code, request.url.path, detail,
        )
    return problem_response(
        status=status, detail=detail, instance=request.url.path, code=code, headers=headers,
    )
