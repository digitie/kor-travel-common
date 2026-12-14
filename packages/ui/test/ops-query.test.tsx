// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { useOpsQuery } from "../src/ops-query";
import { useOpsRunEvents } from "../src/ops-run-events";

it("인라인 키의 같은 값은 재조회하지 않고 재시도와 변경은 이전 요청을 취소한다", async () => {
  const read = vi.fn(async (signal: AbortSignal) => signal);
  const { result, rerender } = renderHook(id => useOpsQuery(["run", id], read), { initialProps: "a" });
  await waitFor(() => expect(result.current.data).toBeTruthy());
  rerender("a");
  expect(read).toHaveBeenCalledTimes(1);
  const first = result.current.data;
  act(() => result.current.retry());
  expect(first?.aborted).toBe(true);
  expect(result.current.data).toBeUndefined();
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  rerender("b");
  expect(read.mock.calls[1]?.[0].aborted).toBe(true);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(3));
});

it("실행 이벤트의 단계 변경은 첫 쪽으로 돌아가며 권한 거부 후에는 요청도 중단한다", async () => {
  const get = vi.fn().mockResolvedValue({ data: { items: [] }, meta: { page: { next_cursor: "b" } } });
  const { result, rerender } = renderHook(allowed => useOpsRunEvents({ get, runId: "A/B", allowed }), { initialProps: false });
  expect(result.current.events).toBeUndefined();
  rerender(true);
  await waitFor(() => expect(result.current.events?.nextCursor).toBe("b"));
  act(() => result.current.events?.onNext("b"));
  await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
  get.mockRejectedValueOnce({ status: 403 });
  act(() => result.current.selectStep("step"));
  await waitFor(() => expect(result.current.events).toBeUndefined());
  expect(get.mock.calls[2]?.slice(0, 2)).toEqual(["/dagster/runs/A%2FB/events", expect.objectContaining({ cursor: null, step_key: "step" })]);
  act(() => result.current.refresh());
  expect(result.current.data).toBeUndefined();
  expect(get).toHaveBeenCalledTimes(3);
});

it("진행 중 갱신은 결과를 유지하고 완료 후 한 번만 이어서 조회한다", async () => {
  let done!: (value: number) => void;
  const read = vi.fn().mockResolvedValueOnce(1).mockImplementationOnce(() => new Promise(resolve => { done = resolve; })).mockResolvedValue(3);
  const { result } = renderHook(() => useOpsQuery("same", read));
  await waitFor(() => expect(result.current.data).toBe(1));
  act(() => { for (let i = 0; i < 6; i++) result.current.refresh(); });
  expect(result.current.data).toBe(1);
  expect(read).toHaveBeenCalledTimes(2);
  await act(async () => done(2));
  expect(result.current.data).toBe(3);
  expect(read).toHaveBeenCalledTimes(3);
});

it("활성 실행은 15초마다 읽고 느린 조회를 합산하며 403 이후에는 멈춘다", async () => {
  vi.useFakeTimers();
  try {
    const page = { data: { items: [] }, meta: {} };
    const get = vi.fn().mockResolvedValue(page);
    const { result, unmount } = renderHook(() => useOpsRunEvents({ get, runId: "run", allowed: true, status: "STARTED" }));
    const advance = async (ms: number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };
    await advance(0);
    await advance(45_000);
    expect(get).toHaveBeenCalledTimes(4);
    let done!: (value: typeof page) => void;
    get.mockImplementationOnce(() => new Promise(resolve => { done = resolve; })).mockRejectedValueOnce({ status: 403 });
    await advance(60_000);
    expect(get).toHaveBeenCalledTimes(5);
    await act(async () => done(page));
    expect(result.current.denied).toBe(true);
    await advance(45_000);
    expect(get).toHaveBeenCalledTimes(6);
    unmount();
  } finally {
    vi.useRealTimers();
  }
});
