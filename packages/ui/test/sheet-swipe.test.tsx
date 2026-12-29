// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment jsdom
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { DetailSheet, DetailSheetBody, DetailSheetHandle } from "../src/detail-sheet";
import { useDetailSheetSwipe, useSheetSwipe } from "../src/sheet-swipe";

let frames = new Map<number, FrameRequestCallback>();
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  frames = new Map();
  let next = 0;
  vi.stubGlobal("requestAnimationFrame", (run: FrameRequestCallback) => { frames.set(next += 1, run); return next; });
  vi.stubGlobal("cancelAnimationFrame", (id: number) => { frames.delete(id); });
  vi.stubGlobal("matchMedia", () => Object.assign(new EventTarget(), { matches: false }));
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

function detail() {
  const onClose = vi.fn();
  const onExpandedChange = vi.fn();
  const fullHeight = vi.fn(() => 700);
  function Panel({ enabled, contentKey = "A" }: { enabled: boolean; contentKey?: string }) {
    const swipe = useDetailSheetSwipe({ enabled, contentKey, expanded: false, onClose, onExpandedChange, fullHeight });
    return <DetailSheet open {...swipe} aria-label="장소">
      <DetailSheetHandle data-sheet-grab="" />
      <DetailSheetBody>본문</DetailSheetBody>
    </DetailSheet>;
  }
  const view = render(<Panel enabled />);
  const sheet = screen.getByRole("dialog");
  Object.defineProperty(sheet, "offsetHeight", { value: 400 });
  return {
    sheet, onClose, onExpandedChange, fullHeight,
    handle: screen.getByRole("button", { name: "상세 크게 보기" }),
    body: screen.getByText("본문"),
    select: (contentKey: string) => view.rerender(<Panel enabled contentKey={contentKey} />),
    rotate: () => view.rerender(<Panel enabled={false} />),
  };
}

it.each([150, -150])("손잡이의 포인터와 터치가 함께 끝나도 한 번만 바꾼다 (거리 %i)", distance => {
  const { sheet, handle, onClose, onExpandedChange, fullHeight } = detail();
  const at = (clientY: number) => ({ pointerId: 1, isPrimary: true, button: 0, clientY });
  fireEvent.pointerDown(handle, at(300));
  touch(handle, "touchstart", 300);
  fireEvent.pointerMove(window, at(300 + distance));
  expect(sheet).toHaveAttribute("data-dragging");
  touch(handle, "touchmove", 300 + distance);
  fireEvent.pointerUp(window, at(300 + distance));
  expect(onClose).not.toHaveBeenCalled();
  expect(onExpandedChange).not.toHaveBeenCalled();
  touch(handle, "touchend");
  act(() => vi.advanceTimersByTime(200));
  expect(onClose).toHaveBeenCalledTimes(distance > 0 ? 1 : 0);
  expect(onExpandedChange.mock.calls).toEqual(distance < 0 ? [[true]] : []);
  if (distance < 0) expect(fullHeight).toHaveBeenCalledWith(sheet);
});

it("본문 중간의 스크롤은 그대로 두고 맨 위에서 아래로 밀면 닫는다", () => {
  const { body, onClose } = detail();
  for (const top of [50, 0]) {
    body.scrollTop = top;
    touch(body, "touchstart", 0);
    expect(touch(body, "touchmove", 160)).toBe(top > 0);
    touch(body, "touchend");
    act(() => vi.advanceTimersByTime(200));
    expect(onClose).toHaveBeenCalledTimes(top > 0 ? 0 : 1);
  }
});

it("회전으로 밀기가 꺼지면 취소하고 손을 뗀 뒤에는 키보드로 펼칠 수 있다", () => {
  const { body, sheet, handle, rotate, onClose, onExpandedChange } = detail();
  touch(body, "touchstart", 0);
  touch(body, "touchmove", 160);
  rotate();
  expect(sheet.style.transform).toBe("");
  touch(body, "touchcancel");
  act(() => vi.advanceTimersByTime(200));
  expect(onClose).not.toHaveBeenCalled();
  fireEvent.click(handle, { detail: 0 });
  expect(onExpandedChange.mock.calls).toEqual([[true]]);
});

it.each([160, -160])("A를 밀고 180ms 안에 B를 고르면 B가 닫히거나 펼쳐지지 않는다 (거리 %i)", distance => {
  const { sheet, body, onClose, onExpandedChange, select } = detail();
  touch(body, "touchstart", 200);
  touch(body, "touchmove", 200 + distance);
  touch(body, "touchend");
  act(() => vi.advanceTimersByTime(179));
  select("B");
  act(() => vi.advanceTimersByTime(200));
  expect(onClose).not.toHaveBeenCalled();
  expect(onExpandedChange).not.toHaveBeenCalled();
  expect(sheet.style.cssText).toBe("");
  // 같은 B의 자료만 갱신될 때에는 손짓을 유지한다.
  touch(body, "touchstart", 0);
  touch(body, "touchmove", 160);
  touch(body, "touchend");
  select("B");
  act(() => vi.advanceTimersByTime(180));
  expect(onClose).toHaveBeenCalledOnce();
});

it("손잡이를 미는 도중 상세가 바뀌면 이전 터치와 포인터를 취소한다", () => {
  const { sheet, handle, onClose, onExpandedChange, select } = detail();
  const at = (clientY: number) => ({ pointerId: 1, isPrimary: true, button: 0, clientY });
  fireEvent.pointerDown(handle, at(0));
  touch(handle, "touchstart", 0);
  fireEvent.pointerMove(window, at(160));
  touch(handle, "touchmove", 160);
  expect(sheet).toHaveAttribute("data-dragging");
  select("B");
  expect(sheet).not.toHaveAttribute("data-dragging");
  expect(sheet.style.cssText).toBe("");
  fireEvent.click(handle, { detail: 0 });
  expect(onExpandedChange.mock.calls).toEqual([[true]]);
  touch(handle, "touchend");
  fireEvent.pointerUp(window, at(160));
  act(() => vi.advanceTimersByTime(200));
  expect(onClose).not.toHaveBeenCalled();
});
