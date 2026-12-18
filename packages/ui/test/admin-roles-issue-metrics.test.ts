// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// 원천 시험(kor-travel-geo@dc034937 kor-travel-geo-ui/tests/unit/admin-roles-issue-metrics*.test.ts)의 검사 항목을 필수 Origin·세션 옵션 기준으로 새로 썼다.
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";

import {
  ADMIN_ROLES_ISSUE_MAX_ENTRIES, ADMIN_ROLES_ISSUE_MAX_REPORT_BYTES, createAdminRolesIssueMetrics, parseAdminRolesIssueReport,
} from "../src/admin-metrics.js";
import { ADMIN_ROLES_ISSUES } from "../src/admin-roles-issues.js";

let counter = 0;
const nextPrefix = () => `kt_t${counter++}`;
const ORIGIN = "http://app.test";

type Overrides = Partial<Parameters<typeof createAdminRolesIssueMetrics>[0]>;
function make(overrides: Overrides = {}) {
  const prefix = overrides.prefix ?? nextPrefix();
  const getSessionKey = vi.fn((request: Request) => request.headers.get("x-session"));
  const isAllowedOrigin = vi.fn((request: Request) => request.headers.get("origin") === ORIGIN);
  const metrics = createAdminRolesIssueMetrics({ prefix, isAllowedOrigin, getSessionKey, ...overrides });
  return { prefix, metrics, getSessionKey, isAllowedOrigin };
}

function post(body: unknown, headers: Record<string, string> = { origin: ORIGIN, "x-session": "s1" }, raw = false): Request {
  return new Request("http://app.test/api/metrics/admin-roles-issues", {
    method: "POST", body: raw ? (body as string) : JSON.stringify(body), headers,
  });
}

function value(text: string, name: string, labels = ""): number {
  const match = new RegExp(`^${name}${labels ? `\\{${labels.replace(/[{}]/g, "")}\\}` : ""} (\\S+)$`, "m").exec(text);
  if (!match) throw new Error(`${name}${labels} 없음\n${text}`);
  return Number(match[1]);
}

const counts = (m: ReturnType<typeof make>) => {
  const text = m.metrics.render();
  return {
    ...Object.fromEntries(ADMIN_ROLES_ISSUES.map((issue) => [issue, value(text, `${m.prefix}_admin_roles_issues_total`, `issue="${issue}"`)])),
    dropped: value(text, `${m.prefix}_admin_roles_issue_reports_dropped_total`),
  } as Record<string, number>;
};

describe("parseAdminRolesIssueReport", () => {
  it("닫힌 어휘를 어휘 순서로 접고 모르는 형식 맞는 값은 센다", () => {
    expect(parseAdminRolesIssueReport({ issues: ["unknown-role", "missing", "missing", "future-kind"], extra: 1 }))
      .toEqual({ issues: ["missing", "unknown-role"], unknown: 1 });
  });

  it("모양이 틀리면 전체를 거절한다", () => {
    const bad: unknown[] = [
      null, [], "x", 1, {}, { issues: [] }, { issues: "missing" }, { issues: [1] }, { issues: [null] }, { issues: ["Missing"] },
      { issues: ["missing "] }, { issues: ["a".repeat(33)] }, { issues: ["1abc"] }, { issues: ["a_b"] }, { issues: [{}] },
      { issues: Array.from({ length: ADMIN_ROLES_ISSUE_MAX_ENTRIES + 1 }, () => "missing") },
    ];
    for (const payload of bad) expect(parseAdminRolesIssueReport(payload), JSON.stringify(payload)).toBeNull();
  });

  it("constructor 같은 프로토타입 이름은 어휘 밖 항목일 뿐이고 __proto__는 형식 오류다", () => {
    expect(parseAdminRolesIssueReport({ issues: ["constructor", "valueof"] })).toEqual({ issues: [], unknown: 2 });
    expect(parseAdminRolesIssueReport({ issues: ["__proto__"] })).toBeNull();
  });
});

describe("createAdminRolesIssueMetrics", () => {
  it("닫힌 다섯 값과 dropped를 0부터 내보낸다", () => {
    const m = make();
    expect(counts(m)).toEqual({ missing: 0, "not-array": 0, "invalid-entry": 0, "unknown-role": 0, "too-many": 0, dropped: 0 });
    expect(m.metrics.render().match(/^# TYPE .*counter$/gm)).toHaveLength(2);
  });

  it("필수 옵션이 없거나 접두어가 틀리면 만들 때 던진다", () => {
    const base = { isAllowedOrigin: () => true, getSessionKey: () => "k" };
    expect(() => createAdminRolesIssueMetrics({ prefix: nextPrefix(), getSessionKey: base.getSessionKey } as never)).toThrow(/필수/);
    expect(() => createAdminRolesIssueMetrics({ prefix: nextPrefix(), isAllowedOrigin: base.isAllowedOrigin } as never)).toThrow(/필수/);
    expect(() => createAdminRolesIssueMetrics({ prefix: "bad prefix", ...base })).toThrow(/이름/);
    expect(() => createAdminRolesIssueMetrics({ prefix: nextPrefix(), ...base, windowMs: 0 })).toThrow(/windowMs/);
  });

  it("알려진 종류를 세고 여분 키는 무시하며 204를 돌려준다", async () => {
    const m = make();
    const response = await m.metrics.handleReport(post({ issues: ["unknown-role", "unknown-role", "too-many"], who: "x", status: "malformed" }));
    expect(response.status).toBe(204);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(await response.text()).toBe("");
    expect(counts(m)).toMatchObject({ "unknown-role": 1, "too-many": 1, missing: 0, dropped: 0 });
  });

  it("본문 512바이트는 받고 513바이트는 400이다", async () => {
    const m = make();
    const frame = (pad: number) => JSON.stringify({ issues: ["missing"], pad: "x".repeat(pad) });
    const fill = ADMIN_ROLES_ISSUE_MAX_REPORT_BYTES - frame(0).length;
    expect(frame(fill)).toHaveLength(512);
    expect((await m.metrics.handleReport(post(frame(fill), undefined, true))).status).toBe(204);
    expect((await m.metrics.handleReport(post(frame(fill + 1), { origin: ORIGIN, "x-session": "s2" }, true))).status).toBe(400);
    expect(counts(m).missing).toBe(1);
  });

  it("선언 길이가 거짓이어도 실제 바이트와 선언 둘 다로 거절한다", async () => {
    const m = make();
    const big = JSON.stringify({ issues: ["missing"], pad: "x".repeat(600) });
    const stream = (text: string) => new ReadableStream<Uint8Array>({
      start(controller) { controller.enqueue(new TextEncoder().encode(text)); controller.close(); },
    });
    const fake = (text: string, declared: string): Request => ({
      method: "POST", url: "http://app.test/x",
      headers: new Headers({ origin: ORIGIN, "x-session": "s1", "content-length": declared }), body: stream(text),
    }) as unknown as Request;
    expect((await m.metrics.handleReport(fake(big, "10"))).status).toBe(400); // 작게 속여도 실제 바이트로 거절
    expect((await m.metrics.handleReport(fake('{"issues":["missing"]}', "99999"))).status).toBe(400); // 크게 선언하면 읽지 않는다
    expect((await m.metrics.handleReport(fake('{"issues":["missing"]}', "abc"))).status).toBe(400);
    expect(counts(m).missing).toBe(0);
  });

  it("JSON이 아니거나 모양이 틀리면 400이다", async () => {
    const m = make();
    for (const body of ["", "{", "null", "[]", '{"issues":[]}', '{"issues":["Bad"]}', '{"issues":[1]}']) {
      expect((await m.metrics.handleReport(post(body, undefined, true))).status, body).toBe(400);
    }
    expect(counts(m)).toMatchObject({ missing: 0, dropped: 0 });
  });

  it("같은 (세션, 종류)는 시간당 한 번만 세고 세션이 다르면 따로 센다", async () => {
    let at = 0;
    const m = make({ now: () => at, dedupWindowMs: 1000, windowMs: 100 });
    const send = (session: string, ...issues: string[]) => m.metrics.handleReport(post({ issues }, { origin: ORIGIN, "x-session": session }));
    await send("a", "missing");
    await send("a", "missing");
    await send("b", "missing");
    expect(counts(m)).toMatchObject({ missing: 2, dropped: 0 });
    at = 999;
    await send("a", "missing");
    expect(counts(m).missing).toBe(2);
    at = 1000;
    await send("a", "missing");
    expect(counts(m).missing).toBe(3);
  });

  it("세션당 상한을 넘으면 204로 받고 dropped만 올린다", async () => {
    const m = make({ maxReportsPerSessionPerWindow: 2 });
    for (const issue of ["missing", "not-array", "unknown-role"]) {
      expect((await m.metrics.handleReport(post({ issues: [issue] }))).status).toBe(204);
    }
    expect(counts(m)).toMatchObject({ missing: 1, "not-array": 1, "unknown-role": 0, dropped: 1 });
  });

  it("프로세스 전체 상한과 세션 수 상한도 같다", async () => {
    const total = make({ maxReportsPerWindow: 2 });
    for (const session of ["a", "b", "c"]) await total.metrics.handleReport(post({ issues: ["missing"] }, { origin: ORIGIN, "x-session": session }));
    expect(counts(total)).toMatchObject({ missing: 2, dropped: 1 });
    const sessions = make({ maxSessionsPerWindow: 1 });
    for (const session of ["a", "b"]) await sessions.metrics.handleReport(post({ issues: ["missing"] }, { origin: ORIGIN, "x-session": session }));
    expect(counts(sessions)).toMatchObject({ missing: 1, dropped: 1 });
  });

  it("창이 지나면 상한이 다시 열리고 시계가 거꾸로 가도 창을 새로 연다", async () => {
    let at = 1000;
    const m = make({ now: () => at, windowMs: 100, maxReportsPerWindow: 1, dedupWindowMs: 10 });
    const send = (issue: string) => m.metrics.handleReport(post({ issues: [issue] }));
    await send("missing");
    await send("not-array");
    expect(counts(m)).toMatchObject({ missing: 1, "not-array": 0, dropped: 1 });
    at = 1100;
    await send("not-array");
    expect(counts(m)["not-array"]).toBe(1);
    at = 50; // 거꾸로
    await send("too-many");
    expect(counts(m)["too-many"]).toBe(1);
  });

  it("중복 제거 표가 가득 차면 새 종류는 dropped다", async () => {
    const m = make({ maxDedupEntries: 2 });
    await m.metrics.handleReport(post({ issues: ["missing", "not-array", "too-many"] }));
    expect(counts(m)).toMatchObject({ missing: 1, "not-array": 1, "too-many": 0, dropped: 1 });
  });

  it("모르는 형식 맞는 값은 그 항목만 버리고 아는 값은 센다(버전 skew)", async () => {
    const m = make();
    expect((await m.metrics.handleReport(post({ issues: ["unknown-role", "future-kind"] }))).status).toBe(204);
    expect(counts(m)).toMatchObject({ "unknown-role": 1, dropped: 1 });
    expect((await m.metrics.handleReport(post({ issues: ["another-future", "future-kind"] }, { origin: ORIGIN, "x-session": "s2" }))).status).toBe(204);
    expect(counts(m)).toMatchObject({ dropped: 3 });
  });

  it("세션 키가 없거나 비었거나 던지면 401이고 세지도 dropped도 하지 않는다", async () => {
    const m = make();
    const before = m.metrics.render();
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }, { origin: ORIGIN }))).status).toBe(401);
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }, { origin: ORIGIN, "x-session": "" }))).status).toBe(401);
    m.getSessionKey.mockImplementationOnce(() => { throw new Error("boom"); });
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }))).status).toBe(401);
    m.getSessionKey.mockImplementationOnce(() => "k".repeat(257));
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }))).status).toBe(401);
    m.getSessionKey.mockImplementationOnce(() => Promise.reject(new Error("async")));
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }))).status).toBe(401);
    expect(m.metrics.render()).toBe(before);
  });

  it("Origin이 없거나 다르거나 검사가 던지면 403이고 세션 확인조차 하지 않는다", async () => {
    const m = make();
    const before = m.metrics.render();
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }, { "x-session": "s1" }))).status).toBe(403);
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }, { origin: "http://evil.test", "x-session": "s1" }))).status).toBe(403);
    m.isAllowedOrigin.mockImplementationOnce(() => { throw new Error("boom"); });
    expect((await m.metrics.handleReport(post({ issues: ["missing"] }))).status).toBe(403);
    expect(m.getSessionKey).not.toHaveBeenCalled();
    expect(m.metrics.render()).toBe(before);
  });

  it("모든 응답에 no-store를 붙인다", async () => {
    const m = make();
    for (const headers of [{ "x-session": "s" }, { origin: ORIGIN }, { origin: ORIGIN, "x-session": "s" }]) {
      expect((await m.metrics.handleReport(post({ issues: ["missing"] }, headers))).headers.get("cache-control")).toBe("no-store");
    }
  });

  it("자기 요청을 기록하고 기록이 던져도 응답은 그대로다", async () => {
    const recordRequest = vi.fn();
    const m = make({ recordRequest, route: "/api/x" });
    await m.metrics.handleReport(post({ issues: ["missing"] }));
    await m.metrics.handleReport(post({ issues: ["missing"] }, { "x-session": "s" }));
    expect(recordRequest.mock.calls.map(([input]) => [input.method, input.route, input.statusCode]))
      .toEqual([["POST", "/api/x", 204], ["POST", "/api/x", 403]]);
    expect(recordRequest.mock.calls[0]![0].elapsedSeconds).toBeGreaterThanOrEqual(0);
    recordRequest.mockImplementation(() => { throw new Error("sink"); });
    expect((await m.metrics.handleReport(post({ issues: ["not-array"] }))).status).toBe(204);
  });

  it("같은 prefix로 다시 만들면 카운터·상한 표는 공유하고 Origin·세션 규칙은 새로 적용한다", async () => {
    const first = make();
    await first.metrics.handleReport(post({ issues: ["missing"] }));
    const second = createAdminRolesIssueMetrics({ prefix: first.prefix, isAllowedOrigin: () => false, getSessionKey: () => "k" });
    expect(second.metrics[0]).toBe(first.metrics.metrics[0]);
    expect((await second.handleReport(post({ issues: ["not-array"] }))).status).toBe(403);
    const third = createAdminRolesIssueMetrics({ prefix: first.prefix, isAllowedOrigin: () => true, getSessionKey: () => "s1" });
    await third.handleReport(post({ issues: ["missing"] })); // 같은 세션·종류 — 공유한 중복 제거 표에 걸린다
    expect(counts(first)).toMatchObject({ missing: 1, dropped: 0 });
    expect(value(first.metrics.render(), `${first.prefix}_admin_roles_issues_total`, 'issue="missing"')).toBe(1);
  });

  it("Edge에서 쓸 수 있게 node: 모듈을 import하지 않는다", () => {
    for (const file of ["admin-metrics.ts", "admin-request.ts", "admin-roles-issues.ts"]) {
      const source = readFileSync(new URL(`../src/${file}`, import.meta.url), "utf8");
      expect(source, file).not.toMatch(/from\s+["']node:/);
      expect(source, file).not.toMatch(/require\(["']node:/);
    }
  });
});
