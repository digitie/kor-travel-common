# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""공개 API 키를 확인하는 FastAPI 의존성(extra ``web``).

::

    require_public_read = public_api_key_dependency(keys, header="X-App-Api-Key")
    router = APIRouter(dependencies=[Depends(require_public_read)])

헤더로 받는 것이 기본이다. 브라우저 지도처럼 헤더를 붙일 수 없는 곳만 ``query="key"``를 준다. 이때는
접근 기록에 키가 남으므로 :func:`~kortravelcommon.web.access_log.install_access_log_redaction`도 켠다.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final, Literal

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader, APIKeyQuery
from starlette.requests import HTTPConnection, Request

from ..callers import PUBLIC_READ, Caller
from ..external_keys.runtime import ApiKeyRejected, PublicApiKeys, Via
from ..ops.request_log import route_template
from .callers import note_caller
from .problems import ProblemException

__all__ = ["ExternalReadPolicy", "check_public_api_key", "public_api_key_dependency", "public_api_key_rejection"]

_RESPONSES: Final[dict[str, tuple[int, str, str]]] = {
    "unavailable": (503, "API_KEY_UNAVAILABLE", "API 키를 확인할 수 없습니다. 잠시 후 다시 시도해 주세요."),
    "missing": (401, "API_KEY_REQUIRED", "API 키가 필요합니다."),
    "duplicate": (401, "API_KEY_INVALID", "API 키는 하나만 보내야 합니다."),
    "invalid": (401, "API_KEY_INVALID", "유효한 API 키가 아닙니다."),
    "expired": (401, "API_KEY_EXPIRED", "만료된 API 키입니다."),
    "query": (403, "API_KEY_QUERY_FORBIDDEN", "이 키는 주소에 붙여 쓸 수 없습니다. 헤더로 보내세요."),
    "site": (403, "API_KEY_SITE_FORBIDDEN", "이 키를 쓸 수 있는 사이트가 아닙니다."),
    "scope": (403, "API_KEY_SCOPE_FORBIDDEN", "이 키로 할 수 없는 요청입니다."),
    "limit": (429, "RATE_LIMITED", "호출 한도를 넘었습니다. 잠시 후 다시 시도해 주세요."),
}


type _Service = Literal["map", "geo", "concierge", "forest", "transport", "weather"]

_HEADERS: Final[dict[_Service, tuple[str, ...]]] = {
    "map": ("X-KTM-API-Key", "X-Kor-Travel-Map-Api-Key"),
    "geo": ("X-KTG-API-Key",),
    "concierge": ("X-KTC-API-Key", "X-API-Key"),
    "forest": ("X-KTF-API-Key",),
    "transport": ("X-KTT-API-Key",),
    "weather": ("X-KTW-API-Key",),
}


@dataclass(frozen=True, slots=True)
class ExternalReadPolicy:
    """외부 공개 읽기의 경계를 정한다. 인증되지 않은 관리자나 서비스 요청에는 사용하지 않는다.

    경로는 라우터가 매칭한 전체 템플릿이다. 접두사나 실제 사용자 입력을 허용 목록으로 쓰지 않는다.
    """

    service: _Service
    paths: frozenset[str]
    header_read_posts: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if self.service not in _HEADERS:
            raise ValueError("알 수 없는 외부 키 서비스입니다.")
        if any(isinstance(group, str) or any(not path.startswith("/") for path in group)
               for group in (self.paths, self.header_read_posts)):
            raise ValueError("공개 읽기 경로는 /로 시작하는 경로 템플릿의 집합이어야 합니다.")
        object.__setattr__(self, "paths", frozenset(self.paths))
        object.__setattr__(self, "header_read_posts", frozenset(self.header_read_posts))

    @property
    def header(self) -> str:
        """외부 요청의 표준 헤더 이름."""
        return _HEADERS[self.service][0]

    def presented(self, request: Request) -> bool:
        """인증 시도를 확인한다. 빈 값이나 중복도 시도에 포함한다."""
        return "key" in request.query_params or any(name in request.headers for name in _HEADERS[self.service])

    def credential(self, request: Request, keys: PublicApiKeys) -> tuple[Via, str]:
        """한 곳의 값만 읽는다. 내부 키와 같은 헤더를 쓰는 앱도 인증 전 이 검사를 거친다."""
        headers = [value for name in _HEADERS[self.service] for value in request.headers.getlist(name)]
        query = request.query_params.getlist("key")
        if len(headers) + len(query) > 1:
            raise keys.reject("duplicate")
        if not headers and not query:
            raise keys.reject("missing")
        value = (headers or query)[0]
        if not value.strip():
            raise keys.reject("missing")
        if "," in value:
            raise keys.reject("duplicate")
        return ("query" if query else "header"), value

    def check(self, request: Request, keys: PublicApiKeys) -> Caller:
        """외부 읽기 한 건만 기록한다. 명시한 본문 조회 POST도 헤더로만 허용한다."""
        path = route_template(request.scope)
        via, value = self.credential(request, keys)
        if request.method == "POST" and path and path in self.header_read_posts:
            if via != "header":
                raise keys.reject("query")
        elif request.method not in {"GET", "HEAD"} or not path or path not in self.paths:
            raise keys.reject("scope")
        if any(len(request.headers.getlist(name)) > 1 for name in ("origin", "referer")):
            raise keys.reject("site")
        # 정규화 전에 원문을 확인한다. 경로는 Referer에만 올 수 있다.
        origin = request.headers.get("origin")
        site = request.headers.get("referer") if origin is None else origin
        if site and re.match(r"https?://[^/?#]*:(?:[/?#]|$)", site, re.I):
            raise keys.reject("site")
        if origin is not None:
            if origin != "null" and not re.fullmatch(r"https?://[^/?#\\,@\s]+", origin, re.I):
                raise keys.reject("site")
        elif site is not None and re.search(r"[\\\s#]", site):
            raise keys.reject("site")
        caller = keys.authenticate(
            value, via=via, scope=PUBLIC_READ, operation=path,
            site=site,
            require_query_sites=True,
        )
        note_caller(request, caller)
        return caller


def public_api_key_rejection(rejected: ApiKeyRejected) -> HTTPException:
    """사유별 기본 응답. ``Retry-After``는 429와 503에 붙는다."""
    status, code, detail = _RESPONSES[rejected.reason]
    return ProblemException(status, detail, code=code, retry_after=rejected.retry_after)


def check_public_api_key(
    connection: HTTPConnection, keys: PublicApiKeys, *, header: str, query: str | None = None,
    scope: str = PUBLIC_READ,
) -> Caller:
    """헤더나 주소의 키를 확인한다. 통과하지 못하면 :class:`ApiKeyRejected`.

    헤더가 없거나 하나만 있고 비었을 때만 주소의 키를 본다. 중복 헤더는 값과 관계없이 거절한다. 이벤트 루프에서
    부른다(호출 수를 잠금 없이 센다).
    """
    via: Via = "header"
    values = connection.headers.getlist(header)
    if len(values) > 1:
        raise keys.reject("duplicate")
    if query is not None and (not values or not values[0].strip()):
        via, values = "query", connection.query_params.getlist(query)
        if len(values) > 1:
            raise keys.reject("duplicate")
    caller = keys.authenticate(
        values[0] if values else None, via=via, scope=scope, operation=route_template(connection.scope),
        site=connection.headers.get("origin") or connection.headers.get("referer"),
    )
    note_caller(connection, caller)
    return caller


def public_api_key_dependency(
    keys: PublicApiKeys | Callable[[Request], PublicApiKeys], *, header: str,
    query: str | None = None, scope: str = PUBLIC_READ,
    on_reject: Callable[[ApiKeyRejected], Exception] = public_api_key_rejection,
    scheme_name: str | None = None, description: str | None = None,
) -> Callable[..., Awaitable[Caller]]:
    """``Depends(...)``에 거는 의존성을 만든다. ``keys``는 저장소나 요청마다 부르는 함수다.

    ``scheme_name``을 주면 OpenAPI의 ``securitySchemes``에 나온다. 주소로도 받으면 이름 뒤에
    ``Query``를 붙인 것이 하나 더 나온다.
    """

    def check(request: Request) -> Caller:
        try:
            store = keys if isinstance(keys, PublicApiKeys) else keys(request)
            return check_public_api_key(request, store, header=header, query=query, scope=scope)
        except ApiKeyRejected as rejected:
            raise on_reject(rejected) from None

    if scheme_name is None:

        async def dependency(request: Request) -> Caller:
            return check(request)

        return dependency

    # 문서에만 쓴다. 확인은 request로 한다.
    in_header = APIKeyHeader(
        name=header, scheme_name=scheme_name, description=description, auto_error=False
    )
    if query is None:

        async def documented(request: Request, _h: str | None = Security(in_header)) -> Caller:
            del _h
            return check(request)

        return documented

    in_query = APIKeyQuery(
        name=query, scheme_name=f"{scheme_name}Query", auto_error=False,
        description="브라우저 지도용. 접근 기록에 남기 쉬우므로 헤더를 쓸 수 있으면 헤더를 쓴다.",
    )

    async def documented_query(
        request: Request, _h: str | None = Security(in_header),
        _q: str | None = Security(in_query),
    ) -> Caller:
        del _h, _q
        return check(request)

    return documented_query
