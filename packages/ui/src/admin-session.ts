// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-admin/frontend/lib/session.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-map@b4489a1d7 packages/kor-travel-map-admin/frontend/src/lib/auth.ts
// Derived-From: kor-travel-concierge@6944497 frontend/src/lib/auth.ts
// Derived-From: kor-travel-geo@fa8f1e7b kor-travel-geo-ui/lib/auth.ts
// Modified: 2026-12-17 — 앱 환경 변수·쿠키 이름·audience를 옵션으로 받고 폐기 저장소를 주입형으로 바꾼다.

/**
 * 서버 전용. 관리 UI의 HMAC 서명 세션 쿠키를 발급·검증·폐기한다.
 *
 * 쿠키 값은 `base64url(JSON payload).base64url(HMAC-SHA256)`이며 payload 필드
 * (`aud`·`exp`·`fp`·`iat`·`sid`·`sub`·`v`)는 Map·Geo·Weather·Concierge의 기존 형식과 같다.
 * 같은 비밀·audience·version이면 이관 전 발급 쿠키도 그대로 검증된다.
 * Web Crypto만 쓰므로 Node와 Edge 미들웨어 모두에서 동작한다.
 */

import { isHttpsRequest, type HeaderReader, type HttpsRequestOptions } from "./admin-request.js";

const DEFAULT_TTL_SECONDS = 8 * 60 * 60;
const DEFAULT_CLOCK_SKEW_SECONDS = 60;
const DEFAULT_SECRET_MIN_LENGTH = 32;
const SESSION_ID_BYTES = 32;
const MAX_COOKIE_VALUE_LENGTH = 2048;
const MAX_SUBJECT_LENGTH = 128;
const USER_AGENT_FINGERPRINT_LENGTH = 300;
const BASE64URL_RE = /^[0-9A-Za-z_-]+$/;

const PLACEHOLDER_SECRETS = new Set([
  "change-me",
  "change-this-secret",
  "change-this-session-secret",
  "changeme",
  "password",
  "placeholder",
  "replace-me",
  "replace-this-secret",
  "replace-this-session-secret",
  "secret",
  "test-secret",
  "your-secret",
  "your-session-secret",
]);

/** 세션 비밀이 길이 하한을 넘고 예시 값이 아닌지 확인한다. */
export function isStrongSessionSecret(
  value: string | null | undefined,
  minLength = DEFAULT_SECRET_MIN_LENGTH,
): value is string {
  if (typeof value !== "string" || value.length < minLength) return false;
  const normalized = value.trim().toLowerCase().replace(/[\s_.]+/g, "-");
  return !(
    PLACEHOLDER_SECRETS.has(normalized) ||
    normalized.startsWith("change-this-") ||
    normalized.startsWith("replace-this-") ||
    /^(.)\1*$/.test(value)
  );
}

/** 폐기 저장소가 받는 세션 식별 정보. `token`은 서명까지 확인한 쿠키 원문이다. */
export type SessionRef = { sid: string; exp: number; token: string };

/**
 * 세션 폐기 저장소. 예외를 던지면 세션 판정은 `unavailable`(fail-closed)이 된다.
 * `fresh`가 참이면 캐시를 쓰지 않고 정본에 묻는다(상태 변경 요청).
 */
export interface SessionRevocationStore {
  isRevoked(ref: SessionRef, options?: { fresh?: boolean }): Promise<boolean>;
  revoke(ref: SessionRef): Promise<void>;
  /** 이 프로세스의 판정 캐시에서 쿠키 하나를 지운다(선택). */
  forget?(ref: SessionRef): void;
}

type RevocationMap = Map<string, number>;
const DEFAULT_MEMORY_MAX_ENTRIES = 10_000;

/**
 * 프로세스 메모리 폐기 저장소. 번들러가 route·페이지·미들웨어 층마다 모듈을 따로 만들어도
 * 같은 프로세스에서는 하나의 Map을 공유하도록 `globalThis`에 묶는다. 재시작과 다른 replica에는
 * 남지 않으므로 여러 replica에서는 공유 저장소를 주입한다.
 */
export function createMemoryRevocationStore(
  options: { key?: string; maxEntries?: number; now?: () => number } = {},
): SessionRevocationStore {
  const now = options.now ?? Date.now;
  const maxEntries = options.maxEntries ?? DEFAULT_MEMORY_MAX_ENTRIES;
  const slot = Symbol.for(`kor-travel.admin-session.revocations:${options.key ?? "default"}`);
  const root = globalThis as unknown as Record<symbol, RevocationMap | undefined>;
  const map = (root[slot] ??= new Map<string, number>());

  function prune(nowSeconds: number) {
    for (const [sid, exp] of map) if (exp <= nowSeconds) map.delete(sid);
  }

  return {
    async isRevoked(ref) {
      const nowSeconds = Math.floor(now() / 1000);
      const exp = map.get(ref.sid);
      if (exp === undefined) return false;
      if (exp <= nowSeconds) {
        map.delete(ref.sid);
        return false;
      }
      return true;
    },
    async revoke(ref) {
      const nowSeconds = Math.floor(now() / 1000);
      prune(nowSeconds);
      // 상한을 넘으면 가장 먼저 만료되는 기록부터 버린다. 그 쿠키도 곧 자연 만료된다.
      while (map.size >= maxEntries) {
        let oldest: string | undefined;
        let oldestExp = Number.POSITIVE_INFINITY;
        for (const [sid, exp] of map) {
          if (exp < oldestExp) {
            oldest = sid;
            oldestExp = exp;
          }
        }
        if (oldest === undefined) break;
        map.delete(oldest);
      }
      map.set(ref.sid, Math.max(ref.exp, nowSeconds + 1));
    },
  };
}

export type CachedRevocationStoreOptions = {
  /** 폐기되지 않음(active) 판정 재사용 시간. 0이면 캐시와 동시 확인 공유를 끈다. 기본 10초. */
  ttlMs?: number;
  maxEntries?: number;
  /** 폐기 직후 같은 쿠키를 다시 캐시하지 않는 시간. 기본 60초. */
  forgetHoldMs?: number;
  /**
   * 같은 프로세스의 번들 층이 캐시를 공유할 이름(권장: audience). 지정하지 않으면 인스턴스마다 따로
   * 캐시해, 한 층의 로그아웃이 다른 층의 읽기에 최대 TTL만큼 늦게 반영된다.
   */
  key?: string;
  now?: () => number;
};

/**
 * 공유 폐기 저장소 앞의 읽기 캐시. active 판정만 TTL 동안 재사용하고, 같은 쿠키의 동시 확인은
 * 진행 중인 요청 하나를 공유한다. 폐기·조회 실패는 저장하지 않는다. `fresh` 조회는 캐시를 건너뛴다.
 * 다른 replica의 로그아웃은 읽기 요청에 최대 TTL만큼 늦게 반영된다.
 */
export function createCachedRevocationStore(
  inner: SessionRevocationStore,
  options: CachedRevocationStoreOptions = {},
): SessionRevocationStore {
  const ttlMs = Math.max(0, Math.min(options.ttlMs ?? 10_000, 60_000));
  const maxEntries = options.maxEntries ?? 1024;
  const forgetHoldMs = options.forgetHoldMs ?? 60_000;
  const now = options.now ?? Date.now;
  type CacheMaps = {
    active: Map<string, number>;
    inflight: Map<string, Promise<boolean>>;
    forgotten: Map<string, number>;
  };
  const fresh = (): CacheMaps => ({ active: new Map(), inflight: new Map(), forgotten: new Map() });
  let maps: CacheMaps;
  if (options.key) {
    // 번들 층(route·페이지·Node 미들웨어)마다 모듈이 따로 만들어져도 같은 캐시를 보게 한다.
    const slot = Symbol.for(`kor-travel.admin-session.revocation-cache:${options.key}`);
    const root = globalThis as unknown as Record<symbol, CacheMaps | undefined>;
    maps = root[slot] ??= fresh();
  } else {
    maps = fresh();
  }
  const { active, inflight, forgotten } = maps;

  function boundedSet(store: Map<string, number>, key: string, until: number, at: number) {
    store.delete(key);
    if (store.size >= maxEntries) for (const [entry, expiry] of store) if (expiry <= at) store.delete(entry);
    while (store.size >= maxEntries) {
      const oldest = store.keys().next().value;
      if (oldest === undefined) break;
      store.delete(oldest);
    }
    store.set(key, until);
  }

  function recentlyForgotten(key: string, at: number) {
    const until = forgotten.get(key);
    if (until === undefined) return false;
    if (until > at) return true;
    forgotten.delete(key);
    return false;
  }

  function forget(ref: SessionRef) {
    active.delete(ref.token);
    inflight.delete(ref.token);
    const at = now();
    boundedSet(forgotten, ref.token, at + forgetHoldMs, at);
    inner.forget?.(ref);
  }

  return {
    async isRevoked(ref, checkOptions = {}) {
      if (ttlMs <= 0) return inner.isRevoked(ref, checkOptions);
      const key = ref.token;
      if (checkOptions.fresh) {
        const revoked = await inner.isRevoked(ref, checkOptions);
        if (revoked) {
          active.delete(key);
          inflight.delete(key);
        }
        return revoked;
      }
      const cachedUntil = active.get(key);
      if (cachedUntil !== undefined) {
        if (cachedUntil > now()) return false;
        active.delete(key);
      }
      const pending = inflight.get(key);
      if (pending) return pending;
      const lookup: Promise<boolean> = inner.isRevoked(ref).then(
        (revoked) => {
          // forget 뒤에 끝난 확인은 이미 공유 목록에서 빠졌으므로 저장하지 않는다.
          if (inflight.get(key) !== lookup) return revoked;
          inflight.delete(key);
          const at = now();
          if (!revoked && !recentlyForgotten(key, at)) boundedSet(active, key, at + ttlMs, at);
          else active.delete(key);
          return revoked;
        },
        (error: unknown) => {
          if (inflight.get(key) === lookup) inflight.delete(key);
          throw error;
        },
      );
      inflight.set(key, lookup);
      return lookup;
    },
    async revoke(ref) {
      forget(ref);
      await inner.revoke(ref);
    },
    forget,
  };
}

export type HttpRevocationStoreOptions = {
  /** 내부 API 기준 주소. 비어 있으면 모든 조회가 실패(unavailable)한다. */
  baseUrl: string | (() => string | undefined);
  /** 내부 API 인증 헤더. 응답·로그에 남기지 않는다. */
  headers?: Record<string, string> | (() => Record<string, string>);
  /** 조회 경로(예: Weather `/v1/admin/session-revocations/check`). 기본값을 두지 않는다. */
  checkPath: string;
  /** 기록 경로(예: Weather `/v1/admin/session-revocations/revoke`). */
  revokePath: string;
  timeoutMs?: number;
  /** 요청 본문. 기본은 Weather 계약 `{ session: token }`이다. */
  body?: (ref: SessionRef) => unknown;
  fetch?: typeof fetch;
};

function resolve<T>(value: T | (() => T)): T {
  return typeof value === "function" ? (value as () => T)() : value;
}

async function postJson(
  options: Pick<HttpRevocationStoreOptions, "baseUrl" | "headers" | "timeoutMs" | "fetch">,
  path: string,
  body: unknown,
): Promise<unknown> {
  const base = resolve(options.baseUrl)?.trim();
  if (!base) throw new Error("internal API base is not configured");
  const target = new URL(path, base.endsWith("/") ? base : `${base}/`);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 5000);
  try {
    const response = await (options.fetch ?? fetch)(target, {
      method: "POST",
      headers: { "content-type": "application/json", ...(options.headers ? resolve(options.headers) : {}) },
      body: JSON.stringify(body),
      cache: "no-store",
      redirect: "error",
      signal: controller.signal,
    });
    if (response.status !== 200) {
      await response.body?.cancel().catch(() => undefined);
      throw new Error(`internal API returned ${response.status}`);
    }
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

/**
 * 내부 API를 정본으로 쓰는 폐기 저장소 어댑터(Weather 계약: `{session}` 본문, `{revoked: boolean}` 응답).
 * 응답이 200·`{revoked: boolean}`이 아니면 예외로 처리해 판정이 `unavailable`이 된다.
 */
export function createHttpRevocationStore(options: HttpRevocationStoreOptions): SessionRevocationStore {
  const checkPath = options.checkPath.replace(/^\//, "");
  const revokePath = options.revokePath.replace(/^\//, "");
  const body = options.body ?? ((ref: SessionRef) => ({ session: ref.token }));
  return {
    async isRevoked(ref) {
      const payload = await postJson(options, checkPath, body(ref));
      if (!isRecord(payload) || typeof payload.revoked !== "boolean") {
        throw new Error("invalid revocation reply");
      }
      return payload.revoked;
    },
    async revoke(ref) {
      const payload = await postJson(options, revokePath, body(ref));
      if (!isRecord(payload) || payload.revoked !== true) throw new Error("invalid revocation reply");
    },
  };
}

/** HMAC 비밀 공급원: 문자열 또는 요청마다 다시 읽는 함수. */
export type SessionSecretSource = AdminSessionOptions["secret"];

export type AdminSessionOptions = {
  /** 앱별 audience. 다른 앱의 쿠키를 거절한다(예: `kor-travel-map-admin`). */
  audience: string;
  cookieName: string;
  /** HMAC 비밀. 함수면 요청마다 다시 읽는다(비밀 회전, nonce 결합 등). */
  secret: string | undefined | (() => string | undefined | Promise<string | undefined>);
  ttlSeconds?: number;
  /** payload `v`. 비밀 체계를 바꿀 때 올려 이전 쿠키를 모두 거절한다. 기본 1. */
  version?: number;
  clockSkewSeconds?: number;
  secretMinLength?: number;
  /** 개발 환경에서만 약한 비밀을 허용한다. 운영에서는 절대 켜지 않는다. */
  allowWeakSecret?: boolean;
  /** User-Agent에 쿠키를 묶는다. 기본 참(기존 앱의 `fp`). */
  bindUserAgent?: boolean;
  /** 현재 설정된 계정. 지정하면 다른 subject의 쿠키를 거절한다(계정 이름 회전). */
  expectedSubject?: string | (() => string | undefined);
  /**
   * 폐기 저장소(필수, ADR-015 §3 — 저장소는 앱이 고른다). 단일 replica 앱은
   * `createMemoryRevocationStore({ key: audience })`, 여러 replica는 공유 저장소를 준다.
   */
  revocations: SessionRevocationStore;
  /**
   * 이 시각(초)보다 먼저 발급한 세션을 끝낸다. `createPasswordRotation`의 `changedAt`을 주면 비밀번호를 바꿀 때 다른
   * 기기의 세션이 끊긴다. 비밀번호나 계정 상태를 바꿀 때마다 커져야 한다. 새 세션의 발급 시각은 이 값 이상으로 맞춘다. 계정이 여럿이면 `subject`로 고르고, 없어졌거나 멈춘 계정은 `Infinity`를 준다. null이면 보지
   * 않고, 예외를 던지면 `unavailable`이다.
   */
  validFrom?: (subject: string) => number | null | Promise<number | null>;
  /**
   * 이 계정이 임시 비밀번호를 먼저 바꿔야 하는가. 참이면 `valid`가 아니라 `password_change`로 판정한다. `valid`만 받는
   * 앱의 검사는 고치지 않아도 막는다. 예외를 던지면 `unavailable`이다.
   */
  passwordChangeRequired?: (subject: string) => boolean | Promise<boolean>;
  /** `Secure` 판정. 운영에서는 `forceSecure: true`를 준다. 기본은 신뢰 프록시 헤더·요청 URL. */
  https?: HttpsRequestOptions;
  now?: () => number;
};

export type SessionVerification =
  | { status: "valid"; subject: string; sid: string; issuedAt: number; expiresAt: number }
  /** 임시 비밀번호로 로그인했다. 비밀번호 변경과 로그아웃만 허용하고 나머지는 403으로 응답한다. */
  | { status: "password_change"; subject: string; sid: string; issuedAt: number; expiresAt: number }
  | { status: "invalid" }
  /** 비밀이 없거나 약하다. 503으로 응답한다. */
  | { status: "misconfigured" }
  /** 폐기 저장소를 확인하지 못했다. 보호 자원은 허용하지 않고 503으로 응답한다. */
  | { status: "unavailable" };

export type SessionRevokeResult = "revoked" | "ignored" | "unavailable";

export type SessionCookieOptions = {
  httpOnly: true;
  sameSite: "strict";
  secure: boolean;
  path: "/";
  maxAge: number;
};

export type SessionSource = HeaderReader | { headers: HeaderReader; url?: string } | null | undefined;
type CookieJar = { get(name: string): { value: string } | undefined };
export type SessionRequest = { headers: HeaderReader; url?: string; cookies?: CookieJar };

type SessionPayload = { aud: string; exp: number; fp: string; iat: number; sid: string; sub: string; v: number };

function assertServer(name: string) {
  if (typeof window !== "undefined" && typeof document !== "undefined") {
    throw new Error(`${name}는 서버 전용입니다.`);
  }
}

/** 관리 UI 세션 하나를 구성한다. 앱마다 모듈 최상위에서 한 번 만든다. */
export function createAdminSession(options: AdminSessionOptions) {
  assertServer("createAdminSession");
  if (!options.audience || !options.cookieName) throw new Error("audience와 cookieName이 필요합니다.");
  const ttlSeconds = options.ttlSeconds ?? DEFAULT_TTL_SECONDS;
  const version = options.version ?? 1;
  const skew = options.clockSkewSeconds ?? DEFAULT_CLOCK_SKEW_SECONDS;
  const minLength = options.secretMinLength ?? DEFAULT_SECRET_MIN_LENGTH;
  const bindUserAgent = options.bindUserAgent !== false;
  const revocations = options.revocations;
  if (!revocations) throw new Error("revocations 저장소가 필요합니다.");
  const now = options.now ?? Date.now;
  if (!Number.isInteger(ttlSeconds) || ttlSeconds <= 0) throw new Error("ttlSeconds는 양의 정수여야 합니다.");

  async function readSecret(): Promise<string | null> {
    const raw = await resolve(options.secret);
    const secret = typeof raw === "string" ? raw.trim() : "";
    if (!secret) return null;
    if (options.allowWeakSecret === true) return secret;
    return isStrongSessionSecret(secret, minLength) ? secret : null;
  }

  function expectedSubject(): string | undefined {
    const value = options.expectedSubject;
    return typeof value === "function" ? value() : value;
  }

  async function fingerprint(source: SessionSource, secret: string): Promise<string> {
    const userAgent = bindUserAgent
      ? (headersFrom(source)?.get("user-agent") ?? "").slice(0, USER_AGENT_FINGERPRINT_LENGTH)
      : "";
    return hmac(`fingerprint:${userAgent}`, secret);
  }

  async function decode(token: string, secret: string): Promise<SessionPayload | null> {
    if (token.length > MAX_COOKIE_VALUE_LENGTH) return null;
    const [payloadPart, signaturePart, extra] = token.split(".");
    if (!payloadPart || !signaturePart || extra !== undefined) return null;
    if (!isBase64Url(payloadPart) || !isBase64Url(signaturePart)) return null;
    if (!constantTimeEqual(signaturePart, await hmac(payloadPart, secret))) return null;
    try {
      const parsed = JSON.parse(new TextDecoder().decode(base64UrlDecode(payloadPart))) as Partial<SessionPayload>;
      return hasShape(parsed) ? parsed : null;
    } catch {
      return null;
    }
  }

  function hasShape(payload: Partial<SessionPayload>): payload is SessionPayload {
    return (
      payload.aud === options.audience &&
      payload.v === version &&
      Number.isSafeInteger(payload.exp) &&
      Number.isSafeInteger(payload.iat) &&
      typeof payload.fp === "string" &&
      isBase64Url(payload.fp) &&
      typeof payload.sid === "string" &&
      isBase64Url(payload.sid) &&
      typeof payload.sub === "string" &&
      payload.sub.length > 0 &&
      payload.sub.length <= MAX_SUBJECT_LENGTH
    );
  }

  /** 이 시각(초)보다 먼저 발급한 세션은 끝났다. 정하지 않았으면 null이다. */
  const validFrom = async (subject: string): Promise<number | null> => (await options.validFrom?.(subject)) ?? null;

  /**
   * 새 세션 쿠키 값을 만든다. 비밀이 약하면 예외를 던진다.
   *
   * 로그인은 비밀번호를 확인하기 **전에** 읽은 `validFrom(subject)`을 함께 준다. 그 뒤에 비밀번호가 바뀌었거나 계정이
   * 멈췄으면 값이 달라지므로 예외를 던지고 세션을 주지 않는다.
   */
  async function issue(
    subject: string, source: SessionSource = null, issueOptions: { validFrom?: number | null } = {},
  ): Promise<string> {
    const secret = await readSecret();
    if (!secret) throw new Error("세션 비밀이 설정되지 않았거나 너무 약합니다.");
    const sub = subject.trim();
    if (!sub || sub.length > MAX_SUBJECT_LENGTH) throw new Error("세션 subject가 올바르지 않습니다.");
    const fp = await fingerprint(source, secret);
    // 시각을 먼저 읽는다. 아래에서 값을 읽은 뒤에 일어난 변경은 이 시각보다 뒤라 이 세션도 끝난다.
    const at = Math.floor(now() / 1000);
    const from = await validFrom(sub);
    if (issueOptions.validFrom !== undefined && issueOptions.validFrom !== from) {
      throw new Error("확인하는 동안 비밀번호나 계정 상태가 바뀌었습니다.");
    }
    const issuedAt = Math.max(at, from ?? 0);
    if (issuedAt > at + skew) throw new Error("멈춘 계정이거나 서버 시계가 마지막 변경보다 늦습니다.");
    const payload: SessionPayload = {
      aud: options.audience,
      exp: issuedAt + ttlSeconds,
      fp,
      iat: issuedAt,
      sid: base64UrlEncode(randomBytes(SESSION_ID_BYTES)),
      sub,
      v: version,
    };
    const payloadPart = base64UrlEncode(new TextEncoder().encode(JSON.stringify(payload)));
    return `${payloadPart}.${await hmac(payloadPart, secret)}`;
  }

  async function verifySignature(
    token: string | null | undefined,
    source: SessionSource,
  ): Promise<{ status: "misconfigured" | "invalid" } | { status: "signed"; payload: SessionPayload }> {
    const secret = await readSecret();
    if (!secret) return { status: "misconfigured" };
    if (!token) return { status: "invalid" };
    const payload = await decode(token, secret);
    if (!payload) return { status: "invalid" };
    const nowSeconds = Math.floor(now() / 1000);
    const subject = expectedSubject();
    if (
      payload.exp <= nowSeconds ||
      payload.iat > nowSeconds + skew ||
      payload.exp - payload.iat > ttlSeconds + skew ||
      (subject !== undefined && !constantTimeEqual(payload.sub, subject.trim()))
    ) {
      return { status: "invalid" };
    }
    if (!constantTimeEqual(payload.fp, await fingerprint(source, secret))) return { status: "invalid" };
    return { status: "signed", payload };
  }

  /**
   * 쿠키 값을 검증한다. `fresh`는 폐기 저장소 캐시를 건너뛴다. 상태 변경 요청에서는
   * `fresh: isStateChangingMethod(request.method)`로 넘긴다.
   */
  async function verify(
    token: string | null | undefined,
    source: SessionSource = null,
    verifyOptions: { fresh?: boolean } = {},
  ): Promise<SessionVerification> {
    try {
      const signed = await verifySignature(token, source);
      if (signed.status !== "signed") return signed;
      const { payload } = signed;
      let status: "valid" | "password_change" = "valid";
      try {
        // `validFrom`보다 먼저 읽는다. 나중에 읽으면 그 사이에 비밀번호를 바꿨을 때, 끝난 임시 비밀번호 세션이 `valid`가 된다.
        if (await options.passwordChangeRequired?.(payload.sub)) status = "password_change";
        const from = await validFrom(payload.sub);
        if (from !== null && payload.iat < from) return { status: "invalid" };
        const ref = { sid: payload.sid, exp: payload.exp, token: token! };
        if (await revocations.isRevoked(ref, { fresh: verifyOptions.fresh === true })) {
          return { status: "invalid" };
        }
      } catch {
        return { status: "unavailable" };
      }
      return {
        status,
        subject: payload.sub,
        sid: payload.sid,
        issuedAt: payload.iat,
        expiresAt: payload.exp,
      };
    } catch {
      // Web Crypto·비밀 공급자 실패를 잘못된 쿠키와 구분한다. 둘 다 보호 자원은 허용하지 않는다.
      return { status: "unavailable" };
    }
  }

  /** 요청의 세션 쿠키를 읽는다. `cookies.get`이 없으면 `Cookie` 헤더를 해석한다. */
  function readCookie(request: SessionRequest): string | undefined {
    const fromJar = request.cookies?.get(options.cookieName)?.value;
    if (fromJar !== undefined) return fromJar || undefined;
    return parseCookieHeader(request.headers.get("cookie"), options.cookieName);
  }

  /** 요청의 쿠키를 검증한다. 상태 변경 method는 자동으로 `fresh` 확인을 쓴다. */
  function verifyRequest(request: SessionRequest & { method?: string }): Promise<SessionVerification> {
    const method = (request.method ?? "GET").toUpperCase();
    return verify(readCookie(request), request, { fresh: method !== "GET" && method !== "HEAD" });
  }

  /**
   * 이 앱이 발급한 유효 세션만 폐기 저장소에 기록한다. 서명이 맞지 않는 값은 저장하지 않아
   * 공격자가 폐기 표를 키우지 못한다. 결과와 무관하게 호출자는 쿠키를 지운다.
   */
  async function revoke(token: string | null | undefined, source: SessionSource = null): Promise<SessionRevokeResult> {
    try {
      const signed = await verifySignature(token, source);
      if (signed.status !== "signed") return "ignored";
      await revocations.revoke({ sid: signed.payload.sid, exp: signed.payload.exp, token: token! });
      return "revoked";
    } catch {
      return "unavailable";
    }
  }

  /** 이 프로세스의 판정 캐시에서만 쿠키를 지운다. 실제 폐기 전 미들웨어에서 부른다. */
  async function forget(token: string | null | undefined, source: SessionSource = null): Promise<void> {
    if (!revocations.forget) return;
    try {
      const signed = await verifySignature(token, source);
      if (signed.status === "signed") {
        revocations.forget({ sid: signed.payload.sid, exp: signed.payload.exp, token: token! });
      }
    } catch {
      // 캐시에 남은 판정은 TTL 안에 사라진다.
    }
  }

  function cookieOptions(source: { headers: HeaderReader; url?: string } | null = null): SessionCookieOptions {
    return {
      httpOnly: true,
      sameSite: "strict",
      secure: isHttpsRequest(source, options.https),
      path: "/",
      maxAge: ttlSeconds,
    };
  }

  function expiredCookieOptions(source: { headers: HeaderReader; url?: string } | null = null): SessionCookieOptions {
    return { ...cookieOptions(source), maxAge: 0 };
  }

  return {
    cookieName: options.cookieName,
    ttlSeconds,
    /** `validFrom`이 있어 비밀번호를 바꾸면 먼저 발급한 세션이 끝난다. */
    endsOlderSessions: options.validFrom !== undefined,
    /** 계정이 여럿인 앱의 세션이다. 멈춘 계정과 임시 비밀번호 계정을 가려낸다. 없으면 여러 계정의 처리기가 거절한다. */
    checksAccounts: options.validFrom !== undefined && options.passwordChangeRequired !== undefined,
    validFrom,
    issue,
    verify,
    verifyRequest,
    readCookie,
    revoke,
    forget,
    cookieOptions,
    expiredCookieOptions,
  };
}

export type AdminSession = ReturnType<typeof createAdminSession>;

/** `Cookie` 헤더에서 이름 하나의 값을 찾는다. 같은 이름이 여러 번이면 첫 값을 쓴다. */
export function parseCookieHeader(header: string | null | undefined, name: string): string | undefined {
  if (!header) return undefined;
  for (const part of header.split(";")) {
    const index = part.indexOf("=");
    if (index < 0) continue;
    if (part.slice(0, index).trim() !== name) continue;
    const value = part.slice(index + 1).trim();
    return value || undefined;
  }
  return undefined;
}

function headersFrom(source: SessionSource): HeaderReader | null {
  if (!source) return null;
  if (typeof (source as HeaderReader).get === "function") return source as HeaderReader;
  const inner = (source as { headers?: HeaderReader }).headers;
  return inner && typeof inner.get === "function" ? inner : null;
}

async function hmac(payload: string, secret: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  return base64UrlEncode(new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(payload))));
}

function randomBytes(length: number): Uint8Array {
  const bytes = new Uint8Array(length);
  crypto.getRandomValues(bytes);
  return bytes;
}

function base64UrlEncode(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
}

function base64UrlDecode(value: string): Uint8Array {
  if (!isBase64Url(value) || value.length % 4 === 1) throw new Error("invalid base64url");
  const normalized = value.replaceAll("-", "+").replaceAll("_", "/");
  const binary = atob(normalized.padEnd(normalized.length + ((4 - (normalized.length % 4)) % 4), "="));
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}

function isBase64Url(value: string): boolean {
  return value.length > 0 && BASE64URL_RE.test(value);
}

/** 길이가 같은 두 문자열을 위치와 무관한 시간으로 비교한다. */
export function constantTimeEqual(left: string, right: string): boolean {
  const a = new TextEncoder().encode(left);
  const b = new TextEncoder().encode(right);
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let index = 0; index < a.length; index += 1) diff |= a[index]! ^ b[index]!;
  return diff === 0;
}
