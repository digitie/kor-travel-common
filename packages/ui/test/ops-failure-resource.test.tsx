// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-transport@e366a4b736af2773410500407e137e283806fee9 packages/kor-travel-transport-admin/frontend/components/ops-failure-resource.test.tsx (GPL-3.0-or-later)
// Derived-From: 실패 목록과 상세의 실시간 구독 시험
// Modified: 2026-12-30 — 훅에서 지연 응답·거절을 검증하고 연속 초기화와 종료 시험을 추가한다.
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { OpsEnvelope } from "../src/ops-contract";
import { useOpsFailureResource, type OpsFailureResourceOptions } from "../src/ops-failure-resource";
import type { UseOpsLiveOptions } from "../src/ops-live";

let live: UseOpsLiveOptions;
vi.mock("../src/ops-live.js", async importOriginal => ({
  ...await importOriginal<typeof import("../src/ops-live.js")>(),
  useOpsLive(options: UseOpsLiveOptions) {
    live = options;
    return { state: options.transport === "polling" ? "polling" : "live" };
  },
}));

type Options = OpsFailureResourceOptions<number>;
type Request = { path: string; signal: AbortSignal; fail: () => void; finish: (count: number, cursor?: string | null) => void };
const requests: Request[] = [];
const read: Options["read"] = (path, signal) => new Promise<OpsEnvelope<number>>((resolve, reject) => {
  requests.push({
    path, signal, fail: () => reject(new Error("조회 실패")),
    finish: (data, cursor = String(data)) => resolve({
      data, meta: { request_id: "req", duration_ms: 1, live_cursor: cursor, ledger_id: "ledger" },
    }),
  });
});
function mount(extra: Partial<Options> = {}) {
  const initialProps: Options = {
    path: "failures", liveEnabled: true, url: "wss://example.test/live",
    read, getTicket: vi.fn(), poll: vi.fn(), onDenied: vi.fn(), ...extra,
  };
  return renderHook((props: Partial<Options>) => useOpsFailureResource({ ...initialProps, ...props }), { initialProps: {} });
}
function event(key = "A:B", topic = "failure.signature") {
  live.onEvent("failures", { topic, key, kind: "signature.recurred", seq: "42", data: {}, sub_ids: [], ts: "" });
}
function reset(reason = "cursor_expired") {
  const resume = vi.fn();
  act(() => live.onReset("failures", reason, resume));
  return resume;
}
const tick = (ms = 150) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
const finish = (count: number) => act(async () => requests.at(-1)!.finish(count));

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { requests.length = 0; vi.useRealTimers(); });

it("목록은 모든 서명의 이벤트를 150ms 동안 모아 한 번만 읽는다", async () => {
  const { result } = mount();
  await finish(7);
  expect(live.subs).toEqual([{ name: "failures", topic: "failure.signature", since: "7", ledgerId: "ledger" }]);
  event("A"); event("B"); event();
  await tick(149);
  expect(requests).toHaveLength(1);
  await tick(1);
  expect(requests).toHaveLength(2);
  expect(result.current.data).toBe(7);
  await finish(9);
  await tick(16_000);
  expect(requests).toHaveLength(2);
  expect(result.current.data).toBe(9);
});

it.each(["성공", "오류"])("필터를 바꿨다가 돌아와도 앞의 값과 뒤늦은 %s 응답을 쓰지 않는다", async outcome => {
  const { result, rerender } = mount();
  await finish(7);
  event();
  await tick();
  rerender({ path: "failures?state=open" });
  expect(requests[1]!.signal.aborted).toBe(true);
  expect(result.current.data).toBeNull();
  rerender({ path: "failures" });
  expect(result.current.loading).toBe(true);
  expect(live.enabled).toBe(false);
  await finish(9);
  await act(async () => {
    if (outcome === "성공") requests[1]!.finish(3);
    else requests[1]!.fail();
    requests[2]!.finish(4);
  });
  expect(result.current.data).toBe(9);
  expect(live.subs[0]?.since).toBe("9");
});

it.each(["성공", "오류"])("상세는 다른 서명과 토픽을 무시하고 연속 초기화 이전의 %s 응답을 버린다", async outcome => {
  const { result } = mount({ path: "failures/A%3AB", signature: "A:B" });
  await finish(7);
  event("other"); event("A:B", "dagster.run");
  await tick();
  expect(requests).toHaveLength(1);
  event();
  await tick();
  expect(requests[1]!.path).toBe("failures/A%3AB");
  const first = reset();
  await finish(3);
  await tick();
  const latest = reset();
  if (outcome === "오류") await act(async () => requests[2]!.fail());
  else await finish(4);
  expect(result.current.data).toBe(7);
  expect(live.subs[0]?.since).toBe("7");
  expect(latest).not.toHaveBeenCalled();
  await tick();
  await finish(10);
  expect(result.current.data).toBe(10);
  expect(first).not.toHaveBeenCalled();
  expect(latest.mock.calls).toEqual([["10", "ledger"]]);
});

it.each([true, false])("실시간 연결 없이 15초마다 읽되 진행 중인 조회와 겹치지 않는다 (토픽 %s)", async liveEnabled => {
  const { result, unmount } = mount({ liveEnabled, url: null });
  await finish(4);
  expect(live.enabled).toBe(liveEnabled);
  expect(live.transport).toBe("polling");
  expect(result.current.connection?.state).toBe(liveEnabled ? "polling" : undefined);
  await tick(14_999);
  expect(requests).toHaveLength(1);
  await tick(151);
  expect(requests).toHaveLength(2);
  await tick(16_000);
  expect(requests).toHaveLength(2);
  unmount();
  expect(requests[1]!.signal.aborted).toBe(true);
  await tick(32_000);
  expect(requests).toHaveLength(2);
});

it("구독 거절 뒤에는 주기적으로 읽고 권한 확인과 새 응답을 모두 받아야 다시 구독한다", async () => {
  const verify = vi.fn(async () => "confirmed");
  const { result } = mount({ verify });
  await finish(4);
  const resume = reset("error:SUB_REJECTED");
  expect(live.enabled).toBe(false);
  await tick(16_000);
  await finish(8);
  expect(result.current.data).toBe(8);
  expect(resume).not.toHaveBeenCalled();
  expect(live.enabled).toBe(false);
  await act(async () => { await Promise.all([result.current.connection!.reconnect!(), result.current.connection!.reconnect!()]); });
  expect(verify).toHaveBeenCalledOnce();
  expect(live.enabled).toBe(false);
  expect(result.current.loading).toBe(true);
  await finish(11);
  expect(live.enabled).toBe(true);
  expect(live.subs[0]).toMatchObject({ since: "11", ledgerId: "ledger" });
  expect(result.current.connection?.rejected).toBeNull();
});

it("재개할 조회가 이미 시작된 뒤 구독이 거절되면 그 위치를 다시 쓰지 않는다", async () => {
  const { result } = mount();
  await finish(4);
  const pending = reset();
  await tick();
  const rejected = reset("error:SUB_REJECTED");
  await finish(7);
  expect(result.current.data).toBe(4);
  expect(live.enabled).toBe(false);
  await tick(16_000);
  await finish(8);
  expect(result.current.data).toBe(8);
  expect(pending).not.toHaveBeenCalled();
  expect(rejected).not.toHaveBeenCalled();
});

it.each([false, true])("재인증에 실패하면 재구독하지 않는다 (예외 %s)", async throws => {
  const onDenied = vi.fn();
  const verify = async () => {
    if (throws) throw new Error("권한 확인 실패");
    return null;
  };
  const { result } = mount({ verify, onDenied });
  await finish(4);
  reset("error:SUB_REJECTED");
  await act(async () => { await result.current.connection!.reconnect!(); });
  expect(onDenied).toHaveBeenCalledTimes(throws ? 1 : 0);
  expect(result.current.connection).toMatchObject({ rejected: "error:SUB_REJECTED", checking: false });
  expect(live.enabled).toBe(false);
  expect(requests).toHaveLength(1);
});

it("종료하면 대기 중인 재인증과 예약된 재조회를 취소한다", async () => {
  let approve!: () => void;
  const verify = vi.fn((_signal: AbortSignal) => new Promise<string>(resolve => { approve = () => resolve("confirmed"); }));
  const { result, unmount } = mount({ verify });
  await finish(4);
  reset("error:SUB_REJECTED");
  act(() => {
    result.current.onRetry();
    void result.current.connection!.reconnect!();
  });
  expect(result.current.connection?.checking).toBe(true);
  unmount();
  expect(verify.mock.calls[0]![0].aborted).toBe(true);
  await act(async () => approve());
  await tick(32_000);
  expect(requests).toHaveLength(1);
});
