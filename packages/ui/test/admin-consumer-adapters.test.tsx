// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { StrictMode } from "react";
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useAdminRoles } from "../src/admin-roles-notice.js";
import { ChartRowTimeSelector } from "../src/chart-time-selector.js";
import { prepareOpsStaticLog } from "../src/ops.js";
import { useSettingsSessionGuard } from "../src/settings.js";

afterEach(() => { vi.restoreAllMocks(); });

it("성공 응답으로 전환하면 같은 오류도 한 번 보고하고 화면의 최소 권한은 유지한다", () => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  const onIssue = vi.fn();
  const { result, rerender } = renderHook(({ success }) =>
    useAdminRoles({}, { pending: false, reportEnabled: success, onIssue }),
    { initialProps: { success: false } });
  expect(result.current.status).toBe("malformed");
  expect(result.current.roles).toEqual([]);
  expect(onIssue).not.toHaveBeenCalled();
  rerender({ success: true });
  rerender({ success: true });
  expect(onIssue).toHaveBeenCalledTimes(1);
  expect(onIssue.mock.calls[0]?.[0]).toEqual({ status: "malformed", issues: ["missing"], dropped: 0 });
  rerender({ success: false });
  expect(onIssue).toHaveBeenCalledTimes(1);
  rerender({ success: true });
  expect(onIssue).toHaveBeenCalledTimes(2);
});

it("설정은 복원 직전에 막고 같은 계정으로 돌아와도 과거 제출을 허용하지 않는다", () => {
  const listeners = new Set<() => void>();
  const subscribe = (fn: () => void) => {
    listeners.add(fn);
    return () => { listeners.delete(fn); };
  };
  const recheck = vi.fn();
  const { result, rerender, unmount } = renderHook((sessionKey: string | number | null) =>
    useSettingsSessionGuard({ sessionKey, recheck, subscribe }),
    { initialProps: 0 as string | number | null, wrapper: StrictMode });
  expect(listeners.size).toBe(1);
  const first = result.current;
  expect(first.isCurrent()).toBe(true);
  const restore = (persisted: boolean) => fireEvent(window, Object.assign(new Event("pageshow"), { persisted }));
  restore(false);
  expect(recheck).not.toHaveBeenCalled();
  recheck.mockImplementationOnce(() => expect(first.isCurrent()).toBe(false));
  restore(true);
  expect(recheck).toHaveBeenCalledTimes(1);
  rerender(0);
  expect(result.current.isCurrent()).toBe(false);
  rerender(null);
  expect(result.current.isCurrent()).toBe(false);
  rerender(0);
  expect(result.current.isCurrent()).toBe(true);
  expect(first.isCurrent()).toBe(false);
  fireEvent.focus(window);
  expect(result.current.isCurrent()).toBe(false);
  expect(recheck).toHaveBeenCalledTimes(2);
  rerender(1);
  const latest = result.current;
  expect(latest.isCurrent()).toBe(true);
  act(() => {
    listeners.forEach(fn => fn());
    expect(latest.isCurrent()).toBe(false);
  });
  rerender(2);
  expect(result.current.expired).toBe(true);
  expect(result.current.isCurrent()).toBe(false);
  fireEvent.focus(window);
  expect(recheck).toHaveBeenCalledTimes(2);
  unmount();
  expect(listeners.size).toBe(0);
});

it("포커스 복귀와 재조회 렌더 사이에도 설정 제출을 전파하지 않는다", () => {
  const submit = vi.fn();
  const recheck = vi.fn();
  function Form({ epoch }: { epoch: number }) {
    const guard = useSettingsSessionGuard({ sessionKey: epoch, subscribe: () => () => {}, recheck });
    return <form aria-label="설정" onSubmitCapture={guard.guardPasswordSubmit}
      onSubmit={event => { event.preventDefault(); submit(); }} />;
  }
  const { rerender } = render(<Form epoch={1} />);
  const form = screen.getByRole("form");
  fireEvent.submit(form);
  fireEvent.focus(window);
  rerender(<Form epoch={1} />);
  expect(fireEvent.submit(form)).toBe(false);
  expect(submit).toHaveBeenCalledTimes(1);
  rerender(<Form epoch={2} />);
  fireEvent.submit(form);
  expect(submit).toHaveBeenCalledTimes(2);
});

it("표시 시각이 같아도 원시 시각을 구분하고 같은 시각의 세그먼트와 0·결측을 보존한다", () => {
  const rows = [
    { stamp: 0, time: "10:00", value: 0 },
    { stamp: 10, time: "10:00", value: null },
    { stamp: 10, time: "10:00", value: 7 },
    { stamp: NaN, time: "시각 미제공", value: 99 },
  ];
  const chart = (data: typeof rows) => (
    <ChartRowTimeSelector label="기온 시점" rows={data} timeOf={row => row.stamp} stepButtons
      renderValue={(stamp, group) => stamp + "초 " + group.map(row =>
        row.value === null ? "결측" : row.value + "℃").join(", ")} />
  );
  const { rerender } = render(chart(rows));
  const status = screen.getByRole("status");
  fireEvent.click(screen.getByRole("button", { name: "기온 시점" }));
  expect(status).toHaveTextContent("10초 결측, 7℃");
  fireEvent.click(screen.getByRole("button", { name: "기온 시점 이전 시점" }));
  expect(status).toHaveTextContent("0초 0℃");
  fireEvent.click(screen.getByRole("button", { name: "기온 시점 다음 시점" }));
  rerender(chart(rows.map(row => ({ ...row, value: 4 }))));
  expect(status).toHaveTextContent("10초 4℃, 4℃");
  rerender(chart(rows.slice(-1)));
  expect(status).toBeEmptyDOMElement();
  for (const button of screen.getAllByRole("button")) expect(button).toBeDisabled();
  rerender(chart(rows));
  expect(status).toBeEmptyDOMElement();
});

it("시점 이동 버튼에서도 경계를 지키고 선택이 있을 때만 Escape를 처리한다", () => {
  const view = (resource: string) => (
    <ChartRowTimeSelector key={resource} label="CPU" stepButtons clearOnEscape
      rows={["", "a", "b"]} timeOf={row => row} renderValue={time => resource + time} />
  );
  const { rerender } = render(view("1"));
  const prev = screen.getByRole("button", { name: "CPU 이전 시점" });
  prev.focus();
  fireEvent.keyDown(prev, { key: "Home" });
  expect(prev).toHaveAttribute("aria-disabled", "true");
  fireEvent.click(prev);
  expect(prev).toHaveFocus();
  expect(screen.getByRole("status")).toHaveTextContent("1a");
  fireEvent.keyDown(prev, { key: "End" });
  expect(screen.getByRole("status")).toHaveTextContent("1b");
  expect(fireEvent.keyDown(prev, { key: "Escape" })).toBe(false);
  expect(fireEvent.keyDown(prev, { key: "Escape" })).toBe(true);
  fireEvent.click(prev);
  rerender(view("2"));
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
});

it("작업 보고서도 표시한 범위의 가린 행만 조합한다", () => {
  const warning = `WARN token=${"fixture-only"}`;
  const lines = ["old", warning, "", warning];
  const result = prepareOpsStaticLog(lines, 3);
  expect(result).toEqual({
    shown: ["WARN token=[REDACTED]", "", "WARN token=[REDACTED]"],
    omitted: 1, firstNumber: 2, text: "WARN token=[REDACTED]\n\nWARN token=[REDACTED]",
  });
  expect(prepareOpsStaticLog(lines.join("\r\n") + "\r\n", 3)).toEqual(result);
  expect(prepareOpsStaticLog(null).text).toBe("");
  expect(lines[1]).toContain("fixture-only");
});
