# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-api/src/kortravelweather_api/public_response.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — 앱 봉투·meta를 떼고 직렬화·gzip·304를 worker thread에서 하는 범용 함수로 바꿨다.
"""큰 응답의 직렬화·압축을 event loop 밖(worker thread)에서 한다.

async handler가 DTO를 dict로 바꾸고 FastAPI가 ``response_model``로 다시 검증·직렬화하면, 둘 다
event loop에서 돈다. 큰 응답이면 그동안 다른 요청·``/health``가 함께 기다린다. 여기서는 handler가
DB 읽기부터 DTO 생성·JSON 직렬화·gzip까지를 한 동기 함수로 :func:`respond`에 넘기고
``Response(bytes)``를 돌려준다. typed 값을 ``TypeAdapter.dump_json``으로 바로 bytes로 만들어 같은
값을 다시 검증하지 않는다. OpenAPI 문서는 route의 ``response_model``이 그대로 만든다.

gzip은 ``Accept-Encoding``이 ``q=0`` 없이 허용하고 본문이 ``gzip_minimum`` 이상일 때만 한다.
event loop에서 압축하는 ``GZipMiddleware``는 이런 경로에 겹쳐 쓰지 않는다. 압축 여부와 관계없이
``Vary: Accept-Encoding``을 싣는다.

``Request`` 객체는 thread로 넘기지 않는다. 필요한 헤더 값만 :func:`accept_encoding`으로 꺼내 넘긴다.
"""

from __future__ import annotations

import gzip
from collections.abc import Callable, Mapping
from functools import cache
from typing import Any

from pydantic import TypeAdapter
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response

from .conditional import NotModified, not_modified_response

__all__ = [
    "GZIP_MINIMUM_BYTES",
    "Rendered",
    "accept_encoding",
    "accepts_gzip",
    "render_json",
    "respond",
]

#: 이보다 작은 본문은 압축하지 않는다(한 패킷 안이라 이득보다 CPU가 크다).
GZIP_MINIMUM_BYTES = 1024
#: 압축률보다 worker 점유 시간을 줄이는 수준.
GZIP_LEVEL = 4

Rendered = tuple[bytes, dict[str, str]]


def accept_encoding(request: Request) -> str:
    return request.headers.get("accept-encoding", "")


def accepts_gzip(header: str) -> bool:
    """``Accept-Encoding``이 gzip(또는 ``*``)을 ``q=0`` 없이 허용하면 참이다."""
    wildcard: bool | None = None
    for token in header.lower().split(","):
        parts = [part.strip() for part in token.split(";")]
        if parts[0] not in ("gzip", "*"):
            continue
        try:
            allowed = all(float(part[2:]) > 0 for part in parts[1:] if part.startswith("q="))
        except ValueError:
            allowed = False
        if parts[0] == "gzip":
            return allowed
        wildcard = allowed
    return bool(wildcard)


@cache
def _adapter(model: Any) -> TypeAdapter[Any]:
    return TypeAdapter(model)


def render_json(
    model: Any,
    value: Any,
    *,
    accept_encoding: str,
    headers: Mapping[str, str] | None = None,
    etag: str | None = None,
    gzip_minimum: int = GZIP_MINIMUM_BYTES,
    gzip_level: int = GZIP_LEVEL,
) -> Rendered:
    """``value``를 ``model``(타입·pydantic model) 그대로 JSON bytes로, 필요하면 gzip한다."""
    payload = _adapter(model).dump_json(value)
    out = {"vary": "Accept-Encoding", **(headers or {})}
    if etag is not None:
        out["etag"] = etag
    if len(payload) >= gzip_minimum and accepts_gzip(accept_encoding):
        payload = gzip.compress(payload, compresslevel=gzip_level, mtime=0)
        out["content-encoding"] = "gzip"
    return payload, out


async def respond(
    work: Callable[[], Rendered], *, media_type: str = "application/json",
) -> Response:
    """``work``(DB 읽기·변환·직렬화)를 worker thread에서 실행해 응답으로 만든다.

    ``work``가 :class:`~kortravelcommon.web.conditional.NotModified`를 올리면 본문 없는 304다.
    """
    try:
        payload, headers = await run_in_threadpool(work)
    except NotModified as exc:
        exc.headers.setdefault("vary", "Accept-Encoding")
        return not_modified_response(exc)
    return Response(payload, media_type=media_type, headers=headers)
