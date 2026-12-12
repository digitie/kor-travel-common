# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""PostgreSQL 통합 시험 도우미: 시험마다 새 스키마·원장 소유 역할·runtime 역할."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass

DSN = os.environ.get("KT_OPS_PG_DSN")


@dataclass
class PgLedger:
    admin: object  # AsyncEngine(superuser)
    app: object  # AsyncEngine — 연결마다 SET ROLE runtime
    schema: str
    owner: str
    runtime: str
    cfg: object


async def _exec_all(engine, statements, *, role: str | None = None) -> None:
    from sqlalchemy import text

    async with engine.begin() as conn:
        if role:
            await conn.execute(text(f'SET LOCAL ROLE "{role}"'))
        for stmt in statements:
            await conn.execute(text(stmt))


def _app_engine(role: str):
    from sqlalchemy import event
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(DSN, pool_size=20, max_overflow=20)

    @event.listens_for(engine.sync_engine, "connect")
    def _set_role(dbapi_conn, _record):  # noqa: ANN001
        cursor = dbapi_conn.cursor()
        cursor.execute(f'SET ROLE "{role}"')
        cursor.close()
        dbapi_conn.commit()  # SET은 transaction과 함께 되돌려지므로 commit으로 고정한다

    return engine


async def make_ledger(
    admin, *, patch=None, namespace_key: int | None = None, store: bool = False,
    maintenance: bool = True,
) -> PgLedger:
    from kortravelcommon.ops.events import LedgerConfig, ledger_upgrade_sql
    from kortravelcommon.ops.store import store_upgrade_sql

    tag = secrets.token_hex(4)
    schema, owner, runtime = f"t_{tag}", f"kt_owner_{tag}", f"kt_rt_{tag}"
    cfg = LedgerConfig(
        namespace_key=namespace_key if namespace_key is not None else int(tag, 16) & 0x7FFFFFFF,
        schema=schema,
        runtime_roles=(runtime,),
        maintenance_roles=(runtime,) if maintenance else (),
    )
    await _exec_all(
        admin,
        [
            f'CREATE ROLE "{owner}" NOLOGIN',
            f'CREATE ROLE "{runtime}" NOLOGIN',
            f'CREATE SCHEMA {schema} AUTHORIZATION "{owner}"',
        ],
    )
    stmts = ledger_upgrade_sql(cfg) + (store_upgrade_sql(cfg) if store else [])
    if patch is not None:
        stmts = [patch(s) for s in stmts]
    await _exec_all(admin, stmts, role=owner)
    return PgLedger(admin, _app_engine(runtime), schema, owner, runtime, cfg)


async def drop_ledger(led: PgLedger) -> None:
    await led.app.dispose()
    await _exec_all(
        led.admin,
        [
            f"DROP SCHEMA {led.schema} CASCADE",
            f'DROP OWNED BY "{led.runtime}"',
            f'DROP ROLE "{led.runtime}"',
            f'DROP ROLE "{led.owner}"',
        ],
    )
