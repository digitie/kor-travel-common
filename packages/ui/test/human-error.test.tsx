// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 원천 시험(kor-travel-docker-manager@917126a6adb019257562a85b41c2a00d0be30e06 frontend/src/lib/errors.test.ts)의 우선순위 검사를 주입 사전 기준으로 새로 썼다.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { createErrorHumanizer, errorFactsFromBody, type ErrorFacts } from "../src/human-error.js";
import { InlineError } from "../src/inline-error.js";

class ApiError extends Error {
  constructor(public facts: ErrorFacts) {
    super(facts.raw);
  }
}

const humanize = createErrorHumanizer({
  read: (error) => (error instanceof ApiError ? error.facts : null),
  codes: { RATE_LIMITED: { title: "요청이 너무 많아 잠시 차단됐습니다.", hint: "잠시 후 다시 시도하세요." } },
});

const apiError = (status: number, body: unknown, requestId: string | null = null) =>
  new ApiError(errorFactsFromBody(status, JSON.stringify(body), requestId));

describe("humanizeError 우선순위", () => {
  it("코드 사전이 서버 메시지보다 앞선다", () => {
    const result = humanize(apiError(429, { detail: { code: "RATE_LIMITED", message: "too many" } }, "req-1"), "로그인");
    expect(result.title).toBe("로그인 실패 — 요청이 너무 많아 잠시 차단됐습니다.");
    expect(result.requestId).toBe("req-1");
    expect(result.raw).toContain("RATE_LIMITED");
  });

  it("서버 메시지가 상태 코드 문구보다 앞서고 안내는 상태 코드에서 빌린다", () => {
    const result = humanize(apiError(409, { detail: "이미 실행 중입니다." }), "실행");
    expect(result.title).toBe("실행 실패 — 이미 실행 중입니다.");
    expect(result.hint).toBe("다른 작업이 진행 중일 수 있습니다. 아래 원문을 확인하세요.");
  });

  it("401·403은 서버 문장과 어긋나지 않도록 일반 안내를 쓴다", () => {
    const result = humanize(apiError(401, { detail: "현재 비밀번호가 일치하지 않습니다." }), "비밀번호 변경");
    expect(result.title).toBe("비밀번호 변경 실패 — 현재 비밀번호가 일치하지 않습니다.");
    expect(result.hint).toBe("아래 원문을 확인하세요.");
  });

  it("RFC 7807 detail과 최상위 code를 읽는다", () => {
    const facts = errorFactsFromBody(409, JSON.stringify({ title: "Conflict", detail: "이미 실행 중", code: "BUSY" }));
    expect(facts).toMatchObject({ code: "BUSY", serverMessage: "이미 실행 중" });
  });

  it("메시지가 없으면 상태 코드 문구, 그것도 없으면 일반 실패다", () => {
    expect(humanize(apiError(404, {}), "삭제").title).toBe("삭제 실패 — 대상을 찾을 수 없습니다.");
    expect(humanize(apiError(418, "not json"), "삭제")).toMatchObject({ title: "삭제 실패", hint: "아래 원문을 확인하세요." });
  });

  it("사전 조회는 자기 속성만 본다", () => {
    expect(humanize(apiError(400, { code: "toString" }), "저장").title).toBe("저장 실패 — 요청 내용이 올바르지 않습니다.");
  });

  it("서버 응답이 아니거나 읽기가 던져도 던지지 않는다", () => {
    expect(humanize(new TypeError("Failed to fetch"), "조회")).toMatchObject({ title: "조회 실패", raw: "Failed to fetch" });
    const throwing = createErrorHumanizer({ read: () => { throw new Error("x"); } });
    expect(throwing("문자열", "")).toMatchObject({ title: "실패", raw: "문자열" });
    const malformed = createErrorHumanizer({ read: () => ({ raw: 1, code: {}, serverMessage: 5, status: 404 } as never) });
    expect(malformed(null, "조회")).toMatchObject({ title: "조회 실패 — 대상을 찾을 수 없습니다.", raw: "1" });
  });
});

describe("InlineError", () => {
  it("제목·안내·요청 번호를 바로 보이고 원문은 접어 둔다", async () => {
    const error = humanize(apiError(500, { detail: "boom" }, "abc-123"), "저장");
    const { container } = render(<InlineError error={error} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveAttribute("data-slot", "inline-error");
    expect(alert).toHaveTextContent("저장 실패 — boom");
    expect(screen.getByText("abc-123")).toBeVisible();
    expect(screen.getByRole("button", { name: "요청 번호 복사" })).toBeVisible();
    const raw = container.querySelector('[data-slot="inline-error-raw"]') as HTMLDetailsElement;
    expect(raw.open).toBe(false);
    await userEvent.click(screen.getByText("자세히"));
    expect(raw.open).toBe(true);
    expect(raw).toHaveTextContent('{"detail":"boom"}');
  });

  it("원문과 요청 ID가 없으면 그 영역을 그리지 않는다", () => {
    const { container } = render(<InlineError error={{ title: "실패", hint: "다시", raw: "" }} />);
    expect(container.querySelector('[data-slot="inline-error-raw"]')).toBeNull();
    expect(container.querySelector('[data-slot="inline-error-request-id"]')).toBeNull();
  });
});
