// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { OpsResourceScreen } from "../src/ops-resource-screen";

const at = "2026-12-14T14:00:00+09:00";
const sample = {
  data: {
    hosts: [{ host: "worker", sampled_at: at, cpu_pct: 0, load1: null, mem_total_bytes: null,
      mem_used_bytes: null, disks: [], psi: null }],
    containers: [], concurrency: [], db: null, valkey: null, run_queue: null,
  },
  meta: { request_id: "r", duration_ms: 1, sources: [
    { name: "postgres", checked_at: at, status: "unavailable" as const },
  ] },
};

afterEach(() => vi.useRealTimers());

it("잘못된 응답을 숨기고 재시도하면 정상 표본과 누락된 원천을 함께 표시한다", async () => {
  const load = vi.fn().mockResolvedValueOnce({
    ...sample, data: { ...sample.data, hosts: [{ host: "secret", load1: "bad" }] },
  }).mockResolvedValue(sample);
  render(<OpsResourceScreen loadResources={load} />);
  expect((await screen.findByRole("alert")).textContent).not.toContain("secret");
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  expect(await screen.findByText("worker")).toBeTruthy();
  expect(screen.getByText("postgres")).toBeTruthy();
  expect(screen.getByText("0.0%")).toBeTruthy();
});

it.each([401, 403, 404])("%s 응답 뒤에는 표본과 갱신을 폐기한다", async status => {
  vi.useFakeTimers();
  const load = vi.fn().mockResolvedValueOnce(sample).mockRejectedValue(Object.assign(new Error("denied"), { status }));
  render(<OpsResourceScreen loadResources={load} />);
  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(screen.getByText("worker")).toBeTruthy();
  await act(() => vi.advanceTimersByTimeAsync(30_000));
  expect(screen.queryByText("worker")).toBeNull();
  expect(screen.getByRole("alert").textContent).toContain("권한");
  expect(screen.queryByRole("button", { name: "다시 시도" })).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(load).toHaveBeenCalledTimes(2);
});

it("수동 갱신은 자동 요청을 하지 않고 화면을 떠나면 읽기를 취소한다", async () => {
  vi.useFakeTimers();
  const load = vi.fn().mockImplementation(() => new Promise(() => {}));
  const { unmount } = render(<OpsResourceScreen loadResources={load} intervalMs={false} />);
  await act(() => vi.advanceTimersByTimeAsync(65_000));
  expect(load).toHaveBeenCalledTimes(1);
  const signal = load.mock.calls[0]![0];
  unmount();
  expect(signal.aborted).toBe(true);
});

it("권한 조회 실패 후 재확인하고 자원 권한이 없는 세션에는 표본을 요청하지 않는다", async () => {
  const access = vi.fn().mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce({ data: { capabilities: ["logs"] } });
  const load = vi.fn();
  render(<OpsResourceScreen loadCapabilities={access} loadResources={load} />);
  fireEvent.click(await screen.findByRole("button", { name: "다시 시도" }));
  await screen.findByRole("alert");
  expect(screen.queryByRole("button", { name: "다시 시도" })).toBeNull();
  expect(access).toHaveBeenCalledTimes(2);
  expect(load).not.toHaveBeenCalled();
});
