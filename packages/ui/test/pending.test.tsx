// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { AlertDialog, AlertDialogAction, AlertDialogContent, AlertDialogTitle } from "../src/alert-dialog.js";
import { Button } from "../src/button.js";
import { Checkbox } from "../src/checkbox.js";
import { NativeSelect } from "../src/native-select.js";
import { pendingFormProps, pendingProps, useSingleRun } from "../src/pending.js";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../src/select.js";
import { Switch } from "../src/switch.js";

it("처리 중인 제출 단추는 누르기와 입력 칸의 Enter를 모두 막고 초점을 지킨다", async () => {
  const submit = vi.fn((event: React.FormEvent) => event.preventDefault());
  const form = (busy: boolean) => <form onSubmit={submit}><input aria-label="이름" /><Button type="submit" loading={busy}>저장</Button></form>;
  const view = render(form(false));
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("이름"), "가{Enter}");
  expect(submit).toHaveBeenCalledTimes(1);
  const button = screen.getByRole("button", { name: "저장" });
  button.focus();
  view.rerender(form(true));
  expect(button).toHaveFocus();
  expect(button).not.toBeDisabled();
  await user.click(button);
  await user.keyboard("{Enter} ");
  await user.type(screen.getByLabelText("이름"), "나{Enter}");
  expect(submit).toHaveBeenCalledTimes(1);
});

it("처리 중에는 asChild 자식과 안쪽 요소의 처리도 실행하지 않는다", () => {
  const child = vi.fn();
  const inner = vi.fn();
  render(<><Button loading asChild><a href="#x" onClick={child}>내려받기</a></Button>
    <Button loading><span onClick={inner}>실행</span></Button></>);
  expect(fireEvent.click(screen.getByRole("link", { name: "내려받기" }))).toBe(false);
  fireEvent.click(screen.getByText("실행"));
  expect(child).not.toHaveBeenCalled();
  expect(inner).not.toHaveBeenCalled();
});

it("앱이 직접 만든 단추와 폼도 막는다. requestSubmit도 통과하지 않는다", async () => {
  const click = vi.fn();
  const submit = vi.fn((event: React.FormEvent) => event.preventDefault());
  const form = (busy: boolean) => <form data-testid="form" onSubmit={submit} {...pendingFormProps(busy)}>
    <button type="button" onClick={click} {...pendingProps(busy)}>지우기</button></form>;
  const view = render(form(true));
  const target = screen.getByTestId<HTMLFormElement>("form");
  await userEvent.click(screen.getByRole("button", { name: "지우기" }));
  act(() => target.requestSubmit());
  expect(click).not.toHaveBeenCalled();
  expect(submit).not.toHaveBeenCalled();
  view.rerender(form(false));
  await userEvent.click(screen.getByRole("button", { name: "지우기" }));
  act(() => target.requestSubmit());
  expect(click).toHaveBeenCalledTimes(1);
  expect(submit).toHaveBeenCalledTimes(1);
});

it("확인 창의 실행 단추는 처리 중에 다시 실행하거나 창을 닫지 않는다", async () => {
  const run = vi.fn();
  const change = vi.fn();
  render(<AlertDialog open onOpenChange={change}><AlertDialogContent aria-describedby={undefined}><AlertDialogTitle>지울까요?</AlertDialogTitle>
    <AlertDialogAction loading onClick={run}>삭제</AlertDialogAction></AlertDialogContent></AlertDialog>);
  const action = screen.getByRole("button", { name: "삭제" });
  expect(action).toHaveAttribute("aria-busy", "true");
  await userEvent.click(action);
  expect(run).not.toHaveBeenCalled();
  expect(change).not.toHaveBeenCalled();
});

it("켜고 끄는 칸은 저장하는 동안 바뀌지 않고 초점을 지킨다", async () => {
  const change = vi.fn();
  const fields = (busy: boolean) => <><label htmlFor="s">켜기</label><Switch id="s" loading={busy} onCheckedChange={change} />
    <Checkbox aria-label="고르기" loading={busy} onCheckedChange={change} /></>;
  const view = render(fields(false));
  const toggle = screen.getByRole("switch");
  toggle.focus();
  view.rerender(fields(true));
  expect(toggle).toHaveFocus();
  await userEvent.keyboard(" ");
  await userEvent.click(screen.getByText("켜기"));
  await userEvent.click(screen.getByRole("checkbox"));
  expect(change).not.toHaveBeenCalled();
  view.rerender(fields(false));
  await userEvent.click(toggle);
  expect(change).toHaveBeenCalledTimes(1);
});

it("고르는 칸은 저장하는 동안 열리거나 바뀌지 않는다", async () => {
  const change = vi.fn();
  render(<><NativeSelect aria-label="간격" loading value="a" onChange={change}><option value="a">1시간</option><option value="b">2시간</option></NativeSelect>
    <Select value="a" onValueChange={change}><SelectTrigger loading aria-label="상태"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="a">전체</SelectItem></SelectContent></Select></>);
  const native = screen.getByLabelText<HTMLSelectElement>("간격");
  expect(fireEvent.mouseDown(native)).toBe(false);
  fireEvent.change(native, { target: { value: "b" } });
  expect(native.value).toBe("a");
  const trigger = screen.getByRole("combobox", { name: "상태" });
  trigger.focus();
  await userEvent.keyboard("{Enter}{ArrowDown}");
  fireEvent.pointerDown(trigger, { button: 0, ctrlKey: false, pointerType: "mouse" });
  fireEvent.click(trigger);
  expect(trigger).toHaveAttribute("aria-expanded", "false");
  expect(trigger).toHaveFocus();
  await userEvent.tab();
  expect(trigger).not.toHaveFocus();
  expect(change).not.toHaveBeenCalled();
});

it("화면이 진행 중으로 바뀌기 전에 들어온 두 번째 실행도 막고, 실패하면 다시 실행할 수 있다", async () => {
  let fail!: (error: Error) => void;
  const run = vi.fn(() => new Promise<void>((_, reject) => { fail = reject; }));
  let start!: () => Promise<void | undefined>;
  function Case() {
    const [go, busy] = useSingleRun(run);
    start = go;
    return <Button loading={busy}>실행</Button>;
  }
  render(<Case />);
  let first!: Promise<unknown>;
  await act(async () => { first = start().catch((error: Error) => error.message); await start(); });
  expect(run).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("button")).toHaveAttribute("aria-busy", "true");
  await act(async () => { fail(new Error("끊김")); await first; });
  await expect(first).resolves.toBe("끊김");
  expect(screen.getByRole("button")).not.toHaveAttribute("aria-busy");
  await act(async () => { void start(); });
  expect(run).toHaveBeenCalledTimes(2);
});

it("저장하는 동안 브라우저의 단축키는 남기고, 목록을 여는 키는 함께 눌러도 막는다", () => {
  render(<NativeSelect aria-label="지역" loading value="a" onChange={() => {}}><option value="a">가</option></NativeSelect>);
  const field = screen.getByLabelText("지역");
  const passes = (init: KeyboardEventInit) => fireEvent.keyDown(field, init);
  expect([{ key: "F5" }, { key: "F4", altKey: true }, { key: "r", ctrlKey: true }, { key: "ArrowLeft", altKey: true }, { key: "Tab" }].map(passes)).toEqual([true, true, true, true, true]);
  expect([{ key: "a" }, { key: "F4" }, { key: "ArrowDown", altKey: true }, { key: "Enter", ctrlKey: true }].map(passes)).toEqual([false, false, false, false]);
});
