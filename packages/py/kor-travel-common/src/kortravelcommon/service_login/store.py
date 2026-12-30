# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: digitie/pinvi@601ea878 apps/api/app (map_auth.py)
# Modified: 2026-12-31 service-scoped authentication
"""Dedicated least-privilege login pool. No fallback to application credentials."""

from typing import Any

from sqlalchemy import URL, event, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from .settings import Settings


class StoreUnavailable(Exception):
    pass


def _url(config: Settings) -> URL:
    name = config.store
    try:
        url = make_url(config.database_url)
    except Exception:
        raise StoreUnavailable from None
    socket = url.query.get("host")
    if (
        url.drivername != "postgresql+asyncpg"
        or url.database != name
        or url.username != name
        or not url.password
        or set(url.query) - {"host", "ssl"}
        or url.query.get("ssl") not in (None, "require", "verify-ca", "verify-full")
        or (
            socket is not None
            and (url.host or not isinstance(socket, str) or not socket.startswith("/"))
        )
        or (socket is None and (not url.host or "," in url.host))
    ):
        raise StoreUnavailable
    return url


def create_engine(config: Settings) -> AsyncEngine:
    name = config.store
    url = _url(config)
    engine = create_async_engine(
        url,
        hide_parameters=True,
        pool_size=3,
        max_overflow=1,
        pool_pre_ping=True,
        pool_timeout=3,
        connect_args={
            "timeout": 3,
            "command_timeout": 5,
            "server_settings": {
                "search_path": "pg_catalog",
                "lock_timeout": "3s",
                "statement_timeout": "5s",
            },
        },
    )

    # 잘못된 프록시 매핑, 역할 전환, DB 복제를 실제 연결마다 확인한 후 풀에 넣는다.
    async def verify(raw: Any) -> None:
        matched = await raw.fetchval(
            """
            SELECT current_database() = $1 AND current_user = $1 AND session_user = $1
                AND current_setting('log_parameter_max_length') = '0'
                AND current_setting('log_parameter_max_length_on_error') = '0'
                AND EXISTS (SELECT FROM map_auth.store WHERE version = 1 AND name = $1)
                AND NOT EXISTS (SELECT FROM pg_catalog.pg_namespace WHERE nspname = 'app')
                AND EXISTS (SELECT FROM pg_catalog.pg_roles r WHERE rolname = $1
                    AND rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
                      OR rolreplication OR rolbypassrls OR rolinherit)
                    AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members WHERE member = r.oid))
            """,
            name,
        )
        if matched is not True:
            raise StoreUnavailable

    @event.listens_for(engine.sync_engine, "connect")
    def check(connection: Any, _: object) -> None:
        try:
            connection.run_async(verify)
        except Exception:
            connection.terminate()
            raise StoreUnavailable from None

    return engine
