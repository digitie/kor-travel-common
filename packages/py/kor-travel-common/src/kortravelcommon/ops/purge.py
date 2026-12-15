# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 표 보존 삭제(설계 §11) — 짧은 transaction으로 나눠 긴 잠금을 만들지 않는다.

`ops_event`(원장)는 이 함수가 아니라 `events.purge_ledger`(seq 기준)만 쓴다.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Sequence
from datetime import timedelta
from typing import TYPE_CHECKING

from .events import _ident

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["purge_older_than", "run_purge_jobs", "wait_and_purge"]

_PurgeJob = tuple[str, Callable[[], Awaitable[int]]]


async def run_purge_jobs(
    ledger: _PurgeJob, jobs: Sequence[_PurgeJob]
) -> tuple[dict[str, int], list[str]]:
    """원장부터 순서대로 지운다. 표별 실패는 별도로 반환하고 취소는 전파한다."""
    totals: dict[str, int] = {}
    failures: list[str] = []
    ordered = (ledger, *jobs)
    if len({name for name, _ in ordered}) != len(ordered):
        raise ValueError("duplicate purge job")
    for name, run in ordered:
        try:
            totals[name] = await run()
        except Exception:
            failures.append(name)
    return totals, failures


async def wait_and_purge(
    stop: asyncio.Event,
    interval: float,
    cycle: Callable[[], Awaitable[None]],
    on_error: Callable[[Exception], None],
) -> None:
    """첫 주기부터 대기한다. 종료 요청을 받으면 새 정리 작업을 시작하지 않는다."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("invalid purge interval")
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            if not stop.is_set():
                try:
                    await cycle()
                except Exception as exc:
                    on_error(exc)



async def purge_older_than(
    engine: AsyncEngine,
    table: str,
    ts_column: str,
    keep: timedelta,
    *,
    batch: int = 5000,
    budget_seconds: float | None = None,
) -> int:
    """`ts_column < now() - keep`인 행을 `batch`행씩 지운다. 지운 행 수를 돌려준다.

    `table`은 `schema.table`(소문자 식별자). 예산을 넘기면 남은 행은 다음 호출이 지운다.
    """
    from sqlalchemy import text

    schema, sep, name = table.partition(".")
    if not sep:
        raise ValueError("table은 schema.table 형식이어야 합니다.")
    if name == "ops_event":
        raise ValueError("ops_event는 purge_ledger(seq 기준)로만 지운다.")
    qualified = f"{_ident(schema, '스키마')}.{_ident(name, '표')}"
    column = _ident(ts_column, "열")
    if type(batch) is not int or batch <= 0:
        raise ValueError("batch는 양의 정수여야 합니다.")
    sql = text(
        f"DELETE FROM {qualified} WHERE ctid = ANY(ARRAY("
        f"SELECT ctid FROM {qualified} WHERE {column} < now() - make_interval(secs => :k) "
        "LIMIT :b))"
    )
    keep_secs = keep.total_seconds()
    deadline = None if budget_seconds is None else time.monotonic() + budget_seconds
    if name == "ops_action":
        # 감사 보호 trigger는 끝나지 않은 시도를 지우지 못하게 한다. 보존 기간을 넘기고 lease도
        # 끝난 채 남은 시도(처리 프로세스가 죽은 뒤 아무도 조회하지 않음)는 먼저 unknown으로
        # 확정하고, 지우기는 완료(done) 행만 고른다 — 한 행 때문에 purge 전체가 실패하지 않는다.
        # 아직 lease 안인 오래된 시도는 그대로 둔다(다음 purge가 본다). 원장 이벤트는 내지 않는다.
        finalize = text(
            f"UPDATE {qualified} SET state = 'done', result = 'unknown', "
            "http_status = 202, lease_until = NULL, updated_at = now() "
            f"WHERE ctid = ANY(ARRAY(SELECT ctid FROM {qualified} "
            "WHERE state = 'in_progress' AND lease_until < now() "
            f"AND {column} < now() - make_interval(secs => :k) LIMIT :b))"
        )
        while deadline is None or time.monotonic() < deadline:  # 확정·삭제가 한 예산을 나눈다
            async with engine.begin() as conn:  # 짧은 transaction으로 나눠 확정한다
                n = (await conn.execute(finalize, {"k": keep_secs, "b": batch})).rowcount
            if n < batch:
                break
        sql = text(
            f"DELETE FROM {qualified} WHERE ctid = ANY(ARRAY("
            f"SELECT ctid FROM {qualified} WHERE state = 'done' "
            f"AND {column} < now() - make_interval(secs => :k) LIMIT :b))"
        )
    total = 0
    while deadline is None or time.monotonic() < deadline:
        async with engine.begin() as conn:
            n = (await conn.execute(sql, {"k": keep_secs, "b": batch})).rowcount
        total += n
        if n < batch:
            break
    return total
