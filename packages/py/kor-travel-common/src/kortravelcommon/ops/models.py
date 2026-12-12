# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 표면 `{ops}` 계약의 Pydantic 모델 — 정본(ADR-023 결정 7).

각 앱 OpenAPI export가 이 모델을 그대로 포함하고 앱 `gen:types`가 생성한다. common UI 타입은
`ops_contract_schema()`의 JSON Schema 스냅샷(`packages/ui/src/ops-contract.schema.json`)에서
생성하며 drift 시험이 둘을 묶는다(`python -m kortravelcommon.ops.models > ...`).

설계 `docs/architecture/ops-console.md` §4.2·§4.3·§4.9·§5.3·§5.5·§5.10·§9.2.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
)
from pydantic.json_schema import models_json_schema

KST = timezone(timedelta(hours=9), "KST")
OPS_CONTRACT_VERSION = 1


def to_kst_iso(value: datetime) -> str:
    """`+09:00` offset이 붙은 ISO 8601(밀리초) 문자열(M7)."""
    if value.tzinfo is None:
        raise ValueError("시각에는 offset이 있어야 합니다.")
    return value.astimezone(KST).isoformat(timespec="milliseconds")


Instant = Annotated[AwareDatetime, PlainSerializer(to_kst_iso, return_type=str)]
"""ISO 8601, `+09:00` offset(M7). 입력은 offset 필수."""

def _seq_in_range(value: str) -> str:
    if int(value) > 2**63 - 1:
        raise ValueError("seq는 bigint 범위를 넘을 수 없다.")
    return value


Seq = Annotated[
    str, StringConstraints(pattern=r"^(0|[1-9][0-9]{0,18})$"), AfterValidator(_seq_in_range)
]
"""원장 seq — 10진 bigint 문자열(JS 2^53 안전)."""

ErrorCode = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")]
"""오류·비활성 이유 분류 코드(UPPER_SNAKE)."""

ActionResult = Literal["accepted", "unchanged", "blocked", "unknown", "rejected"]
SourceState = Literal["ok", "stale", "unavailable"]
Tier = Literal[0, 1, 2, 3]
ResetReason = Literal["window_exceeded", "backpressure"]
LiveErrorCode = Literal[
    "UNKNOWN_TOPIC",
    "SCOPE_DENIED",
    "BAD_FILTER",
    "TOO_MANY_SUBSCRIPTIONS",
    "RATE_LIMITED",
    "SINCE_REQUIRED",
    "SUB_ID_REUSED",
    "BAD_MESSAGE",
    "UNAVAILABLE",
]

T = TypeVar("T")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# envelope(S1 + 운영 확장) ------------------------------------------------------
class OpsSourceStatus(_Model):
    """응답에 섞인 원천 하나의 상태(§2.1-3). `reason`은 분류 코드뿐, 예외 원문 없음."""

    name: str
    status: SourceState
    checked_at: Instant
    reason: ErrorCode | None = None


class OpsPageMeta(_Model):
    page_size: int = Field(ge=1, le=200)
    next_cursor: str | None = None
    total: int | None = None


class OpsMeta(_Model):
    """S1 `meta` + 운영 확장(`generated_at`·`live_cursor`·`ledger_id`·`sources`, 모두 additive).

    `live_cursor`는 같은 원장의 `ledger_id`와 짝으로 보관한다(§5.3 — 원장 복원·재생성 감지)."""

    request_id: str
    duration_ms: int = Field(ge=0)
    generated_at: Instant | None = None
    page: OpsPageMeta | None = None
    live_cursor: Seq | None = None
    ledger_id: str | None = None
    sources: list[OpsSourceStatus] | None = None


class OpsEnvelope(_Model, Generic[T]):
    data: T
    meta: OpsMeta


class OpsProblemFieldError(_Model):
    field: str
    message: str


class OpsProblem(BaseModel):
    """M3 problem+json + 운영 확장 멤버 `result`·`action_id`(§4.9)."""

    model_config = ConfigDict(extra="allow")

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    code: ErrorCode
    request_id: str
    errors: list[OpsProblemFieldError] = Field(default_factory=list)
    result: ActionResult | None = None
    action_id: str | None = None


# 동작(§4.3·§4.9) ---------------------------------------------------------------
class OpsAllowedAction(_Model):
    """서버가 판정한 가능한 동작. `disabled_reason`이 있으면 보이되 비활성."""

    action: str
    tier: Tier
    disabled_reason: ErrorCode | None = None
    confirm_phrase: str | None = None
    label_key: str | None = None
    # 미리보기(dry-run) 항목. 같은 동작이 실제 실행·미리보기 두 항목으로 올 수 있고
    # 각자 tier·비활성 이유를 갖는다(§4.9). 서버는 `dry_run=true` 요청을 이 항목의 tier로 판정한다.
    dry_run: bool = False


class OpsActionTarget(_Model):
    kind: str
    id: str


class OpsActionRequest(_Model):
    """`POST {ops}/actions` 본문. 멱등 키는 헤더 `Idempotency-Key`(= 응답 `action_id`)."""

    action: str
    target: OpsActionTarget
    reason: str | None = None
    confirm_text: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    dry_run: bool = False


class OpsActionOutcome(_Model):
    """동작 응답 `data`. problem+json(409·422·403)은 `OpsProblem`의 `result`·`action_id`."""

    action_id: str
    action: str
    target: OpsActionTarget
    result: ActionResult
    effect: dict[str, Any] | None = None
    reason_code: ErrorCode | None = None


class OpsCapabilities(_Model):
    ops_contract: Literal[1] = 1
    capabilities: list[str]
    topics: list[str]
    actions: list[str]


# 실시간(§5.3·§5.5·§5.10) -------------------------------------------------------
class OpsLiveEvent(_Model):
    """이벤트 envelope. 휘발 topic은 `seq`가 null."""

    type: Literal["event"] = "event"
    sub_ids: list[str]
    topic: str
    key: str
    seq: Seq | None
    ts: Instant
    kind: str
    v: int = 1
    data: dict[str, Any]
    data_ref: str | None = None


class OpsSubscriptionSpec(_Model):
    sub_id: str = Field(min_length=1, max_length=64)
    topic: str
    filter: dict[str, str] | None = None
    since: Seq | None = None


class OpsSubscribeMessage(_Model):
    type: Literal["subscribe"]
    id: str
    subs: list[OpsSubscriptionSpec]


class OpsUnsubscribeMessage(_Model):
    type: Literal["unsubscribe"]
    id: str
    sub_ids: list[str]


class OpsPingMessage(_Model):
    type: Literal["ping"]
    id: str


class OpsReplayInfo(_Model):
    purged_through: Seq
    max_events: int


class OpsHelloMessage(_Model):
    type: Literal["hello"] = "hello"
    conn_id: str
    ledger_id: str
    server_time: Instant
    lease_expires_at: Instant
    hb_interval_ms: int
    max_frame_bytes: int
    replay: OpsReplayInfo
    topics_allowed: list[str]


class OpsSubscribedItem(_Model):
    sub_id: str
    topic: str
    filter: dict[str, str] | None = None
    from_seq: Seq | None
    replayed: int


class OpsSubscribedMessage(_Model):
    type: Literal["subscribed"] = "subscribed"
    id: str
    subs: list[OpsSubscribedItem]


class OpsResetMessage(_Model):
    type: Literal["reset"] = "reset"
    sub_id: str
    reason: ResetReason


class OpsHeartbeatMessage(_Model):
    type: Literal["hb"] = "hb"
    server_time: Instant
    delivered_through: dict[str, Seq]


class OpsPongMessage(_Model):
    type: Literal["pong"] = "pong"
    id: str


class OpsLiveErrorMessage(_Model):
    type: Literal["error"] = "error"
    id: str | None = None
    code: LiveErrorCode


class OpsByeMessage(_Model):
    """서버가 닫기 직전. `reconnect_after_ms`는 동시 재연결 폭주를 막는 jitter 힌트."""

    type: Literal["bye"] = "bye"
    code: int
    reason: str
    reconnect_after_ms: int | None = None


class OpsLiveResetItem(_Model):
    sub_id: str
    reason: ResetReason


class OpsLivePollData(_Model):
    """`GET {ops}/live/events` 응답 `data`(§5.10)."""

    ledger_id: str
    events: list[OpsLiveEvent]
    resets: list[OpsLiveResetItem]
    delivered_through: dict[str, Seq]


class OpsLiveTicket(_Model):
    """`POST {ops}/live/ticket` 응답 `data`."""

    ticket: str
    protocol: Literal["kt-ops-live.v1"] = "kt-ops-live.v1"
    expires_at: Instant


# 호출 로그 레코드(§9.2 `ops_call_log`) -----------------------------------------
class OpsCallRecord(_Model):
    call_id: str
    direction: Literal["outbound", "inbound"] = "outbound"
    request_id: str | None = None
    run_id: str | None = None
    step_key: str | None = None
    target: str
    operation: str | None = None
    method: str
    url: str
    status: int | None = None
    result_code: str | None = None
    duration_ms: int = Field(ge=0)
    bytes_in: int | None = None
    attempt: int = 1
    error_class: str | None = None
    started_at: Instant
    ended_at: Instant


# 로그·요청·호출 화면(§4.8·§5.4·§9.2·§9.3) -------------------------------------
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
"""5단계 로그 수준(§2.2, Python logging 이름). Dagster 수준도 이 다섯으로 정규화한다."""

LogSource = Literal["system", "run", "audit", "request"]
TimelineKind = Literal["request", "call", "log", "action", "run_event"]


class OpsLogRecord(_Model):
    """로그 한 줄(§4.8). `GET {ops}/logs` 항목과 `log.tail` 이벤트 `data`가 같은 모양이다.

    `message`·`detail`은 저장 전에 가린 값이다(§10). UI는 React text로만 그린다."""

    log_id: str
    source: LogSource
    level: LogLevel
    at: Instant
    app: str | None = None
    logger: str | None = None
    event: str | None = None
    message: str
    request_id: str | None = None
    run_id: str | None = None
    actor: str | None = None
    detail: dict[str, Any] | None = None


class OpsLogListData(_Model):
    """`GET {ops}/logs` 응답 `data`. 다음 쪽은 `meta.page.next_cursor`."""

    items: list[OpsLogRecord]


class OpsTimelineItem(_Model):
    """요청 타임라인 항목 하나(§4.8·§9.3).

    `ref`는 `kind`의 안정 키다 — request: `request_id`, call: `call_id`, log: `log_id`,
    action: `action_id`, run_event: `run_id`. `summary`는 가린 짧은 문장이다."""

    at: Instant
    app: str
    kind: TimelineKind
    ref: str
    summary: str
    level: LogLevel | None = None


class OpsTimelineData(_Model):
    """`GET {ops}/timeline/{request_id}` 응답 `data`. 시각순(오름차순).

    부른 앱마다 결과는 `meta.sources`(`name` = 앱 이름)에 둔다. 시계 차이는 보정하지 않는다."""

    request_id: str
    items: list[OpsTimelineItem]


class OpsQuotaUsage(_Model):
    """상위 API 한 곳의 quota(앱이 주입한 원천, §9.4)."""

    used: int = Field(ge=0)
    limit: int = Field(ge=1)
    resets_at: Instant | None = None


class OpsOutboundTargetStats(_Model):
    """상위 API(target) 하나의 아웃바운드 집계(§3.2 API 호출).

    `quota_exhausted`는 서버 판정 플래그다(§2.3 `flag` domain). 집계할 호출이 없으면
    `p95_ms`·`last_call_at`은 null이다."""

    target: str
    calls: int = Field(ge=0)
    errors: int = Field(ge=0)
    p95_ms: int | None = Field(default=None, ge=0)
    last_call_at: Instant | None = None
    quota: OpsQuotaUsage | None = None
    quota_exhausted: bool = False


class OpsOutboundCallsData(_Model):
    """`GET {ops}/calls/outbound` 응답 `data`. 집계 구간은 `[window_from, window_to)`."""

    window_from: Instant
    window_to: Instant
    targets: list[OpsOutboundTargetStats]


class OpsInboundRequestRecord(_Model):
    """인바운드 요청 한 건(§9.2 `ops_request_log`).

    `client`는 앱 비밀 키 HMAC, `actor`는 불투명 사용자 id다(§10)."""

    request_log_id: str
    request_id: str
    at: Instant
    method: str
    route: str
    status: int
    duration_ms: int = Field(ge=0)
    actor: str | None = None
    client: str | None = None
    bytes_out: int | None = Field(default=None, ge=0)
    error_code: ErrorCode | None = None


class OpsDependencyStatus(OpsSourceStatus):
    """의존 서비스 하나의 상태(`GET {ops}/dependencies` 항목·`dependency.health` 이벤트 `data`).

    모양은 `OpsSourceStatus`와 같다(상속 — 두 곳에서 따로 바뀌지 않게). `status`는 §2.3 `source`
    domain이다 — 확인하지 못했거나 오래된 값은 `ok`가 아니다."""


CONTRACT_MODELS: tuple[type[BaseModel], ...] = (
    OpsSourceStatus,
    OpsPageMeta,
    OpsMeta,
    OpsProblemFieldError,
    OpsProblem,
    OpsAllowedAction,
    OpsActionTarget,
    OpsActionRequest,
    OpsActionOutcome,
    OpsCapabilities,
    OpsLiveEvent,
    OpsSubscriptionSpec,
    OpsSubscribeMessage,
    OpsUnsubscribeMessage,
    OpsPingMessage,
    OpsReplayInfo,
    OpsHelloMessage,
    OpsSubscribedItem,
    OpsSubscribedMessage,
    OpsResetMessage,
    OpsHeartbeatMessage,
    OpsPongMessage,
    OpsLiveErrorMessage,
    OpsByeMessage,
    OpsLiveResetItem,
    OpsLivePollData,
    OpsLiveTicket,
    OpsCallRecord,
    OpsLogRecord,
    OpsLogListData,
    OpsTimelineItem,
    OpsTimelineData,
    OpsQuotaUsage,
    OpsOutboundTargetStats,
    OpsOutboundCallsData,
    OpsInboundRequestRecord,
    OpsDependencyStatus,
)


def ops_contract_schema() -> dict[str, Any]:
    """UI 타입 생성용 JSON Schema 스냅샷(직렬화 모드, 키 정렬 결정적)."""
    _, schema = models_json_schema(
        [(model, "serialization") for model in CONTRACT_MODELS],
        title="kor-travel ops contract",
    )
    schema["x-ops-contract"] = OPS_CONTRACT_VERSION
    return schema


def ops_contract_schema_text() -> str:
    return json.dumps(ops_contract_schema(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":  # pragma: no cover - 스냅샷 갱신 도구
    sys.stdout.write(ops_contract_schema_text())
