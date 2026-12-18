// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// BFF 2차 후속: 경로별 시간 상한·dispatch 설정, upstream 관측, 대상 거절 상태.
import { describe, expect, it, vi } from "vitest";
import { createBffHandler, type BffUpstreamEvent } from "../src/admin-bff.js";
import { createHttpAuthAuditSink } from "../src/admin-auth-audit.js";

const BASE = "http://api.example.test:8000";

function handler(fetchImpl: typeof fetch, extra: Partial<Parameters<typeof createBffHandler>[0]> = {}) {
  return createBffHandler({ internalBase: BASE, authorize: async () => ({}), fetch: fetchImpl, ...extra });
}

describe("BFF 후속 옵션", () => {
  it("대상 거절 상태를 403·404로 바꿀 수 있고 기본은 400이다", async () => {
    const fetchMock = vi.fn() as unknown as typeof fetch;
    const request = new Request("http://ui/api/proxy/admin");
    expect((await handler(fetchMock)(request, ["admin"])).status).toBe(400);
    expect((await handler(fetchMock, { targetRejectedStatus: 403 })(request, ["admin"])).status).toBe(403);
    const hidden = await handler(fetchMock, { targetRejectedStatus: 404 })(request, [".."]);
    expect(hidden.status).toBe(404);
    expect((await hidden.json()).code).toBe("ADMIN_PROXY_TARGET_REJECTED");
    // 내부 주소 설정 오류는 거절 상태를 따르지 않는다.
    const broken = createBffHandler({ internalBase: "nope", authorize: () => ({}), fetch: fetchMock, targetRejectedStatus: 403 });
    expect((await broken(request, ["v1", "x"])).status).toBe(502);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("경로별 시간 상한과 dispatch 설정을 고르고, 예약 설정은 바꾸지 못한다", async () => {
    vi.useFakeTimers();
    try {
      const dispatcher = { name: "long" };
      let seen: RequestInit & { dispatcher?: unknown } = {};
      const fetchMock = vi.fn((_url: URL | RequestInfo, init?: RequestInit) => {
        seen = init as typeof seen;
        return new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
        });
      }) as unknown as typeof fetch;
      const routes: string[] = [];
      const proxy = handler(fetchMock, {
        timeoutMs: (route) => { routes.push(`${route.method} ${route.pathname}`); return route.pathname.startsWith("/v1/archive/") ? 600_000 : 1_000; },
        dispatchInit: (route) => route.pathname.startsWith("/v1/archive/")
          ? { dispatcher, redirect: "follow", headers: { cookie: "x" }, method: "DELETE" } : undefined,
      });
      const short = proxy(new Request("http://ui/api/proxy/v1/jobs?token=s"), ["v1", "jobs"]);
      await vi.advanceTimersByTimeAsync(1_001);
      expect((await short).status).toBe(504);
      expect(seen.dispatcher).toBeUndefined();

      const long = proxy(new Request("http://ui/api/proxy/v1/archive/run", { method: "POST", body: "{}" }), ["v1", "archive", "run"]);
      await vi.advanceTimersByTimeAsync(5_000);
      expect(seen.dispatcher).toBe(dispatcher);
      expect(seen.redirect).toBe("manual");
      expect(seen.method).toBe("POST");
      expect(new Headers(seen.headers).get("cookie")).toBeNull();
      await vi.advanceTimersByTimeAsync(600_000);
      expect((await long).status).toBe(504);
      expect(routes).toEqual(["GET /v1/jobs", "POST /v1/archive/run"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("upstream 관측은 실제로 보낸 요청만, 질의 없이 한 번 부르고 hook 예외는 삼킨다", async () => {
    const events: BffUpstreamEvent[] = [];
    const ok = vi.fn(async () => new Response("{}", { status: 503 })) as unknown as typeof fetch;
    const proxy = handler(ok, { onUpstream: (event) => { events.push(event); throw new Error("지표 실패"); } });
    const response = await proxy(new Request("http://ui/api/proxy/v1/jobs?secret=s3"), ["v1", "jobs"]);
    expect(response.status).toBe(503);
    expect(events).toHaveLength(1);
    expect(events[0]).toMatchObject({ method: "GET", pathname: "/v1/jobs", status: 503, outcome: "response" });
    expect(JSON.stringify(events[0])).not.toContain("s3");
    expect(events[0]!.durationMs).toBeGreaterThanOrEqual(0);

    const down = vi.fn(async () => { throw new TypeError("connect"); }) as unknown as typeof fetch;
    const failed: BffUpstreamEvent[] = [];
    const proxy2 = handler(down, { onUpstream: (event) => failed.push(event) });
    expect((await proxy2(new Request("http://ui/x"), ["v1", "jobs"])).status).toBe(502);
    expect(failed).toEqual([expect.objectContaining({ status: null, outcome: "unavailable" })]);

    // 거절·인가 실패로 보내지 않은 요청은 관측하지 않는다.
    const none: BffUpstreamEvent[] = [];
    const proxy3 = handler(down, { onUpstream: (event) => none.push(event), authorize: () => new Response(null, { status: 401 }) });
    await proxy3(new Request("http://ui/x"), ["v1", "jobs"]);
    await proxy3(new Request("http://ui/x"), ["admin"]);
    expect(none).toEqual([]);
  });

  it("브라우저 취소는 aborted로 관측한다", async () => {
    const controller = new AbortController();
    const events: BffUpstreamEvent[] = [];
    const fetchMock = vi.fn((_url: URL | RequestInfo, init?: RequestInit) => new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
      controller.abort();
    })) as unknown as typeof fetch;
    const response = await handler(fetchMock, { onUpstream: (event) => events.push(event) })(
      new Request("http://ui/x", { signal: controller.signal }), ["v1", "jobs"]);
    expect(response.status).toBe(499);
    expect(events).toEqual([expect.objectContaining({ outcome: "aborted", status: null })]);
  });

  it("dispatcher가 따라간 리디렉션·다른 origin 응답은 502, 허용 목록 밖 설정은 버린다", async () => {
    const followed = vi.fn(async () => {
      const response = new Response("secret body", { status: 200 });
      Object.defineProperty(response, "redirected", { value: true });
      return response;
    }) as unknown as typeof fetch;
    const first = await handler(followed)(new Request("http://ui/x"), ["v1", "jobs"]);
    expect(first.status).toBe(502);
    expect(await first.text()).not.toContain("secret body");
    const elsewhere = vi.fn(async () => {
      const response = new Response("{}", { status: 200 });
      Object.defineProperty(response, "url", { value: "http://evil.example/v1/jobs" });
      return response;
    }) as unknown as typeof fetch;
    expect((await handler(elsewhere)(new Request("http://ui/x"), ["v1", "jobs"])).status).toBe(502);
    let seen: Record<string, unknown> = {};
    const capture = vi.fn(async (_url: URL | RequestInfo, init?: RequestInit) => { seen = init as Record<string, unknown>; return new Response("{}"); }) as unknown as typeof fetch;
    await handler(capture, { dispatchInit: () => JSON.parse('{"keepalive":true,"integrity":"sha256-x","credentials":"include","__proto__":{"dispatcher":1}}') })(
      new Request("http://ui/x"), ["v1", "jobs"]);
    expect(seen.keepalive).toBe(true);
    expect(seen.integrity).toBeUndefined();
    expect(seen.credentials).toBeUndefined();
    expect(seen.dispatcher).toBeUndefined();
  });

  it("잘못된 고정 timeoutMs는 만들 때 거절하고, 비동기 관측 거부는 삼킨다", async () => {
    const fetchMock = vi.fn(async () => new Response("{}")) as unknown as typeof fetch;
    expect(() => handler(fetchMock, { timeoutMs: 0 })).toThrow(/timeoutMs/);
    expect(() => handler(fetchMock, { timeoutMs: Number.NaN })).toThrow(/timeoutMs/);
    expect(() => handler(fetchMock, { timeoutMs: 2 ** 31 })).toThrow(/timeoutMs/);
    const unhandled = vi.fn();
    process.on("unhandledRejection", unhandled);
    try {
      const response = await handler(fetchMock, { onUpstream: async () => { throw new Error("지표"); } })(new Request("http://ui/x"), ["v1", "jobs"]);
      expect(response.status).toBe(200);
      await new Promise((resolve) => setTimeout(resolve, 0));
      expect(unhandled).not.toHaveBeenCalled();
    } finally {
      process.off("unhandledRejection", unhandled);
    }
  });

  it("경로별 설정 함수가 던지면 취소 연결 없이 그대로 던진다", async () => {
    const fetchMock = vi.fn() as unknown as typeof fetch;
    const proxy = handler(fetchMock, { dispatchInit: () => { throw new Error("설정 오류"); } });
    await expect(proxy(new Request("http://ui/x"), ["v1", "jobs"])).rejects.toThrow("설정 오류");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("BFF 리디렉션 거절 관측", () => {
  const route = ["v1", "jobs"];

  it("거절한 3xx는 정상 응답이 아니라 502·rejected redirect로 한 번 관측한다", async () => {
    const events: BffUpstreamEvent[] = [];
    const fetchMock = vi.fn(async () =>
      new Response(null, { status: 302, headers: { location: "http://evil.example/x" } }),
    ) as unknown as typeof fetch;
    const response = await handler(fetchMock, { onUpstream: (event) => { events.push(event); } })(
      new Request("http://ui/x"), route);
    expect(response.status).toBe(502);
    expect((await response.json()).code).toBe("ADMIN_PROXY_UPSTREAM_REDIRECT");
    expect(events).toHaveLength(1);
    expect(events[0]).toEqual(expect.objectContaining({
      outcome: "response", status: 502, rejected: "redirect", upstreamStatus: 302,
    }));
  });

  it("따라간 리디렉션·다른 origin 응답 거절도 rejected로 관측한다", async () => {
    const events: BffUpstreamEvent[] = [];
    const followed = vi.fn(async () => {
      const response = new Response("secret body", { status: 200 });
      Object.defineProperty(response, "redirected", { value: true });
      return response;
    }) as unknown as typeof fetch;
    const elsewhere = vi.fn(async () => {
      const response = new Response("{}", { status: 201 });
      Object.defineProperty(response, "url", { value: "http://evil.example/v1/jobs" });
      return response;
    }) as unknown as typeof fetch;
    const onUpstream = (event: BffUpstreamEvent) => { events.push(event); };
    expect((await handler(followed, { onUpstream })(new Request("http://ui/x"), route)).status).toBe(502);
    expect((await handler(elsewhere, { onUpstream })(new Request("http://ui/x"), route)).status).toBe(502);
    expect(events.map((e) => [e.status, e.rejected, e.upstreamStatus])).toEqual([
      [502, "redirect", 200],
      [502, "redirect", 201],
    ]);
  });

  it("허용한 리디렉션·304·정상 응답은 rejected 없이 upstream 상태 그대로다", async () => {
    const events: BffUpstreamEvent[] = [];
    const onUpstream = (event: BffUpstreamEvent) => { events.push(event); };
    const redirect = vi.fn(async () =>
      new Response(null, { status: 303, headers: { location: `${BASE}/v1/jobs/1` } }),
    ) as unknown as typeof fetch;
    const allowed = await handler(redirect, { onUpstream, allowRedirects: true, publicPathPrefix: "/api/proxy" })(
      new Request("http://ui/x"), route);
    expect(allowed.status).toBe(303);
    expect(allowed.headers.get("location")).toBe("/api/proxy/v1/jobs/1");
    const notModified = vi.fn(async () => new Response(null, { status: 304 })) as unknown as typeof fetch;
    expect((await handler(notModified, { onUpstream })(new Request("http://ui/x"), route)).status).toBe(304);
    const ok = vi.fn(async () => new Response("{}", { status: 200 })) as unknown as typeof fetch;
    expect((await handler(ok, { onUpstream })(new Request("http://ui/x"), route)).status).toBe(200);
    expect(events.map((e) => e.status)).toEqual([303, 304, 200]);
    for (const event of events) {
      expect(event).not.toHaveProperty("rejected");
      expect(event).not.toHaveProperty("upstreamStatus");
    }
  });
});

describe("감사 sink 요청 ID 자리", () => {
  const event = { eventType: "login", outcome: "success", requestId: "req-1" } as const;
  async function sent(requestIdIn?: "body" | "header" | "omit") {
    let init: RequestInit = {};
    const fetchMock = vi.fn(async (_url: URL | RequestInfo, given?: RequestInit) => { init = given!; return new Response(null, { status: 204 }); }) as unknown as typeof fetch;
    await createHttpAuthAuditSink({ url: "http://api.example.test/v1/admin/auth-events", fetch: fetchMock, requestIdIn })(event as never, new AbortController().signal);
    return { body: JSON.parse(String(init.body)) as Record<string, unknown>, headers: new Headers(init.headers) };
  }

  it("기본은 본문 request_id, header·omit이면 본문 키가 없다", async () => {
    expect((await sent()).body.request_id).toBe("req-1");
    const header = await sent("header");
    expect("request_id" in header.body).toBe(false);
    expect(header.headers.get("x-request-id")).toBe("req-1");
    const omit = await sent("omit");
    expect("request_id" in omit.body).toBe(false);
    expect(omit.headers.get("x-request-id")).toBeNull();
  });

  it("헤더에 넣을 수 없는 요청 ID는 빼고 감사 기록은 보낸다", async () => {
    let init: RequestInit = {};
    const fetchMock = vi.fn(async (_url: URL | RequestInfo, given?: RequestInit) => { init = given!; return new Response(null, { status: 204 }); }) as unknown as typeof fetch;
    await createHttpAuthAuditSink({ url: "http://api.example.test/a", fetch: fetchMock, requestIdIn: "header" })(
      { eventType: "login", outcome: "success", requestId: `a${String.fromCharCode(13, 10)}x: y` } as never, new AbortController().signal);
    expect(fetchMock).toHaveBeenCalledOnce();
    expect(new Headers(init.headers).get("x-request-id")).toBeNull();
    expect(new Headers(init.headers).get("x")).toBeNull();
  });
});
