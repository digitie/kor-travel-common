// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { RetentionDaysField, StorageObjectList, storageListState } from "../src/storage.js";

it("조회 실패 시 캐시된 작업을 숨기고 현재 목록의 크기만 합산한다", () => {
  const retry = vi.fn();
  const remove = vi.fn();
  const view = (loading: boolean, error: unknown, rows: (number | null)[] = [8, 9]) => (
    <StorageObjectList rows={rows} state={storageListState(loading, error)} empty="비어 있음"
      onRetry={retry} size={{ bytes: n => n, format: n => n + " B" }}>
      <button type="button" onClick={remove}>삭제</button>
    </StorageObjectList>
  );
  const { rerender } = render(view(true, null));
  expect(screen.getByRole("status").textContent).toContain("불러오는 중");
  for (const status of [401, 403, 500]) {
    rerender(view(false, { status }));
    expect(screen.getByRole("alert").textContent).toContain(status === 500 ? "불러오지" : "권한");
    expect(screen.queryByText("삭제")).toBeNull();
    fireEvent.click(screen.getByText("다시 시도"));
  }
  expect(retry).toHaveBeenCalledTimes(3);
  rerender(view(false, null, []));
  expect(screen.getByRole("status").textContent).toBe("비어 있음");
  expect(remove).not.toHaveBeenCalled();
  rerender(view(false, null, [null, 8]));
  expect(screen.getByRole("status").textContent).toContain("크기 미상");
  rerender(view(false, null));
  expect(screen.getByRole("status").textContent).toContain("2건 · 17 B");
  fireEvent.click(screen.getByText("삭제"));
  expect(remove).toHaveBeenCalledTimes(1);
});

it("빈 기간은 보존하고 포커스가 떠날 때 범위를 보정한다", () => {
  const change = vi.fn();
  const view = (value: number) => <RetentionDaysField id="days" max={36500} disabled={false} value={value} onChange={change} />;
  const { rerender } = render(view(7));
  const input = screen.getByLabelText("보존 기간");
  fireEvent.change(input, { target: { value: "" } });
  expect(change).toHaveBeenLastCalledWith(null);
  rerender(view(36501));
  fireEvent.blur(input);
  expect(change).toHaveBeenLastCalledWith(36500);
  rerender(view(-1));
  fireEvent.blur(input);
  expect(change).toHaveBeenLastCalledWith(0);
});
