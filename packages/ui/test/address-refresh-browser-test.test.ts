// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { afterEach, expect, test, vi } from "vitest";
import type { Page } from "@playwright/test";
import { createAddressRefreshDelayHandler, expectAddressRefreshNativeRetry, isAddressRefreshLoopback } from "../src/address-refresh-browser-test";

const requestId = "03147536-8f5c-41ec-a725-be2ca3b024f3";
const launch = { query: "mutation LaunchAddressRefresh", variables: { requestId } };
const result = {
  data: { launchRun: { __typename: "IdempotentLaunchRunSuccess", run: { runId: "same" } } },
};

function fixture() {
  const handler = createAddressRefreshDelayHandler();
  const upstream = vi.fn(async () => Response.json(result));
  vi.stubGlobal("fetch", upstream);
  async function send(url: string, data?: object, destroyed = false) {
    const writeHead = vi.fn();
    const end = vi.fn();
    const input = {
      method: data ? "POST" : "GET", url,
      async *[Symbol.asyncIterator]() {
        yield new TextEncoder().encode(JSON.stringify(data));
      },
    };
    await handler(input, { destroyed, writeHead, end });
    if (destroyed) {
      expect(writeHead).not.toHaveBeenCalled();
      expect(end).not.toHaveBeenCalled();
      return;
    }
    const raw = end.mock.calls[0]![0];
    return { status: writeHead.mock.calls[0]?.[0], raw, get body() { return JSON.parse(raw); } };
  }
  return { send, upstream };
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("첫 예약만 지연하고 연결이 끊겨도 동일 요청의 늦은 실행 ID를 확인한다", async () => {
  vi.useFakeTimers();
  const { send, upstream } = fixture();
  await send("/arm", { requestId });
  await send("/graphql", { query: "query PreviousAddressRefresh", variables: { requestId } });
  await send("/graphql", { ...launch, variables: { requestId: "other" } });
  expect(upstream).toHaveBeenCalledTimes(2);
  const late = send("/graphql", launch, true);
  await vi.advanceTimersByTimeAsync(10_000);
  expect(upstream).toHaveBeenCalledTimes(2);
  expect((await send("/graphql", launch))?.body).toEqual(result);
  expect((await send("/state"))?.body).toMatchObject({ armed: false, pending: true, completed: 0 });
  await vi.advanceTimersByTimeAsync(2_000);
  await late;
  expect(upstream).toHaveBeenCalledTimes(4);
  expect(upstream).toHaveBeenLastCalledWith("http://127.0.0.1:24102/graphql",
    expect.objectContaining({ redirect: "error", body: JSON.stringify(launch) }));
  expect((await send("/state"))?.body).toEqual({ armed: false, pending: false, completed: 1, requestId, runId: "same" });
});

test("이전 시험의 지연 응답과 GraphQL 오류는 새 시험의 예약 근거가 아니다", async () => {
  vi.useFakeTimers();
  const { send, upstream } = fixture();
  expect((await send("/arm", {}))?.status).toBe(400);
  expect((await send("/other", launch))?.status).toBe(404);
  expect(upstream).not.toHaveBeenCalled();
  await send("/arm", { requestId });
  const prior = send("/graphql", launch);
  await vi.advanceTimersByTimeAsync(1);
  await send("/arm", { requestId });
  await vi.advanceTimersByTimeAsync(12_000);
  await prior;
  expect((await send("/state"))?.body).toMatchObject({ armed: true, completed: 0 });
  upstream.mockResolvedValueOnce(Response.json({ errors: [{}], ...result }));
  const failed = send("/graphql", launch);
  await vi.advanceTimersByTimeAsync(12_000);
  await failed;
  expect((await send("/state"))?.body).toMatchObject({ armed: false, pending: false, completed: 0 });
});

test.each([[503, "일시 중단"], [409, JSON.stringify(result)]] as const)(
  "지연 요청의 HTTP %i 상태와 본문을 보존하고 예약 성공으로 세지 않는다",
  async (status, raw) => {
    vi.useFakeTimers();
    const { send, upstream } = fixture();
    await send("/arm", { requestId });
    upstream.mockResolvedValueOnce(new Response(raw, { status }));
    const pending = send("/graphql", launch);
    await vi.advanceTimersByTimeAsync(12_000);
    const response = await pending;
    expect(response?.status).toBe(status);
    expect(response?.raw).toBe(raw);
    expect((await send("/state"))?.body).toEqual({ armed: false, pending: false, completed: 0, requestId, runId: "" });
  },
);

const base = "http://localhost:24305";
const options = { base, previousQuery: "runsOrError(limit: 1)", location: "fixture" };

test("격리 주소와 실제 브라우저 주소가 다르면 로그인과 큐 초기화 전에 차단한다", async () => {
  for (const remote of ["https://localhost.example.org", "http://127.0.0.1@outside.invalid", "file://localhost/"]) {
    expect(isAddressRefreshLoopback(remote)).toBe(false);
  }
  const login = vi.fn();
  const resetQueue = vi.fn();
  await expect(expectAddressRefreshNativeRetry({} as Page, "http://localhost:12305", {
    ...options, login, resetQueue,
  })).rejects.toThrow();
  expect(login).not.toHaveBeenCalled();
  expect(resetQueue).not.toHaveBeenCalled();
});

function retryFixture(firstState = {}, duplicateAt = 0) {
  const endpoint = base + "/api/address-refresh";
  const run = { runId: "one", status: "QUEUED" };
  const response = (status: number, body?: unknown) => ({
    ok: () => status === 200, status: () => status, json: async () => body,
  });
  const context = { route: vi.fn(), routeWebSocket: vi.fn() };
  const login = vi.fn(async () => {
    expect(context.route).toHaveBeenCalledOnce();
    expect(context.routeWebSocket).toHaveBeenCalledOnce();
  });
  let id = "";
  let queries = 0;
  const submissions: string[] = [];
  const post = vi.fn(async (url: string, opts) => {
    expect(opts.maxRedirects).toBe(0);
    if (url === "http://127.0.0.1:24602/arm") {
      id = opts.data.requestId;
      return response(200);
    }
    if (url === "http://127.0.0.1:24102/graphql") {
      expect(opts.data).toEqual({ query: "runsOrError(limit: 2)", variables: { requestId: id, location: "fixture" } });
      const results = ++queries === duplicateAt ? [run, { ...run, runId: "two" }] : [run];
      return response(200, { data: { runsOrError: { results } } });
    }
    // 독립적인 요청 컨텍스트의 기본 주소가 달라도 절대 주소만 사용해야 한다.
    expect(new URL(url, "https://other.invalid").href).toBe(endpoint);
    expect(opts.headers.origin).toBe(base);
    submissions.push(opts.data.requestId);
    if (submissions.length === 1) return response(502);
    return response(202, submissions.length === 2 ? run : { ...run, replayed: true });
  });
  const get = vi.fn(async (url: string) => {
    expect(url).toBe("http://127.0.0.1:24602/state");
    return response(200, submissions.length === 1
      ? { armed: false, pending: true, completed: 0, requestId: id, runId: "", ...firstState }
      : { armed: false, pending: false, completed: 1, requestId: id, runId: run.runId });
  });
  const current = vi.fn(() => base + "/ops");
  const page = { context: () => context, url: current, request: { post, get } } as unknown as Page;
  return { context, login, current, post, submissions, run: () => expectAddressRefreshNativeRetry(page, base, { ...options, login }) };
}

test("다른 요청 기본 주소로 보내지 않고 대문자 재조회 전후로 실제 실행을 확인한다", async () => {
  const f = retryFixture();
  await f.run();
  const id = f.submissions[0]!;
  expect(f.submissions).toEqual([id, id, id.toUpperCase()]);
  expect(f.post.mock.calls.map(([url]) => new URL(url).pathname)).toEqual([
    "/arm", "/api/address-refresh", "/api/address-refresh", "/graphql", "/api/address-refresh", "/graphql",
  ]);
});

test.each([1, 2])("%i번째 원장 조회에서 중복 실행이 발견되면 실패한다", async duplicateAt => {
  const f = retryFixture({}, duplicateAt);
  await expect(f.run()).rejects.toThrow(/two/);
  expect(f.submissions).toHaveLength(duplicateAt + 1);
});

test.each([{ armed: true }, { completed: 1 }, { requestId: "other" }, { pending: false }, { runId: "early" }])(
  "502 뒤 지연 중인 첫 요청의 증거가 다르면 재시도하지 않는다 %j", async state => {
    const f = retryFixture(state);
    await expect(f.run()).rejects.toThrow();
    expect(f.submissions).toHaveLength(1);
  },
);

test("로그인 후 다른 출처로 이동하면 지연 설정과 예약을 시작하지 않는다", async () => {
  const f = retryFixture();
  f.current.mockReturnValue("https://outside.invalid/ops");
  await expect(f.run()).rejects.toThrow(/출처/);
  expect(f.post).not.toHaveBeenCalled();
});

test("외부 요청과 외부 리다이렉트, 다른 포트의 예약은 막고 로컬 조회는 허용한다", async () => {
  const f = retryFixture();
  await f.run();
  const handler = f.context.route.mock.calls[0]![1];
  const abort = vi.fn();
  const fulfill = vi.fn();
  const fetch = vi.fn(async () => ({ headers: () => ({}), status: (): number => 200 }));
  async function route(url: string, method = "GET") {
    await handler({ abort, fetch, fulfill, request: () => ({
      method: () => method, url: () => url, isNavigationRequest: () => false,
    }) });
  }
  await route("https://outside.invalid/login");
  await route("http://localhost:24105/api/address-refresh", "POST");
  await route(base + "/api/address-refresh?other", "POST");
  expect(fetch).not.toHaveBeenCalled();
  fetch.mockResolvedValueOnce({ headers: () => ({ location: "https://outside.invalid/ops" }), status: () => 302 });
  await route(base + "/login");
  expect(abort).toHaveBeenCalledTimes(4);
  expect(fetch).toHaveBeenCalledWith({ maxRedirects: 0 });
  await route("http://127.0.0.1:24102/health");
  expect(fulfill).toHaveBeenCalledOnce();
});
