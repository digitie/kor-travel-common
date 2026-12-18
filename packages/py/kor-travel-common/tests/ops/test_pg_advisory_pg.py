# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""advisory lock·입장 제한기 PostgreSQL 통합 시험(KT_OPS_PG_DSN)."""

from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from kortravelcommon.outbound_rate import (
    PgRateLimiter,
    RateBusy,
    RateExhausted,
    RateLimits,
    rate_state_ddl,
)
from kortravelcommon.pg_advisory import (
    LockBusy,
    advisory_lock,
    exclusive,
    mutex_key,
    try_advisory_lock,
    try_xact_advisory_lock,
    xact_advisory_lock,
)

pytestmark = [pytest.mark.anyio, pytest.mark.pg]


async def _held_elsewhere(engine, key, *, settle: float = 0.0) -> bool:
    """다른 연결에서 같은 키를 잡을 수 있는지로 보유 여부를 본다.

    폐기된 연결의 backend는 서버가 비동기로 정리하므로 `settle`초까지 다시 본다.
    """
    deadline = asyncio.get_running_loop().time() + settle
    while True:
        async with engine.connect() as other:
            async with try_advisory_lock(other, key) as acquired:
                pass
        if acquired or asyncio.get_running_loop().time() >= deadline:
            return not acquired
        await asyncio.sleep(0.05)


async def test_session_locks_exclude_and_release(admin_engine) -> None:
    key = mutex_key("import", "test", secrets.token_hex(4))
    async with admin_engine.connect() as conn:
        async with advisory_lock(conn, key):
            assert await _held_elsewhere(admin_engine, key)
        assert not await _held_elsewhere(admin_engine, key)
        async with try_advisory_lock(conn, key) as acquired:
            assert acquired
        assert not await _held_elsewhere(admin_engine, key)


async def test_failed_body_discards_connection_and_releases(admin_engine) -> None:
    key = secrets.token_hex(8)
    async with admin_engine.connect() as conn:
        with pytest.raises(Exception, match="division"):
            async with advisory_lock(conn, key):
                await conn.execute(text("SELECT 1/0"))  # transaction 중단 → unlock 문도 거부
        assert conn.invalidated  # 본문 예외는 그대로, 연결은 pool로 돌아가지 않는다
    assert not await _held_elsewhere(admin_engine, key, settle=5)


async def test_session_path_and_commit_after_acquire(admin_engine) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    key = secrets.token_hex(8)
    async with admin_engine.connect() as conn:
        async with AsyncSession(bind=conn) as session:
            async with advisory_lock(session, key):
                assert await _held_elsewhere(admin_engine, key)
                await session.execute(text("SELECT 1"))
        assert not await _held_elsewhere(admin_engine, key)
        async with advisory_lock(conn, key, commit_after_acquire=True):
            assert not conn.in_transaction()  # 획득 autobegin을 닫았다
            async with conn.begin():
                await conn.execute(text("SELECT 1"))
        assert not conn.in_transaction() and not await _held_elsewhere(admin_engine, key)
        table = f"kt_lock_{secrets.token_hex(4)}"
        async with conn.begin():
            await conn.execute(text(f"CREATE TABLE {table} (v int)"))
        try:
            async with advisory_lock(conn, key, commit_after_acquire=True):
                await conn.execute(text(f"INSERT INTO {table} VALUES (1)"))  # commit하지 않은 본문
            assert (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar() == 0
            await conn.rollback()
        finally:
            async with conn.begin():
                await conn.execute(text(f"DROP TABLE {table}"))
        async with AsyncSession(bind=conn) as session:
            with pytest.raises(TypeError):
                async with advisory_lock(session, key, commit_after_acquire=True):
                    pass
    async with AsyncSession(admin_engine) as unpinned:  # engine에 묶인 session은 거부
        with pytest.raises(TypeError):
            async with advisory_lock(unpinned, key):
                pass


async def test_cancelled_wait_discards_connection(admin_engine) -> None:
    key = secrets.token_hex(8)
    async with exclusive(admin_engine, key):
        async with admin_engine.connect() as conn:
            waiter = asyncio.create_task(advisory_lock(conn, key).__aenter__())
            await asyncio.sleep(0.3)
            waiter.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiter
            assert conn.invalidated
    assert not await _held_elsewhere(admin_engine, key, settle=5)


async def test_pinned_session_commit_inside_body_still_releases(admin_engine) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    key = secrets.token_hex(8)
    async with admin_engine.connect() as conn:
        async with AsyncSession(bind=conn) as session:
            async with advisory_lock(session, key):
                await session.execute(text("SELECT 1"))
                await session.commit()
        assert not conn.invalidated
    assert not await _held_elsewhere(admin_engine, key)


async def test_exclusive_body_failure_releases(admin_engine) -> None:
    key = secrets.token_hex(8)
    with pytest.raises(RuntimeError):
        async with exclusive(admin_engine, key):
            raise RuntimeError("body")
    assert not await _held_elsewhere(admin_engine, key)


async def test_rate_limiter_uses_db_clock_across_processes(admin_engine) -> None:
    table = f"kt_rate_{secrets.token_hex(4)}"
    async with admin_engine.begin() as conn:
        await conn.execute(text(rate_state_ddl(table)))
    try:
        factory = async_sessionmaker(admin_engine)
        limits = RateLimits(rpm=2, tpm=10_000, rpd=1000)
        a = PgRateLimiter(factory, table=table, limits=limits)
        b = PgRateLimiter(factory, table=table, limits=limits)
        results = []
        for limiter in (a, b, a, b):
            try:
                await limiter.acquire("k", max_wait_seconds=0)
                results.append(True)
            except RateBusy:
                results.append(False)
        assert results == [True, True, False, False]
    finally:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f"DROP TABLE {table}"))


async def test_exclusive_raises_busy_and_body_uses_other_connection(admin_engine) -> None:
    key = mutex_key("job", secrets.token_hex(4))
    async with exclusive(admin_engine, key):
        with pytest.raises(LockBusy) as caught:
            async with exclusive(admin_engine, key):
                pass
        assert caught.value.label == key
    async with exclusive(admin_engine, key, wait=True):
        assert await _held_elsewhere(admin_engine, key)
    assert not await _held_elsewhere(admin_engine, key)


async def test_exclusive_wait_blocks_until_release(admin_engine) -> None:
    key = secrets.token_hex(8)
    order: list[str] = []
    released = asyncio.Event()

    async def holder() -> None:
        async with exclusive(admin_engine, key):
            order.append("held")
            await released.wait()
            order.append("releasing")

    task = asyncio.create_task(holder())
    while not order:
        await asyncio.sleep(0.01)

    async def waiter() -> None:
        async with exclusive(admin_engine, key, wait=True):
            order.append("waiter")

    waiting = asyncio.create_task(waiter())
    await asyncio.sleep(0.2)
    assert order == ["held"]
    released.set()
    await asyncio.gather(task, waiting)
    assert order == ["held", "releasing", "waiter"]


async def test_xact_locks_release_on_commit(admin_engine) -> None:
    key = secrets.token_hex(8)
    async with admin_engine.begin() as conn:
        await xact_advisory_lock(conn, key)
        async with admin_engine.begin() as other:
            assert await try_xact_advisory_lock(other, key) is False
    async with admin_engine.begin() as other:
        assert await try_xact_advisory_lock(other, key) is True


async def test_shared_locks_coexist_and_block_exclusive(admin_engine) -> None:
    key = secrets.token_hex(8)
    async with exclusive(admin_engine, key, shared=True):
        # 공유끼리는 함께 잡힌다.
        async with exclusive(admin_engine, key, shared=True):
            pass
        async with admin_engine.connect() as conn:
            async with try_advisory_lock(conn, key, shared=True) as acquired:
                assert acquired
        # 배타는 막힌다.
        with pytest.raises(LockBusy):
            async with exclusive(admin_engine, key):
                pass
        assert await _held_elsewhere(admin_engine, key)
    # 공유 잠금이 같은 모드로 풀렸다(배타 잠금이 잡힌다).
    assert not await _held_elsewhere(admin_engine, key)
    async with exclusive(admin_engine, key):
        with pytest.raises(LockBusy):
            async with exclusive(admin_engine, key, shared=True):
                pass
    async with admin_engine.connect() as conn:
        async with conn.begin():
            await xact_advisory_lock(conn, key, shared=True)
            assert await _held_elsewhere(admin_engine, key)
            async with admin_engine.connect() as other, other.begin():
                assert await try_xact_advisory_lock(other, key, shared=True)
                assert not await try_xact_advisory_lock(other, key)
        assert not await _held_elsewhere(admin_engine, key)


async def test_pg_rate_limiter(admin_engine) -> None:
    table = f"kt_rate_{secrets.token_hex(4)}"
    async with admin_engine.begin() as conn:
        await conn.execute(text(rate_state_ddl(table)))
    try:
        now = [datetime(2026, 12, 17, 0, 0, 0, tzinfo=UTC)]
        slept: list[float] = []

        async def sleep(seconds: float) -> None:
            slept.append(seconds)
            now[0] += timedelta(seconds=seconds)

        limiter = PgRateLimiter(
            async_sessionmaker(admin_engine), table=table,
            limits=RateLimits(rpm=2, tpm=100, rpd=3), clock=lambda: now[0], sleep=sleep,
        )
        await limiter.acquire("gemini", tokens=10)
        await limiter.acquire("gemini", tokens=10)
        with pytest.raises(RateBusy) as busy:
            await limiter.acquire("gemini", tokens=10, max_wait_seconds=0)
        assert busy.value.retry_after > 0
        await limiter.acquire("gemini", tokens=10)  # 다음 분 창까지 기다린다
        assert slept and slept[0] > 59
        with pytest.raises(RateExhausted):
            await limiter.acquire("gemini", tokens=10)  # rpd=3
        await limiter.acquire("deepseek", tokens=10)  # 키마다 행이 따로다
        with pytest.raises(RateExhausted):
            await limiter.acquire("other", tokens=101)
        async with admin_engine.connect() as conn:
            query = text(f"SELECT key, day_count FROM {table} ORDER BY key")
            rows = (await conn.execute(query)).all()
        assert [tuple(row) for row in rows] == [("deepseek", 1), ("gemini", 3)]
    finally:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f"DROP TABLE {table}"))


async def test_pg_rate_limiter_concurrent_admissions_are_counted_once(admin_engine) -> None:
    table = f"kt_rate_{secrets.token_hex(4)}"
    async with admin_engine.begin() as conn:
        await conn.execute(text(rate_state_ddl(table)))
    try:
        limiter = PgRateLimiter(
            async_sessionmaker(admin_engine), table=table,
            limits=RateLimits(rpm=5, tpm=10_000, rpd=1000),
        )
        results = await asyncio.gather(
            *(limiter.acquire("k", tokens=1, max_wait_seconds=0) for _ in range(8)),
            return_exceptions=True,
        )
        admitted = [r for r in results if r is None]
        assert len(admitted) == 5
        assert all(isinstance(r, RateBusy) for r in results if r is not None)
    finally:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f"DROP TABLE {table}"))
