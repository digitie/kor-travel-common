// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import {
  AdminAlert, AdminButton, AlertAction, AlertActions, AlertDescription, AlertTitle,
  adminButtonVariants,
} from "../src/admin-feedback.js";
import { Button } from "../src/button.js";

it("진행 중에도 같은 라벨과 포커스를 유지하고 마우스와 키보드의 중복 제출을 막는다", async () => {
  const user = userEvent.setup();
  const clicked = vi.fn();
  const submitted = vi.fn();
  const ref = createRef<HTMLButtonElement>();
  const form = (loading: boolean) => (
    <form onSubmit={event => { event.preventDefault(); submitted(); }}>
      <AdminButton ref={ref} type="submit" disabled={loading} loading={loading}
        aria-disabled={false} aria-busy={false} onClick={clicked}>저장</AdminButton>
    </form>
  );
  const { rerender } = render(form(false));
  const button = screen.getByRole("button", { name: "저장" });
  const label = button.querySelector('[data-slot="button-label"]');
  button.focus();
  rerender(form(true));
  expect(ref.current).toBe(button);
  expect(button).toHaveFocus();
  expect(button).toBeEnabled();
  expect(button).toHaveAccessibleName("저장");
  expect(button).toHaveAttribute("aria-busy", "true");
  expect(button).toHaveAttribute("aria-disabled", "true");
  expect(button).toHaveAttribute("data-loading", "true");
  expect(button.querySelector('[data-slot="button-label"]')).toBe(label);
  expect(label).toHaveClass("opacity-0", "items-center", "gap-[inherit]");
  expect(button.querySelector('[data-slot="button-spinner"]')).toHaveAttribute("aria-hidden", "true");
  expect(fireEvent.click(button)).toBe(false);
  await user.keyboard("{Enter}[Space]");
  expect(clicked).not.toHaveBeenCalled();
  expect(submitted).not.toHaveBeenCalled();
  rerender(form(false));
  expect(button).toHaveFocus();
  await user.keyboard("{Enter}");
  expect(clicked).toHaveBeenCalledOnce();
  expect(submitted).toHaveBeenCalledOnce();
});

it("비활성 사유와 포커스 윤곽을 보존하고 일반 버튼의 기본 스타일은 바꾸지 않는다", () => {
  render(<>
    <AdminButton disabled disabledReason="선택 필요" title="기존" variant="ghost" size="icon-xs"
      className="text-left px-6">적용</AdminButton>
    <Button disabled>기본</Button>
  </>);
  const button = screen.getByRole("button", { name: "적용" });
  expect(button).toBeDisabled();
  expect(button).toHaveAccessibleDescription("선택 필요");
  expect(button).toHaveClass("disabled:pointer-events-auto", "disabled:opacity-100", "focus-visible:outline-kt-focus", "text-left", "px-6");
  expect(button).not.toHaveClass("text-center");
  expect(button).not.toHaveClass("disabled:opacity-50");
  expect(button.querySelector('[data-slot="button-label"]')).toHaveClass("group-disabled/button:opacity-55");
  expect(screen.getByRole("button", { name: "기본" })).toHaveClass("disabled:opacity-50", "disabled:pointer-events-none");
});

it("명시적인 aria-disabled만 있는 설명 트리거는 호출자가 클릭을 처리한다", () => {
  const explain = vi.fn();
  render(<AdminButton aria-disabled onClick={explain}>이유</AdminButton>);
  fireEvent.click(screen.getByRole("button"));
  expect(explain).toHaveBeenCalledOnce();
});

it("서버에서 링크와 단일 자식의 크기·색상·클래스를 유지한다", () => {
  const classes = adminButtonVariants({ variant: "link", size: "sm", className: "px-8" });
  expect(classes.split(" ")).toContain("px-8");
  expect(classes).not.toContain("focus-visible:ring");
  const html = renderToStaticMarkup(<AdminButton asChild variant="link"><a href="/docs">안내</a></AdminButton>);
  expect(html).toContain('href="/docs"');
  expect(html).not.toContain("<button");
});

it.each([
  ["default", "status", "polite"], ["success", "status", "polite"],
  ["warning", "status", "polite"], ["info", "status", "polite"], ["destructive", "alert", "assertive"],
] as const)("%s 알림은 중요도에 맞게 전달한다", (variant, role, live) => {
  render(<AdminAlert variant={variant}><AlertTitle>결과</AlertTitle></AdminAlert>);
  expect(screen.getByRole(role)).toHaveAttribute("aria-live", live);
  expect(screen.getByRole(role)).toHaveAttribute("data-variant", variant);
});

it("알림의 명시적 역할과 읽기 설정, 작업 영역의 간격 재정의를 유지한다", () => {
  render(<AdminAlert variant="destructive" role="status" aria-live="off" className="text-left">
    <AlertDescription>내용</AlertDescription>
    <AlertAction>닫기</AlertAction>
    <AlertActions className="mt-1">재시도</AlertActions>
  </AdminAlert>);
  expect(screen.getByRole("status")).toHaveAttribute("aria-live", "off");
  expect(screen.getByText("재시도")).toHaveClass("mt-1", "flex-wrap");
  expect(screen.getByText("재시도")).not.toHaveClass("mt-3");
});
