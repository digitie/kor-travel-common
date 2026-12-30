# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Isolate credentials, validation errors and login traffic from host endpoints."""

import hashlib
from datetime import UTC, datetime

from fastapi import FastAPI
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from ..web.rate_limit import PostgresRateLimitBackend, fixed_window
from .credentials import Denied, credential, request_client
from .private import serve
from .routes import map_callback, router
from .settings import CALLBACK, Group, Settings
from .store import create_engine


class LoginBoundary:
    def __init__(self, app: ASGIApp, group: Group):
        self.app = app
        self.group = group
        self.api = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, redirect_slashes=False)
        self.api.include_router(router)
        self.api.add_api_route(CALLBACK, map_callback, methods=["GET"], response_model=None)
        self.api.add_exception_handler(Denied, self._denied)
        self.pool = None

    @staticmethod
    async def _denied(request: Request, exc: Exception) -> Response:
        return Response(status_code=401)

    async def _login(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope)
        client = request_client(request)
        if (client == "forest") != (self.group == "forest"):
            raise Denied
        if scope["path"] == CALLBACK and self.group == "transport":
            # Each gateway replaces this header with its own fixed client name.
            expected = "fuel" if client == "fuel-android" else client
            if request.headers.getlist("x-kt-login-callback") != [expected]:
                raise Denied
        if self.pool is None:
            config = Settings.load(self.group)
            self.api.state.config = config
            self.pool = create_engine(config)
            self.api.state.pool = self.pool
            self.rate = PostgresRateLimitBackend(self.pool, table="map_auth.rate_limit_buckets")
        action = scope["path"].rsplit("/", 1)[-1]
        # Gateways must also enforce end-user limits. Never trust forwarded IP headers here.
        if action in ("session", "check", "logout"):
            identity = credential(request, client, check=action == "check")[1]
        else:
            identity = request.client.host if request.client else "unknown"
        label = "session" if action in ("session", "check", "logout") else "login"
        key = hashlib.sha256(f"{client}:{label}:{identity}".encode()).hexdigest()
        window = fixed_window(datetime.now(UTC), 60)
        count = await self.rate.hit(
            bucket_hash=key,
            limit_name=label,
            window_start=window.start,
            expires_at=window.expires_at,
        )
        if count > 300:
            await Response(status_code=429, headers={"Retry-After": "60"})(scope, receive, send)
            return
        if count == 1 or count % 50 == 0:
            await self.rate.cleanup_expired(batch_size=32)
        await self.api(scope, receive, send)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            try:
                await self.app(scope, receive, send)
            finally:
                if self.pool is not None:
                    await self.pool.dispose()
                    self.pool = None
            return
        if scope["type"] == "http" and (
            scope["path"].startswith("/map-auth/") or scope["path"] == CALLBACK
        ):
            await serve(self._login, dict(scope), receive, send)
            return
        await self.app(scope, receive, send)
