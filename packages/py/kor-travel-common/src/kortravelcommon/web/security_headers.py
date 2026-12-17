# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@d64c3fe1 apps/api/app/middleware/security_headers.py
# Modified: 2026-12-17 — 순수 ASGI로 바꾸고 HSTS 조건·CSP 제외 경로·추가 헤더를 주입받게 했다.
"""API 응답의 기본 보안 헤더.

이미 있는 헤더는 덮지 않는다(handler가 정한 값이 우선). CSP는 JSON API용
``default-src 'none'``이며 Swagger·ReDoc 문서 경로에는 걸지 않는다.

HSTS는 실제 요청 scheme이 https이거나 ``force_hsts=True``(운영 배포가 TLS 종단 뒤)일 때만
싣는다. ``X-Forwarded-Proto``는 믿지 않는다 — 아무 client나 그 헤더로 평문 HTTP 응답에 HSTS를
싣게 만들 수 있다.

``ServerErrorMiddleware``가 만드는 500은 사용자 미들웨어 바깥이라 이 미들웨어를 지나지 않는다.
500에도 헤더를 싣으려면 앱의 ``Exception`` handler에서 :func:`apply_security_headers`를 부른다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from starlette.datastructures import MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

__all__ = [
    "API_CONTENT_SECURITY_POLICY",
    "DEFAULT_SECURITY_HEADERS",
    "DOCS_PATHS",
    "STRICT_TRANSPORT_SECURITY",
    "SecurityHeadersMiddleware",
    "apply_security_headers",
    "security_headers",
]

API_CONTENT_SECURITY_POLICY = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
STRICT_TRANSPORT_SECURITY = "max-age=31536000; includeSubDomains"
DEFAULT_SECURITY_HEADERS: Mapping[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
}
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


def _csp_applies(path: str, bypass: Iterable[str]) -> bool:
    for prefix in bypass:
        if path == prefix or path.startswith(prefix.rstrip("/") + "/"):
            return False
    return True


def security_headers(
    path: str,
    *,
    secure_transport: bool,
    force_hsts: bool = False,
    csp: str | None = API_CONTENT_SECURITY_POLICY,
    csp_bypass_paths: Iterable[str] = DOCS_PATHS,
    extra: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """``path`` 응답에 실을 헤더. ``extra``는 기본값을 덮는다(예: ``Permissions-Policy``)."""
    headers = {**DEFAULT_SECURITY_HEADERS, **(extra or {})}
    if csp and _csp_applies(path, csp_bypass_paths):
        headers.setdefault("Content-Security-Policy", csp)
    if secure_transport or force_hsts:
        headers.setdefault("Strict-Transport-Security", STRICT_TRANSPORT_SECURITY)
    return headers


def apply_security_headers(response: Response, *, path: str, secure_transport: bool,
                           **options: object) -> None:
    """이미 만든 ``Response``에 없는 보안 헤더만 더한다(앱 500 handler용)."""
    for name, value in security_headers(
        path, secure_transport=secure_transport, **options,  # type: ignore[arg-type]
    ).items():
        response.headers.setdefault(name, value)


class SecurityHeadersMiddleware:
    """``http.response.start``에 없는 보안 헤더를 더하는 순수 ASGI 미들웨어."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        force_hsts: bool = False,
        csp: str | None = API_CONTENT_SECURITY_POLICY,
        csp_bypass_paths: Iterable[str] = DOCS_PATHS,
        extra: Mapping[str, str] | None = None,
    ) -> None:
        self.app = app
        self.force_hsts = force_hsts
        self.csp = csp
        self.csp_bypass_paths = tuple(csp_bypass_paths)
        self.extra = dict(extra or {})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        values = security_headers(
            str(scope.get("path", "")), secure_transport=scope.get("scheme") == "https",
            force_hsts=self.force_hsts, csp=self.csp, csp_bypass_paths=self.csp_bypass_paths,
            extra=self.extra,
        )

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                headers = MutableHeaders(scope=message)
                for name, value in values.items():
                    if name not in headers:
                        headers.append(name, value)
            await send(message)

        await self.app(scope, receive, send_with_headers)
