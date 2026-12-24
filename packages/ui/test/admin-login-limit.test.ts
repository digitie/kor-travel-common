// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { createHash } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import {
  createHttpLoginRateLimitStore,
  createLoginGuard,
  createMemoryLoginRateLimitStore,
  hashLoginBucket,
  type LoginRateLimitStore,
  createAdminLoginLimit,
} from "../src/admin-login-limit.js";

describe("메모리 저장소", () => {
  it("창 안의 실패 한도를 넘으면 남은 시간을 알려 주고 창이 지나면 풀린다", async () => {
    let now = 0;
    const store = createMemoryLoginRateLimitStore({ limit: 3, windowSeconds: 60, now: () => now });
    for (let i = 0; i < 2; i += 1) expect(await store.recordFailure("ip:a")).toEqual({ allowed: true });
    expect(await store.recordFailure("ip:a")).toEqual({ allowed: false, retryAfterSeconds: 60 });
    now = 30_500;
    expect(await store.check("ip:a")).toEqual({ allowed: false, retryAfterSeconds: 30 });
    expect(await store.check("ip:b")).toEqual({ allowed: true });
    now = 60_000;
    expect(await store.check("ip:a")).toEqual({ allowed: true });
  });

  it("성공하면 초기화하고 버킷 상한을 지킨다", async () => {
    const store = createMemoryLoginRateLimitStore({ limit: 1, maxBuckets: 2, now: () => 0 });
    await store.recordFailure("a");
    await store.clear("a");
    expect(await store.check("a")).toEqual({ allowed: true });
    await store.recordFailure("a");
    await store.recordFailure("b");
    await store.recordFailure("c");
    const states = await Promise.all(["a", "b", "c"].map((key) => store.check(key)));
    expect(states.filter((state) => !state.allowed)).toHaveLength(2);
  });

  it("key를 주면 같은 프로세스의 다른 인스턴스와 공유한다", async () => {
    const key = `shared-${Math.random()}`;
    await createMemoryLoginRateLimitStore({ key, limit: 1, now: () => 0 }).recordFailure("x");
    expect((await createMemoryLoginRateLimitStore({ key, limit: 1, now: () => 0 }).check("x")).allowed).toBe(false);
  });
});

describe("버킷 해시", () => {
  it("SHA-256 hex", async () => {
    expect(await hashLoginBucket("ip:203.0.113.9")).toBe(createHash("sha256").update("ip:203.0.113.9").digest("hex"));
  });
});

describe("내부 API 저장소", () => {
  const bucket = "a".repeat(64);

  function store(replies: Array<Response | Error>, onUnavailable = vi.fn()) {
    const calls: Array<{ url: string; body: unknown }> = [];
    const fetchMock = vi.fn(async (url: URL | RequestInfo, init?: RequestInit) => {
      calls.push({ url: String(url), body: JSON.parse(String(init?.body)) });
      const next = replies.shift();
      if (next instanceof Error) throw next;
      return next!;
    }) as unknown as typeof fetch;
    return { calls, onUnavailable, store: createHttpLoginRateLimitStore({ pathPrefix: "/v1/admin/login-rate-limit", baseUrl: "http://api.example.test/", fetch: fetchMock, onUnavailable }) };
  }

  it("Weather 계약의 세 동작을 해석한다", async () => {
    const { calls, store: s } = store([
      Response.json({ allowed: true, retry_after: null }),
      Response.json({ allowed: false, retry_after: 120 }),
      Response.json({ cleared: true }),
    ]);
    expect(await s.check(bucket)).toEqual({ allowed: true });
    expect(await s.recordFailure(bucket)).toEqual({ allowed: false, retryAfterSeconds: 120 });
    await s.clear(bucket);
    expect(calls.map((call) => call.url)).toEqual([
      "http://api.example.test/v1/admin/login-rate-limit/check",
      "http://api.example.test/v1/admin/login-rate-limit/failure",
      "http://api.example.test/v1/admin/login-rate-limit/success",
    ]);
    expect(calls[0]?.body).toEqual({ bucket_hash: bucket });
  });

  it("해시가 아닌 버킷·비 200·이상 응답·전송 오류는 원인만 알리고 예외", async () => {
    const { store: s, onUnavailable } = store([
      new Response("", { status: 503 }),
      Response.json({ allowed: false, retry_after: 0 }),
      new Response("not json", { status: 200 }),
      new TypeError("fetch failed"),
    ]);
    await expect(s.check("ip:raw")).rejects.toThrow();
    await expect(s.check(bucket)).rejects.toThrow();
    await expect(s.check(bucket)).rejects.toThrow();
    await expect(s.check(bucket)).rejects.toThrow();
    await expect(s.check(bucket)).rejects.toThrow();
    const reasons = onUnavailable.mock.calls.map(([event]) => event.reason);
    expect(reasons).toEqual(["configuration", "non-200", "invalid-reply", "transport"]);
    expect(JSON.stringify(onUnavailable.mock.calls)).not.toContain(bucket);
  });
});

describe("내부 API 저장소 시간 초과", () => {
  it("응답이 멈추면 timeout으로 알리고 예외", async () => {
    const onUnavailable = vi.fn();
    const hang = vi.fn((_url: URL | RequestInfo, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
      }),
    ) as unknown as typeof fetch;
    const store = createHttpLoginRateLimitStore({ baseUrl: "http://a/", pathPrefix: "/p", timeoutMs: 10, fetch: hang, onUnavailable });
    await expect(store.check("a".repeat(64))).rejects.toThrow();
    expect(onUnavailable.mock.calls[0]?.[0].reason).toBe("timeout");
  });
});

describe("로그인 가드", () => {
  it("실패를 기록하고 한도를 넘으면 검증을 부르지 않는다", async () => {
    const guard = createLoginGuard({ stores: [createMemoryLoginRateLimitStore({ limit: 2, now: () => 0 })] });
    const verify = vi.fn(async () => "invalid" as const);
    expect(await guard.attempt("b", verify)).toEqual({ outcome: "invalid" });
    expect(await guard.attempt("b", verify)).toEqual({ outcome: "invalid" });
    expect(await guard.attempt("b", verify)).toEqual({ outcome: "limited", retryAfterSeconds: 600 });
    expect(verify).toHaveBeenCalledTimes(2);
  });

  it("성공하면 모든 저장소를 비우고, misconfigured도 실패로 세며, 예외는 세지 않는다", async () => {
    const memory = createMemoryLoginRateLimitStore({ limit: 5, now: () => 0 });
    const clear = vi.spyOn(memory, "clear");
    const record = vi.spyOn(memory, "recordFailure");
    const guard = createLoginGuard({ stores: [memory] });
    expect(await guard.attempt("b", async () => "misconfigured")).toEqual({ outcome: "misconfigured" });
    expect(await guard.attempt("b", async () => { throw new Error("x"); })).toEqual({ outcome: "unavailable" });
    expect(record).toHaveBeenCalledTimes(1);
    expect(await guard.attempt("b", async () => "ok")).toEqual({ outcome: "ok" });
    expect(clear).toHaveBeenCalledWith("b");
  });

  it("저장소가 응답하지 못하면 unavailable", async () => {
    const down: LoginRateLimitStore = {
      check: () => Promise.reject(new Error("down")),
      recordFailure: () => Promise.reject(new Error("down")),
      clear: () => Promise.reject(new Error("down")),
    };
    const verify = vi.fn(async () => "ok" as const);
    expect(await createLoginGuard({ stores: [down] }).attempt("b", verify)).toEqual({ outcome: "unavailable" });
    expect(verify).not.toHaveBeenCalled();
    const flaky: LoginRateLimitStore = { ...down, check: async () => ({ allowed: true }) };
    expect(await createLoginGuard({ stores: [flaky] }).attempt("b", verify)).toEqual({ outcome: "unavailable" });
  });

  it("기다리지 않게 두면 같은 버킷의 동시 시도는 하나만 검증한다", async () => {
    const guard = createLoginGuard({ stores: [createMemoryLoginRateLimitStore({ now: () => 0 })], waitMs: 0 });
    let release!: () => void;
    const first = guard.attempt("b", () => new Promise((resolve) => (release = () => resolve("invalid"))));
    expect(await guard.attempt("b", async () => "ok")).toEqual({ outcome: "limited", retryAfterSeconds: 1, busy: true });
    expect(await guard.attempt("other", async () => "ok")).toEqual({ outcome: "ok" });
    await vi.waitFor(() => expect(release).toBeTypeOf("function"));
    release();
    expect(await first).toEqual({ outcome: "invalid" });
    expect(await guard.attempt("b", async () => "ok")).toEqual({ outcome: "ok" });
  });

  it("겹친 시도는 온 순서대로 기다렸다가 하나씩 확인한다", async () => {
    const guard = createLoginGuard({ stores: [createMemoryLoginRateLimitStore({ now: () => 0 })] });
    const seen: number[] = [];
    let running = 0;
    const results = await Promise.all([0, 1, 2].map((index) => guard.attempt("b", async () => {
      expect(++running).toBe(1);
      await new Promise((resolve) => setTimeout(resolve, 5));
      running -= 1;
      seen.push(index);
      return "ok";
    })));
    expect(results.map((result) => result.outcome)).toEqual(["ok", "ok", "ok"]);
    expect(seen).toEqual([0, 1, 2]);
  });

  it("기다린 시도도 앞선 실패를 센 뒤에 확인한다", async () => {
    const guard = createLoginGuard({ stores: [createMemoryLoginRateLimitStore({ limit: 2, now: () => 0 })] });
    const verify = vi.fn(async () => "invalid" as const);
    const results = await Promise.all([1, 2, 3, 4].map(() => guard.attempt("b", verify)));
    expect(results.map((result) => result.outcome)).toEqual(["invalid", "invalid", "limited", "limited"]);
    expect(results.at(-1)).not.toHaveProperty("busy");
    expect(verify).toHaveBeenCalledTimes(2);
  });

  it("기다리는 시간과 수에는 끝이 있고, 자리가 나면 다시 받는다", async () => {
    vi.useFakeTimers();
    try {
      const guard = createLoginGuard({
        stores: [createMemoryLoginRateLimitStore({ now: () => 0 })], waitMs: 100, maxWaitingPerBucket: 1,
      });
      const busy = { outcome: "limited", retryAfterSeconds: 1, busy: true };
      let release!: () => void;
      const first = guard.attempt("b", () => new Promise((resolve) => (release = () => resolve("ok"))));
      const late = guard.attempt("b", async () => "ok");
      expect(await guard.attempt("b", async () => "ok")).toEqual(busy);
      await vi.advanceTimersByTimeAsync(100);
      expect(await late).toEqual(busy);
      release();
      expect(await first).toEqual({ outcome: "ok" });
      expect(await guard.attempt("b", async () => "ok")).toEqual({ outcome: "ok" });
    } finally {
      vi.useRealTimers();
    }
  });

  it("저장소가 없으면 만들 수 없다", () => {
    expect(() => createLoginGuard({ stores: [] })).toThrow();
  });
});

describe("관리 화면 실패 제한", () => {
  const wrong = async () => "invalid" as const;
  it("접속자를 구분하면 따로 세고, 못 하면 함께 세되 더 빨리 풀린다", async () => {
    let at = 0;
    const limit = createAdminLoginLimit({ key: "admin-limit-default", now: () => at });
    const failures = async (ip: string | null) => {
      for (let count = 0; ; count += 1) {
        const result = await limit.attempt(ip, wrong);
        if (result.outcome === "limited") return { count, wait: result.retryAfterSeconds };
      }
    };
    const known = await failures("203.0.113.7");
    const unknown = await failures(null);
    expect(known.count).toBeLessThan(unknown.count);
    expect(known.wait).toBeGreaterThan(unknown.wait);
    expect((await limit.attempt("203.0.113.8", async () => "ok")).outcome).toBe("ok");
    at = unknown.wait * 1000;
    expect((await limit.attempt(null, async () => "ok")).outcome).toBe("ok");
    expect((await limit.attempt("203.0.113.7", async () => "ok")).outcome).toBe("limited");
  });

  it("표기가 달라도 같은 접속자로 세고, 주소로 읽을 수 없으면 주소를 모르는 것으로 본다", async () => {
    const seen: string[] = [];
    const limit = createAdminLoginLimit({
      key: "admin-limit-notation",
      stores: () => [{
        check: async (bucket: string) => { seen.push(bucket); return { allowed: true } as const; },
        recordFailure: async () => ({ allowed: true }) as const,
        clear: async () => undefined,
      }],
    });
    for (const ip of ["203.0.113.7", "203.0.113.7:51234", "::ffff:203.0.113.7", "2001:db8::1", "[2001:DB8::2]:443", "unknown"]) {
      await limit.attempt(ip, wrong);
    }
    expect(new Set(seen.slice(0, 3))).toEqual(new Set(["ip:203.0.113.7"]));
    expect(seen[3]).toBe(seen[4]);
    expect(seen[5]).toBe("shared");
    const rejecting = createAdminLoginLimit({ key: "admin-limit-notation-reject", shared: "reject" });
    expect((await rejecting.attempt("unknown", wrong)).outcome).toBe("unavailable");
  });

  it("다른 저장소에 묶음마다 같은 횟수와 창을 넘기고 버킷을 해시할 수 있다", async () => {
    const seen: string[] = [];
    const stores = vi.fn((scope: string, window: { limit: number }) => [{
      check: async (bucket: string) => { seen.push(`${scope}:${window.limit}:${bucket}`); return { allowed: true } as const; },
      recordFailure: async () => ({ allowed: true }) as const,
      clear: async () => undefined,
    }]);
    const windows = { client: { limit: 3, windowSeconds: 10 }, shared: { limit: 4, windowSeconds: 10 } };
    const plain = createAdminLoginLimit({ key: "admin-limit-plain", ...windows, stores });
    await plain.attempt("203.0.113.7", wrong);
    await plain.attempt(null, wrong);
    expect(seen).toEqual(["client:3:ip:203.0.113.7", "shared:4:shared"]);
    const hashed = createAdminLoginLimit({ key: "admin-limit-hashed", ...windows, stores, hashBuckets: true });
    await hashed.attempt("203.0.113.7", wrong);
    expect(seen[2]).toMatch(/^client:3:[0-9a-f]{64}$/);
  });

  it("계정이 여럿이면 주소와 아이디의 짝마다 세고, 주소 전체는 성공해도 지우지 않는다", async () => {
    const windows = { client: { limit: 2, windowSeconds: 60 }, network: { limit: 4, windowSeconds: 60 } };
    const limit = createAdminLoginLimit({ key: "admin-limit-pairs", perAccount: true, now: () => 0, ...windows });
    const run = async (name: string, result: "ok" | "invalid", ip = "203.0.113.7") =>
      (await limit.attempt(ip, async () => result, name)).outcome;
    expect([await run("kim", "invalid"), await run("lee", "ok"), await run("kim", "invalid"), await run("lee", "ok")])
      .toEqual(["invalid", "ok", "invalid", "ok"]);
    // 대소문자와 공백을 바꿔도 같은 아이디다. 막힌 시도는 주소 전체에 세지 않는다.
    expect([await run("kim", "ok"), await run(" KIM ", "ok"), await run("lee", "ok")]).toEqual(["limited", "limited", "ok"]);
    expect([await run("a", "invalid"), await run("b", "invalid"), await run("c", "ok")]).toEqual(["invalid", "invalid", "limited"]);
    expect(await run("kim", "ok", "203.0.113.8")).toBe("ok");
  });

  it("계정이 여럿이고 주소를 모르면 함께 세며 성공해도 지우지 않는다", async () => {
    const limit = createAdminLoginLimit({ key: "admin-limit-pairs-shared", perAccount: true, now: () => 0, shared: { limit: 2, windowSeconds: 60 } });
    const outcomes = [];
    for (const result of ["invalid", "ok", "invalid", "ok"] as const) outcomes.push((await limit.attempt(null, async () => result, "kim")).outcome);
    expect(outcomes).toEqual(["invalid", "ok", "invalid", "limited"]);
  });

  it("거절로 두면 검증하지 않고, 잘못된 값으로는 만들 수 없다", async () => {
    const verify = vi.fn(wrong);
    const limit = createAdminLoginLimit({ key: "admin-limit-reject", shared: "reject" });
    expect((await limit.attempt(null, verify)).outcome).toBe("unavailable");
    expect(verify).not.toHaveBeenCalled();
    expect(() => createAdminLoginLimit({ key: "bad", client: { limit: 0, windowSeconds: 1 } })).toThrow();
  });
});
