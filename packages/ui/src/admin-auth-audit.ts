// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-admin/frontend/src/lib/auth-audit.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-concierge@6944497 frontend/src/lib/auth-audit.ts
// Modified: 2026-12-17 — 전송 대상·헤더를 주입형으로 바꾸고 신호를 따르지 않는 fetch에도 대기 상한을 보장한다.

/**
 * 서버 전용. 관리 UI 로그인·로그아웃 감사 기록.
 *
 * 로그인 가용성이 감사 저장소에 종속되지 않도록 기록은 절대 예외를 던지지 않고, 전송이 멈춰도
 * `timeoutMs` 뒤에는 반환한다. 실패 알림에는 사건 종류와 원인 분류만 넘기며 사용자명·헤더·비밀은
 * 넘기지 않는다.
 */

import { clientIpBucket, trustedClientIp, type HeaderReader } from "./admin-request.js";

export type AuthAuditEvent = {
  eventType: "login" | "logout";
  outcome: "succeeded" | "failed" | "denied";
  attemptedUsername?: string | null;
  nextPath?: string | null;
  /** 짧은 분류 코드(예: `invalid_credentials`, `rate_limited`, `misconfigured`). */
  reason?: string | null;
  clientIp?: string | null;
  requestId?: string | null;
  userAgent?: string | null;
};

/** 설정된 관리자 이름과 다른 아이디로 시도했을 때 남기는 값. 입력한 글자는 저장하지 않는다. */
export const OTHER_USERNAME = "다른 아이디";

/**
 * 기록에 남길 아이디. 설정된 이름과 같을 때만 그 이름을 쓴다. 아이디 칸에 비밀번호를 잘못 넣어도 기록에 남지
 * 않는다. 빈 입력은 null이다.
 */
export function auditUsername(attempted: string | null | undefined, configured: string | null | undefined): string | null {
  const value = attempted?.trim();
  if (!value) return null;
  const name = configured?.trim();
  return name && value === name ? name : OTHER_USERNAME;
}

/** 여섯 앱의 수집 API가 모두 받는 길이. 넘는 값 때문에 기록 전체가 거절되지 않게 자른다. */
const FIELD_LIMITS = { attemptedUsername: 64, reason: 64, clientIp: 64, nextPath: 500, userAgent: 500, requestId: 128 } as const;

function bounded(value: string | null | undefined, max: number): string | null {
  if (typeof value !== "string") return null;
  // 자른 자리에 남은 짝 없는 서러게이트는 저장소의 UTF-8 변환을 깨뜨린다.
  const text = value.replace(/\p{Cc}/gu, "").trim().slice(0, max).replace(/[\ud800-\udbff]$/, "");
  return text || null;
}

function normalizeEvent(event: AuthAuditEvent): AuthAuditEvent {
  const result: AuthAuditEvent = { eventType: event.eventType, outcome: event.outcome };
  for (const [key, max] of Object.entries(FIELD_LIMITS) as [keyof typeof FIELD_LIMITS, number][]) {
    if (event[key] !== undefined) result[key] = bounded(event[key], max);
  }
  return result;
}

export type AuthAuditFailureLimit = {
  /** 한 접속자(`clientIpBucket`)의 같은 사유를 1분에 몇 건까지 남길지. 기본 20. 주소를 모르면 한 접속자로 본다. */
  perMinute?: number;
  /** 사유마다 다른 상한. 기본은 `{ rate_limited: 1 }`이고 준 값이 덮어쓴다. */
  reasons?: Readonly<Record<string, number>>;
  /** 모든 접속자와 사유를 합쳐 1분에 몇 건까지 남길지. 기본 600. */
  totalPerMinute?: number;
};

/**
 * 공용 로그인이 남기는 사유. 수집 API가 `^[a-z0-9_.-]+$`만 받는 앱이 있어 이 글자로만 짓는다. 다른 글자를 쓰면 기록이
 * 거절된다.
 */
export const AUTH_AUDIT_REASONS = [
  "authenticated", "invalid_credentials", "rate_limited", "misconfigured", "rate_limit_unavailable",
  "password_state_unavailable", "session_state_unavailable", "invalid_origin", "invalid_json", "body_too_large",
  "user_logout",
] as const;
export type AuthAuditReason = (typeof AUTH_AUDIT_REASONS)[number];

/** 상한 때문에 남기지 않은 건수를 알리는 기록의 사유. 뒤에 건수가 붙는다(예: `records_dropped.37`). */
export const DROPPED_REASON = "records_dropped";
const WINDOW_MS = 60_000;

export type AuthAuditSend = (event: AuthAuditEvent, signal: AbortSignal) => Promise<unknown>;

export type AuthAuditRecorderOptions = {
  send: AuthAuditSend;
  /** 호출자가 기다리는 최대 시간. 기본 2000ms. */
  timeoutMs?: number;
  /**
   * 실패 기록의 상한. 로그인 실패는 인증 없이 누구나 만들 수 있으므로 기록이 시도 수만큼 늘지 않게 한다. 성공은
   * 늘 남긴다. 남기지 않은 것이 있으면 1분이 끝날 때 건수를 한 줄로 남긴다(`DROPPED_REASON`). 기록을 세어 로그인을
   * 제한하는 앱은 `false`로 끈다.
   */
  failureLimit?: AuthAuditFailureLimit | false;
  /** 기록하지 못했을 때의 알림. 원인은 `timeout`·`HTTP 503`·오류 이름 같은 분류만 담는다. */
  onFailure?: (event: Pick<AuthAuditEvent, "eventType" | "outcome">, cause: string) => void;
};

/** 실패해도 예외를 던지지 않는 감사 기록 함수를 만든다. */
export function createAuthAuditRecorder(options: AuthAuditRecorderOptions) {
  const timeoutMs = options.timeoutMs ?? 2000;
  const { perMinute = 20, totalPerMinute = 600, reasons } = options.failureLimit || {};
  const limits: Record<string, number> = { rate_limited: 1, ...reasons };
  const counts = new Map<string, number>();
  let windowEnd = 0;
  let kept = 0;
  let dropped: { eventType: AuthAuditEvent["eventType"]; count: number } | null = null;

  function notify(event: AuthAuditEvent, cause: string) {
    try {
      options.onFailure?.({ eventType: event.eventType, outcome: event.outcome }, cause);
    } catch {
      // 알림 실패도 로그인 응답을 바꾸지 않는다.
    }
  }

  function closeWindow() {
    const last = dropped;
    counts.clear();
    kept = 0;
    dropped = null;
    if (last) void deliver({ eventType: last.eventType, outcome: "denied", reason: `${DROPPED_REASON}.${last.count}` });
  }

  function suppressed(event: AuthAuditEvent): boolean {
    if (options.failureLimit === false || event.outcome === "succeeded") return false;
    const at = Date.now();
    if (at >= windowEnd) {
      closeWindow();
      windowEnd = at + WINDOW_MS;
    }
    const reason = event.reason ?? "";
    const limit = Object.hasOwn(limits, reason) ? limits[reason]! : perMinute;
    const key = `${reason}|${clientIpBucket(event.clientIp) ?? ""}`;
    const count = counts.get(key) ?? 0;
    if (count < limit && kept < totalPerMinute) {
      counts.set(key, count + 1);
      kept += 1;
      return false;
    }
    if (!dropped) {
      dropped = { eventType: event.eventType, count: 0 };
      // 뒤이은 실패가 없어도 1분이 끝나면 남긴다. 이 타이머가 프로세스 종료를 붙잡지는 않는다.
      const end = windowEnd;
      const timer: unknown = setTimeout(() => {
        if (windowEnd === end) closeWindow();
      }, end - at);
      (timer as { unref?: () => void }).unref?.();
    }
    dropped.count += 1;
    return true;
  }

  async function deliver(event: AuthAuditEvent): Promise<void> {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const deadline = new Promise<"timeout">((resolve) => {
      timer = setTimeout(() => {
        controller.abort();
        resolve("timeout");
      }, timeoutMs);
    });
    let cause: string | null = null;
    try {
      const sent = Promise.resolve()
        .then(() => options.send(event, controller.signal))
        .then(() => "sent" as const);
      // 전송이 대기 상한 뒤에 실패해도 처리되지 않은 거부로 남지 않게 한다.
      sent.catch(() => undefined);
      if ((await Promise.race([sent, deadline])) === "timeout") cause = "timeout";
    } catch (error) {
      cause = error instanceof Error ? error.message.startsWith("HTTP ") ? error.message : error.name : "unknown error";
    } finally {
      clearTimeout(timer);
    }
    if (cause !== null) notify(event, cause);
  }

  return async function record(input: AuthAuditEvent): Promise<void> {
    const event = normalizeEvent(input);
    if (!suppressed(event)) await deliver(event);
  };
}

export type AuthAuditRecorder = ReturnType<typeof createAuthAuditRecorder>;

export type HttpAuthAuditSinkOptions = {
  /** 감사 수집 주소(예: 내부 API `/v1/admin/auth-events`). */
  url: string | URL | (() => string | URL | undefined);
  /** 내부 API 인증·행위자 헤더. */
  headers?: Record<string, string> | (() => Record<string, string>);
  /** 요청마다 새 `idempotency-key`를 붙인다. 기본 참. */
  idempotencyKey?: boolean;
  /**
   * 요청 ID를 보내는 자리. 기본 `body`(본문 `request_id`). 본문에 모르는 키를 거부하는 수집 DTO(예: Geo
   * `extra="forbid"`)는 `header`(`x-request-id` 헤더로만) 또는 `omit`(보내지 않음)을 고른다.
   */
  requestIdIn?: "body" | "header" | "omit";
  /**
   * 수집 API의 본문 모양. 기본 `event`는 Map·Geo·Concierge, `record`는 `AuthEventRecord`와 같은 Weather·Transport·
   * Forest의 `{type, outcome: success|failure, username, reason, client}`다. `record`는 이동 경로·User-Agent·요청 ID를
   * 보내지 않고 성공의 사유는 비운다.
   */
  format?: "event" | "record";
  fetch?: typeof fetch;
};

/**
 * 내부 API의 감사 수집 본문으로 POST한다(`format` 참고). 응답 본문은 읽지 않고 닫는다.
 * 2xx가 아니면 `HTTP <status>` 오류를 던진다(기록 함수가 받아 분류만 남긴다).
 */
export function createHttpAuthAuditSink(options: HttpAuthAuditSinkOptions): AuthAuditSend {
  return async (event, signal) => {
    const url = typeof options.url === "function" ? options.url() : options.url;
    if (!url) throw new Error("HTTP unconfigured");
    const headers = new Headers({ "content-type": "application/json" });
    const extra = typeof options.headers === "function" ? options.headers() : options.headers;
    for (const [key, value] of Object.entries(extra ?? {})) headers.set(key, value);
    if (options.idempotencyKey !== false) headers.set("idempotency-key", crypto.randomUUID());
    const requestIdIn = options.requestIdIn ?? "body";
    // 헤더에 넣을 수 없는 값이면 그 감사 기록을 잃지 않도록 요청 ID만 뺀다.
    if (requestIdIn === "header" && event.requestId && /^[!-~]{1,256}$/.test(event.requestId)) {
      headers.set("x-request-id", event.requestId);
    }
    const succeeded = event.outcome === "succeeded";
    const body: Record<string, string | null> = options.format === "record" ? {
      type: event.eventType,
      outcome: succeeded ? "success" : "failure",
      username: event.attemptedUsername?.trim() || null,
      reason: succeeded ? null : event.reason ?? null,
      client: event.clientIp && /^[0-9A-Za-z:._-]+$/.test(event.clientIp) ? event.clientIp : null,
    } : {
      attempted_username: event.attemptedUsername?.trim() || null,
      client_ip: event.clientIp ?? null,
      event_type: event.eventType,
      next_path: event.nextPath ?? null,
      outcome: event.outcome,
      reason: event.reason ?? null,
      request_id: event.requestId ?? null,
      user_agent: event.userAgent ?? null,
    };
    if (requestIdIn !== "body") delete body.request_id;
    const response = await (options.fetch ?? fetch)(url, {
      method: "POST",
      headers,
      cache: "no-store",
      redirect: "error",
      signal,
      body: JSON.stringify(body),
    });
    await response.body?.cancel().catch(() => undefined);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
  };
}

/**
 * 요청에서 감사 문맥(신뢰한 클라이언트 IP·요청 ID·User-Agent)을 채운다. 신뢰 프록시가 없으면
 * IP는 null이고, 요청 ID는 `trustRequestId`일 때만 채운다.
 */
export function auditContextFromRequest(
  request: { headers: HeaderReader },
  options: { trustedProxyHops: number; realIpHeader?: string; trustRequestId?: boolean },
): Pick<AuthAuditEvent, "clientIp" | "requestId" | "userAgent"> {
  // 브라우저가 보낸 요청 ID는 감사 행의 상관 키를 위조할 수 있으므로, 앞단 프록시가 덮어쓴다고
  // 명시(`trustRequestId`)했을 때만 쓴다.
  const requestId = options.trustRequestId === true ? request.headers.get("x-request-id")?.trim() : undefined;
  return {
    clientIp: trustedClientIp(request, options),
    requestId: requestId && /^[0-9A-Za-z._:-]{1,128}$/.test(requestId) ? requestId : null,
    userAgent: request.headers.get("user-agent")?.slice(0, 512) ?? null,
  };
}
