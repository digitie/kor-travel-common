# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@a75deb2f54dbd572d038ccbd294d5e5b07658db8 src/kortravelgeo/api/ops_rest.py
# Modified: 2026-12-14 — 역할·확인·멱등 처리와 결과 조회를 공용 라우터로 분리.
# Modified: 2026-12-17 — 확장 동작 tier, dry-run 지원 판정, 대상별 감사 이력,
#   운영자 확정(parity §3.1).
"""운영 동작의 권한·확인·멱등 처리. 앱은 인증된 주체와 대상별 실행기를 제공한다."""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus
from types import MappingProxyType
from typing import Any, Literal, cast

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .action_params import validate_action_params
from .action_store import REPLAY_HEADERS, ActionRecord, ActionStore, params_need_operator
from .actions import (
    DEFAULT_ACTION_TIERS,
    DRY_RUN_ACTIONS,
    IDEMPOTENCY_IN_PROGRESS,
    IDEMPOTENCY_KEY_MISMATCH,
    MIN_REASON_CHARS,
    action_problem,
    action_tiers,
    check_confirmation,
    force_terminate_phrase,
    parse_idempotency_key,
    result_http_status,
)
from .context import action_id_var
from .cursor import CursorCodec, CursorTampered, query_fingerprint
from .models import (
    OpsActionHistory,
    OpsActionOutcome,
    OpsActionParam,
    OpsActionRecord,
    OpsActionRequest,
    OpsActionResolution,
    OpsActionTarget,
    OpsAllowedAction,
    OpsEnvelope,
    OpsProblem,
)
from .request_id import current_request_id

_STANDARD_TIERS: Mapping[str, int] = MappingProxyType(dict(DEFAULT_ACTION_TIERS))

# job.launch는 대상이 job이라 스케줄을 잠그지 않는다(스케줄 행의 run-now도 job 대상 감사 행이다).
_SCHEDULE_WRITES = frozenset({
    "schedule.start", "schedule.stop", "schedule.reset", "schedule.set_cron", "schedule.clear_cron",
})


def UNRESOLVED_SAME_SCHEDULE(req: OpsActionRequest) -> frozenset[str] | None:  # noqa: N802
    """스케줄 대상의 쓰기는 같은 스케줄의 결과 미상 쓰기와 충돌한다(Map claim 규칙).

    그 밖의 대상은 잠그지 않는다."""
    return _SCHEDULE_WRITES if req.target.kind == "schedule" else None


@dataclass(frozen=True)
class ActionAccess:
    actor: str
    """동작 기록의 주체. 앱이 이름 대신 해시를 쓰기도 한다."""
    scopes: frozenset[str]
    actions: frozenset[str]
    # 동작 → tier. 확장 동작을 쓰는 앱은 `action_tiers(extra)`로 만든 표를 넘긴다.
    # Python 3.11 dataclass는 해시 불가 기본값을 막으므로 factory로 같은 읽기 전용 표를 준다.
    tiers: Mapping[str, int] = field(
        default_factory=lambda: _STANDARD_TIERS, compare=False, hash=False,
    )
    actor_name: str | None = field(default=None, compare=False)
    """화면에 보일 계정 이름. ``actor``가 해시인 앱은 이 값을 준다. 요청을 받을 때 저장한다."""
    all_actors: bool = field(default=True, compare=False)
    """다른 계정의 동작 기록까지 보는지. 앱은 관리자가 아니면 거짓으로 준다."""

    @property
    def audit_actor(self) -> str | None:
        """동작 기록을 이 계정으로 좁힌다. ``None``이면 좁히지 않는다(`ACTION_VISIBLE_SQL`)."""
        return None if self.all_actors else self.actor

    def can_audit(self, actor: str) -> bool:
        """이 계정이 한 동작의 기록을 보고 결과를 확정할 수 있는지."""
        return self.all_actors or actor == self.actor

    def permits(self, action: str) -> bool:
        return bool(self.actor.strip()) and "ops:read" in self.scopes and action in self.actions

    def visible(self, names: Iterable[str]) -> list[str]:
        """등록 순서를 유지하며 현재 주체가 실행할 수 있는 동작만 표시한다."""
        return [name for name in names if self.permits(name)]

    def can_read(self, record: ActionRecord) -> bool:
        """결과를 관찰하거나 복구하기 전에 소유자와 현재 권한을 모두 확인한다."""
        return self.actor == record.actor and self.permits(record.action)

    def allowed(self, action: str, disabled: str | None = None) -> list[OpsAllowedAction]:
        if not self.permits(action):
            return []
        if action not in self.tiers:
            raise ValueError(
                f"{action}의 tier가 없다 — 확장 동작은 "
                "ActionAccess(tiers=action_tiers(extra))로 넘긴다."
            )
        return [OpsAllowedAction(
            action=action, tier=cast(Any, self.tiers[action]), disabled_reason=disabled
        )]


@dataclass(frozen=True)
class ActionDecision:
    result: Literal["accepted", "unchanged", "blocked", "unknown", "rejected"]
    code: str | None = None
    effect: dict[str, Any] | None = None
    asynchronous: bool = False
    rejected_status: int = 422


@dataclass(frozen=True)
class _Response:
    started: float
    key: str | None
    rid: str

    def error(self, status: int, code: str, *, replay: bool = False) -> JSONResponse:
        return JSONResponse(
            action_problem(
                status=status, title=HTTPStatus(status).phrase, code=code,
                request_id=self.rid, action_id=self.key,
                result="blocked" if status == 409 else "rejected",
            ),
            status_code=status, media_type="application/problem+json",
            headers={"Cache-Control": "no-store", **(REPLAY_HEADERS if replay else {})},
        )

    def outcome(
        self, record: ActionRecord, *, replay: bool = False, lookup: bool = False,
    ) -> JSONResponse:
        if record.state != "done":
            return self.error(409, IDEMPOTENCY_IN_PROGRESS)
        if record.result == "blocked" and not lookup:
            return self.error(409, record.reason_code or "ACTION_BLOCKED", replay=replay)
        data = OpsActionOutcome(
            action_id=record.action_id, action=record.action,
            target=OpsActionTarget(kind=record.target_kind, id=record.target_id),
            result=cast(Any, record.result), effect=shown_effect(record),
            reason_code=record.reason_code,
        )
        return JSONResponse(
            {"data": data.model_dump(mode="json"), "meta": {
                "request_id": self.rid,
                "duration_ms": int((time.monotonic() - self.started) * 1000),
            }},
            status_code=200 if lookup else (record.http_status or 200),
            headers={"Cache-Control": "no-store", **(REPLAY_HEADERS if replay else {})},
        )


def shown_effect(record: ActionRecord) -> dict[str, Any] | None:
    """응답에 실을 `effect`. 이름만 있으면 결과가 없는 것과 같다."""
    return record.effect if set(record.effect or ()) - {"actor_name"} else None


def action_record_model(record: ActionRecord) -> OpsActionRecord:
    """`GET /actions`에 싣는 한 줄. 목록을 직접 만드는 앱도 이것을 쓴다."""
    # 처리할 시간이 지났으면 다음 조회가 "결과를 모름"으로 확정한다. 목록은 쓰지 않고 그렇게 보인다.
    lost = record.state == "in_progress" and record.lease_expired
    return OpsActionRecord(
        action_id=record.action_id, action=record.action,
        target=OpsActionTarget(kind=record.target_kind, id=record.target_id),
        actor=record.actor, actor_name=record.actor_name, tier=cast(Any, record.tier),
        dry_run=record.dry_run, state="done" if lost else cast(Any, record.state),
        result="unknown" if lost else cast(Any, record.result),
        reason_code=record.reason_code, reason=record.reason, effect=shown_effect(record),
        attempt=record.attempt, request_id=record.request_id, created_at=record.created_at,
        updated_at=record.updated_at, resolved_by=cast(Any, record.resolved_by),
        resolution_actor=record.resolution_actor, resolution_reason=record.resolution_reason,
    )


def build_action_router(
    store: ActionStore,
    *,
    authenticate: Callable[..., Awaitable[ActionAccess]],
    targets: Mapping[str, str],
    execute: Callable[[ActionAccess, OpsActionRequest], Awaitable[ActionDecision]],
    validate: Callable[[OpsActionRequest], str | None],
    observe: Callable[[ActionRecord], Awaitable[ActionDecision | None]] | None = None,
    retryable: frozenset[str] = frozenset(),
    extra_tiers: Mapping[str, int] | None = None,
    dry_run_actions: frozenset[str] = DRY_RUN_ACTIONS,
    history_cursor: CursorCodec | None = None,
    param_specs: Callable[
        [ActionAccess, OpsActionRequest],
        Sequence[OpsActionParam] | None | Awaitable[Sequence[OpsActionParam] | None],
    ] | None = None,
    denied_status: Literal[403, 404] = 403,
    unresolved_conflicts: Callable[[OpsActionRequest], frozenset[str] | None] | None = None,
) -> APIRouter:
    """표준 tier(+ 앱 확장 `x.<app>.<name>`)를 쓰는 동작만 등록한다.

    조회·재전송도 현재 권한을 다시 확인한다.

    - `extra_tiers`: 앱 확장 동작의 tier. `ActionAccess.tiers`도 같은 표
      (`action_tiers(extra)`)여야 한다.
    - `dry_run_actions`: dry-run을 지원하는 동작(그 밖의 `dry_run=true`는 `DRY_RUN_UNSUPPORTED`).
    - `history_cursor`: 주면 `GET /actions?target_kind=&target_id=`(대상별 감사 이력)를 등록한다.
    - `POST /actions/{id}/resolve`: 결과 미상을 운영자가 확인해 확정한다(그 동작 권한 필요).
      기록을 볼 수 있는 계정의 동작만 확정한다(`ActionAccess.can_audit`).
    - `param_specs`: 요청 하나에 대해 서버가 그 대상에 내려 준 매개변수 명세를 돌려준다. 주면
      router가 `validate_action_params`로 params를 검사한 뒤 `validate`를 부른다(명세가 None이면
      params가 비어야 한다). 명세를 내려 주는 앱은 반드시 준다 — UI 검사는 방어선이 아니다.
    - `denied_status`: 권한 없음을 404로 숨기는 앱(PinVi)은 404(`NOT_FOUND`).
    - `unresolved_conflicts`: 요청 하나와 충돌하는 동작 이름 집합(None이면 잠그지 않음,
      기본 없음 — opt-in). 같은 대상에 그 동작들 중 결과 미상(`unknown`·lease 만료 진행 중) 실제
      동작이 있으면 새 실제 동작을 409 `TARGET_UNRESOLVED`로 막고 problem의
      `blocking_action_id`·`blocking_actor`로 그 행을 알려 준다(운영자 확정이 먼저). 호출자가
      볼 수 없는 기록이면 두 값을 빼고, 관리자가 확정해야 한다. 호출자가
      실행할 수 없는 동작은 세지 않는다(확정할 수 없는 행에 막히지 않게). 비상 동작
      (`run.cancel`·`run.force_terminate`)에는 None을 돌려준다.
      `UNRESOLVED_SAME_SCHEDULE`이 Map 스케줄 탭의 claim과 같은 규칙이다.
    """
    router = APIRouter()
    tiers = action_tiers(extra_tiers)
    denied_code = "FORBIDDEN" if denied_status == 403 else "NOT_FOUND"
    if not targets.keys() <= tiers.keys():
        raise ValueError("tier가 없는 동작입니다.")
    if not dry_run_actions <= tiers.keys():
        raise ValueError("dry-run 지원 동작이 tier 표에 없습니다.")
    responses = {s: {"model": OpsProblem} for s in (403, 404, 409, 422)}

    async def read_action(
        caller: ActionAccess, key: str, allowed: frozenset[str],
    ) -> ActionRecord | None:
        record = await store.get(caller.actor, key, allowed_actions=allowed)
        if (record is None or record.action_id != key or record.action not in allowed
                or targets.get(record.action) != record.target_kind or not caller.can_read(record)):
            return None
        return record

    async def lookup(action_id: str, caller: ActionAccess, recover: bool) -> JSONResponse:
        reply = _Response(time.monotonic(), None, current_request_id() or "-")
        allowed = frozenset(caller.visible(targets))
        if not allowed:
            return reply.error(denied_status, denied_code)
        try:
            key = parse_idempotency_key(action_id)
        except ValueError:
            return reply.error(404, "NOT_FOUND")
        reply = _Response(reply.started, key, reply.rid)
        record = await read_action(caller, key, allowed)
        if record is None:
            return reply.error(404, "NOT_FOUND")
        if record.result != "unknown":
            return reply.outcome(record, lookup=not recover, replay=recover)
        if record.tier != tiers[record.action]:
            return reply.error(409, "RECOVERY_NEEDS_OPERATOR")
        if observe is not None:
            try:
                async with asyncio.timeout(5):
                    observed = await observe(record)
            except Exception:
                # 조회가 실패하면 기존 결과를 유지한다. 확인되지 않은 요청은 재전송하지 않는다.
                observed = ActionDecision("unknown")
            if observed is not None:
                if observed.result in {"accepted", "unchanged"}:
                    # 자기 요청만 다시 확인하므로 지금 이름이 그때 이름이다. 이름 없이 저장된 옛
                    # 기록에도 남는다.
                    named = observed.effect and caller.actor_name
                    resolved = await store.resolve_unknown(
                        caller.actor, key, result=observed.result,
                        http_status=result_http_status(
                            observed.result, asynchronous=observed.asynchronous,
                        ),
                        effect={**observed.effect, "actor_name": caller.actor_name}
                        if named else observed.effect,
                        request_id=current_request_id(),
                    )
                    latest = resolved or await read_action(caller, key, frozenset({record.action}))
                    if latest is None:
                        return reply.error(404, "NOT_FOUND")
                    return reply.outcome(latest, lookup=not recover)
                if recover:
                    return reply.error(409, "RECOVERY_NEEDS_OPERATOR")
        if not recover:
            return reply.outcome(record, lookup=True)
        # 재전송은 앱이 명시한 저위험 멱등 동작만 허용한다. 사유·확인 문구를 재사용하지 않는다.
        if (observe is None or record.action not in retryable or record.tier > 1
                or record.dry_run or params_need_operator(record)):
            return reply.error(409, "RECOVERY_NEEDS_OPERATOR")
        retry = OpsActionRequest(
            action=record.action, target=OpsActionTarget(
                kind=record.target_kind, id=record.target_id,
            ), params=record.params,
        )
        spec_error: str | None = None
        if param_specs is not None:
            spec = param_specs(caller, retry)
            if inspect.isawaitable(spec):
                spec = await spec
            spec_error = validate_action_params(cast(Any, spec), retry.params)
        if (spec_error or validate(retry)
                or check_confirmation(record.tier, reason=None, confirm_text=None)):
            return reply.error(409, "RECOVERY_NEEDS_OPERATOR")
        token = await store.reopen_for_recover(caller.actor, key, request_id=current_request_id())
        if token is None:
            return reply.error(409, IDEMPOTENCY_IN_PROGRESS)
        return await finalize(reply, key, token, caller, retry, recovering=True)

    @router.get("/actions/{action_id}", response_model=OpsEnvelope[OpsActionOutcome],
                responses=responses)
    async def status(
        action_id: str, caller: ActionAccess = Depends(authenticate),  # noqa: B008
    ) -> JSONResponse:
        return await lookup(action_id, caller, False)

    @router.post("/actions/{action_id}/recover", response_model=OpsEnvelope[OpsActionOutcome],
                 responses={**responses, 202: {"model": OpsEnvelope[OpsActionOutcome]}})
    async def recover(
        action_id: str, caller: ActionAccess = Depends(authenticate),  # noqa: B008
    ) -> JSONResponse:
        return await lookup(action_id, caller, True)

    @router.post("/actions/{action_id}/resolve", response_model=OpsEnvelope[OpsActionOutcome],
                 responses=responses)
    async def resolve(
        action_id: str, request: Request,
        caller: ActionAccess = Depends(authenticate),  # noqa: B008
    ) -> JSONResponse:
        reply = _Response(time.monotonic(), None, current_request_id() or "-")
        allowed = frozenset(caller.visible(targets))
        if not allowed:
            return reply.error(denied_status, denied_code)
        try:
            key = parse_idempotency_key(action_id)
        except ValueError:
            return reply.error(404, "NOT_FOUND")
        reply = _Response(reply.started, key, reply.rid)
        try:
            body = OpsActionResolution.model_validate_json(await request.body(), strict=True)
        except ValueError:
            return reply.error(422, "BAD_REQUEST")
        if len(body.reason.strip()) < MIN_REASON_CHARS:
            return reply.error(422, "REASON_REQUIRED")
        owner = body.actor or caller.actor
        if not caller.can_audit(owner):
            return reply.error(404, "NOT_FOUND")
        state, record = await store.resolve_by_operator(
            owner, key, resolver=caller.actor, resolution=body.resolution,
            reason=body.reason.strip(),
            targets={name: targets[name] for name in allowed},
            request_id=current_request_id(),
        )
        if record is None or state == "not_found":
            return reply.error(404, "NOT_FOUND")
        if state == "dry_run":
            return reply.error(409, "ACTION_NOT_RESOLVABLE")
        if state == "in_progress":
            return reply.error(409, IDEMPOTENCY_IN_PROGRESS)
        if state == "not_unknown":
            return reply.error(409, "ACTION_NOT_UNKNOWN")
        return reply.outcome(record, lookup=True)

    if history_cursor is not None:
        codec = history_cursor

        @router.get("/actions", response_model=OpsEnvelope[OpsActionHistory],
                    responses={s: {"model": OpsProblem} for s in (403, 422)})
        async def history(
            request: Request, caller: ActionAccess = Depends(authenticate),  # noqa: B008
        ) -> JSONResponse:
            reply = _Response(time.monotonic(), None, current_request_id() or "-")
            query = request.query_params
            target_kind = query.get("target_kind") or ""
            target_id = query.get("target_id") or ""
            cursor = query.get("cursor")
            try:
                page_size = int(query.get("page_size", "50"))
            except ValueError:
                page_size = 0
            if (not 0 < len(target_kind) <= 64 or not 0 < len(target_id) <= 256
                    or not 1 <= page_size <= 200
                    or any(len(query.getlist(k)) > 1 for k in query)
                    or not set(query) <= {"target_kind", "target_id", "page_size", "cursor"}):
                return reply.error(422, "INVALID_QUERY")
            if cursor is not None and not 0 < len(cursor) <= 2048:
                return reply.error(422, CursorTampered.code)
            allowed = frozenset(
                name for name in caller.visible(targets) if targets.get(name) == target_kind
            )
            if not caller.visible(targets):
                return reply.error(denied_status, denied_code)
            fingerprint = query_fingerprint(
                "created_at_desc", {"target_kind": target_kind, "target_id": target_id},
            )
            before: tuple[str, int] | None = None
            if cursor is not None:
                try:
                    raw = codec.decode(cursor, kind="ops.actions", fingerprint=fingerprint)
                    if (not isinstance(raw, list) or len(raw) != 2 or not isinstance(raw[0], str)
                            or type(raw[1]) is not int):
                        raise CursorTampered("cursor 값이 올바르지 않습니다.")
                    datetime.fromisoformat(raw[0])
                    before = (raw[0], raw[1])
                except (CursorTampered, ValueError):
                    return reply.error(422, CursorTampered.code)
            records, nxt = await store.list_for_target(
                target_kind, target_id, allowed_actions=allowed, limit=page_size, before=before,
                actor=caller.audit_actor,
            )
            data = OpsActionHistory(items=[action_record_model(record) for record in records])
            next_cursor = None if nxt is None else codec.encode(
                kind="ops.actions", fingerprint=fingerprint, key=[nxt[0], nxt[1]],
            )
            return JSONResponse(
                {"data": data.model_dump(mode="json"), "meta": {
                    "request_id": reply.rid,
                    "duration_ms": int((time.monotonic() - reply.started) * 1000),
                    "page": {"page_size": page_size, "next_cursor": next_cursor},
                }},
                headers={"Cache-Control": "no-store"},
            )

    @router.post("/actions", response_model=OpsEnvelope[OpsActionOutcome],
                 responses={**responses, 202: {"model": OpsEnvelope[OpsActionOutcome]}})
    async def submit(
        request: Request, caller: ActionAccess = Depends(authenticate),  # noqa: B008
    ) -> JSONResponse:
        reply = _Response(time.monotonic(), None, current_request_id() or "-")
        if not any(caller.permits(name) for name in targets):
            return reply.error(denied_status, denied_code)
        try:
            [header] = request.headers.getlist("idempotency-key")
            key = parse_idempotency_key(header)
        except ValueError:
            return reply.error(422, "IDEMPOTENCY_KEY_INVALID")
        reply = _Response(reply.started, key, reply.rid)
        try:
            req = OpsActionRequest.model_validate_json(await request.body(), strict=True)
        except ValueError:
            return reply.error(422, "BAD_REQUEST")
        if targets.get(req.action) != req.target.kind:
            return reply.error(422, "UNKNOWN_ACTION")
        if not caller.permits(req.action):
            return reply.error(denied_status, denied_code)
        tier = tiers[req.action]
        error: str | None = None
        if param_specs is not None:
            spec = param_specs(caller, req)
            if inspect.isawaitable(spec):
                spec = await spec
            error = validate_action_params(cast(Any, spec), req.params)
        error = error or validate(req) or check_confirmation(
            tier, reason=req.reason, confirm_text=req.confirm_text, dry_run=req.dry_run,
            dry_run_supported=req.action in dry_run_actions,
            confirm_phrase=force_terminate_phrase(req.target.id) if tier == 3 else None,
        )
        if error:
            return reply.error(422, error)
        conflicts = None if (unresolved_conflicts is None or req.dry_run) else (
            unresolved_conflicts(req)
        )
        if conflicts:
            blocking = await store.find_unresolved(
                req.target.kind, req.target.id,
                actions=frozenset(name for name in conflicts if caller.permits(name)),
            )
            # 같은 키 재전송(재생·결과 확인)은 막지 않는다 — 막히는 것은 새 의도뿐이다.
            if isinstance(blocking, tuple) and blocking != (caller.actor, key):
                problem = action_problem(
                    status=409, title=HTTPStatus(409).phrase, code="TARGET_UNRESOLVED",
                    request_id=reply.rid, action_id=key, result="blocked",
                )
                if caller.can_audit(blocking[0]):
                    problem["blocking_actor"], problem["blocking_action_id"] = blocking
                return JSONResponse(problem, status_code=409,
                                    media_type="application/problem+json",
                                    headers={"Cache-Control": "no-store"})
        begun = await store.begin(
            actor=caller.actor, action_id=key, tier=0 if req.dry_run else tier,
            body=req.model_dump(), request_id=current_request_id(),
            **({"actor_name": caller.actor_name} if caller.actor_name else {}),
        )
        if begun.kind == "mismatch":
            return reply.error(409, IDEMPOTENCY_KEY_MISMATCH)
        if begun.kind == "in_progress":
            return reply.error(409, IDEMPOTENCY_IN_PROGRESS)
        if begun.kind == "replay":
            assert begun.record is not None
            return reply.outcome(begun.record, replay=True)
        assert begun.token is not None
        return await finalize(reply, key, begun.token, caller, req)

    async def finalize(
        reply: _Response, key: str, token: str, caller: ActionAccess,
        req: OpsActionRequest, *, recovering: bool = False,
    ) -> JSONResponse:
        try:
            # 기본 lease(60초) 안에 결과 확정 시간도 남긴다.
            token_var = action_id_var.set(key)
            try:
                async with asyncio.timeout(40):
                    decision = await execute(caller, req)
            finally:
                action_id_var.reset(token_var)
        except Exception:
            # 전송 여부를 단정할 수 없다. 내부 오류·요청 원문을 응답이나 원장에 싣지 않는다.
            decision = ActionDecision("unknown", "ACTION_FAILED")
        if recovering and decision.result in {"blocked", "rejected"}:
            # 이번 시도의 실패만으로 원래 동작이 일어나지 않았다고 확정할 수 없다.
            decision = ActionDecision("unknown", "RECOVERY_NEEDS_OPERATOR")
        http_status = result_http_status(
            decision.result, asynchronous=decision.asynchronous,
            rejected_status=decision.rejected_status,
        )
        try:
            record = await store.complete(
                actor=caller.actor, action_id=key, token=token, result=decision.result,
                http_status=http_status, effect=decision.effect, reason_code=decision.code,
            )
        except LookupError:
            record = await read_action(caller, key, frozenset({req.action}))
            if record is None:
                return reply.error(409, IDEMPOTENCY_IN_PROGRESS)
        if record is None:
            return reply.error(http_status, decision.code or "ACTION_REJECTED")
        return reply.outcome(record)

    return router
