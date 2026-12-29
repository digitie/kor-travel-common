// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { flushSync } from "react-dom";
import { renderToString } from "react-dom/server";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";

/**
 * Chromium처럼 window의 처리기를 등록한 순서대로 부르고, 라우터가 훅보다 먼저 등록한 앱을 흉내 낸다.
 * 라우터는 popstate를 받으면 그 자리의 주소로 화면을 그리고 이어지는 microtask에서 자기 상태를 다시 적는다. 브라우저는
 * 처리기 사이에 microtask를 실행하지만 jsdom은 하지 않으므로 훅의 처리기를 그만큼 늦게 부른다.
 */
let hook: typeof import("../src/back-dismiss");
/** 라우터가 화면에 그린 주소. */
let shown = "";
/** 아직 끝나지 않은 이동. popstate가 오면 취소된다. */
let pending: string | undefined;
let traversals = 0;
/** 라우터가 popstate를 받아 화면을 그릴 때 함께 바뀌는 앱의 상태. */
let onRoute: (() => void) | undefined;

beforeAll(async () => {
  const add = window.addEventListener.bind(window);
  let running = false;
  vi.spyOn(window, "addEventListener").mockImplementation((type: string, listener: EventListenerOrEventListenerObject, options?: boolean | AddEventListenerOptions) => {
    const dispatch = (event: Event) => typeof listener === "function" ? listener.call(window, event) : listener.handleEvent(event);
    const run = (event: Event) => {
      running = true;
      try { dispatch(event); } finally { running = false; }
    };
    const late = (event: Event) => (running ? dispatch(event) : queueMicrotask(() => queueMicrotask(() => run(event))));
    add(type, type === "popstate" && options === true ? late : listener, typeof options === "object" ? { ...options, capture: false } : false);
  });
  window.addEventListener("popstate", () => {
    traversals++;
    pending = undefined;
    shown = location.pathname + location.search;
    queueMicrotask(() => {
      history.replaceState({ ...history.state, __NA: true }, "", shown);
      onRoute?.();
    });
  });
  hook = await import("../src/back-dismiss");
});

const pause = (ms: number) => act(() => new Promise<void>(resolve => setTimeout(resolve, ms)));
async function settle() {
  let seen;
  let now = "";
  do {
    seen = now;
    await pause(40);
    now = JSON.stringify([location.href, history.length, history.state]);
  } while (now !== seen);
}
const back = async () => { history.back(); await settle(); };
const click = async (name: string) => { fireEvent.click(screen.getByRole("button", { name })); await settle(); };
const go = (url: string) => { history.pushState({ __NA: true }, "", url); shown = url; };

beforeEach(() => {
  go("/previous");
  go("/map");
  traversals = 0;
  onRoute = undefined;
});
afterEach(async () => {
  cleanup();
  await settle();
});

function Layer({ name, onClose }: { name: string; onClose: () => void }) {
  hook.useBackDismiss({ open: true, onDismiss: onClose });
  return <div role="group" aria-label={name}><button onClick={onClose}>{name} 닫기</button></div>;
}
function Screens() {
  const [names, set] = useState<string[]>([]);
  return <>
    {["상세", "날씨"].map(name => <button key={name} onClick={() => set([...names, name])}>{name} 열기</button>)}
    <button onClick={() => set([])}>모두 닫기</button>
    {names.map(name => <Layer key={name} name={name} onClose={() => set(all => all.filter(item => item !== name))} />)}
  </>;
}
const opened = () => screen.queryAllByRole("group").map(element => element.getAttribute("aria-label"));

// 라우터가 먼저라는 것을 이동을 겪기 전에 아는지 보므로 맨 앞에 둔다.
it("닫은 뒤에는 스스로 이동하지 않아 진행 중인 이동을 끊지 않고, 새 페이지가 남은 기록을 쓴다", async () => {
  render(<Screens />);
  await click("상세 열기");
  const length = history.length;
  pending = "/trips/1";
  await click("상세 닫기");
  await pause(100);
  expect(traversals).toBe(0);
  expect(pending).toBe("/trips/1");
  vi.stubGlobal("navigation", { canGoForward: false });
  go("/trips/1");
  vi.unstubAllGlobals();
  expect(history.length).toBe(length);
  expect(history.state).toEqual({ __NA: true });
  await back();
  expect(shown).toBe("/map");
  await back();
  expect(shown).toBe("/previous");
});

it.each(["닫기 전", "닫은 뒤"])("%s에 바뀐 주소는 다른 화면에 다녀와도 남는다", async when => {
  const change = () => { history.replaceState({ __NA: true }, "", "/map?zoom=9"); shown = "/map?zoom=9"; };
  render(<Screens />);
  await click("상세 열기");
  if (when === "닫기 전") change();
  await click("상세 닫기");
  if (when === "닫은 뒤") change();
  vi.stubGlobal("navigation", { canGoForward: false });
  go("/trips/1");
  vi.unstubAllGlobals();
  await back();
  expect(shown).toBe("/map?zoom=9");
  await back();
  expect(shown).toBe("/previous");
});

it("라우터가 먼저 기록을 고쳐도 뒤로 가기가 창을 하나씩 닫는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  await click("날씨 열기");
  await back();
  expect(opened()).toEqual(["상세"]);
  await back();
  expect(opened()).toEqual([]);
  expect(shown).toBe("/map");
  await back();
  expect(shown).toBe("/previous");
});

it.each(["상세 열기", "날씨 열기"])("닫힌 창의 기록이 남아도 뒤로 한 번이면 이전 페이지로 간다(%s까지)", async last => {
  render(<Screens />);
  await click("상세 열기");
  if (last === "날씨 열기") await click(last);
  await click("모두 닫기");
  await back();
  expect(shown).toBe("/previous");
});

it("새 탭의 첫 화면에서는 갈 곳을 기다리지 않고 바로 다음 이동을 받는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  await click("상세 닫기");
  vi.stubGlobal("navigation", { canGoBack: false, canGoForward: true });
  const leave = vi.spyOn(history, "go").mockImplementation(() => {});
  await back();
  expect(leave.mock.calls).toEqual([[-1]]);
  leave.mockRestore();
  go("/trips/1");
  expect(location.pathname).toBe("/trips/1");
  vi.unstubAllGlobals();
});

it("다음 페이지의 창을 닫자마자 뒤로 가면 지도에 남겨 둔 창까지 닫지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  const map = history.state.ktBack;
  go("/trips/1");
  await click("날씨 열기");
  expect(history.state.ktBack.id).not.toBe(map.id);
  fireEvent.click(screen.getByRole("button", { name: "날씨 닫기" }));
  await back();
  expect(shown).toBe("/map");
  expect(history.state.ktBack).toMatchObject({ id: map.id, above: 1 });
  expect(opened()).toEqual(["상세"]);
  await back();
  expect(opened()).toEqual([]);
  expect(shown).toBe("/map");
  await back();
  expect(shown).toBe("/previous");
});

it("남은 기록은 다음에 연 창이 이어서 쓴다", async () => {
  render(<Screens />);
  await click("상세 열기");
  await click("상세 닫기");
  const length = history.length;
  await click("날씨 열기");
  expect(history.length).toBe(length);
  await back();
  expect(opened()).toEqual([]);
  expect(shown).toBe("/map");
});

it("창이 열린 동안 바뀐 주소를 라우터에도 다시 알린다", async () => {
  render(<Screens />);
  await click("상세 열기");
  history.replaceState({ __NA: true }, "", "/map?zoom=9");
  shown = "/map?zoom=9";
  await back();
  expect(opened()).toEqual([]);
  expect(location.search).toBe("?zoom=9");
  expect(shown).toBe("/map?zoom=9");
});

it("라우터가 먼저 그린 화면에서 이미 닫힌 창은 한 번으로 센다", async () => {
  let set!: (open: boolean) => void;
  function Panel() {
    const [open, setOpen] = useState(true);
    set = setOpen;
    return open ? <Layer name="주소로 연 창" onClose={() => setOpen(false)} /> : null;
  }
  render(<Panel />);
  await settle();
  history.replaceState({ __NA: true }, "", "/map?place=1");
  onRoute = () => flushSync(() => set(location.search !== ""));
  await back();
  expect(opened()).toEqual([]);
  expect(shown).toBe("/map");
  expect(location.pathname + location.search).toBe("/map");
  await back();
  expect(shown).toBe("/previous");
});

it("라우터가 화면을 새로 만들어 창이 다시 떠도 한 번에 닫힌다", async () => {
  let remake!: () => void;
  function Panel() {
    const [key, setKey] = useState(0);
    const [open, setOpen] = useState(true);
    remake = () => setKey(key + 1);
    return open ? <Layer key={key} name="상세" onClose={() => setOpen(false)} /> : null;
  }
  render(<Panel />);
  await settle();
  onRoute = () => { onRoute = undefined; flushSync(remake); };
  await back();
  expect(opened()).toEqual([]);
  expect(shown).toBe("/map");
  await back();
  expect(shown).toBe("/previous");
});

it("우리를 거치지 않고 기록이 바뀌어도 멈추지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  History.prototype.pushState.call(history, { __NA: true }, "", "/trips/1");
  await click("날씨 열기");
  expect(history.state.ktBack.above).toBe(1);
  await click("날씨 닫기");
});

it("링크로 옮긴 뒤 연결된 루트는 라우터보다 늦은 것으로 본다", async () => {
  render(<><hook.BackDismissRoot /><Screens /></>);
  await click("상세 열기");
  await click("상세 닫기");
  expect(history.state.ktBack.above).toBe(1);
  expect(traversals).toBe(0);
});

it("루트 없이 창을 열면 개발 모드에서만 한 번 알린다", async () => {
  const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
  render(<Screens />);
  vi.stubEnv("NODE_ENV", "production");
  await click("상세 열기");
  await click("상세 닫기");
  expect(warn).not.toHaveBeenCalled();
  vi.stubEnv("NODE_ENV", "development");
  await click("상세 열기");
  await click("날씨 열기");
  expect(warn).toHaveBeenCalledOnce();
  expect(warn.mock.calls[0]![0]).toContain("BackDismissRoot");
  vi.unstubAllEnvs();
  warn.mockRestore();
});

// 먼저 연결됐다는 표시는 문서가 끝날 때까지 남으므로 마지막에 둔다.
it("첫 화면과 함께 연결된 루트가 있으면 닫을 때 바로 치운다", async () => {
  const app = () => <><hook.BackDismissRoot /><Screens /></>;
  const container = document.body.appendChild(document.createElement("div"));
  container.innerHTML = renderToString(app());
  render(app(), { container, hydrate: true });
  await click("상세 열기");
  await click("상세 닫기");
  expect(history.state.ktBack.above).toBe(0);
  container.remove();
});
