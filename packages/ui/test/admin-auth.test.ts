// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import {
  createAdminLoginHandler,
  createAdminLogoutHandler,
  createAdminPageGate,
  createAdminPasswordHandler,
  type AdminAuthOptions,
} from "../src/admin-auth.js";
import { OTHER_USERNAME, type AuthAuditEvent } from "../src/admin-auth-audit.js";
import { createAdminLoginLimit, type AdminLoginLimitOptions } from "../src/admin-login-limit.js";
import {
  createAdminSession,
  createMemoryRevocationStore,
  type AdminSessionOptions,
  type SessionRevocationStore,
} from "../src/admin-session.js";
import { createLoginPathSanitizer } from "../src/navigation.js";

const ORIGIN = "https://admin.example.test";
const SIGNER = "session-signing-value-for-tests-0123456789";
const RIGHT = "correct horse battery staple";
const WRONG = "wrong battery staple";
const WEAK = "weak";
const LONG = "x".repeat(20_000);
let sequence = 0;

function setup(options: {
  session?: Partial<AdminSessionOptions>;
  limit?: Partial<AdminLoginLimitOptions>;
  username?: string;
  verifyPassword?: (password: string) => Promise<boolean | "misconfigured">;
  hops?: string;
} = {}) {
  const key = `admin-auth-test-${(sequence += 1)}`;
  const events: AuthAuditEvent[] = [];
  const session = createAdminSession({
    audience: key,
    cookieName: "test_session",
    secret: SIGNER,
    expectedSubject: "admin",
    revocations: createMemoryRevocationStore({ key }),
    https: { forceSecure: true },
    ...options.session,
  });
  const base: AdminAuthOptions = {
    session: () => session,
    username: () => options.username ?? "admin",
    origin: () => ({ publicOrigins: [ORIGIN] }),
    trustedProxyHops: () => options.hops,
    record: async (event) => void events.push(event),
  };
  const verifyPassword = vi.fn(options.verifyPassword ?? (async (password: string) => password === RIGHT));
  const sanitizeNext = createLoginPathSanitizer();
  return {
    base, events, session, verifyPassword, sanitizeNext,
    login: createAdminLoginHandler({
      ...base, verifyPassword, sanitizeNext, limit: createAdminLoginLimit({ key, ...options.limit }),
    }),
    logout: createAdminLogoutHandler(base),
    gate: createAdminPageGate({ ...base, sanitizeNext }),
  };
}

function post(path: string, body?: unknown, headers: Record<string, string> = {}) {
  return new Request(`${ORIGIN}${path}`, {
    method: "POST",
    headers: { origin: ORIGIN, "user-agent": "vitest", ...headers },
    body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body),
  });
}
const attempt = (body: Record<string, unknown> = {}, headers?: Record<string, string>) =>
  post("/api/auth/login", { username: "admin", password: RIGHT, ...body }, headers);
const page = (path: string, cookie?: string) =>
  new Request(`${ORIGIN}${path}`, { headers: { "user-agent": "vitest", ...(cookie ? { cookie } : {}) } });
const cookieOf = (response: Response) => response.headers.get("set-cookie")!.split(";")[0]!;

describe("관리 화면 로그인", () => {
  it("맞으면 세션 쿠키와 정리한 이동 경로를 주고 한 줄을 남긴다", async () => {
    const app = setup();
    const response = await app.login(attempt({ next: "/ops?tab=1" }));
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ ok: true, next: "/ops?tab=1" });
    expect(response.headers.get("cache-control")).toBe("no-store");
    const header = response.headers.get("set-cookie")!;
    for (const part of ["Path=/", "Max-Age=28800", "HttpOnly", "SameSite=Strict", "Secure"]) expect(header).toContain(part);
    expect(await app.session.verifyRequest(page("/", cookieOf(response)))).toMatchObject({ status: "valid", subject: "admin" });
    expect(app.events).toEqual([expect.objectContaining({
      eventType: "login", outcome: "succeeded", reason: "authenticated", attemptedUsername: "admin", nextPath: "/ops?tab=1", clientIp: null,
    })]);
    expect((await (await setup().login(attempt({ next: "https://evil.example" }))).json()).next).toBe("/");
  });

  it("입력한 아이디와 비밀번호를 기록하지 않고, 아이디가 틀려도 비밀번호를 계산한다", async () => {
    const app = setup();
    const response = await app.login(attempt({ username: "my-secret-password" }));
    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({ error: "INVALID_CREDENTIALS" });
    expect(response.headers.get("set-cookie")).toBeNull();
    expect(app.verifyPassword).toHaveBeenCalledOnce();
    await app.login(attempt({ password: WRONG }));
    expect(app.events.map(event => event.attemptedUsername)).toEqual([OTHER_USERNAME, "admin"]);
    expect(JSON.stringify(app.events)).not.toMatch(/my-secret-password|wrong battery/);
  });

  it("다른 출처와 읽을 수 없는 본문은 비밀번호를 보기 전에 거절한다", async () => {
    const app = setup();
    expect((await app.login(attempt({}, { origin: "https://evil.example" }))).status).toBe(403);
    expect((await app.login(attempt({}, { "sec-fetch-site": "cross-site" }))).status).toBe(403);
    expect((await app.login(post("/api/auth/login", "[]"))).status).toBe(400);
    expect((await app.login(post("/api/auth/login", { password: LONG }))).status).toBe(413);
    expect(app.verifyPassword).not.toHaveBeenCalled();
    expect(app.events.map(event => event.reason)).toEqual(["invalid_origin", "invalid_origin", "invalid_json", "body_too_large"]);
  });

  it("다시 로그인하면 이전 세션을 폐기하고, 폐기하지 못하면 새 쿠키도 주지 않는다", async () => {
    const app = setup();
    const first = cookieOf(await app.login(attempt()));
    const second = cookieOf(await app.login(attempt({}, { cookie: first })));
    expect((await app.session.verifyRequest(page("/", first))).status).toBe("invalid");
    expect((await app.session.verifyRequest(page("/", second))).status).toBe("valid");

    const revocations: SessionRevocationStore = { isRevoked: async () => false, revoke: async () => { throw new Error("down"); } };
    const broken = setup({ session: { revocations } });
    const old = cookieOf(await broken.login(attempt()));
    const response = await broken.login(attempt({}, { cookie: old }));
    expect(response.status).toBe(503);
    expect(response.headers.get("retry-after")).toBe("5");
    expect(response.headers.get("set-cookie")).toBeNull();
    expect(broken.events.at(-1)).toMatchObject({ outcome: "failed", reason: "session_state_unavailable" });
    // 서명이 맞지 않는 쿠키는 로그인을 막지 않는다.
    expect((await broken.login(attempt({}, { cookie: "test_session=forged.value" }))).status).toBe(200);
  });

  it("비밀, 아이디, 비밀번호 설정이 없거나 저장소가 고장 나면 설정 오류로 답한다", async () => {
    const cases = [
      setup({ session: { secret: WEAK } }),
      setup({ username: " " }),
      setup({ verifyPassword: async () => "misconfigured" }),
      setup({ verifyPassword: async () => { throw new Error("broken store"); } }),
    ];
    for (const app of cases) {
      const response = await app.login(attempt());
      expect(response.status).toBe(503);
      expect(await response.json()).toEqual({ error: "AUTH_MISCONFIGURED" });
      expect(app.events[0]).toMatchObject({ outcome: "failed", reason: "misconfigured" });
    }
  });

  it("한도를 넘으면 재시도 시간을 주고, 접속자를 구분하면 다른 접속자는 막지 않는다", async () => {
    const app = setup({ hops: "1", limit: { client: { limit: 2, windowSeconds: 600 } } });
    const from = (ip: string, body = {}) => attempt(body, { "x-forwarded-for": ip });
    // 앞에 붙인 가짜 주소는 새 횟수를 만들지 못한다.
    await app.login(from("198.51.100.1, 203.0.113.7", { password: WRONG }));
    await app.login(from("198.51.100.2, 203.0.113.7", { password: WRONG }));
    const limited = await app.login(from("198.51.100.3, 203.0.113.7"));
    expect(limited.status).toBe(429);
    expect(Number(limited.headers.get("retry-after"))).toBeGreaterThan(0);
    expect(app.events.at(-1)).toMatchObject({ outcome: "denied", reason: "rate_limited", clientIp: "203.0.113.7" });
    expect((await app.login(from("203.0.113.8"))).status).toBe(200);
  });

  it("접속자를 구분할 수 없으면 함께 세고, 거절로 두면 503이다", async () => {
    const app = setup({ limit: { shared: { limit: 1, windowSeconds: 60 } } });
    await app.login(attempt({ password: WRONG }, { "x-forwarded-for": "203.0.113.7" }));
    expect((await app.login(attempt({}, { "x-forwarded-for": "203.0.113.8" }))).status).toBe(429);
    const rejecting = setup({ limit: { shared: "reject" } });
    expect((await rejecting.login(attempt())).status).toBe(503);
    expect(rejecting.verifyPassword).not.toHaveBeenCalled();
  });
});

describe("관리 화면 로그아웃", () => {
  it("발급한 세션만 폐기하고 기록하며 쿠키는 늘 지운다", async () => {
    const app = setup();
    const cookie = cookieOf(await app.login(attempt()));
    app.events.length = 0;
    const response = await app.logout(post("/api/auth/logout", undefined, { cookie }));
    expect([response.status, await response.json()]).toEqual([200, { ok: true }]);
    expect(response.headers.get("set-cookie")).toMatch(/^test_session=; Path=\/; Max-Age=0; Expires=Thu, 01 Jan 1970/);
    expect((await app.session.verifyRequest(page("/", cookie))).status).toBe("invalid");
    expect(app.events).toEqual([expect.objectContaining({ eventType: "logout", outcome: "succeeded", reason: "user_logout", attemptedUsername: "admin" })]);
    const unknown = await app.logout(post("/api/auth/logout", undefined, { cookie: "test_session=forged.value" }));
    expect(unknown.headers.get("set-cookie")).toContain("Max-Age=0");
    expect(app.events).toHaveLength(1);
  });

  it("화면 이동으로 답할 수 있고, 다른 출처와 폐기 실패에는 쿠키를 지우지 않는다", async () => {
    const app = setup();
    const moved = await createAdminLogoutHandler({ ...app.base, respond: "redirect" })(post("/api/auth/logout"));
    expect([moved.status, moved.headers.get("location")]).toEqual([303, "/login"]);
    expect((await app.logout(post("/api/auth/logout", undefined, { origin: "https://evil.example" }))).headers.get("set-cookie")).toBeNull();
    const revocations: SessionRevocationStore = { isRevoked: async () => false, revoke: async () => { throw new Error("down"); } };
    const broken = setup({ session: { revocations } });
    const cookie = cookieOf(await broken.login(attempt()));
    const failed = await broken.logout(post("/api/auth/logout", undefined, { cookie }));
    expect([failed.status, failed.headers.get("set-cookie")]).toEqual([503, null]);
  });
});

describe("비밀번호 변경", () => {
  it("세션과 관리자 역할, 출처를 확인해 저장소에 넘긴다", async () => {
    const app = setup();
    const cookie = cookieOf(await app.login(attempt()));
    let admin = true;
    const handle = vi.fn(async (_request: Request, authenticated: boolean, sameOrigin: boolean) =>
      Response.json({ authenticated, sameOrigin }));
    const handler = createAdminPasswordHandler({
      session: app.session,
      origin: () => ({ publicOrigins: [ORIGIN], allowMissingOrigin: true }),
      isAdmin: () => admin,
      rotation: () => ({ handle }),
    });
    const change = (headers: Record<string, string>) => handler(post("/api/auth/password", {}, headers));
    expect(await (await change({ cookie })).json()).toEqual({ authenticated: true, sameOrigin: true });
    expect(await (await change({ cookie, origin: "" })).json()).toEqual({ authenticated: true, sameOrigin: false });
    expect(await (await change({})).json()).toEqual({ authenticated: false, sameOrigin: true });
    handle.mockClear();
    admin = false;
    const denied = await change({ cookie });
    expect([denied.status, await denied.json()]).toEqual([403, { error: "FORBIDDEN" }]);
    expect(handle).not.toHaveBeenCalled();
  });
});

describe("화면 진입 검사", () => {
  it("쿠키가 있는지만 보지 않고 세션을 검증한다", async () => {
    const app = setup();
    const cookie = cookieOf(await app.login(attempt()));
    expect(await app.gate(page("/ops", cookie))).toBeNull();
    for (const bad of [undefined, "test_session=forged.value"]) {
      const moved = (await app.gate(page("/ops?tab=1", bad)))!;
      expect([moved.status, moved.headers.get("location")]).toEqual([307, `${ORIGIN}/login?next=%2Fops%3Ftab%3D1`]);
      const api = (await app.gate(page("/api/private", bad)))!;
      expect([api.status, await api.json()]).toEqual([401, { error: "AUTH_REQUIRED" }]);
      expect(await app.gate(page("/login", bad))).toBeNull();
    }
    await app.logout(post("/api/auth/logout", undefined, { cookie }));
    expect((await app.gate(page("/ops", cookie)))!.status).toBe(307);
  });

  it("로그인한 사람이 로그인 화면을 열면 가려던 화면으로 보낸다", async () => {
    const app = setup();
    const cookie = cookieOf(await app.login(attempt()));
    expect((await app.gate(page("/login?next=%2Fops", cookie)))!.headers.get("location")).toBe(`${ORIGIN}/ops`);
    expect((await app.gate(page("/login?next=%2F%2Fevil.example", cookie)))!.headers.get("location")).toBe(`${ORIGIN}/`);
    // 앱의 정리 함수가 놓쳐도 같은 출처 밖으로 보내지 않는다.
    const careless = createAdminPageGate({ ...app.base, sanitizeNext: next => next ?? "/" });
    expect((await careless(page("/login?next=%2F%2Fevil.example", cookie)))!.headers.get("location")).toBe(`${ORIGIN}/`);
  });

  it("저장소 장애는 503, 설정 오류는 화면이면 로그인으로 보내고, 다른 출처의 변경 요청은 막는다", async () => {
    const down: SessionRevocationStore = { isRevoked: async () => { throw new Error("down"); }, revoke: async () => undefined };
    const app = setup({ session: { revocations: down } });
    const cookie = cookieOf(await app.login(attempt()));
    expect((await app.gate(page("/ops", cookie)))!.status).toBe(503);
    const weak = setup({ session: { secret: WEAK } });
    expect((await weak.gate(page("/ops", cookie)))!.status).toBe(307);
    expect((await weak.gate(page("/api/private", cookie)))!.status).toBe(503);
    expect((await app.gate(post("/ops", undefined, { origin: "https://evil.example", cookie })))!.status).toBe(403);
  });
});
