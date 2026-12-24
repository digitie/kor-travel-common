// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { MapClusterMark, MapDot, MapFacts, MapListSheet, MapMark, MapRow, MapRows, MapSearchResults, MapShell, MapShellBody, MapShellChip, MapShellChips, MapShellSearch, MapShellTop, mapClusterSize, useMapSheet } from "../src/map-shell";

let resize: (() => void)[] = [];
beforeEach(() => {
  resize = [];
  vi.stubGlobal("ResizeObserver", class {
    constructor(notify: () => void) { resize.push(notify); }
    observe() {}
    disconnect() {}
  });
});
afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers(); vi.unstubAllGlobals(); });
const size = (width: number, height: number) => act(() => {
  Object.assign(window, { innerWidth: width, innerHeight: height });
  window.dispatchEvent(new Event("resize"));
});

it("시트의 높이는 목록이 있을 때와 틀만 있을 때, 상세를 열었을 때를 나눈다", () => {
  size(390, 844);
  const { result, rerender } = renderHook(props => useMapSheet(props), { initialProps: { wide: false, listed: true, detailOpen: false } });
  expect(result.current).toMatchObject({ sheet: 264, cover: 264 });
  act(() => result.current.onFrameChange(200));
  expect(result.current.sheet).toBe(308);
  // 같은 폭에서는 줄지 않는다.
  act(() => result.current.onFrameChange(120));
  expect(result.current.sheet).toBe(308);
  rerender({ wide: false, listed: false, detailOpen: false });
  expect(result.current.sheet).toBe(200);
  rerender({ wide: false, listed: true, detailOpen: true });
  expect(result.current).toMatchObject({ sheet: 308, cover: 490 });
  size(390, 400);
  expect(result.current.sheet).toBe(240);
  rerender({ wide: true, listed: true, detailOpen: true });
  expect(result.current).toMatchObject({ sheet: 0, cover: 0 });
});

function Screen({ hidden = false }) {
  const [expanded, setExpanded] = useState(false);
  const [fast, setFast] = useState(true);
  const select = vi.fn();
  return <MapShell sheet={264} detailOpen={hidden} panel={<>
    <MapShellTop title="예시 지도">
      <MapShellChips label="종류"><MapShellChip pressed={fast} mark={<MapDot color="red" />} onClick={() => setFast(!fast)}>빠른</MapShellChip></MapShellChips>
    </MapShellTop>
    <MapShellBody>
      <MapListSheet label="이 화면의 장소" expanded={expanded} onExpandedChange={setExpanded} hidden={hidden} head={<h2>이 화면</h2>} onFrameChange={() => {}}>
        <MapRows><MapRow mark={<MapDot color="red" />} title="예시 장소" aside="1km" lines={["설명", null]} onSelect={select} /></MapRows>
      </MapListSheet>
    </MapShellBody>
  </>}><div className="kt-map-shell-map">지도</div></MapShell>;
}

it("손잡이는 누르거나 밀어 한 단계 바꾸고, 민 뒤의 click은 다시 바꾸지 않는다", () => {
  vi.spyOn(HTMLElement.prototype, "setPointerCapture").mockImplementation(() => {});
  render(<Screen />);
  const list = screen.getByRole("region", { name: "이 화면의 장소" });
  fireEvent.click(screen.getByRole("button", { name: "목록 크게 보기" }));
  expect(list).toHaveAttribute("data-expanded", "true");
  const handle = screen.getByRole("button", { name: "목록 줄이기" });
  fireEvent.pointerDown(handle, { clientY: 100 });
  fireEvent.pointerUp(handle, { clientY: 160 });
  fireEvent.click(handle, { detail: 1 });
  expect(list).toHaveAttribute("data-expanded", "false");
  // 터치로 밀면 click이 오지 않는다. 그 뒤 키보드로 누른 것(detail 0)은 바로 받는다.
  fireEvent.pointerDown(handle, { clientY: 160 });
  fireEvent.pointerUp(handle, { clientY: 100 });
  expect(list).toHaveAttribute("data-expanded", "true");
  fireEvent.click(handle, { detail: 0 });
  expect(list).toHaveAttribute("data-expanded", "false");
  // 조금 움직인 것은 누른 것이다.
  fireEvent.pointerDown(handle, { clientY: 100 });
  fireEvent.pointerUp(handle, { clientY: 110 });
  fireEvent.click(handle);
  expect(list).toHaveAttribute("data-expanded", "true");
});

it("칩은 눌림을 알리고, 상세가 열리면 목록은 초점을 받지 않는다", () => {
  const { container, rerender } = render(<Screen />);
  const chip = screen.getByRole("button", { name: "빠른" });
  expect(chip).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(chip);
  expect(chip).toHaveAttribute("aria-pressed", "false");
  expect(screen.getByRole("button", { name: /예시 장소/ })).toHaveTextContent("예시 장소1km설명");
  expect(container.firstElementChild).toHaveStyle({ "--kt-map-sheet": "264px" });
  rerender(<Screen hidden />);
  expect(container.firstElementChild).toHaveAttribute("data-detail");
  expect(container.querySelector("[data-slot=map-list-sheet]")).toHaveAttribute("inert");
});

it("검색을 지우면 새 입력칸에서 이어 쓴다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  function Search() {
    const [state, set] = useState({ value: "", key: 0 });
    return <MapShellSearch label="찾기" placeholder="이름" value={state.value} resetKey={state.key}
      onCommit={value => { commit(value); set(last => ({ ...last, value })); }} onClear={() => set(last => ({ value: "", key: last.key + 1 }))} />;
  }
  render(<Search />);
  expect(screen.queryByRole("button")).toBeNull();
  fireEvent.change(screen.getByRole("searchbox", { name: "찾기" }), { target: { value: " 시청 " } });
  act(() => vi.advanceTimersByTime(300));
  expect(commit).toHaveBeenCalledWith("시청");
  fireEvent.click(screen.getByRole("button", { name: "검색 지우기" }));
  expect(screen.getByRole("searchbox")).toHaveValue("");
  expect(screen.getByRole("searchbox")).toHaveFocus();
});

it("검색 결과는 닫혀 있어도 안내 자리를 남겨 첫 안내를 읽게 한다", () => {
  const { rerender } = render(<MapSearchResults label="검색 결과" status="1곳" open={false}>줄</MapSearchResults>);
  const status = screen.getByRole("status");
  expect(status).toBeEmptyDOMElement();
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.queryByText("줄")).toBeNull();
  rerender(<MapSearchResults label="검색 결과" status="1곳" open>줄</MapSearchResults>);
  expect(screen.getByRole("status")).toBe(status);
  expect(status).toHaveTextContent("1곳");
  expect(screen.getByRole("region", { name: "검색 결과" })).toHaveTextContent("줄");
});

it("틀의 높이는 스크롤 상자를 빼고 더한다", () => {
  const frame = vi.fn();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(30);
  render(<MapListSheet label="목록" expanded={false} onExpandedChange={() => {}} head="머리" foot="아래" onFrameChange={frame}>줄</MapListSheet>);
  act(() => resize.forEach(notify => notify()));
  expect(frame).toHaveBeenLastCalledWith(90);
});

it("표식은 묶음의 크기와 고른 상태를 나누고, 정보 표와 결과를 이름 있는 목록으로 낸다", () => {
  const { container } = render(<>
    <MapMark color="red" size="chosen" label="2/5">가</MapMark>
    <MapClusterMark count={1234} />
    <MapFacts items={[["주소", "예시로 1"]]} />
    <MapSearchResults label="검색 결과" status="1곳"><MapRows><MapRow mark={null} title="누를 수 없는 줄" /></MapRows></MapSearchResults>
  </>);
  expect([1, 5, 6, 19, 20, 99, 100].map(mapClusterSize)).toEqual([30, 30, 34, 34, 40, 40, 46]);
  expect(container.querySelector("[data-size=chosen]")).toHaveStyle({ "--kt-map-mark": "red" });
  expect(container.querySelector("[data-cluster]")).toHaveTextContent("1,234");
  expect(screen.getByRole("term")).toHaveTextContent("주소");
  expect(screen.getByRole("definition")).toHaveTextContent("예시로 1");
  expect(screen.getByRole("status")).toHaveTextContent("1곳");
  expect(screen.queryByRole("button")).toBeNull();
});
