// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ConfirmAction } from "../src/ops-confirm";

function confirmButton() {
  return screen.getByRole("alertdialog").querySelector<HTMLButtonElement>('button[data-slot="alert-dialog-action"]')!;
}

describe("동작 확인 단계", () => {
  it("tier 0은 대화 없이 바로 실행한다", () => {
    const confirm = vi.fn();
    render(<ConfirmAction tier={0} label="확인 표시" onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "확인 표시" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(confirm).toHaveBeenCalledWith({ reason: null, confirm_text: null });
  });

  it("tier 1은 확인 대화를 거친다", () => {
    const confirm = vi.fn();
    render(<ConfirmAction tier={1} label="재실행" description="실패 run 전체를 다시 실행합니다." onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "재실행" }));
    expect(screen.getByRole("alertdialog").textContent).toContain("실패 run 전체를 다시 실행합니다.");
    expect(confirm).not.toHaveBeenCalled();
    fireEvent.click(confirmButton());
    expect(confirm).toHaveBeenCalledWith({ reason: null, confirm_text: null });
  });

  it("tier 2는 공백을 뺀 사유 5자 이상이어야 실행 버튼이 켜진다", () => {
    const confirm = vi.fn();
    render(<ConfirmAction tier={2} label="실행 취소" onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "실행 취소" }));
    const reason = screen.getByLabelText(/사유/);
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(reason, { target: { value: "  abcd    " } });
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(reason, { target: { value: "  상위 복구 확인  " } });
    expect(confirmButton()).toBeEnabled();
    fireEvent.click(confirmButton());
    expect(confirm).toHaveBeenCalledWith({ reason: "상위 복구 확인", confirm_text: null });
  });

  it("tier 3은 사유(5자 이상)와 정확한 문구를 모두 요구하고 복사 버튼이 없다", () => {
    const confirm = vi.fn();
    render(<ConfirmAction tier={3} confirmPhrase="5f0c1a2b" label="강제 종료" onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "강제 종료" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog.querySelector('[data-slot="ops-confirm-phrase"]')?.textContent).toBe("5f0c1a2b");
    expect(screen.queryByRole("button", { name: /복사/ })).toBeNull();
    const input = screen.getByLabelText("확인 문구");
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(input, { target: { value: "5f0c1a2" } });
    expect(confirmButton()).toBeDisabled();
    expect(dialog.textContent).toContain("문구가 일치하지 않습니다.");
    fireEvent.change(input, { target: { value: "5F0C1A2B" } });
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(input, { target: { value: "5f0c1a2b" } });
    expect(confirmButton()).toBeDisabled();
    const reason = screen.getByLabelText(/사유/);
    fireEvent.change(reason, { target: { value: " 짧음 " } });
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(reason, { target: { value: "  CANCELING 정체 확인  " } });
    expect(confirmButton()).toBeEnabled();
    fireEvent.change(input, { target: { value: "5f0c1a2" } });
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(input, { target: { value: "5f0c1a2b" } });
    expect(confirmButton()).toBeEnabled();
    fireEvent.click(confirmButton());
    expect(confirm).toHaveBeenCalledWith({ reason: "CANCELING 정체 확인", confirm_text: "5f0c1a2b" });
  });

  it("tier 3인데 서버가 문구를 주지 않으면 실행할 수 없다", () => {
    render(<ConfirmAction tier={3} label="강제 종료" onConfirm={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "강제 종료" }));
    expect(confirmButton()).toBeDisabled();
    expect(screen.getByRole("alertdialog").textContent).toContain("확인 문구가 없어 실행할 수 없습니다.");
  });

  it("사유 길이는 Python처럼 공백을 자른 뒤 code point로 센다", () => {
    const confirm = vi.fn();
    render(<ConfirmAction tier={2} label="실행 취소" onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "실행 취소" }));
    const reason = screen.getByLabelText(/사유/);
    fireEvent.change(reason, { target: { value: "😀😀😀😀" } });
    expect(confirmButton()).toBeDisabled();
    const ideographicSpace = String.fromCharCode(0x3000);
    fireEvent.change(reason, { target: { value: `${ideographicSpace}abcd${ideographicSpace}` } });
    expect(confirmButton()).toBeDisabled();
    fireEvent.change(reason, { target: { value: `${ideographicSpace}😀😀😀😀😀${ideographicSpace}` } });
    expect(confirmButton()).toBeEnabled();
    fireEvent.click(confirmButton());
    expect(confirm).toHaveBeenCalledWith({ reason: "😀😀😀😀😀", confirm_text: null });
  });

  it("대화를 닫으면 입력이 지워진다", () => {
    render(<ConfirmAction tier={2} label="실행 취소" onConfirm={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "실행 취소" }));
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "충분히 긴 사유" } });
    fireEvent.click(screen.getByRole("button", { name: "닫기" }));
    fireEvent.click(screen.getByRole("button", { name: "실행 취소" }));
    expect(screen.getByLabelText(/사유/)).toHaveValue("");
  });
});
