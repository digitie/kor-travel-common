// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { Button } from "../src/button.js";
import { createPaginationBar } from "../src/pagination-bar.js";
import { cn } from "../src/utils.js";

const options = {
  Button, cn, nullGlyph: "—",
  formatCount: (count: number | null) => count?.toLocaleString("ko-KR") ?? "—",
};
const { OffsetPager, CursorPager } = createPaginationBar(options);
const button = (name: string) => screen.getByRole("button", { name });

it("오프셋 이동 네 곳과 요약, 이동 버튼과 탐색 영역의 접두어를 구분한다", () => {
  const change = vi.fn();
  render(<OffsetPager page={3} totalPages={9} totalCount={1234} currentCount={0}
    onPageChange={change} ariaPrefix="목록" navAriaPrefix="결과" placement="bottom" framed />);
  const nav = screen.getByRole("navigation", { name: "결과 pagination bottom" });
  expect(nav).toHaveAttribute("data-slot", "pager");
  expect(nav).toHaveClass("rounded-panel", "border-border", "bg-card", "py-2");
  expect(screen.getByText("페이지 3 / 9 · 총 1,234건 · 현재 0건")).toHaveClass("text-text-secondary");
  for (const label of ["첫", "이전", "다음", "마지막"]) fireEvent.click(button("목록 " + label + " 페이지"));
  expect(change.mock.calls).toEqual([[1], [2], [4], [9]]);
});

it("전체 쪽 수가 없으면 서버가 허용한 다음 쪽까지만 이동한다", () => {
  const change = vi.fn();
  render(<OffsetPager page={2} totalPages={null} totalCount={null} currentCount={null}
    hasPreviousPage={false} hasNextPage onPageChange={change} />);
  expect(screen.getByText("페이지 2 / — · 총 —건")).toBeVisible();
  for (const label of ["첫", "이전", "마지막"]) expect(button(label + " 페이지")).toBeDisabled();
  fireEvent.click(button("다음 페이지"));
  expect(change).toHaveBeenCalledWith(3);
});

it("커서 이력이 있을 때만 이전을 표시하고 조회 중에는 포커스를 유지하며 재요청을 막는다", () => {
  const props = { onFirst: vi.fn(), onNext: vi.fn(), hasNext: true };
  const previous = { available: true, onActivate: vi.fn() };
  const { rerender } = render(<CursorPager {...props} isFirst />);
  expect(screen.queryByRole("button", { name: "이전 페이지" })).toBeNull();
  const next = button("다음 페이지");
  next.focus();
  fireEvent.click(next);
  rerender(<CursorPager {...props} isFirst isFetching />);
  expect(screen.getByRole("navigation")).toHaveAttribute("aria-busy", "true");
  expect(next).toHaveFocus();
  expect(next).toHaveAttribute("aria-busy", "true");
  expect(next).not.toBeDisabled();
  expect(button("첫 페이지")).toBeDisabled();
  expect(button("첫 페이지")).not.toHaveAttribute("aria-busy");
  fireEvent.click(next);
  expect(props.onNext).toHaveBeenCalledTimes(1);
  rerender(<CursorPager {...props} previous={previous} hasNext={false} />);
  expect(button("다음 페이지")).toBeDisabled();
  fireEvent.click(button("이전 페이지"));
  fireEvent.click(button("첫 페이지"));
  expect(previous.onActivate).toHaveBeenCalledOnce();
  expect(props.onFirst).toHaveBeenCalledOnce();
});

it("경계 사유를 제공하는 버튼이 클릭을 전달해도 이동하지 않는다", () => {
  const { OffsetPager: Pager } = createPaginationBar({
    ...options, focusableWhenDisabled: true,
    Button: ({ disabled, disabledReason, focusableWhenDisabled, children, onClick }) => (
      <button aria-disabled={disabled && focusableWhenDisabled} title={disabledReason} onClick={onClick}>
        {children}
      </button>
    ),
  });
  const change = vi.fn();
  render(<Pager page={1} totalPages={null} hasNextPage onPageChange={change} />);
  const last = button("마지막 페이지");
  expect(last).toHaveAttribute("title", "전체 페이지 수를 알 수 없어 마지막 페이지로 갈 수 없습니다");
  expect(last).toHaveAttribute("aria-disabled", "true");
  fireEvent.click(last);
  expect(change).not.toHaveBeenCalled();
});

it("앱의 색상과 클래스 병합, 커서 요약을 유지한다", () => {
  const { CursorPager: Pager } = createPaginationBar({
    ...options, frameClassName: "border-admin-line bg-canvas", summaryClassName: "text-body",
  });
  render(<Pager hasNext onFirst={vi.fn()} onNext={vi.fn()} framed className="py-4" summary={<b>요약</b>} />);
  expect(screen.getByRole("navigation")).toHaveClass("border-admin-line", "bg-canvas", "py-4");
  expect(screen.getByText("요약").parentElement).toHaveClass("text-body");
});
