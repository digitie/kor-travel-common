// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { expect, it } from "vitest";
import { Button } from "../src/button.js";
import { buttonVariants } from "../src/button-variants.js";
import { DagsterLogControls } from "../src/dagster-workbench.js";

// issue #103: outline·ghost 토글(aria-pressed)의 켜짐이 꺼짐과 같아 보였다. 실제 색 대비는
// smoke/pressed-browser.spec.ts가 light·dark에서 잰다. 여기서는 토큰 기반 class 계약만 고정한다.
const PRESSED = ["aria-pressed:border-primary", "aria-pressed:bg-accent", "aria-pressed:text-accent-foreground", "dark:aria-pressed:bg-accent"];

it("outline·ghost는 aria-pressed 켜짐에 primary 테두리·accent 배경·글자를 준다", () => {
  for (const variant of ["outline", "ghost"] as const) {
    expect(buttonVariants({ variant }).split(/\s+/)).toEqual(expect.arrayContaining(PRESSED));
  }
  // outline은 dark에서 dark:border-input이 aria-pressed 테두리를 이기지 않게 dark 쪽도 둔다.
  expect(buttonVariants({ variant: "outline" }).split(/\s+/)).toContain("dark:aria-pressed:border-primary");
  // 눌림 표시는 색 토큰만 쓴다(임의 색·hex 없음).
  for (const variant of ["outline", "ghost"] as const) {
    expect(buttonVariants({ variant }).split(/\s+/).filter(name => name.includes("aria-pressed:") && /\[|#/.test(name))).toEqual([]);
  }
});

it("토글이 아닌 variant에는 눌림 스타일을 더하지 않는다", () => {
  for (const variant of ["default", "secondary", "destructive", "destructive-solid", "link"] as const) {
    expect(buttonVariants({ variant }).split(/\s+/).filter(name => name.includes("aria-pressed:"))).toEqual([]);
  }
});

it("DagsterLogControls 오류 로그 토글은 눌림 스타일이 있는 outline이고 aria-pressed를 바꾼다", () => {
  function Harness() {
    const [errorsOnly, setErrorsOnly] = useState(false);
    return <DagsterLogControls errorsOnly={errorsOnly} onFilter={setErrorsOnly} />;
  }
  render(<Harness />);
  const toggle = screen.getByRole("button", { name: "오류 로그만 보기" });
  expect(toggle).toHaveAttribute("aria-pressed", "false");
  expect(toggle).toHaveClass(...PRESSED);
  fireEvent.click(toggle);
  expect(toggle).toHaveAttribute("aria-pressed", "true");
  render(<Button variant="ghost" aria-pressed>켜짐</Button>);
  expect(screen.getByRole("button", { name: "켜짐" })).toHaveClass("aria-pressed:bg-accent");
});
