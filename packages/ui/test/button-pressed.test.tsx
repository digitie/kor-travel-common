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
const PRESSED = [
  "aria-pressed:border-primary", "aria-pressed:bg-accent", "aria-pressed:text-accent-foreground",
  // 색만이 아닌 굵기 단서(inset 1px → 테두리 2px, layout 변화 없음)
  "aria-pressed:shadow-[inset_0_0_0_1px_var(--primary)]",
  // hover 반응(지도 종류 필터와 같은 brand-hover)
  "aria-pressed:hover:border-kt-brand-hover", "aria-pressed:hover:text-kt-brand-hover",
  // dark:border-input·dark:bg-input/30이 눌림을 덮지 않게
  "dark:aria-pressed:border-primary", "dark:aria-pressed:bg-accent", "dark:aria-pressed:hover:border-kt-brand-hover",
  // forced-colors에서 켜짐 배경이 사라지지 않게 시스템 색으로
  "forced-colors:aria-pressed:forced-color-adjust-none", "forced-colors:aria-pressed:bg-[color:Highlight]!",
  "forced-colors:aria-pressed:text-[color:HighlightText]!", "forced-colors:aria-pressed:border-[color:Highlight]!",
  // forced-color-adjust: none이 고정한 포커스 outline을 시스템 색으로
  "forced-colors:aria-pressed:focus-visible:outline-[color:CanvasText]!",
];

it("outline·ghost는 aria-pressed 켜짐에 테두리 굵기·accent 색·hover·forced-colors 표시를 준다", () => {
  for (const variant of ["outline", "ghost"] as const) {
    const classes = buttonVariants({ variant }).split(/\s+/);
    expect(classes).toEqual(expect.arrayContaining(PRESSED));
    // 눌림 표시는 토큰 변수와 시스템 색만 쓴다(hex·임의 색 함수 없음).
    expect(classes.filter(name => name.includes("aria-pressed:") && /#|oklch|rgb|hsl/.test(name))).toEqual([]);
    // aria-pressed="mixed"는 꾸미지 않는다(aria-pressed: variant는 "true"만 맞춘다).
    expect(classes.filter(name => name.includes("aria-[pressed=mixed]"))).toEqual([]);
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

it("연한 위험 단추는 바탕 농도를 유지하고 테두리로 올림과 누름을 알린다", () => {
  const classes = buttonVariants({ variant: "destructive" }).split(/\s+/);
  expect(classes).toEqual(expect.arrayContaining([
    "bg-destructive/10", "text-destructive", "hover:border-current", "active:border-current",
  ]));
  expect(classes.filter(name => /^(?:dark:|hover:|active:).*bg-destructive/.test(name))).toEqual([]);
});
