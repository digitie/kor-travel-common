// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-contract.mjs가 ops-contract.schema.json에서 만든다.

/** 운영 계약 버전(`ops_contract`). */
export const OPS_CONTRACT_VERSION = 1 as const;

/** `GET {ops}/actions`의 `data`(cursor는 `meta.page`). */
export type OpsActionHistory = {
  items: Array<OpsActionRecord>;
};

/** 동작 응답 `data`. problem+json(409·422·403)은 `OpsProblem`의 `result`·`action_id`. */
export type OpsActionOutcome = {
  action: string;
  action_id: string;
  effect?: Record<string, unknown> | null;
  reason_code?: string | null;
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected";
  target: OpsActionTarget;
};

/**
 * 동작 매개변수 하나의 명세(parity §3.1).
 *
 * UI는 명세대로 그리고 서버는 같은 명세로 다시 검사한다.
 *
 * - `when`: `{다른 매개변수 이름: [허용 값…]}`. 모두 맞을 때만 보이고 보낸다(숨은 값은 거절).
 * - `min`·`max`: integer·number 값 범위. `max_length`: text·textarea·cron·list 항목 길이.
 * - `max_items`: list 항목 수 상한. list는 줄바꿈·쉼표로 나눈 문자열 목록이다.
 * - `min_minute_step`: cron 분 필드 제한(단일 값 또는 `*\/N`, N ≥ 이 값).
 */
export type OpsActionParam = {
  default?: string | number | number | boolean | Array<string> | null;
  help?: string | null;
  kind: "text" | "textarea" | "integer" | "number" | "select" | "boolean" | "cron" | "list";
  label: string;
  max?: number | null;
  max_items?: number | null;
  max_length?: number | null;
  min?: number | null;
  min_minute_step?: number | null;
  name: string;
  options?: Array<OpsActionParamOption> | null;
  required?: boolean;
  when?: Record<string, Array<string>> | null;
};

/** select 선택지. `when`이 있으면 그 조건이 맞을 때만 보이고 허용된다(연쇄 선택). */
export type OpsActionParamOption = {
  label: string;
  value: string;
  when?: Record<string, Array<string>> | null;
};

/** 대상별 감사 이력 한 행(`GET {ops}/actions?target_kind=&target_id=`). `reason`은 가린 값. */
export type OpsActionRecord = {
  action: string;
  action_id: string;
  actor: string;
  actor_name?: string | null;
  attempt: number;
  created_at: string;
  dry_run?: boolean;
  effect?: Record<string, unknown> | null;
  reason?: string | null;
  reason_code?: string | null;
  request_id?: string | null;
  resolution_actor?: string | null;
  resolution_reason?: string | null;
  resolved_by?: "requery" | "operator" | null;
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected" | null;
  state: "in_progress" | "done";
  target: OpsActionTarget;
  tier: 0 | 1 | 2 | 3;
  updated_at: string;
};

/** `POST {ops}/actions` 본문. 멱등 키는 헤더 `Idempotency-Key`(= 응답 `action_id`). */
export type OpsActionRequest = {
  action: string;
  confirm_text?: string | null;
  dry_run?: boolean;
  params?: Record<string, unknown>;
  reason?: string | null;
  target: OpsActionTarget;
};

/**
 * `POST {ops}/actions/{action_id}/resolve` 본문.
 *
 * 결과 미상(`unknown`)을 운영자가 대상 상태를 확인해 확정한다.
 */
export type OpsActionResolution = {
  actor?: string | null;
  reason: string;
  resolution: "applied" | "not_applied";
};

export type OpsActionTarget = {
  id: string;
  kind: string;
};

export type OpsAlertDelivery = {
  at: string | null;
  channel: string;
  error_code: string | null;
  status: "sent" | "failed" | "suppressed" | "disabled" | "pending";
};

/**
 * 서버가 판정한 가능한 동작. `disabled_reason`이 있으면 보이되 비활성.
 *
 * `target`이 있으면 UI는 행 대상 대신 이 대상으로 보낸다(예: 스케줄 행의 `job.launch` → job).
 * `params`가 있으면 UI가 확인 단계 안에 입력 칸을 그린다(parity §3.1).
 */
export type OpsAllowedAction = {
  action: string;
  confirm_phrase?: string | null;
  disabled_reason?: string | null;
  dry_run?: boolean;
  label_key?: string | null;
  params?: Array<OpsActionParam> | null;
  target?: OpsActionTarget | null;
  tier: 0 | 1 | 2 | 3;
};

/** 서버가 닫기 직전. `reconnect_after_ms`는 동시 재연결 폭주를 막는 jitter 힌트. */
export type OpsByeMessage = {
  code: number;
  reason: string;
  reconnect_after_ms?: number | null;
  type?: "bye";
};

export type OpsCallRecord = {
  attempt?: number;
  bytes_in?: number | null;
  call_id: string;
  direction?: "outbound" | "inbound";
  duration_ms: number;
  ended_at: string;
  error_class?: string | null;
  method: string;
  operation?: string | null;
  request_id?: string | null;
  result_code?: string | null;
  run_id?: string | null;
  started_at: string;
  status?: number | null;
  step_key?: string | null;
  target: string;
  url: string;
};

/** 작업 취소 상태. `failed_members`·`failed_runs`는 취소하지 못한 구성원 키·Dagster run id다. */
export type OpsCancellation = {
  error?: OpsWorkItemError | null;
  failed_members?: Array<string>;
  failed_runs?: Array<string>;
  reason?: string | null;
  retryable?: boolean;
  state: "requested" | "in_progress" | "done" | "failed";
  unresolved?: number;
  warnings?: Array<string>;
};

export type OpsCapabilities = {
  actions: Array<string>;
  capabilities: Array<string>;
  ops_contract?: 1;
  topics: Array<string>;
};

export type OpsCatalogJob = {
  description?: string | null;
  job_key: string;
  label?: string | null;
  last_runs: Array<OpsRunStripItem>;
  name: string;
  next_run_at: string | null;
  open_signatures: number;
  registered?: boolean | null;
  schedule_names: Array<string>;
  stats_7d: OpsJobStats7d;
  triggers?: Array<string> | null;
};

/** 앱 등록부에는 있는데 Dagster에 적재되지 않은 정의(parity G9). */
export type OpsCatalogMissing = {
  kind: "job" | "schedule" | "sensor" | "asset";
  name: string;
};

export type OpsCodeLocation = {
  asset_count: number;
  assets_stale: number | null;
  dagster_version?: string | null;
  error_code: string | null;
  jobs: Array<OpsCatalogJob>;
  load_status: string;
  missing?: Array<OpsCatalogMissing>;
  name: string;
  schedule_count: number;
  sensor_count: number;
  updated_at: string | null;
};

export type OpsCollection = {
  allowed_actions: Array<OpsAllowedAction>;
  applied: boolean;
  cadence: "retry" | "resume" | "check" | null;
  crowd: OpsCollectionCrowd | null;
  crowded_runs: number | null;
  current: OpsCronView;
  default: OpsCronView;
  edit: OpsCollectionEdit;
  enabled: boolean | null;
  kind: string;
  kind_label: string;
  label: string;
  last_load: OpsCollectionLoad | null;
  last_run: OpsCollectionRun | null;
  last_run_unmeasured?: "too_short" | "missed" | null;
  loop?: OpsCollectionLoop | null;
  matches_recommended: boolean;
  next_run_at: string | null;
  next_run_may_skip: boolean;
  next_run_missing?: "not_registered" | "unread" | null;
  often?: OpsCollectionOften | null;
  overlap_pending?: boolean;
  problem: string | null;
  provides: string;
  recent_together: number | null;
  recent_together_pending?: boolean;
  recommended: OpsRecommendedCron;
  revision: number;
  schedule: string;
  seasonal: boolean;
  targets?: OpsCollectionTargets | null;
};

/** 수집 설명. 정본은 앱의 `CollectionSpec`이다. */
export type OpsCollectionAbout = {
  apply: OpsCollectionLink;
  docs: OpsCollectionLink;
  quota: OpsCollectionQuota;
  source: string | null;
  source_update: string | null;
  terms: string | null;
  to_confirm: Array<string>;
};

export type OpsCollectionChange = {
  actor: string;
  after: string | null;
  applied: boolean | null;
  at: string;
  before: string | null;
  overlap?: "pending" | "failed" | null;
  reason: string | null;
};

/** 많이 겹치는 회차. 가장 많이 겹치는 회차의 수와 상대를 적는다. */
export type OpsCollectionCrowd = {
  at: Array<string>;
  others: Array<string>;
  together: number;
};

/** `GET {ops}/collections/{schedule}`의 `data`. */
export type OpsCollectionDetail = {
  about: OpsCollectionAbout;
  calls_yesterday: number | null;
  changes: Array<OpsCollectionChange>;
  collection: OpsCollection;
  loads: Array<OpsCollectionLoad>;
  loop_runs?: Array<OpsLoopRun>;
  recommended_crowded_runs: number | null;
  recommended_pending?: boolean;
  usual: Array<OpsCollectionUsual>;
};

export type OpsCollectionEdit = {
  editable: Array<"interval" | "time" | "switch">;
  locked_reason: string | null;
  max_interval_seconds: number | null;
  min_interval_seconds: number | null;
};

export type OpsCollectionLink = {
  state: "url" | "not_required" | "to_confirm" | "none";
  url: string | null;
};

/** `GET {ops}/collections`의 `data`. */
export type OpsCollectionList = {
  items: Array<OpsCollection>;
};

/** `GET {ops}/collections/live`의 `data`. `server`는 서버 전체, `db`는 이 앱의 DB다. */
export type OpsCollectionLive = {
  db: OpsLiveDatabase | null;
  runs: Array<OpsLiveRun>;
  server: OpsLiveServer | null;
};

/** 실행 하나가 쓴 자원. DB 값은 이 실행의 연결만 센 추정이다. */
export type OpsCollectionLoad = {
  cpu_seconds: number;
  db_active_seconds: number;
  db_lock_seconds: number;
  db_read_bytes: number;
  db_wal_bytes: number;
  peak_rss_bytes: number;
  read_bytes: number;
  run_id: string;
  seconds: number;
  started_at: string;
  together?: number | null;
  unusual: Array<string>;
  write_bytes: number;
};

/** 앱의 프로세스 안에서 도는 수집의 간격과 호출 수. 여기서는 읽기만 한다. */
export type OpsCollectionLoop = {
  calls_limit: number | null;
  calls_today: number | null;
  interval_seconds: number;
  last: OpsLoopRun | null;
};

/** 지난 실행 기록으로 본, 많이 겹치는 날의 빈도. 살펴보는 7일 안에 도는 날만 센다. */
export type OpsCollectionOften = {
  needed: number;
  runs: number;
  text: string | null;
};

/** `GET {ops}/collections/{schedule}/preview`의 `data`. 아무것도 바꾸지 않는다. */
export type OpsCollectionPreview = {
  after: OpsPreviewSide | null;
  before: OpsPreviewSide;
  blockers: Array<OpsScheduleIssue>;
  daily_share: number | null;
  day_reason?: "crowded" | "not_today" | null;
  overlap?: "done" | "pending" | "failed";
  revision: number;
  timeline: OpsCollectionTimeline | null;
  timeline_before: OpsTimelineRow | null;
  warnings: Array<OpsScheduleIssue>;
};

export type OpsCollectionQuota = {
  daily_limit: number | null;
  daily_share: number | null;
  state: "known" | "not_required" | "to_confirm" | "none";
};

export type OpsCollectionRun = {
  run_id: string;
  seconds: number | null;
  started_at: string | null;
  status: string;
};

/** 감지기로 도는 수집의 간격과 대상 요약. 정본은 앱이고 여기서는 읽기만 한다. */
export type OpsCollectionTargets = {
  count: number | null;
  due: number | null;
  interval_seconds?: number | null;
  max_interval_seconds: number | null;
  min_interval_seconds: number | null;
  next_check_at: string | null;
  none_reason?: string | null;
};

/** `GET {ops}/collections/timeline`의 `data`. 하루(00~24시)다. */
export type OpsCollectionTimeline = {
  counts: Array<OpsTimelineCount>;
  crowd_limit: number | null;
  end: string;
  loops?: Array<OpsTimelineLoop>;
  missing: Array<string>;
  now: string;
  recent_max: number | null;
  rows: Array<OpsTimelineRow>;
  start: string;
};

export type OpsCollectionUsual = {
  field: string;
  high: number;
  typical: number;
};

export type OpsConcurrency = {
  active: number;
  key: string;
  kind?: "pool" | "tag" | "unknown";
  pending_steps: number;
  scope?: "app" | "instance" | "unknown";
  slots: number | null;
};

export type OpsContainer = {
  container_id?: string | null;
  cpu_pct: number | null;
  health: string | null;
  host: string;
  image?: string | null;
  mem_bytes: number | null;
  mem_limit_bytes: number | null;
  name: string;
  net_rx_bps: number | null;
  net_tx_bps: number | null;
  sampled?: boolean;
  service?: string | null;
  shared_network?: boolean;
  state: string | null;
  status_text?: string | null;
};

/** 화면에 보일 주기. `text`를 크게, `notes`(다른 계절, 실제 실행 시각)를 아래 줄에 적는다. */
export type OpsCronView = {
  cron: string;
  notes: Array<string>;
  text: string;
};

/** `GET {ops}/dagster/catalog`의 `data`. */
export type OpsDagsterCatalog = {
  locations: Array<OpsCodeLocation>;
};

export type OpsDatabase = {
  dead_tuple_top: Array<OpsDeadTuples>;
  /** 현재 DB에서 잠금을 기다리는 고유 세션 수 */
  lock_waits: number;
  long_transactions: Array<OpsTransaction>;
  size_bytes: number;
};

export type OpsDatasetActual = {
  last_attempt_at: string | null;
  last_success_at: string | null;
  observed_interval_p50_ms: number | null;
};

export type OpsDatasetCompleteness = {
  quarantined_rows: number;
  ratio: number;
};

/** `GET {ops}/datasets/{dataset_key}`의 `data`. */
export type OpsDatasetDetail = {
  item: OpsDatasetItem;
  policy_document?: OpsPolicyDocument | null;
  recent_events: Array<OpsRunEvent>;
  recent_work_items: Array<OpsWorkItem>;
  scopes: Array<OpsDatasetScope>;
};

export type OpsDatasetFlags = {
  cooldown: boolean;
  quarantined: boolean;
  quota_exhausted: boolean;
};

export type OpsDatasetIssues = {
  open_count: number;
  severity_counts?: Record<string, number>;
};

/**
 * 데이터셋 하나(§4.8a). 실제 갱신·미리보기(`dry_run: true`)는 각자 `allowed_actions` 항목.
 *
 * `dimensions`는 같은 데이터셋을 범위별로 나눈 행의 식별 차원이다(parity G8). `dataset_key`는
 * 차원까지 포함해 행마다 유일해야 한다.
 */
export type OpsDatasetItem = {
  active_work_item?: OpsWorkItemRef | null;
  actual: OpsDatasetActual;
  allowed_actions: Array<OpsAllowedAction>;
  completeness: OpsDatasetCompleteness | null;
  consecutive_failures: number;
  cooldown_until: string | null;
  dataset_key: string;
  dimensions?: Array<OpsDimension>;
  flags: OpsDatasetFlags;
  issues?: OpsDatasetIssues | null;
  label: string;
  latest_work_item?: OpsWorkItemRef | null;
  next_run_at?: string | null;
  policy: OpsDatasetPolicy;
  quota: OpsQuotaUsage | null;
  schedule_names?: Array<string>;
  state: "fresh" | "due" | "stale" | "failing" | "unknown" | "never_run" | "disabled";
};

/** `GET {ops}/datasets`의 `data`. */
export type OpsDatasetList = {
  items: Array<OpsDatasetItem>;
};

export type OpsDatasetPolicy = {
  enabled?: boolean | null;
  expected_interval_ms: number | null;
  revision: number;
  sla_ms: number | null;
  summary?: string | null;
};

/** 데이터셋 상세의 범위 하나(parity G8). `cursor`는 가린 수집 cursor JSON. */
export type OpsDatasetScope = {
  consecutive_failures: number;
  cursor?: Record<string, unknown> | null;
  eligible_after?: string | null;
  key: string;
  label: string;
  last_failure_at: string | null;
  last_success_at: string | null;
  state: "fresh" | "due" | "stale" | "failing" | "unknown" | "never_run" | "disabled";
};

export type OpsDeadTuples = {
  last_autovacuum: string | null;
  n_dead_tup: number;
  table: string;
};

/**
 * 의존 서비스 하나의 상태(`GET {ops}/dependencies` 항목·`dependency.health` 이벤트 `data`).
 *
 * 모양은 `OpsSourceStatus` + 표시용 `label`·`latency_ms`다(상속 — 두 곳에서 따로 바뀌지 않게).
 * `status`는 §2.3 `source` domain이다 — 확인하지 못했거나 오래된 값은 `ok`가 아니다.
 */
export type OpsDependencyStatus = {
  checked_at: string;
  detail?: string | null;
  label?: string | null;
  latency_ms?: number | null;
  name: string;
  reason?: string | null;
  status: "ok" | "stale" | "unavailable";
};

/** 행을 나누는 차원 하나(예: provider·sync_scope·operation). 키는 열 식별자다. */
export type OpsDimension = {
  key: string;
  label: string;
  value: string | null;
};

/** 요청을 보낸 연결만 정상 종료한다. */
export type OpsDisconnectMessage = {
  id: string;
  type: "disconnect";
};

export type OpsDisk = {
  avail_bytes?: number | null;
  mount: string;
  total_bytes: number | null;
  used_bytes: number | null;
};

export type OpsFailureAck = {
  at: string;
  by: string;
  memo?: string | null;
};

/**
 * `message`는 가린 원문 1줄(300자 상한) — `ops:logs`가 없으면 응답에서 뺀다(§10.1).
 *
 * JSON 키는 `class`다(Python 필드는 `class_`). 직렬화는 `by_alias=True`(FastAPI 기본).
 */
export type OpsFailureChainException = {
  app_frame?: string | null;
  class: string;
  level: "exception";
  message?: string | null;
  sqlstate?: string | null;
};

export type OpsFailureChainRun = {
  at: string | null;
  code: string;
  level: "run";
};

export type OpsFailureChainStep = {
  at: string | null;
  attempt: number | null;
  level: "step";
  step_key: string;
};

export type OpsFailureChainUpstream = {
  call_id: string;
  level: "upstream";
  operation?: string | null;
  quota_state?: string | null;
  result_code?: string | null;
  status: number | null;
  target: string;
};

/** `GET {ops}/failures`의 `data`(cursor는 `meta.page`). */
export type OpsFailureList = {
  items: Array<OpsFailureSignature>;
};

/** 실패 서명 하나(§4.6). `sample_message`는 `ops:logs`가 없으면 뺀다(§10.1). */
export type OpsFailureSignature = {
  ack: OpsFailureAck | null;
  allowed_actions: Array<OpsAllowedAction>;
  count_24h: number;
  count_total: number;
  delivery: OpsAlertDelivery | null;
  error_class: string | null;
  first_seen_at: string;
  job_keys: Array<string>;
  last_run_id: string | null;
  last_seen_at: string;
  mute_until: string | null;
  reason: string;
  sample_message?: string | null;
  signature: string;
  sqlstate: string | null;
  state: "open" | "acked" | "muted" | "resolved";
  step_key: string | null;
  upstream: string | null;
};

export type OpsHeartbeatMessage = {
  delivered_through: Record<string, string>;
  server_time: string;
  type?: "hb";
};

export type OpsHelloMessage = {
  conn_id: string;
  disconnect_supported?: boolean;
  hb_interval_ms: number;
  lease_expires_at: string;
  ledger_id: string;
  max_frame_bytes: number;
  replay: OpsReplayInfo;
  server_time: string;
  topics_allowed: Array<string>;
  type?: "hello";
};

export type OpsHost = {
  cpu_count?: number | null;
  cpu_pct: number | null;
  disks: Array<OpsDisk> | null;
  host: string;
  load1: number | null;
  mem_total_bytes: number | null;
  mem_used_bytes: number | null;
  psi: OpsPressure | null;
  sampled_at: string;
  source?: "prometheus";
};

/**
 * 인바운드 요청 한 건(§9.2 `ops_request_log`).
 *
 * `client`는 앱 비밀 키 HMAC, `actor`는 불투명 사용자 id다(§10).
 */
export type OpsInboundRequestRecord = {
  actor?: string | null;
  at: string;
  bytes_out?: number | null;
  client?: string | null;
  duration_ms: number;
  error_code?: string | null;
  method: string;
  request_id: string;
  request_log_id: string;
  route: string;
  status: number;
};

export type OpsJobAsset = {
  asset_key: string;
  description?: string | null;
  stale?: boolean | null;
};

/**
 * `GET {ops}/dagster/jobs/{job_key}`의 `data`. 실행 이력은 `GET {ops}/dagster/runs?job_key=`.
 *
 * `failure_causes`는 상위 몇 개만 실릴 수 있고 비율의 분모는 `failure_total`이다(없으면 비율을
 * 보이지 않는다). `resource_usage_provided`가 거짓이면 원천 미제공(구역 없음), 참인데
 * `resource_usage`가 null이면 확인 불가다.
 */
export type OpsJobDetail = {
  allowed_actions: Array<OpsAllowedAction>;
  assets: Array<OpsJobAsset>;
  description?: string | null;
  duration_trend: Array<OpsJobDurationPoint>;
  failure_causes: Array<OpsJobFailureCause>;
  failure_total?: number | null;
  job_key: string;
  label?: string | null;
  location: string;
  name: string;
  policy: OpsJobPolicy;
  resource_usage?: Array<OpsJobResourcePoint> | null;
  resource_usage_provided?: boolean;
  stats_7d: OpsJobStats7d | null;
  trigger_distribution: Array<OpsTriggerCount>;
};

export type OpsJobDurationPoint = {
  duration_ms: number | null;
  run_id: string;
  started_at: string | null;
  status: "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
};

/** 실패 원인 분포(서명별). */
export type OpsJobFailureCause = {
  count: number;
  error_class?: string | null;
  last_seen_at?: string | null;
  signature: string;
  state?: "open" | "acked" | "muted" | "resolved" | null;
  step_key?: string | null;
};

export type OpsJobPolicy = {
  concurrency_key: string | null;
  max_runtime_ms: number | null;
  retry: OpsJobRetryPolicy | null;
  schedules: Array<OpsJobScheduleRef>;
  tags: Record<string, string>;
};

/** 실행별 최대 자원 사용(§6.1). `max_cpu_pct_per_core`는 코어당 비율(100 = 한 코어 포화). */
export type OpsJobResourcePoint = {
  max_cpu_pct_per_core: number | null;
  max_rss_bytes: number | null;
  run_id: string;
  started_at: string | null;
};

export type OpsJobRetryPolicy = {
  backoff?: string | null;
  delay_ms: number | null;
  max_retries: number;
};

export type OpsJobScheduleRef = {
  cron: string | null;
  name: string;
  status: "RUNNING" | "STOPPED";
  timezone: string | null;
};

export type OpsJobStats7d = {
  avg_ms: number | null;
  p95_ms: number | null;
  runs: number;
  success_rate: number | null;
};

export type OpsLiveDatabase = {
  active: number;
  waiting: number;
};

export type OpsLiveErrorMessage = {
  code: "UNKNOWN_TOPIC" | "SCOPE_DENIED" | "BAD_FILTER" | "TOO_MANY_SUBSCRIPTIONS" | "RATE_LIMITED" | "SINCE_REQUIRED" | "SUB_ID_REUSED" | "BAD_MESSAGE" | "UNAVAILABLE";
  id?: string | null;
  type?: "error";
};

/** 이벤트 envelope. 휘발 topic은 `seq`가 null. */
export type OpsLiveEvent = {
  data: Record<string, unknown>;
  data_ref?: string | null;
  key: string;
  kind: string;
  seq: string | null;
  sub_ids: Array<string>;
  topic: string;
  ts: string;
  type?: "event";
  v?: number;
};

/** `GET {ops}/live/events` 응답 `data`(§5.10). */
export type OpsLivePollData = {
  delivered_through: Record<string, string>;
  events: Array<OpsLiveEvent>;
  ledger_id: string;
  resets: Array<OpsLiveResetItem>;
};

export type OpsLiveResetItem = {
  reason: "window_exceeded" | "backpressure";
  sub_id: string;
};

export type OpsLiveRun = {
  app: string;
  label: string;
  load: OpsLiveRunLoad | null;
  long_seconds: number | null;
  own: boolean;
  run_id: string;
  schedule: string | null;
  started_at: string | null;
  typical_seconds: number | null;
};

export type OpsLiveRunLoad = {
  cpu_cores: number;
  db_active: number;
  db_sessions: number;
  db_waiting: number;
  read_per_second: number;
  rss_bytes: number;
  write_per_second: number;
};

export type OpsLiveServer = {
  cpu_count: number | null;
  cpu_pct: number | null;
  io_wait_pct: number | null;
  mem_total_bytes: number | null;
  mem_used_bytes: number | null;
};

/** `POST {ops}/live/ticket` 응답 `data`. */
export type OpsLiveTicket = {
  expires_at: string;
  protocol?: "kt-ops-live.v1";
  ticket: string;
};

/** `GET {ops}/logs` 응답 `data`. 다음 쪽은 `meta.page.next_cursor`. */
export type OpsLogListData = {
  items: Array<OpsLogRecord>;
};

/**
 * 로그 한 줄(§4.8). `GET {ops}/logs` 항목과 `log.tail` 이벤트 `data`가 같은 모양이다.
 *
 * `message`·`detail`은 저장 전에 가린 값이다(§10). UI는 React text로만 그린다.
 */
export type OpsLogRecord = {
  actor?: string | null;
  app?: string | null;
  at: string;
  detail?: Record<string, unknown> | null;
  event?: string | null;
  level: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";
  log_id: string;
  logger?: string | null;
  message: string;
  request_id?: string | null;
  run_id?: string | null;
  source: "system" | "run" | "audit" | "request";
};

/** 앱의 프로세스 안에서 돈 수집 하나. Dagster 실행이 아니라 번호와 링크가 없다. */
export type OpsLoopRun = {
  note: string | null;
  result: "success" | "failure" | "skipped" | "running";
  seconds: number | null;
  started_at: string;
};

/**
 * S1 `meta` + 운영 확장(`generated_at`·`live_cursor`·`ledger_id`·`sources`, 모두 additive).
 *
 * `live_cursor`는 같은 원장의 `ledger_id`와 짝으로 보관한다(§5.3 — 원장 복원·재생성 감지).
 */
export type OpsMeta = {
  duration_ms: number;
  generated_at?: string | null;
  ledger_id?: string | null;
  live_cursor?: string | null;
  page?: OpsPageMeta | null;
  request_id: string;
  sources?: Array<OpsSourceStatus> | null;
};

/** `GET {ops}/calls/outbound` 응답 `data`. 집계 구간은 `[window_from, window_to)`. */
export type OpsOutboundCallsData = {
  targets: Array<OpsOutboundTargetStats>;
  window_from: string;
  window_to: string;
};

/**
 * 상위 API(target) 하나의 아웃바운드 집계(§3.2 API 호출).
 *
 * `quota_exhausted`는 서버 판정 플래그다(§2.3 `flag` domain). 집계할 호출이 없으면
 * `p95_ms`·`last_call_at`은 null이다.
 */
export type OpsOutboundTargetStats = {
  calls: number;
  errors: number;
  last_call_at?: string | null;
  p95_ms?: number | null;
  quota?: OpsQuotaUsage | null;
  quota_exhausted?: boolean;
  target: string;
};

export type OpsOverviewAction = {
  action: string;
  action_id: string;
  actor: string;
  at: string;
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected";
  target: OpsActionTarget;
};

/**
 * `GET {ops}/overview`의 `data`. 앱이 주는 카드는 `provided`가 밝힌다.
 *
 * - `provided`에 없는 카드: 그리지 않는다(원천 없음 — §4.7 없음 ≠ 확인 불가).
 * - `provided`에 있는데 값이 null: 이번 조회에서 확인하지 못했다(그 카드만 "확인 불가").
 * - 값: 정상. `items`는 미리보기 상위 몇 건, `count`가 전체 수다.
 */
export type OpsOverviewData = {
  dependencies?: Array<OpsDependencyStatus> | null;
  host_pressure?: Array<OpsOverviewHost> | null;
  open_signatures?: OpsOverviewSignatures | null;
  provided: Array<"open_signatures" | "running_runs" | "stalled_runs" | "sla_exceeded_datasets" | "dependencies" | "host_pressure" | "recent_actions">;
  recent_actions?: Array<OpsOverviewAction> | null;
  running_runs?: OpsOverviewRuns | null;
  sla_exceeded_datasets?: OpsOverviewDatasets | null;
  stalled_runs?: OpsOverviewRuns | null;
};

export type OpsOverviewDataset = {
  dataset_key: string;
  label: string;
  state: "fresh" | "due" | "stale" | "failing" | "unknown" | "never_run" | "disabled";
};

export type OpsOverviewDatasets = {
  count: number;
  items: Array<OpsOverviewDataset>;
};

export type OpsOverviewHost = {
  cpu_pct: number | null;
  host: string;
  io_some_avg10: number | null;
  mem_total_bytes: number | null;
  mem_used_bytes: number | null;
  sampled_at: string | null;
};

export type OpsOverviewRun = {
  elapsed_ms: number | null;
  job_key: string;
  run_id: string;
  started_at: string | null;
  status: "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
};

export type OpsOverviewRuns = {
  count: number;
  items: Array<OpsOverviewRun>;
};

/** 개요 미리보기용 실패 서명(`OpsFailureSignature`의 부분). */
export type OpsOverviewSignature = {
  count_24h: number;
  job_keys: Array<string>;
  last_seen_at: string;
  signature: string;
  state: "open" | "acked" | "muted" | "resolved";
};

export type OpsOverviewSignatures = {
  count: number;
  items: Array<OpsOverviewSignature>;
};

export type OpsPageMeta = {
  next_cursor?: string | null;
  page_size: number;
  total?: number | null;
};

export type OpsPanelMetric = {
  key: string;
  label: string;
  tone?: "neutral" | "info" | "success" | "warning" | "destructive" | null;
  unit?: string | null;
  value: number | null;
};

export type OpsPingMessage = {
  id: string;
  type: "ping";
};

/**
 * 편집할 수 있는 정책(parity G8). 필드 명세는 동작 매개변수와 같은 모양이다.
 *
 * 저장은 `dataset.policy_update`(params `expected_revision`·`values`). `values`는 **보이는
 * 필드 전체**를 담은 문서이고(부분 갱신이 아니다) 비운 선택 필드는 `null`(= 값 지움)이다.
 * 조건(`when`)으로 숨은 필드는 보내지 않으며 서버는 그 값을 지운다. 서버는
 * `validate_action_params(fields, values)`로 검사한다. `revision`이 None이면 아직 정책이
 * 없다(생성). `editable`이 거짓이면 `disabled_reason`을 보인다.
 */
export type OpsPolicyDocument = {
  disabled_reason?: string | null;
  editable: boolean;
  fields: Array<OpsActionParam>;
  revision: string | null;
  updated_at?: string | null;
  values: Record<string, string | number | number | boolean | Array<string> | null>;
};

export type OpsPongMessage = {
  id: string;
  type?: "pong";
};

/** 커널의 10초 이동평균과 수집기 누적 초의 2분 변화율을 구분한다. */
export type OpsPressure = {
  cpu_some_avg10?: number | null;
  cpu_some_pct_2m?: number | null;
  io_full_avg10?: number | null;
  io_full_pct_2m?: number | null;
  io_some_avg10?: number | null;
  io_some_pct_2m?: number | null;
  mem_some_avg10?: number | null;
  mem_some_pct_2m?: number | null;
};

export type OpsPreviewSide = {
  calls_per_day: number | null;
  crowded: Array<string>;
  next_run_at: string | null;
  often?: OpsCollectionOften | null;
  runs_per_day: number;
  view: OpsCronView;
};

/** M3 problem+json + 운영 확장 멤버 `result`·`action_id`(§4.9). */
export type OpsProblem = {
  action_id?: string | null;
  code: string;
  detail?: string | null;
  errors?: Array<OpsProblemFieldError>;
  request_id: string;
  result?: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected" | null;
  status: number;
  title: string;
  type?: string;
};

export type OpsProblemFieldError = {
  field: string;
  message: string;
};

export type OpsProgress = {
  ratio?: number | null;
  stage?: string | null;
};

/** 상위 API 한 곳의 quota(앱이 주입한 원천, §9.4). */
export type OpsQuotaUsage = {
  limit: number;
  resets_at?: string | null;
  used: number;
};

export type OpsRecommendedCron = {
  cron: string;
  decided_by_owner: boolean;
  notes: Array<string>;
  reason: string;
  text: string;
};

export type OpsReplayInfo = {
  max_events: number;
  purged_through: string;
};

export type OpsResetMessage = {
  reason: "window_exceeded" | "backpressure";
  sub_id: string;
  type?: "reset";
};

/** GET {ops}/resources의 data. 제공하는 원천은 meta.sources에 선언한다. */
export type OpsResources = {
  concurrency: Array<OpsConcurrency> | null;
  containers: Array<OpsContainer> | null;
  db: OpsDatabase | null;
  hosts: Array<OpsHost> | null;
  run_queue: OpsRunQueue | null;
  valkey: OpsValkey | null;
};

export type OpsRun = {
  attempt: number | null;
  created_at: string | null;
  elapsed_ms: number | null;
  ended_at: string | null;
  job_key: string;
  max_runtime_ms: number | null;
  parent_run_id: string | null;
  process: OpsRunProcess | null;
  root_run_id: string | null;
  run_id: string;
  src_ver?: string | null;
  started_at: string | null;
  status: "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
  tags: Record<string, string>;
  trigger: OpsRunTrigger | null;
};

/** `GET {ops}/dagster/runs/{run_id}`의 `data`. */
export type OpsRunDetail = {
  allowed_actions: Array<OpsAllowedAction>;
  event_cursor: string | null;
  failure: OpsRunFailure | null;
  run: OpsRun;
  same_signature_count_30d: number | null;
  signature: string | null;
  stall: OpsRunStallSummary | null;
  steps: Array<OpsStep>;
};

/**
 * `GET {ops}/dagster/runs/{run_id}/events` 항목 — 로그 레코드(§4.8)의 부분집합 + `step_key`.
 *
 * 서버 step 필터는 `?step_key=`(여러 번 줄 수 있다)다. `message`는 가린 원문(2 KiB 상한).
 */
export type OpsRunEvent = {
  at: string;
  event: string;
  level: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";
  log_id: string;
  message?: string | null;
  step_key: string | null;
};

/** 원인 사슬 — 바깥(run) → 안(upstream) 순서. */
export type OpsRunFailure = {
  chain: Array<OpsFailureChainRun | OpsFailureChainStep | OpsFailureChainException | OpsFailureChainUpstream>;
  reason: string;
};

/** `GET {ops}/dagster/runs` 항목. */
export type OpsRunListItem = {
  duration_ms: number | null;
  ended_at: string | null;
  job_key: string;
  run_id: string;
  signature: string | null;
  started_at: string | null;
  status: "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
  trigger: OpsRunTrigger | null;
};

export type OpsRunProcess = {
  container: string | null;
  host: string | null;
  pid: number | null;
};

export type OpsRunQueue = {
  counts_scope?: "app" | "instance" | "unknown";
  in_progress: number | null;
  limit_scope?: "app" | "instance" | "unknown";
  max_concurrent: number | null;
  queued: number | null;
};

/** 실행 상세의 정체 요약. 원인 추정은 `GET .../stall`(`OpsStallEstimate`). */
export type OpsRunStallSummary = {
  basis: string;
  suspected: boolean;
  threshold_ms: number | null;
};

/** 최근 실행 띠 한 칸. */
export type OpsRunStripItem = {
  duration_ms: number | null;
  run_id: string;
  src_ver?: string | null;
  started_at: string | null;
  status: "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
};

/** `kind`: `schedule`·`sensor`·`manual`·`reexecution`(열린 값). */
export type OpsRunTrigger = {
  kind: string;
  name?: string | null;
};

export type OpsScheduleFlags = {
  overdue: boolean;
  override: boolean;
};

/** `kind`: `freeze`·`rotation`(열린 값). `source`: 앱 hold 원천(`x.map.freeze` 등). */
export type OpsScheduleHold = {
  kind: string;
  reason_code: string;
  since: string | null;
  source: string;
  until: string | null;
};

export type OpsScheduleIssue = {
  code: string;
  message: string;
};

/**
 * 스케줄·센서 하나(§4.8a). 조작 상태는 (`repository`, `code_location`, `kind`, `name`)로
 * 구별한다 — job이 없는 센서도 위치·저장소로 따로 잠긴다. 둘 다 없으면 UI가 조작을 막는다.
 */
export type OpsScheduleItem = {
  allowed_actions: Array<OpsAllowedAction>;
  code_location?: string | null;
  cron?: string | null;
  default_cron?: string | null;
  default_status: "RUNNING" | "STOPPED" | null;
  flags: OpsScheduleFlags;
  holds: Array<OpsScheduleHold>;
  job_key: string | null;
  kind: "schedule" | "sensor";
  last_tick: OpsTickSummary | null;
  name: string;
  next_tick_at: string | null;
  note?: string | null;
  override_cron?: string | null;
  override_effective?: boolean | null;
  repository?: string | null;
  src_ver: string;
  status: "RUNNING" | "STOPPED";
  timezone?: string | null;
};

/** `GET {ops}/dagster/schedules`의 `data`. */
export type OpsScheduleList = {
  items: Array<OpsScheduleItem>;
};

/** 응답에 섞인 원천 하나의 상태(§2.1-3). `reason`은 분류 코드뿐, 예외 원문 없음. */
export type OpsSourceStatus = {
  checked_at: string;
  name: string;
  reason?: string | null;
  status: "ok" | "stale" | "unavailable";
};

/** `GET {ops}/dagster/runs/{run_id}/stall`의 `data`(요청 시점 계산, §7.3). */
export type OpsStallEstimate = {
  confidence: "high" | "medium" | "low" | null;
  estimate: "LOCK_WAIT" | "IDLE_IN_TX" | "DB_ACTIVE" | "UPSTREAM_WAIT" | "CPU_BOUND" | "NO_PROCESS" | "SLOT_WAIT" | "UNKNOWN" | null;
  evidence: Array<OpsStallPgActivityEvidence | OpsStallLastEventEvidence>;
  suspected: boolean;
};

export type OpsStallLastEventEvidence = {
  age_ms: number | null;
  at: string | null;
  kind: "last_event";
  step_key: string | null;
};

export type OpsStallPgActivityEvidence = {
  blocked_by: Array<number>;
  kind: "pg_activity";
  pid: number;
  query_fingerprint: string | null;
  state: string | null;
  wait_event: string | null;
  wait_event_type: string | null;
  xact_age_ms: number | null;
};

/** 앱 정의 상태 패널(outbox·보존 dry-run·큐 센서 등, parity G9). 값·임계는 앱이 정한다. */
export type OpsStatusPanel = {
  checked_at: string | null;
  details?: Record<string, unknown> | null;
  key: string;
  label: string;
  metrics?: Array<OpsPanelMetric>;
  notes?: Array<string>;
  state: "ok" | "warning" | "error" | "unknown";
};

/** `GET {ops}/panels`의 `data`. */
export type OpsStatusPanelList = {
  items: Array<OpsStatusPanel>;
};

export type OpsStep = {
  attempts: Array<OpsStepAttempt>;
  ended_at: string | null;
  src_ver?: string | null;
  started_at: string | null;
  status: "PENDING" | "RUNNING" | "RETRYING" | "SUCCEEDED" | "FAILED" | "SKIPPED";
  step_key: string;
};

export type OpsStepAttempt = {
  ended_at: string | null;
  error_class?: string | null;
  n: number;
  started_at: string | null;
  status: "PENDING" | "RUNNING" | "RETRYING" | "SUCCEEDED" | "FAILED" | "SKIPPED";
};

export type OpsSubscribeMessage = {
  id: string;
  subs: Array<OpsSubscriptionSpec>;
  type: "subscribe";
};

export type OpsSubscribedItem = {
  filter?: Record<string, string> | null;
  from_seq: string | null;
  replayed: number;
  sub_id: string;
  topic: string;
};

export type OpsSubscribedMessage = {
  id: string;
  subs: Array<OpsSubscribedItem>;
  type?: "subscribed";
};

export type OpsSubscriptionSpec = {
  filter?: Record<string, string> | null;
  since?: string | null;
  sub_id: string;
  topic: string;
};

/**
 * 마지막 tick. `status`는 Dagster tick 상태(`SUCCESS`·`FAILURE`·`SKIPPED`·`STARTED`).
 *
 * `error_message`는 서버가 가린 한 줄(300자 상한)이다.
 */
export type OpsTickSummary = {
  at: string | null;
  error_code: string | null;
  error_message?: string | null;
  run_id: string | null;
  status: string;
};

export type OpsTimelineCount = {
  count: number;
  end: string;
  start: string;
};

/**
 * `GET {ops}/timeline/{request_id}` 응답 `data`. 시각순(오름차순).
 *
 * 부른 앱마다 결과는 `meta.sources`(`name` = 앱 이름)에 둔다. 시계 차이는 보정하지 않는다.
 */
export type OpsTimelineData = {
  items: Array<OpsTimelineItem>;
  request_id: string;
};

/**
 * 요청 타임라인 항목 하나(§4.8·§9.3).
 *
 * `ref`는 `kind`의 안정 키다 — request: `request_id`, call: `call_id`, log: `log_id`,
 * action: `action_id`, run_event: `run_id`. `summary`는 가린 짧은 문장이다.
 */
export type OpsTimelineItem = {
  app: string;
  at: string;
  kind: "request" | "call" | "log" | "action" | "run_event";
  level?: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL" | null;
  ref: string;
  summary: string;
};

/** 앱의 프로세스 안에서 도는 수집. Dagster의 자리를 쓰지 않아 겹침에 세지 않는다. */
export type OpsTimelineLoop = {
  enabled: boolean | null;
  interval_seconds: number;
  label: string;
  schedule: string;
};

export type OpsTimelineRow = {
  app: string;
  cadence: "retry" | "resume" | "check" | null;
  label: string;
  long_seconds: number;
  next_run_at: string | null;
  own: boolean;
  runs: Array<OpsTimelineRun>;
  schedule: string;
  seasonal: boolean;
  typical_seconds: number;
};

export type OpsTimelineRun = {
  may_skip: boolean;
  start: string;
};

export type OpsTransaction = {
  application_name: string | null;
  pid: number;
  query_fingerprint: string | null;
  state: string | null;
  xact_age_ms: number;
};

export type OpsTriggerCount = {
  count: number;
  kind: string;
};

export type OpsUnsubscribeMessage = {
  id: string;
  sub_ids: Array<string>;
  type: "unsubscribe";
};

export type OpsValkey = {
  connected_clients: number | null;
  used_memory: number | null;
};

/**
 * Dagster run 위에 앱이 묶는 작업 단위(갱신 요청·import job·crawl run 등, parity §3.2).
 *
 * `kind`는 앱 범주, `(kind, item_id)`가 앱 안에서 유일하다. `run`은 대표 Dagster run.
 */
export type OpsWorkItem = {
  actor?: string | null;
  allowed_actions?: Array<OpsAllowedAction>;
  cancellation?: OpsCancellation | null;
  created_at: string;
  dimensions?: Array<OpsDimension>;
  error?: OpsWorkItemError | null;
  finished_at?: string | null;
  item_id: string;
  kind: string;
  label?: string | null;
  parent?: OpsWorkItemRef | null;
  priority?: number | null;
  progress?: OpsProgress | null;
  run?: OpsWorkItemRun | null;
  started_at?: string | null;
  status: "queued" | "running" | "canceling" | "done" | "failed" | "cancelled";
  summary?: string | null;
};

/** `GET {ops}/work-items/{kind}/{item_id}`의 `data`. 이벤트 다음 쪽은 `.../events?cursor=`. */
export type OpsWorkItemDetail = {
  events?: Array<OpsRunEvent>;
  events_next_cursor?: string | null;
  item: OpsWorkItem;
  members?: Array<OpsWorkItemMember>;
  payload?: Record<string, unknown> | null;
  related?: Array<OpsWorkItemRelation>;
};

export type OpsWorkItemError = {
  code: string | null;
  message?: string | null;
};

/** `GET {ops}/work-items/{kind}/{item_id}/events`의 `data`(cursor는 `meta.page`). */
export type OpsWorkItemEvents = {
  items: Array<OpsRunEvent>;
};

/** `GET {ops}/work-items`의 `data`(cursor는 `meta.page`). */
export type OpsWorkItemList = {
  items: Array<OpsWorkItem>;
};

export type OpsWorkItemMember = {
  error?: OpsWorkItemError | null;
  key: string;
  label: string;
  run_id?: string | null;
  status: string;
};

export type OpsWorkItemRef = {
  item_id: string;
  kind: string;
  label?: string | null;
  status: string;
};

/**
 * 연결된 항목.
 *
 * `relation`은 `parent`·`child`·`projected`·`batch`·`request`·`run` 등(열린 값).
 */
export type OpsWorkItemRelation = {
  id: string;
  kind: string;
  label?: string | null;
  relation: string;
};

export type OpsWorkItemRun = {
  run_id: string;
  status: "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED" | null;
};
