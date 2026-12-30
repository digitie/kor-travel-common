// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/**
 * 서버(Node) 전용. 관리자 계정 여러 개를 비밀번호 저장소(SQLite)에 둔다.
 *
 * 첫 계정은 설정된 관리자다. 비밀번호를 `credential` 표에 그대로 두어 이전 버전도 읽는다. 나머지 계정은 `account`
 * 표에만 있다. 설계는 docs/architecture/admin-accounts.md.
 */

import { pbkdf2, randomBytes, randomInt, randomUUID } from "node:crypto";
import type { DatabaseSync } from "node:sqlite";
import { PasswordMisconfiguredError, sessionChecksAccounts, type AdminAuthOptions } from "./admin-auth.js";
import type { AdminLoginLimit } from "./admin-login-limit.js";
import { hashAdminPassword, isAdminPasswordHash, verifyAdminPassword } from "./admin-password.js";
import { createPasswordRotation, openPasswordStore, passwordStoreWritable } from "./admin-password-rotation.js";
import { isSameOriginRequest, parseTrustedProxyHops, readBoundedJsonObject, trustedClientIp } from "./admin-request.js";
import type { AdminSession } from "./admin-session.js";

const MAX_ITERATIONS = 0xffff_ffff;
const DEFAULT_ITERATIONS = 600_000;
// 없는 계정도 같은 형식의 salt와 비교값으로 끝까지 검증한다. 결과는 인증에 쓰지 않는다.
// 0으로 채운 16바이트 salt와 32바이트 비교값의 패딩 없는 Base64URL.
const DUMMY_FIELDS = "A".repeat(22) + "$" + "A".repeat(43);
const TEMPORARY_SECONDS = 3 * 24 * 60 * 60;
const FAILURE_HOURS = 24;
const EVENT_LIMIT = 20;
const BODY_MAX_BYTES = 16_384;
const NOTIFY_TIMEOUT_MS = 5000;
/** 헷갈리는 글자(0·O, 1·I·L)를 뺀 32자. */
const TEMPORARY_ALPHABET = "23456789abcdefghijkmnpqrstuvwxyz";
const USERNAME_RE = /^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$/;
const ACCOUNT_ADMIN = "admin";

function derive(password: string, iterations: number): Promise<void> {
  return new Promise((resolve, reject) => {
    pbkdf2(password, "0123456789abcdef", iterations, 32, "sha256", (error) => (error ? reject(error) : resolve()));
  });
}

/** 계정이 여럿이지만 권한을 나누지 않은 앱의 권한. 계정 관리만 `admin`이 한다. */
export const DEFAULT_ACCOUNT_ROLES = ["admin", "operator"] as const;

export type AdminAccount = { id: string; username: string; roles: string[]; active: boolean };

export type AdminAccountState = "active" | "password_change" | "disabled";

export type AdminAccountsOptions = {
  /** 비밀번호 저장소의 절대 경로. `undefined`면 설정된 계정 하나로 동작한다. */
  path: string | undefined;
  /** 첫 계정의 이름. 저장소를 만들 때 준 이름과 같아야 한다. */
  username: string;
  /** 첫 계정의 처음 해시. 원문은 받지 않는다(503). 비밀번호를 바꾼 뒤에는 쓰지 않는다. */
  bootstrapHash: string | undefined;
  /** 앱의 권한. `admin`이 있어야 한다. 첫 계정은 저장소를 처음 열 때의 권한을 모두 가진다. */
  roles?: readonly string[];
  /**
   * 계정을 알아야 하는 API에 목록 전체를 알린다. 로그인할 때와 계정을 바꾼 뒤에 부른다. 로그인할 때 예외를 던지거나 5초 안에
   * 끝나지 않으면 503이다. 저장소가 없거나 읽기 전용이라 계정 ID가 없으면 부르지 않고 같은 실패로 본다.
   */
  onChange?: (accounts: AdminAccount[], signal: AbortSignal) => void | Promise<void>;
  now?: () => number;
};

type Row = {
  id: string; username: string; roles: string[]; active: boolean; first: boolean; version: number; hash: string | null;
  mustChange: boolean; temporaryUntil: number | null; validFrom: number; lastLoginAt: number | null;
};

type Action = "create" | "enable" | "disable" | "reset" | "set_roles" | "revoke_sessions";
const ACTIONS: readonly Action[] = ["create", "enable", "disable", "reset", "set_roles", "revoke_sessions"];
/** 새 임시 비밀번호를 만드는 동작. */
const ISSUING: readonly Action[] = ["create", "enable", "reset"];

class AccountError extends Error {
  constructor(readonly status: number, readonly code: string) {
    super(code);
  }
}

function temporaryPassword(): string {
  const group = () => Array.from({ length: 4 }, () => TEMPORARY_ALPHABET[randomInt(TEMPORARY_ALPHABET.length)]).join("");
  return [group(), group(), group(), group()].join("-");
}

const texts = (value: unknown): value is string[] => Array.isArray(value) && value.every((item) => typeof item === "string");

function iterationsOf(hash: string | null | undefined): number {
  return hash && isAdminPasswordHash(hash, MAX_ITERATIONS) ? Number(hash.split("$")[1]) : 0;
}

function reply(status: number, body: Record<string, unknown>, headers: Record<string, string> = {}): Response {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...headers } });
}

/**
 * 앱마다 한 번 만든다. 파일은 부를 때마다 열고 닫는다.
 *
 * `path`가 없으면 설정한 계정 하나로 동작하고 목록의 `state`가 `unconfigured`다. 켰던 앱의 배포에서 경로가 빠진 고장도 같은
 * 값이고, 그때는 멈춘 첫 계정이 처음 비밀번호로 들어온다. 켠 앱의 배포 점검은 `ready`가 아니면 실패로 본다.
 */
export function createAdminAccounts(options: AdminAccountsOptions) {
  const { path, bootstrapHash } = options;
  const first = options.username.trim();
  const roles = [...(options.roles ?? DEFAULT_ACCOUNT_ROLES)];
  const known = new Set(roles);
  if (!first) throw new Error("첫 계정의 이름이 필요합니다.");
  if (!roles.includes(ACCOUNT_ADMIN)) throw new Error("권한에 admin이 있어야 합니다.");
  const seconds = () => Math.floor((options.now ?? Date.now)() / 1000);

  function hasTable(db: DatabaseSync) {
    return db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='account'").get() !== undefined;
  }

  /** 이전 버전이 만든 저장소에 계정 표를 더하고 첫 계정을 넣는다. */
  function upgrade(db: DatabaseSync) {
    if (hasTable(db)) return;
    db.exec("BEGIN IMMEDIATE");
    try {
      if (!hasTable(db)) {
        // 이름이 다르면 여기서 멈추고 되돌린다. 잘못 쓴 설정이 첫 계정으로 남지 않는다.
        firstCredential(db);
        db.exec(`
          CREATE TABLE account (
            id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, roles TEXT NOT NULL,
            active INTEGER NOT NULL CHECK(active IN (0,1)), first INTEGER NOT NULL CHECK(first IN (0,1)),
            version INTEGER, hash TEXT,
            temporary_version INTEGER, temporary_until INTEGER,
            valid_from INTEGER NOT NULL DEFAULT 0, last_login_at INTEGER, created_at INTEGER NOT NULL,
            CHECK((first=1)=(hash IS NULL)), CHECK((hash IS NULL)=(version IS NULL)),
            CHECK((temporary_version IS NULL)=(temporary_until IS NULL))
          ) STRICT;
          CREATE UNIQUE INDEX account_first ON account(first) WHERE first=1;
          CREATE TABLE account_event (
            id INTEGER PRIMARY KEY, at INTEGER NOT NULL, actor TEXT NOT NULL, target TEXT NOT NULL, action TEXT NOT NULL,
            roles_before TEXT, roles_after TEXT
          ) STRICT;
          CREATE TABLE login_failure (
            account TEXT NOT NULL, hour INTEGER NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(account,hour)
          ) STRICT;`);
        db.prepare("INSERT INTO account(id,username,roles,active,first,created_at) VALUES(?,?,?,1,1,?)")
          .run(randomUUID(), first, JSON.stringify(roles), seconds());
      }
      db.exec("COMMIT");
    } catch (error) {
      db.exec("ROLLBACK");
      throw error;
    }
  }

  function firstCredential(db: DatabaseSync): { version: number; hash: string | null } {
    const row = db.prepare("SELECT version,hash FROM credential WHERE actor=?").get(first);
    if (typeof row?.version !== "number") throw new Error("설정한 관리자와 저장소의 첫 계정이 다릅니다.");
    return { version: row.version, hash: row.version === 0 ? bootstrapHash || null : String(row.hash) };
  }

  function single(credential: { version: number; hash: string | null }): Row {
    return {
      id: "", username: first, roles, active: true, first: true, ...credential,
      mustChange: false, temporaryUntil: null, validFrom: 0, lastLoginAt: null,
    };
  }

  function savedRoles(value: unknown): string[] {
    const stored: unknown = JSON.parse(String(value));
    if (!texts(stored)) throw new Error("저장된 권한을 읽을 수 없습니다.");
    return stored;
  }

  /** 앱이 지금 쓰는 권한만. */
  const rolesOf = (value: unknown) => savedRoles(value).filter((role) => known.has(role));

  function rows(db: DatabaseSync): Row[] {
    const credential = firstCredential(db);
    // 읽기 전용 저장소에는 표를 더할 수 없다. 첫 계정만 있는 것으로 본다.
    if (!hasTable(db)) return [single(credential)];
    return db.prepare("SELECT * FROM account ORDER BY first DESC, username").all().map((row) => {
      const current = row.first === 1 ? credential : { version: Number(row.version), hash: String(row.hash) };
      return {
        id: String(row.id),
        username: String(row.username),
        roles: rolesOf(row.roles),
        active: row.active === 1,
        first: row.first === 1,
        ...current,
        // 버전이 달라졌으면 임시 비밀번호를 바꾼 것이다. 되돌린 이전 버전에서 바꿔도 같다.
        mustChange: row.temporary_version === current.version,
        temporaryUntil: row.temporary_until === null ? null : Number(row.temporary_until),
        validFrom: Number(row.valid_from),
        lastLoginAt: row.last_login_at === null ? null : Number(row.last_login_at),
      };
    });
  }

  const writable = () => path !== undefined && passwordStoreWritable(path);

  function store<T>(action: (db: DatabaseSync) => T): T {
    return openPasswordStore(path, (db) => {
      if (!hasTable(db) && writable()) upgrade(db);
      return action(db);
    });
  }

  function load(): Row[] {
    return path === undefined ? [single({ version: 0, hash: bootstrapHash || null })] : store(rows);
  }

  const stateOf = (row: Row): AdminAccountState => (!row.active ? "disabled" : row.mustChange ? "password_change" : "active");
  const find = (list: Row[], username: string | null) => list.find((row) => row.username === username);
  const publicAccount = ({ id, username, roles: own, active }: Row): AdminAccount => ({ id, username, roles: own, active });

  function writeHash(db: DatabaseSync, username: string, hash: string, version: number) {
    return username === first
      ? db.prepare("UPDATE credential SET hash=?,version=version+1 WHERE actor=? AND version=?").run(hash, first, version).changes
      : db.prepare("UPDATE account SET hash=?,version=version+1 WHERE username=? AND first=0 AND version=?").run(hash, username, version).changes;
  }

  /** 지금까지 발급한 세션을 끝낸다. 같은 초에 발급한 것까지 끝나고, 같은 초에 두 번 불러도 값이 커진다. */
  function endSessions(db: DatabaseSync, username: string) {
    db.prepare("UPDATE account SET valid_from=max(valid_from,?)+1 WHERE username=?").run(seconds(), username);
  }

  function rotationFor(username: string) {
    const own = username === first;
    return createPasswordRotation({ path, actor: username, bootstrapHash: own ? bootstrapHash : undefined }, {
      read: (db) => (own
        ? db.prepare("SELECT version,hash FROM credential WHERE actor=?").get(first)
        : db.prepare("SELECT version,hash FROM account WHERE username=? AND first=0").get(username)
      ) as { version: unknown; hash: unknown } | undefined,
      write(db, hash, version) {
        const changed = writeHash(db, username, hash, version);
        if (changed) endSessions(db, username);
        return changed;
      },
    });
  }

  /** 없는 계정은 빈 이름으로 센다. 있는 계정일 때만 쓰면 걸리는 시간이 달라진다. */
  function countFailure(id: string) {
    try {
      if (!writable()) return;
      store((db) => {
        const hour = Math.floor(seconds() / 3600);
        db.exec("BEGIN IMMEDIATE");
        db.prepare("DELETE FROM login_failure WHERE hour<=?").run(hour - FAILURE_HOURS);
        db.prepare("INSERT INTO login_failure VALUES(?,?,1) ON CONFLICT DO UPDATE SET count=count+1").run(id, hour);
        db.exec("COMMIT");
      });
    } catch {
      // 횟수는 화면에 보이기만 한다. 남기지 못해도 판정은 같다.
    }
  }

  /** 임시 비밀번호의 기한이 지났다. 로그인할 수 없고 남아 있던 세션도 끝난다. */
  const expired = (row: Row) => row.mustChange && (row.temporaryUntil ?? 0) <= seconds();

  async function check(password: string, username: string | null): Promise<{ ok: boolean; row?: Row }> {
    const list = load();
    const row = find(list, username);
    const own = iterationsOf(row?.hash);
    if (row?.active && !own) throw new PasswordMisconfiguredError();
    const usable = row?.active === true && !expired(row);
    // 계정마다 반복 횟수가 달라도 같은 만큼 계산한다. 없는 계정도 같다.
    const most = Math.max(DEFAULT_ITERATIONS, ...list.map((item) => iterationsOf(item.hash)));
    const hash = own && row?.hash ? row.hash : `pbkdf2_sha256$${most}$${DUMMY_FIELDS}`;
    const matched = await verifyAdminPassword(password, hash, MAX_ITERATIONS);
    if (own && most > own) await derive(password, most - own);
    const latest = find(load(), username);
    const ok = matched && usable && latest?.active === true && latest.version === row?.version;
    if (!ok) countFailure(row?.id ?? "");
    return { ok, row };
  }

  function validFrom(username: string): number | null {
    const row = find(load(), username);
    if (!row) {
      // 첫 계정과 같은 조회만 한다. 초기 해시가 없어도 설정 오류나 세션 시각을 물려받지 않는다.
      if (path !== undefined) openPasswordStore(path, (db) => {
        const credential = db.prepare("SELECT version,hash FROM credential WHERE actor=?").get(first);
        if (credential?.version !== 0) {
          db.prepare("SELECT at FROM audit WHERE outcome='changed' AND actor=? ORDER BY at DESC LIMIT 1").get(first);
        }
      });
      return Number.POSITIVE_INFINITY;
    }
    const changedAt = rotationFor(row.username).changedAt();
    if (!row.active || expired(row)) return Number.POSITIVE_INFINITY;
    const from = Math.max(row.validFrom, changedAt ?? 0);
    return from > 0 ? from : null;
  }

  const accounts = () => load().map(publicAccount);

  async function notify() {
    if (!options.onChange) return;
    const current = accounts();
    if (current.some((account) => !account.id)) {
      console.error("[admin-accounts] 비밀번호 저장소가 없거나 읽기 전용이라 계정 ID가 없습니다. 계정 목록을 알리지 않습니다.");
      throw new Error("계정 ID 없음");
    }
    const signal = AbortSignal.timeout(NOTIFY_TIMEOUT_MS);
    await Promise.race([
      options.onChange(current, signal),
      new Promise((_, reject) => signal.addEventListener("abort", () => reject(new Error("시간 초과")), { once: true })),
    ]);
  }

  function current(username: string): AdminAccount | null {
    const row = find(load(), username);
    return row?.active && !row.mustChange ? publicAccount(row) : null;
  }

  function list(self: string) {
    const all = load();
    const at = seconds();
    const [failures, events] = path === undefined ? [new Map<string, number>(), []] : store((db) => {
      if (!hasTable(db)) return [new Map<string, number>(), []] as const;
      const counted = db.prepare("SELECT account,sum(count) AS n FROM login_failure WHERE hour>? GROUP BY account")
        .all(Math.floor(at / 3600) - FAILURE_HOURS);
      const recent = db.prepare("SELECT id,at,actor,target,action,roles_before,roles_after FROM account_event ORDER BY id DESC LIMIT ?").all(EVENT_LIMIT);
      return [
        new Map(counted.map((row) => [String(row.account), Number(row.n)])),
        recent.map((row) => ({
          id: Number(row.id), at: Number(row.at), actor: String(row.actor), target: String(row.target), action: String(row.action),
          // 권한을 주거나 바꾼 일에만 있다. 앱이 더는 쓰지 않는 권한도 그때 준 그대로 보인다.
          roles_before: row.roles_before === null ? null : (JSON.parse(String(row.roles_before)) as string[]),
          roles_after: row.roles_after === null ? null : (JSON.parse(String(row.roles_after)) as string[]),
        })),
      ] as const;
    });
    return {
      state: path === undefined ? "unconfigured" : writable() ? "ready" : "read_only",
      roles,
      accounts: all.map((row) => ({
        username: row.username,
        roles: row.roles,
        state: stateOf(row),
        temporary_expires_at: row.active && row.mustChange ? row.temporaryUntil : null,
        last_login_at: row.lastLoginAt,
        failures_24h: failures.get(row.id) ?? 0,
        self: row.username === self,
        first: row.first,
      })),
      events: [...events],
    };
  }

  /** 잠금 안에서 요청한 사람과 결과를 다시 확인하고 바꾼다. */
  function apply(actor: string, version: number, action: Action, username: string, wanted: string[], hash: string | null) {
    store((db) => {
      db.exec("BEGIN IMMEDIATE");
      const before = rows(db);
      const by = find(before, actor);
      if (!by?.active || by.mustChange || by.version !== version || !by.roles.includes(ACCOUNT_ADMIN)) throw new AccountError(403, "FORBIDDEN");
      const at = seconds();
      let had: string[] = [];
      if (action === "create") {
        if (before.some((row) => row.username.toLowerCase() === username)) throw new AccountError(409, "USERNAME_TAKEN");
        db.prepare(`INSERT INTO account(id,username,roles,active,first,version,hash,temporary_version,temporary_until,valid_from,created_at)
          VALUES(?,?,?,1,0,1,?,1,?,?,?)`).run(randomUUID(), username, JSON.stringify(wanted), hash, at + TEMPORARY_SECONDS, at, at);
      } else {
        const target = find(before, username);
        if (!target) throw new AccountError(404, "NOT_FOUND");
        // 기록에는 앱이 더는 쓰지 않는 권한도 저장된 그대로 남긴다.
        had = savedRoles(db.prepare("SELECT roles FROM account WHERE username=?").get(username)?.roles);
        const self = username === actor;
        if (self && (action === "disable" || action === "reset" || (action === "set_roles" && !wanted.includes(ACCOUNT_ADMIN)))) {
          throw new AccountError(409, "SELF_CHANGE");
        }
        if (action === "enable" ? target.active : !target.active) throw new AccountError(409, "STATE_CHANGED");
        if (action === "set_roles") db.prepare("UPDATE account SET roles=? WHERE username=?").run(JSON.stringify(wanted), username);
        if (hash) writeHash(db, username, hash, target.version);
        if (action === "disable") db.prepare("UPDATE account SET active=0,temporary_version=NULL,temporary_until=NULL WHERE username=?").run(username);
        if (action === "enable" || action === "reset") {
          db.prepare("UPDATE account SET active=1,temporary_version=?,temporary_until=? WHERE username=?")
            .run(target.version + 1, at + TEMPORARY_SECONDS, username);
        }
        if (action !== "set_roles") endSessions(db, username);
      }
      if (!rows(db).some((row) => row.active && row.roles.includes(ACCOUNT_ADMIN))) throw new AccountError(409, "LAST_ADMIN");
      const granted = action === "create" || action === "set_roles";
      db.prepare("INSERT INTO account_event(at,actor,target,action,roles_before,roles_after) VALUES(?,?,?,?,?,?)")
        .run(at, actor, username, action, granted ? JSON.stringify(had) : null, granted ? JSON.stringify(wanted) : null);
      db.exec("COMMIT");
    });
  }

  async function change(actor: string, version: number, input: { action: Action; username: string; roles: string[] }) {
    const issues = ISSUING.includes(input.action);
    const password = issues ? temporaryPassword() : null;
    const most = () => Math.max(DEFAULT_ITERATIONS, ...load().map((row) => iterationsOf(row.hash)));
    // 끈 계정의 비밀번호는 아무도 모르는 값으로 바꾼다. 이전 버전으로 되돌려도 로그인할 수 없다.
    const hash = password !== null || input.action === "disable"
      ? await hashAdminPassword(password ?? randomBytes(32).toString("base64url"), most()) : null;
    apply(actor, version, input.action, input.username, input.roles, hash);
    let synced = true;
    try {
      await notify();
    } catch {
      synced = false;
    }
    return { ok: true, ...(password === null ? {} : { temporary: password }), ...(options.onChange ? { synced } : {}) };
  }

  return {
    roles: known as ReadonlySet<string>,
    /** 켜져 있고 비밀번호를 바꿀 필요가 없는 계정. API에 작업자와 권한을 넘길 때 쓴다. */
    current,
    accounts,
    list,
    check,
    change,
    /** `createAdminSession`에 펼쳐 넣는다. 임시 비밀번호를 바꾸지 않은 계정은 `password_change`가 된다. */
    session: { validFrom, passwordChangeRequired: (username: string) => find(load(), username)?.mustChange === true },
    /** `createAdminLoginHandler`에 펼쳐 넣는다. `limit`은 `perAccount: true`로 만든다. */
    login: {
      multipleAccounts: true as const,
      username: (attempted: string) => find(load(), attempted)?.username ?? null,
      verifyPassword: async (password: string, username: string | null) => (await check(password, username)).ok,
      async onLogin(username: string) {
        try {
          if (writable()) store((db) => void db.prepare("UPDATE account SET last_login_at=? WHERE username=?").run(seconds(), username));
        } catch {
          // 마지막 로그인은 화면에 보이기만 한다. 남기지 못해도 로그인은 된다.
        }
        await notify();
      },
    },
    /** `createAdminPasswordHandler`에 펼쳐 넣는다. */
    password: { canChangePassword: (username: string) => find(load(), username)?.active === true, rotation: rotationFor },
  };
}

export type AdminAccounts = ReturnType<typeof createAdminAccounts>;

export type AdminAccountsHandlerOptions = Pick<AdminAuthOptions, "origin" | "trustedProxyHops"> & {
  session: AdminSession | (() => AdminSession);
  accounts: AdminAccounts | (() => AdminAccounts);
  /** 로그인에 쓰는 것과 같은 제한. 비밀번호 확인의 실패를 로그인 실패와 함께 센다. */
  limit: AdminLoginLimit;
};

/** `GET`·`POST /api/auth/accounts`. `admin`만 쓴다. 바꾸는 요청은 자기 비밀번호를 함께 받는다. */
export function createAdminAccountsHandler(options: AdminAccountsHandlerOptions) {
  if (!options.limit.perAccount) throw new Error("createAdminLoginLimit에 perAccount: true를 줘야 합니다.");
  return async function handle(request: Request): Promise<Response> {
    const reading = request.method === "GET";
    if (!reading && request.method !== "POST") return reply(405, { error: "INVALID_REQUEST" });
    if (!reading && !isSameOriginRequest(request, { ...options.origin(), allowMissingOrigin: false })) return reply(403, { error: "INVALID_ORIGIN" });
    const session = typeof options.session === "function" ? options.session() : options.session;
    if (!sessionChecksAccounts(session)) return reply(503, { error: "UNAVAILABLE" });
    const verified = await session.verify(session.readCookie(request), request, { fresh: true });
    if (verified.status === "invalid") return reply(401, { error: "AUTH_REQUIRED" });
    if (verified.status === "password_change") return reply(403, { error: "PASSWORD_CHANGE_REQUIRED" });
    if (verified.status !== "valid") return reply(503, { error: "UNAVAILABLE" });
    const { subject } = verified;
    try {
      const accounts = typeof options.accounts === "function" ? options.accounts() : options.accounts;
      if (!accounts.current(subject)?.roles.includes(ACCOUNT_ADMIN)) return reply(403, { error: "FORBIDDEN" });
      if (reading) return reply(200, accounts.list(subject));
      const { state } = accounts.list(subject);
      if (state !== "ready") return reply(503, { error: state === "read_only" ? "READ_ONLY" : "UNCONFIGURED" });
      const body = await readBoundedJsonObject(request, BODY_MAX_BYTES);
      if (!body.ok) return reply(400, { error: "INVALID_REQUEST" });
      const { action, username, current_password: typed } = body.value;
      const wanted = body.value.roles ?? [];
      const needsRoles = action === "create" || action === "set_roles";
      if (
        !ACTIONS.includes(action as Action) || typeof username !== "string" || typeof typed !== "string" || !texts(wanted) ||
        (action === "create" && !USERNAME_RE.test(username)) ||
        needsRoles !== wanted.length > 0 || wanted.some((role) => !accounts.roles.has(role))
      ) {
        return reply(400, { error: "INVALID_REQUEST" });
      }
      let version = 0;
      const clientIp = trustedClientIp(request, { trustedProxyHops: parseTrustedProxyHops(options.trustedProxyHops()) });
      const confirmed = await options.limit.attempt(clientIp, async () => {
        const result = await accounts.check(typed, subject);
        version = result.row?.version ?? 0;
        return result.ok ? "ok" : "invalid";
      }, subject);
      if (confirmed.outcome === "limited") return reply(429, { error: confirmed.busy ? "BUSY" : "RATE_LIMITED" }, { "retry-after": String(confirmed.retryAfterSeconds) });
      if (confirmed.outcome === "invalid") return reply(403, { error: "INVALID_CREDENTIALS" });
      if (confirmed.outcome !== "ok") return reply(503, { error: "UNAVAILABLE" });
      return reply(200, await accounts.change(subject, version, { action: action as Action, username, roles: [...new Set(wanted)] }));
    } catch (error) {
      return error instanceof AccountError ? reply(error.status, { error: error.code }) : reply(503, { error: "UNAVAILABLE" });
    }
  };
}
