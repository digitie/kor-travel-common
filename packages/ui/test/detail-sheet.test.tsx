// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { createRef, StrictMode, useRef, useState, type CSSProperties } from "react";
import { afterEach, expect, it, vi } from "vitest";
import {
  DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHandle, DetailSheetHeader, DetailSheetTitle, type DetailSheetProps,
} from "../src/detail-sheet";

function media(docked: boolean) {
  const listeners = new Set<() => void>();
  const query = { matches: docked, addEventListener: (_: string, run: () => void) => listeners.add(run), removeEventListener: (_: string, run: () => void) => listeners.delete(run) };
  vi.stubGlobal("matchMedia", vi.fn(() => query));
  return (matches: boolean) => act(() => { query.matches = matches; listeners.forEach(run => run()); });
}
afterEach(() => vi.unstubAllGlobals());
const pause = () => act(() => new Promise<void>(resolve => setTimeout(resolve, 60)));

function Map({ keep, ...props }: Partial<DetailSheetProps> & { keep?: boolean }) {
  const [place, setPlace] = useState<string>();
  const marker = useRef<HTMLDivElement>(null);
  return <>
    <button onClick={() => setPlace("서울역")}>서울역</button>
    <button onClick={() => setPlace("부산역")}>부산역</button>
    <div ref={marker} tabIndex={-1} onPointerUp={() => setPlace("지도")}>지도 바탕</div>
    <input aria-label="검색" />
    <DetailSheet open={Boolean(place)} contentKey={place} onClose={() => { if (!keep) setPlace(undefined); }} {...props}>
      <DetailSheetHandle />
      <DetailSheetHeader><DetailSheetTitle>{place}</DetailSheetTitle><button key={place} onClick={() => setPlace("대전역")}>대전역</button><DetailSheetClose /></DetailSheetHeader>
      <DetailSheetBody data-testid="body">내용</DetailSheetBody>
    </DetailSheet>
  </>;
}
const sheet = () => screen.queryByRole("dialog");
const press = (name: string) => { const button = screen.getByRole("button", { name }); button.focus(); fireEvent.click(button); };

it("좁은 화면은 요약 높이로 열고 손잡이 버튼이 상태를 알린다", () => {
  media(false);
  const change = vi.fn();
  render(<StrictMode><Map onExpandedChange={change} /></StrictMode>);
  press("서울역");
  expect(screen.getByRole("dialog", { name: "서울역" })).toHaveFocus();
  expect(sheet()).toHaveAttribute("data-docked", "false");
  expect(sheet()).not.toHaveAttribute("aria-modal");
  const handle = screen.getByRole("button", { name: "상세 크게 보기" });
  expect(handle).toHaveAttribute("aria-expanded", "false");
  expect(handle).toHaveAttribute("aria-controls", screen.getByTestId("body").id);
  fireEvent.click(handle);
  expect(screen.getByRole("button", { name: "상세 줄이기" })).toHaveAttribute("aria-expanded", "true");
  expect(sheet()).toHaveAttribute("data-expanded", "true");
  expect(change.mock.calls).toEqual([[true]]);
  // 다시 열면 요약 높이부터다.
  press("닫기");
  press("부산역");
  expect(sheet()).toHaveAttribute("data-expanded", "false");
});

it("넓은 화면은 손잡이 없이 전체 내용을 보이고 폭이 바뀌면 틀만 바뀐다", async () => {
  const resize = media(true);
  render(<Map defaultExpanded />);
  press("서울역");
  expect(sheet()).toHaveAttribute("data-docked", "true");
  expect(sheet()).toHaveAttribute("data-expanded", "true");
  expect(screen.queryByRole("button", { name: /상세/ })).toBeNull();
  resize(false);
  expect(screen.getByRole("button", { name: "상세 줄이기" })).toBeVisible();
  await pause();
  fireEvent.keyDown(document.body, { key: "Escape" });
  expect(sheet()).toHaveAttribute("data-expanded", "false");
  fireEvent.keyDown(document.body, { key: "Escape" });
  expect(sheet()).toBeNull();
});

it("넓은 화면에서 전체 높이로 열어도 뒤로 가기 한 번에 닫힌다", async () => {
  media(true);
  render(<Map defaultExpanded />);
  press("서울역");
  await pause();
  expect(history.state.ktBack.above).toBe(1);
  act(() => history.back());
  await pause();
  expect(sheet()).toBeNull();
  await pause();
});

it("초점은 연 곳으로 돌아가고, 안에서 대상을 바꿔도 처음 연 곳을 기억한다", async () => {
  media(true);
  render(<StrictMode><Map /></StrictMode>);
  press("서울역");
  screen.getByTestId("body").scrollTop = 50;
  press("대전역");
  expect(screen.getByRole("dialog", { name: "대전역" })).toHaveFocus();
  expect(screen.getByTestId("body").scrollTop).toBe(0);
  press("닫기");
  await pause();
  expect(screen.getByRole("button", { name: "서울역" })).toHaveFocus();
  press("서울역");
  press("부산역");
  press("닫기");
  await pause();
  expect(screen.getByRole("button", { name: "부산역" })).toHaveFocus();
});

it("닫을 때 사용자가 다른 곳을 쓰고 있으면 초점을 옮기지 않고, 연 요소가 없으면 지정한 곳으로 보낸다", async () => {
  media(true);
  function Marker() {
    const [open, setOpen] = useState(false);
    const map = useRef<HTMLDivElement>(null);
    return <><div ref={map} tabIndex={-1}>지도</div><input aria-label="검색" />
      <button onClick={() => setOpen(!open)}>전환</button>
      <DetailSheet open={open} onClose={() => setOpen(false)} finalFocus={map} aria-label="장소">내용</DetailSheet></>;
  }
  render(<Marker />);
  fireEvent.click(screen.getByRole("button", { name: "전환" }));
  screen.getByRole("textbox", { name: "검색" }).focus();
  fireEvent.click(screen.getByRole("button", { name: "전환" }));
  await pause();
  expect(screen.getByRole("textbox", { name: "검색" })).toHaveFocus();
  screen.getByRole("textbox", { name: "검색" }).blur();
  fireEvent.click(screen.getByRole("button", { name: "전환" }));
  expect(screen.getByRole("dialog", { name: "장소" })).toHaveFocus();
  fireEvent.keyDown(document.activeElement!, { key: "Escape" });
  await pause();
  expect(screen.getByText("지도")).toHaveFocus();
});

it("패널 밖 입력칸, 조합 중인 글자, 이미 처리한 Escape는 상세를 닫지 않는다", () => {
  media(true);
  render(<Map />);
  press("서울역");
  fireEvent.keyDown(screen.getByRole("textbox", { name: "검색" }), { key: "Escape" });
  fireEvent.keyDown(sheet()!, { key: "Escape", isComposing: true });
  const handled = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
  handled.preventDefault();
  sheet()!.dispatchEvent(handled);
  expect(sheet()).toBeVisible();
  fireEvent.keyDown(screen.getByRole("button", { name: "대전역" }), { key: "Escape" });
  expect(sheet()).toBeNull();
});

it("끌기는 한 단계씩 바꾸고, 조금 끌거나 취소하면 높이를 되돌린다", () => {
  media(false);
  render(<Map keep />);
  press("서울역");
  const header = screen.getByText("서울역", { selector: "h2" });
  function drag(distance: number, { end = "pointerUp" as "pointerUp" | "pointerCancel", fast = false } = {}) {
    const at = (clientY: number) => ({ pointerId: 1, isPrimary: true, button: 0, clientY });
    vi.spyOn(Event.prototype, "timeStamp", "get").mockReturnValue(1000);
    fireEvent.pointerDown(header, at(500));
    vi.spyOn(Event.prototype, "timeStamp", "get").mockReturnValue(1010);
    fireEvent.pointerMove(window, at(500 + distance));
    vi.spyOn(Event.prototype, "timeStamp", "get").mockReturnValue(fast ? 1015 : 2000);
    const height = sheet()!.style.getPropertyValue("--kt-detail-drag");
    fireEvent[end](window, at(500 + distance));
    vi.restoreAllMocks();
    media(false);
    expect(sheet()!.style.getPropertyValue("--kt-detail-drag")).toBe("");
    expect(sheet()).not.toHaveAttribute("data-dragging");
    return height;
  }
  expect(drag(-30)).toBe("30px");
  expect(sheet()).toHaveAttribute("data-expanded", "false");
  drag(-200, { end: "pointerCancel" });
  expect(sheet()).toHaveAttribute("data-expanded", "false");
  drag(-30, { fast: true });
  expect(sheet()).toHaveAttribute("data-expanded", "true");
  // 끈 자리의 버튼은 눌리지 않지만 키보드 클릭은 동작한다.
  fireEvent.click(screen.getByRole("button", { name: "대전역" }), { detail: 1 });
  expect(sheet()).toHaveAccessibleName("서울역");
  drag(300);
  expect(sheet()).toHaveAttribute("data-expanded", "false");
  // 앱이 닫지 않으면 요약 높이로 남는다.
  drag(300);
  expect(sheet()).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "대전역" }), { detail: 0 });
  expect(sheet()).toHaveAccessibleName("대전역");
});

it("머리글의 단추는 손가락이 조금 흔들려도 눌리고, 끌면 눌리지 않는다", () => {
  media(false);
  render(<Map />);
  const close = () => sheet()!.querySelector('[data-slot="detail-sheet-close"]')!;
  function pressMoving(distance: number) {
    const at = (clientY: number) => ({ pointerId: 1, isPrimary: true, button: 0, clientY });
    fireEvent.pointerDown(close(), at(500));
    fireEvent.pointerMove(window, at(500 + distance));
    fireEvent.pointerUp(window, at(500 + distance));
    if (sheet()) fireEvent.click(close(), { detail: 1 });
  }
  for (const distance of [0, 9, 14, -10]) {
    press("서울역");
    pressMoving(distance);
    expect(sheet(), `${distance}px`).toBeNull();
  }
  press("서울역");
  pressMoving(-200);
  expect(sheet()).toHaveAttribute("data-expanded", "true");
});

it("닫은 뒤 초점을 받을 곳을 닫는 순간에 고른다", async () => {
  media(true);
  function Linked() {
    const [open, setOpen] = useState(true);
    return <><button>목록</button>
      <DetailSheet open={open} onClose={() => setOpen(false)} finalFocus={() => screen.getByRole("button", { name: "목록" })} aria-label="장소">내용</DetailSheet></>;
  }
  render(<Linked />);
  fireEvent.keyDown(screen.getByRole("dialog", { name: "장소" }), { key: "Escape" });
  await pause();
  expect(screen.getByRole("button", { name: "목록" })).toHaveFocus();
});

it("시작 위치나 내용이 다시 그려져도 앱의 콜백 ref는 떨어지지 않는다", () => {
  media(true);
  const detach = vi.fn();
  const attach = vi.fn(() => detach);
  const view = (left: string) => <DetailSheet open ref={attach} style={{ "--kt-detail-left": left } as CSSProperties} onClose={() => {}}><DetailSheetTitle>서울역</DetailSheetTitle></DetailSheet>;
  const { rerender, unmount } = render(view("0px"));
  const node = sheet();
  rerender(view("20rem"));
  expect(sheet()).toBe(node);
  expect(node?.style.getPropertyValue("--kt-detail-left")).toBe("20rem");
  expect(attach).toHaveBeenCalledTimes(1);
  unmount();
  expect(detach).toHaveBeenCalledTimes(1);
});

it("본문에 앱이 넘긴 ref를 함께 쓰고 대상이 바뀌면 맨 위로 올린다", () => {
  media(true);
  const body = createRef<HTMLDivElement>();
  const view = (key: string) => <DetailSheet open contentKey={key} aria-label={key} onClose={() => {}}><DetailSheetBody ref={body}>내용</DetailSheetBody></DetailSheet>;
  const { rerender, unmount } = render(view("서울역"));
  expect(body.current).toHaveAttribute("data-slot", "detail-sheet-body");
  body.current!.scrollTop = 80;
  rerender(view("서울역"));
  expect(body.current!.scrollTop).toBe(80);
  rerender(view("부산역"));
  expect(body.current!.scrollTop).toBe(0);
  unmount();
  expect(body.current).toBeNull();
});

it("스크롤되는 이름과 본문만 키보드 초점을 받고, 스크롤이 없어지면 초점을 패널로 옮긴다", () => {
  media(false);
  let resized = () => {};
  vi.stubGlobal("ResizeObserver", class { constructor(run: () => void) { resized = run; } observe() {} disconnect() {} });
  render(<Map defaultExpanded />);
  press("서울역");
  const title = screen.getByRole("heading"), body = screen.getByTestId("body");
  expect(title).not.toHaveAttribute("tabindex");
  expect(body).not.toHaveAttribute("tabindex");
  body.style.overflowY = "auto";
  const tall = vi.spyOn(body, "scrollHeight", "get").mockReturnValue(500);
  act(resized);
  expect(screen.getByRole("group", { name: "상세 내용" })).toBe(body);
  expect(body).toHaveAttribute("tabindex", "0");
  body.focus();
  tall.mockReturnValue(0);
  act(resized);
  expect(body).not.toHaveAttribute("tabindex");
  expect(body).not.toHaveAttribute("role");
  expect(sheet()).toHaveFocus();
});
