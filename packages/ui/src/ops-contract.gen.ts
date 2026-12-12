// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-contract.mjs가 ops-contract.schema.json에서 만든다.

/** 운영 계약 버전(`ops_contract`). */
export const OPS_CONTRACT_VERSION = 1 as const;

/** 동작 응답 `data`. problem+json(409·422·403)은 `OpsProblem`의 `result`·`action_id`. */
export type ActionOutcome = {
  action: string;
  action_id: string;
  effect?: Record<string, unknown> | null;
  reason_code?: string | null;
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected";
  target: ActionTarget;
};

/** `POST {ops}/actions` 본문. 멱등 키는 헤더 `Idempotency-Key`(= 응답 `action_id`). */
export type ActionRequest = {
  action: string;
  confirm_text?: string | null;
  dry_run?: boolean;
  params?: Record<string, unknown>;
  reason?: string | null;
  target: ActionTarget;
};

export type ActionTarget = {
  id: string;
  kind: string;
};

/** 서버가 판정한 가능한 동작. `disabled_reason`이 있으면 보이되 비활성. */
export type AllowedAction = {
  action: string;
  confirm_phrase?: string | null;
  disabled_reason?: string | null;
  label_key?: string | null;
  tier: 0 | 1 | 2 | 3;
};

/** 서버가 닫기 직전. `reconnect_after_ms`는 동시 재연결 폭주를 막는 jitter 힌트. */
export type ByeMessage = {
  code: number;
  reason: string;
  reconnect_after_ms?: number | null;
  type?: "bye";
};

export type CallRecord = {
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

export type Capabilities = {
  actions: Array<string>;
  capabilities: Array<string>;
  ops_contract?: 1;
  topics: Array<string>;
};

export type HeartbeatMessage = {
  delivered_through: Record<string, string>;
  server_time: string;
  type?: "hb";
};

export type HelloMessage = {
  conn_id: string;
  hb_interval_ms: number;
  lease_expires_at: string;
  ledger_id: string;
  max_frame_bytes: number;
  replay: ReplayInfo;
  server_time: string;
  topics_allowed: Array<string>;
  type?: "hello";
};

export type LiveErrorMessage = {
  code: "UNKNOWN_TOPIC" | "SCOPE_DENIED" | "BAD_FILTER" | "TOO_MANY_SUBSCRIPTIONS" | "RATE_LIMITED" | "SINCE_REQUIRED" | "SUB_ID_REUSED" | "BAD_MESSAGE" | "UNAVAILABLE";
  id?: string | null;
  type?: "error";
};

/** 이벤트 envelope. 휘발 topic은 `seq`가 null. */
export type LiveEvent = {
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
export type LivePollData = {
  delivered_through: Record<string, string>;
  events: Array<LiveEvent>;
  ledger_id: string;
  resets: Array<LiveResetItem>;
};

export type LiveResetItem = {
  reason: "window_exceeded" | "backpressure";
  sub_id: string;
};

/** `POST {ops}/live/ticket` 응답 `data`. */
export type LiveTicket = {
  expires_at: string;
  protocol?: "kt-ops-live.v1";
  ticket: string;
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
  page?: PageMeta | null;
  request_id: string;
  sources?: Array<SourceStatus> | null;
};

/** M3 problem+json + 운영 확장 멤버 `result`·`action_id`(§4.9). */
export type OpsProblem = {
  action_id?: string | null;
  code: string;
  detail?: string | null;
  errors?: Array<ProblemFieldError>;
  request_id: string;
  result?: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected" | null;
  status: number;
  title: string;
  type?: string;
};

export type PageMeta = {
  next_cursor?: string | null;
  page_size: number;
  total?: number | null;
};

export type PingMessage = {
  id: string;
  type: "ping";
};

export type PongMessage = {
  id: string;
  type?: "pong";
};

export type ProblemFieldError = {
  field: string;
  message: string;
};

export type ReplayInfo = {
  max_events: number;
  purged_through: string;
};

export type ResetMessage = {
  reason: "window_exceeded" | "backpressure";
  sub_id: string;
  type?: "reset";
};

/** 응답에 섞인 원천 하나의 상태(§2.1-3). `reason`은 분류 코드뿐, 예외 원문 없음. */
export type SourceStatus = {
  checked_at: string;
  name: string;
  reason?: string | null;
  status: "ok" | "stale" | "unavailable";
};

export type SubscribeMessage = {
  id: string;
  subs: Array<SubscriptionSpec>;
  type: "subscribe";
};

export type SubscribedItem = {
  filter?: Record<string, string> | null;
  from_seq: string | null;
  replayed: number;
  sub_id: string;
  topic: string;
};

export type SubscribedMessage = {
  id: string;
  subs: Array<SubscribedItem>;
  type?: "subscribed";
};

export type SubscriptionSpec = {
  filter?: Record<string, string> | null;
  since?: string | null;
  sub_id: string;
  topic: string;
};

export type UnsubscribeMessage = {
  id: string;
  sub_ids: Array<string>;
  type: "unsubscribe";
};
