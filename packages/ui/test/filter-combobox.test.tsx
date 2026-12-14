// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { useState, type ComponentProps } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { MultiFilterCombobox, useFilterCombobox } from "../src/filter-combobox.js";

function Input({ size, ...props }: Omit<ComponentProps<"input">, "size"> & { size?: "sm" }) {
  return <input data-size={size} {...props} />;
}
function normalize(values: readonly string[]) {
  return Array.from(new Set(values.map(item => item.trim()).filter(Boolean))).sort();
}
function FreeFilter({ options = ["beta", "alpha", " alpha "] }: { options?: string[] }) {
  const [values, onChange] = useState<string[]>([]);
  return <MultiFilterCombobox Input={Input} normalize={normalize} options={options}
    values={values} onChange={onChange} ariaLabel="제공처" placeholder="검색" />;
}
function focus() {
  const input = screen.getByRole("combobox");
  act(() => input.focus());
  return input;
}

it("후보를 정규화하고 첫 항목·마지막 항목에서 멈추며 선택 후에도 입력을 유지한다", () => {
  render(<FreeFilter />);
  const input = focus();
  const options = screen.getAllByRole("option");
  expect(options).toHaveLength(2);
  expect(input).toHaveAttribute("aria-controls", screen.getByRole("listbox").id);
  expect(input).not.toHaveAttribute("aria-activedescendant");
  for (const key of ["ArrowUp", "ArrowDown", "Home"]) fireEvent.keyDown(input, { key });
  expect(input).toHaveAttribute("aria-activedescendant", options[0]!.id);
  fireEvent.keyDown(input, { key: "End" });
  expect(input).toHaveAttribute("aria-activedescendant", options[1]!.id);
  fireEvent.keyDown(input, { key: "Enter" });
  const remove = screen.getByRole("button", { name: "beta 제거" });
  expect(input).toHaveFocus();
  expect(input).toHaveAttribute("aria-expanded", "false");
  act(() => remove.focus());
  fireEvent.click(remove);
  expect(input).toHaveFocus();
  expect(remove).not.toBeInTheDocument();
});

it("한글 조합 중 Enter는 무시하고 직접 입력·중복 방지·빈칸 삭제를 처리한다", () => {
  render(<FreeFilter options={[]} />);
  const input = focus();
  expect(screen.getByText("선택지가 없습니다.")).toBeVisible();
  expect(input).not.toHaveAttribute("aria-controls");
  fireEvent.change(input, { target: { value: " 서울 " } });
  fireEvent.keyDown(input, { key: "Enter", isComposing: true });
  expect(screen.getByRole("option")).toHaveTextContent("추가: 서울");
  fireEvent.keyDown(input, { key: "Enter" });
  expect(input).toHaveValue("");
  fireEvent.change(input, { target: { value: "서울" } });
  fireEvent.keyDown(input, { key: "Enter" });
  expect(screen.getAllByRole("button", { name: "서울 제거" })).toHaveLength(1);
  fireEvent.change(input, { target: { value: "" } });
  fireEvent.keyDown(input, { key: "Backspace" });
  expect(screen.queryByRole("button")).toBeNull();
});

it("직접 입력은 Escape로 검색어를 잃지 않고 후보를 열두 개로 제한한다", () => {
  render(<FreeFilter options={Array.from({ length: 20 }, (_, i) => "app" + i)} />);
  const input = focus();
  expect(screen.getAllByRole("option")).toHaveLength(12);
  fireEvent.change(input, { target: { value: "APP" } });
  expect(screen.getAllByRole("option")).toHaveLength(13);
  fireEvent.keyDown(input, { key: "ArrowDown" });
  fireEvent.keyDown(input, { key: "Escape" });
  expect(input).not.toHaveAttribute("aria-activedescendant");
  expect(input).toHaveAttribute("aria-expanded", "false");
  expect(input).toHaveValue("APP");
  expect(input).toHaveFocus();
});

it("목록 선택은 상한에서 해제만 허용하고 Escape로 검색어만 지운다", () => {
  const change = vi.fn();
  function Picker() {
    const box = useFilterCombobox({
      id: "region", value: ["A"], onChange: change, maxSelected: 1,
      options: [{ value: "A", label: "서울" }, { value: "B", label: "부산" }],
    });
    return <input {...box.inputProps} />;
  }
  render(<Picker />);
  const input = focus();
  fireEvent.keyDown(input, { key: "ArrowUp" });
  fireEvent.keyDown(input, { key: "Enter" });
  expect(change).not.toHaveBeenCalled();
  fireEvent.keyDown(input, { key: "ArrowDown" });
  fireEvent.keyDown(input, { key: "Enter" });
  expect(change).toHaveBeenCalledWith([]);
  fireEvent.change(input, { target: { value: "부산" } });
  fireEvent.keyDown(input, { key: "Escape" });
  expect(input).toHaveValue("");
  expect(input).toHaveAttribute("aria-expanded", "false");
});

it("폭 320px의 긴 직접 입력 후보는 글자 사이에서 줄을 바꾸고 높이를 늘린다", () => {
  render(<div style={{ width: 320 }}><FreeFilter options={[]} /></div>);
  const input = focus();
  const long = "abcdef".repeat(30);
  fireEvent.change(input, { target: { value: long } });
  const option = screen.getByRole("option");
  expect(option).toHaveClass("min-h-control-sm", "[overflow-wrap:anywhere]");
  expect(option).not.toHaveClass("h-control-sm");
  expect(option).toHaveTextContent(long);
});
