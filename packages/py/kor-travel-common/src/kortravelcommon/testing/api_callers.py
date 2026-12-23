# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""앱이 자기 라우터 전체로 돌리는 시험: 외부 키로는 내부 기능에 들어갈 수 없다.

::

    def test_external_key_cannot_enter_internal_routes(client, issued_key):
        assert_external_key_stays_outside(
            client, client.app, issued_key,
            public=lambda method, path: path.startswith("/v1/features"),
            carriers=["X-App-Api-Key", "X-App-Service-Token", "X-App-Admin-Proxy-Secret"],
            queries=["key"],
        )

``carriers``에는 앱이 읽는 **모든** 인증 헤더의 이름을 준다. 키를 엉뚱한 자리에 넣어도 막히는지 본다.

막혔다고 보는 조건은 두 가지를 모두 만족하는 것이다.

- 경로의 처리기가 **실행되지 않았다**. 응답 코드만 보면 처리기가 낸 404를 거절로 잘못 본다.
- 응답이 401이나 403이다. 404는 없는 경로의 응답과 본문까지 같을 때만 거절로 본다.

확인할 수 없는 것은 통과시키지 않고 실패로 알린다. 만든 주소가 그 경로에 닿지 않는 것,
``app.mount``로 붙여 안을 볼 수 없는 ASGI 앱, HEAD나 OPTIONS만 받는 경로가 그렇다.

응답만으로 구분할 수 없는 것이 있다. 키는 받아 놓고 의존성이 다른 까닭(자료 없음 등)으로 401, 403이나
없는 경로와 같은 404를 내는 것과, WebSocket이 키는 받아 놓고 연결 전에 닫는 것이다. 이런 경로는 앱이
따로 시험한다.
"""

from __future__ import annotations

import contextlib
import functools
import re
import sys
import uuid
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from types import CodeType
from typing import Any

__all__ = ["MOUNT", "WEBSOCKET", "assert_external_key_stays_outside", "internal_routes"]

WEBSOCKET = "WEBSOCKET"
#: 안을 볼 수 없는 것의 메서드 자리에 쓴다.
MOUNT = "MOUNT"
_ANY_METHOD = ("GET", "POST", "PUT", "PATCH", "DELETE")
#: 다른 메서드와 함께 있으면 같은 처리기라 따로 보지 않는다. 이것만 있으면 실패로 알린다.
_SIDE_METHODS = frozenset({"HEAD", "OPTIONS"})
_PARAMETER = re.compile(r"\{([^}:]*)(?::([^}]*))?\}")
_CONVERTED = {"uuid": "0a1b2c3d-0a1b-4c3d-8e5f-0a1b2c3d4e5f", "int": "1", "float": "1"}


@dataclass(frozen=True)
class _Route:
    method: str
    path: str
    prefix: str = ""
    endpoint: Any = field(default=None, compare=False)


def _routes(routes: Iterable[Any], prefix: str = "") -> Iterator[_Route]:
    """앱이 고르는 순서 그대로 펼친다."""
    for route in routes:
        # 최근 FastAPI는 include_router한 것을 묶음으로 둔다. prefix까지 반영한 경로는 묶음이 안다.
        grouped = getattr(route, "effective_route_contexts", None)
        for item in grouped() if grouped is not None else [route]:
            inner = getattr(item, "starlette_route", None)
            kind = type(inner or item).__name__
            path = prefix + (getattr(item, "path", None) or getattr(inner, "path", None) or "")
            endpoint = getattr(item, "endpoint", None) or getattr(inner, "endpoint", None)
            nested = getattr(item, "routes", None) or getattr(inner, "routes", None)
            if nested and kind != "Host":  # Mount
                yield from _routes(nested, path)
            elif endpoint is None:
                yield _Route(MOUNT, path, prefix)
            elif "WebSocket" in kind:
                yield _Route(WEBSOCKET, path, prefix, endpoint)
            else:
                methods = set(getattr(item, "methods", None) or getattr(inner, "methods", None) or _ANY_METHOD)
                for method in methods - _SIDE_METHODS or methods:
                    yield _Route(method, path, prefix, endpoint)


def _internal(app: Any, public: Callable[[str, str], bool]) -> list[_Route]:
    found = {(route.method, route.path): route for route in reversed(list(_routes(app.routes)))
             if not public(route.method, route.path)}
    return [found[key] for key in sorted(found)]


def internal_routes(app: Any, public: Callable[[str, str], bool]) -> list[tuple[str, str]]:
    """앱의 (메서드, 경로 틀) 가운데 ``public``이 아닌 것. OpenAPI에서 숨긴 경로, WebSocket(메서드가
    ``WEBSOCKET``), 안을 볼 수 없는 mount(메서드가 ``MOUNT``), HEAD나 OPTIONS만 받는 경로도 들어간다. 경로를 놓치지 않았는지 앱의
    경로 수와 한 번 대조한다."""
    return [(route.method, route.path) for route in _internal(app, public)]


def _codes(endpoint: Any) -> list[CodeType]:
    """처리기가 불리면 실행되는 코드."""
    while isinstance(endpoint, functools.partial):
        endpoint = endpoint.func
    if isinstance(endpoint, type):  # 클래스로 만든 처리기
        members = [value for kind in endpoint.__mro__ if kind.__module__.partition(".")[0] not in ("builtins", "starlette")
                   for value in vars(kind).values()]
    elif hasattr(endpoint, "__code__"):
        members = [endpoint]
    else:
        members = [vars(kind).get("__call__") for kind in type(endpoint).__mro__]
    return [code for code in (getattr(item, "__code__", None) for item in members) if isinstance(code, CodeType)]


@contextlib.contextmanager
def _watch(codes: Iterable[CodeType]) -> Iterator[set[CodeType]]:
    """이 코드들이 실행되면 집합에 남긴다. 처리기가 다른 thread에서 돌아도 보인다."""
    monitoring = sys.monitoring
    tool = next((number for number in (3, 4, 2, 5) if monitoring.get_tool(number) is None), None)
    if tool is None:
        raise RuntimeError("sys.monitoring을 모두 쓰고 있어 처리기가 실행됐는지 볼 수 없습니다")
    ran: set[CodeType] = set()
    watched = set(codes)
    event = monitoring.events.PY_START
    monitoring.use_tool_id(tool, "kt-api-callers")
    try:
        monitoring.register_callback(tool, event, lambda code, _offset: ran.add(code))
        for code in watched:
            monitoring.set_local_events(tool, code, event)
        yield ran
    finally:
        for code in watched:
            monitoring.set_local_events(tool, code, 0)
        monitoring.register_callback(tool, event, None)
        monitoring.free_tool_id(tool)


def _address(route: _Route, samples: Mapping[str, str], sample: str) -> str:
    def value(match: re.Match[str]) -> str:
        return samples.get(match[1]) or _CONVERTED.get(match[2] or "", sample)

    return _PARAMETER.sub(value, route.path)


def _reached(everything: list[_Route], method: str, url: str) -> str | None:
    """앱이 이 주소에 고르는 경로 틀."""
    from starlette.routing import compile_path

    for route in everything:
        if route.method == MOUNT:
            if url == route.path or url.startswith(route.path.rstrip("/") + "/"):
                return route.path
        elif route.method == method and compile_path(route.path)[0].match(url):
            return route.path
    return None


def _connects(client: Any, url: str, headers: dict[str, str]) -> bool:
    from starlette.websockets import WebSocketDisconnect

    try:
        with client.websocket_connect(url, headers=dict(headers)):
            return True
    except WebSocketDisconnect:
        return False


def _body(response: Any, url: str) -> str:
    """요청마다 다른 주소와 요청 ID를 뺀 본문."""
    text = response.text.replace(url, "{url}").replace(url.partition("?")[0], "{url}")
    request_id = response.headers.get("x-request-id")
    return text.replace(request_id, "{request_id}") if request_id else text


def _same_as_nothing(client: Any, route: _Route, response: Any, url: str, query: str, headers: dict[str, str]) -> bool:
    """없는 경로를 불렀을 때와 같은 404인가."""
    missing = f"{route.prefix.rstrip('/')}/{uuid.uuid4().hex}{query}"
    if "{" in missing:
        missing = _PARAMETER.sub("1", missing)
    nothing = client.request(route.method, missing, headers=headers)
    return nothing.status_code == 404 and _body(nothing, missing) == _body(response, url)


def assert_external_key_stays_outside(
    client: Any, app: Any, api_key: str, *, public: Callable[[str, str], bool],
    carriers: Iterable[str], queries: Iterable[str] = (), sample: str = "1",
    samples: Mapping[str, str] | None = None,
    checks_inside: Callable[[str, str], bool] = lambda _method, _path: False,
) -> int:
    """내부 경로마다 키를 여러 자리에 넣어 부르고 모두 막히는지 본다. 부른 횟수를 돌려준다.

    ``client``는 ``TestClient``처럼 ``request(method, url, headers=...)``가 있고 앱을 같은 프로세스에서
    부르는 것이다. 검증 오류(422)나 5xx도 실패다. 확인을 지나갔다는 뜻일 수 있다.

    - ``samples``: 경로 변수 이름마다 넣을 값. 형식이 정해진 변수에만 준다.
    - ``checks_inside``: 처리기 안에서 키를 확인하는 경로. 처리기가 실행돼도 401이나 403이면 막힌 것으로
      본다. WebSocket은 늘 이렇게 보고, 연결을 받아들이면 실패다.
    - 안을 볼 수 없는 mount와 HEAD나 OPTIONS만 받는 경로는 따로 시험한 뒤 ``public("MOUNT", 경로)``,
      ``public("HEAD", 경로)``에서 참을 돌려준다.
    """
    names, asked = list(carriers), list(queries)
    if not names:
        raise ValueError("앱이 읽는 인증 헤더의 이름을 주어야 합니다")
    everything, routes = list(_routes(app.routes)), _internal(app, public)
    if not routes:
        raise AssertionError("내부 경로가 하나도 없습니다. public 조건을 확인하세요")
    attempts: list[tuple[str, dict[str, str], str]] = [
        ("header " + name, {name: api_key}, "") for name in names
    ]
    attempts.append(("all headers", dict.fromkeys(names, api_key), ""))
    attempts.append(("bearer", {"Authorization": f"Bearer {api_key}"}, ""))
    attempts += [("query " + name, {}, f"?{name}={api_key}") for name in asked]
    codes = {route: _codes(route.endpoint) for route in routes if route.method != MOUNT}
    opened: list[str] = []
    with _watch(code for found in codes.values() for code in found) as ran:
        for route in routes:
            title = f"{route.method} {route.path}"
            if route.method == MOUNT:
                opened.append(f"{title}: 안의 경로를 볼 수 없습니다. 따로 시험하고 public에서 제외하세요")
                continue
            if route.method in _SIDE_METHODS:
                opened.append(f"{title}: 이 시험이 부르지 않는 메서드만 받습니다. 따로 시험하고 public에서 제외하세요")
                continue
            url = _address(route, samples or {}, sample)
            if _reached(everything, route.method, url) != route.path:
                opened.append(f"{title}: 만든 주소 {url}가 이 경로에 닿지 않습니다. samples를 주세요")
                continue
            inside = route.method == WEBSOCKET or checks_inside(route.method, route.path)
            if not codes[route] and not inside:
                opened.append(f"{title}: 처리기가 실행됐는지 볼 수 없습니다")
                continue
            for label, headers, query in attempts:
                ran.clear()
                answer: str | None = None
                if route.method == WEBSOCKET:
                    answer = "연결됨" if _connects(client, url + query, headers) else None
                else:
                    response = client.request(route.method, url + query, headers=headers)
                    status = response.status_code
                    if not inside and not ran.isdisjoint(codes[route]):
                        answer = f"처리기가 실행됨({status})"
                    elif status == 404:
                        if not _same_as_nothing(client, route, response, url + query, query, headers):
                            answer = "없는 경로와 다른 404"
                    elif status not in (401, 403):
                        answer = str(status)
                if answer is not None:
                    opened.append(f"{title} ({label}): {answer}")
    if opened:
        raise AssertionError("외부 키로 내부 경로의 확인을 지나갔거나 확인하지 못했습니다:\n" + "\n".join(opened))
    return len(routes) * len(attempts)
