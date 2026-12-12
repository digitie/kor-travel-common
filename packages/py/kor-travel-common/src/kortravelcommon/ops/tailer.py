# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""프로세스별 원장 tailer — 구독자가 있을 때만 1초마다 `seq > high_water`를 읽는다.

설계 §5.7 "프로세스 fan-out". 조회 수는 프로세스 수에 비례하고 연결·topic 수와 무관하다.
구독자가 없으면 조회 0회다. LISTEN/NOTIFY·Valkey는 쓰지 않는다(ADR-022 결정 4).

`high_water` 갱신과 dispatch는 await 없이 한 번에 일어난다. 그래서 구독 등록(색인 추가 + H 기록)이
batch dispatch 사이 어느 한쪽에 원자적으로 끼고, 재전송 → 실시간 handoff에 빈틈이 없다(§5.6).
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncEngine

from .events import _ident, read_live_cursor

__all__ = ["LedgerRow", "LedgerTailer"]

logger = logging.getLogger("kortravelcommon.ops.tailer")


@dataclass(frozen=True, slots=True)
class LedgerRow:
    seq: int
    topic: str
    key: str
    kind: str
    data: dict[str, Any]
    data_ref: str | None
    created_at: datetime


def _json(value: Any) -> dict[str, Any]:
    if isinstance(value, str):  # asyncpg는 jsonb를 문자열로 돌려준다(codec 미설정)
        value = json.loads(value)
    return value if isinstance(value, dict) else {}


def rows_from_result(result: Sequence[Any]) -> list[LedgerRow]:
    return [LedgerRow(int(r[0]), r[1], r[2], r[3], _json(r[4]), r[5], r[6]) for r in result]


def select_after_sql(schema: str, *, topic: bool = False) -> str:
    s = _ident(schema, "스키마")
    where = "seq > :after" + (" AND topic = :topic AND seq <= :through" if topic else "")
    return (
        f"SELECT seq, topic, key, kind, data, data_ref, created_at FROM {s}.ops_event "
        f"WHERE {where} ORDER BY seq LIMIT :limit"
    )


class LedgerTailer:
    """원장 tailer. `acquire()`/`release()`가 구독 참조 수를 센다(0이면 멈춤)."""

    def __init__(
        self,
        engine: AsyncEngine,
        schema: str,
        dispatch: Callable[[list[LedgerRow]], None],
        *,
        interval_seconds: float = 1.0,
        batch: int = 500,
        on_gap: Callable[[], None] | None = None,
        gap_check_every: int = 10,
        on_ledger_change: Callable[[str], None] | None = None,
    ) -> None:
        self._engine = engine
        self._schema = _ident(schema, "스키마")
        self._dispatch = dispatch
        self._interval = interval_seconds
        self._batch = batch
        self._refs = 0
        self._task: asyncio.Task[None] | None = None
        self._init_lock = asyncio.Lock()
        self.high_water = 0
        self.polls = 0
        self.errors = 0
        self._stopped = False
        self._on_gap = on_gap
        self._on_ledger_change = on_ledger_change
        self.ledger_id: str | None = None
        self._gap_every = gap_check_every
        self._since_gap_check = 0

    @property
    def active(self) -> bool:
        return self._task is not None and not self._task.done()

    async def acquire(self) -> int:
        """구독 하나를 더한다. 멈춰 있었으면 현재 cursor로 high_water를 다시 잡고 시작한다."""
        if self._stopped:
            raise RuntimeError("tailer가 멈췄다(종료 중).")
        self._refs += 1
        try:
            if not self.active:
                async with self._init_lock:
                    if not self.active and not self._stopped:
                        self.high_water = await self._current_cursor()
                        self._task = asyncio.create_task(self._run(), name="kt-ops-tailer")
        except BaseException:  # 취소 포함 — 참조 수를 새지 않는다
            self._refs -= 1
            raise
        return self.high_water

    def release(self) -> None:
        self._refs = max(0, self._refs - 1)
        if self._refs == 0 and self._task is not None:
            self._task.cancel()
            self._task = None

    async def stop(self) -> None:
        self._stopped = True
        self._refs = 0
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def _current_cursor(self) -> int:
        """시작 때 cursor. 쉬던 사이 원장이 바뀌었으면(이전 ledger_id와 다름) 변경을 알린다."""
        from .events import read_watermark

        async with self._engine.connect() as conn:
            _, ledger_id = await read_watermark(conn, self._schema)
            cursor = int(await read_live_cursor(conn, self._schema))
        changed = self.ledger_id is not None and ledger_id != self.ledger_id
        self.ledger_id = ledger_id
        if changed and self._on_ledger_change is not None:
            self._on_ledger_change(ledger_id)
        return cursor

    async def poll_once(self) -> int:
        """짧은 batch가 나올 때까지 읽어 dispatch한다. 읽은 행 수를 돌려준다."""
        from sqlalchemy import text

        total = 0
        sql = text(select_after_sql(self._schema))
        self._since_gap_check += 1
        if self._since_gap_check >= self._gap_every:
            self._since_gap_check = 0
            async with self._engine.connect() as conn:
                purged, ledger_id = (
                    await conn.execute(
                        text(
                            f"SELECT purged_through, ledger_id::text FROM "
                            f"{self._schema}.ops_event_watermark WHERE id = 1"
                        )
                    )
                ).one()
            async with self._engine.connect() as conn:
                head = int(await read_live_cursor(conn, self._schema))
            # 원장 재생성(ledger_id 변경) 또는 같은 ledger_id로 복원돼 seq가 되감김(head < hw):
            # high_water를 새 원장 기준으로 다시 잡고 모든 연결을 닫게 알린다. 새 값을 먼저 읽은
            # 뒤에 상태를 바꿔, 중간 실패가 변경을 삼키지 않게 한다.
            rewound = head < self.high_water
            if (self.ledger_id is not None and ledger_id != self.ledger_id) or rewound:
                self.ledger_id = ledger_id
                self.high_water = head
                if self._on_ledger_change is not None:
                    self._on_ledger_change(ledger_id)
                return 0
            self.ledger_id = ledger_id
            if self._on_gap is not None and int(purged) > self.high_water:
                # 삭제 경계가 high_water를 넘었다: 그 사이 행은 지워져 보낼 수 없다.
                self.high_water = int(purged)
                self._on_gap()
        while True:
            async with self._engine.connect() as conn:
                result = (
                    await conn.execute(sql, {"after": self.high_water, "limit": self._batch})
                ).all()
            self.polls += 1
            rows = rows_from_result(result)
            if rows:
                # await 없이: high_water 갱신과 dispatch가 구독 등록과 섞이지 않는다.
                self.high_water = rows[-1].seq
                self._dispatch(rows)
                total += len(rows)
            if len(rows) < self._batch:
                return total

    async def _run(self) -> None:
        while True:
            try:
                await self.poll_once()
            except asyncio.CancelledError:
                raise
            except Exception:  # DB 일시 장애: 연결·hb는 유지, high_water는 그대로(§14)
                self.errors += 1
                logger.warning("원장 tail 조회 실패", exc_info=True)
            await asyncio.sleep(self._interval)
