// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { createElement } from "react";
import { FailureInbox } from "../src/ops-failure-inbox.js";
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { OPS_DEFAULT_PAGE_SIZE } from "../src/ops-cursor-pager.js";
import { useOpsFailurePaging } from "../src/ops-failure-paging.js";

it("취소 포함과 상태가 바뀌면 기존 필터를 교체하고 첫 쪽에서 다시 시작한다", () => {
  const { result } = renderHook(() => useOpsFailurePaging({ initialPageSize: 25 }));
  expect(result.current).toMatchObject({ filters: {}, cursor: null, pageSize: 25, hasPrev: false });
  act(() => result.current.onNext("opaque+/=="));
  expect(result.current).toMatchObject({ cursor: "opaque+/==", hasPrev: true });
  act(() => result.current.onFiltersChange({ state: "open", include_canceled: true }));
  expect(result.current).toMatchObject({ cursor: null, hasPrev: false, pageSize: 25 });
  act(() => result.current.onNext("다음"));
  act(() => result.current.onFiltersChange({ include_canceled: false }));
  expect(result.current.filters).toEqual({ include_canceled: false });
  expect(result.current.cursor).toBeNull();
});

it("쪽 크기 변경과 처음 이동은 필터를 유지하며 인스턴스마다 독립적이다", () => {
  const { result } = renderHook(() => useOpsFailurePaging());
  const other = renderHook(() => useOpsFailurePaging());
  const filters = { state: "acked" };
  act(() => {
    result.current.onFiltersChange(filters);
    result.current.onNext("이동");
  });
  act(() => result.current.onPageSize?.(100));
  expect(result.current).toMatchObject({ filters, pageSize: 100, cursor: null, hasPrev: false });
  act(() => result.current.onNext("변경 후"));
  act(() => result.current.onFirst());
  expect(result.current).toMatchObject({ filters, pageSize: 100, cursor: null, hasPrev: false });
  expect(other.result.current).toMatchObject({ filters: {}, pageSize: OPS_DEFAULT_PAGE_SIZE });
});

it("크기가 고정된 목록도 다음과 처음으로 이동하지만 크기 선택기는 숨긴다", () => {
  const { result } = renderHook(() => useOpsFailurePaging({ initialPageSize: 50, fixedPageSize: true }));
  expect(result.current.onPageSize).toBeUndefined();
  act(() => result.current.onNext("후속"));
  expect(result.current.hasPrev).toBe(true);
  act(() => result.current.onFirst());
  expect(result.current).toMatchObject({ cursor: null, pageSize: 50 });
});

it("취소 건을 제외해 빈 쪽도 서버 커서로 넘기고 필터가 바뀌면 처음으로 돌아간다", () => {
  function Inbox() {
    const { cursor, ...paging } = useOpsFailurePaging({ fixedPageSize: true });
    const page = { page_size: paging.pageSize, next_cursor: cursor === null ? "다음쪽" : null };
    return createElement(FailureInbox, {
      ...paging, items: [], meta: { duration_ms: 1, request_id: "r1", page },
    });
  }
  render(createElement(Inbox));
  const first = screen.getByRole("button", { name: "처음" });
  const next = screen.getByRole("button", { name: "다음" });
  expect(screen.queryByLabelText("쪽 크기")).toBeNull();
  expect(first).toBeDisabled();
  fireEvent.click(next);
  expect(next).toBeDisabled();
  expect(first).toBeEnabled();
  fireEvent.click(screen.getByRole("switch", { name: "사람이 한 취소 포함" }));
  expect(first).toBeDisabled();
  expect(next).toBeEnabled();
});

it("기본 선택지 이외의 초기 크기도 실제 조회와 일치하고 변경 후 다시 고를 수 있다", () => {
  function Inbox() {
    const { cursor, ...paging } = useOpsFailurePaging({ initialPageSize: 25 });
    const page = { page_size: paging.pageSize, next_cursor: cursor === null ? "다음쪽" : null };
    return createElement(FailureInbox, {
      ...paging, items: [], meta: { duration_ms: 1, request_id: "r1", page },
    });
  }
  render(createElement(Inbox));
  const select = screen.getByLabelText("쪽 크기");
  expect(select).toHaveValue("25");
  fireEvent.change(select, { target: { value: "100" } });
  expect(select).toHaveValue("100");
  fireEvent.change(select, { target: { value: "25" } });
  expect(select).toHaveValue("25");
});
