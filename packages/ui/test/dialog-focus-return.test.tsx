// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { useRef, useState } from "react";
import { render, renderHook, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogTitle } from "../src/alert-dialog.js";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "../src/dialog.js";
import { useDialogFocusReturn } from "../src/dialog-focus-return.js";

function Panels({ removeOpener = false }: { removeOpener?: boolean }) {
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const outer = useDialogFocusReturn({ initialFocus: input, fallbackFocus: () => document.querySelector("main") });
  const inner = useDialogFocusReturn();
  return <main tabIndex={-1}>
    {!(removeOpener && open) && <button onClick={() => setOpen(true)}>열기</button>}
    {open && <Dialog open onOpenChange={setOpen}>
      <DialogContent {...outer}>
        <DialogTitle>편집</DialogTitle>
        <DialogDescription>입력 후 확인하세요.</DialogDescription>
        <button onClick={() => setConfirm(true)}>확인</button>
        <input aria-label="이름" ref={input} />
        {confirm && <AlertDialog open onOpenChange={setConfirm}>
          <AlertDialogContent {...inner}>
            <AlertDialogTitle>저장</AlertDialogTitle>
            <AlertDialogDescription>저장할까요?</AlertDialogDescription>
            <AlertDialogCancel>취소</AlertDialogCancel>
          </AlertDialogContent>
        </AlertDialog>}
      </DialogContent>
    </Dialog>}
  </main>;
}

it("중첩된 확인 창을 닫고 Escape로 편집 창을 닫으면 각 호출 버튼으로 차례로 복귀한다", async () => {
  const user = userEvent.setup();
  render(<Panels />);
  const opener = screen.getByRole("button", { name: "열기" });
  await user.click(opener);
  expect(screen.getByRole("textbox")).toHaveFocus();
  const confirm = screen.getByRole("button", { name: "확인" });
  await user.click(confirm);
  const cancel = screen.getByRole("button", { name: "취소" });
  expect(cancel).toHaveFocus();
  await user.click(cancel);
  await waitFor(() => expect(confirm).toHaveFocus());
  await user.keyboard("{Escape}");
  await waitFor(() => expect(opener).toHaveFocus());
});

it("호출 버튼이 사라져도 닫을 때 본문으로 복귀한다", async () => {
  const user = userEvent.setup();
  render(<Panels removeOpener />);
  const main = screen.getByRole("main");
  await user.click(screen.getByRole("button", { name: "열기" }));
  expect(screen.getByRole("textbox")).toHaveFocus();
  await user.keyboard("{Escape}");
  await waitFor(() => expect(main).toHaveFocus());
});

function targets() {
  render(<><button>시작</button><button>종료</button><button>다른 창</button></>);
  const opener = screen.getByText("시작");
  const target = screen.getByText("종료");
  const other = screen.getByText("다른 창");
  opener.focus();
  return { opener, target, other };
}

function event() {
  return new Event("focus", { cancelable: true });
}

it("명시한 복귀 대상이 우선이며 비활성화되면 이전 버튼으로 복귀한다", () => {
  const { opener, target } = targets();
  const { result } = renderHook(() => useDialogFocusReturn({ finalFocus: { current: target } }));
  result.current.onOpenAutoFocus(event());
  opener.blur();
  result.current.onCloseAutoFocus(event());
  expect(target).toHaveFocus();
  opener.focus();
  result.current.onOpenAutoFocus(event());
  opener.blur();
  target.setAttribute("disabled", "");
  result.current.onCloseAutoFocus(event());
  expect(opener).toHaveFocus();
});

it("소비자가 기본 동작을 취소한 경우 열림과 닫힘 모두 그대로 존중한다", () => {
  const { opener, target } = targets();
  const cancel = vi.fn((e: Event) => e.preventDefault());
  const { result } = renderHook(() => useDialogFocusReturn({
    initialFocus: { current: target }, finalFocus: { current: target },
    onOpenAutoFocus: cancel, onCloseAutoFocus: cancel,
  }));
  result.current.onOpenAutoFocus(event());
  expect(opener).toHaveFocus();
  opener.blur();
  result.current.onCloseAutoFocus(event());
  expect(cancel).toHaveBeenCalledTimes(2);
  expect(document.body).toHaveFocus();
});

it("다른 창이 이미 받은 초점을 빼앗지 않고 복귀할 곳이 없으면 기본 동작을 허용한다", () => {
  const { opener, target, other } = targets();
  const { result } = renderHook(() => useDialogFocusReturn({ finalFocus: { current: target } }));
  result.current.onOpenAutoFocus(event());
  other.focus();
  result.current.onCloseAutoFocus(event());
  expect(other).toHaveFocus();
  opener.focus();
  result.current.onOpenAutoFocus(event());
  opener.blur();
  opener.setAttribute("inert", "");
  target.hidden = true;
  const close = event();
  result.current.onCloseAutoFocus(close);
  expect(close.defaultPrevented).toBe(false);
});
