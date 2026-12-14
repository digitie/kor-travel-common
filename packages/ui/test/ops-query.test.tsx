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

it.each([undefined, 0, -1, 1.5, 201, NaN, Infinity, 1, 200])("실행 이벤트 초기 쪽 크기 %s는 1~200 정수 계약을 지킨다", async initialPageSize => {
  const get = vi.fn().mockResolvedValue({ data: { items: [] }, meta: {} });
  const { result } = renderHook(() => useOpsRunEvents({ get, runId: "run", allowed: true, initialPageSize }));
  await waitFor(() => expect(result.current.events?.loading).toBe(false));
  const expected = initialPageSize === 1 ? 1 : 200;
  expect(result.current.events?.pageSize).toBe(expected);
  expect(get.mock.calls[0]?.[1]).toMatchObject({ page_size: expected, cursor: null });
});

it("실행 이벤트의 쪽 크기는 같은 범위에서 유지하고 실행·권한 범위·초기 크기가 바뀌면 커서와 함께 초기화한다", async () => {
  const get = vi.fn().mockResolvedValue({ data: { items: [] }, meta: {} });
  const props = { runId: "run", scopeKey: "A", initialPageSize: 25 };
  const { result, rerender } = renderHook(options => useOpsRunEvents({ get, allowed: true, ...options }), { initialProps: props });
  async function check(count: number, page_size: number, cursor: string | null = null) {
    await waitFor(() => expect(get).toHaveBeenCalledTimes(count));
    expect(get.mock.calls[count - 1]?.[1]).toMatchObject({ page_size, cursor });
    expect(result.current.events?.pageSize).toBe(page_size);
  }
  await check(1, 25);
  act(() => result.current.events?.onNext("second"));
  await check(2, 25, "second");
  act(() => result.current.events?.onPageSize?.(201));
  expect(result.current.events?.hasPrev).toBe(true);
  act(() => result.current.events?.onPageSize?.(100));
  rerender({ ...props });
  await check(3, 100);
  rerender({ ...props, runId: "other" });
  await check(4, 25);
  act(() => result.current.events?.onNext("other-page"));
  await check(5, 25, "other-page");
  rerender({ ...props, runId: "other", scopeKey: "B" });
  await check(6, 25);
  act(() => result.current.events?.onNext("old-size"));
  await check(7, 25, "old-size");
  rerender({ runId: "other", scopeKey: "B", initialPageSize: 50 });
  await check(8, 50);
});
