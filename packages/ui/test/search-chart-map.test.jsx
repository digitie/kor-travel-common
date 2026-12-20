// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode, useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { ChartTimeSelector, nextChartTime } from "../src/chart-time-selector.js";
import { MapMarkerSkipLink, MapMarkerSkipTarget } from "../src/map-marker-skip.js";
import { useImeSearch } from "../src/use-ime-search.js";

afterEach(() => vi.useRealTimers());

function Search({ immediate, resetKey = 0, ...props }) {
  const options = { resetKey, ...props };
  const [value, setValue] = useState("");
  const { inputProps, inputKey, cancel } = useImeSearch(immediate
    ? { ...options, value, onDraftChange: setValue }
    : options);
  return <>
    <input key={inputKey} aria-label="지역 검색" {...inputProps} />
    <button onClick={cancel}>후보 선택</button>
    {immediate && <output>{value}</output>}
  </>;
}

const type = (input, value) => fireEvent.change(input, { target: { value } });
const wait = (ms = 300) => act(() => vi.advanceTimersByTime(ms));

it.each([false, true])("조합 중에는 제출을 멈추고 최종 입력만 한 번 검색한다 (즉시 반영 %s)", (immediate) => {
  vi.useFakeTimers();
  const commit = vi.fn();
  render(<StrictMode><Search value="" immediate={immediate} onCommit={commit} /></StrictMode>);
  const input = screen.getByRole("textbox");
  type(input, "서");
  fireEvent.compositionStart(input);
  type(input, "서우");
  wait(500);
  expect(commit).not.toHaveBeenCalled();
  if (immediate) expect(screen.getByRole("status")).toHaveTextContent("서우");
  fireEvent.compositionEnd(input, { target: { value: "서울" } });
  fireEvent.input(input, { target: { value: "서울" } });
  wait(299);
  expect(commit).not.toHaveBeenCalled();
  wait(1);
  type(input, "서울시");
  type(input, "서울시청");
  wait();
  expect(commit.mock.calls).toEqual([["서울"], ["서울시청"]]);
});

it("제출 응답이 뒤늦게 와도 더 최근 입력과 예약을 유지한다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  const view = value => <Search value={value} onCommit={commit} normalize={s => s.trim()} />;
  const { rerender } = render(view(""));
  const input = screen.getByRole("textbox");
  type(input, "A ");
  wait();
  type(input, "AB");
  wait(200);
  rerender(view("A"));
  expect(input).toHaveValue("AB");
  wait(100);
  rerender(view("AB"));
  wait();
  expect(commit.mock.calls).toEqual([["A"], ["AB"]]);
});

it("동일 값 초기화·외부 필터·후보 선택·화면 이탈은 검색 예약을 취소한다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  const view = (value, resetKey) => <Search {...{ value, resetKey, onCommit: commit }} />;
  const { rerender, unmount } = render(view("", 1));
  let input = screen.getByRole("textbox");
  type(input, "지역");
  rerender(view("", 2));
  input = screen.getByRole("textbox");
  expect(input).toHaveValue("");
  wait();
  type(input, "서울");
  rerender(view("제주", 3));
  input = screen.getByRole("textbox");
  expect(input).toHaveValue("제주");
  wait();
  type(input, "제주시");
  fireEvent.click(screen.getByText("후보 선택"));
  wait();
  type(input, "제주도");
  unmount();
  wait();
  expect(commit).not.toHaveBeenCalled();
});

it("첫 이동은 최신 시각을 기준으로 하고 중복·빈 목록·양 끝을 처리한다", () => {
  expect(nextChartTime([], null, "End")).toBeNull();
  expect(nextChartTime([0], null, "ArrowLeft")).toBe(0);
  expect(nextChartTime([0, 1, 1, 2], 1, "ArrowRight")).toBe(2);
  expect(nextChartTime([0, 1], 0, "ArrowLeft")).toBe(0);
  expect(nextChartTime([0, 1], null, "ArrowRight")).toBe(1);
});

function Chart({ times, ...props }) {
  const [selected, setSelected] = useState(null);
  return <ChartTimeSelector {...props} label="기온 시각 선택" times={times}
    selected={selected} onChange={setSelected}
    renderValue={t => t === 2 ? "2시 관측값 없음" : t + "시 18도"} />;
}

it("차트 갱신 시 시각을 유지하고 삭제 시 해제한다. 선택 안내는 한 곳만 쓴다", async () => {
  const user = userEvent.setup();
  const { rerender } = render(<Chart times={[1, 2, 2, 3]} clearOnEscape />);
  const status = screen.getByRole("status");
  await user.tab();
  expect(screen.getByRole("button")).toHaveFocus();
  await user.keyboard("{ArrowLeft}");
  expect(status).toHaveTextContent("2시 관측값 없음");
  rerender(<Chart times={[2, 3, 4]} clearOnEscape />);
  expect(status).toHaveTextContent("2시 관측값 없음");
  await user.keyboard("{End}");
  expect(status).toHaveTextContent("4시 18도");
  await user.keyboard("{Home}{ArrowRight}");
  expect(status).toHaveTextContent("3시 18도");
  await user.keyboard("{Escape}");
  expect(status).toBeEmptyDOMElement();
  await user.keyboard("{Enter}");
  rerender(<Chart times={[2, 3]} />);
  rerender(<Chart times={[2, 3, 4]} />);
  expect(status).toBeEmptyDOMElement();
  rerender(<Chart times={[]} />);
  expect(screen.getByRole("button")).toBeDisabled();
});

it("다시 눌러 해제하는 화면은 Escape와 브라우저 단축키를 가로채지 않는다", () => {
  render(<Chart times={[1, 2]} toggleOnClick />);
  const button = screen.getByRole("button");
  fireEvent.click(button);
  expect(fireEvent.keyDown(button, { key: "Escape" })).toBe(true);
  expect(fireEvent.keyDown(button, { key: "ArrowLeft", altKey: true })).toBe(true);
  expect(screen.getByRole("status")).toHaveTextContent("2시");
  fireEvent.click(button);
  expect(button).toHaveAttribute("aria-pressed", "false");
});

it("지도 두 곳에서 각각 표식을 건너뛰며 주소·스크롤과 역방향 탐색을 보존한다", async () => {
  const user = userEvent.setup();
  const hash = window.location.hash;
  render(<>{[0, 100].map(n => <div key={n}>
    <MapMarkerSkipLink targetId={"end" + n} />
    {Array.from({ length: n }, (_, i) => <button key={i}>표식 {i}</button>)}
    <MapMarkerSkipTarget id={"end" + n} />
    <button>목록 {n}</button>
  </div>)}</>);
  for (const n of [0, 100]) {
    await user.tab();
    expect(document.activeElement).toHaveTextContent("지도 표식 건너뛰기");
    const target = document.getElementById("end" + n);
    const focus = vi.spyOn(target, "focus");
    await user.keyboard("{Enter}");
    expect(target).toHaveFocus();
    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
    expect(window.location.hash).toBe(hash);
    await user.tab();
    expect(screen.getByText("목록 " + n)).toHaveFocus();
  }
  await user.tab({ shift: true });
  expect(screen.getByText("표식 99")).toHaveFocus();
});

it("초기화 뒤 제출 응답이 역순으로 도착해도 새 검색어를 되돌리지 않는다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  const view = (value, resetKey) => <Search {...{ value, resetKey, onCommit: commit }} />;
  const { rerender } = render(view("", 1));
  let input = screen.getByRole("textbox");
  type(input, "A");
  wait();
  type(input, "AB");
  wait();
  rerender(view("", 2));
  input = screen.getByRole("textbox");
  expect(input).toHaveValue("");
  type(input, "서울");
  rerender(view("AB", 2));
  rerender(view("A", 2));
  expect(input).toHaveValue("서울");
  wait();
  expect(commit.mock.calls).toEqual([["A"], ["AB"], ["서울"]]);
});

it("같은 검색어를 여러 번 제출하고 응답이 섞여도 진행 중인 한글 조합을 보존한다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  const view = value => <Search value={value} onCommit={commit} />;
  const { rerender } = render(view(""));
  const input = screen.getByRole("textbox");
  for (const text of ["A", "AB", "A"]) { type(input, text); wait(); }
  fireEvent.compositionStart(input);
  type(input, "서울");
  for (const text of ["A", "AB", "A"]) rerender(view(text));
  expect(input).toHaveValue("서울");
  fireEvent.compositionEnd(input, { target: { value: "서울시" } });
  wait();
  expect(commit.mock.calls).toEqual([["A"], ["AB"], ["A"], ["서울시"]]);
});

it("다른 계정으로 전환하면 이전 입력의 조합 종료와 후속 입력을 격리한다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  const view = resetKey => <Search value="" resetKey={resetKey} onCommit={commit} />;
  const { rerender } = render(view(1));
  const old = screen.getByRole("textbox");
  fireEvent.compositionStart(old);
  type(old, "한");
  rerender(view("1"));
  fireEvent.compositionEnd(old);
  type(old, "한글");
  wait();
  expect(screen.getByRole("textbox")).toHaveValue("");
  expect(commit).not.toHaveBeenCalled();
});

it("이전 계정의 취소와 종료 뒤의 콜백은 현재 검색·조합에 개입할 수 없다", () => {
  vi.useFakeTimers();
  const commit = vi.fn();
  const { result, rerender, unmount } = renderHook(
    key => useImeSearch({ resetKey: key, value: "", onCommit: commit }),
    { initialProps: 1 },
  );
  const old = result.current;
  rerender(2);
  const change = value => act(() => result.current.inputProps.onChange({ currentTarget: { value } }));
  change("경기");
  old.cancel();
  wait();
  expect(commit.mock.calls).toEqual([["경기"]]);
  act(() => result.current.inputProps.onCompositionStart());
  old.cancel();
  change("경기도");
  wait();
  expect(commit).toHaveBeenCalledTimes(1);
  act(() => result.current.inputProps.onCompositionEnd({ currentTarget: { value: "서울" } }));
  wait();
  expect(commit).toHaveBeenLastCalledWith("서울");
  rerender(1);
  change("부산");
  old.cancel();
  wait();
  expect(commit).toHaveBeenLastCalledWith("부산");
  const last = result.current;
  unmount();
  last.inputProps.onChange({ currentTarget: { value: "세종" } });
  wait();
  expect(commit).toHaveBeenCalledTimes(3);
});
