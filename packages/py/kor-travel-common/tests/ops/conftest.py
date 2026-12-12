# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 콘솔 시험 공용 fixture. 대상 PostgreSQL은 18만이다(운영 공용 instance).

`pg` 표시 시험은 `KT_OPS_PG_DSN`(superuser, 예 `postgresql+asyncpg://postgres@127.0.0.1:5432/ktops`)
이 있어야 돈다. 시험마다 새 스키마와 원장 소유 역할·runtime 역할을 만들고 지운다.
`KT_OPS_REQUIRE_PG=1`이면 DSN이 없을 때 건너뛰지 않고 실패한다(CI가 skip을 통과로 세지 않게).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("fastapi")

from opspg import PgLedger, drop_ledger, make_ledger  # noqa: E402

DSN = os.environ.get("KT_OPS_PG_DSN")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if DSN:
        return
    pg_items = [item for item in items if "pg" in item.keywords]
    if pg_items and os.environ.get("KT_OPS_REQUIRE_PG") == "1":
        raise pytest.UsageError("KT_OPS_REQUIRE_PG=1인데 KT_OPS_PG_DSN이 없다")
    for item in pg_items:
        item.add_marker(pytest.mark.skip(reason="KT_OPS_PG_DSN 없음"))


@pytest.fixture
async def admin_engine() -> AsyncIterator[object]:
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(DSN, pool_size=10, max_overflow=20)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def ledger(admin_engine) -> AsyncIterator[PgLedger]:
    led = await make_ledger(admin_engine)
    try:
        yield led
    finally:
        await drop_ledger(led)
