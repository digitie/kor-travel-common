// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import {
  BffTargetError,
  bffLocation,
  buildBffRequestInit,
  buildBffTarget,
  createBffHandler,
  filterBffResponseHeaders,
  forwardBffRequestHeaders,
} from "../src/admin-bff.js";
import {
  auditContextFromRequest,
  createAuthAuditRecorder,
  createHttpAuthAuditSink,
} from "../src/admin-auth-audit.js";

const BASE = "http://api.example.test:8000/ignored-prefix";

describe("대상 경로", () => {
  it("허용 접두만 내부 origin으로 보낸다", () => {
    expect(buildBffTarget(["v1", "admin", "jobs"], "?page=2", BASE).href).toBe("http://api.example.test:8000/v1/admin/jobs?page=2");
    expect(buildBffTarget(["health"], "", BASE, { allowExact: ["/health"] }).pathname).toBe("/health");
    expect(buildBffTarget(["v1", "a b"], "", BASE).pathname).toBe("/v1/a%20b");
  });

  it.each([
    [["v1", ".."]], [["v1", "%2e%2e"]], [["v1", "a%2Fb"]], [["v1", "a\\b"]], [["v1", "%E0%A4%A"]],
    [["v2", "x"]], [["v1"]], [["v1", ""]], [["v1", "a%00"]],
  ])("%j 는 거절", (segments) => {
    expect(() => buildBffTarget(segments, "", BASE)).toThrow(BffTargetError);
  });

  it("Map 요청 UUID와 Geo 작업 키는 한 번만 인코딩한다", () => {
    const id = "12345678-1234-4234-8234-123456789abc";
    expect(buildBffTarget(["v1", "admin", "feature-requests", id, "approve"], "", BASE).pathname)
      .toBe(`/v1/admin/feature-requests/${id}/approve`);
    for (const key of ["kor_travel_geo:backup_job", "kor_travel_geo%3Abackup_job"]) {
      expect(buildBffTarget(["v1", "ops", "dagster", "jobs", key], "", BASE).pathname)
        .toBe("/v1/ops/dagster/jobs/kor_travel_geo%3Abackup_job");
    }
  });

  it("한글·공백·퍼센트 기호와 질의 문자열은 보존한다", () => {
    const target = buildBffTarget(["v1", "서울%20역", "100%25"], "?q=%252F", BASE);
    expect(target.pathname).toBe("/v1/%EC%84%9C%EC%9A%B8%20%EC%97%AD/100%25");
    expect(target.search).toBe("?q=%252F");
  });

  it.each(["\uD800", "\uDC00", "%252e%252E", "a%252Fb", "%255c", "%2500"])(
    "인코딩할 수 없거나 이중 인코딩된 경로 %j는 인가 전에 거절한다",
    async (segment) => {
      const authorize = vi.fn(() => ({}));
      const fetchMock = vi.fn(async () => new Response());
      const proxy = createBffHandler({ internalBase: BASE, authorize, fetch: fetchMock, targetRejectedStatus: 403 });
      const response = await proxy(new Request("http://ui/api/proxy/v1/jobs"), ["v1", "jobs", segment]);
      expect(response.status).toBe(403);
      expect(await response.json()).toMatchObject({ code: "ADMIN_PROXY_TARGET_REJECTED" });
      expect(authorize).not.toHaveBeenCalled();
      expect(fetchMock).not.toHaveBeenCalled();
    },
  );

  it("기준 주소가 잘못되면 502", () => {
    for (const base of ["not a url", "ftp://api", "http://user" + ":pw@api"]) {
      try {
        buildBffTarget(["v1", "x"], "", base);
        expect.unreachable();
      } catch (error) {
        expect(error).toMatchObject({ status: 502, code: "ADMIN_PROXY_INTERNAL_BASE_INVALID" });
      }
    }
  });
});

describe("헤더", () => {
  it("요청은 허용 목록만, 행위자 헤더는 서버 값으로 덮어쓴다", () => {
    const source = new Headers({
      accept: "application/json",
      cookie: "kt=secret",
      authorization: "Basic x",
      "x-forwarded-for": "1.2.3.4",
      "x-request-id": "browser",
      "x-app-actor": "attacker",
    });
    const headers = forwardBffRequestHeaders(source, { set: { "x-app-actor": "admin", "x-app-proxy-secret": null } });
    expect([...headers.keys()].sort()).toEqual(["accept", "x-app-actor"]);
    expect(headers.get("x-app-actor")).toBe("admin");
  });

  it("응답은 허용 목록만", () => {
    const upstream = new Headers({ "content-type": "application/json", "set-cookie": "a=b", "content-encoding": "gzip", etag: '"1"' });
    expect([...filterBffResponseHeaders(upstream).keys()].sort()).toEqual(["content-type", "etag"]);
  });

  it("GET에는 본문을 붙이지 않고, 본문은 duplex half로 흘린다", () => {
    const body = new ReadableStream<Uint8Array>();
    expect(buildBffRequestInit("GET", new Headers(), body).body).toBeUndefined();
    expect(buildBffRequestInit("POST", new Headers(), body)).toMatchObject({ body, duplex: "half", redirect: "manual", cache: "no-store" });
  });
});

describe("BFF handler", () => {
  function handler(fetchImpl: typeof fetch, extra: Partial<Parameters<typeof createBffHandler>[0]> = {}) {
    return createBffHandler({
      internalBase: BASE,
      authorize: async () => ({ headers: { "x-app-actor": "admin" } }),
      fetch: fetchImpl,
      ...extra,
    });
  }

  it("세션 확인 뒤 내부 API로 전달하고 요청 ID를 새로 붙인다", async () => {
    let seen: { url: string; init: RequestInit } | null = null;
    const fetchMock = vi.fn(async (url: URL | RequestInfo, init?: RequestInit) => {
      seen = { url: String(url), init: init! };
      return new Response('{"ok":true}', { status: 201, headers: { "content-type": "application/json", "set-cookie": "x=y" } });
    }) as unknown as typeof fetch;
    const request = new Request("http://ui/api/v1/admin/jobs?x=1", {
      method: "POST",
      body: "{}",
      headers: { "content-type": "application/json", cookie: "kt=1", "x-request-id": "browser" },
    });
    const response = await handler(fetchMock)(request, ["v1", "admin", "jobs"]);
    expect(response.status).toBe(201);
    expect(response.headers.get("set-cookie")).toBeNull();
    expect(await response.json()).toEqual({ ok: true });
    expect(seen!.url).toBe("http://api.example.test:8000/v1/admin/jobs?x=1");
    const sent = new Headers(seen!.init.headers);
    expect(sent.get("cookie")).toBeNull();
    expect(sent.get("x-app-actor")).toBe("admin");
    expect(sent.get("x-request-id")).toMatch(/^[0-9a-f-]{36}$/);
  });

  it("인가가 Response를 돌려주면 그대로, 예외면 503", async () => {
    const fetchMock = vi.fn() as unknown as typeof fetch;
    const denied = handler(fetchMock, { authorize: () => new Response(null, { status: 401 }) });
    expect((await denied(new Request("http://ui/"), ["v1", "x"])).status).toBe(401);
    const broken = handler(fetchMock, { authorize: () => { throw new Error("store"); } });
    const response = await broken(new Request("http://ui/"), ["v1", "x"]);
    expect(response.status).toBe(503);
    expect(response.headers.get("content-type")).toBe("application/problem+json");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("거절 경로는 인가 전에 400", async () => {
    const authorize = vi.fn(async () => ({}));
    const response = await handler(vi.fn() as unknown as typeof fetch, { authorize })(new Request("http://ui/"), ["v1", ".."]);
    expect(response.status).toBe(400);
    expect(authorize).not.toHaveBeenCalled();
  });

  it("내부 리디렉션은 노출하지 않고 502", async () => {
    const fetchMock = vi.fn(async () => new Response(null, { status: 302, headers: { location: "http://api.example.test/secret" } })) as unknown as typeof fetch;
    const response = await handler(fetchMock)(new Request("http://ui/"), ["v1", "x"]);
    expect(response.status).toBe(502);
    expect(response.headers.get("location")).toBeNull();
  });

  it("304는 본문 없이 ETag와 함께 그대로 전달한다", async () => {
    const fetchMock = vi.fn(async () => new Response(null, { status: 304, headers: { etag: '"v1"', "cache-control": "private" } })) as unknown as typeof fetch;
    const response = await handler(fetchMock)(new Request("http://ui/", { headers: { "if-none-match": '"v1"' } }), ["v1", "x"]);
    expect(response.status).toBe(304);
    expect(response.headers.get("etag")).toBe('"v1"');
  });

  it("Location은 내부 origin이면 상대 경로로 바꾸고, 리디렉션은 허용할 때만 전달한다", async () => {
    const reply = (status: number, location: string) =>
      vi.fn(async () => new Response(status === 201 ? "{}" : null, { status, headers: { location } })) as unknown as typeof fetch;
    const mounted = { publicPathPrefix: "/api/proxy/" };
    const created = await handler(reply(201, "http://api.example.test:8000/v1/jobs/7?x=1"), mounted)(new Request("http://ui/", { method: "POST" }), ["v1", "jobs"]);
    expect(created.status).toBe(201);
    expect(created.headers.get("location")).toBe("/api/proxy/v1/jobs/7?x=1");
    const unmounted = await handler(reply(201, "/v1/jobs/7"))(new Request("http://ui/", { method: "POST" }), ["v1", "jobs"]);
    expect(unmounted.headers.get("location")).toBeNull();
    const outside = await handler(reply(201, "/admin/x"), mounted)(new Request("http://ui/", { method: "POST" }), ["v1", "jobs"]);
    expect(outside.headers.get("location")).toBeNull();
    const internal = "http://api.example.test:8000";
    expect(bffLocation("http://api.example.test:8000//evil.example/x", internal)).toBeNull();
    expect(bffLocation(String.raw`/\evil.example`, internal)).toBeNull();
    expect(bffLocation("//evil.example/x", internal)).toBeNull();
    expect(bffLocation("/v1/a?b=1", internal)).toBe("/v1/a?b=1");
    const leaky = await handler(reply(201, "https://elsewhere.example/x"), { responseHeaders: ["content-type", "location"], publicPathPrefix: "" })(new Request("http://ui/", { method: "POST" }), ["v1", "jobs"]);
    expect(leaky.headers.get("location")).toBeNull();
    const foreign = await handler(reply(201, "https://elsewhere.example/x"))(new Request("http://ui/", { method: "POST" }), ["v1", "jobs"]);
    expect(foreign.headers.get("location")).toBeNull();
    const redirect = await handler(reply(307, "/v1/jobs/"), { allowRedirects: true, publicPathPrefix: "" })(new Request("http://ui/"), ["v1", "jobs"]);
    expect(redirect.status).toBe(307);
    expect(redirect.headers.get("location")).toBe("/v1/jobs/");
    const offsite = await handler(reply(302, "https://elsewhere.example/"), { allowRedirects: true, publicPathPrefix: "" })(new Request("http://ui/"), ["v1", "jobs"]);
    expect(offsite.status).toBe(502);
  });

  it("브라우저 취소는 499, 시간 초과는 504, 연결 실패는 502", async () => {
    const hang = vi.fn((_url: URL | RequestInfo, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
      }),
    ) as unknown as typeof fetch;
    const controller = new AbortController();
    const pending = handler(hang)(new Request("http://ui/", { signal: controller.signal }), ["v1", "x"]);
    controller.abort();
    expect((await pending).status).toBe(499);
    const inflight = new AbortController();
    const started = handler(hang)(new Request("http://ui/", { signal: inflight.signal }), ["v1", "x"]);
    await vi.waitFor(() => expect(hang).toHaveBeenCalled());
    inflight.abort();
    expect((await started).status).toBe(499);
    expect((await handler(hang, { timeoutMs: 10 })(new Request("http://ui/"), ["v1", "x"])).status).toBe(504);
    const refused = vi.fn(async () => { throw new TypeError("fetch failed"); }) as unknown as typeof fetch;
    expect((await handler(refused)(new Request("http://ui/"), ["v1", "x"])).status).toBe(502);
  });
});

describe("감사 기록", () => {
  it("멈춘 전송도 상한 뒤 반환하고 실패 원인만 알린다", async () => {
    const onFailure = vi.fn();
    const record = createAuthAuditRecorder({ send: () => new Promise(() => undefined), timeoutMs: 10, onFailure });
    await record({ eventType: "login", outcome: "failed", attemptedUsername: "admin" });
    expect(onFailure).toHaveBeenCalledWith({ eventType: "login", outcome: "failed" }, "timeout");
    expect(JSON.stringify(onFailure.mock.calls)).not.toContain("admin");
  });

  it("전송 예외는 삼키고 이름만 알린다", async () => {
    const onFailure = vi.fn();
    const record = createAuthAuditRecorder({ send: async () => { throw new TypeError("secret host"); }, onFailure });
    await expect(record({ eventType: "logout", outcome: "succeeded" })).resolves.toBeUndefined();
    expect(onFailure).toHaveBeenCalledWith({ eventType: "logout", outcome: "succeeded" }, "TypeError");
  });

  it("HTTP 수집기는 snake_case 본문과 멱등 키를 보내고 비 2xx는 상태만 알린다", async () => {
    let body: unknown = null;
    let sent: Headers | null = null;
    const fetchMock = vi.fn(async (_url: URL | RequestInfo, init?: RequestInit) => {
      body = JSON.parse(String(init?.body));
      sent = new Headers(init?.headers);
      return new Response("", { status: 503 });
    }) as unknown as typeof fetch;
    const onFailure = vi.fn();
    const record = createAuthAuditRecorder({
      send: createHttpAuthAuditSink({ url: "http://api.example.test/v1/admin/auth-events", headers: { "x-app-actor": "ui-auth" }, fetch: fetchMock }),
      onFailure,
    });
    await record({ eventType: "login", outcome: "denied", attemptedUsername: " admin ", reason: "rate_limited", clientIp: "203.0.113.9" });
    expect(body).toEqual({
      attempted_username: "admin", client_ip: "203.0.113.9", event_type: "login", next_path: null,
      outcome: "denied", reason: "rate_limited", request_id: null, user_agent: null,
    });
    expect(sent!.get("idempotency-key")).toMatch(/^[0-9a-f-]{36}$/);
    expect(sent!.get("x-app-actor")).toBe("ui-auth");
    expect(onFailure).toHaveBeenCalledWith({ eventType: "login", outcome: "denied" }, "HTTP 503");
  });

  it("요청 문맥은 신뢰 프록시가 있을 때만 IP를 채운다", () => {
    const request = new Request("http://ui/", { headers: { "x-forwarded-for": "203.0.113.9", "user-agent": "UA", "x-request-id": "r1" } });
    expect(auditContextFromRequest(request, { trustedProxyHops: 0 })).toEqual({ clientIp: null, requestId: null, userAgent: "UA" });
    expect(auditContextFromRequest(request, { trustedProxyHops: 0, trustRequestId: true }).requestId).toBe("r1");
    expect(auditContextFromRequest(request, { trustedProxyHops: 1 }).clientIp).toBe("203.0.113.9");
  });
});
