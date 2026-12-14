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

    모양은 `OpsSourceStatus`와 같다(상속 — 두 곳에서 따로 바뀌지 않게). `status`는 §2.3 `source`
    domain이다 — 확인하지 못했거나 오래된 값은 `ok`가 아니다."""



# 파이프라인 화면(설계 §4.4~§4.8a·§3.2) -----------------------------------------------
# ui `ops-contract-pipeline.ts`가 임시로 갖던 모양을 정본으로 옮겼다(이름 그대로). 설계 JSON에
# 없던 개요·job 상세·실행 이벤트도 여기가 정본이다.
RunStatus = Literal[
    "QUEUED", "NOT_STARTED", "STARTING", "STARTED", "CANCELING", "SUCCESS", "FAILURE", "CANCELED"
]
StepStatus = Literal["PENDING", "RUNNING", "RETRYING", "SUCCEEDED", "FAILED", "SKIPPED"]
ScheduleStatus = Literal["RUNNING", "STOPPED"]
FreshnessState = Literal["fresh", "due", "stale", "failing", "unknown"]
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


class OpsCatalogJob(_Model):
    job_key: JobKey
    name: str
    label: str | None = None
    last_runs: list[OpsRunStripItem]
    stats_7d: OpsJobStats7d
    next_run_at: Instant | None
    schedule_names: list[str]
    open_signatures: int = Field(ge=0)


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
    message: str | None = Field(default=None, max_length=300)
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
    """마지막 tick. `status`는 Dagster tick 상태(`SUCCESS`·`FAILURE`·`SKIPPED`·`STARTED`)."""

    status: str
    at: Instant | None
    run_id: str | None
    error_code: ErrorCode | None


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


class OpsDatasetActual(_Model):
    last_success_at: Instant | None
    last_attempt_at: Instant | None
    observed_interval_p50_ms: DurationMs | None


class OpsDatasetCompleteness(_Model):
    ratio: float = Field(ge=0, le=1)
    quarantined_rows: int = Field(ge=0)


class OpsDatasetItem(_Model):
    """데이터셋 하나(§4.8a). 실제 갱신·미리보기(`dry_run: true`)는 각자 `allowed_actions` 항목."""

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


class OpsDatasetList(_Model):
    """`GET {ops}/datasets`의 `data`."""

    items: list[OpsDatasetItem]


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
