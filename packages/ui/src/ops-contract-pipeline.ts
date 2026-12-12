// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 파이프라인 쪽 운영 화면(개요·카탈로그·job·실행·실패 알림·스케줄·데이터셋)의 payload 타입.
// 설계 docs/architecture/ops-console.md §4.4~§4.8a의 JSON을 snake_case 그대로 옮긴다.
// 정본은 Python `kortravelcommon.ops.models`(§12)이며, 그 모델이 생기면 ops-contract.gen.ts처럼 JSON Schema에서
// 생성하는 파일로 옮긴다(후속). 설계 JSON에 없는 모양(개요·job 상세·실행 이벤트)은 이 파일이 임시 정본이고
// 각 타입 주석에 "설계 미정"으로 표시한다.
import type { OpsActionTarget, OpsAllowedAction } from "./ops-contract.gen.js";

/** ISO 8601, `+09:00` offset(M7). */
export type OpsInstant = string;
/** 정수 밀리초. */
export type OpsDurationMs = number;
/** `<code_location>:<job_name>`(앱 안에서 유일). */
export type OpsJobKey = string;

export type OpsRunStatus =
  | "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
export type OpsStepStatus = "PENDING" | "RUNNING" | "RETRYING" | "SUCCEEDED" | "FAILED" | "SKIPPED";
export type OpsScheduleStatus = "RUNNING" | "STOPPED";
export type OpsFreshnessState = "fresh" | "due" | "stale" | "failing" | "unknown";
export type OpsAlertState = "open" | "acked" | "muted" | "resolved";
/** §2.3 `delivery` domain. `pending`은 §8 전달 기록 값이며 레지스트리에는 없다(설계 미정). */
export type OpsDeliveryStatus = "sent" | "failed" | "suppressed" | "disabled" | "pending";
/** 로그 수준 5단계(§2.2). */
export type OpsRunEventLevel = "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";

// ── §4.4 Dagster 카탈로그 ────────────────────────────────────────────────

/** 최근 실행 띠 한 칸. */
export type OpsRunStripItem = {
  run_id: string;
  status: OpsRunStatus;
  started_at: OpsInstant | null;
  duration_ms: OpsDurationMs | null;
  /** 원천 버전(§5.5·§5.6 — 실시간 이벤트와 스냅샷 중 새 것을 고른다). */
  src_ver?: string | null;
};

export type OpsJobStats7d = {
  runs: number;
  /** 0~1. 실행이 없으면 null. */
  success_rate: number | null;
  avg_ms: OpsDurationMs | null;
  p95_ms: OpsDurationMs | null;
};

export type OpsCatalogJob = {
  job_key: OpsJobKey;
  name: string;
  label?: string | null;
  /** 최근 20회, 오래된 → 최신. */
  last_runs: OpsRunStripItem[];
  stats_7d: OpsJobStats7d;
  next_run_at: OpsInstant | null;
  schedule_names: string[];
  open_signatures: number;
};

export type OpsCodeLocation = {
  name: string;
  /** Dagster 코드 위치 로드 상태(`LOADED`·`LOADING` 등). */
  load_status: string;
  error_code: string | null;
  updated_at: OpsInstant | null;
  jobs: OpsCatalogJob[];
  asset_count: number;
  schedule_count: number;
  sensor_count: number;
  assets_stale: number | null;
};

/** `GET {ops}/dagster/catalog`의 `data`. */
export type OpsDagsterCatalog = { locations: OpsCodeLocation[] };

// ── §4.5 실행 상세 ───────────────────────────────────────────────────────

/** 트리거 종류. 설계는 schedule·sensor·수동·재실행을 든다. */
export type OpsRunTrigger = { kind: "schedule" | "sensor" | "manual" | "reexecution" | (string & {}); name?: string | null };

export type OpsRunProcess = { container: string | null; pid: number | null; host: string | null };

export type OpsRun = {
  run_id: string;
  job_key: OpsJobKey;
  status: OpsRunStatus;
  created_at: OpsInstant | null;
  started_at: OpsInstant | null;
  ended_at: OpsInstant | null;
  elapsed_ms: OpsDurationMs | null;
  max_runtime_ms: OpsDurationMs | null;
  trigger: OpsRunTrigger | null;
  parent_run_id: string | null;
  root_run_id: string | null;
  attempt: number | null;
  tags: Record<string, string>;
  process: OpsRunProcess | null;
  /** 원천 버전(§5.5·§5.6). */
  src_ver?: string | null;
};

export type OpsStepAttempt = {
  n: number;
  started_at: OpsInstant | null;
  ended_at: OpsInstant | null;
  status: OpsStepStatus;
  error_class?: string | null;
};

export type OpsStep = {
  step_key: string;
  status: OpsStepStatus;
  started_at: OpsInstant | null;
  ended_at: OpsInstant | null;
  attempts: OpsStepAttempt[];
  /** 원천 버전(§5.5·§5.6). */
  src_ver?: string | null;
};

/** 실행 상세에 실린 정체 요약. 원인 추정은 `GET .../stall`(`OpsStallEstimate`). */
export type OpsRunStallSummary = {
  suspected: boolean;
  /** 판정 기준(`max_runtime`·`no_events` 등). */
  basis: string;
  threshold_ms: OpsDurationMs | null;
};

/** 원인 사슬 고리. 바깥(run) → 안(upstream) 순서. */
export type OpsFailureChainRun = { level: "run"; code: string; at: OpsInstant | null };
export type OpsFailureChainStep = { level: "step"; step_key: string; attempt: number | null; at: OpsInstant | null };
export type OpsFailureChainException = {
  level: "exception";
  class: string;
  /** 가린 원문 1줄(300자 상한). `ops:logs`가 없으면 응답에서 빠진다(§10.1). */
  message?: string | null;
  app_frame?: string | null;
  sqlstate?: string | null;
};
export type OpsFailureChainUpstream = {
  level: "upstream";
  call_id: string;
  target: string;
  operation?: string | null;
  status: number | null;
  result_code?: string | null;
  quota_state?: string | null;
};
export type OpsFailureChainLink =
  | OpsFailureChainRun | OpsFailureChainStep | OpsFailureChainException | OpsFailureChainUpstream;

export type OpsRunFailure = { reason: string; chain: OpsFailureChainLink[] };

/** `GET {ops}/dagster/runs/{run_id}`의 `data`. */
export type OpsRunDetail = {
  run: OpsRun;
  steps: OpsStep[];
  stall: OpsRunStallSummary | null;
  failure: OpsRunFailure | null;
  signature: string | null;
  same_signature_count_30d: number | null;
  event_cursor: string | null;
  allowed_actions: OpsAllowedAction[];
};

export type OpsStallEstimateCode =
  | "LOCK_WAIT" | "IDLE_IN_TX" | "DB_ACTIVE" | "UPSTREAM_WAIT" | "CPU_BOUND" | "NO_PROCESS" | "SLOT_WAIT" | "UNKNOWN";

export type OpsStallPgActivityEvidence = {
  kind: "pg_activity";
  pid: number;
  state: string | null;
  wait_event_type: string | null;
  wait_event: string | null;
  blocked_by: number[];
  xact_age_ms: OpsDurationMs | null;
  query_fingerprint: string | null;
};
export type OpsStallLastEventEvidence = {
  kind: "last_event";
  at: OpsInstant | null;
  age_ms: OpsDurationMs | null;
  step_key: string | null;
};
export type OpsStallEvidence = OpsStallPgActivityEvidence | OpsStallLastEventEvidence;

/** `GET {ops}/dagster/runs/{run_id}/stall`의 `data`(요청 시점 계산, §7.3). */
export type OpsStallEstimate = {
  suspected: boolean;
  estimate: OpsStallEstimateCode | null;
  confidence: "high" | "medium" | "low" | null;
  evidence: OpsStallEvidence[];
};

/**
 * `GET {ops}/dagster/runs/{run_id}/events` 항목. 설계 미정 — §4.1은 질의 매개변수만 정하므로 §4.8 로그 레코드의
 * 부분집합(`log_id`·`at`·`level`·`event`·`message`)에 `step_key`를 더한 모양으로 둔다.
 */
export type OpsRunEvent = {
  log_id: string;
  at: OpsInstant;
  level: OpsRunEventLevel;
  step_key: string | null;
  /** Dagster 이벤트 형식(`STEP_FAILURE` 등). 식별자로만 보인다. */
  event: string;
  /** 가린 원문(2 KiB 상한). 없을 수 있다. */
  message?: string | null;
};

// ── §4.6 실패 서명 ───────────────────────────────────────────────────────

export type OpsFailureAck = { by: string; at: OpsInstant; memo?: string | null };

export type OpsAlertDelivery = {
  channel: string;
  status: OpsDeliveryStatus;
  at: OpsInstant | null;
  error_code: string | null;
};

export type OpsFailureSignature = {
  signature: string;
  state: OpsAlertState;
  job_keys: OpsJobKey[];
  reason: string;
  step_key: string | null;
  error_class: string | null;
  sqlstate: string | null;
  upstream: string | null;
  first_seen_at: OpsInstant;
  last_seen_at: OpsInstant;
  count_24h: number;
  count_total: number;
  last_run_id: string | null;
  /** 가린 대표 message. `ops:logs`가 없으면 빠진다(§10.1). */
  sample_message?: string | null;
  ack: OpsFailureAck | null;
  mute_until: OpsInstant | null;
  delivery: OpsAlertDelivery | null;
  allowed_actions: OpsAllowedAction[];
};

/** `GET {ops}/failures`의 `data`(cursor는 `meta.page`). */
export type OpsFailureList = { items: OpsFailureSignature[] };

// ── §4.8a 스케줄·센서 ───────────────────────────────────────────────────

export type OpsScheduleHold = {
  kind: "freeze" | "rotation" | (string & {});
  reason_code: string;
  since: OpsInstant | null;
  until: OpsInstant | null;
  /** 앱 hold 원천(`x.map.freeze` 등). */
  source: string;
};

/** 마지막 tick. `status`는 Dagster tick 상태(`SUCCESS`·`FAILURE`·`SKIPPED`·`STARTED`). */
export type OpsTickSummary = {
  status: string;
  at: OpsInstant | null;
  run_id: string | null;
  error_code: string | null;
};

export type OpsScheduleItem = {
  name: string;
  kind: "schedule" | "sensor";
  job_key: OpsJobKey | null;
  /** 코드 위치. 설계 §4.8a 예시에는 없지만 job이 없는 센서도 위치로 구별하도록 둔다(없으면 `job_key` 접두). */
  code_location?: string | null;
  status: OpsScheduleStatus;
  default_status: OpsScheduleStatus | null;
  cron?: string | null;
  timezone?: string | null;
  flags: { override: boolean; overdue: boolean };
  holds: OpsScheduleHold[];
  last_tick: OpsTickSummary | null;
  next_tick_at: OpsInstant | null;
  src_ver: string;
  allowed_actions: OpsAllowedAction[];
};

/** `GET {ops}/dagster/schedules`의 `data`. */
export type OpsScheduleList = { items: OpsScheduleItem[] };

// ── §4.8a 데이터셋 ──────────────────────────────────────────────────────

export type OpsDatasetItem = {
  dataset_key: string;
  label: string;
  state: OpsFreshnessState;
  flags: { quarantined: boolean; cooldown: boolean; quota_exhausted: boolean };
  policy: { revision: number; expected_interval_ms: OpsDurationMs | null; sla_ms: OpsDurationMs | null };
  actual: { last_success_at: OpsInstant | null; last_attempt_at: OpsInstant | null; observed_interval_p50_ms: OpsDurationMs | null };
  consecutive_failures: number;
  cooldown_until: OpsInstant | null;
  quota: { used: number; limit: number; resets_at: OpsInstant | null } | null;
  completeness: { ratio: number; quarantined_rows: number } | null;
  /**
   * 실제 갱신(`dataset.refresh`)과 미리보기(같은 동작 + `dry_run: true`)는 각자 항목으로 오고 각자 tier·비활성 이유를 갖는다
   * (§4.9). 미리보기 항목이 없으면 미리보기 버튼을 그리지 않는다.
   */
  allowed_actions: OpsAllowedAction[];
};

/** `GET {ops}/datasets`의 `data`. */
export type OpsDatasetList = { items: OpsDatasetItem[] };

// ── job 상세(설계 미정 — §3.2 구성 요소를 모양으로 옮김) ─────────────────

export type OpsJobRetryPolicy = { max_retries: number; delay_ms: OpsDurationMs | null; backoff?: string | null };

export type OpsJobPolicy = {
  concurrency_key: string | null;
  tags: Record<string, string>;
  max_runtime_ms: OpsDurationMs | null;
  retry: OpsJobRetryPolicy | null;
  schedules: Array<{ name: string; cron: string | null; timezone: string | null; status: OpsScheduleStatus }>;
};

export type OpsJobDurationPoint = {
  run_id: string;
  started_at: OpsInstant | null;
  duration_ms: OpsDurationMs | null;
  status: OpsRunStatus;
};

/** 실패 원인 분포(서명별). */
export type OpsJobFailureCause = {
  signature: string;
  count: number;
  state?: OpsAlertState | null;
  error_class?: string | null;
  step_key?: string | null;
  last_seen_at?: OpsInstant | null;
};

/**
 * 실행별 최대 자원 사용(§6.1 `ops_run_summary`). job 상세의 `resource_usage_provided`가 거짓(기본)이면 원천 미제공이라
 * 구역을 그리지 않고, 참인데 `resource_usage`가 null이면 확인 불가다.
 */
export type OpsJobResourcePoint = {
  run_id: string;
  started_at: OpsInstant | null;
  /** 코어당 비율(100 = 한 코어 포화). */
  max_cpu_pct_per_core: number | null;
  max_rss_bytes: number | null;
};

/** `GET {ops}/dagster/jobs/{job_key}`의 `data`. 실행 이력은 `GET {ops}/dagster/runs?job_key=`(`OpsRunListItem`). */
export type OpsJobDetail = {
  job_key: OpsJobKey;
  name: string;
  label?: string | null;
  description?: string | null;
  location: string;
  policy: OpsJobPolicy;
  stats_7d: OpsJobStats7d | null;
  duration_trend: OpsJobDurationPoint[];
  /** 상위 몇 개만 실릴 수 있다. 비율의 분모는 `failure_total`(같은 기간 전체 실패 수)이며, 없으면 비율을 보이지 않는다. */
  failure_causes: OpsJobFailureCause[];
  failure_total?: number | null;
  trigger_distribution: Array<{ kind: OpsRunTrigger["kind"]; count: number }>;
  resource_usage_provided?: boolean;
  resource_usage?: OpsJobResourcePoint[] | null;
  assets: Array<{ asset_key: string; stale?: boolean | null }>;
  allowed_actions: OpsAllowedAction[];
};

/** `GET {ops}/dagster/runs` 항목. */
export type OpsRunListItem = {
  run_id: string;
  job_key: OpsJobKey;
  status: OpsRunStatus;
  started_at: OpsInstant | null;
  ended_at: OpsInstant | null;
  duration_ms: OpsDurationMs | null;
  trigger: OpsRunTrigger | null;
  signature: string | null;
};

// ── 운영 개요(설계 미정 — §3.2 구성 요소를 카드별 모양으로 옮김) ──────────

export type OpsOverviewRun = {
  run_id: string;
  job_key: OpsJobKey;
  status: OpsRunStatus;
  started_at: OpsInstant | null;
  elapsed_ms: OpsDurationMs | null;
};

export type OpsOverviewHost = {
  host: string;
  cpu_pct: number | null;
  mem_used_bytes: number | null;
  mem_total_bytes: number | null;
  io_some_avg10: number | null;
  sampled_at: OpsInstant | null;
};

export type OpsOverviewAction = {
  action_id: string;
  action: string;
  target: OpsActionTarget;
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected";
  actor: string;
  at: OpsInstant;
};

/** 의존 서비스 상태(`dependency.health` topic과 같은 모양). */
export type OpsDependencyHealth = {
  name: string;
  status: "ok" | "stale" | "unavailable";
  checked_at: OpsInstant | null;
  reason?: string | null;
};

/** 개요 카드 key. */
export type OpsOverviewCardKey =
  | "open_signatures" | "running_runs" | "stalled_runs" | "sla_exceeded_datasets" | "dependencies" | "host_pressure" | "recent_actions";

/**
 * `GET {ops}/overview`의 `data`. 앱이 제공하는 카드는 `provided`가 명시한다(키 없음·null로 "미제공"을 표현하지 않는다 —
 * Pydantic 기본 직렬화는 미설정 값을 null로, `exclude_none`은 키를 지우므로 둘을 구별할 수 없다).
 * - `provided`에 없는 카드 — 그리지 않는다(예: 지표 원천이 없는 앱의 `host_pressure`, §4.7 없음 ≠ 확인 불가).
 * - `provided`에 있는데 값이 null(또는 없음) — 이번 조회에서 확인하지 못했다. 그 카드만 "확인 불가"(가짜 0 금지, §2.1-3).
 * - 값 — 정상. `items`는 미리보기용 상위 몇 건이며 `count`가 전체 수다.
 */
export type OpsOverviewData = {
  provided: OpsOverviewCardKey[];
  open_signatures?: { count: number; items: Array<Pick<OpsFailureSignature, "signature" | "job_keys" | "count_24h" | "last_seen_at" | "state">> } | null;
  running_runs?: { count: number; items: OpsOverviewRun[] } | null;
  stalled_runs?: { count: number; items: OpsOverviewRun[] } | null;
  sla_exceeded_datasets?: { count: number; items: Array<Pick<OpsDatasetItem, "dataset_key" | "label" | "state">> } | null;
  dependencies?: OpsDependencyHealth[] | null;
  host_pressure?: OpsOverviewHost[] | null;
  recent_actions?: OpsOverviewAction[] | null;
};
