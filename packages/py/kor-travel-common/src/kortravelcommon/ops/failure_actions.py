# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@a75deb2f54dbd572d038ccbd294d5e5b07658db8 src/kortravelgeo/api/ops_rest.py
# Modified: 2026-12-14 — 실패 서명 잠금과 확인·음소거 동작을 공용 원장 상태 제약에 맞게 변경.
"""공용 실패 원장의 확인·음소거. 전송 대기열과 발송기는 변경하지 않는다."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from .action_handler import ActionAccess, ActionDecision
from .events import LedgerConfig
from .failure_store import _emit_signature
from .models import OpsActionRequest, OpsAllowedAction
from .redaction import redact_text

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine

FAILURE_TARGETS = dict.fromkeys(
    ("failure.ack", "failure.mute", "failure.unmute"), "failure_signature"
)


def validate_failure_action(req: OpsActionRequest) -> str | None:
    if req.target.kind != "failure_signature" or req.action not in FAILURE_TARGETS:
        return "UNKNOWN_ACTION"
    if req.action == "failure.ack":
        memo = req.params.get("memo", "")
        if req.params.keys() <= {"memo"} and isinstance(memo, str) and len(memo) <= 500:
            return None
    elif req.action == "failure.mute":
        hours = req.params.get("hours", 24)
        if req.params.keys() <= {"hours"} and type(hours) is int and 1 <= hours <= 168:
            return None
    elif not req.params:
        return None
    return "BAD_PARAMS"


def validate_failure_alias(
    req: OpsActionRequest, *, expected_kind: Literal["signature", "failure"]
) -> str | None:
    """기존 별칭은 검증 사본에만 적용하고 감사·멱등성 판단에 쓰는 원문은 보존한다."""
    if expected_kind not in ("signature", "failure") or req.target.kind != expected_kind:
        return "UNKNOWN_ACTION"
    if req.action not in FAILURE_TARGETS:
        return "UNKNOWN_ACTION"
    params = req.params.copy()
    if req.action == "failure.ack" and params.get("memo") is None:
        params.pop("memo", None)
    target = req.target.model_copy(update={"kind": "failure_signature"})
    return validate_failure_action(req.model_copy(update={"target": target, "params": params}))


def _disabled(action: str, state: str) -> str | None:
    if state == "resolved":
        return "ALREADY_RESOLVED"
    if state == "acked":
        return "ALREADY_ACKED"
    if action == "failure.unmute" and state != "muted":
        return "NOT_MUTED"
    return None


def failure_allowed_actions(caller: ActionAccess, state: str) -> list[OpsAllowedAction]:
    return [
        item for name in FAILURE_TARGETS for item in caller.allowed(name, _disabled(name, state))
    ]


async def execute_failure_action(
    engine: AsyncEngine, cfg: LedgerConfig, caller: ActionAccess, req: OpsActionRequest,
) -> ActionDecision:
    """같은 서명의 동시 변경을 직렬화하고 원장 이벤트까지 한 트랜잭션으로 쓴다."""
    from sqlalchemy import text

    if not caller.permits(req.action):
        return ActionDecision("rejected", "FORBIDDEN", rejected_status=403)
    if error := validate_failure_action(req):
        return ActionDecision("rejected", error)
    table = cfg.q("ops_failure_signature")
    signature = req.target.id
    async with engine.begin() as conn:
        state = await conn.scalar(
            text(f"SELECT CASE WHEN mute_until <= now() THEN 'open' ELSE state END "
                 f"FROM {table} WHERE signature = :signature FOR UPDATE"),
            {"signature": signature},
        )
        if state is None:
            return ActionDecision("rejected", "SIGNATURE_NOT_FOUND", rejected_status=404)
        if reason := _disabled(req.action, state):
            if reason == "NOT_MUTED" or (state == "acked" and req.action == "failure.ack"):
                return ActionDecision("unchanged")
            return ActionDecision("blocked", reason)
        if req.action == "failure.ack":
            memo = req.params.get("memo", "").strip()
            await conn.execute(
                text(f"UPDATE {table} SET state = 'acked', mute_until = NULL, "
                     "ack_by = :actor, ack_at = now(), ack_memo = :memo "
                     "WHERE signature = :signature"),
                {"actor": caller.actor, "memo": redact_text(memo)[:500] if memo else None,
                 "signature": signature},
            )
        elif req.action == "failure.mute":
            await conn.execute(
                text(f"UPDATE {table} SET state = 'muted', "
                     "mute_until = now() + make_interval(hours => :hours) "
                     "WHERE signature = :signature"),
                {"hours": req.params.get("hours", 24), "signature": signature},
            )
        else:
            await conn.execute(
                text(f"UPDATE {table} SET state = 'open', mute_until = NULL "
                     "WHERE signature = :signature"),
                {"signature": signature},
            )
        await _emit_signature(conn, cfg, signature)
    return ActionDecision("accepted")
