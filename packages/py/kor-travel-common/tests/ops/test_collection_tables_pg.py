# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 주기와 수집 부하 표를 실제 PostgreSQL 18에서 본다."""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import MetaData, func, insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from kortravelcommon.collection_load import (
    LoadSample,
    collection_load_tables,
    delete_old_loads,
    keep_watching,
    recent_loads,
    running_loads,
    save_samples,
)
from kortravelcommon.collection_sampler import _SESSIONS
from kortravelcommon.schedule_settings import (
    RevisionConflict,
    mark_applied,
    read_settings,
    save_setting,
    schedule_settings_table,
)

pytestmark = [pytest.mark.pg, pytest.mark.anyio]


@pytest.fixture
async def space(admin_engine: AsyncEngine) -> AsyncIterator[MetaData]:
    schema = f"t_{secrets.token_hex(4)}"
    metadata = MetaData()
    schedule_settings_table(metadata, schema=schema)
    collection_load_tables(metadata, schema=schema)
    async with admin_engine.begin() as conn:
        await conn.execute(text(f"CREATE SCHEMA {schema}"))
        await conn.run_sync(metadata.create_all)
    metadata.info["schema"] = schema
    try:
        yield metadata
    finally:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))


async def _save(conn: AsyncConnection, space: MetaData, revision: int, cron: str | None = "5 3 * * *"):  # noqa: ANN202, E501
    table = schedule_settings_table(space, schema=space.info["schema"])
    return await conn.run_sync(lambda c: save_setting(
        c, table, schedule="ferry", cron=cron, base_cron="0 3 * * *",
        expected_revision=revision, actor="kim", reason="새 시간표",
    ))


async def test_save_reset_and_applied(admin_engine: AsyncEngine, space: MetaData) -> None:
    table = schedule_settings_table(space, schema=space.info["schema"])

    async def mark(revision: int, cron: str) -> bool:
        async with admin_engine.begin() as conn:
            return await conn.run_sync(
                lambda c: mark_applied(c, table, schedule="ferry", revision=revision, cron=cron)
            )

    async with admin_engine.begin() as conn:
        first = await _save(conn, space, 0)
    assert (first.revision, first.cron, first.applied) == (1, "5 3 * * *", False)
    assert not await mark(1, "0 3 * * *")
    assert not await mark(1, "5 4 * * *")
    assert await mark(1, "5 3 * * *") and not await mark(1, "5 3 * * *")
    # 옛 코드가 같은 번호에 다른 주기를 기록했어도 올바른 정의로 한 번만 복구한다.
    async with admin_engine.begin() as conn:
        await conn.execute(update(table).values(applied_cron="0 3 * * *"))
        wrong = await conn.run_sync(lambda c: read_settings(c, table))
    assert not wrong["ferry"].applied
    assert await mark(1, "5 3 * * *") and not await mark(1, "5 3 * * *")
    async with admin_engine.begin() as conn:
        second = await _save(conn, space, 1, None)
    assert (second.revision, second.cron, second.applied) == (2, None, False)
    assert second.applied_cron == "5 3 * * *"
    assert not await mark(1, "x")
    assert not await mark(2, "5 3 * * *")
    assert await mark(2, "0 3 * * *")
    async with admin_engine.connect() as conn:
        stored = await conn.run_sync(lambda c: read_settings(c, table))
    assert stored["ferry"].applied and stored["ferry"].applied_cron == "0 3 * * *"


@pytest.mark.parametrize("revision", [0, 1])
async def test_only_one_of_two_editors_wins(
    admin_engine: AsyncEngine, space: MetaData, revision: int
) -> None:
    if revision:
        async with admin_engine.begin() as conn:
            await _save(conn, space, 0)

    async def edit() -> int:
        async with admin_engine.begin() as conn:
            saved = await _save(conn, space, revision)
            await asyncio.sleep(0.2)
            return saved.revision

    results = await asyncio.gather(edit(), edit(), return_exceptions=True)
    conflict, = (r for r in results if isinstance(r, RevisionConflict))
    assert revision + 1 in results
    assert conflict.current is not None and conflict.current.revision == revision + 1


async def test_saved_value_and_audit_roll_back_together(
    admin_engine: AsyncEngine, space: MetaData
) -> None:
    table = schedule_settings_table(space, schema=space.info["schema"])
    with pytest.raises(RuntimeError):
        async with admin_engine.begin() as conn:
            await _save(conn, space, 0)
            raise RuntimeError("감사 기록 실패")
    async with admin_engine.connect() as conn:
        assert await conn.run_sync(lambda c: read_settings(c, table)) == {}


def _sample(run: str = "r1", *, finished: bool = False, rss: int = 10, job: str = "ferry"):  # noqa: ANN202
    return LoadSample(
        run_id=run, job_name=job, started_at=datetime.now(UTC), finished=finished, samples=1,
        cpu_seconds=1.5, peak_rss_bytes=rss, read_bytes=0, write_bytes=0, db_active_seconds=0,
        db_lock_seconds=0, db_read_bytes=0, db_wal_bytes=0, now_cpu_cores=0.5, now_rss_bytes=rss,
        now_read_per_second=0, now_write_per_second=0, now_db_sessions=1, now_db_active=0,
        now_db_waiting=0,
    )


async def test_samples_watch_and_retention(admin_engine: AsyncEngine, space: MetaData) -> None:
    tables = collection_load_tables(space, schema=space.info["schema"])
    loads, watch = tables

    async def run(function, *args, **kwargs):  # noqa: ANN001, ANN202
        async with admin_engine.begin() as conn:
            return await conn.run_sync(lambda c: function(c, tables, *args, **kwargs))

    assert await run(save_samples, [_sample()]) is False
    await run(keep_watching)
    assert await run(save_samples, [_sample(rss=20)]) is True
    running = await run(running_loads)
    assert [(r["run_id"], r["now_rss_bytes"]) for r in running] == [("r1", 20)]
    async with admin_engine.begin() as conn:
        until = (await conn.execute(select(watch.c.until))).scalar_one()
    await run(keep_watching)  # 아직 넉넉하면 다시 쓰지 않는다.
    async with admin_engine.begin() as conn:
        assert (await conn.execute(select(watch.c.until))).scalar_one() == until
        await conn.execute(update(watch).values(until=func.now() - timedelta(seconds=1)))
    assert await run(save_samples, [_sample(finished=True, rss=30)]) is False
    await run(save_samples, [_sample(rss=99)])  # 끝난 기록은 되살아나지 않는다.
    assert await run(running_loads) == []
    assert [r["peak_rss_bytes"] for r in await run(recent_loads, "ferry")] == [30]

    async with admin_engine.begin() as conn:
        row = {k: v for k, v in (await run(recent_loads, "ferry"))[0].items()}
        await conn.execute(insert(loads), [
            row | {"run_id": f"old{i}", "started_at": datetime.now(UTC) - timedelta(days=i)}
            for i in range(1, 6)
        ])
    assert await run(delete_old_loads, keep_days=4, batch=1) == 1
    assert await run(delete_old_loads, keep_days=4) == 1
    assert await run(delete_old_loads, keep_runs_per_job=2) == 2
    assert [r["run_id"] for r in await run(recent_loads, "ferry")] == ["r1", "old1"]


async def test_session_query_sees_only_its_own_run(admin_engine: AsyncEngine) -> None:
    """실행별 DB 사용은 PostgreSQL 18의 연결별 통계로 센다."""
    url = admin_engine.url
    engine = create_async_engine(
        url, connect_args={"server_settings": {"application_name": "dagster-run:abcd1234"}}
    )
    try:
        async with engine.connect() as busy:
            await busy.execute(text("CREATE TEMP TABLE big AS SELECT generate_series(1, 200000) g"))
            await busy.execute(text("CREATE TABLE t522_wal AS SELECT * FROM big"))
            await busy.commit()
            await asyncio.sleep(1.2)  # 통계는 1초에 한 번까지만 내보낸다.
            await busy.execute(text("DROP TABLE t522_wal"))
            await busy.commit()
            await asyncio.sleep(0.3)
            async with admin_engine.connect() as conn:
                names = {"names": ["dagster-run:abcd1234"]}
                rows = (await conn.execute(text(_SESSIONS), names)).mappings().all()
        assert len(rows) == 1
        assert rows[0]["active"] is False and rows[0]["waiting"] is False
        assert rows[0]["wal"] > 0 and rows[0]["read"] >= 0
    finally:
        await engine.dispose()
