// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import {
  auditUsername,
  createAuthAuditRecorder,
  createHttpAuthAuditSink,
  OTHER_USERNAME,
  type AuthAuditEvent,
} from "../src/admin-auth-audit.js";

const failure = (reason: string): AuthAuditEvent => ({ eventType: "login", outcome: "denied", reason });

describe("기록할 아이디", () => {
  it("설정된 이름일 때만 그 이름을 쓴다", () => {
    expect(auditUsername(" admin ", "admin")).toBe("admin");
    expect(auditUsername("p4ssw0rd-typed-here", "admin")).toBe(OTHER_USERNAME);
    expect(auditUsername("admin", undefined)).toBe(OTHER_USERNAME);
    expect(auditUsername("  ", "admin")).toBeNull();
  });
});

describe("실패 기록 상한", () => {
  it("사유마다 1분에 정한 건수만 남기고 성공은 늘 남긴다", async () => {
    let at = 0;
    const send = vi.fn(async (_event: AuthAuditEvent) => undefined);
    const onFailure = vi.fn();
    const record = createAuthAuditRecorder({ send, onFailure, now: () => at, failureLimit: { perMinute: 2, reasons: { misconfigured: 3 } } });
    const sent = async (event: AuthAuditEvent, times: number) => {
      send.mockClear();
      for (let index = 0; index < times; index += 1) await record(event);
      return send.mock.calls.length;
    };
    expect(await sent(failure("invalid_credentials"), 5)).toBe(2);
    expect(await sent(failure("rate_limited"), 5)).toBe(1);
    expect(await sent(failure("misconfigured"), 5)).toBe(3);
    expect(await sent({ eventType: "login", outcome: "succeeded" }, 5)).toBe(5);
    expect(onFailure.mock.calls.map(call => call[1])).toEqual(["suppressed", "suppressed", "suppressed"]);
    at = 60_000;
    expect(await sent(failure("invalid_credentials"), 5)).toBe(2);
  });

  it("끌 수 있다", async () => {
    const send = vi.fn(async () => undefined);
    const record = createAuthAuditRecorder({ send, failureLimit: false });
    for (let index = 0; index < 30; index += 1) await record(failure("rate_limited"));
    expect(send).toHaveBeenCalledTimes(30);
  });
});

describe("기록 값", () => {
  it("긴 값을 자르고 제어 문자와 잘린 서러게이트를 지운다", async () => {
    const send = vi.fn(async (_event: AuthAuditEvent) => undefined);
    await createAuthAuditRecorder({ send })({
      eventType: "login", outcome: "succeeded",
      attemptedUsername: `${"a".repeat(63)}🔑`, nextPath: `/${"p".repeat(3000)}`, userAgent: "a\u0000b", reason: "  ",
    });
    const event = send.mock.calls[0]![0];
    expect(event.attemptedUsername).toBe("a".repeat(63));
    expect(event.nextPath).toHaveLength(500);
    expect(event).toMatchObject({ userAgent: "ab", reason: null });
    expect(event).not.toHaveProperty("clientIp");
  });

  it("record 형식은 정한 다섯 칸만 보낸다", async () => {
    const bodies: unknown[] = [];
    const send = createHttpAuthAuditSink({
      url: "http://api.example.test/v1/admin/auth-events",
      format: "record",
      fetch: (async (_url: unknown, init?: RequestInit) => {
        bodies.push(JSON.parse(String(init?.body)));
        return new Response(null, { status: 201 });
      }) as typeof fetch,
    });
    const signal = new AbortController().signal;
    const common = { attemptedUsername: "admin", clientIp: "203.0.113.7", nextPath: "/ops", userAgent: "x", requestId: "r" };
    await send({ eventType: "login", outcome: "denied", reason: "invalid_credentials", ...common }, signal);
    await send({ eventType: "logout", outcome: "succeeded", reason: "user_logout", ...common, clientIp: "[::1]" }, signal);
    expect(bodies).toEqual([
      { type: "login", outcome: "failure", username: "admin", reason: "invalid_credentials", client: "203.0.113.7" },
      { type: "logout", outcome: "success", username: "admin", reason: null, client: null },
    ]);
  });
});
