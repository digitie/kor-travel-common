// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-admin/frontend/lib/session.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-weather@b54d0535 packages/kor-travel-weather-admin/frontend/app/api/auth/login/route.ts
// Derived-From: kor-travel-transport@2a85eb67 packages/kor-travel-transport-admin/frontend/lib/rate-limit.ts
// Derived-From: kor-travel-map@b4489a1d7 packages/kor-travel-map-admin/frontend/src/lib/auth.ts
// Derived-From: kor-travel-geo@fa8f1e7b kor-travel-geo-ui/lib/auth.ts
// Modified: 2026-12-17 — 메모리·내부 API 저장소를 같은 계약으로 묶고 진행 중 검증 예약을 한 곳에서 처리한다.

import { clientIpBucket } from "./admin-request.js";

/**
 * 서버 전용. 관리 UI 로그인 실패 횟수 제한.
 *
 * 버킷 키는 호출자가 정한다(신뢰한 클라이언트 IP, 필요하면 계정 이름 포함). 저장소가 하나라도
 * 응답하지 못하면 로그인은 `unavailable`(503)로 거절한다(fail-closed).
 */

export type LoginLimitDecision = { allowed: true } | { allowed: false; retryAfterSeconds: number };

/** 로그인 실패 저장소. 예외를 던지면 그 시도는 `unavailable`이 된다. */
export interface LoginRateLimitStore {
  check(bucket: string): Promise<LoginLimitDecision>;
  recordFailure(bucket: string): Promise<LoginLimitDecision>;
  clear(bucket: string): Promise<void>;
}

export type MemoryLoginRateLimitOptions = {
  /** 창 안에서 허용하는 실패 수. 기본 5. */
  limit?: number;
  /** 첫 실패부터 잴 창 길이. 기본 600초. */
  windowSeconds?: number;
  /** 추적할 버킷 상한. 넘으면 가장 먼저 풀리는 버킷부터 버린다. 기본 4096. */
  maxBuckets?: number;
  /** 같은 프로세스의 번들 층이 공유할 이름. 지정하지 않으면 인스턴스마다 따로 센다. */
  key?: string;
  now?: () => number;
};

type Bucket = { count: number; resetAt: number };

/** 프로세스 메모리 저장소. 한 replica 안의 제한이며 재시작하면 비워진다. */
export function createMemoryLoginRateLimitStore(options: MemoryLoginRateLimitOptions = {}): LoginRateLimitStore {
  const limit = options.limit ?? 5;
  const windowMs = (options.windowSeconds ?? 600) * 1000;
  const maxBuckets = options.maxBuckets ?? 4096;
  const now = options.now ?? Date.now;
  let buckets: Map<string, Bucket>;
  if (options.key) {
    const slot = Symbol.for(`kor-travel.admin-login-limit:${options.key}`);
    const root = globalThis as unknown as Record<symbol, Map<string, Bucket> | undefined>;
    buckets = root[slot] ??= new Map();
  } else {
    buckets = new Map();
  }

  function prune(at: number) {
    for (const [key, bucket] of buckets) if (bucket.resetAt <= at) buckets.delete(key);
  }

  function decision(bucket: Bucket | undefined, at: number): LoginLimitDecision {
    if (!bucket || bucket.resetAt <= at || bucket.count < limit) return { allowed: true };
    return { allowed: false, retryAfterSeconds: Math.max(1, Math.ceil((bucket.resetAt - at) / 1000)) };
  }

  return {
    async check(bucket) {
      const at = now();
      prune(at);
      return decision(buckets.get(bucket), at);
    },
    async recordFailure(bucket) {
      const at = now();
      prune(at);
      const current = buckets.get(bucket);
      if (!current || current.resetAt <= at) {
        while (buckets.size >= maxBuckets) {
          let oldest: string | undefined;
          let oldestReset = Number.POSITIVE_INFINITY;
          for (const [key, entry] of buckets) {
            if (entry.resetAt < oldestReset) {
              oldest = key;
              oldestReset = entry.resetAt;
            }
          }
          if (oldest === undefined) break;
          buckets.delete(oldest);
        }
        const fresh = { count: 1, resetAt: at + windowMs };
        buckets.set(bucket, fresh);
        return decision(fresh, at);
      }
      current.count += 1;
      return decision(current, at);
    },
    async clear(bucket) {
      buckets.delete(bucket);
    },
  };
}

/** 내부 API 경계를 넘기 전에 버킷 키를 SHA-256 hex로 바꾼다. IP·계정이 저장소에 남지 않는다. */
export async function hashLoginBucket(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export type LoginRateLimitUnavailableReason =
  | "configuration"
  | "timeout"
  | "transport"
  | "non-200"
  | "invalid-reply";

export type HttpLoginRateLimitOptions = {
  baseUrl: string | (() => string | undefined);
  /** 내부 API 인증 헤더. 로그에 남기지 않는다. */
  headers?: Record<string, string> | (() => Record<string, string>);
  /** 앱 내부 API 경로 접두(예: Weather `/v1/admin/login-rate-limit`). 뒤에 `/check`·`/failure`·`/success`를 붙인다. */
  pathPrefix: string;
  timeoutMs?: number;
  /** 실패 원인 분류만 받는다. 주소·버킷·응답 본문은 전달하지 않는다. */
  onUnavailable?: (event: {
    action: "check" | "failure" | "success";
    reason: LoginRateLimitUnavailableReason;
    upstreamStatus: number | null;
    elapsedMs: number;
  }) => void;
  fetch?: typeof fetch;
};

const MAX_RETRY_AFTER_SECONDS = 24 * 60 * 60;

/**
 * 내부 API를 정본으로 쓰는 저장소 어댑터(Weather `{prefix}/{check,failure,success}` 계약).
 * 버킷은 `hashLoginBucket` 결과(64자리 hex)만 받는다.
 * - check·failure 응답: `{allowed: true, retry_after: null}` 또는 `{allowed: false, retry_after: 1..86400}`
 * - success 응답: `{cleared: true}`
 */
export function createHttpLoginRateLimitStore(options: HttpLoginRateLimitOptions): LoginRateLimitStore {
  const prefix = options.pathPrefix.replace(/^\/+|\/+$/g, "");

  async function post(action: "check" | "failure" | "success", bucket: string): Promise<Record<string, unknown>> {
    const started = Date.now();
    let upstreamStatus: number | null = null;
    let readingReply = false;
    const fail = (reason: LoginRateLimitUnavailableReason): never => {
      try {
        options.onUnavailable?.({ action, reason, upstreamStatus, elapsedMs: Math.max(0, Date.now() - started) });
      } catch {
        // 관측 실패가 fail-closed 판정을 바꾸지 않게 한다.
      }
      throw new Error(`login rate-limit store unavailable: ${reason}`);
    };
    const rawBase = typeof options.baseUrl === "function" ? options.baseUrl() : options.baseUrl;
    const base = rawBase?.trim();
    if (!base || !/^[0-9a-f]{64}$/.test(bucket)) return fail("configuration");
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 5000);
    try {
      const headers = typeof options.headers === "function" ? options.headers() : options.headers;
      const response = await (options.fetch ?? fetch)(
        new URL(`${prefix}/${action}`, base.endsWith("/") ? base : `${base}/`),
        {
          method: "POST",
          headers: { "content-type": "application/json", ...headers },
          body: JSON.stringify({ bucket_hash: bucket }),
          cache: "no-store",
          redirect: "error",
          signal: controller.signal,
        },
      );
      upstreamStatus = response.status;
      if (response.status !== 200) {
        await response.body?.cancel().catch(() => undefined);
        return fail("non-200");
      }
      readingReply = true;
      const payload: unknown = await response.json();
      if (!payload || typeof payload !== "object" || Array.isArray(payload)) return fail("invalid-reply");
      return payload as Record<string, unknown>;
    } catch (error) {
      if (error instanceof Error && error.message.startsWith("login rate-limit store unavailable")) throw error;
      return fail(
        controller.signal.aborted
          ? "timeout"
          : readingReply && error instanceof SyntaxError
            ? "invalid-reply"
            : "transport",
      );
    } finally {
      clearTimeout(timer);
    }
  }

  function parseDecision(payload: Record<string, unknown>): LoginLimitDecision {
    if (payload.allowed === true && payload.retry_after === null) return { allowed: true };
    const retry = payload.retry_after;
    if (
      payload.allowed === false &&
      typeof retry === "number" &&
      Number.isInteger(retry) &&
      retry > 0 &&
      retry <= MAX_RETRY_AFTER_SECONDS
    ) {
      return { allowed: false, retryAfterSeconds: retry };
    }
    throw new Error("login rate-limit store unavailable: invalid-reply");
  }

  return {
    async check(bucket) {
      return parseDecision(await post("check", bucket));
    },
    async recordFailure(bucket) {
      return parseDecision(await post("failure", bucket));
    },
    async clear(bucket) {
      const payload = await post("success", bucket);
      if (payload.cleared !== true) throw new Error("login rate-limit store unavailable: invalid-reply");
    },
  };
}

export type LoginVerificationResult = "ok" | "invalid" | "misconfigured";

export type LoginAttemptResult =
  | { outcome: "ok" }
  | { outcome: "invalid" }
  | { outcome: "misconfigured" }
  /** `busy`면 실패가 많아서가 아니라 같은 묶음의 앞선 확인이 끝나지 않아 돌려보낸 것이다. */
  | { outcome: "limited"; retryAfterSeconds: number; busy?: true }
  | { outcome: "unavailable" };

export type LoginGuardOptions = {
  /** 모든 저장소에 함께 확인·기록한다(예: 프로세스 메모리와 공유 저장소). 최소 하나. */
  stores: readonly LoginRateLimitStore[];
  /**
   * 한 버킷에서 동시에 진행할 수 있는 시도 수. 기본 1이다. 한도 직전의 버킷에 동시 요청을 몰아
   * 확인을 함께 통과하는 우회를 막는다. 초과한 요청은 온 순서대로 자리를 기다린다.
   */
  maxConcurrentPerBucket?: number;
  /** 자리를 기다리는 시간. 기본 2500밀리초다. 넘으면 1초 뒤 재시도를 안내한다. 0이면 기다리지 않는다. */
  waitMs?: number;
  /** 한 버킷에서 기다릴 수 있는 시도 수. 기본 5다. 넘으면 바로 1초 뒤 재시도를 안내한다. */
  maxWaitingPerBucket?: number;
  /** 성공하면 버킷을 비운다. 기본 참이다. 여러 계정이 함께 쓰는 버킷은 거짓으로 둔다. */
  clearOnSuccess?: boolean;
};

/**
 * 로그인 시도 한 번을 감싼다. 확인 → 검증 → 실패 기록 또는 성공 시 초기화 순서이며,
 * 본문을 읽는 동안 한도가 바뀌지 않도록 검증 직전에 버킷 자리를 동기적으로 예약한다. 자리가 없으면 잠깐 기다린다.
 * 기다린 시도도 자기 차례에 한도를 다시 확인하므로, 앞 시도의 실패까지 센 뒤에 비밀번호를 본다.
 * `misconfigured`도 실패로 기록해 설정 오류 중 무차별 대입을 늦춘다. 검증이 예외를 던지면 맞고 틀림을 알리지 않는
 * `unavailable`이고 실패로 세지 않는다. 그래서 `verify`는 틀린 비밀번호를 예외로 알리면 안 된다.
 */
export function createLoginGuard(options: LoginGuardOptions) {
  if (options.stores.length === 0) throw new Error("로그인 제한 저장소가 하나 이상 필요합니다.");
  const maxConcurrent = options.maxConcurrentPerBucket ?? 1;
  const waitMs = options.waitMs ?? 2500;
  const maxWaiting = options.maxWaitingPerBucket ?? 5;
  const verifying = new Map<string, number>();
  const waiting = new Map<string, (() => void)[]>();

  /** 자리를 잡으면 참. 첫 await 전에 동기적으로 잡으므로 확인과 검증 사이에 다른 시도가 끼어들지 못한다. */
  function enter(bucket: string): boolean | Promise<boolean> {
    const inflight = verifying.get(bucket) ?? 0;
    if (inflight < maxConcurrent) {
      verifying.set(bucket, inflight + 1);
      return true;
    }
    const queue = waiting.get(bucket) ?? [];
    if (waitMs <= 0 || queue.length >= maxWaiting) return false;
    waiting.set(bucket, queue);
    return new Promise((resolve) => {
      const take = () => {
        clearTimeout(timer);
        resolve(true);
      };
      const timer = setTimeout(() => {
        queue.splice(queue.indexOf(take), 1);
        if (queue.length === 0) waiting.delete(bucket);
        resolve(false);
      }, waitMs);
      queue.push(take);
    });
  }

  /** 기다리는 시도가 있으면 자리를 그대로 넘긴다. 비웠다가 다시 잡으면 새로 온 시도가 앞지른다. */
  function leave(bucket: string) {
    const queue = waiting.get(bucket);
    const next = queue?.shift();
    if (queue?.length === 0) waiting.delete(bucket);
    if (next) return next();
    const remaining = (verifying.get(bucket) ?? 1) - 1;
    if (remaining > 0) verifying.set(bucket, remaining);
    else verifying.delete(bucket);
  }

  async function checkAll(bucket: string): Promise<LoginAttemptResult | null> {
    const decisions = await Promise.all(options.stores.map((store) => store.check(bucket)));
    let retryAfter = 0;
    for (const decision of decisions) {
      if (!decision.allowed) retryAfter = Math.max(retryAfter, decision.retryAfterSeconds);
    }
    return retryAfter > 0 ? { outcome: "limited", retryAfterSeconds: retryAfter } : null;
  }

  async function attempt(
    bucket: string,
    verify: () => Promise<LoginVerificationResult>,
  ): Promise<LoginAttemptResult> {
    const entered = enter(bucket);
    if (!(entered === true || (await entered))) return { outcome: "limited", retryAfterSeconds: 1, busy: true };
    try {
      let limited: LoginAttemptResult | null;
      try {
        limited = await checkAll(bucket);
      } catch {
        return { outcome: "unavailable" };
      }
      if (limited) return limited;
      let result: LoginVerificationResult;
      try {
        result = await verify();
      } catch {
        return { outcome: "unavailable" };
      }
      try {
        if (result === "ok") {
          if (options.clearOnSuccess !== false) await Promise.all(options.stores.map((store) => store.clear(bucket)));
          return { outcome: "ok" };
        }
        await Promise.all(options.stores.map((store) => store.recordFailure(bucket)));
      } catch {
        return { outcome: "unavailable" };
      }
      return { outcome: result };
    } finally {
      leave(bucket);
    }
  }

  return { attempt, check: checkAll };
}

export type LoginGuard = ReturnType<typeof createLoginGuard>;

export type LoginLimitWindow = {
  /** 창 안에서 허용하는 실패 수. */
  limit: number;
  windowSeconds: number;
};

/** 접속 주소를 알 때의 기본값. 주소마다 따로 센다. */
const CLIENT_WINDOW: LoginLimitWindow = { limit: 5, windowSeconds: 600 };
/** 계정이 여럿일 때 한 주소의 모든 계정을 합친 기본값. 성공해도 지우지 않는다. */
const NETWORK_WINDOW: LoginLimitWindow = { limit: 20, windowSeconds: 600 };
/** 접속 주소를 모를 때의 기본값. 모두 함께 세므로 남이 채운 한도가 빨리 풀리게 창을 짧게 둔다. */
const SHARED_WINDOW: LoginLimitWindow = { limit: 20, windowSeconds: 60 };

export type LoginLimitScope = "client" | "network" | "shared";

export type AdminLoginLimitOptions = {
  /** 같은 프로세스의 번들 층이 실패 수를 공유할 이름(권장: 세션 audience). */
  key: string;
  client?: LoginLimitWindow;
  /**
   * 계정이 여럿인 앱에서 켠다. `client`를 주소와 아이디의 짝마다 세고, 성공하면 그 짝만 지운다. 주소 전체는 `network`로
   * 따로 세고 성공해도 지우지 않는다. 자기 계정으로 로그인해 다른 계정의 실패 수를 지우지 못하게 한다.
   */
  perAccount?: boolean;
  network?: LoginLimitWindow;
  /** 접속 주소를 모를 때. `"reject"`면 세지 않고 로그인을 거절한다. */
  shared?: LoginLimitWindow | "reject";
  /**
   * 메모리와 함께 볼 저장소(내부 API, 감사 기록 등). 묶음마다 한 번 불러 같은 횟수와 창을 넘긴다. 저장소에 가는
   * 버킷은 `ip:<clientIpBucket의 값>` 또는 `shared`이고 `hashBuckets`면 그 SHA-256이다. `perAccount`면 `client`의
   * 버킷 뒤에 아이디의 SHA-256이 붙고, 주소만 세는 `network`가 더해진다.
   */
  stores?: (scope: LoginLimitScope, window: LoginLimitWindow) => readonly LoginRateLimitStore[];
  hashBuckets?: boolean;
  now?: () => number;
};

/**
 * 관리 화면 로그인의 실패 제한. 접속 주소를 알면 주소마다, 모르면 모두 한 묶음으로 센다. 주소는 호출자가
 * `trustedClientIp`로 정하고, 믿을 수 없으면 null을 준다. 주소로 읽을 수 없는 값은 null과 같다.
 */
export function createAdminLoginLimit(options: AdminLoginLimitOptions) {
  const perAccount = options.perAccount === true;
  function guard(scope: LoginLimitScope, window: LoginLimitWindow): LoginGuard {
    for (const value of [window.limit, window.windowSeconds]) {
      if (!Number.isSafeInteger(value) || value <= 0) throw new Error("로그인 제한의 횟수와 창은 양의 정수여야 합니다.");
    }
    const memory = createMemoryLoginRateLimitStore({ key: `${options.key}:${scope}`, now: options.now, ...window });
    return createLoginGuard({
      stores: [memory, ...(options.stores?.(scope, window) ?? [])],
      clearOnSuccess: !perAccount || scope === "client",
    });
  }
  const client = guard("client", options.client ?? CLIENT_WINDOW);
  const network = perAccount ? guard("network", options.network ?? NETWORK_WINDOW) : null;
  const shared = options.shared === "reject" ? null : guard("shared", options.shared ?? SHARED_WINDOW);

  return {
    perAccount,
    /** `username`은 입력한 아이디다. 있는 계정인지 확인하지 않고 세며 `perAccount`일 때만 쓴다. */
    async attempt(
      clientIp: string | null,
      verify: () => Promise<LoginVerificationResult>,
      username = "",
    ): Promise<LoginAttemptResult> {
      const address = clientIpBucket(clientIp);
      const selected = address ? client : shared;
      if (!selected) return { outcome: "unavailable" };
      const named = async (value: string) => (options.hashBuckets ? await hashLoginBucket(value) : value);
      const bucket = address ? `ip:${address}` : "shared";
      if (!network || !address) return selected.attempt(await named(bucket), verify);
      const account = await hashLoginBucket(username.trim().toLowerCase());
      const [whole, pair] = [await named(bucket), await named(`${bucket}|${account}`)];
      let inner: LoginAttemptResult | undefined;
      const outer = await network.attempt(whole, async () => {
        inner = await selected.attempt(pair, verify);
        // 판정이 나오지 않은 시도는 주소 전체에도 세지 않는다.
        if (inner.outcome === "limited" || inner.outcome === "unavailable") throw new Error(inner.outcome);
        return inner.outcome;
      });
      return outer.outcome === "unavailable" && inner?.outcome === "limited" ? inner : outer;
    },
  };
}

export type AdminLoginLimit = ReturnType<typeof createAdminLoginLimit>;
