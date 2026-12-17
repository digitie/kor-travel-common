# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 src/kortravelweather/export_conditional.py
# Modified: 2026-12-17 — digest를 앱 모듈에서 떼고 304 응답·예외 handler를 더했다.
"""내용 기반 약한 ETag와 본문 읽기 전 304.

ETag는 handle·요청마다 바뀌는 값(snapshot id·``generated_at``·``request_id``·cursor)이 아니라
**내용**과 페이지 식별·상태 token의 digest다. 그래서 같은 집합이면 handle이 새로 발급돼도 같은
ETag가 나와 주기 적재가 304를 받는다. 이런 ETag는 의미 validator라 약한(``W/``) ETag다.

흐름: handler가 본문을 읽기 **전에** 고정 manifest·상태로 :func:`weak_etag`를 만들고,
``If-None-Match``가 맞으면 :class:`NotModified`를 올린다. :func:`not_modified_handler`(또는
:func:`not_modified_response`)가 본문 없는 304로 바꾼다. 이 예외는 오류가 아니라 제어 흐름이다.

304와 200에는 같은 ``ETag``와 상태 헤더를 싣는다. cursor를 담는 응답이면
``Cache-Control: no-store``로 HTTP 캐시가 만료된 cursor를 되살리지 않게 한다(앱이 헤더로 준다).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from starlette.requests import Request
from starlette.responses import Response

__all__ = [
    "NotModified",
    "etag_matches",
    "not_modified_handler",
    "not_modified_response",
    "raise_if_not_modified",
    "weak_etag",
]


def _canonical(value: Any) -> str:
    # 결정적 직렬화: dict 키 정렬, tuple→list, NaN 거절. JSON 밖 값(set·임의 객체·pydantic model)은
    # TypeError다 — str()·set 순서는 worker마다 달라 304가 깨진다. 앱이 미리 JSON 값으로 바꾼다
    # (pydantic은 ``model_dump(mode="json")``, 날짜는 isoformat).
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False)


def weak_etag(*parts: Any, version: str = "v1") -> str:
    """``version``과 ``parts``의 digest로 만든 약한 ETag. 의미가 바뀌면 ``version``을 올린다."""
    digest = hashlib.blake2b(_canonical([version, *parts]).encode(), digest_size=16)
    return f'W/"{digest.hexdigest()}"'


def _opaque(tag: str) -> str:
    return tag.strip().removeprefix("W/")


def etag_matches(if_none_match: str | None, etag: str) -> bool:
    """``If-None-Match``(쉼표 목록·``*``)가 ``etag``와 약한 비교로 맞으면 참(RFC 9110 §13.1.2)."""
    if not if_none_match:
        return False
    wanted = _opaque(etag)
    return any(
        candidate == "*" or candidate == wanted
        for candidate in (_opaque(value) for value in if_none_match.split(","))
    )


class NotModified(Exception):  # noqa: N818 - 오류가 아닌 제어 흐름이라 Error 접미사를 붙이지 않는다.
    """본문 읽기를 건너뛰고 304로 답한다. ``headers``는 200과 같은 상태 헤더다."""

    def __init__(self, etag: str, headers: Mapping[str, str] | None = None) -> None:
        super().__init__("not modified")
        self.etag = etag
        self.headers = dict(headers or {})


def raise_if_not_modified(
    request: Request, etag: str, headers: Mapping[str, str] | None = None,
) -> None:
    """요청의 ``If-None-Match``가 ``etag``와 맞으면 :class:`NotModified`를 올린다."""
    if etag_matches(request.headers.get("if-none-match"), etag):
        raise NotModified(etag, headers)


def not_modified_response(exc: NotModified) -> Response:
    """본문 없는 304. 헤더 이름은 소문자로 합친다. ``Vary``가 없으면 ``Accept-Encoding``을 싣는다
    (RFC 9110 §15.4.5: 200이 실었을 ``Vary``를 304에도 싣는다. 이 계층의 200은 gzip 협상을 한다)."""
    headers = {name.lower(): value for name, value in exc.headers.items()}
    headers.setdefault("vary", "Accept-Encoding")
    headers["etag"] = exc.etag
    return Response(status_code=304, headers=headers)


async def not_modified_handler(request: Request, exc: Exception) -> Response:
    """``app.add_exception_handler(NotModified, not_modified_handler)``."""
    assert isinstance(exc, NotModified)
    return not_modified_response(exc)
