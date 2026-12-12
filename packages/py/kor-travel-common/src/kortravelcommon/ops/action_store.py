# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""동작 멱등 저장소 `ops_action`(설계 §4.9, openapi S6) — SQLAlchemy async.

흐름(앱 동작 처리기):

1. `begin()` — 처리 전에 `in_progress` 행을 먼저 넣는다(lease 60초). 결과:
   - `new`: 처리하라.
   - `replay`: 같은 actor·키·본문의 저장된 결과를 **같은 HTTP 상태**로 돌려주고
     `Idempotency-Replayed: true`를 단다(`REPLAY_HEADERS`).
   - `in_progress`: 409 `IDEMPOTENCY_IN_PROGRESS`.
   - `mismatch`: 같은 키·다른 본문 → 409 `IDEMPOTENCY_KEY_MISMATCH`.
   lease를 넘긴 `in_progress`(프로세스가 죽음)는 이때 `unknown`(202)으로 확정된다 — 영구 409 방지.
2. `complete()` — 결과를 저장하고 원장 `action` 이벤트를 **같은 transaction**에서 낸다.
   `rejected`는 저장하지 않는다(행을 지워 입력을 고친 재시도가 같은 키를 쓸 수 있게).
3. `get()` — 다른 actor의 키는 보이지 않는다(None → 404).
4. `reopen_for_recover()` — `unknown`만 다시 `in_progress`로(원자적). 역할·tier 재확인은 앱 몫.

`reason`은 저장 전에 가린다(§10).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from .actions import RESULTS_STORED, request_fingerprint
from .events import LedgerConfig, emit_event
from .redaction import redact_text

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

__all__ = ["REPLAY_HEADERS", "ActionBegin", "ActionRecord", "ActionStore"]

REPLAY_HEADERS = {"Idempotency-Replayed": "true"}

_COLUMNS = (
    "actor, action_id::text, action, target_kind, target_id, tier, reason, request_fingerprint, "
    "request_id, state, result, http_status, effect, reason_code, lease_until, created_at, "
    "updated_at, (lease_until IS NOT NULL AND lease_until < now()) AS lease_expired"
)


@dataclass(frozen=True)
class ActionRecord:
    actor: str
    action_id: str
    action: str
    target_kind: str
    target_id: str
    tier: int
    reason: str | None
    request_fingerprint: str
    request_id: str | None
    state: str
    result: str | None
    http_status: int | None
    effect: dict[str, Any] | None
    reason_code: str | None
    lease_until: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ActionBegin:
    kind: Literal["new", "replay", "in_progress", "mismatch"]
    record: ActionRecord | None


def _record(row: Any) -> ActionRecord:
    effect = row[12]
    if isinstance(effect, str):
        effect = json.loads(effect)
    return ActionRecord(*row[:12], effect, *row[13:17])


class ActionStore:
    def __init__(self, engine: AsyncEngine, cfg: LedgerConfig, *, lease_seconds: int = 60) -> None:
        if lease_seconds <= 0:
            raise ValueError("lease_seconds는 양수다.")
        self.engine = engine
        self.cfg = cfg
        self.table = cfg.q("ops_action")
        self.lease_seconds = lease_seconds

    async def begin(
        self,
        *,
        actor: str,
        action_id: str,
        body: Mapping[str, Any],
        tier: int,
        request_id: str | None = None,
    ) -> ActionBegin:
        """`body`는 `ActionRequest` 본문(dict). 지문으로 같은 키·다른 본문을 가린다."""
        from sqlalchemy import text

        target = body.get("target") or {}
        fingerprint = request_fingerprint(body)
        reason = body.get("reason")
        async with self.engine.begin() as conn:
            inserted = (
                await conn.execute(
                    text(
                        f"INSERT INTO {self.table} (actor, action_id, action, target_kind, "
                        "target_id, tier, reason, request_fingerprint, request_id, state, "
                        "lease_until) VALUES (:actor, CAST(:aid AS uuid), :action, :tk, :tid, "
                        ":tier, :reason, :fp, :rid, 'in_progress', "
                        "now() + make_interval(secs => :lease)) "
                        "ON CONFLICT (actor, action_id) DO NOTHING RETURNING 1"
                    ),
                    {
                        "actor": actor,
                        "aid": action_id,
                        "action": str(body.get("action")),
                        "tk": str(target.get("kind")),
                        "tid": str(target.get("id")),
                        "tier": tier,
                        "reason": redact_text(reason) if isinstance(reason, str) else None,
                        "fp": fingerprint,
                        "rid": request_id,
                        "lease": self.lease_seconds,
                    },
                )
            ).first()
            if inserted is not None:
                return ActionBegin("new", None)
            row = (
                await conn.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM {self.table} "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) FOR UPDATE"
                    ),
                    {"actor": actor, "aid": action_id},
                )
            ).first()
            if row is None:  # 방금 rejected로 지워졌다 — 새로 시작하게 한 번 더 부르면 된다
                return await self.begin(
                    actor=actor, action_id=action_id, body=body, tier=tier, request_id=request_id
                )
            record = _record(row)
            if record.request_fingerprint != fingerprint:
                return ActionBegin("mismatch", record)
            if record.state == "in_progress":
                if not row[17]:
                    return ActionBegin("in_progress", record)
                record = await self._mark_unknown(conn, actor, action_id)
            return ActionBegin("replay", record)

    async def _mark_unknown(
        self, conn: AsyncConnection, actor: str, action_id: str
    ) -> ActionRecord:
        from sqlalchemy import text

        row = (
            await conn.execute(
                text(
                    f"UPDATE {self.table} SET state = 'done', result = 'unknown', "
                    "http_status = 202, lease_until = NULL, updated_at = now() "
                    "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) "
                    f"RETURNING {_COLUMNS}"
                ),
                {"actor": actor, "aid": action_id},
            )
        ).one()
        record = _record(row)
        await self._emit(conn, record)
        return record

    async def _emit(self, conn: AsyncConnection, record: ActionRecord) -> None:
        await emit_event(
            conn,
            self.cfg.schema,
            topic="action",
            key=record.action_id,
            kind=f"action.{record.result}",
            data={
                "action_id": record.action_id,
                "action": record.action,
                "target": {"kind": record.target_kind, "id": record.target_id},
                "target_kind": record.target_kind,
                "result": record.result,
                "actor": record.actor,
            },
        )

    async def complete(
        self,
        *,
        actor: str,
        action_id: str,
        result: str,
        http_status: int,
        effect: Mapping[str, Any] | None = None,
        reason_code: str | None = None,
    ) -> ActionRecord | None:
        """결과 저장 + 원장 `action` 이벤트(한 transaction). `rejected`는 행을 지우고 None."""
        from sqlalchemy import text

        async with self.engine.begin() as conn:
            if result == "rejected":
                await conn.execute(
                    text(
                        f"DELETE FROM {self.table} WHERE actor = :actor "
                        "AND action_id = CAST(:aid AS uuid) AND state = 'in_progress'"
                    ),
                    {"actor": actor, "aid": action_id},
                )
                return None
            if result not in RESULTS_STORED:
                raise ValueError(f"알 수 없는 결과: {result!r}")
            row = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET state = 'done', result = :result, "
                        "http_status = :status, effect = CAST(:effect AS jsonb), "
                        "reason_code = :code, lease_until = NULL, updated_at = now() "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) "
                        "AND state = 'in_progress' "
                        f"RETURNING {_COLUMNS}"
                    ),
                    {
                        "result": result,
                        "status": http_status,
                        "effect": None if effect is None else json.dumps(dict(effect)),
                        "code": reason_code,
                        "actor": actor,
                        "aid": action_id,
                    },
                )
            ).first()
            if row is None:
                raise LookupError("in_progress 동작이 없다(이미 끝났거나 lease 만료로 unknown).")
            record = _record(row)
            await self._emit(conn, record)
            return record

    async def get(self, actor: str, action_id: str) -> ActionRecord | None:
        """같은 actor의 동작만. lease를 넘긴 `in_progress`는 `unknown`으로 확정해 돌려준다."""
        from sqlalchemy import text

        async with self.engine.begin() as conn:
            row = (
                await conn.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM {self.table} "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) FOR UPDATE"
                    ),
                    {"actor": actor, "aid": action_id},
                )
            ).first()
            if row is None:
                return None
            if row[9] == "in_progress" and row[17]:
                return await self._mark_unknown(conn, actor, action_id)
            return _record(row)

    async def reopen_for_recover(self, actor: str, action_id: str) -> bool:
        """`unknown`을 `in_progress`(새 lease)로 되돌린다. 성공하면 True — 앱이 다시 처리한다."""
        from sqlalchemy import text

        async with self.engine.begin() as conn:
            row = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET state = 'in_progress', result = NULL, "
                        "http_status = NULL, lease_until = now() + make_interval(secs => :lease), "
                        "updated_at = now() WHERE actor = :actor "
                        "AND action_id = CAST(:aid AS uuid) AND result = 'unknown' RETURNING 1"
                    ),
                    {"actor": actor, "aid": action_id, "lease": self.lease_seconds},
                )
            ).first()
        return row is not None
