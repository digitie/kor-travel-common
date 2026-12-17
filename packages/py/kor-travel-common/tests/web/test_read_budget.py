# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""읽기 마감·문장 상한·마감 연동 pool. FastAPI 없이 import되는지도 본다."""

from __future__ import annotations

import asyncio
import contextvars
import subprocess
import sys
import time

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy.exc import TimeoutError as PoolTimeoutError  # noqa: E402

from kortravelcommon.web import read_budget as rb  # noqa: E402


def test_import_does_not_pull_fastapi() -> None:
    code = (
        "import sys, kortravelcommon.web.read_budget, kortravelcommon.web.db_errors;"
        "assert 'fastapi' not in sys.modules and 'starlette' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_read_deadline_nests_and_budget() -> None:
    assert rb.statement_timeout_ms() is None
    with rb.read_deadline(10) as outer:
        with rb.read_deadline(100) as inner:
            assert inner == outer
        timeout = rb.statement_timeout_ms()
        assert timeout is not None and 9000 < timeout <= 9700
        assert rb.statement_timeout_ms(cap_seconds=5) == 5000
        # 명시적 None은 "마감 없음"이다 — 문맥 마감을 쓰지 않는다.
        assert rb.statement_timeout_ms(None) is None
        assert rb.remaining_read_seconds(None) is None
    assert rb.statement_timeout_ms(time.monotonic() + 0.5, floor_ms=250) == 250
    with pytest.raises(rb.ReadBudgetExceeded):
        rb.statement_timeout_ms(time.monotonic() + 0.1)
    assert not issubclass(rb.ReadBudgetExceeded, TimeoutError)
    with pytest.raises(ValueError):
        rb.statement_timeout_ms(time.monotonic() + 5, floor_ms=0)
    assert rb.READ_DEADLINE.get() is None


def test_read_deadline_reset_across_context_copies() -> None:
    manager = rb.read_deadline(5)
    contextvars.copy_context().run(manager.__enter__)
    # 다른 문맥에서 정리해도 ValueError 없이 지운다(동기 yield 의존성의 threadpool 복사본).
    manager.__exit__(None, None, None)
    assert rb.READ_DEADLINE.get() is None


class _AsyncRecorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def execute(self, statement, parameters=None):
        self.calls.append((str(statement), parameters))


class _SyncRecorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def execute(self, statement, parameters=None):
        self.calls.append((str(statement), parameters))


def test_apply_statement_budget_binds_values() -> None:
    recorder = _AsyncRecorder()
    assert asyncio.run(rb.apply_statement_budget(recorder)) is None
    assert recorder.calls == []
    timeout = asyncio.run(rb.apply_statement_budget(recorder, time.monotonic() + 1.3))
    assert timeout is not None and 900 <= timeout <= 1000
    sql, params = recorder.calls[0]
    assert "set_config('lock_timeout'" in sql and ":statement" in sql
    assert params == {"statement": f"{timeout}ms", "lock": f"{timeout}ms"}
    asyncio.run(rb.apply_statement_budget(recorder, time.monotonic() + 10, lock_timeout_ms=None))
    assert "lock_timeout" not in recorder.calls[-1][0]
    with pytest.raises(ValueError):
        asyncio.run(rb.apply_statement_budget(recorder, time.monotonic() + 10, lock_timeout_ms=0))


def test_apply_statement_budget_sync_for_listeners() -> None:
    recorder = _SyncRecorder()
    assert rb.apply_statement_budget_sync(recorder, None) is None
    with rb.read_deadline(3):
        timeout = rb.apply_statement_budget_sync(recorder, lock_timeout_ms=2000)
    assert timeout is not None and recorder.calls[0][1]["lock"] == "2000ms"


class _Conn:
    def rollback(self) -> None:
        pass

    def close(self) -> None:
        pass


def test_deadline_pool_shrinks_wait_only_inside_deadline() -> None:
    pool = rb.DeadlineQueuePool(_Conn, pool_size=1, max_overflow=0, timeout=30)
    assert pool._timeout == 30
    held = pool.connect()
    try:
        started = time.monotonic()
        with rb.read_deadline(0.1), pytest.raises(PoolTimeoutError):
            pool.connect()
        assert time.monotonic() - started < 5
        assert pool._timeout == 30
    finally:
        held.close()


def test_deadline_pool_recreate_keeps_baseline() -> None:
    pool = rb.DeadlineQueuePool(_Conn, pool_size=1, max_overflow=0, timeout=30)
    with rb.read_deadline(0.5):
        fresh = pool.recreate()
        assert rb.READ_DEADLINE.get() is not None
    assert fresh._timeout == 30


def test_async_deadline_pool() -> None:
    pytest.importorskip("aiosqlite")
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def scenario() -> None:
        engine = create_async_engine(
            "sqlite+aiosqlite://", poolclass=rb.DeadlineAsyncQueuePool, pool_size=1,
            max_overflow=0, pool_timeout=30,
        )
        try:
            async with engine.connect() as first:
                await first.execute(text("SELECT 1"))
                started = time.monotonic()
                with rb.read_deadline(0.2), pytest.raises(PoolTimeoutError):
                    async with engine.connect():
                        pass
                assert time.monotonic() - started < 5
        finally:
            await engine.dispose()

    asyncio.run(scenario())
