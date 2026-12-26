// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/** 요청 번호로 받는 모양. 공백, 꺾쇠, 줄바꿈이 있거나 64자를 넘으면 버린다. */
const REQUEST_ID = /^[0-9A-Za-z._:-]{1,64}$/;
const NOTE = / \(요청 번호 ([0-9A-Za-z._:-]{1,64})\)$/;

function valid(value: unknown): string | null {
  return typeof value === "string" && REQUEST_ID.test(value) ? value : null;
}

function field(value: unknown, key: string): unknown {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>)[key] : undefined;
}

/**
 * 오류 응답에서 요청 번호를 꺼낸다. 본문의 `request_id`가 먼저고, 없으면 `X-Request-ID` 헤더다.
 * 본문은 읽은 객체와 문자열을 모두 받는다. `detail`이나 `error` 안에 든 값도 찾는다.
 */
export function readRequestId(body: unknown, headers?: Pick<Headers, "get"> | null): string | null {
  let parsed = body;
  if (typeof body === "string") {
    try {
      parsed = JSON.parse(body);
    } catch {
      parsed = null;
    }
  }
  return [parsed, field(parsed, "detail"), field(parsed, "error")].map((part) => valid(field(part, "request_id"))).find(Boolean)
    ?? valid(headers?.get("x-request-id"));
}

/** {@link readRequestId}를 응답 하나로 부른다. 본문을 읽으므로 본문이 더 필요 없을 때만 쓴다. */
export async function responseRequestId(response: Response): Promise<string | null> {
  return readRequestId(await response.text().catch(() => null), response.headers);
}

/** 공개 화면에서 보일 요청 번호. 서버 오류(5xx)일 때만 준다. 입력이 틀린 오류에 번호를 보이면 할 일이 흐려진다. */
export function publicRequestId(status: number, requestId: string | null | undefined): string | null {
  return status >= 500 && status <= 599 ? valid(requestId) : null;
}

/** 오류 문구 끝에 요청 번호를 붙인다. 번호가 없거나 모양이 이상하면 문구만 준다. */
export function withRequestId(message: string, requestId: string | null | undefined): string {
  const id = valid(requestId);
  return id && !NOTE.test(message) ? `${message} (요청 번호 ${id})` : message;
}

/** {@link withRequestId}가 붙인 번호를 다시 나눈다. 화면은 문구와 번호를 따로 그린다. */
export function splitRequestId(text: string): { message: string; requestId: string | null } {
  const found = NOTE.exec(text);
  return found ? { message: text.slice(0, found.index), requestId: found[1]! } : { message: text, requestId: null };
}

/**
 * 던진 오류의 문구를 화면에 보여도 되면 그대로 준다. {@link withRequestId}로 번호를 붙인 문구만 화면에 보일 글로 본다.
 * 그 밖의 문구는 주소나 비밀값이 든 원문일 수 있어 null이다.
 */
export function thrownMessage(error: unknown): string | null {
  return error instanceof Error && splitRequestId(error.message).requestId ? error.message : null;
}

/** 던진 오류에서 요청 번호만 꺼낸다. 오류의 `requestId`가 먼저고, 없으면 {@link withRequestId}로 붙인 번호다. */
export function thrownRequestId(error: unknown): string | null {
  return valid(field(error, "requestId")) ?? (error instanceof Error ? splitRequestId(error.message).requestId : null);
}
