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
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
)
from pydantic.json_schema import models_json_schema

from .redaction import redact_text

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

SHORT_TEXT_MAX = 300
"""가린 한 줄 설명·오류 문구의 상한(글자 수)."""

# 가림 규칙은 64 KiB 입력까지 ReDoS 시험을 거쳤다(`redaction.json`). 그보다 긴 원문은 마지막
# 공백에서 끊어 경계에 걸친 비밀 조각을 통째로 버린다 — 반쪽 비밀은 패턴에 안 걸릴 수 있다.
_SHORT_TEXT_PRECAP = 65536
_ELLIPSIS = "\u2026"
_MARK_PREFIX = "[REDACTED"
_MARK_MAX = 32
_MAX_PASSES = 8


def _joins_previous(ch: str) -> bool:
    """앞 글자에 붙어 한 글자로 보이는 code point(결합 부호·ZWJ·이체자 선택자·피부색 수식자·
    emoji tag·한글 조합형 중성/종성)."""
    cp = ord(ch)
    return (
        unicodedata.combining(ch) != 0
        or unicodedata.category(ch) in ("Mn", "Me", "Mc")
        or cp == 0x200D
        or 0xFE00 <= cp <= 0xFE0F
        or 0xE0100 <= cp <= 0xE01EF
        or 0xE0020 <= cp <= 0xE007F
        or 0x1F3FB <= cp <= 0x1F3FF
        or 0x1160 <= cp <= 0x11FF
        or 0xD7B0 <= cp <= 0xD7FF
    )


def _is_regional_indicator(ch: str) -> bool:
    return 0x1F1E6 <= ord(ch) <= 0x1F1FF


def _safe_cut(text: str, cut: int) -> int:
    """`text[:cut]`이 글자 묶음(grapheme)·가림 표식 가운데를 끊지 않게 `cut`을 앞으로 물린다."""
    while cut > 0:
        before = cut
        # 결합 시퀀스 가운데면 시퀀스 앞까지(ZWJ로 이어진 이모지 전체 포함).
        while cut > 0 and (_joins_previous(text[cut]) or text[cut - 1] == "\u200d"):
            cut -= 1
        # 국기(regional indicator 두 개)를 반쪽으로 남기지 않는다.
        if cut > 0 and _is_regional_indicator(text[cut]) and _is_regional_indicator(text[cut - 1]):
            run = 0
            while cut - run - 1 >= 0 and _is_regional_indicator(text[cut - run - 1]):
                run += 1
            if run % 2:
                cut -= 1
        # `[REDACTED]`·`[REDACTED:pii]` 같은 표식을 걸쳐 자르면 표식 앞까지.
        start = text.rfind("[", max(0, cut - _MARK_MAX), cut)
        if start != -1 and "]" not in text[start:cut] and text.startswith(_MARK_PREFIX, start):
            cut = start
        if cut == before:
            break
    return cut


def _truncate(text: str, limit: int) -> str:
    cut = _safe_cut(text, limit - len(_ELLIPSIS))
    return text[:cut].rstrip() + _ELLIPSIS


def normalize_short_text(value: str, *, limit: int = SHORT_TEXT_MAX) -> str:
    """가린(`redact_text`) 뒤 `limit`자를 넘으면 안전한 경계에서 잘라 `…`를 붙인다.

    가림이 먼저다 — 자른 뒤 가리면 잘린 비밀 조각이 패턴에 걸리지 않고 남는다. 자를 때는
    글자 묶음(결합 부호·ZWJ 이모지·국기·한글 조합형)이나 가림 표식 가운데를 끊지 않고 끝 공백은
    지운다. 자른 결과를 다시 가려 바뀌지 않을 때까지 되풀이한다 — 잘린 낱말이 가림 예외(예:
    `invalid`)에서 벗어나 재검증 때 값이 바뀌는 일이 없다(멱등: `f(f(x)) == f(x)`).
    수렴하지 않으면 값 전체를 `[REDACTED]`로 둔다. 결과는 항상 `limit`자 이하다."""
    if limit < 16:
        raise ValueError("limit은 16 이상이어야 한다.")
    if len(value) > _SHORT_TEXT_PRECAP:
        head = value[:_SHORT_TEXT_PRECAP]
        space = max(head.rfind(ch) for ch in " \t\n\r")
        if space <= 0:
            return "[REDACTED]"
        value = head[:space]
    text = redact_text(value)
    for _ in range(_MAX_PASSES):
        out = text if len(text) <= limit else _truncate(text, limit)
        again = redact_text(out)
        if again == out:
            return out
        text = again
    return "[REDACTED]"


def _normalize_short_text_input(value: object) -> object:
    return normalize_short_text(value) if isinstance(value, str) else value


ShortText = Annotated[
    str, BeforeValidator(_normalize_short_text_input), Field(max_length=SHORT_TEXT_MAX)
]
"""서버가 가린 한 줄 설명·오류 문구. 모델이 가리고 300자로 자른다(넘으면 끝에 `…`) —
앱이 미리 자르지 않아도 검증 오류가 나지 않는다. JSON Schema는 `maxLength: 300` 그대로다."""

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


class OpsEnvelope[T](_Model):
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
class OpsActionTarget(_Model):
    kind: str
    id: str


ParamKind = Literal["text", "textarea", "integer", "number", "select", "boolean", "cron", "list"]
ParamScalar = str | int | float | bool


class OpsActionParamOption(_Model):
    """select 선택지. `when`이 있으면 그 조건이 맞을 때만 보이고 허용된다(연쇄 선택)."""

    value: str
    label: str
    when: dict[str, list[str]] | None = None


class OpsActionParam(_Model):
    """동작 매개변수 하나의 명세(parity §3.1).

    UI는 명세대로 그리고 서버는 같은 명세로 다시 검사한다.

    - `when`: `{다른 매개변수 이름: [허용 값…]}`. 모두 맞을 때만 보이고 보낸다(숨은 값은 거절).
    - `min`·`max`: integer·number 값 범위. `max_length`: text·textarea·cron·list 항목 길이.
    - `max_items`: list 항목 수 상한. list는 줄바꿈·쉼표로 나눈 문자열 목록이다.
    - `min_minute_step`: cron 분 필드 제한(단일 값 또는 `*/N`, N ≥ 이 값)."""

    name: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
    label: str
    kind: ParamKind
    required: bool = False
    help: str | None = None
    default: ParamScalar | list[str] | None = None
    min: float | None = None
    max: float | None = None
    max_length: int | None = Field(default=None, ge=1)
    max_items: int | None = Field(default=None, ge=1)
    min_minute_step: int | None = Field(default=None, ge=1, le=59)
    options: list[OpsActionParamOption] | None = None
    when: dict[str, list[str]] | None = None


class OpsAllowedAction(_Model):
    """서버가 판정한 가능한 동작. `disabled_reason`이 있으면 보이되 비활성.

    `target`이 있으면 UI는 행 대상 대신 이 대상으로 보낸다(예: 스케줄 행의 `job.launch` → job).
    `params`가 있으면 UI가 확인 단계 안에 입력 칸을 그린다(parity §3.1)."""

    action: str
    tier: Tier
    disabled_reason: ErrorCode | None = None
    confirm_phrase: str | None = None
    label_key: str | None = None
    # 미리보기(dry-run) 항목. 같은 동작이 실제 실행·미리보기 두 항목으로 올 수 있고 각자 비활성
    # 이유를 갖는다(§4.9). 미리보기는 효과가 없어 서버는 확인 단계 없이(tier 0) 받고 감사 행에도
    # tier 0으로 남긴다 — 실행기는 `dry_run`을 반드시 지켜야 한다.
    dry_run: bool = False
    target: OpsActionTarget | None = None
    params: list[OpsActionParam] | None = None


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


class OpsActionResolution(_Model):
    """`POST {ops}/actions/{action_id}/resolve` 본문.

    결과 미상(`unknown`)을 운영자가 대상 상태를 확인해 확정한다."""

    resolution: Literal["applied", "not_applied"]
    reason: str = Field(max_length=500)
    # 원래 요청자. 감사 행은 (actor, action_id)로 유일하다. 없으면 호출자 자신의 요청이다.
    actor: str | None = Field(default=None, max_length=256)


class OpsActionRecord(_Model):
    """대상별 감사 이력 한 행(`GET {ops}/actions?target_kind=&target_id=`). `reason`은 가린 값."""

    action_id: str
    action: str
    target: OpsActionTarget
    actor: str
    actor_name: str | None = None
    """요청한 계정의 이름. ``actor``가 해시인 앱만 준다."""
    tier: Tier
    dry_run: bool = False
    state: Literal["in_progress", "done"]
    result: ActionResult | None
    reason_code: ErrorCode | None = None
    reason: str | None = None
    effect: dict[str, Any] | None = None
    attempt: int = Field(ge=1)
    request_id: str | None = None
    created_at: Instant
    updated_at: Instant
    resolved_by: Literal["requery", "operator"] | None = None
    resolution_actor: str | None = None
    resolution_reason: str | None = None


class OpsActionHistory(_Model):
    """`GET {ops}/actions`의 `data`(cursor는 `meta.page`)."""

    items: list[OpsActionRecord]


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


class OpsDisconnectMessage(_Model):
    """요청을 보낸 연결만 정상 종료한다."""

    type: Literal["disconnect"]
    id: str = Field(min_length=1, pattern=r"\S")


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
    disconnect_supported: bool = False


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

    모양은 `OpsSourceStatus` + 표시용 `label`·`latency_ms`다(상속 — 두 곳에서 따로 바뀌지 않게).
    `status`는 §2.3 `source` domain이다 — 확인하지 못했거나 오래된 값은 `ok`가 아니다."""

    label: str | None = None
    latency_ms: int | None = Field(default=None, ge=0)
    # 서버가 가린 한 줄 설명(예: "N개 container 수집"). 오류 원문은 싣지 않는다.
    detail: ShortText | None = None


# 파이프라인 화면(설계 §4.4~§4.8a·§3.2) -----------------------------------------------
# ui `ops-contract-pipeline.ts`가 임시로 갖던 모양을 정본으로 옮겼다(이름 그대로). 설계 JSON에
# 없던 개요·job 상세·실행 이벤트도 여기가 정본이다.
RunStatus = Literal[
    "QUEUED", "NOT_STARTED", "STARTING", "STARTED", "SUSPENDED", "CANCELING",
    "SUCCESS", "FAILURE", "CANCELED",
]
StepStatus = Literal["PENDING", "RUNNING", "RETRYING", "SUCCEEDED", "FAILED", "SKIPPED"]
ScheduleStatus = Literal["RUNNING", "STOPPED"]
FreshnessState = Literal[
    "fresh", "due", "stale", "failing", "unknown", "never_run", "disabled",
]
"""`never_run`: 아직 한 번도 수집하지 않음, `disabled`: 정책이 꺼져 신선도를 판정하지 않음
(parity G8).
`unknown`은 SLA 미설정 등으로 판정할 수 없을 때만 쓴다."""
AlertState = Literal["open", "acked", "muted", "resolved"]
DeliveryStatus = Literal["sent", "failed", "suppressed", "disabled", "pending"]
DurationMs = Annotated[int, Field(ge=0)]
JobKey = str
"""`<code_location>:<job_name>`(앱 안에서 유일)."""


class OpsRunStripItem(_Model):
    """최근 실행 띠 한 칸."""

    run_id: str
    status: RunStatus
    started_at: Instant | None
    duration_ms: DurationMs | None
    src_ver: str | None = None


class OpsJobStats7d(_Model):
    runs: int = Field(ge=0)
    success_rate: float | None = Field(ge=0, le=1)
    avg_ms: DurationMs | None
    p95_ms: DurationMs | None


TriggerKind = Annotated[str, Field(min_length=1, max_length=64)]


class OpsCatalogJob(_Model):
    job_key: JobKey
    name: str
    label: str | None = None
    last_runs: list[OpsRunStripItem]
    stats_7d: OpsJobStats7d
    next_run_at: Instant | None
    schedule_names: list[str]
    open_signatures: int = Field(ge=0)
    # 앱 등록부(코드가 선언한 job 목록)에 있는가. None은 등록부 미제공(parity G9).
    registered: bool | None = None
    # 코드 정의의 job 설명(모델이 가리고 300자로 자른다 — `ShortText`). None은 원천 미제공.
    description: ShortText | None = None
    # job을 시작하는 방식(예: schedule·sensor·manual). 열린 목록이라 UI는 모르는 값을
    # "기타(값)"로 보인다. None은 원천 미제공, 빈 목록은 자동 시작 없음.
    triggers: list[TriggerKind] | None = Field(default=None, max_length=16)


class OpsCatalogMissing(_Model):
    """앱 등록부에는 있는데 Dagster에 적재되지 않은 정의(parity G9)."""

    kind: Literal["job", "schedule", "sensor", "asset"]
    name: str


class OpsCodeLocation(_Model):
    name: str
    load_status: str
    error_code: ErrorCode | None
    updated_at: Instant | None
    jobs: list[OpsCatalogJob]
    asset_count: int = Field(ge=0)
    schedule_count: int = Field(ge=0)
    sensor_count: int = Field(ge=0)
    assets_stale: int | None
    dagster_version: str | None = None
    missing: list[OpsCatalogMissing] = Field(default_factory=list)


class OpsDagsterCatalog(_Model):
    """`GET {ops}/dagster/catalog`의 `data`."""

    locations: list[OpsCodeLocation]


class OpsRunTrigger(_Model):
    """`kind`: `schedule`·`sensor`·`manual`·`reexecution`(열린 값)."""

    kind: str
    name: str | None = None


class OpsRunProcess(_Model):
    container: str | None
    pid: int | None
    host: str | None


class OpsRun(_Model):
    run_id: str
    job_key: JobKey
    status: RunStatus
    created_at: Instant | None
    started_at: Instant | None
    ended_at: Instant | None
    elapsed_ms: DurationMs | None
    max_runtime_ms: DurationMs | None
    trigger: OpsRunTrigger | None
    parent_run_id: str | None
    root_run_id: str | None
    attempt: int | None
    tags: dict[str, str]
    process: OpsRunProcess | None
    src_ver: str | None = None


class OpsStepAttempt(_Model):
    n: int = Field(ge=1)
    started_at: Instant | None
    ended_at: Instant | None
    status: StepStatus
    error_class: str | None = None


class OpsStep(_Model):
    step_key: str
    status: StepStatus
    started_at: Instant | None
    ended_at: Instant | None
    attempts: list[OpsStepAttempt]
    src_ver: str | None = None


class OpsRunStallSummary(_Model):
    """실행 상세의 정체 요약. 원인 추정은 `GET .../stall`(`OpsStallEstimate`)."""

    suspected: bool
    basis: str
    threshold_ms: DurationMs | None


class OpsFailureChainRun(_Model):
    level: Literal["run"]
    code: str
    at: Instant | None


class OpsFailureChainStep(_Model):
    level: Literal["step"]
    step_key: str
    attempt: int | None
    at: Instant | None


class OpsFailureChainException(_Model):
    """`message`는 가린 원문 1줄(300자 상한) — `ops:logs`가 없으면 응답에서 뺀다(§10.1).

    JSON 키는 `class`다(Python 필드는 `class_`). 직렬화는 `by_alias=True`(FastAPI 기본)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, serialize_by_alias=True)

    level: Literal["exception"]
    class_: str = Field(alias="class")
    message: ShortText | None = None
    app_frame: str | None = None
    sqlstate: str | None = None


class OpsFailureChainUpstream(_Model):
    level: Literal["upstream"]
    call_id: str
    target: str
    operation: str | None = None
    status: int | None
    result_code: str | None = None
    quota_state: str | None = None


OpsFailureChainLink = (
    OpsFailureChainRun | OpsFailureChainStep | OpsFailureChainException | OpsFailureChainUpstream
)


class OpsRunFailure(_Model):
    """원인 사슬 — 바깥(run) → 안(upstream) 순서."""

    reason: str
    chain: list[OpsFailureChainLink]


class OpsRunDetail(_Model):
    """`GET {ops}/dagster/runs/{run_id}`의 `data`."""

    run: OpsRun
    steps: list[OpsStep]
    stall: OpsRunStallSummary | None
    failure: OpsRunFailure | None
    signature: str | None
    same_signature_count_30d: int | None
    event_cursor: str | None
    allowed_actions: list[OpsAllowedAction]


class OpsStallPgActivityEvidence(_Model):
    kind: Literal["pg_activity"]
    pid: int
    state: str | None
    wait_event_type: str | None
    wait_event: str | None
    blocked_by: list[int]
    xact_age_ms: DurationMs | None
    query_fingerprint: str | None


class OpsStallLastEventEvidence(_Model):
    kind: Literal["last_event"]
    at: Instant | None
    age_ms: DurationMs | None
    step_key: str | None


class OpsStallEstimate(_Model):
    """`GET {ops}/dagster/runs/{run_id}/stall`의 `data`(요청 시점 계산, §7.3)."""

    suspected: bool
    estimate: Literal[
        "LOCK_WAIT", "IDLE_IN_TX", "DB_ACTIVE", "UPSTREAM_WAIT", "CPU_BOUND", "NO_PROCESS",
        "SLOT_WAIT", "UNKNOWN",
    ] | None
    confidence: Literal["high", "medium", "low"] | None
    evidence: list[OpsStallPgActivityEvidence | OpsStallLastEventEvidence]


class OpsRunEvent(_Model):
    """`GET {ops}/dagster/runs/{run_id}/events` 항목 — 로그 레코드(§4.8)의 부분집합 + `step_key`.

    서버 step 필터는 `?step_key=`(여러 번 줄 수 있다)다. `message`는 가린 원문(2 KiB 상한)."""

    log_id: str
    at: Instant
    level: LogLevel
    step_key: str | None
    event: str
    message: str | None = Field(default=None, max_length=2048)


class OpsFailureAck(_Model):
    by: str
    at: Instant
    memo: str | None = Field(default=None, max_length=500)


class OpsAlertDelivery(_Model):
    channel: str
    status: DeliveryStatus
    at: Instant | None
    error_code: ErrorCode | None


class OpsFailureSignature(_Model):
    """실패 서명 하나(§4.6). `sample_message`는 `ops:logs`가 없으면 뺀다(§10.1)."""

    signature: str
    state: AlertState
    job_keys: list[JobKey]
    reason: str
    step_key: str | None
    error_class: str | None
    sqlstate: str | None
    upstream: str | None
    first_seen_at: Instant
    last_seen_at: Instant
    count_24h: int = Field(ge=0)
    count_total: int = Field(ge=0)
    last_run_id: str | None
    sample_message: str | None = None
    ack: OpsFailureAck | None
    mute_until: Instant | None
    delivery: OpsAlertDelivery | None
    allowed_actions: list[OpsAllowedAction]


class OpsFailureList(_Model):
    """`GET {ops}/failures`의 `data`(cursor는 `meta.page`)."""

    items: list[OpsFailureSignature]


class OpsScheduleHold(_Model):
    """`kind`: `freeze`·`rotation`(열린 값). `source`: 앱 hold 원천(`x.map.freeze` 등)."""

    kind: str
    reason_code: ErrorCode
    since: Instant | None
    until: Instant | None
    source: str


class OpsTickSummary(_Model):
    """마지막 tick. `status`는 Dagster tick 상태(`SUCCESS`·`FAILURE`·`SKIPPED`·`STARTED`).

    `error_message`는 서버가 가린 한 줄(300자 상한)이다."""

    status: str
    at: Instant | None
    run_id: str | None
    error_code: ErrorCode | None
    error_message: ShortText | None = None


class OpsScheduleFlags(_Model):
    override: bool
    overdue: bool


class OpsScheduleItem(_Model):
    """스케줄·센서 하나(§4.8a). 조작 상태는 (`repository`, `code_location`, `kind`, `name`)로
    구별한다 — job이 없는 센서도 위치·저장소로 따로 잠긴다. 둘 다 없으면 UI가 조작을 막는다."""

    name: str
    kind: Literal["schedule", "sensor"]
    job_key: JobKey | None
    code_location: str | None = None
    repository: str | None = None
    status: ScheduleStatus
    default_status: ScheduleStatus | None
    cron: str | None = None
    timezone: str | None = None
    flags: OpsScheduleFlags
    holds: list[OpsScheduleHold]
    last_tick: OpsTickSummary | None
    next_tick_at: Instant | None
    src_ver: str
    allowed_actions: list[OpsAllowedAction]
    # 운영 cron override(parity G5). `cron`은 실제 적용 값, `default_cron`은 코드 값,
    # `override_cron`은 저장된 override(없으면 None). `override_effective`가 False면
    # 저장과 실제가 다르다(reload 전 등), None은 판정 불가.
    default_cron: str | None = None
    override_cron: str | None = None
    override_effective: bool | None = None
    note: str | None = None


class OpsScheduleList(_Model):
    """`GET {ops}/dagster/schedules`의 `data`."""

    items: list[OpsScheduleItem]


class OpsDatasetFlags(_Model):
    quarantined: bool
    cooldown: bool
    quota_exhausted: bool


class OpsDatasetPolicy(_Model):
    revision: int
    expected_interval_ms: DurationMs | None
    sla_ms: DurationMs | None
    enabled: bool | None = None
    summary: str | None = None


class OpsDatasetActual(_Model):
    last_success_at: Instant | None
    last_attempt_at: Instant | None
    observed_interval_p50_ms: DurationMs | None


class OpsDatasetCompleteness(_Model):
    ratio: float = Field(ge=0, le=1)
    quarantined_rows: int = Field(ge=0)


class OpsDimension(_Model):
    """행을 나누는 차원 하나(예: provider·sync_scope·operation). 키는 열 식별자다."""

    key: str
    label: str
    value: str | None


class OpsWorkItemRef(_Model):
    kind: str
    item_id: str
    status: str
    label: str | None = None


class OpsDatasetIssues(_Model):
    open_count: int = Field(ge=0)
    severity_counts: dict[str, int] = Field(default_factory=dict)


class OpsDatasetItem(_Model):
    """데이터셋 하나(§4.8a). 실제 갱신·미리보기(`dry_run: true`)는 각자 `allowed_actions` 항목.

    `dimensions`는 같은 데이터셋을 범위별로 나눈 행의 식별 차원이다(parity G8). `dataset_key`는
    차원까지 포함해 행마다 유일해야 한다."""

    dataset_key: str
    label: str
    state: FreshnessState
    flags: OpsDatasetFlags
    policy: OpsDatasetPolicy
    actual: OpsDatasetActual
    consecutive_failures: int = Field(ge=0)
    cooldown_until: Instant | None
    quota: OpsQuotaUsage | None
    completeness: OpsDatasetCompleteness | None
    allowed_actions: list[OpsAllowedAction]
    dimensions: list[OpsDimension] = Field(default_factory=list)
    next_run_at: Instant | None = None
    schedule_names: list[str] = Field(default_factory=list)
    issues: OpsDatasetIssues | None = None
    active_work_item: OpsWorkItemRef | None = None
    latest_work_item: OpsWorkItemRef | None = None


class OpsDatasetList(_Model):
    """`GET {ops}/datasets`의 `data`."""

    items: list[OpsDatasetItem]


class OpsDatasetScope(_Model):
    """데이터셋 상세의 범위 하나(parity G8). `cursor`는 가린 수집 cursor JSON."""

    key: str
    label: str
    state: FreshnessState
    last_success_at: Instant | None
    last_failure_at: Instant | None
    consecutive_failures: int = Field(ge=0)
    eligible_after: Instant | None = None
    cursor: dict[str, Any] | None = None


class OpsPolicyDocument(_Model):
    """편집할 수 있는 정책(parity G8). 필드 명세는 동작 매개변수와 같은 모양이다.

    저장은 `dataset.policy_update`(params `expected_revision`·`values`). `values`는 **보이는
    필드 전체**를 담은 문서이고(부분 갱신이 아니다) 비운 선택 필드는 `null`(= 값 지움)이다.
    조건(`when`)으로 숨은 필드는 보내지 않으며 서버는 그 값을 지운다. 서버는
    `validate_action_params(fields, values)`로 검사한다. `revision`이 None이면 아직 정책이
    없다(생성). `editable`이 거짓이면 `disabled_reason`을 보인다."""

    revision: Seq | None
    fields: list[OpsActionParam]
    values: dict[str, ParamScalar | list[str] | None]
    editable: bool
    disabled_reason: ErrorCode | None = None
    updated_at: Instant | None = None


class OpsDatasetDetail(_Model):
    """`GET {ops}/datasets/{dataset_key}`의 `data`."""

    item: OpsDatasetItem
    scopes: list[OpsDatasetScope]
    recent_work_items: list[OpsWorkItem]
    recent_events: list[OpsRunEvent]
    policy_document: OpsPolicyDocument | None = None


class OpsJobRetryPolicy(_Model):
    max_retries: int = Field(ge=0)
    delay_ms: DurationMs | None
    backoff: str | None = None


class OpsJobScheduleRef(_Model):
    name: str
    cron: str | None
    timezone: str | None
    status: ScheduleStatus


class OpsJobPolicy(_Model):
    concurrency_key: str | None
    tags: dict[str, str]
    max_runtime_ms: DurationMs | None
    retry: OpsJobRetryPolicy | None
    schedules: list[OpsJobScheduleRef]


class OpsJobDurationPoint(_Model):
    run_id: str
    started_at: Instant | None
    duration_ms: DurationMs | None
    status: RunStatus


class OpsJobFailureCause(_Model):
    """실패 원인 분포(서명별)."""

    signature: str
    count: int = Field(ge=0)
    state: AlertState | None = None
    error_class: str | None = None
    step_key: str | None = None
    last_seen_at: Instant | None = None


class OpsJobResourcePoint(_Model):
    """실행별 최대 자원 사용(§6.1). `max_cpu_pct_per_core`는 코어당 비율(100 = 한 코어 포화)."""

    run_id: str
    started_at: Instant | None
    max_cpu_pct_per_core: float | None
    max_rss_bytes: int | None


class OpsTriggerCount(_Model):
    kind: str
    count: int = Field(ge=0)


class OpsJobAsset(_Model):
    asset_key: str
    stale: bool | None = None
    # 코드 정의의 asset 설명(모델이 가리고 300자로 자른다 — `ShortText`). None은 원천 미제공.
    description: ShortText | None = None


class OpsJobDetail(_Model):
    """`GET {ops}/dagster/jobs/{job_key}`의 `data`. 실행 이력은 `GET {ops}/dagster/runs?job_key=`.

    `failure_causes`는 상위 몇 개만 실릴 수 있고 비율의 분모는 `failure_total`이다(없으면 비율을
    보이지 않는다). `resource_usage_provided`가 거짓이면 원천 미제공(구역 없음), 참인데
    `resource_usage`가 null이면 확인 불가다."""

    job_key: JobKey
    name: str
    label: str | None = None
    description: str | None = None
    location: str
    policy: OpsJobPolicy
    stats_7d: OpsJobStats7d | None
    duration_trend: list[OpsJobDurationPoint]
    failure_causes: list[OpsJobFailureCause]
    failure_total: int | None = None
    trigger_distribution: list[OpsTriggerCount]
    resource_usage_provided: bool = False
    resource_usage: list[OpsJobResourcePoint] | None = None
    assets: list[OpsJobAsset]
    allowed_actions: list[OpsAllowedAction]


class OpsRunListItem(_Model):
    """`GET {ops}/dagster/runs` 항목."""

    run_id: str
    job_key: JobKey
    status: RunStatus
    started_at: Instant | None
    ended_at: Instant | None
    duration_ms: DurationMs | None
    trigger: OpsRunTrigger | None
    signature: str | None


class OpsOverviewRun(_Model):
    run_id: str
    job_key: JobKey
    status: RunStatus
    started_at: Instant | None
    elapsed_ms: DurationMs | None


# 자원 화면(§4.7). 원천 장애는 null, 확인한 빈 결과는 빈 목록이다.
Metric = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0)]


class OpsDisk(_Model):
    avail_bytes: Count | None = None
    mount: str
    used_bytes: Count | None
    total_bytes: Count | None


class OpsPressure(_Model):
    """커널의 10초 이동평균과 수집기 누적 초의 2분 변화율을 구분한다."""

    cpu_some_avg10: Metric | None = None
    mem_some_avg10: Metric | None = None
    io_some_avg10: Metric | None = None
    io_full_avg10: Metric | None = None
    cpu_some_pct_2m: Metric | None = None
    mem_some_pct_2m: Metric | None = None
    io_some_pct_2m: Metric | None = None
    io_full_pct_2m: Metric | None = None


class OpsHost(_Model):
    host: str
    cpu_pct: Metric | None
    load1: Metric | None
    cpu_count: Count | None = None
    mem_used_bytes: Count | None
    mem_total_bytes: Count | None
    psi: OpsPressure | None
    disks: list[OpsDisk] | None
    sampled_at: Instant
    source: Literal["prometheus"] = "prometheus"


class OpsContainer(_Model):
    sampled: bool = True
    shared_network: bool = False
    name: str
    container_id: str | None = None
    image: str | None = None
    service: str | None = None
    status_text: str | None = None
    host: str
    cpu_pct: Metric | None
    mem_bytes: Count | None
    mem_limit_bytes: Count | None
    net_rx_bps: Metric | None
    net_tx_bps: Metric | None
    state: str | None
    health: str | None


ResourceScope = Literal["app", "instance", "unknown"]


class OpsConcurrency(_Model):
    scope: ResourceScope = "unknown"
    kind: Literal["pool", "tag", "unknown"] = "unknown"
    key: str
    slots: Count | None
    active: Count
    pending_steps: Count


class OpsRunQueue(_Model):
    counts_scope: ResourceScope = "unknown"
    limit_scope: ResourceScope = "unknown"
    queued: Count | None
    in_progress: Count | None
    max_concurrent: Count | None


class OpsTransaction(_Model):
    pid: Count
    xact_age_ms: Count
    state: str | None
    application_name: str | None
    query_fingerprint: str | None


class OpsDeadTuples(_Model):
    table: str
    n_dead_tup: Count
    last_autovacuum: Instant | None


class OpsDatabase(_Model):
    long_transactions: list[OpsTransaction]
    lock_waits: Count = Field(description="현재 DB에서 잠금을 기다리는 고유 세션 수")
    dead_tuple_top: list[OpsDeadTuples]
    size_bytes: Count


class OpsValkey(_Model):
    used_memory: Count | None
    connected_clients: Count | None


class OpsResources(_Model):
    """GET {ops}/resources의 data. 제공하는 원천은 meta.sources에 선언한다."""

    hosts: list[OpsHost] | None
    containers: list[OpsContainer] | None
    concurrency: list[OpsConcurrency] | None
    run_queue: OpsRunQueue | None
    db: OpsDatabase | None
    valkey: OpsValkey | None


class OpsOverviewHost(_Model):
    host: str
    cpu_pct: float | None
    mem_used_bytes: int | None
    mem_total_bytes: int | None
    io_some_avg10: float | None
    sampled_at: Instant | None


class OpsOverviewAction(_Model):
    action_id: str
    action: str
    target: OpsActionTarget
    result: ActionResult
    actor: str
    at: Instant


class OpsOverviewSignature(_Model):
    """개요 미리보기용 실패 서명(`OpsFailureSignature`의 부분)."""

    signature: str
    job_keys: list[JobKey]
    count_24h: int = Field(ge=0)
    last_seen_at: Instant
    state: AlertState


class OpsOverviewDataset(_Model):
    dataset_key: str
    label: str
    state: FreshnessState


class OpsOverviewSignatures(_Model):
    count: int = Field(ge=0)
    items: list[OpsOverviewSignature]


class OpsOverviewRuns(_Model):
    count: int = Field(ge=0)
    items: list[OpsOverviewRun]


class OpsOverviewDatasets(_Model):
    count: int = Field(ge=0)
    items: list[OpsOverviewDataset]


OverviewCardKey = Literal[
    "open_signatures", "running_runs", "stalled_runs", "sla_exceeded_datasets", "dependencies",
    "host_pressure", "recent_actions",
]


class OpsOverviewData(_Model):
    """`GET {ops}/overview`의 `data`. 앱이 주는 카드는 `provided`가 밝힌다.

    - `provided`에 없는 카드: 그리지 않는다(원천 없음 — §4.7 없음 ≠ 확인 불가).
    - `provided`에 있는데 값이 null: 이번 조회에서 확인하지 못했다(그 카드만 "확인 불가").
    - 값: 정상. `items`는 미리보기 상위 몇 건, `count`가 전체 수다."""

    provided: list[OverviewCardKey]
    open_signatures: OpsOverviewSignatures | None = None
    running_runs: OpsOverviewRuns | None = None
    stalled_runs: OpsOverviewRuns | None = None
    sla_exceeded_datasets: OpsOverviewDatasets | None = None
    dependencies: list[OpsDependencyStatus] | None = None
    host_pressure: list[OpsOverviewHost] | None = None
    recent_actions: list[OpsOverviewAction] | None = None


# 작업 단위·상태 패널(parity G7·G9) ------------------------------------------------
WorkItemStatus = Literal["queued", "running", "canceling", "done", "failed", "cancelled"]


class OpsProgress(_Model):
    ratio: float | None = Field(default=None, ge=0, le=1)
    stage: str | None = None


class OpsWorkItemRun(_Model):
    run_id: str
    status: RunStatus | None


class OpsWorkItemError(_Model):
    code: ErrorCode | None
    message: ShortText | None = None


class OpsCancellation(_Model):
    """작업 취소 상태. `failed_members`·`failed_runs`는 취소하지 못한 구성원 키·Dagster run id다."""

    state: Literal["requested", "in_progress", "done", "failed"]
    reason: str | None = None
    unresolved: int = Field(default=0, ge=0)
    retryable: bool = False
    error: OpsWorkItemError | None = None
    warnings: list[str] = Field(default_factory=list)
    failed_members: list[str] = Field(default_factory=list)
    failed_runs: list[str] = Field(default_factory=list)


class OpsWorkItem(_Model):
    """Dagster run 위에 앱이 묶는 작업 단위(갱신 요청·import job·crawl run 등, parity §3.2).

    `kind`는 앱 범주, `(kind, item_id)`가 앱 안에서 유일하다. `run`은 대표 Dagster run."""

    kind: str
    item_id: str
    label: str | None = None
    status: WorkItemStatus
    created_at: Instant
    started_at: Instant | None = None
    finished_at: Instant | None = None
    actor: str | None = None
    priority: int | None = None
    progress: OpsProgress | None = None
    dimensions: list[OpsDimension] = Field(default_factory=list)
    summary: str | None = None
    run: OpsWorkItemRun | None = None
    parent: OpsWorkItemRef | None = None
    error: OpsWorkItemError | None = None
    cancellation: OpsCancellation | None = None
    allowed_actions: list[OpsAllowedAction] = Field(default_factory=list)


class OpsWorkItemList(_Model):
    """`GET {ops}/work-items`의 `data`(cursor는 `meta.page`)."""

    items: list[OpsWorkItem]


class OpsWorkItemMember(_Model):
    key: str
    label: str
    status: str
    run_id: str | None = None
    error: OpsWorkItemError | None = None


class OpsWorkItemRelation(_Model):
    """연결된 항목.

    `relation`은 `parent`·`child`·`projected`·`batch`·`request`·`run` 등(열린 값)."""

    relation: str
    kind: str
    id: str
    label: str | None = None


class OpsWorkItemDetail(_Model):
    """`GET {ops}/work-items/{kind}/{item_id}`의 `data`. 이벤트 다음 쪽은 `.../events?cursor=`."""

    item: OpsWorkItem
    members: list[OpsWorkItemMember] = Field(default_factory=list)
    related: list[OpsWorkItemRelation] = Field(default_factory=list)
    payload: dict[str, Any] | None = None
    events: list[OpsRunEvent] = Field(default_factory=list)
    events_next_cursor: str | None = None


class OpsWorkItemEvents(_Model):
    """`GET {ops}/work-items/{kind}/{item_id}/events`의 `data`(cursor는 `meta.page`)."""

    items: list[OpsRunEvent]


class OpsPanelMetric(_Model):
    key: str
    label: str
    value: float | None
    unit: str | None = None
    tone: Literal["neutral", "info", "success", "warning", "destructive"] | None = None


class OpsStatusPanel(_Model):
    """앱 정의 상태 패널(outbox·보존 dry-run·큐 센서 등, parity G9). 값·임계는 앱이 정한다."""

    key: str
    label: str
    state: Literal["ok", "warning", "error", "unknown"]
    checked_at: Instant | None
    metrics: list[OpsPanelMetric] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    details: dict[str, Any] | None = None


class OpsStatusPanelList(_Model):
    """`GET {ops}/panels`의 `data`."""

    items: list[OpsStatusPanel]


OpsDatasetDetail.model_rebuild()


# 수집 화면(`docs/architecture/schedule-settings.md` §10) -------------------------
class OpsCronView(_Model):
    """화면에 보일 주기. `text`를 크게, `notes`(다른 계절, 실제 실행 시각)를 아래 줄에 적는다."""

    cron: str
    text: str
    notes: list[str]


class OpsRecommendedCron(OpsCronView):
    reason: str
    decided_by_owner: bool


CollectionLinkState = Literal["url", "not_required", "to_confirm", "none"]


class OpsCollectionLink(_Model):
    state: CollectionLinkState
    url: str | None


class OpsCollectionQuota(_Model):
    state: Literal["known", "not_required", "to_confirm", "none"]
    daily_limit: int | None
    daily_share: int | None


class OpsCollectionAbout(_Model):
    """수집 설명. 정본은 앱의 `CollectionSpec`이다."""

    source: str | None
    source_update: str | None
    terms: str | None
    to_confirm: list[str]
    apply: OpsCollectionLink
    docs: OpsCollectionLink
    quota: OpsCollectionQuota


class OpsCollectionEdit(_Model):
    editable: list[Literal["interval", "time", "switch"]]
    locked_reason: str | None
    min_interval_seconds: int | None
    max_interval_seconds: int | None


class OpsCollectionRun(_Model):
    run_id: str
    status: str
    started_at: Instant | None
    seconds: float | None


class OpsCollectionLoad(_Model):
    """실행 하나가 쓴 자원. DB 값은 이 실행의 연결만 센 추정이다."""

    run_id: str
    started_at: Instant
    seconds: float
    cpu_seconds: float
    peak_rss_bytes: int
    read_bytes: int
    write_bytes: int
    db_active_seconds: float
    db_lock_seconds: float
    db_read_bytes: int
    db_wal_bytes: int
    unusual: list[str]
    """평소보다 큰 칸의 이름."""
    together: int | None = None
    """같은 때 함께 돈 모든 앱의 수집 수(자신 포함). 상세의 최근 15번에만 있다."""


class OpsCollectionUsual(_Model):
    field: str
    typical: float
    high: float


CollectionCadence = Literal["retry", "resume", "check"]


class OpsCollectionCrowd(_Model):
    """많이 겹치는 회차. 가장 많이 겹치는 회차의 수와 상대를 적는다."""

    at: list[str]
    """회차의 시각(`HH:MM`)."""
    together: int
    """가장 많을 때 함께 도는 수집 수(자신 포함)."""
    others: list[str]
    """그때 함께 도는 수집의 이름."""


class OpsCollectionOften(_Model):
    """지난 실행 기록으로 본, 많이 겹치는 날의 빈도. 살펴보는 7일 안에 도는 날만 센다."""

    text: str | None
    """`이틀에 한 번쯤`처럼 적는다. 드물거나 `runs`가 `needed`보다 적으면 null이다."""
    runs: int
    """계산에 쓴 이 수집의 성공 기록 수."""
    needed: int
    """빈도를 말하는 데 필요한 기록 수. 모자라면 겹침은 평소 시간으로만 계산한 값이다."""


class OpsCollectionTargets(_Model):
    """감지기로 도는 수집의 간격과 대상 요약. 정본은 앱이고 여기서는 읽기만 한다."""

    count: int | None
    """켜진 대상의 수. 앱이 읽지 못했거나 대상을 세지 않는 수집이면 null이다."""
    due: int | None
    """이미 확인할 때가 된 대상의 수."""
    min_interval_seconds: int | None
    max_interval_seconds: int | None
    next_check_at: Instant | None
    """아직 때가 되지 않은 대상 가운데 가장 이른 확인 시각."""
    interval_seconds: int | None = None
    """간격이 하나로 정해진 수집의 간격. 대상마다 다르면 null이다."""
    none_reason: str | None = None
    """대상이 없는 까닭. "대상 없음" 대신 보인다."""


class OpsLoopRun(_Model):
    """앱의 프로세스 안에서 돈 수집 하나. Dagster 실행이 아니라 번호와 링크가 없다."""

    started_at: Instant
    seconds: float | None
    result: Literal["success", "failure", "skipped", "running"]
    note: str | None
    """실패하거나 건너뛴 까닭."""


class OpsCollectionLoop(_Model):
    """앱의 프로세스 안에서 도는 수집의 간격과 호출 수. 여기서는 읽기만 한다."""

    interval_seconds: int
    last: OpsLoopRun | None
    """가장 최근 실행. 앱의 기록을 읽지 못했으면 null이고 `problem`에 까닭이 있다."""
    calls_today: int | None
    calls_limit: int | None
    """앱이 정한 하루 호출 상한."""


class OpsCollection(_Model):
    schedule: str
    """일정의 이름. 감지기나 앱의 반복 작업으로 도는 수집은 앱이 정한 수집의 이름이다."""
    label: str
    kind: str
    kind_label: str
    provides: str
    current: OpsCronView
    default: OpsCronView
    recommended: OpsRecommendedCron
    matches_recommended: bool
    seasonal: bool
    cadence: CollectionCadence | None
    enabled: bool | None
    """일정이 켜져 있는지. Dagster를 읽지 못하면 null이다."""
    next_run_at: Instant | None
    next_run_may_skip: bool
    next_run_missing: Literal["not_registered", "unread"] | None = None
    """다음 실행을 모르는 까닭. `not_registered`는 Dagster에 없는 일정이고, `unread`는 Dagster나
    앱의 코드 위치를 지금 읽지 못한 때다. 꺼 두었거나 다음 실행을 알면 null이다."""
    last_run: OpsCollectionRun | None
    last_load: OpsCollectionLoad | None
    """끝까지 잰 가장 최근 실행. `last_run`보다 앞선 실행일 수 있다."""
    last_run_unmeasured: Literal["too_short", "missed"] | None = None
    """`last_run`에 부하 기록이 없는 까닭. `too_short`는 짧아서 재지 못한 보통의 경우이고,
    `missed`는 충분히 길었고 성공했는데 기록이 없는 경우다. 기록이 있거나
    아직 말할 수 없으면 null이다."""
    crowded_runs: int | None
    """실행되는 날 하루에 많이 겹치는 회차 수. 아직 계산하고 있거나 계산할 수 없으면 null이다."""
    overlap_pending: bool = False
    """겹침을 아직 계산하고 있거나, 일정이나 최근 실행을 아직 읽고 있다. 조금 뒤에 다시 읽으면 값이
    있다. 계산할 수 없어서 null인 때는 거짓이다."""
    crowd: OpsCollectionCrowd | None
    """많이 겹치는 회차가 없거나 계산할 수 없으면 null이다."""
    often: OpsCollectionOften | None = None
    """겹침을 계산할 수 없으면 null이다."""
    targets: OpsCollectionTargets | None = None
    """감지기로 도는 수집에만 있다. 이런 수집은 주기를 바꿀 수 없고 다음 회차가 없다."""
    loop: OpsCollectionLoop | None = None
    """앱의 프로세스 안에서 도는 수집에만 있다. `last_run`과 부하, 겹침은 늘 null이다."""
    recent_together: int | None
    """최근 사흘에 실제로 가장 많이 함께 돈 수(자신 포함). 아직 모르면 null이다."""
    recent_together_pending: bool = False
    """`recent_together`를 아직 세고 있다. 읽지 못해서 null인 때는 거짓이다."""
    edit: OpsCollectionEdit
    revision: int
    applied: bool
    """저장한 주기가 실제 일정에 반영됐는지."""
    problem: str | None
    """갱신 정책이 막았거나 저장한 값을 쓸 수 없는 이유."""
    allowed_actions: list[OpsAllowedAction]


class OpsCollectionList(_Model):
    """`GET {ops}/collections`의 `data`."""

    items: list[OpsCollection]


class OpsCollectionChange(_Model):
    at: Instant
    actor: str
    """바꾼 사람의 계정 이름. 이름을 남기지 않은 옛 기록은 동작 기록의 주체다."""
    reason: str | None
    before: str | None
    after: str | None
    applied: bool | None
    overlap: Literal["pending", "failed"] | None = None
    """겹침을 다 세기 전에(``pending``) 또는 세지 못한 채(``failed``) 저장했다. 겹치지 않았다는 뜻이
    아니다."""


class OpsCollectionDetail(_Model):
    """`GET {ops}/collections/{schedule}`의 `data`."""

    collection: OpsCollection
    about: OpsCollectionAbout
    calls_yesterday: int | None
    recommended_crowded_runs: int | None
    recommended_pending: bool = False
    """`recommended_crowded_runs`를 아직 세고 있다. 화면이 다시 읽는다."""
    loads: list[OpsCollectionLoad]
    usual: list[OpsCollectionUsual]
    changes: list[OpsCollectionChange]
    loop_runs: list[OpsLoopRun] = Field(default_factory=list)
    """앱의 프로세스 안에서 도는 수집의 최근 실행. 새것부터 30개까지다."""


class OpsTimelineRun(_Model):
    start: Instant
    may_skip: bool
    """이미 받았거나 조건이 맞지 않으면 건너뛰는 회차."""


class OpsTimelineRow(_Model):
    app: str
    own: bool
    schedule: str
    label: str
    seasonal: bool
    cadence: CollectionCadence | None
    typical_seconds: float
    long_seconds: float
    runs: list[OpsTimelineRun]
    next_run_at: Instant | None
    """그날 실행이 없을 때의 다음 실행."""


class OpsTimelineLoop(_Model):
    """앱의 프로세스 안에서 도는 수집. Dagster의 자리를 쓰지 않아 겹침에 세지 않는다."""

    schedule: str
    label: str
    interval_seconds: int
    enabled: bool | None


class OpsTimelineCount(_Model):
    start: Instant
    end: Instant
    count: int


class OpsCollectionTimeline(_Model):
    """`GET {ops}/collections/timeline`의 `data`. 하루(00~24시)다."""

    start: Instant
    end: Instant
    now: Instant
    crowd_limit: int | None
    """이 수 이상이 1분 넘게 함께 돌면 많이 겹치는 것이다. 읽지 못하면 null이다."""
    recent_max: int | None
    """최근 사흘에 실제로 가장 많이 함께 돈 수. 아직 모르면 null이다."""
    rows: list[OpsTimelineRow]
    counts: list[OpsTimelineCount]
    missing: list[str]
    """시간대가 다르거나 주기를 읽지 못해 넣지 못한 일정."""
    loops: list[OpsTimelineLoop] = Field(default_factory=list)
    """하루 내내 같은 간격으로 도는 수집. 회차를 하나씩 적지 않는다."""


class OpsScheduleIssue(_Model):
    code: ErrorCode
    message: str


class OpsPreviewSide(_Model):
    view: OpsCronView
    runs_per_day: int
    """정기로 도는 회차. 조건이 맞을 때만 도는 회차는 세지 않는다."""
    calls_per_day: int | None
    crowded: list[str]
    """7일 안에 많이 겹치는 회차. 돌 때마다 그러면 `HH:MM`, 아니면 `12월 28일(월) HH:MM`."""
    often: OpsCollectionOften | None = None
    next_run_at: Instant | None


class OpsCollectionPreview(_Model):
    """`GET {ops}/collections/{schedule}/preview`의 `data`. 아무것도 바꾸지 않는다."""

    before: OpsPreviewSide
    after: OpsPreviewSide | None
    """주기를 해석할 수 없으면 null이다."""
    daily_share: int | None
    blockers: list[OpsScheduleIssue]
    warnings: list[OpsScheduleIssue]
    timeline: OpsCollectionTimeline | None
    timeline_before: OpsTimelineRow | None
    day_reason: Literal["crowded", "not_today"] | None = None
    """`timeline`이 오늘이 아닌 날을 그린 이유. 많이 겹치는 날이거나, 오늘 하루 돌지 않는다."""
    overlap: Literal["done", "pending", "failed"] = "done"
    """``pending``이면 겹침을 아직 세고 있어 화면이 다시 읽는다. ``failed``면 세지 못했다. 둘 다
    겹치지 않는다는 뜻이 아니고, 막는 이유와 시각은 맞는 값이다. `blockers`가 있으면 겹침을 세지
    않고 ``done``으로 답하며 `often`은 null이다."""
    revision: int


class OpsLiveRunLoad(_Model):
    cpu_cores: float
    rss_bytes: int
    read_per_second: float
    write_per_second: float
    db_sessions: int
    db_active: int
    db_waiting: int


class OpsLiveRun(_Model):
    run_id: str
    app: str
    own: bool
    schedule: str | None
    label: str
    started_at: Instant | None
    typical_seconds: float | None
    long_seconds: float | None
    load: OpsLiveRunLoad | None
    """다른 앱의 실행이거나 아직 재지 못했으면 null이다."""


class OpsLiveServer(_Model):
    cpu_pct: Metric | None
    cpu_count: Count | None
    mem_used_bytes: Count | None
    mem_total_bytes: Count | None
    io_wait_pct: Metric | None


class OpsLiveDatabase(_Model):
    active: int
    waiting: int


class OpsCollectionLive(_Model):
    """`GET {ops}/collections/live`의 `data`. `server`는 서버 전체, `db`는 이 앱의 DB다."""

    server: OpsLiveServer | None
    db: OpsLiveDatabase | None
    runs: list[OpsLiveRun]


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
    OpsDisconnectMessage,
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
    OpsDagsterCatalog,
    OpsRunDetail,
    OpsStallEstimate,
    OpsRunEvent,
    OpsFailureList,
    OpsScheduleList,
    OpsDatasetList,
    OpsJobDetail,
    OpsRunListItem,
    OpsOverviewData,
    OpsResources,
    OpsActionResolution,
    OpsActionHistory,
    OpsDatasetDetail,
    OpsWorkItemList,
    OpsWorkItemDetail,
    OpsWorkItemEvents,
    OpsStatusPanelList,
    OpsCollectionList,
    OpsCollectionDetail,
    OpsCollectionTimeline,
    OpsCollectionPreview,
    OpsCollectionLive,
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
