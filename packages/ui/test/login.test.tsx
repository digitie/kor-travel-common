// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { GoogleLogin, RememberMe } from "../src/login";

it("현재 선택을 전달하고 진행 중에는 조작을 막는다", () => {
  const login = vi.fn();
  function Form({ busy }: { busy: boolean }) {
    const [remember, setRemember] = useState(true);
    return <GoogleLogin checked={remember} onChange={setRemember} onLogin={login} disabled={busy} />;
  }
  const { rerender } = render(<Form busy={false} />);
  const checkbox = screen.getByRole("checkbox", { name: "로그인 유지" });
  const button = screen.getByRole("button", { name: "Google로 로그인" });
  expect(checkbox).toBeChecked();
  expect(button).toHaveAttribute("type", "button");
  fireEvent.click(checkbox);
  fireEvent.click(button);
  expect(login).toHaveBeenCalledWith(false);
  rerender(<Form busy />);
  expect(checkbox).toBeDisabled();
  expect(button).toBeDisabled();
  fireEvent.click(button);
  expect(login).toHaveBeenCalledTimes(1);
});

it("서비스별 레이블과 설명을 연결한다", () => {
  render(<><RememberMe checked={false} onChange={vi.fn()} label="Google 로그인 유지"
    describedBy="hint" /><p id="hint">공용 기기에서는 꺼 주세요</p></>);
  expect(screen.getByRole("checkbox", { name: "Google 로그인 유지" }))
    .toHaveAccessibleDescription("공용 기기에서는 꺼 주세요");
});
