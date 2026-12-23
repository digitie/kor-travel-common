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
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator
from typing import Any

__all__ = ["assert_external_key_stays_outside", "internal_routes"]

WEBSOCKET = "WEBSOCKET"
_REFUSED = frozenset({401, 403, 404})


def _routes(routes: Iterable[Any], prefix: str = "") -> Iterator[tuple[str, str]]:
    for route in routes:
        # 최근 FastAPI는 include_router한 것을 묶음으로 둔다. prefix까지 반영한 경로는 묶음이 안다.
        grouped = getattr(route, "effective_route_contexts", None)
        for item in grouped() if grouped is not None else [route]:
            inner = getattr(item, "starlette_route", None)
            path = getattr(item, "path", None) or getattr(inner, "path", None) or ""
            nested = getattr(item, "routes", None) or getattr(inner, "routes", None)
            if nested:  # Mount
                yield from _routes(nested, prefix + path)
                continue
            methods = getattr(item, "methods", None) or getattr(inner, "methods", None)
            for method in methods or ([WEBSOCKET] if "WebSocket" in type(inner or item).__name__ else ()):
                yield method, prefix + path


def internal_routes(app: Any, public: Callable[[str, str], bool]) -> list[tuple[str, str]]:
    """앱의 (메서드, 경로 틀) 가운데 ``public``이 아닌 것. OpenAPI에서 숨긴 경로와 WebSocket
    (메서드가 ``WEBSOCKET``)도 들어간다. 경로를 놓치지 않았는지 앱의 경로 수와 한 번 대조한다."""
    return sorted({(method, path) for method, path in _routes(app.routes)
                   if method not in ("HEAD", "OPTIONS") and not public(method, path)})


def _connects(client: Any, url: str, headers: dict[str, str]) -> bool:
    from starlette.websockets import WebSocketDisconnect

    try:
        with client.websocket_connect(url, headers=dict(headers)):
            return True
    except WebSocketDisconnect:
        return False


def assert_external_key_stays_outside(
    client: Any, app: Any, api_key: str, *, public: Callable[[str, str], bool],
    carriers: Iterable[str], queries: Iterable[str] = (), sample: str = "1",
) -> int:
    """내부 경로마다 키를 여러 자리에 넣어 부르고 401, 403, 404만 오는지 본다. 부른 횟수를 돌려준다.

    ``client``는 ``TestClient``처럼 ``request(method, url, headers=...)``가 있는 것이다. 검증 오류(422)나
    5xx도 실패다. 본문을 읽거나 실행한 뒤에 막았다는 뜻일 수 있다.
    """
    names, asked = list(carriers), list(queries)
    if not names:
        raise ValueError("앱이 읽는 인증 헤더의 이름을 주어야 합니다")
    routes = internal_routes(app, public)
    if not routes:
        raise AssertionError("내부 경로가 하나도 없습니다. public 조건을 확인하세요")
    attempts: list[tuple[str, dict[str, str], str]] = [
        ("header " + name, {name: api_key}, "") for name in names
    ]
    attempts.append(("all headers", dict.fromkeys(names, api_key), ""))
    attempts.append(("bearer", {"Authorization": f"Bearer {api_key}"}, ""))
    attempts += [("query " + name, {}, f"?{name}={api_key}") for name in asked]
    opened: list[str] = []
    for method, path in routes:
        url = re.sub(r"\{[^}]*\}", sample, path)
        for label, headers, query in attempts:
            if method == WEBSOCKET:
                answer = "연결됨" if _connects(client, url + query, headers) else None
            else:
                status = client.request(method, url + query, headers=headers).status_code
                answer = None if status in _REFUSED else str(status)
            if answer is not None:
                opened.append(f"{method} {path} ({label}): {answer}")
    if opened:
        raise AssertionError("외부 키로 내부 경로의 확인을 지나갔습니다:\n" + "\n".join(opened))
    return len(routes) * len(attempts)
