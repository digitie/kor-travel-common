# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""동작 멱등 저장소 `ops_action`(설계 §4.9, openapi S6) — SQLAlchemy async, READ COMMITTED 고정.

흐름(앱 동작 처리기):

1. `begin()` — 처리 전에 `in_progress` 행을 먼저 넣는다(lease 60초). 결과:
   - `new`: 처리하라. `ActionBegin.token`(시도 토큰)을 `complete`·`renew`에 넘긴다.
   - `replay`: 같은 actor·키·본문의 저장 결과를 **같은 HTTP 상태**로 돌려주고
     `Idempotency-Replayed: true`를 단다(`REPLAY_HEADERS`).
   - `in_progress`: 409 `IDEMPOTENCY_IN_PROGRESS`. `mismatch`: 409 `IDEMPOTENCY_KEY_MISMATCH`.
   lease를 넘긴 `in_progress`(프로세스가 죽음)는 조회·재시도 때 `unknown`(202)으로 확정된다.
2. `renew()` — 긴 처리의 lease 연장(heartbeat).
3. `complete()` — 결과 저장 + 원장 `action` 이벤트를 **같은 transaction**에서. 시도 토큰이 맞아야
   한다(fencing): `recover`가 새 시도를 연 뒤 늦게 끝난 옛 시도는 덮어쓰지 못한다. lease 만료로
   `unknown`이 된 같은 시도는 실제 결과로 확정할 수 있다. `rejected`는 첫 시도면 행을 지우고
   (입력을 고친 재시도가 같은 키를 쓸 수 있게), recover 시도면 `unknown`으로 되돌린다(감사 보존).
4. `get()` — 다른 actor의 키는 보이지 않는다(None → 404).
5. `reopen_for_recover()` — `unknown`만 새 시도(새 토큰)로 연다. 역할·tier 재확인은 앱 몫이고
   반드시 reopen **전에** 한다.
6. `resolve_unknown()` — `unknown`을 다시 실행하지 않고, 대상(예: Dagster run)을 다시 조회해 알아낸
   실제 결과로 확정한다. 시도 수는 그대로이고 `resolved_by = 'requery'`가 남는다(recover와 구분).

`reason`은 저장 전에 가린다(§10).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from .actions import (
    DEFAULT_ACTION_TIERS,
    RESULTS_STORED,
    is_extension_action,
    request_fingerprint,
)
from .events import LedgerConfig, emit_event
from .redaction import redact_text, redact_value

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

__all__ = [
    "ACTION_VISIBLE_SQL",
    "REPLAY_HEADERS",
    "ActionBegin",
    "ActionRecord",
    "ActionStore",
    "params_need_operator",
]

REPLAY_HEADERS = {"Idempotency-Replayed": "true"}
ACTION_VISIBLE_SQL = (
    "(CAST(:audit_actor AS text) IS NULL OR actor = CAST(:audit_actor AS text))"
)
"""동작 기록을 읽는 앱의 SQL에 AND로 붙이는 조건. ``audit_actor``에 `ActionAccess.audit_actor`를
넘기면 관리자는 모든 기록을, 다른 계정은 자기 기록만 본다."""
_STATUS = {"accepted": {200, 202}, "unchanged": {200}, "blocked": {409}, "unknown": {202}}

_COLUMNS = (
    "actor, action_id::text, action, target_kind, target_id, tier, reason, request_fingerprint, "
    "request_id, state, result, http_status, effect, reason_code, lease_until, created_at, "
    "updated_at, attempt, params, dry_run, recovered_request_id, resolved_by, "
    "resolved_request_id, resolution_actor, resolution_reason, "
    "(lease_until IS NOT NULL AND lease_until < now()) AS lease_expired"
)
_EXPIRED = 25
_EFFECT = (
    "CASE WHEN effect->'actor_name' IS NULL THEN CAST(:effect AS jsonb) ELSE "
    "jsonb_build_object('actor_name', effect->'actor_name') "
    "|| COALESCE(CAST(:effect AS jsonb), CAST('{}' AS jsonb)) END"
)
"""``effect``를 바꿀 때 요청한 계정의 이름(`ActionStore.begin`)은 남긴다."""
OPERATOR_NOT_APPLIED = "OPERATOR_CONFIRMED_NOT_APPLIED"
_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")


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
    attempt: int
    params: dict[str, Any]
    dry_run: bool
    recovered_request_id: str | None
    resolved_by: str | None = None
    """`requery`: 결과를 모르던(`unknown`) 동작을 다시 실행하지 않고 대상 상태를 다시 조회해
    확정했다(`resolve_unknown`). recover(새 시도 재전송)와 감사 모양이 다르다."""
    resolved_request_id: str | None = None
    resolution_actor: str | None = None
    """`operator` 확정을 한 주체(원래 actor와 다를 수 있다)."""
    resolution_reason: str | None = None
    """`operator` 확정 사유(가린 값)."""
    lease_expired: bool = False
    """읽은 때 처리할 시간이 지났는지. ``in_progress``인데 참이면 결과를 모르는 동작이다."""

    @property
    def actor_name(self) -> str | None:
        """요청한 계정의 이름. 주체에 해시를 쓰는 앱만 있다."""
        return (self.effect or {}).get("actor_name")


@dataclass(frozen=True)
class ActionBegin:
    kind: Literal["new", "replay", "in_progress", "mismatch"]
    record: ActionRecord | None
    token: str | None = None


def params_need_operator(record: ActionRecord) -> bool:
    """저장된 `params`에 가림 표식이 있으면 재전송할 수 없다 — 앱은 recover에서
    `blocked`(`RECOVERY_NEEDS_OPERATOR`)로 답한다(가린 값을 그대로 다시 보내지 않는다)."""
    return "[REDACTED" in json.dumps(record.params, ensure_ascii=False)


def _json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _record(row: Any) -> ActionRecord:
    """감사 필드 `at`은 `created_at`(접수 시각), 마지막 상태 변경은 `updated_at`이다."""
    return ActionRecord(*(
        *row[:12], _json(row[12]), *row[13:18], _json(row[18]) or {}, bool(row[19]),
        *row[20:25], bool(row[_EXPIRED]),
    ))


def _storable_action(name: str) -> bool:
    return name in DEFAULT_ACTION_TIERS or is_extension_action(name)


class ActionStore:
    def __init__(
        self,
        engine: AsyncEngine,
        cfg: LedgerConfig,
        *,
        fingerprint_key: bytes,
        lease_seconds: int = 60,
    ) -> None:
        """`fingerprint_key`: 본문 지문 HMAC 키(앱 비밀, 32바이트 이상) — 같은 키·다른 본문을
        정확히 가리면서 비밀이 섞인 원문의 추측 가능한 해시를 남기지 않는다. 키를 바꾸면 저장된
        키의 재시도가 모두 409 mismatch가 되므로 교체는 재생 창(보통 lease·클라이언트 재시도
        시간)이 지난 뒤에 한다."""
        if lease_seconds <= 0:
            raise ValueError("lease_seconds는 양수다.")
        if len(fingerprint_key) < 32:
            raise ValueError("fingerprint_key는 32바이트 이상이어야 한다.")
        self.fingerprint_key = bytes(fingerprint_key)
        self.engine = engine
        self.cfg = cfg
        self.table = cfg.q("ops_action")
        self.lease_seconds = lease_seconds

    @asynccontextmanager
    async def _tx(self) -> AsyncIterator[AsyncConnection]:
        """앱 엔진 격리 수준과 무관하게 READ COMMITTED(동시 같은 키가 40001이 아니라 409가 되게)."""
        async with self.engine.connect() as conn:
            conn = await conn.execution_options(isolation_level="READ COMMITTED")
            async with conn.begin():
                yield conn

    async def begin(
        self,
        *,
        actor: str,
        action_id: str,
        body: Mapping[str, Any],
        tier: int,
        request_id: str | None = None,
        actor_name: str | None = None,
    ) -> ActionBegin:
        """`body`는 `OpsActionRequest` 본문(dict). 지문으로 같은 키·다른 본문을 가린다.

        ``actor_name``은 ``effect``에 미리 적는다. 결과를 적지 못하고 끊긴 동작에도 이름이 남는다.
        """
        from sqlalchemy import text

        target = body.get("target") or {}
        fingerprint = hmac.new(
            self.fingerprint_key, request_fingerprint(body).encode("ascii"), hashlib.sha256
        ).hexdigest()
        reason = body.get("reason")
        params_in = body.get("params") if isinstance(body.get("params"), Mapping) else {}
        token = str(uuid.uuid4())
        params = {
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
            "token": token,
            "params": json.dumps(redact_value(dict(params_in)), ensure_ascii=False, default=str),
            "dry": bool(body.get("dry_run")),
            "effect": json.dumps(
                redact_value({"actor_name": actor_name}), ensure_ascii=False
            ) if actor_name else None,
        }
        insert = text(
            f"INSERT INTO {self.table} (actor, action_id, action, target_kind, target_id, tier, "
            "reason, params, dry_run, request_fingerprint, request_id, state, lease_until, "
            "attempt_token, effect) VALUES (:actor, CAST(:aid AS uuid), :action, :tk, :tid, :tier, "
            ":reason, CAST(:params AS jsonb), :dry, :fp, :rid, 'in_progress', "
            "now() + make_interval(secs => :lease), CAST(:token AS uuid), "
            "CAST(:effect AS jsonb)) "
            "ON CONFLICT (actor, action_id) DO NOTHING RETURNING 1"
        )
        select = text(
            f"SELECT {_COLUMNS} FROM {self.table} "
            "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) FOR UPDATE"
        )
        async with self._tx() as conn:
            for _ in range(3):  # 충돌 행이 그 사이 rejected로 지워지면 같은 연결에서 다시 넣는다
                if (await conn.execute(insert, params)).first() is not None:
                    return ActionBegin("new", None, token)
                row = (await conn.execute(select, params)).first()
                if row is None:
                    continue
                record = _record(row)
                if record.request_fingerprint != fingerprint:
                    return ActionBegin("mismatch", record)
                if record.state == "in_progress":
                    if not row[_EXPIRED]:
                        return ActionBegin("in_progress", record)
                    record = await self._mark_unknown(conn, actor, action_id)
                return ActionBegin("replay", record)
        raise RuntimeError("동작 행이 계속 사라진다(동시 rejected 반복).")

    async def _mark_unknown(
        self, conn: AsyncConnection, actor: str, action_id: str
    ) -> ActionRecord:
        """lease 만료 시도를 unknown(202)으로 확정한다(토큰을 남겨 같은 시도가 확정할 수 있게)."""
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
            key=f"{record.actor}:{record.action_id}",  # 고유성은 (actor, action_id)
            kind=f"action.{record.result}",
            data={
                "action_id": record.action_id,
                "action": record.action,
                "target": {"kind": record.target_kind, "id": record.target_id},
                "target_kind": record.target_kind,
                "result": record.result,
                "actor": record.actor,
                "attempt": record.attempt,
                **({"resolution": record.resolved_by} if record.resolved_by else {}),
                **({"resolution_actor": record.resolution_actor}
                   if record.resolution_actor else {}),
            },
        )

    async def renew(self, *, actor: str, action_id: str, token: str) -> bool:
        """진행 중 시도의 lease를 연장한다(긴 동작의 heartbeat). 토큰이 다르거나 끝났으면 False."""
        from sqlalchemy import text

        async with self._tx() as conn:
            row = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET lease_until = now() + "
                        "make_interval(secs => :lease), updated_at = now() WHERE actor = :actor "
                        "AND action_id = CAST(:aid AS uuid) AND state = 'in_progress' "
                        "AND lease_until >= now() "
                        "AND attempt_token = CAST(:token AS uuid) RETURNING 1"
                    ),
                    {"actor": actor, "aid": action_id, "token": token,
                     "lease": self.lease_seconds},
                )
            ).first()
        return row is not None

    async def complete(
        self,
        *,
        actor: str,
        action_id: str,
        token: str,
        result: str,
        http_status: int,
        effect: Mapping[str, Any] | None = None,
        reason_code: str | None = None,
    ) -> ActionRecord | None:
        """결과 저장 + 원장 `action` 이벤트(한 transaction). 토큰이 맞는 시도만 확정한다."""
        from sqlalchemy import text

        if result != "rejected":
            if result not in RESULTS_STORED:
                raise ValueError(f"알 수 없는 결과: {result!r}")
            if http_status not in _STATUS[result]:
                raise ValueError(f"{result}의 HTTP 상태는 {sorted(_STATUS[result])} 중 하나다.")
            if reason_code is not None and not _CODE.match(reason_code):
                raise ValueError("reason_code는 UPPER_SNAKE 분류 코드다.")
        match = (
            "actor = :actor AND action_id = CAST(:aid AS uuid) "
            "AND attempt_token = CAST(:token AS uuid) "
            "AND (state = 'in_progress' OR result = 'unknown')"
        )
        keys = {"actor": actor, "aid": action_id, "token": token}
        async with self._tx() as conn:
            if result == "rejected":
                deleted = (
                    await conn.execute(
                        text(f"DELETE FROM {self.table} WHERE {match} AND attempt = 1 "
                             "AND state = 'in_progress' AND lease_until >= now() RETURNING 1"),
                        keys,
                    )
                ).first()
                if deleted is None:  # recover 시도의 거절: 앞 시도의 unknown과 감사 기록을 보존
                    row = (
                        await conn.execute(
                            text(
                                f"UPDATE {self.table} SET state = 'done', result = 'unknown', "
                                "http_status = 202, lease_until = NULL, updated_at = now() "
                                f"WHERE {match} RETURNING 1"
                            ),
                            keys,
                        )
                    ).first()
                    if row is None:
                        raise LookupError("이 시도 토큰의 진행 중 동작이 없다.")
                return None
            row = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET state = 'done', result = :result, "
                        f"http_status = :status, effect = {_EFFECT}, "
                        "reason_code = :code, lease_until = NULL, updated_at = now() "
                        f"WHERE {match} RETURNING {_COLUMNS}"
                    ),
                    {
                        **keys,
                        "result": result,
                        "status": http_status,
                        "effect": None if effect is None else json.dumps(
                            redact_value(dict(effect)), ensure_ascii=False, default=str
                        ),
                        "code": reason_code,
                    },
                )
            ).first()
            if row is None:
                raise LookupError("이 시도 토큰의 진행 중 동작이 없다(다른 시도가 열렸거나 끝남).")
            record = _record(row)
            await self._emit(conn, record)
            return record

    async def get(
        self, actor: str, action_id: str, *, allowed_actions: frozenset[str] | None = None,
    ) -> ActionRecord | None:
        """소유자와 허용 동작을 행 잠금 전에 검사한다. 거부하면 만료 처리와 이벤트도 없다.

        None은 기존 소유자 조회, 빈 집합은 전부 거부다. 필터를 주면 표준 동작만 허용한다.
        허용된 행의 만료된 `in_progress`만 같은 트랜잭션에서 `unknown`으로 확정한다.
        """
        from sqlalchemy import text

        params: dict[str, Any] = {"actor": actor, "aid": action_id}
        predicate = ""
        if allowed_actions is not None:
            allowed = frozenset(a for a in allowed_actions if _storable_action(a))
            if not allowed:
                return None
            predicate = " AND action = ANY(CAST(:allowed_actions AS text[]))"
            params["allowed_actions"] = sorted(allowed)

        async with self._tx() as conn:
            row = (
                await conn.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM {self.table} "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid)"
                        f"{predicate} FOR UPDATE"
                    ),
                    params,
                )
            ).first()
            if row is None:
                return None
            if row[9] == "in_progress" and row[_EXPIRED]:
                return await self._mark_unknown(conn, actor, action_id)
            return _record(row)

    async def resolve_unknown(
        self,
        actor: str,
        action_id: str,
        *,
        result: str,
        http_status: int,
        effect: Mapping[str, Any] | None = None,
        reason_code: str | None = None,
        request_id: str | None = None,
    ) -> ActionRecord | None:
        """`unknown`을 재조회 결과로 확정한다(시도·토큰 그대로, `resolved_by = 'requery'`).

        lease가 끝난 `in_progress`는 먼저 `unknown`으로 확정한 뒤 이어서 확정한다. 아직 진행 중
        (lease 안)이거나 이미 확정된 동작, 다른 actor의 키는 None. `result`는 `accepted`·
        `unchanged`·`blocked`만(재조회로도 모르면 그대로 두면 된다). 원장 `action` 이벤트를 같은
        transaction에서 낸다(`data.resolution = "requery"`).
        """
        from sqlalchemy import text

        if result not in ("accepted", "unchanged", "blocked"):
            raise ValueError("재조회 확정 결과는 accepted·unchanged·blocked다.")
        if http_status not in _STATUS[result]:
            raise ValueError(f"{result}의 HTTP 상태는 {sorted(_STATUS[result])} 중 하나다.")
        if reason_code is not None and not _CODE.match(reason_code):
            raise ValueError("reason_code는 UPPER_SNAKE 분류 코드다.")
        keys = {"actor": actor, "aid": action_id}
        async with self._tx() as conn:
            row = (
                await conn.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM {self.table} "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) FOR UPDATE"
                    ),
                    keys,
                )
            ).first()
            if row is None:
                return None
            if row[9] == "in_progress":
                if not row[_EXPIRED]:
                    return None
                await self._mark_unknown(conn, actor, action_id)
            elif row[10] != "unknown":
                return None
            updated = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET result = :result, http_status = :status, "
                        f"effect = {_EFFECT}, reason_code = :code, "
                        "resolved_by = 'requery', resolved_request_id = :rid, updated_at = now() "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) "
                        f"AND state = 'done' AND result = 'unknown' RETURNING {_COLUMNS}"
                    ),
                    {
                        **keys,
                        "result": result,
                        "status": http_status,
                        "effect": None if effect is None else json.dumps(
                            redact_value(dict(effect)), ensure_ascii=False, default=str
                        ),
                        "code": reason_code,
                        "rid": request_id,
                    },
                )
            ).first()
            if updated is None:
                return None
            record = _record(updated)
            await self._emit(conn, record)
            return record

    async def list_for_target(
        self,
        target_kind: str,
        target_id: str,
        *,
        allowed_actions: frozenset[str],
        limit: int = 50,
        before: tuple[str, int] | None = None,
        actor: str | None = None,
    ) -> tuple[list[ActionRecord], tuple[str, int] | None]:
        """대상 하나의 감사 이력(최신 순). `allowed_actions` 밖의 동작은 보이지 않는다.

        ``actor``를 주면 그 계정이 한 것만 보인다. `ActionAccess.audit_actor`를 그대로 넘긴다.

        keyset은 `(created_at ISO, id)`이고 다음 쪽 키를 함께 돌려준다(없으면 None). 읽기 전용이라
        만료된 `in_progress`를 확정하지 않는다(그 상태 그대로 보인다).
        """
        from sqlalchemy import text

        allowed = sorted(a for a in allowed_actions if _storable_action(a))
        if not allowed or limit < 1:
            return [], None
        params: dict[str, Any] = {
            "tk": target_kind, "tid": target_id, "allowed": allowed, "limit": limit + 1,
            "audit_actor": actor,
        }
        keyset = ""
        if before is not None:
            keyset = (" AND (created_at, id) < (CAST(CAST(:b_at AS text) AS timestamptz), "
                      "CAST(:b_id AS bigint))")
            params["b_at"], params["b_id"] = before
        async with self.engine.connect() as conn:
            rows = (
                await conn.execute(
                    text(
                        f"SELECT {_COLUMNS}, id FROM {self.table} WHERE target_kind = :tk "
                        "AND target_id = :tid AND action = ANY(CAST(:allowed AS text[])) "
                        f"AND {ACTION_VISIBLE_SQL}{keyset} "
                        "ORDER BY created_at DESC, id DESC LIMIT :limit"
                    ),
                    params,
                )
            ).all()
        records = [_record(row) for row in rows[:limit]]
        if len(rows) <= limit:
            return records, None
        last = rows[limit - 1]
        return records, (last[15].isoformat(), int(last[-1]))

    async def find_unresolved(
        self, target_kind: str, target_id: str, *, actions: frozenset[str],
    ) -> tuple[str, str] | None:
        """대상에서 `actions` 중 결과 미상인 실제 동작 하나의 (actor, action_id). 없으면 None.

        `unknown` 또는 lease가 끝난 진행 중을 센다(dry-run 제외). 가장 오래된 것을 돌려준다."""
        from sqlalchemy import text

        allowed = sorted(a for a in actions if _storable_action(a))
        if not allowed:
            return None
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    text(
                        f"SELECT actor, action_id::text FROM {self.table} WHERE target_kind = :tk "
                        "AND target_id = :tid AND action = ANY(CAST(:acts AS text[])) "
                        "AND NOT dry_run AND ((state = 'done' AND result = 'unknown') OR "
                        "(state = 'in_progress' AND lease_until < now())) "
                        "ORDER BY created_at, id LIMIT 1"
                    ),
                    {"tk": target_kind, "tid": target_id, "acts": allowed},
                )
            ).first()
        return None if row is None else (str(row[0]), str(row[1]))

    async def resolve_by_operator(
        self,
        actor: str,
        action_id: str,
        *,
        resolver: str,
        resolution: Literal["applied", "not_applied"],
        reason: str,
        targets: Mapping[str, str],
        request_id: str | None = None,
    ) -> tuple[
        Literal["resolved", "not_found", "not_unknown", "in_progress", "dry_run"],
        ActionRecord | None,
    ]:
        """결과 미상(`unknown`)을 운영자가 대상 상태를 확인해 확정한다(parity §3.1).

        `applied` → `accepted`(200, effect 없음), `not_applied` → `blocked`(409,
        `OPERATOR_CONFIRMED_NOT_APPLIED`). 부르는 쪽이 먼저 `ActionAccess.can_audit(actor)`를
        확인한다. `resolved_by = 'operator'`와 해소자·가린 사유를 남기고
        원장 `action` 이벤트를 같은 transaction에서 낸다. 감사 행은 (`actor`, `action_id`)로 찾고
        해소자는 원래 actor가 아니어도 된다 — `targets`(동작 → 대상 kind, 해소자가 가진 권한)에 맞는
        행만 잠그고 바꾼다. 미리보기(dry-run) 행은 확정하지 않는다(`dry_run`).
        """
        from sqlalchemy import text

        if resolution not in ("applied", "not_applied"):
            raise ValueError("resolution은 applied·not_applied다.")
        pairs = sorted((a, k) for a, k in targets.items() if _storable_action(a))
        if not pairs:
            return "not_found", None
        async with self._tx() as conn:
            row = (
                await conn.execute(
                    text(
                        f"SELECT {_COLUMNS} FROM {self.table} "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) "
                        "AND (action, target_kind) IN (SELECT * FROM unnest("
                        "CAST(:acts AS text[]), CAST(:kinds AS text[]))) FOR UPDATE"
                    ),
                    {"actor": actor, "aid": action_id, "acts": [p[0] for p in pairs],
                     "kinds": [p[1] for p in pairs]},
                )
            ).first()
            if row is None:
                return "not_found", None
            record = _record(row)
            if record.dry_run:
                return "dry_run", record
            if row[9] == "in_progress":
                if not row[_EXPIRED]:
                    return "in_progress", record
                record = await self._mark_unknown(conn, record.actor, action_id)
            elif row[10] != "unknown":
                return "not_unknown", record
            applied = resolution == "applied"
            updated = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET result = :result, http_status = :status, "
                        f"effect = {_EFFECT}, reason_code = :code, resolved_by = 'operator', "
                        "resolution_actor = :resolver, resolution_reason = :reason, "
                        "resolved_request_id = :rid, updated_at = now() "
                        "WHERE actor = :actor AND action_id = CAST(:aid AS uuid) "
                        f"AND state = 'done' AND result = 'unknown' RETURNING {_COLUMNS}"
                    ),
                    {
                        "actor": record.actor,
                        "aid": action_id,
                        "result": "accepted" if applied else "blocked",
                        "status": 200 if applied else 409,
                        "code": None if applied else OPERATOR_NOT_APPLIED,
                        "effect": None,
                        "resolver": resolver,
                        "reason": redact_text(reason),
                        "rid": request_id,
                    },
                )
            ).first()
            if updated is None:
                return "not_unknown", record
            record = _record(updated)
            await self._emit(conn, record)
            return "resolved", record

    async def reopen_for_recover(
        self, actor: str, action_id: str, *, request_id: str | None = None
    ) -> str | None:
        """`unknown`을 새 시도(새 토큰·lease)로 연다. 토큰을 돌려주고, 아니면 None.

        재전송에 필요한 원래 요청은 `get()`의 `params`·`dry_run`(가린 값)에 있다. 가림 표식이
        있으면(`params_need_operator`) 재전송하지 말고 `blocked`(`RECOVERY_NEEDS_OPERATOR`)로
        답한다. 첫 시도가 lease 만료 뒤 `rejected`로 끝나면 행은 `unknown`으로 남는다(실행 여부를
        모르므로 보수적으로 — recover 전 역할 재확인이 막는다).
        """
        from sqlalchemy import text

        token = str(uuid.uuid4())
        async with self._tx() as conn:
            row = (
                await conn.execute(
                    text(
                        f"UPDATE {self.table} SET state = 'in_progress', result = NULL, "
                        "http_status = NULL, lease_until = now() + make_interval(secs => :lease), "
                        "attempt = attempt + 1, attempt_token = CAST(:token AS uuid), "
                        f"effect = {_EFFECT}, reason_code = NULL, recovered_request_id = :rid, "
                        "updated_at = now() WHERE actor = :actor "
                        "AND action_id = CAST(:aid AS uuid) AND result = 'unknown' RETURNING 1"
                    ),
                    {"actor": actor, "aid": action_id, "lease": self.lease_seconds,
                     "token": token, "rid": request_id, "effect": None},
                )
            ).first()
        return token if row is not None else None
