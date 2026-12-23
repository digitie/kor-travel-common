// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { createHmac } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import {
  createAdminSession,
  createCachedRevocationStore,
  createHttpRevocationStore,
  createMemoryRevocationStore,
  isStrongSessionSecret,
  parseCookieHeader,
  type SessionRef,
  type SessionRevocationStore,
} from "../src/admin-session.js";

// 시험 전용 비밀이다. 실제 배포 값이 아니다.
const KEY = "시험용-세션-비밀-".padEnd(40, "z");
const UA = "Mozilla/5.0 (kt-test)";
const T0 = Date.UTC(2026, 11, 17, 3, 0, 0);

function headers(ua = UA) {
  return new Headers({ "user-agent": ua });
}

function session(overrides: Partial<Parameters<typeof createAdminSession>[0]> = {}) {
  let now = T0;
  const instance = createAdminSession({
    audience: `test-${Math.random()}`,
    cookieName: "kt_test_session",
    secret: KEY,
    revocations: createMemoryRevocationStore({ key: `rev-${Math.random()}` }),
    now: () => now,
    ...overrides,
  });
  return { instance, advance: (ms: number) => (now += ms) };
}

// 기존 앱 발급기(Map·Geo·Weather)의 형식을 Node crypto로 독립 재현한다.
function legacyToken(payload: Record<string, unknown>, secret = KEY) {
  const sign = (text: string) => createHmac("sha256", secret).update(text).digest("base64url");
  const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return `${body}.${sign(body)}`;
}

describe("세션 비밀", () => {
  it("짧은 값·예시 값·반복 문자를 거절한다", () => {
    expect(isStrongSessionSecret(KEY)).toBe(true);
    expect(isStrongSessionSecret("x".repeat(31))).toBe(false);
    expect(isStrongSessionSecret("a".repeat(64))).toBe(false);
    expect(isStrongSessionSecret("change-this-session-secret-for-production")).toBe(false);
    expect(isStrongSessionSecret(undefined)).toBe(false);
  });

  it("브라우저에서는 만들 수 없다", () => {
    vi.stubGlobal("window", {});
    vi.stubGlobal("document", {});
    try {
      expect(() => session()).toThrow("서버 전용");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("forget은 유효 쿠키만 캐시에서 지운다", async () => {
    const forget = vi.fn();
    const { instance } = session({ revocations: { isRevoked: async () => false, revoke: vi.fn(), forget } });
    await instance.forget("forged.value", headers());
    expect(forget).not.toHaveBeenCalled();
    const token = await instance.issue("admin", headers());
    await instance.forget(token, headers());
    expect(forget).toHaveBeenCalledWith(expect.objectContaining({ token }));
  });

  it("폐기 저장소를 고르지 않으면 만들 수 없다", () => {
    expect(() => createAdminSession({ audience: "a", cookieName: "c", secret: KEY } as never)).toThrow();
  });

  it("비밀이 약하면 발급은 예외, 검증은 misconfigured", async () => {
    const weak = "short";
    const { instance } = session({ secret: weak });
    await expect(instance.issue("admin")).rejects.toThrow();
    expect(await instance.verify("a.b")).toEqual({ status: "misconfigured" });
    const dev = session({ secret: weak, allowWeakSecret: true }).instance;
    expect((await dev.verify(await dev.issue("admin"))).status).toBe("valid");
  });
});

describe("발급·검증", () => {
  it("발급한 쿠키를 검증하고 subject·만료를 돌려준다", async () => {
    const { instance } = session();
    const token = await instance.issue("admin", headers());
    const result = await instance.verify(token, headers());
    expect(result).toMatchObject({ status: "valid", subject: "admin", expiresAt: T0 / 1000 + 8 * 3600 });
  });

  it("기존 앱이 발급한 같은 형식의 쿠키를 그대로 받는다", async () => {
    const audience = "kor-travel-map-admin";
    const { instance } = session({ audience });
    const iat = T0 / 1000 - 10;
    const fp = createHmac("sha256", KEY).update(`fingerprint:${UA}`).digest("base64url");
    const cookie = legacyToken({ aud: audience, exp: iat + 3600, fp, iat, sid: "c2lk", sub: "admin", v: 1 });
    expect(await instance.verify(cookie, headers())).toMatchObject({ status: "valid", sid: "c2lk" });
  });

  it("서명·audience·version·만료·UA·subject가 어긋나면 거절한다", async () => {
    const { instance, advance } = session({ expectedSubject: () => "admin" });
    const token = await instance.issue("admin", headers());
    const [body, signature] = token.split(".") as [string, string];
    const flipped = signature.slice(0, -1) + (signature.endsWith("A") ? "B" : "A");
    for (const bad of [`${body}.${flipped}`, `${body}.${signature}.x`, "", "a".repeat(3000), `${body}`]) {
      expect((await instance.verify(bad, headers())).status).toBe("invalid");
    }
    expect((await instance.verify(token, headers("Other/1.0"))).status).toBe("invalid");
    const other = session({ audience: "other" }).instance;
    expect((await other.verify(token, headers())).status).toBe("invalid");
    const v2 = session({ version: 2 }).instance;
    expect((await v2.verify(token, headers())).status).toBe("invalid");
    const renamed = session({ expectedSubject: "operator" }).instance;
    expect((await renamed.verify(token, headers())).status).toBe("invalid");
    advance(8 * 3600 * 1000);
    expect((await instance.verify(token, headers())).status).toBe("invalid");
  });

  it("미래 발급·과도한 수명은 거절한다", async () => {
    const audience = "aud-future";
    const { instance } = session({ audience });
    const fp = createHmac("sha256", KEY).update(`fingerprint:${UA}`).digest("base64url");
    const now = T0 / 1000;
    const future = legacyToken({ aud: audience, exp: now + 7200, fp, iat: now + 120, sid: "c2lk", sub: "a", v: 1 });
    const longLived = legacyToken({ aud: audience, exp: now + 9 * 3600 + 120, fp, iat: now, sid: "c2lk", sub: "a", v: 1 });
    expect((await instance.verify(future, headers())).status).toBe("invalid");
    expect((await instance.verify(longLived, headers())).status).toBe("invalid");
  });

  it("UA 묶음을 끄면 다른 브라우저에서도 받는다", async () => {
    const { instance } = session({ bindUserAgent: false });
    const token = await instance.issue("admin", headers());
    expect((await instance.verify(token, headers("Other/1.0"))).status).toBe("valid");
  });

  it("비밀 공급 함수의 실패는 unavailable", async () => {
    const { instance } = session({ secret: () => Promise.reject(new Error("io")) });
    expect((await instance.verify("a.b")).status).toBe("unavailable");
  });
});

describe("폐기", () => {
  it("유효 세션만 기록하고 이후 검증을 거절한다", async () => {
    const store = createMemoryRevocationStore({ key: `t-${Math.random()}`, now: () => T0 });
    const revoke = vi.spyOn(store, "revoke");
    const { instance } = session({ revocations: store });
    const token = await instance.issue("admin", headers());
    expect(await instance.revoke("forged.value", headers())).toBe("ignored");
    expect(revoke).not.toHaveBeenCalled();
    expect(await instance.revoke(token, headers())).toBe("revoked");
    expect((await instance.verify(token, headers())).status).toBe("invalid");
    const fresh = await instance.issue("admin", headers());
    expect((await instance.verify(fresh, headers())).status).toBe("valid");
  });

  it("폐기 저장소 오류는 unavailable(fail-closed)", async () => {
    const broken: SessionRevocationStore = {
      isRevoked: () => Promise.reject(new Error("down")),
      revoke: () => Promise.reject(new Error("down")),
    };
    const { instance } = session({ revocations: broken });
    const token = await instance.issue("admin", headers());
    expect((await instance.verify(token, headers())).status).toBe("unavailable");
    expect(await instance.revoke(token, headers())).toBe("unavailable");
  });

  it("메모리 저장소는 같은 key면 번들 층 사이에서 공유한다", async () => {
    const key = `shared-${Math.random()}`;
    const ref: SessionRef = { sid: "c2lk", exp: T0 / 1000 + 60, token: String(1) };
    await createMemoryRevocationStore({ key, now: () => T0 }).revoke(ref);
    expect(await createMemoryRevocationStore({ key, now: () => T0 }).isRevoked(ref)).toBe(true);
    expect(await createMemoryRevocationStore({ key, now: () => T0 + 61_000 }).isRevoked(ref)).toBe(false);
  });

  it("메모리 저장소는 상한을 넘으면 가장 먼저 만료될 기록부터 버린다", async () => {
    const store = createMemoryRevocationStore({ key: `cap-${Math.random()}`, maxEntries: 2, now: () => T0 });
    const ref = (sid: string, offset: number): SessionRef => ({ sid, exp: T0 / 1000 + offset, token: sid });
    await store.revoke(ref("a", 30));
    await store.revoke(ref("b", 90));
    await store.revoke(ref("c", 60));
    expect(await store.isRevoked(ref("a", 30))).toBe(false);
    expect(await store.isRevoked(ref("b", 90))).toBe(true);
    expect(await store.isRevoked(ref("c", 60))).toBe(true);
  });
});

describe("캐시한 폐기 저장소", () => {
  function counting(revoked = false) {
    let resolveNext: (() => void) | null = null;
    const inner: SessionRevocationStore & { calls: number; gate: boolean } = {
      calls: 0,
      gate: false,
      isRevoked() {
        inner.calls += 1;
        if (!inner.gate) return Promise.resolve(revoked);
        return new Promise((resolve) => (resolveNext = () => resolve(revoked)));
      },
      revoke: vi.fn(() => Promise.resolve()),
    };
    return { inner, release: () => resolveNext?.() };
  }
  const ref: SessionRef = { sid: "s", exp: 9e9, token: String(9) };

  it("active 판정을 TTL 동안 재사용하고 동시 확인을 하나로 묶는다", async () => {
    let now = 0;
    const { inner, release } = counting();
    const cached = createCachedRevocationStore(inner, { ttlMs: 1000, now: () => now });
    inner.gate = true;
    const both = Promise.all([cached.isRevoked(ref), cached.isRevoked(ref)]);
    release();
    expect(await both).toEqual([false, false]);
    expect(inner.calls).toBe(1);
    inner.gate = false;
    expect(await cached.isRevoked(ref)).toBe(false);
    expect(inner.calls).toBe(1);
    now = 1001;
    await cached.isRevoked(ref);
    expect(inner.calls).toBe(2);
  });

  it("fresh는 캐시를 건너뛰고, 폐기 뒤에는 다시 캐시하지 않는다", async () => {
    const now = 0;
    const { inner } = counting();
    const cached = createCachedRevocationStore(inner, { ttlMs: 1000, now: () => now });
    await cached.isRevoked(ref);
    await cached.isRevoked(ref, { fresh: true });
    expect(inner.calls).toBe(2);
    await cached.revoke(ref);
    expect(inner.revoke).toHaveBeenCalledOnce();
    await cached.isRevoked(ref);
    await cached.isRevoked(ref);
    expect(inner.calls).toBe(4);
  });

  it("key를 주면 같은 프로세스의 다른 인스턴스와 캐시를 공유한다", async () => {
    const key = `cache-${Math.random()}`;
    const { inner } = counting();
    const first = createCachedRevocationStore(inner, { key });
    const second = createCachedRevocationStore(inner, { key });
    await first.isRevoked(ref);
    await second.isRevoked(ref);
    expect(inner.calls).toBe(1);
    await first.revoke(ref);
    await second.isRevoked(ref);
    expect(inner.calls).toBe(2);
  });

  it("조회 실패는 저장하지 않고 그대로 던진다", async () => {
    const inner: SessionRevocationStore = { isRevoked: vi.fn(() => Promise.reject(new Error("down"))), revoke: vi.fn() };
    const cached = createCachedRevocationStore(inner);
    await expect(cached.isRevoked(ref)).rejects.toThrow("down");
    await expect(cached.isRevoked(ref)).rejects.toThrow("down");
    expect(inner.isRevoked).toHaveBeenCalledTimes(2);
  });
});

describe("내부 API 폐기 저장소", () => {
  const ADMIN_HEADER = "x-admin-token";
  it("Weather 계약으로 조회·기록하고 이상 응답은 예외", async () => {
    const calls: Array<{ url: string; body: unknown; headers: Headers }> = [];
    const replies = [{ revoked: false }, { revoked: true }, { revoked: "no" }];
    const fetchMock = vi.fn(async (url: URL | RequestInfo, init?: RequestInit) => {
      calls.push({ url: String(url), body: JSON.parse(String(init?.body)), headers: new Headers(init?.headers) });
      return Response.json(replies.shift());
    }) as unknown as typeof fetch;
    const store = createHttpRevocationStore({ checkPath: "/v1/admin/session-revocations/check", revokePath: "/v1/admin/session-revocations/revoke", baseUrl: "http://api.example.test:8000", headers: { [ADMIN_HEADER]: "test-token" }, fetch: fetchMock });
    const cookie = "cookie-value";
    const ref: SessionRef = { sid: "s", exp: 1, token: cookie };
    expect(await store.isRevoked(ref)).toBe(false);
    await store.revoke(ref);
    await expect(store.isRevoked(ref)).rejects.toThrow();
    expect(calls[0]).toMatchObject({ url: "http://api.example.test:8000/v1/admin/session-revocations/check", body: { session: "cookie-value" } });
    expect(calls[1]?.url).toBe("http://api.example.test:8000/v1/admin/session-revocations/revoke");
    expect(calls[0]?.headers.get(ADMIN_HEADER)).toBe("test-token");
  });

  it("비 200·미설정은 예외", async () => {
    const fetchMock = vi.fn(async () => new Response("x", { status: 500 })) as unknown as typeof fetch;
    const ref: SessionRef = { sid: "s", exp: 1, token: String(1) };
    await expect(createHttpRevocationStore({ checkPath: "/v1/admin/session-revocations/check", revokePath: "/v1/admin/session-revocations/revoke", baseUrl: "http://a", fetch: fetchMock }).isRevoked(ref)).rejects.toThrow();
    await expect(createHttpRevocationStore({ checkPath: "/v1/admin/session-revocations/check", revokePath: "/v1/admin/session-revocations/revoke", baseUrl: () => undefined, fetch: fetchMock }).isRevoked(ref)).rejects.toThrow();
  });
});

describe("임시 비밀번호", () => {
  it.each(["required", "validFrom", "revoked"])("확인하는 동안(%s) 비밀번호가 바뀌어도 임시 비밀번호로 받은 세션은 valid가 되지 않는다", async (during) => {
    let pending = true;
    let from: number | null = null;
    let changeAt = "";
    // 값을 읽은 뒤 답하기 전에 비밀번호가 바뀐다.
    async function answer<T>(step: string, value: T): Promise<T> {
      await Promise.resolve();
      if (step === changeAt) {
        pending = false;
        from = T0 / 1000 + 1;
      }
      return value;
    }
    const { instance } = session({
      passwordChangeRequired: () => answer("required", pending),
      validFrom: () => answer("validFrom", from),
      revocations: { isRevoked: () => answer("revoked", false), revoke: vi.fn() },
    });
    const token = await instance.issue("admin", headers());
    expect((await instance.verify(token, headers())).status).toBe("password_change");
    changeAt = during;
    expect((await instance.verify(token, headers())).status).not.toBe("valid");
    expect((await instance.verify(token, headers())).status).toBe("invalid");
  });
});

describe("요청·쿠키", () => {
  it("쿠키 헤더를 해석하고 상태 변경 요청은 fresh로 확인한다", async () => {
    expect(parseCookieHeader("a=1; kt_test_session=v.s; b=2", "kt_test_session")).toBe("v.s");
    expect(parseCookieHeader("kt_test_session=", "kt_test_session")).toBeUndefined();
    const isRevoked = vi.fn(async () => false);
    const { instance } = session({ revocations: { isRevoked, revoke: vi.fn() } });
    const token = await instance.issue("admin", headers());
    const request = new Request("http://ui/", { method: "POST", headers: { cookie: `kt_test_session=${token}`, "user-agent": UA } });
    expect((await instance.verifyRequest(request)).status).toBe("valid");
    expect(isRevoked).toHaveBeenLastCalledWith(expect.objectContaining({ token }), { fresh: true });
    const jar = { get: (name: string) => (name === "kt_test_session" ? { value: token } : undefined) };
    await instance.verifyRequest({ headers: headers(), cookies: jar, method: "GET" });
    expect(isRevoked).toHaveBeenLastCalledWith(expect.objectContaining({ token }), { fresh: false });
  });

  it("쿠키 옵션은 strict·httpOnly이고 https일 때 Secure", () => {
    const { instance } = session();
    expect(instance.cookieOptions(new Request("https://admin.example.org/"))).toEqual({
      httpOnly: true, sameSite: "strict", secure: true, path: "/", maxAge: 8 * 3600,
    });
    expect(instance.expiredCookieOptions(new Request("http://ui/")).maxAge).toBe(0);
    expect(instance.expiredCookieOptions(new Request("http://ui/")).secure).toBe(false);
  });
});
