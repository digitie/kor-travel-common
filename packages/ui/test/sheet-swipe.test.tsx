// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment jsdom
import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useSheetSwipe } from "../src/sheet-swipe";

let frames = new Map<number, FrameRequestCallback>();
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  frames = new Map();
  let next = 0;
  vi.stubGlobal("requestAnimationFrame", (run: FrameRequestCallback) => { frames.set(next += 1, run); return next; });
  vi.stubGlobal("cancelAnimationFrame", (id: number) => { frames.delete(id); });
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); document.body.replaceChildren(); });

const paint = () => { const now = [...frames.values()]; frames.clear(); now.forEach(run => run(0)); };
function touch(sheet: HTMLElement, type: string, y?: number) {
  const touches = y === undefined ? [] : [{ clientX: 0, clientY: y }];
  return sheet.dispatchEvent(Object.assign(new Event(type, { bubbles: true, cancelable: true }), { touches }));
}

it("손을 뗀 뒤 한 프레임 안에 다시 밀어도 앞 손짓의 정리가 새 자리를 지우지 않는다", () => {
  const sheet = document.body.appendChild(document.createElement("section"));
  sheet.dataset.sheetGrab = "";
  Object.defineProperty(sheet, "offsetHeight", { value: 400 });
  const onClose = vi.fn();
  const { unmount } = renderHook(() => useSheetSwipe({ sheet, scrollSelector: "p", enabled: true, onClose }));
  touch(sheet, "touchstart", 0);
  touch(sheet, "touchmove", 20);
  touch(sheet, "touchend");
  vi.advanceTimersByTime(200);
  expect(frames.size).toBe(1);
  touch(sheet, "touchstart", 0);
  touch(sheet, "touchmove", 60);
  paint();
  expect(sheet.style.transform).toBe("translateY(60px)");
  // 놓으면 전처럼 값을 모두 지운다.
  touch(sheet, "touchmove", 20);
  touch(sheet, "touchend");
  vi.advanceTimersByTime(200);
  paint();
  expect(sheet.style.cssText).toBe("");
  expect(onClose).not.toHaveBeenCalled();
  touch(sheet, "touchstart", 0);
  touch(sheet, "touchmove", 20);
  touch(sheet, "touchend");
  vi.advanceTimersByTime(200);
  unmount();
  expect(frames.size).toBe(0);
});

it("머리의 단추를 누르다 조금 흔들린 손짓은 가져가지 않는다", () => {
  const sheet = document.body.appendChild(document.createElement("section"));
  sheet.innerHTML = '<header data-sheet-grab><h2>제목</h2><button><i></i></button></header>';
  Object.defineProperty(sheet, "offsetHeight", { value: 400 });
  renderHook(() => useSheetSwipe({ sheet, scrollSelector: "p", enabled: true, onClose: vi.fn() }));
  /** 브라우저의 누르기를 막았는지. */
  const taken = (selector: string, distance: number) => {
    const target = sheet.querySelector<HTMLElement>(selector)!;
    touch(target, "touchstart", 0);
    const kept = touch(target, "touchmove", distance);
    touch(target, "touchend");
    return !kept;
  };
  expect(taken("i", 9)).toBe(false);
  expect(taken("i", 14)).toBe(false);
  expect(taken("i", 15)).toBe(true);
  expect(taken("h2", 9)).toBe(true);
});
