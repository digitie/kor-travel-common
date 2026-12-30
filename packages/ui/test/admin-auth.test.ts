// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import {
  createAdminLoginHandler,
  createAdminLogoutHandler,
  createAdminPageGate,
  createAdminPasswordHandler,
  PasswordMisconfiguredError,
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
  verifyPassword?: (password: string) => Promise<boolean>;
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

  it("비밀, 아이디, 비밀번호 설정이 없으면 설정 오류로 답한다", async () => {
    const cases = [
      setup({ session: { secret: WEAK } }),
      setup({ username: " " }),
      setup({ verifyPassword: async () => { throw new PasswordMisconfiguredError(); } }),
      setup({ verifyPassword: async () => { throw Object.assign(new Error("다른 묶음의 같은 오류"), { name: "PasswordMisconfiguredError" }); } }),
    ];
    for (const app of cases) {
      const response = await app.login(attempt());
      expect(response.status).toBe(503);
      expect(await response.json()).toEqual({ error: "AUTH_MISCONFIGURED" });
      expect(app.events[0]).toMatchObject({ outcome: "failed", reason: "misconfigured" });
    }
  });

  it("검증 함수가 참이 아닌 값을 돌려주면 로그인시키지 않는다", async () => {
    // 타입을 지키지 않는 앱에서도 옛 `"misconfigured"` 같은 값이 성공으로 읽히면 안 된다.
    for (const value of ["misconfigured", { ok: false }, 1]) {
      const app = setup({ verifyPassword: async () => value as unknown as boolean });
      expect((await app.login(attempt())).status).toBe(401);
    }
  });

  it("비밀번호 저장소를 읽지 못하면 맞고 틀림을 알리지 않고 503이며, 돌아오면 바로 로그인된다", async () => {
    let down = true;
    const app = setup({
      limit: { shared: { limit: 1, windowSeconds: 60 } },
      verifyPassword: async (password) => { if (down) throw new Error("busy"); return password === RIGHT; },
    });
    for (const password of [RIGHT, WRONG, RIGHT]) {
      const response = await app.login(attempt({ password }));
      expect([response.status, response.headers.get("retry-after"), await response.json()]).toEqual([503, "5", { error: "AUTH_UNAVAILABLE" }]);
    }
    expect(app.events.at(-1)).toMatchObject({ outcome: "failed", reason: "password_state_unavailable" });
    down = false;
    expect((await app.login(attempt())).status).toBe(200);
  });

  it("계정이 여럿이면 입력한 이름으로 찾고, 없는 이름도 비밀번호를 계산해 같은 답을 준다", async () => {
    const app = setup({ session: { expectedSubject: undefined, validFrom: (subject) => (subject === "stopped" ? Infinity : null) } });
    const accounts: Record<string, string> = { kim: RIGHT, stopped: RIGHT };
    const verifyPassword = vi.fn(async (password: string, name: string | null) => name !== null && accounts[name] === password);
    const username = vi.fn(async (name: string) => (Object.hasOwn(accounts, name) ? name : null));
    const login = createAdminLoginHandler({
      ...app.base, username, verifyPassword, sanitizeNext: app.sanitizeNext, limit: createAdminLoginLimit({ key: "accounts" }),
    });
    const kim = await login(attempt({ username: " kim " }));
    expect(kim.status).toBe(200);
    expect(await app.session.verifyRequest(page("/", cookieOf(kim)))).toMatchObject({ status: "valid", subject: "kim" });
    const answers: unknown[] = [];
    for (const [name, password] of [["kim", WRONG], ["nobody", RIGHT]]) {
      const response = await login(attempt({ username: name, password }));
      answers.push([response.status, await response.text()]);
    }
    expect(answers[0]).toEqual(answers[1]);
    expect(verifyPassword).toHaveBeenLastCalledWith(RIGHT, null);
    expect(app.events.map(event => event.attemptedUsername)).toEqual(["kim", "kim", OTHER_USERNAME]);
    const stopped = await login(attempt({ username: "stopped" }));
    expect([stopped.status, stopped.headers.get("set-cookie")]).toEqual([503, null]);
    username.mockRejectedValueOnce(new Error("down"));
    expect((await login(attempt({ username: "kim" }))).status).toBe(503);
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

  it("두 프록시 뒤의 감사 주소로 기본 5회 제한을 적용하고 10분 경계에서 해제한다", async () => {
    let now = 0;
    const app = setup({ hops: "2", limit: { now: () => now } });
    const from = (client: string, prefix: number, password = RIGHT) =>
      app.login(attempt({ password }, { "x-forwarded-for": `192.0.2.${prefix}, ${client}, 198.51.100.1` }));
    const client = "203.0.113.7";
    for (let i = 1; i <= 5; i++) expect((await from(client, i, WRONG)).status).toBe(401);
    expect(app.events.map((event) => event.clientIp)).toEqual(Array(5).fill(client));
    const blocked = await from(client, 6);
    expect([blocked.status, blocked.headers.get("retry-after")]).toEqual([429, "600"]);
    expect(app.events.at(-1)).toMatchObject({ reason: "rate_limited", clientIp: client });
    expect(app.verifyPassword).toHaveBeenCalledTimes(5);
    expect((await from("203.0.113.8", 7)).status).toBe(200);
    now = 599_999;
    const last = await from(client, 8);
    expect([last.status, last.headers.get("retry-after")]).toEqual([429, "1"]);
    now += 1;
    expect((await from(client, 9)).status).toBe(200);
    expect(app.events.at(-1)?.clientIp).toBe(client);
  });

  it("0단, 짧은 전달 경로, 잘못된 주소는 같은 기본 1분 제한을 쓰고 여러 계정의 성공으로 풀리지 않는다", async () => {
    let now = 0;
    const app = setup({ session: { expectedSubject: undefined, validFrom: () => null, passwordChangeRequired: () => false } });
    const limit = createAdminLoginLimit({ key: "auth-unknown-address", perAccount: true, now: () => now });
    let hops = "0";
    const username = vi.fn((name: string) => name === "admin" ? name : null);
    const login = createAdminLoginHandler({
      ...app.base, username, multipleAccounts: true, trustedProxyHops: () => hops,
      sanitizeNext: app.sanitizeNext, verifyPassword: app.verifyPassword, limit,
    });
    const from = (chain: string, body = {}) => login(attempt(body, { "x-forwarded-for": chain }));
    for (let i = 1; i <= 20; i++) {
      if (i === 11) hops = "2";
      const chain = i % 2 ? `192.0.2.${i}` : "invalid, 198.51.100.1";
      expect((await from(chain, { username: `missing-${i}`, password: WRONG })).status).toBe(401);
      if (i === 10) expect((await from(chain)).status).toBe(200);
    }
    const blocked = await from("192.0.2.99");
    expect([blocked.status, blocked.headers.get("retry-after")]).toEqual([429, "60"]);
    expect(username).toHaveBeenCalledTimes(21);
    expect(app.events.every((event) => event.clientIp === null)).toBe(true);
    expect((await from("203.0.113.7, 198.51.100.1")).status).toBe(200);
    expect(app.events.at(-1)?.clientIp).toBe("203.0.113.7");
    now = 60_000;
    expect((await from("192.0.2.99")).status).toBe(200);
  });

  it("같은 접속자의 겹친 로그인은 차례로 확인하고, 다 기다리지 못하면 BUSY로 알린다", async () => {
    const app = setup();
    const together = await Promise.all([app.login(attempt()), app.login(attempt({ password: WRONG })), app.login(attempt())]);
    expect(together.map(response => response.status)).toEqual([200, 401, 200]);
    const many = await Promise.all(Array.from({ length: 7 }, () => app.login(attempt())));
    const turned = many.filter(response => response.status === 429);
    expect(turned).toHaveLength(1);
    expect([turned[0]!.headers.get("retry-after"), await turned[0]!.json()]).toEqual(["1", { error: "BUSY" }]);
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
      Response.json({ authenticated, sameOrigin }, { status: 400 }));
    const handler = createAdminPasswordHandler({
      session: app.session,
      origin: () => ({ publicOrigins: [ORIGIN], allowMissingOrigin: true }),
      canChangePassword: () => admin,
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

  it("바꾸면 다른 기기의 세션을 끝내고 지금 기기에는 새 세션을 준다", async () => {
    let at = 1_800_000_000_000;
    let changed: number | null = null;
    const app = setup({ session: { now: () => at, validFrom: () => changed } });
    const here = cookieOf(await app.login(attempt()));
    at += 60_000;
    // 비밀번호를 바꾸는 그 초에 받은 세션도 끝나야 한다.
    const there = cookieOf(await app.login(attempt()));
    let status = 403;
    const handler = createAdminPasswordHandler({
      ...app.base,
      canChangePassword: () => true,
      rotation: () => ({ handle: async () => { if (status === 200) changed = at / 1000 + 1; return Response.json({}, { status }); } }),
    });
    const change = () => handler(post("/api/auth/password", {}, { cookie: here }));
    const statusOf = async (cookie: string) => (await app.session.verifyRequest(page("/", cookie))).status;
    expect((await change()).headers.get("set-cookie")).toBeNull();
    expect(await statusOf(there)).toBe("valid");
    status = 200;
    const renewed = cookieOf(await change());
    expect([await statusOf(renewed), await statusOf(here), await statusOf(there)]).toEqual(["valid", "invalid", "invalid"]);
  });

  it("비밀번호를 확인하는 동안 바뀌었으면 세션을 주지 않는다", async () => {
    let changed: number | null = null;
    const app = setup({
      session: { validFrom: () => changed },
      verifyPassword: async () => { changed = Math.floor(Date.now() / 1000) + 1; return true; },
    });
    const response = await app.login(attempt());
    expect([response.status, response.headers.get("set-cookie")]).toEqual([503, null]);
  });

  it("세션에 validFrom이 없으면 개발 중에 한 번 알린다", async () => {
    vi.stubEnv("NODE_ENV", "development");
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const ask = async (validFrom?: () => null) => {
      const app = setup({ session: validFrom ? { validFrom } : {} });
      const handler = createAdminPasswordHandler({ ...app.base, isAdmin: () => true, rotation: () => ({ handle: async () => Response.json({}) }) });
      await handler(post("/api/auth/password", {}));
      await handler(post("/api/auth/password", {}));
    };
    try {
      await ask(() => null);
      expect(warn).not.toHaveBeenCalled();
      await ask();
      expect(warn).toHaveBeenCalledOnce();
      expect(warn.mock.lastCall![0]).toContain("validFrom");
      vi.stubEnv("NODE_ENV", "production");
      await ask();
      expect(warn).toHaveBeenCalledOnce();
    } finally {
      warn.mockRestore();
      vi.unstubAllEnvs();
    }
  });

  it("바꾼 때를 읽지 못하면 세션을 허용하지 않는다", async () => {
    let down = false;
    const app = setup({ session: { validFrom: () => { if (down) throw new Error("down"); return null; } } });
    const cookie = cookieOf(await app.login(attempt()));
    down = true;
    expect((await app.login(attempt())).status).toBe(503);
    expect((await app.session.verifyRequest(page("/", cookie))).status).toBe("unavailable");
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

  it("저장소 장애 때 브라우저가 연 화면에는 안내를, API와 화면 안의 조회에는 JSON을 준다", async () => {
    const down: SessionRevocationStore = { isRevoked: async () => { throw new Error("db-host down"); }, revoke: async () => undefined };
    const app = setup({ session: { revocations: down } });
    const cookie = cookieOf(await app.login(attempt()));
    const open = (path: string, accept: string | null, method = "GET") =>
      app.gate(new Request(`${ORIGIN}${path}`, { method, headers: { cookie, "user-agent": "vitest", ...(accept ? { accept } : {}) } })) as Promise<Response>;
    const browser = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8";
    for (const path of ["/ops?name=%3Cscript%3E", "/login"]) {
      const shown = await open(path, browser);
      expect([shown.status, shown.headers.get("content-type"), shown.headers.get("cache-control")]).toEqual([503, "text/html; charset=utf-8", "no-store"]);
      expect(shown.headers.get("retry-after")).toBeTruthy();
      const html = await shown.text();
      expect(html).toContain("지금 로그인 상태를 확인할 수 없습니다.");
      expect(html).toContain("잠시 뒤 다시 열어 주세요.");
      // 원인과 요청의 값은 화면에 없다.
      expect(html).not.toMatch(/<script|db-host|UNAVAILABLE|저장소/);
    }
    const head = await open("/ops", browser, "HEAD");
    expect([head.status, await head.text()]).toEqual([503, ""]);
    for (const [path, accept] of [["/api/private", browser], ["/api/private", "application/json"], ["/ops", "*/*"], ["/ops", null]] as const) {
      const answered = await open(path, accept);
      expect([answered.status, await answered.json()]).toEqual([503, { error: "AUTH_UNAVAILABLE" }]);
    }
  });
});
