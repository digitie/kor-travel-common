// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { chmodSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createAdminAccounts, createAdminAccountsHandler, type AdminAccount, type AdminAccountsOptions } from "../src/admin-accounts.js";
import { createAdminLoginHandler, createAdminPageGate, createAdminPasswordHandler, type AdminAuthOptions } from "../src/admin-auth.js";
import { OTHER_USERNAME, type AuthAuditEvent } from "../src/admin-auth-audit.js";
import { createAdminLoginLimit } from "../src/admin-login-limit.js";
import { hashAdminPassword } from "../src/admin-password.js";
import { createPasswordRotation, initializePasswordStore } from "../src/admin-password-rotation.js";
import { createAdminSession, createMemoryRevocationStore } from "../src/admin-session.js";
import { createLoginPathSanitizer } from "../src/navigation.js";

vi.setConfig({ testTimeout: 60_000 });
const ORIGIN = "https://admin.example.test";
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
  dir = mkdtempSync(`${process.cwd()}/.accounts-`);
  const path = `${dir}/db`;
  initializePasswordStore(path, "admin");
  // 저장소의 변경 기록은 실제 시각을 쓴다. 시험의 시각은 거기서 앞으로만 옮긴다.
  const clock = { ahead: 0 };
  const now = () => Date.now() + clock.ahead;
  const bootstrapHash = await bootstrap;
  const accounts = createAdminAccounts({ path, username: "admin", bootstrapHash, now, ...extra });
  const key = `accounts-${(sequence += 1)}`;
  const events: AuthAuditEvent[] = [];
  const common = {
    audience: key, cookieName: "s", secret: "session-signing-value-for-tests-0123456789",
    revocations: createMemoryRevocationStore({ key, now }), https: { forceSecure: true }, now,
  };
  const session = createAdminSession({ ...common, validFrom: accounts.validFrom });
  const signIn = createAdminSession({ ...common, validFrom: accounts.signInValidFrom });
  const auth: AdminAuthOptions = {
    session: signIn, username: accounts.login.username, origin: () => ({ publicOrigins: [ORIGIN] }),
    trustedProxyHops: () => "1", record: async (event) => void events.push(event),
  };
  const sanitizeNext = createLoginPathSanitizer();
  const limit = createAdminLoginLimit({ key, perAccount: true, now });
  const login = createAdminLoginHandler({ ...auth, ...accounts.login, sanitizeNext, limit });
  const manage = createAdminAccountsHandler({ ...auth, accounts, limit });
  const password = createAdminPasswordHandler({ ...auth, ...accounts.password });
  const gate = createAdminPageGate({ ...auth, sanitizeNext, nextPath: accounts.nextPath });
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
  const valid = async (cookie: string, which = session) => (await which.verifyRequest(send("/", undefined, cookie))).status;
  const change = (cookie: string, current: string, next: string, version: number) =>
    password(send("/api/auth/password", { current_password: current, new_password: next, expected_version: version }, cookie));
  /** 계정을 만들고 임시 비밀번호를 바꿔 쓸 수 있게 한다. */
  async function ready(owner: string, username: string, roles: string[], secret: string) {
    const created = await (await act(owner, { action: "create", username, roles })).json();
    const cookie = cookieOf(await signin(username, created.temporary_password));
    return cookieOf(await change(cookie, created.temporary_password, secret, 1));
  }
  return { path, clock, accounts, events, session, signIn, login, manage, gate, send, signin, cookieOf, act, listed, valid, change, ready, bootstrapHash };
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

  it("설정한 이름이 저장소와 다르면 로그인을 받지 않는다", async () => {
    const app = await setup({ username: "renamed" });
    expect((await app.signin("renamed", OWNER)).status).toBe(503);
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

describe("임시 비밀번호", () => {
  it("한 번만 돌려주고 저장하지 않으며, 바꾸기 전에는 다른 화면과 API를 쓸 수 없다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const created = await app.act(owner, { action: "create", username: "kim", roles: ["operator"] });
    expect(created.headers.get("cache-control")).toBe("no-store");
    const { temporary_password: temporary } = await created.json();
    expect(temporary).toMatch(/^[2-9a-z]{4}(-[2-9a-z]{4}){3}$/);
    expect(readFileSync(app.path).includes(temporary)).toBe(false);
    expect(JSON.stringify([await app.listed(owner), app.events])).not.toContain(temporary);

    const first = await app.signin("kim", temporary);
    expect((await first.clone().json()).next).toBe("/password");
    const cookie = app.cookieOf(first);
    expect([await app.valid(cookie), await app.valid(cookie, app.signIn)]).toEqual(["invalid", "valid"]);
    expect(app.accounts.current("kim")).toBeNull();
    const moved = await app.gate(app.send("/ops", undefined, cookie));
    expect([moved!.status, moved!.headers.get("location")]).toEqual([307, `${ORIGIN}/password`]);
    expect(await app.gate(app.send("/password", undefined, cookie))).toBeNull();
    expect(await codeOf((await app.gate(app.send("/api/ops", undefined, cookie)))!)).toEqual([403, "PASSWORD_CHANGE_REQUIRED"]);
    expect((await app.manage(app.send("/api/auth/accounts", undefined, cookie))).status).toBe(403);

    const changed = await app.change(cookie, temporary, NEXT, 1);
    expect(changed.status).toBe(200);
    expect(await app.valid(app.cookieOf(changed))).toBe("valid");
    expect([(await app.signin("kim", temporary)).status, (await app.signin("kim", NEXT)).status]).toEqual([401, 200]);
  });

  it("3일이 지나면 틀린 비밀번호와 같은 답을 준다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const { temporary_password: temporary } = await (await app.act(owner, { action: "create", username: "kim", roles: ["operator"] })).json();
    app.clock.ahead += 3 * 24 * 3_600_000;
    const [late, wrong] = [await app.signin("kim", temporary), await app.signin("kim", WRONG)];
    expect([late.status, await late.text()]).toEqual([wrong.status, await wrong.text()]);
  });
});

describe("계정 바꾸기", () => {
  it("끄거나, 초기화하거나, 세션을 끊으면 그 계정의 세션만 끝난다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    const lee = await app.ready(owner, "lee", ["operator"], NEXT);
    for (const action of ["revoke_sessions", "reset_password", "disable"]) {
      const kim = await app.ready(owner, `kim-${action.replace("_", "-")}`, ["operator"], NEXT);
      expect(await app.valid(kim)).toBe("valid");
      app.clock.ahead += 1000;
      const response = await app.act(owner, { action, username: `kim-${action.replace("_", "-")}` });
      expect(response.status).toBe(200);
      expect("temporary_password" in (await response.json())).toBe(action === "reset_password");
      expect(await app.valid(kim)).toBe("invalid");
    }
    expect([await app.valid(owner), await app.valid(lee)]).toEqual(["valid", "valid"]);
    app.clock.ahead += 5000;
    expect((await app.signin("kim-revoke-sessions", NEXT)).status).toBe(200);
    expect((await app.signin("kim-disable", NEXT)).status).toBe(401);
    const enabled = await (await app.act(owner, { action: "enable", username: "kim-disable" })).json();
    app.clock.ahead += 2000;
    expect((await app.signin("kim-disable", enabled.temporary_password)).status).toBe(200);
  });

  it("자기 계정과 마지막 관리자를 지킨다", async () => {
    const app = await setup();
    const owner = app.cookieOf(await app.signin("admin", OWNER));
    for (const body of [{ action: "disable" }, { action: "reset_password" }, { action: "set_roles", roles: ["operator"] }]) {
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
    expect(events).toEqual([{ at: expect.any(Number), actor: "admin", target: "kim", action: "create" }]);
    app.clock.ahead += 25 * 3_600_000;
    expect(app.accounts.list("admin").accounts[1]!.failures_24h).toBe(0);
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
      session: app.signIn, origin: () => ({ publicOrigins: [ORIGIN] }), trustedProxyHops: () => "1", record: async (event) => void app.events.push(event),
      ...app.accounts.login, username, sanitizeNext: () => "/", limit,
    });
    const bad = () => login(app.send("/api/auth/login", { username: "admin", password: WRONG }));
    expect([(await bad()).status, (await bad()).status]).toEqual([401, 429]);
    expect(username).toHaveBeenCalledTimes(1);
    expect(app.events.at(-1)).toMatchObject({ reason: "rate_limited", attemptedUsername: null });
  });

  it("없는 아이디와 틀린 비밀번호의 답이 같고 같은 만큼 계산한다", async () => {
    const app = await setup();
    const answers = [];
    for (const [name, secret] of [["admin", WRONG], ["nobody", OWNER]] as const) {
      const response = await app.signin(name, secret);
      answers.push([response.status, await response.text(), [...response.headers.keys()]]);
    }
    expect(answers[0]).toEqual(answers[1]);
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
