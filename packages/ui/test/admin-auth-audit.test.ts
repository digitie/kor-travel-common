// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  AUTH_AUDIT_REASONS,
  auditUsername,
  createAuthAuditRecorder,
  createHttpAuthAuditSink,
  DROPPED_REASON,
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
  beforeEach(() => void vi.useFakeTimers({ now: 1_800_000_000_000 }));
  afterEach(() => void vi.useRealTimers());

  function recorder(failureLimit?: Parameters<typeof createAuthAuditRecorder>[0]["failureLimit"]) {
    const send = vi.fn(async (_event: AuthAuditEvent) => undefined);
    const record = createAuthAuditRecorder({ send, failureLimit });
    return async (event: AuthAuditEvent, times: number) => {
      send.mockClear();
      for (let index = 0; index < times; index += 1) await record(event);
      return send.mock.calls.map(([sent]) => sent);
    };
  }
  const from = (clientIp: string | null, reason = "invalid_credentials") => ({ ...failure(reason), clientIp });

  it("접속자와 사유마다 따로 세고 성공은 늘 남긴다", async () => {
    const sent = recorder({ perMinute: 2, reasons: { misconfigured: 3 } });
    expect(await sent(from("203.0.113.7"), 5)).toHaveLength(2);
    expect(await sent(from("203.0.113.8"), 5)).toHaveLength(2);
    expect(await sent(from("2001:db8::1"), 1)).toHaveLength(1);
    expect(await sent(from("2001:db8::2"), 5)).toHaveLength(1);
    expect(await sent(from(null), 5)).toHaveLength(2);
    expect(await sent(from("203.0.113.7", "rate_limited"), 5)).toHaveLength(1);
    expect(await sent(from("203.0.113.7", "misconfigured"), 5)).toHaveLength(3);
    expect(await sent({ eventType: "login", outcome: "succeeded" }, 5)).toHaveLength(5);
  });

  it("모두 합친 상한이 있고, 버린 건수를 1분에 한 줄로 남긴다", async () => {
    const send = vi.fn(async (_event: AuthAuditEvent) => undefined);
    const record = createAuthAuditRecorder({ send, failureLimit: { totalPerMinute: 3 } });
    for (let host = 1; host <= 10; host += 1) await record(from(`203.0.113.${host}`));
    expect(send).toHaveBeenCalledTimes(3);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(send).toHaveBeenCalledTimes(4);
    expect(send.mock.lastCall![0]).toEqual({ eventType: "login", outcome: "denied", reason: `${DROPPED_REASON}.7` });
    await record(from("203.0.113.1"));
    expect(send).toHaveBeenCalledTimes(5);
    await vi.advanceTimersByTimeAsync(120_000);
    expect(send).toHaveBeenCalledTimes(5);
  });

  it("남기는 사유는 모든 앱의 수집 API가 받는 글자만 쓴다", async () => {
    const send = vi.fn(async (_event: AuthAuditEvent) => undefined);
    const record = createAuthAuditRecorder({ send, failureLimit: { perMinute: 1 } });
    for (const reason of AUTH_AUDIT_REASONS) for (let count = 0; count < 1200; count += 1) await record(failure(reason));
    await vi.advanceTimersByTimeAsync(60_000);
    const reasons = send.mock.calls.map(([event]) => event.reason);
    expect(reasons).toEqual([...AUTH_AUDIT_REASONS, `${DROPPED_REASON}.${AUTH_AUDIT_REASONS.length * 1199}`]);
    // Weather의 AuthEventRequest.reason과 같은 형식이다.
    for (const reason of reasons) expect(reason).toMatch(/^[a-z0-9_.-]{1,64}$/);
  });

  it("끌 수 있다", async () => {
    expect(await recorder(false)(failure("rate_limited"), 700)).toHaveLength(700);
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
