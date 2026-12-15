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
  expect((await send("/state"))?.body).toMatchObject({ armed: false, completed: 0 });
  await vi.advanceTimersByTimeAsync(2_000);
  await late;
  expect(upstream).toHaveBeenCalledTimes(4);
  expect(upstream).toHaveBeenLastCalledWith("http://127.0.0.1:24102/graphql",
    expect.objectContaining({ redirect: "error", body: JSON.stringify(launch) }));
  expect((await send("/state"))?.body).toEqual({ armed: false, completed: 1, requestId, runId: "same" });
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
  expect((await send("/state"))?.body).toMatchObject({ armed: false, completed: 0 });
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
    expect((await send("/state"))?.body).toEqual({ armed: false, completed: 0, requestId, runId: "" });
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

test("지연 예약과 재시도가 일치해도 같은 요청의 두 번째 실행을 허용하지 않는다", async () => {
  const run = { runId: "one", status: "QUEUED" };
  const response = (status: number, body?: unknown) => ({ ok: () => status === 200, status: () => status, json: async () => body });
  const post = vi.fn()
    .mockResolvedValueOnce(response(200))
    .mockResolvedValueOnce(response(502))
    .mockResolvedValueOnce(response(202, run))
    .mockResolvedValueOnce(response(200, { data: { runsOrError: { results: [run, { ...run, runId: "two" }] } } }));
  const get = async () => response(200, {
    armed: false, completed: 1, requestId: post.mock.calls[0]![1].data.requestId, runId: run.runId,
  });
  const page = { request: { post, get } } as unknown as Page;
  await expect(expectAddressRefreshNativeRetry(page, base, { ...options, login: vi.fn() })).rejects.toThrow(/two/);
  const id = post.mock.calls[0]![1].data.requestId;
  expect(post.mock.calls.slice(1, 3).map(call => call[1].data.requestId)).toEqual([id, id]);
  expect(post.mock.calls[3]![1].data).toEqual({
    query: "runsOrError(limit: 2)", variables: { requestId: id, location: options.location },
  });
});
