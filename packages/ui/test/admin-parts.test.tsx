// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { IssueList } from "../src/issue-list.js";
import { RefreshButton } from "../src/refresh-button.js";
import { TypedConfirmField, typedConfirmMatches } from "../src/typed-confirm-field.js";
import { WizardSteps } from "../src/wizard-steps.js";

describe("RefreshButton", () => {
  it("보이는 라벨이 있으면 그것이 이름이고 누르면 한 번 부른다", async () => {
    const onClick = vi.fn();
    render(<RefreshButton onClick={onClick} />);
    const button = screen.getByRole("button", { name: "새로고침" });
    expect(button).toHaveAttribute("data-size", "sm");
    expect(button).toHaveAttribute("data-slot", "refresh-button");
    expect(button).toHaveAttribute("type", "button");
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("진행 중이면 포커스를 유지한 채 누름을 무시하고 상태를 알린다", async () => {
    const onClick = vi.fn();
    render(<RefreshButton onClick={onClick} busy iconOnly label="목록 새로고침" />);
    const button = screen.getByRole("button", { name: "목록 새로고침" });
    expect(button).not.toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveAttribute("aria-disabled", "true");
    button.focus();
    await userEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
    expect(button).toHaveFocus();
    // 움직임 줄이기에서도 상태를 알리는 스피너는 유지하고(UX-G9.3) 루트가 아니라 라벨만 흐린다(UX-G9.2).
    expect(button.querySelector("svg")).toHaveClass("animate-spin");
    expect(button.querySelector("svg")).not.toHaveClass("motion-reduce:animate-none");
    // tokens base.css의 움직임 줄이기 예외 선택자([data-slot="button-spinner"] svg)를 받는다.
    expect(button.querySelector('[data-slot="button-spinner"] svg')).toHaveClass("animate-spin");
    expect(button.querySelector('[data-slot="button-spinner"]')).toHaveClass("opacity-55");
    expect(button).toHaveAttribute("data-busy", "true");
    expect(button).toHaveAttribute("data-size", "icon-sm");
  });

  it("진행 중이 아니면 스피너 slot을 쓰지 않는다", () => {
    render(<RefreshButton onClick={() => undefined} iconOnly />);
    const button = screen.getByRole("button");
    expect(button.querySelector('[data-slot="button-spinner"]')).toBeNull();
    expect(button.querySelector('[data-slot="refresh-button-icon"]')).not.toBeNull();
  });
});

it("진행 중 라벨은 흐리되 루트는 흐리지 않고, 호출부 aria-label을 지킨다", () => {
  render(<RefreshButton onClick={() => undefined} busy aria-label="지도 새로고침" />);
  const button = screen.getByRole("button", { name: "지도 새로고침" });
  expect(button.querySelector('[data-slot="refresh-button-label"]')).toHaveClass("opacity-55");
  expect(button.className).not.toMatch(/(^|\s)opacity-/);
});

describe("WizardSteps", () => {
  it("현재 단계에 aria-current를 두고 완료·남은 단계를 data-state로 구분한다", () => {
    render(<WizardSteps steps={["준비", "검증", "검증", "적용"]} current={1} />);
    const list = screen.getByRole("list", { name: "진행 단계" });
    const items = within(list).getAllByRole("listitem");
    expect(items.map((item) => item.getAttribute("data-state"))).toEqual(["complete", "current", "upcoming", "upcoming"]);
    expect(items[1]).toHaveAttribute("aria-current", "step");
    expect(items[0]).not.toHaveAttribute("aria-current");
    expect(list).toHaveAttribute("role", "list");
    expect(items[1]).toHaveTextContent(/^2검증$/);
    expect(items[0]).toHaveTextContent("(완료)");
  });
});

describe("IssueList", () => {
  it("항목이 없으면 그리지 않는다", () => {
    const { container } = render(<IssueList tone="error" title="차단" items={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("차단은 alert, 경고는 status로 알리고 같은 문구가 반복돼도 모두 그린다", () => {
    render(<>
      <IssueList tone="error" title="진행할 수 없습니다" items={["디스크 부족", "디스크 부족"]} />
      <IssueList tone="warn" title="확인하세요" items={["오래된 백업"]} />
    </>);
    const blocker = screen.getByRole("alert");
    expect(blocker).toHaveAttribute("data-slot", "issue-list");
    expect(blocker).toHaveAttribute("data-tone", "error");
    expect(within(blocker).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByRole("status")).toHaveTextContent("오래된 백업");
  });
});

describe("TypedConfirmField", () => {
  function Harness({ onValue }: { onValue?: (value: string) => void }) {
    const [value, setValue] = useState("");
    return <TypedConfirmField phrase="DELETE prod" label="삭제 확인 문구" value={value}
      onChange={(next) => { setValue(next); onValue?.(next); }} />;
  }

  it("정확히 같을 때만 통과하고 상태를 입력 설명에 연결한다", async () => {
    render(<Harness />);
    const input = screen.getByRole("textbox", { name: "삭제 확인 문구" });
    const described = (input.getAttribute("aria-describedby") ?? "").split(" ");
    expect(described).toHaveLength(2);
    await userEvent.type(input, "delete prod");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("확인 문구가 일치해야 합니다.")).toBeVisible();
    fireEvent.change(input, { target: { value: "DELETE prod" } });
    expect(input).not.toHaveAttribute("aria-invalid");
    expect(document.getElementById(described[1]!)).toHaveTextContent("확인 문구가 일치합니다.");
    expect(input).toHaveAttribute("autocomplete", "off");
  });

  it("입력 속성과 ref를 넘긴다", () => {
    const ref = { current: null as HTMLInputElement | null };
    render(<TypedConfirmField phrase="x" label="확인" value="" onChange={() => undefined}
      data-testid="confirm" ref={ref} inputProps={{ name: "confirm", "data-testid": "confirm-input" }} />);
    expect(screen.getByTestId("confirm")).toHaveAttribute("data-slot", "typed-confirm-field");
    expect(ref.current).toBe(screen.getByTestId("confirm-input"));
  });

  it("공백이나 빈 문구를 보정하지 않는다", () => {
    expect(typedConfirmMatches("DELETE prod ", "DELETE prod")).toBe(false);
    expect(typedConfirmMatches("", "")).toBe(false);
  });
});
