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

import { trustedClientIp, type HeaderReader } from "./admin-request.js";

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

export type AuthAuditSend = (event: AuthAuditEvent, signal: AbortSignal) => Promise<unknown>;

export type AuthAuditRecorderOptions = {
  send: AuthAuditSend;
  /** 호출자가 기다리는 최대 시간. 기본 2000ms. */
  timeoutMs?: number;
  /** 기록 실패 알림. 원인은 `timeout`·`HTTP 503`·오류 이름 같은 분류만 담는다. */
  onFailure?: (event: Pick<AuthAuditEvent, "eventType" | "outcome">, cause: string) => void;
};

/** 실패해도 예외를 던지지 않는 감사 기록 함수를 만든다. */
export function createAuthAuditRecorder(options: AuthAuditRecorderOptions) {
  const timeoutMs = options.timeoutMs ?? 2000;
  return async function record(event: AuthAuditEvent): Promise<void> {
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
    if (cause !== null) {
      try {
        options.onFailure?.({ eventType: event.eventType, outcome: event.outcome }, cause);
      } catch {
        // 알림 실패도 로그인 응답을 바꾸지 않는다.
      }
    }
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
  fetch?: typeof fetch;
};

/**
 * Map·Geo·Concierge 내부 API의 감사 수집 본문(snake_case)으로 POST한다. 응답 본문은 읽지 않고 닫는다.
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
    const body: Record<string, string | null> = {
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
