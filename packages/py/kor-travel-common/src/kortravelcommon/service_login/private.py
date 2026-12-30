# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@601ea878 apps/api/app/middleware/map_auth.py
# Modified: 2026-12-31 service-scoped authentication
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .credentials import Denied


async def serve(app: ASGIApp, scope: Scope, receive: Receive, send: Send) -> None:
    started = False
    failed = False

    async def private(message: Message) -> None:
        nonlocal started, failed
        if message["type"] == "http.response.start":
            started = True
            headers = MutableHeaders(scope=message)
            if message["status"] == 500:
                message["status"] = 503
            headers["cache-control"] = "no-store"
            headers["referrer-policy"] = "no-referrer"
            if message["status"] >= 400:
                failed = True
                headers["content-length"] = "0"
                if "content-type" in headers:
                    del headers["content-type"]
        if failed and message["type"] == "http.response.body":
            message = {**message, "body": b""}
        await send(message)

    try:
        if scope["method"] == "OPTIONS":
            await Response(status_code=204)(scope, receive, private)
            return
        if scope["path"].endswith("/"):
            raise Denied
        if scope["method"] == "POST":
            types = Headers(scope=scope).getlist("content-type")
            if len(types) != 1 or types[0].split(";")[0].lower().strip() != "application/json":
                raise Denied
        await app(scope, receive, private)
        return
    except Denied:
        status = 401
    except Exception:
        # No exception text, request body, authorization URL or SQL parameters in logs.
        status = 503
    if not started:
        await Response(status_code=status)(scope, receive, private)
