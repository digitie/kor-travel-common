// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// useOpsLive는 OpsLiveClient를 React 수명에 묶는 껍질이다: 상태 반영·최신 콜백·구독 변경·정리만 본다.
import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createOpsRefreshQueue, useOpsLive, useOpsScreenLive, type UseOpsLiveOptions } from "../src/ops-live";

class HookSocket {
  static all: HookSocket[] = [];
  onopen: ((event: unknown) => void) | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onerror: ((event: unknown) => void) | null = null;
  sent: Array<Record<string, unknown>> = [];
  closed = false;
  constructor(public url: string, public protocols: string[]) { HookSocket.all.push(this); }
  send(data: string) { this.sent.push(JSON.parse(data) as Record<string, unknown>); }
  close() { this.closed = true; }
  receive(message: unknown) { this.onmessage?.({ data: JSON.stringify(message) }); }
}

const hello = { type: "hello", conn_id: "c", ledger_id: "L1", server_time: "", lease_expires_at: "", hb_interval_ms: 15000,
  max_frame_bytes: 65536, replay: { purged_through: "0", max_events: 1000 }, topics_allowed: [] };

beforeEach(() => {
  HookSocket.all = [];
  vi.stubGlobal("WebSocket", HookSocket);
});
afterEach(() => vi.unstubAllGlobals());

describe("useOpsLive", () => {
  it("상태를 반영하고 최신 콜백으로 이벤트를 넘기며 언마운트 때 닫는다", async () => {
    const first = vi.fn();
    const second = vi.fn();
    const base: UseOpsLiveOptions = {
      url: "wss://api.test/v1/ops/live",
      getTicket: async () => "kt1.a.b",
      subs: [{ name: "runs", topic: "dagster.run", since: "10" }],
      onEvent: first,
      onReset: vi.fn(),
    };
    const { result, rerender, unmount } = renderHook((props: UseOpsLiveOptions) => useOpsLive(props), { initialProps: base });
    await waitFor(() => expect(HookSocket.all).toHaveLength(1));
    expect(result.current.state).toBe("connecting");
    const ws = HookSocket.all[0]!;
    act(() => ws.receive(hello));
    expect(result.current.state).toBe("live");
    expect(ws.sent[0]).toMatchObject({ type: "subscribe", subs: [{ sub_id: "runs#1", topic: "dagster.run", since: "10" }] });

    rerender({ ...base, onEvent: second, subs: [{ name: "runs", topic: "dagster.run", since: "99" }] });
    expect(ws.sent).toHaveLength(1);
    act(() => ws.receive({ type: "event", sub_ids: ["runs#1"], topic: "dagster.run", key: "k", seq: "11", ts: "", kind: "x", data: {} }));
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledWith("runs", expect.objectContaining({ seq: "11" }));
    expect(result.current.lastEventAt).not.toBeNull();

    rerender({ ...base, onEvent: second, subs: [{ name: "runs", topic: "dagster.run", filter: { status: "FAILURE" }, since: "20" }] });
    expect(ws.sent.slice(1).map((frame) => frame.type)).toEqual(["unsubscribe", "subscribe"]);

    unmount();
    expect(ws.closed).toBe(true);
  });

  it("enabled=false면 연결하지 않는다", async () => {
    const { result } = renderHook(() => useOpsLive({
      url: "wss://api.test/v1/ops/live", getTicket: async () => "kt1.a.b", subs: [], onEvent: vi.fn(), onReset: vi.fn(), enabled: false,
    }));
    await act(async () => {});
    expect(HookSocket.all).toHaveLength(0);
    expect(result.current.state).toBe("idle");
  });
});

it("실패한 초기화는 재시도에서 새 위치로 재개하고 이벤트 묶음은 한 번만 조회한다", async () => {
  const refetch = vi.fn().mockRejectedValueOnce(new Error()).mockResolvedValue({ live_cursor: "30", ledger_id: "L1" });
  const { result } = renderHook(() => useOpsScreenLive({
    url: "wss://api.test/live", getTicket: async () => "ticket", poll: vi.fn(),
  }, { topics: [{ name: "runs", topic: "dagster.run" }], meta: { live_cursor: "10", ledger_id: "L1" }, refetch }));
  await waitFor(() => expect(HookSocket.all).toHaveLength(1));
  const ws = HookSocket.all[0]!;
  act(() => {
    ws.receive(hello);
    ws.receive({ type: "reset", sub_id: "runs#1", reason: "window_exceeded" });
  });
  await waitFor(() => expect(result.current.rejected).toBe("error:SNAPSHOT_FAILED"));
  act(() => result.current.retry());
  await waitFor(() => expect(result.current.rejected).toBeNull());
  expect(ws.sent.at(-1)).toMatchObject({ type: "subscribe", subs: [{ since: "30" }] });
  act(() => {
    for (const seq of ["31", "32", "33"])
      ws.receive({ type: "event", sub_ids: ["runs#2"], topic: "dagster.run", key: seq, seq, ts: "", kind: "x", data: {} });
  });
  await waitFor(() => expect(refetch).toHaveBeenCalledTimes(3), { timeout: 2500 });
});

it("인증된 연결에서도 구독 권한이 철회되면 화면을 무효화한다", async () => {
  const onDenied = vi.fn();
  const onReset = vi.fn();
  renderHook(() => useOpsLive({
    url: "wss://api.test/v1/ops/live", getTicket: async () => "kt1.a.b",
    subs: [{ name: "runs", topic: "dagster.run", since: "10" }],
    onEvent: vi.fn(), onReset, onDenied,
  }));
  await waitFor(() => expect(HookSocket.all).toHaveLength(1));
  const ws = HookSocket.all[0]!;
  act(() => ws.receive(hello));
  act(() => ws.receive({ type: "error", id: "r1", code: "SCOPE_DENIED" }));
  expect(onReset).toHaveBeenCalledWith("runs", "error:SCOPE_DENIED", expect.any(Function));
  expect(onDenied).toHaveBeenCalledTimes(1);
});

it("구독 거절은 연결 성공으로 남지 않고 새 세션에서만 같은 주소의 새 위치로 연결한다", async () => {
  const onDenied = vi.fn();
  const { result, rerender } = renderHook(({ sessionKey, since }) => useOpsScreenLive({
    url: "wss://api.test/live", getTicket: async () => "ticket", poll: vi.fn(),
  }, { sessionKey, topics: [{ name: "runs", topic: "dagster.run" }],
    meta: { live_cursor: since, ledger_id: "L1" }, refetch: vi.fn(), onDenied }),
  { initialProps: { sessionKey: "첫 세션", since: "10" } });
  await waitFor(() => expect(HookSocket.all).toHaveLength(1));
  const ws = HookSocket.all[0]!;
  act(() => {
    ws.receive(hello);
    ws.receive({ type: "hb" });
    ws.receive({ type: "error", id: "r1", code: "SCOPE_DENIED" });
  });
  expect(result.current.state).toBe("unauthorized");
  expect(result.current.rejected).toBe("error:SCOPE_DENIED");
  expect(onDenied).toHaveBeenCalledOnce();
  rerender({ sessionKey: "첫 세션", since: "12" });
  expect(ws.sent).toHaveLength(1);
  rerender({ sessionKey: "둘째 세션", since: "50" });
  await waitFor(() => expect(HookSocket.all).toHaveLength(2));
  expect(ws.closed).toBe(true);
  expect(result.current.lastEventAt).toBeNull();
  expect(result.current.rejected).toBeNull();
  const next = HookSocket.all[1]!;
  act(() => next.receive(hello));
  expect(result.current.state).toBe("live");
  expect(next.sent[0]).toMatchObject({ type: "subscribe", subs: [{ since: "50" }] });
});

it.each([
  { change: "연결 끄기와 켜기", enabled: false, status: "A", code: "SCOPE_DENIED", state: "unauthorized" },
  { change: "필터 A→B→A", enabled: true, status: "B", code: "UNAVAILABLE", state: "offline" },
])("$change 뒤 새 구독에 이전 거절을 표시하지 않는다", async ({ enabled, status, code, state }) => {
  const initialProps = { enabled: true, status: "A" };
  const { result, rerender } = renderHook((props: typeof initialProps) => useOpsScreenLive({
    url: "wss://api.test/live", getTicket: async () => "ticket", poll: vi.fn(),
  }, {
    enabled: props.enabled,
    topics: [{ name: "runs", topic: "dagster.run", filter: { status: props.status } }],
    meta: { live_cursor: "10", ledger_id: "L1" }, refetch: vi.fn(),
  }), { initialProps });

  await waitFor(() => expect(HookSocket.all).toHaveLength(1));
  const first = HookSocket.all[0]!;
  act(() => first.receive(hello));
  act(() => first.receive({ type: "error", id: first.sent[0]!.id, code }));
  expect(result.current.state).toBe(state);
  rerender(initialProps);
  expect(result.current.rejected).toBe("error:" + code);

  rerender({ enabled, status });
  expect(result.current.rejected).toBeNull();
  rerender(initialProps);
  if (!enabled) await waitFor(() => expect(HookSocket.all).toHaveLength(2));
  const current = HookSocket.all.at(-1)!;
  if (current !== first) act(() => current.receive(hello));
  const subscription = current.sent.at(-1)!;
  expect(subscription).toMatchObject({ type: "subscribe", subs: [{ filter: { status: "A" } }] });
  act(() => current.receive({ type: "subscribed", id: subscription.id }));
  expect(result.current.rejected).toBeNull();
  expect(result.current.state).toBe("live");
});

it("집중 이벤트의 마지막 시각을 반영하고 세션을 바꾸면 이전 예약을 취소한다", async () => {
  vi.useFakeTimers();
  try {
    const { result, rerender, unmount } = renderHook((sessionKey: string) => useOpsLive({
      url: "wss://api.test/live", getTicket: async () => "kt1.a.b", sessionKey,
      subs: [{ name: "runs", topic: "dagster.run", since: "10" }], onEvent: vi.fn(), onReset: vi.fn(),
    }), { initialProps: "first" });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    const ws = HookSocket.all[0]!;
    act(() => ws.receive(hello));
    function event(seq: string) {
      act(() => ws.receive({ type: "event", sub_ids: ["runs#1"], topic: "dagster.run", key: "k", seq, ts: "", kind: "x", data: {} }));
    }
    const start = Date.now();
    event("11");
    act(() => vi.advanceTimersByTime(100));
    event("12");
    expect(result.current.lastEventAt).toBe(start);
    act(() => vi.advanceTimersByTime(900));
    expect(result.current.lastEventAt).toBe(start + 100);
    event("13");
    rerender("second");
    act(() => vi.advanceTimersByTime(1100));
    expect(result.current.lastEventAt).toBeNull();
    unmount();
  } finally { vi.useRealTimers(); }
});

it("느린 조회 중 이벤트는 한 번만 다시 읽고 해제 뒤에는 읽지 않는다", async () => {
  vi.useFakeTimers();
  try {
    const first = Promise.withResolvers<void>();
    const read = vi.fn().mockReturnValueOnce(first.promise).mockResolvedValue(undefined);
    const queue = createOpsRefreshQueue(read, 100, vi.fn());
    queue.schedule(true);
    for (let i = 0; i < 40; i++) queue.schedule();
    await vi.advanceTimersByTimeAsync(1000);
    expect(read).toHaveBeenCalledTimes(1);
    first.resolve();
    await vi.advanceTimersByTimeAsync(100);
    expect(read).toHaveBeenCalledTimes(2);
    queue.schedule();
    queue.dispose();
    await vi.advanceTimersByTimeAsync(100);
    expect(read).toHaveBeenCalledTimes(2);
  } finally { vi.useRealTimers(); }
});
