// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-docker-manager@917126a6adb019257562a85b41c2a00d0be30e06 frontend/src/lib/errors.ts (GPL-3.0-or-later)
// Modified: 2026-12-17 — 앱 오류 코드 사전과 예외 읽기를 주입받고 일반 상태 문구만 공용으로 둔다.

import { readRequestId } from "./request-id.js";

/**
 * 사용자에게 보여 줄 오류 표현. `title`은 무슨 일이 있었는지, `hint`는 다음에 할 일,
 * `raw`는 접어 둘 원문이다. 원문은 운영자가 이슈에 붙여 넣을 값이므로 버리지 않는다.
 */
export type HumanError = {
  title: string;
  hint: string;
  raw: string;
  /** 서버 로그·감사 행과 잇는 요청 번호. 클라이언트 자체 오류이거나 헤더가 없으면 비운다. */
  requestId?: string | null;
};

export type HumanMessage = { title: string; hint: string };

/** 앱의 예외 객체에서 읽어 낸 사실. 앱의 `ApiError` 같은 형식은 `read`가 이 모양으로 바꾼다. */
export type ErrorFacts = {
  status?: number | null;
  code?: string | null;
  /** 서버가 사람에게 보여 주려고 쓴 문장. 있으면 상태 코드 문구보다 우선한다. */
  serverMessage?: string | null;
  raw: string;
  requestId?: string | null;
};

/** 앱 사전에 없는 상태 코드의 기본 문구. 특정 앱의 화면이나 조치를 가정하지 않는다. */
export const DEFAULT_STATUS_MESSAGES: Readonly<Record<number, HumanMessage>> = Object.freeze({
  400: { title: "요청 내용이 올바르지 않습니다.", hint: "입력값을 확인한 뒤 다시 시도하세요." },
  401: { title: "로그인이 필요합니다.", hint: "세션이 만료됐습니다. 다시 로그인하세요." },
  403: { title: "이 작업을 할 권한이 없습니다.", hint: "접속 주소와 계정 권한을 확인하세요." },
  404: { title: "대상을 찾을 수 없습니다.", hint: "이미 삭제됐을 수 있습니다. 새로고침 후 다시 확인하세요." },
  409: { title: "지금은 이 작업을 할 수 없는 상태입니다.", hint: "다른 작업이 진행 중일 수 있습니다. 아래 원문을 확인하세요." },
  413: { title: "요청이 너무 큽니다.", hint: "보내는 내용을 줄여서 다시 시도하세요." },
  422: { title: "입력값을 처리할 수 없습니다.", hint: "아래 원문에서 어느 값이 문제인지 확인하세요." },
  429: { title: "요청이 너무 많습니다.", hint: "잠시 후 다시 시도하세요." },
  500: { title: "서버 내부에서 오류가 발생했습니다.", hint: "아래 원문과 요청 번호를 운영자에게 전달하세요." },
  502: { title: "서버가 뒤쪽 서비스의 응답을 받지 못했습니다.", hint: "잠시 후 다시 시도하세요. 반복되면 운영자에게 알리세요." },
  503: { title: "서버가 아직 요청을 받을 준비가 되지 않았습니다.", hint: "잠시 후 다시 시도하세요." },
  504: { title: "서버 응답 시간이 초과됐습니다.", hint: "작업이 서버에서 계속 진행됐을 수 있습니다. 새로고침으로 결과를 먼저 확인하세요." },
});

export const DEFAULT_FALLBACK_HINT = "아래 원문을 확인하세요.";
export const DEFAULT_NETWORK_HINT = "서버에 연결하지 못했을 수 있습니다. 네트워크와 서버 상태를 확인하세요.";

export type ErrorHumanizerOptions = {
  /** 예외에서 사실을 읽는다. 서버 응답이 아니면 null. 던지면 서버 응답이 아닌 것으로 본다. */
  read: (error: unknown) => ErrorFacts | null | undefined;
  /** 앱 계약 오류 코드 → 문구. 서버 메시지보다 우선한다. */
  codes?: Readonly<Record<string, HumanMessage>>;
  /** 상태 코드 문구. 기본은 {@link DEFAULT_STATUS_MESSAGES}. 일부만 바꾸려면 펼쳐서 덮는다. */
  statuses?: Readonly<Record<number, HumanMessage>>;
  fallbackHint?: string;
  /** 서버 응답이 아닌 예외(연결 실패·클라이언트 오류)의 안내. */
  networkHint?: string;
};

function own<T>(table: Readonly<Record<string | number, T>>, key: string | number): T | undefined {
  return Object.prototype.hasOwnProperty.call(table, key) ? table[key] : undefined;
}

function textOf(value: unknown): string {
  if (value instanceof Error) return value.message;
  try {
    return String(value);
  } catch {
    return "";
  }
}

function prefix(action: string, detail?: string): string {
  const head = typeof action === "string" && action.trim() ? `${action.trim()} 실패` : "실패";
  return detail ? `${head} — ${detail}` : head;
}

/**
 * 어떤 예외든 사람이 읽을 형태로 바꾸는 함수를 만든다. 만들어진 함수는 던지지 않는다.
 *
 * 우선순위는 **코드 사전 → 서버 메시지 → 상태 코드 문구**다. 서버 메시지를 쓸 때 안내는 상태 코드 문구에서
 * 빌리되, 401·403은 서버 문장과 어긋날 수 있어 `fallbackHint`를 쓴다. 서버가 정확히 쓴 안내를 상태 코드의
 * 일반 문구가 덮으면 운영자가 엉뚱한 조치를 하게 된다.
 */
export function createErrorHumanizer({
  read,
  codes = {},
  statuses = DEFAULT_STATUS_MESSAGES,
  fallbackHint = DEFAULT_FALLBACK_HINT,
  networkHint = DEFAULT_NETWORK_HINT,
}: ErrorHumanizerOptions) {
  return function humanizeError(error: unknown, action: string): HumanError {
    let facts: ErrorFacts | null | undefined;
    try {
      facts = read(error);
    } catch {
      facts = null;
    }
    if (!facts) return { title: prefix(action), hint: networkHint, raw: textOf(error) };
    // read가 형식을 어겨도 던지지 않도록 필드마다 형식을 다시 확인한다.
    const raw = typeof facts.raw === "string" ? facts.raw : textOf(facts.raw ?? "");
    const requestId = typeof facts.requestId === "string" && facts.requestId ? facts.requestId : null;
    const byCode = typeof facts.code === "string" && facts.code ? own(codes, facts.code) : undefined;
    if (byCode) return { title: prefix(action, byCode.title), hint: byCode.hint, raw, requestId };
    const byStatus = typeof facts.status === "number" ? own(statuses, facts.status) : undefined;
    const serverMessage = typeof facts.serverMessage === "string" ? facts.serverMessage.trim() : "";
    if (serverMessage) {
      // 401·403의 상태 안내("세션이 만료됐습니다" 등)는 비밀번호 불일치 같은 서버 문장과 어긋날 수 있다.
      const hint = facts.status === 401 || facts.status === 403 ? fallbackHint : byStatus?.hint ?? fallbackHint;
      return { title: prefix(action, serverMessage), hint, raw, requestId };
    }
    if (byStatus) return { title: prefix(action, byStatus.title), hint: byStatus.hint, raw, requestId };
    return { title: prefix(action), hint: fallbackHint, raw, requestId };
  };
}

function stringField(record: Record<string, unknown>, key: string): string | null {
  const value = record[key];
  return typeof value === "string" && value.trim() ? value : null;
}

/**
 * 응답 본문 문자열에서 코드와 서버 메시지를 읽는다. 다음 모양을 받는다.
 * - FastAPI `{"detail": "문장"}`·`{"detail": {"code", "message"}}`
 * - RFC 7807 `{"type", "title", "detail", "code"?}`
 * - `{"code", "message"}`
 * JSON이 아니거나 모양이 다르면 코드와 메시지 없이 원문만 남긴다.
 * 요청 번호는 본문의 `request_id`가 먼저고, 없으면 넘긴 값(응답 헤더)이다.
 */
export function errorFactsFromBody(
  status: number | null,
  raw: string,
  requestId: string | null = null,
): ErrorFacts {
  const facts: ErrorFacts = { status, raw, requestId: readRequestId(raw, { get: () => requestId }), code: null, serverMessage: null };
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return facts;
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return facts;
  const body = parsed as Record<string, unknown>;
  const detail = body.detail;
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const inner = detail as Record<string, unknown>;
    facts.code = stringField(inner, "code");
    facts.serverMessage = stringField(inner, "message") ?? stringField(inner, "detail");
    return facts;
  }
  facts.code = stringField(body, "code");
  facts.serverMessage =
    (typeof detail === "string" && detail.trim() ? detail : null) ?? stringField(body, "message");
  return facts;
}
