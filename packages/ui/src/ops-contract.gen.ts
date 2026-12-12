// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-contract.mjs가 ops-contract.schema.json에서 만든다.

/** 운영 계약 버전(`ops_contract`). */
export const OPS_CONTRACT_VERSION = 1 as const;

/** 동작 응답 `data`. problem+json(409·422·403)은 `OpsProblem`의 `result`·`action_id`. */
export type OpsActionOutcome = {
  action: string;
  action_id: string;
  effect?: Record<string, unknown> | null;
  reason_code?: string | null;
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected";
  target: OpsActionTarget;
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

export type OpsActionTarget = {
  id: string;
  kind: string;
};

/** 서버가 판정한 가능한 동작. `disabled_reason`이 있으면 보이되 비활성. */
export type OpsAllowedAction = {
  action: string;
  confirm_phrase?: string | null;
  disabled_reason?: string | null;
  dry_run?: boolean;
  label_key?: string | null;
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

export type OpsCapabilities = {
  actions: Array<string>;
  capabilities: Array<string>;
  ops_contract?: 1;
  topics: Array<string>;
};

/**
 * 의존 서비스 하나의 상태(`GET {ops}/dependencies` 항목·`dependency.health` 이벤트 `data`).
 *
 * 모양은 `OpsSourceStatus`와 같다(상속 — 두 곳에서 따로 바뀌지 않게). `status`는 §2.3 `source`
 * domain이다 — 확인하지 못했거나 오래된 값은 `ok`가 아니다.
 */
export type OpsDependencyStatus = {
  checked_at: string;
  name: string;
  reason?: string | null;
  status: "ok" | "stale" | "unavailable";
};

export type OpsHeartbeatMessage = {
  delivered_through: Record<string, string>;
  server_time: string;
  type?: "hb";
};

export type OpsHelloMessage = {
  conn_id: string;
  hb_interval_ms: number;
  lease_expires_at: string;
  ledger_id: string;
  max_frame_bytes: number;
  replay: OpsReplayInfo;
  server_time: string;
  topics_allowed: Array<string>;
  type?: "hello";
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

export type OpsPageMeta = {
  next_cursor?: string | null;
  page_size: number;
  total?: number | null;
};

export type OpsPingMessage = {
  id: string;
  type: "ping";
};

export type OpsPongMessage = {
  id: string;
  type?: "pong";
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

/** 상위 API 한 곳의 quota(앱이 주입한 원천, §9.4). */
export type OpsQuotaUsage = {
  limit: number;
  resets_at?: string | null;
  used: number;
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

/** 응답에 섞인 원천 하나의 상태(§2.1-3). `reason`은 분류 코드뿐, 예외 원문 없음. */
export type OpsSourceStatus = {
  checked_at: string;
  name: string;
  reason?: string | null;
  status: "ok" | "stale" | "unavailable";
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

export type OpsUnsubscribeMessage = {
  id: string;
  sub_ids: Array<string>;
  type: "unsubscribe";
};
