// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { createRef, type ComponentProps } from "react";
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { createFormFields } from "../src/shared-fields.js";
import { Input } from "../src/input.js";

const parts = {
  HelpTip: ({ label, children }: { label: string; children: React.ReactNode }) =>
    <button aria-label={label + " 도움말"}>{children}</button>,
  FieldMessage: ({ children }: { children: React.ReactNode }) => <div data-testid="message">{children}</div>,
};
const { FormField, FormSelect, FormTextArea } = createFormFields({ Input, ...parts });

it("입력·선택·텍스트 영역의 라벨과 각 설명을 고유한 ID에 연결한다", () => {
  render(<>
    <FormField label="이름" help="도움" hint="이름 안내" required size={10} />
    <FormSelect label="분류" required hint="분류 안내" size="sm"><option>전체</option></FormSelect>
    <FormTextArea label="메모" hint="메모 안내" readOnly />
  </>);
  const controls = ["이름", "분류", "메모"].map(label => {
    const control = screen.getByLabelText(label, { selector: "input,select,textarea" });
    expect(control).toHaveAccessibleName(label);
    expect(control).toHaveAccessibleDescription(label + " 안내");
    expect(control).toHaveAttribute("aria-describedby", control.id + "-hint");
    return control;
  });
  expect(new Set(controls.map(el => el.id)).size).toBe(3);
  expect(controls[0]).toHaveAttribute("aria-required", "true");
  expect(controls[1]).toHaveAttribute("aria-required", "true");
  expect(controls[2]?.closest('[data-slot="field"]')).toHaveAttribute("data-disabled", "true");
});

it("오류는 안내만 대체하고 기존 설명·이름·ref·예약 공간을 유지한다", () => {
  const ref = createRef<HTMLInputElement>();
  const field = (error?: string, hint?: string, reserveMessage?: boolean) => (
    <FormField label="검색" aria-label="주소" aria-describedby="other" required id="q"
      ref={ref} hint={hint} error={error} reserveMessage={reserveMessage} />
  );
  const { rerender } = render(field());
  expect(screen.getByTestId("message")).toBeEmptyDOMElement();
  expect(screen.getByRole("textbox", { name: "주소" })).toBe(ref.current);
  rerender(field("다시 입력", "안내", false));
  expect(ref.current).toHaveAttribute("aria-describedby", "other q-error");
  expect(ref.current).toHaveAttribute("aria-invalid", "true");
  expect(screen.getByRole("alert")).toHaveTextContent("다시 입력");
  expect(screen.queryByText("안내")).toBeNull();
  rerender(field(undefined, "안내", false));
  expect(ref.current).toHaveAttribute("aria-describedby", "other q-hint");
  expect(ref.current).not.toHaveAttribute("aria-invalid");
  rerender(field(undefined, undefined, false));
  expect(screen.queryByTestId("message")).toBeNull();
  expect(ref.current).toHaveAttribute("aria-describedby", "other");
});

it("앱이 제공한 입력 크기와 도움말을 유지한다", () => {
  function Compact({ size, ...props }: Omit<ComponentProps<"input">, "size"> & { size?: "sm" | "default" }) {
    return <Input data-size={size} {...props} />;
  }
  const { FormField: CompactField } = createFormFields({ Input: Compact, ...parts });
  render(<CompactField label="위치" help="안내" size="sm" />);
  expect(screen.getByRole("textbox", { name: "위치" })).toHaveAttribute("data-size", "sm");
  expect(screen.getByRole("button", { name: "위치 도움말" })).toBeInTheDocument();
});
