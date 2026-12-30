// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { chmodSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createAdminAccounts, createAdminAccountsHandler, type AdminAccount, type AdminAccounts, type AdminAccountsOptions } from "../src/admin-accounts.js";
import { createAdminLoginHandler, createAdminLogoutHandler, createAdminPageGate, createAdminPasswordHandler, type AdminAuthOptions } from "../src/admin-auth.js";
import { OTHER_USERNAME, type AuthAuditEvent } from "../src/admin-auth-audit.js";
import { createAdminLoginLimit } from "../src/admin-login-limit.js";
import { hashAdminPassword } from "../src/admin-password.js";
import { createPasswordRotation, initializePasswordStore } from "../src/admin-password-rotation.js";
import { createAdminSession, createMemoryRevocationStore } from "../src/admin-session.js";
import { createLoginPathSanitizer } from "../src/navigation.js";

vi.setConfig({ testTimeout: 60_000 });
const ORIGIN = "https://admin.example.test";
const SIGNER = "session-signing-value-for-tests-0123456789";
const OWNER = "owner battery staple";
const WRONG = "wrong battery staple";
const NEXT = "changed battery staple";
const bootstrap = hashAdminPassword(OWNER, 600_000);
let dir = "";
let sequence = 0;
afterEach(() => {
  if (!dir) return;
  chmodSync(dir, 0o700);
  rmSync(dir, { recursive: true, force: true });
  dir = "";
});

async function setup(extra: Partial<AdminAccountsOptions> = {}) {
  if (!extra.path) dir = mkdtempSync(`${process.cwd()}/.accounts-`);
  const path = extra.path ?? `${dir}/db`;
  if (!extra.path) initializePasswordStore(path, "admin");
  // 저장소의 변경 기록은 실제 시각을 쓴다. 시험의 시각은 거기서 앞으로만 옮긴다.
  const clock = { ahead: 0 };
  const now = () => Date.now() + clock.ahead;
  const bootstrapHash = await bootstrap;
  const accounts = createAdminAccounts({ path, username: "admin", bootstrapHash, now, ...extra });
  const key = `accounts-${(sequence += 1)}`;
  const events: AuthAuditEvent[] = [];
  const sessionWith = (checks: Partial<AdminAccounts["session"]>) => createAdminSession({
    audience: key, cookieName: "s", secret: SIGNER,
    revocations: createMemoryRevocationStore({ key, now }), https: { forceSecure: true }, now, ...checks,
  });
  const session = sessionWith(accounts.session);
  const auth: AdminAuthOptions = {
    session, username: accounts.login.username, origin: () => ({ publicOrigins: [ORIGIN] }),
    trustedProxyHops: () => "1", record: async (event) => void events.push(event),
  };
  const sanitizeNext = createLoginPathSanitizer();
  const limit = createAdminLoginLimit({ key, perAccount: true, now });
  const login = createAdminLoginHandler({ ...auth, ...accounts.login, sanitizeNext, limit });
  const manage = createAdminAccountsHandler({ ...auth, accounts, limit });
  const withSession = (checks: Partial<AdminAccounts["session"]>) => {
    const other = { ...auth, session: sessionWith(checks) };
    return { login: createAdminLoginHandler({ ...other, ...accounts.login, sanitizeNext, limit }), manage: createAdminAccountsHandler({ ...other, accounts, limit }) };
  };
  const rotate = createAdminPasswordHandler({ ...auth, ...accounts.password });
  const logout = createAdminLogoutHandler(auth);
  const gate = createAdminPageGate({ ...auth, sanitizeNext });
  const send = (target: string, body: unknown, cookie = "", ip = "203.0.113.7", origin = ORIGIN) =>
    new Request(ORIGIN + target, {
      method: body === undefined ? "GET" : "POST",
      headers: { origin, cookie, "content-type": "application/json", "x-forwarded-for": ip },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  const signin = (username: string, secret: string, ip?: string) => login(send("/api/auth/login", { username, password: secret }, "", ip));
  const cookieOf = (response: Response) => response.headers.get("set-cookie")!.split(";")[0]!;
  const act = (cookie: string, body: Record<string, unknown>, ip?: string) =>
    manage(send("/api/auth/accounts", { current_password: OWNER, ...body }, cookie, ip));
  const listed = async (cookie: string) => (await manage(send("/api/auth/accounts", undefined, cookie))).json();
  const valid = async (cookie: string) => (await session.verifyRequest(send("/", undefined, cookie))).status;
  const change = (cookie: string, current: string, next: string, version: number) =>
    rotate(send("/api/auth/password", { current_password: current, new_password: next, expected_version: version }, cookie));
  /** 계정을 만들고 임시 비밀번호를 바꿔 쓸 수 있게 한다. */
  async function ready(owner: string, username: string, roles: string[], secret: string) {
    const created = await (await act(owner, { action: "create", username, roles })).json();
    const cookie = cookieOf(await signin(username, created.temporary));
    return cookieOf(await change(cookie, created.temporary, secret, 1));
  }
  return { path, clock, accounts, events, session, manage, logout, gate, withSession, send, signin, cookieOf, act, listed, valid, change, ready, bootstrapHash };
}
const codeOf = async (response: Response) => [response.status, (await response.json()).error];

describe("첫 계정", () => {
  it("이전 버전의 저장소에서 같은 비밀번호로 들어가고, 바꾼 비밀번호를 이전 버전도 읽는다", async () => {
    const app = await setup();
    const older = createPasswordRotation({ path: app.path, actor: "admin", bootstrapHash: app.bootstrapHash });
    const response = await app.signin("admin", OWNER);
    expect(response.status).toBe(200);
    const cookie = app.cookieOf(response);
    expect(await app.valid(cookie)).toBe("valid");
    expect(app.accounts.current("admin")).toMatchObject({ username: "admin", roles: ["admin", "operator"], active: true });
    expect(app.accounts.current("admin")!.id).toMatch(/^[0-9a-f-]{36}$/);
    expect(await older.verify(OWNER)).toBe(true);
    app.clock.ahead += 60_000;
    expect((await app.change(cookie, OWNER, NEXT, 0)).status).toBe(200);
    expect([await older.verify(NEXT), await older.verify(OWNER)]).toEqual([true, false]);
    expect((await app.signin("admin", NEXT)).status).toBe(200);
  });

  it("저장소를 켜지 않으면 설정한 계정 하나로 들어가고 계정은 바꾸지 못한다", async () => {
    const app = await setup({ path: undefined });
    const cookie = app.cookieOf(await app.signin("admin", OWNER));
    expect(await app.valid(cookie)).toBe("valid");
    expect((await app.signin("nobody", OWNER)).status).toBe(401);
    expect(await app.listed(cookie)).toMatchObject({ state: "unconfigured", accounts: [{ username: "admin", self: true }] });
    expect(await codeOf(await app.act(cookie, { action: "create", username: "kim", roles: ["operator"] }))).toEqual([503, "UNCONFIGURED"]);
  });

  it("설정한 이름이 저장소와 다르면 로그인을 받지 않고, 설정을 고치면 들어간다", async () => {
    const app = await setup({ username: "renamed" });
    expect((await app.signin("renamed", OWNER)).status).toBe(503);
    const fixed = createAdminAccounts({ path: app.path, username: "admin", bootstrapHash: app.bootstrapHash });
    expect(await fixed.login.verifyPassword(OWNER, fixed.login.username("admin"))).toBe(true);
    expect(fixed.accounts().map((account) => account.username)).toEqual(["admin"]);
  });

  it("초기 계정의 세션을 다시 확인할 때 감사 표를 읽지 않고 이전 코드의 변경은 즉시 반영한다", async () => {
    const app = await setup();
    const cookie = app.cookieOf(await app.signin("admin", OWNER));
    const older = createPasswordRotation({ path: app.path, actor: "admin", bootstrapHash: app.bootstrapHash });
    const prepare = vi.spyOn(DatabaseSync.prototype, "prepare");
    try {
      expect(await app.valid(cookie)).toBe("valid");
      expect(await app.valid(cookie)).toBe("valid");
      expect(app.accounts.session.validFrom("ghost")).toBe(Number.POSITIVE_INFINITY);
      expect(prepare.mock.calls.some(([sql]) => /FROM audit/i.test(sql))).toBe(false);
      const body = { current_password: OWNER, new_password: NEXT, expected_version: 0 };
      expect((await older.handle(app.send("/", body), true, true)).status).toBe(200);
      expect(await app.valid(cookie)).toBe("invalid");
      const queries = (name: string) => {
        prepare.mockClear();
        const from = app.accounts.session.validFrom(name);
        return { from, sql: prepare.mock.calls.slice() };
      };
      const known = queries("admin");
      const missing = queries("ghost");
      expect(known.from).toBe(older.changedAt());
      expect(missing.from).toBe(Number.POSITIVE_INFINITY);
      expect(missing.sql).toEqual(known.sql);
    } finally {
      prepare.mockRestore();
    }
  });

  it("첫 계정의 초기 해시가 비어도 알 수 없는 이름과 일반 계정의 실패 응답은 같다", async () => {
    const app = await setup();
    await app.ready(app.cookieOf(await app.signin("admin", OWNER)), "kim", ["admin"], NEXT);
    const other = await setup({ path: app.path, bootstrapHash: "" });
    const known = await other.signin("kim", WRONG);
    const missing = await other.signin("missing", WRONG);
    expect(known.status).toBe(401);
    expect(await codeOf(missing)).toEqual(await codeOf(known));
    expect(missing.headers.get("set-cookie")).toBeNull();
    expect((await other.signin("admin", WRONG)).status).toBe(503);
  });

  it("처음 비밀번호가 해시가 아니면 틀린 비밀번호가 아니라 설정 오류로 답한다", async () => {
    for (const bootstrapHash of [OWNER, `"${await bootstrap}"`, ""]) {
      const app = await setup({ path: undefined, bootstrapHash });
      expect((await app.signin("admin", OWNER)).status).toBe(503);
      rmSync(dir, { recursive: true, force: true });
      dir = "";
    }
  });

  it("이전 버전으로 되돌린 동안 임시 비밀번호를 바꿨으면 다시 올려도 그대로 쓴다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const kim = await app.ready(owner, "kim", ["admin"], NEXT);
    const { temporary: issued } = await (await app.act(kim, { action: "reset", username: "admin", current_password: NEXT })).json();
    const older = createPasswordRotation({ path: app.path, actor: "admin", bootstrapHash: app.bootstrapHash });
    const body = { current_password: issued, new_password: OWNER, expected_version: 1 };
    expect((await older.handle(app.send("/", body), true, true)).status).toBe(200);
    app.clock.ahead += 4 * 24 * 3_600_000;
    const response = await app.signin("admin", OWNER);
    expect([response.status, (await response.clone().json()).next]).toEqual([200, "/"]);
    expect(await app.valid(app.cookieOf(response))).toBe("valid");
  });

  it("권한에 admin이 없거나 제한을 계정마다 나누지 않으면 만들 수 없다", async () => {
    const app = await setup();
    expect(() => createAdminAccounts({ path: undefined, username: "admin", bootstrapHash: "", roles: ["viewer"] })).toThrow();
    const limit = createAdminLoginLimit({ key: "plain" });
    const options = { session: app.session, origin: () => ({}), trustedProxyHops: () => "0", limit };
    expect(() => createAdminAccountsHandler({ ...options, accounts: app.accounts })).toThrow();
    expect(() => createAdminLoginHandler({ ...options, ...app.accounts.login, record: async () => undefined, sanitizeNext: () => "/" })).toThrow();
  });
});

it("세션이 계정 상태를 확인하지 않으면 로그인과 계정 관리를 거절하고 이유를 남긴다", async () => {
  const app = await setup();
  const cookie = app.cookieOf(await app.signin("admin", OWNER));
  const error = vi.spyOn(console, "error").mockImplementation(() => {});
  const { validFrom, passwordChangeRequired } = app.accounts.session;
  for (const partial of [{}, { validFrom }, { passwordChangeRequired }]) {
    const { login, manage } = app.withSession(partial);
    expect(await codeOf(await login(app.send("/api/auth/login", { username: "admin", password: OWNER })))).toEqual([503, "AUTH_MISCONFIGURED"]);
    expect(await codeOf(await manage(app.send("/api/auth/accounts", undefined, cookie)))).toEqual([503, "UNAVAILABLE"]);
  }
  expect(app.events.at(-1)).toMatchObject({ outcome: "failed", reason: "misconfigured" });
  expect(error).toHaveBeenCalledTimes(6);
  expect(error).toHaveBeenLastCalledWith(expect.stringContaining("...accounts.session"));
  error.mockRestore();
});

describe("임시 비밀번호", () => {
  it("한 번만 돌려주고 저장하지 않으며, 바꾸기 전에는 다른 화면과 API를 쓸 수 없다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const created = await app.act(owner, { action: "create", username: "kim", roles: ["operator"] });
    expect(created.headers.get("cache-control")).toBe("no-store");
    const { temporary } = await created.json();
    expect(temporary).toMatch(/^[2-9a-z]{4}(-[2-9a-z]{4}){3}$/);
    expect(readFileSync(app.path).includes(temporary)).toBe(false);
    expect(JSON.stringify([await app.listed(owner), app.events])).not.toContain(temporary);

    const first = await app.signin("kim", temporary);
    expect((await first.clone().json()).next).toBe("/password");
    const cookie = app.cookieOf(first);
    expect(await app.valid(cookie)).toBe("password_change");
    expect(app.accounts.current("kim")).toBeNull();
    const moved = await app.gate(app.send("/ops", undefined, cookie));
    expect([moved!.status, moved!.headers.get("location")]).toEqual([307, `${ORIGIN}/password`]);
    expect(await app.gate(app.send("/password", undefined, cookie))).toBeNull();
    expect(await codeOf((await app.gate(app.send("/api/ops", undefined, cookie)))!)).toEqual([403, "PASSWORD_CHANGE_REQUIRED"]);
    expect(await codeOf(await app.manage(app.send("/api/auth/accounts", undefined, cookie)))).toEqual([403, "PASSWORD_CHANGE_REQUIRED"]);
    // 비밀번호 변경과 로그아웃은 화면 진입 검사가 스스로 통과시킨다.
    for (const [target, body] of [["/api/auth/password", undefined], ["/api/auth/password", {}], ["/api/auth/logout", {}]] as const) {
      expect(await app.gate(app.send(target, body, cookie))).toBeNull();
    }
    const other = app.cookieOf(await app.signin("kim", temporary));
    expect((await app.logout(app.send("/api/auth/logout", {}, other))).status).toBe(200);
    expect(await app.valid(other)).toBe("invalid");

    const changed = await app.change(cookie, temporary, NEXT, 1);
    expect(changed.status).toBe(200);
    expect(await app.valid(app.cookieOf(changed))).toBe("valid");
    expect([(await app.signin("kim", temporary)).status, (await app.signin("kim", NEXT)).status]).toEqual([401, 200]);
  });

  it("3일이 지나면 틀린 비밀번호와 같은 답을 주고, 로그인해 둔 세션으로도 바꾸지 못한다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const { temporary } = await (await app.act(owner, { action: "create", username: "kim", roles: ["operator"] })).json();
    const early = app.cookieOf(await app.signin("kim", temporary));
    app.clock.ahead += 3 * 24 * 3_600_000 - 60_000; // 바쁜 기계에서는 로그인에 몇 초가 걸린다.
    const cookie = app.cookieOf(await app.signin("kim", temporary));
    app.clock.ahead += 61_000;
    expect([await app.valid(early), await app.valid(cookie)]).toEqual(["invalid", "invalid"]);
    expect((await app.change(cookie, temporary, NEXT, 1)).status).toBe(401);
    const [late, wrong] = [await app.signin("kim", temporary), await app.signin("kim", WRONG)];
    expect([late.status, await late.text()]).toEqual([wrong.status, await wrong.text()]);
  });
});

describe("계정 바꾸기", () => {
  it("끄거나, 초기화하거나, 세션을 끊으면 그 계정의 세션만 끝난다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const lee = await app.ready(owner, "lee", ["operator"], NEXT);
    for (const action of ["revoke_sessions", "reset", "disable"]) {
      const kim = await app.ready(owner, `kim-${action.replace("_", "-")}`, ["operator"], NEXT);
      expect(await app.valid(kim)).toBe("valid");
      app.clock.ahead += 1000;
      const response = await app.act(owner, { action, username: `kim-${action.replace("_", "-")}` });
      expect(response.status).toBe(200);
      expect("temporary" in (await response.json())).toBe(action === "reset");
      expect(await app.valid(kim)).toBe("invalid");
    }
    expect([await app.valid(owner), await app.valid(lee)]).toEqual(["valid", "valid"]);
    app.clock.ahead += 5000;
    expect((await app.signin("kim-revoke-sessions", NEXT)).status).toBe(200);
    expect((await app.signin("kim-disable", NEXT)).status).toBe(401);
    const enabled = await (await app.act(owner, { action: "enable", username: "kim-disable" })).json();
    app.clock.ahead += 2000;
    expect((await app.signin("kim-disable", enabled.temporary)).status).toBe(200);
  });

  it("자기 계정과 마지막 관리자를 지킨다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    for (const body of [{ action: "disable" }, { action: "reset" }, { action: "set_roles", roles: ["operator"] }]) {
      expect(await codeOf(await app.act(owner, { username: "admin", ...body }))).toEqual([409, "SELF_CHANGE"]);
    }
    const kim = await app.ready(owner, "kim", ["admin"], NEXT);
    // 두 관리자가 서로를 끈다. 먼저 끝난 쪽만 된다.
    const results = await Promise.all([
      app.act(owner, { action: "disable", username: "kim" }),
      app.act(kim, { action: "disable", username: "admin", current_password: NEXT }, "203.0.113.8"),
    ]);
    expect(results.map((response) => response.status).sort()).toEqual([200, 403]);
    expect(app.accounts.accounts().filter((account) => account.active)).toHaveLength(1);
  });

  it("첫 계정을 끄면 이전 버전으로도 들어가지 못한다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const kim = await app.ready(owner, "kim", ["admin"], NEXT);
    expect((await app.act(kim, { action: "disable", username: "admin", current_password: NEXT })).status).toBe(200);
    expect(await createPasswordRotation({ path: app.path, actor: "admin", bootstrapHash: app.bootstrapHash }).verify(OWNER)).toBe(false);
    expect(await app.valid(owner)).toBe("invalid");
  });

  it("관리자만, 자기 비밀번호로, 같은 출처에서만 바꾼다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const kim = await app.ready(owner, "kim", ["operator"], NEXT);
    const body = { action: "create", username: "park", roles: ["operator"] };
    expect(await codeOf(await app.act(kim, { ...body, current_password: NEXT }))).toEqual([403, "FORBIDDEN"]);
    expect(await codeOf(await app.act("", body))).toEqual([401, "AUTH_REQUIRED"]);
    expect(await codeOf(await app.act(owner, { ...body, current_password: WRONG }))).toEqual([403, "INVALID_CREDENTIALS"]);
    expect(await codeOf(await app.manage(app.send("/api/auth/accounts", { ...body, current_password: OWNER }, owner, undefined, "https://evil.example")))).toEqual([403, "INVALID_ORIGIN"]);
    for (const bad of [{ username: "Park" }, { username: "p" }, { roles: [] }, { roles: ["root"] }, { action: "drop" }, { roles: "admin" }]) {
      expect(await codeOf(await app.act(owner, { ...body, ...bad }))).toEqual([400, "INVALID_REQUEST"]);
    }
    expect(await codeOf(await app.act(owner, { ...body, username: "kim" }))).toEqual([409, "USERNAME_TAKEN"]);
    expect(await codeOf(await app.act(owner, { action: "disable", username: "nobody" }))).toEqual([404, "NOT_FOUND"]);
    // 권한을 빼면 다음 요청부터 막힌다.
    expect((await app.act(owner, { action: "set_roles", username: "kim", roles: ["admin"] })).status).toBe(200);
    expect((await app.listed(kim)).accounts).toHaveLength(2);
    expect((await app.act(owner, { action: "set_roles", username: "kim", roles: ["operator"] })).status).toBe(200);
    expect((await app.listed(kim)).error).toBe("FORBIDDEN");
  });

  it("누가 누구의 권한을 무엇에서 무엇으로 바꿨는지 남긴다. 자기 계정도 같다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    await app.act(owner, { action: "create", username: "kim", roles: ["operator"] });
    await app.act(owner, { action: "set_roles", username: "kim", roles: ["admin", "operator"] });
    await app.act(owner, { action: "set_roles", username: "admin", roles: ["admin"] });
    await app.act(owner, { action: "set_roles", username: "admin", roles: ["admin", "operator"] });
    await app.act(owner, { action: "revoke_sessions", username: "kim" });
    // 거절된 요청은 남기지 않는다.
    await app.act(owner, { action: "set_roles", username: "admin", roles: ["operator"] });
    const { events } = await app.listed(owner);
    expect(events.map((event: Record<string, unknown>) => [event.actor, event.target, event.action, event.roles_before, event.roles_after]).reverse()).toEqual([
      ["admin", "kim", "create", [], ["operator"]],
      ["admin", "kim", "set_roles", ["operator"], ["admin", "operator"]],
      ["admin", "admin", "set_roles", ["admin", "operator"], ["admin"]],
      ["admin", "admin", "set_roles", ["admin"], ["admin", "operator"]],
      ["admin", "kim", "revoke_sessions", null, null],
    ]);
  });

  it("앱이 더는 쓰지 않는 권한도 변경 전 권한에 그대로 남긴다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    await app.act(owner, { action: "create", username: "kim", roles: ["operator"] });
    const db = new DatabaseSync(app.path);
    db.prepare("UPDATE account SET roles=? WHERE username='kim'").run(JSON.stringify(["operator", "retired"]));
    db.close();
    expect((await app.act(owner, { action: "set_roles", username: "kim", roles: ["admin"] })).status).toBe(200);
    const { accounts, events } = await app.listed(owner);
    expect(events[0]).toMatchObject({ action: "set_roles", roles_before: ["operator", "retired"], roles_after: ["admin"] });
    expect(accounts[1].roles).toEqual(["admin"]);
  });

  it("목록에 상태, 마지막 로그인, 실패 수, 최근 변경을 보인다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    await app.act(owner, { action: "create", username: "kim", roles: ["operator"] });
    await app.signin("kim", WRONG);
    await app.signin("nobody", WRONG);
    const { accounts, events, state } = await app.listed(owner);
    expect(state).toBe("ready");
    expect(accounts).toEqual([
      expect.objectContaining({ username: "admin", state: "active", self: true, last_login_at: expect.any(Number), failures_24h: 0 }),
      expect.objectContaining({ username: "kim", state: "password_change", self: false, last_login_at: null, failures_24h: 1 }),
    ]);
    expect(events).toEqual([{ id: 1, at: expect.any(Number), actor: "admin", target: "kim", action: "create", roles_before: [], roles_after: ["operator"] }]);
    app.clock.ahead += 25 * 3_600_000;
    expect(app.accounts.list("admin").accounts[1]!.failures_24h).toBe(0);
  });

  it("마지막 로그인을 남기지 못해도 들어간다", async () => {
    const app = await setup();
    await app.signin("admin", OWNER);
    const db = new DatabaseSync(app.path);
    db.exec("CREATE TRIGGER no_write BEFORE UPDATE OF last_login_at ON account BEGIN SELECT RAISE(ABORT,'full'); END");
    db.close();
    expect((await app.signin("admin", OWNER)).status).toBe(200);
  });

  it("계정 ID가 없으면 알리지 않고 실패로 끝낸다", async () => {
    const onChange = vi.fn();
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const app = await setup({ path: undefined, onChange });
    expect((await app.signin("admin", OWNER)).status).toBe(503);
    expect(onChange).not.toHaveBeenCalled();
    expect(error).toHaveBeenCalledWith(expect.stringContaining("계정 ID가 없습니다"));
    error.mockRestore();
  });

  it("알림이 5초 안에 끝나지 않으면 기다리지 않는다", async () => {
    let given: AbortSignal | undefined;
    const app = await setup({ onChange: (_, signal) => { given = signal; return new Promise(() => {}); } });
    expect((await app.signin("admin", OWNER)).status).toBe(503);
    expect(given!.aborted).toBe(true);
  });

  it("목록을 받는 API에 알리고, 로그인할 때 실패하면 503이다", async () => {
    let down = false;
    const seen: AdminAccount[][] = [];
    const app = await setup({ onChange: async (accounts) => { if (down) throw new Error("down"); seen.push(accounts); } });
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    expect(await (await app.act(owner, { action: "create", username: "kim", roles: ["operator"] })).json()).toMatchObject({ synced: true });
    expect(seen.map((list) => list.length)).toEqual([1, 2]);
    expect(Object.keys(seen[1]![1]!).sort()).toEqual(["active", "id", "roles", "username"]);
    down = true;
    expect(await (await app.act(owner, { action: "disable", username: "kim" })).json()).toMatchObject({ ok: true, synced: false });
    expect((await app.signin("admin", OWNER)).status).toBe(503);
  });
});

describe("바꾸는 동안의 로그인", () => {
  it("옛 비밀번호로 계속 로그인해도 바꾼 뒤에는 옛 세션이 남지 않는다", async () => {
    const app = await setup();
    const secrets = [OWNER, NEXT, "third battery staple", "fourth battery staple"];
    let cookie = app.cookieOf(await app.signin("admin", OWNER));
    for (let round = 0; round + 1 < secrets.length; round += 1) {
      const stolen: string[] = [];
      let changing = true;
      const attack = Array.from({ length: 6 }, async (_, index) => {
        while (changing) {
          const response = await app.signin("admin", secrets[round]!, `203.0.113.${20 + index}`);
          if (response.status === 200) stolen.push(app.cookieOf(response));
        }
      });
      const response = await app.change(cookie, secrets[round]!, secrets[round + 1]!, round);
      changing = false;
      await Promise.all(attack);
      expect(response.status).toBe(200);
      cookie = app.cookieOf(response);
      expect(stolen.length).toBeGreaterThan(0);
      expect((await Promise.all(stolen.map((item) => app.valid(item)))).filter((status) => status !== "invalid")).toEqual([]);
      expect(await app.valid(cookie)).toBe("valid");
      // 바꾼 그 초에 새 비밀번호로 로그인해도 쓸 수 있다.
      expect(await app.valid(app.cookieOf(await app.signin("admin", secrets[round + 1]!)))).toBe("valid");
    }
  });

  it("앱에 알리는 동안 비밀번호가 바뀌거나 계정이 멈추면 세션을 주지 않는다", async () => {
    let hold: Promise<void> | undefined;
    let entered = () => {};
    const app = await setup({ onChange: async () => { entered(); await hold; } });
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const kim = await app.ready(owner, "kim", ["operator"], NEXT);
    const during = async (username: string, secret: string, action: () => Promise<unknown>) => {
      let release = () => {};
      const waiting = new Promise<void>((resolve) => { entered = resolve; });
      hold = new Promise((resolve) => { release = resolve; });
      const login = app.signin(username, secret, "203.0.113.9");
      await waiting;
      const acting = action();
      // 계정을 바꾸는 쪽도 알리기를 기다리므로, 저장이 끝났는지를 세션으로 확인한 뒤 놓는다.
      await vi.waitFor(async () => expect(await app.valid(username === "kim" ? kim : owner)).toBe("invalid"), { timeout: 20_000 });
      release();
      await acting;
      return login;
    };
    expect((await during("kim", NEXT, () => app.act(owner, { action: "disable", username: "kim" }))).headers.get("set-cookie")).toBeNull();
    const response = await during("admin", OWNER, () => app.change(owner, OWNER, NEXT, 0));
    expect([response.status, response.headers.get("set-cookie")]).toEqual([503, null]);
  });
});

describe("실패 제한", () => {
  it("자기 계정으로 로그인하거나 비밀번호를 확인해도 다른 계정의 실패 수는 남는다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    await app.ready(owner, "kim", ["operator"], NEXT);
    const statuses: number[] = [];
    for (let index = 0; index < 6; index += 1) {
      statuses.push((await app.signin("kim", WRONG)).status);
      expect((await app.signin("admin", OWNER)).status).toBe(200);
      expect((await app.act(owner, { action: "revoke_sessions", username: "kim" })).status).toBe(200);
    }
    expect(statuses).toEqual([401, 401, 401, 401, 401, 429]);
    // 다른 주소에서는 들어갈 수 있다. 계정을 잠그지 않는다.
    app.clock.ahead += 2000;
    expect((await app.signin("kim", NEXT, "203.0.113.8")).status).toBe(200);
  });

  it("비밀번호 확인의 실패를 로그인과 함께 세고, 막힌 요청은 저장소를 읽지 않는다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    for (let index = 0; index < 5; index += 1) await app.act(owner, { action: "disable", username: "kim", current_password: WRONG });
    expect(await codeOf(await app.act(owner, { action: "disable", username: "kim" }))).toEqual([429, "RATE_LIMITED"]);
    const username = vi.fn(app.accounts.login.username);
    const limit = createAdminLoginLimit({ key: "blocked", perAccount: true, client: { limit: 1, windowSeconds: 60 } });
    const login = createAdminLoginHandler({
      session: app.session, origin: () => ({ publicOrigins: [ORIGIN] }), trustedProxyHops: () => "1", record: async (event) => void app.events.push(event),
      ...app.accounts.login, username, sanitizeNext: () => "/", limit,
    });
    const bad = () => login(app.send("/api/auth/login", { username: "admin", password: WRONG }));
    expect([(await bad()).status, (await bad()).status]).toEqual([401, 429]);
    expect(username).toHaveBeenCalledTimes(1);
    expect(app.events.at(-1)).toMatchObject({ reason: "rate_limited", attemptedUsername: null });
  });

  it("없는 아이디와 틀린 비밀번호의 답이 같고 같은 만큼 계산한다", async () => {
    const app = await setup();
    // 첫 요청에만 하는 저장소 이관은 비교에서 뺀다.
    app.accounts.accounts();
    const derive = vi.spyOn(crypto.subtle, "deriveBits");
    const prepare = vi.spyOn(DatabaseSync.prototype, "prepare");
    try {
      const answers = [];
      for (const [name, secret] of [["admin", WRONG], ["ghost", OWNER]] as const) {
        derive.mockClear();
        prepare.mockClear();
        const response = await app.signin(name, secret);
        expect(response.status).toBe(401);
        expect(response.headers.has("set-cookie")).toBe(false);
        expect(derive).toHaveBeenCalledExactlyOnceWith(
          expect.objectContaining({ name: "PBKDF2", iterations: 600_000 }), expect.anything(), 256,
        );
        answers.push([await response.text(), [...response.headers.entries()], prepare.mock.calls.slice()]);
      }
      expect(answers[0]).toEqual(answers[1]);
    } finally {
      prepare.mockRestore();
      derive.mockRestore();
    }
    expect(app.events.map((event) => event.attemptedUsername)).toEqual(["admin", OTHER_USERNAME]);
  });
});

it("읽기 전용 저장소에서도 로그인되고 바꾸지는 못한다", async () => {
  const app = await setup();
  chmodSync(app.path, 0o400);
  chmodSync(dir, 0o500);
  const cookie = app.cookieOf(await app.signin("admin", OWNER));
  if (process.getuid?.() === 0) return; // root는 권한을 무시한다.
  expect(await app.listed(cookie)).toMatchObject({ state: "read_only" });
  expect(await codeOf(await app.act(cookie, { action: "create", username: "kim", roles: ["operator"] }))).toEqual([503, "READ_ONLY"]);
});

it("두 요청이 함께 처음 열어도 첫 계정은 하나다", async () => {
  const app = await setup();
  const other = createAdminAccounts({ path: app.path, username: "admin", bootstrapHash: app.bootstrapHash });
  expect(app.accounts.current("admin")!.id).toBe(other.current("admin")!.id);
  const db = new DatabaseSync(app.path);
  expect(db.prepare("SELECT count(*) AS n FROM account").get()!.n).toBe(1);
  db.close();
});
