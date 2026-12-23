# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""서비스 토큰을 확인하는 FastAPI 의존성(extra ``web``). 키의 규칙은 :mod:`..service_tokens`에 있다.

::

    def export_keys(_request) -> list[ServiceKey]:
        return [ServiceKey("export", settings.export_token, settings.export_token_next)]

    require_export = service_token_dependency(
        export_keys, header="x-app-service-token", usage=usage, on_reject=hidden_rejection
    )
    router = APIRouter(dependencies=[Depends(require_export)])

헤더 이름과 응답은 앱이 정한다. 미들웨어나 route 안에서 부르는 앱은 :func:`check_service_token`을
쓴다. 이 모듈은 로그를 남기지 않고, 예외에는 사유만 있다.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from ipaddress import IPv4Network, IPv6Network

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette.requests import HTTPConnection, Request

from ..auth import peer_in_networks
from ..callers import Caller
from ..service_tokens import (
    ServiceKey,
    ServiceTokenRejected,
    ServiceTokenUsage,
    match_service_token,
)
from .callers import note_caller
from .client_ip import parse_ip

__all__ = [
    "check_service_token",
    "default_rejection",
    "hidden_rejection",
    "service_token_dependency",
]

Networks = Iterable[str | IPv4Network | IPv6Network]
Keys = Iterable[ServiceKey]


def check_service_token(
    connection: HTTPConnection,
    keys: Keys,
    *,
    header: str,
    scope: str | None = None,
    networks: Networks | None = None,
    allow_unconfigured: bool = False,
    usage: ServiceTokenUsage | None = None,
) -> Caller | None:
    """헤더의 토큰과 접속 주소를 확인한다. 통과하지 못하면 :class:`ServiceTokenRejected`.

    ``networks``를 주면 직접 연결한 주소(``client.host``)도 그 안이어야 한다. 전달 헤더는 읽지 않는다.
    서버(uvicorn)가 전달 헤더로 이 주소를 바꾸게 설정했다면 그 앞단만 믿게 되어 있어야 한다.

    ``allow_unconfigured=True``는 개발 환경용이다. 키를 **하나도 설정하지 않았을 때만** 열고 ``None``을
    돌려준다. 쓸 수 없는 값이 설정돼 있으면 열지 않는다.

    통과하면 호출자를 ``request.state``에 둔다(:func:`~kortravelcommon.web.callers.note_caller`).
    """
    declared = tuple(keys)
    try:
        if networks is not None:
            if isinstance(networks, str):
                raise TypeError("networks는 문자열 하나가 아니라 목록입니다")
            client = connection.client
            peer = parse_ip(client.host) if client is not None else None
            if not peer_in_networks(peer, networks):
                raise ServiceTokenRejected("peer")
        if allow_unconfigured and not any(key.configured for key in declared):
            return None
        caller = match_service_token(declared, connection.headers.getlist(header), scope=scope)
    except ServiceTokenRejected as rejected:
        if usage is not None:
            usage.rejected(rejected.reason)
        raise
    if usage is not None:
        usage.accepted(caller)
    note_caller(connection, caller)
    return caller


def default_rejection(rejected: ServiceTokenRejected) -> HTTPException:
    """키가 없거나 접속 주소가 다르면 404, 권한이 없으면 403, 나머지는 401."""
    if rejected.reason in ("unconfigured", "peer"):
        return hidden_rejection(rejected)
    if rejected.reason == "scope":
        return HTTPException(status_code=403, detail="이 토큰으로 할 수 없는 요청입니다.")
    return HTTPException(status_code=401, detail="유효한 서비스 토큰이 필요합니다.")


def hidden_rejection(rejected: ServiceTokenRejected) -> HTTPException:
    """모두 404. 없는 경로의 응답과 같아 경로가 있는지 드러나지 않는다."""
    return HTTPException(status_code=404, detail="Not Found")


def service_token_dependency(
    keys: Keys | Callable[[Request], Keys],
    *,
    header: str,
    scope: str | None = None,
    networks: Networks | Callable[[Request], Networks] | None = None,
    allow_unconfigured: bool = False,
    usage: ServiceTokenUsage | None = None,
    on_reject: Callable[[ServiceTokenRejected], Exception] = default_rejection,
    scheme_name: str | None = None,
    description: str | None = None,
) -> Callable[..., Awaitable[Caller | None]]:
    """``Depends(...)``에 거는 의존성을 만든다. 통과하면 :class:`~kortravelcommon.callers.Caller`를 돌려준다.

    ``keys``와 ``networks``는 값이거나 요청마다 부르는 함수다. 설정을 늦게 읽거나 시험에서 바꾸는
    앱은 함수를 준다.

    ``on_reject``는 사유를 앱의 예외로 바꾼다. 앱이 내던 상태 코드와 본문은 여기서 맞춘다.

    ``scheme_name``을 주면 OpenAPI의 ``securitySchemes``와 경로의 ``security``에 나온다. 주지 않으면
    OpenAPI가 바뀌지 않는다.

    키마다 권한이 다른데 ``scope``가 없으면 ``ValueError``다. 어느 키로든 들어올 수 있기 때문이다. 권한을
    앱이 직접 나누면 :func:`check_service_token`을 부른다. ``keys``가 함수면 요청을 받을 때 확인한다.
    """

    def declared(found: Keys) -> tuple[ServiceKey, ...]:
        found = tuple(found)
        if scope is None and len({key.scopes for key in found}) > 1:
            raise ValueError("키마다 권한이 다르면 경로에 필요한 권한을 scope=로 줍니다")
        return found

    if not callable(keys):
        keys = declared(keys)
    if networks is not None and not callable(networks):
        if isinstance(networks, str):
            raise TypeError("networks는 문자열 하나가 아니라 목록입니다")
        networks = tuple(networks)

    def check(request: Request) -> Caller | None:
        try:
            return check_service_token(
                request,
                declared(keys(request)) if callable(keys) else keys,
                header=header,
                scope=scope,
                networks=networks(request) if callable(networks) else networks,
                allow_unconfigured=allow_unconfigured,
                usage=usage,
            )
        except ServiceTokenRejected as rejected:
            raise on_reject(rejected) from None

    if scheme_name is None:

        async def dependency(request: Request) -> Caller | None:
            return check(request)

        return dependency

    # 문서에만 쓴다. 이 도우미는 헤더가 여럿이어도 첫 값만 주므로 확인은 request로 한다.
    scheme = APIKeyHeader(
        name=header, scheme_name=scheme_name, description=description, auto_error=False
    )

    async def documented(
        request: Request, _declared: str | None = Security(scheme)
    ) -> Caller | None:
        del _declared
        return check(request)

    return documented
