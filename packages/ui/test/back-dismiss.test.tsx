// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { StrictMode, useState, type ReactNode } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { BackDismissRoot, dismissTopLayer, useBackDismiss } from "../src/back-dismiss";
import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogTitle } from "../src/alert-dialog";
import { ControlledConfirm } from "../src/confirm-dialog";
import { Dialog, DialogContent, DialogTitle, DialogTrigger } from "../src/dialog";
import { Popover, PopoverContent, PopoverTrigger } from "../src/popover";

const pause = (ms: number) => act(() => new Promise<void>(resolve => setTimeout(resolve, ms)));
/** 이동과 되돌림이 이어질 수 있어 주소와 기록이 더 바뀌지 않을 때까지 기다린다. */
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
const forward = async () => { history.forward(); await settle(); };
/** 이전 화면 캐시에서 돌아온 경우만 persisted다. */
const show = (persisted: boolean) => window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted }));
const router = vi.fn();
let start = 0;

beforeEach(async () => {
  // 앱 라우터처럼 자기 상태를 가진 이전 페이지와 지도 페이지를 만든다.
  history.pushState({ __NA: true, tree: "previous" }, "", "/previous");
  history.pushState({ __NA: true, tree: "map" }, "", "/map?zoom=7");
  start = history.length;
  router.mockClear();
  window.addEventListener("popstate", router);
});
afterEach(async () => {
  cleanup();
  await settle();
  window.removeEventListener("popstate", router);
});

function Layer({ name, onDismiss, children }: { name: string; onDismiss: () => void; children?: ReactNode }) {
  useBackDismiss({ open: true, onDismiss });
  return <div role="group" aria-label={name}><button onClick={onDismiss}>{name} 닫기</button>{children}</div>;
}
function Screens({ initial = [] as string[], keep = "" }: { initial?: string[]; keep?: string }) {
  const [names, set] = useState(initial);
  return <>
    <button onClick={() => set([...names, "상세"])}>상세 열기</button>
    <button onClick={() => set([...names, "날씨"])}>날씨 열기</button>
    <button onClick={() => set([])}>모두 닫기</button>
    <button onClick={() => set(["유가"])}>바꾸기</button>
    {names.map(name => <Layer key={name} name={name} onDismiss={() => {
      if (name !== keep) set(current => current.filter(item => item !== name));
    }} />)}
  </>;
}
const opened = () => screen.queryAllByRole("group").map(element => element.getAttribute("aria-label"));
const click = async (name: string) => { fireEvent.click(screen.getByRole("button", { name })); await settle(); };
/** 원래 페이지로 돌아왔고, 한 번 더 뒤로 가면 이전 페이지다. */
async function expectNoTrace() {
  expect(location.pathname).toBe("/map");
  expect(history.state.tree).toBe("map");
  await back();
  expect(location.pathname).toBe("/previous");
  expect(router).toHaveBeenCalledTimes(1);
}

it("뒤로 가기는 마지막에 연 것부터 하나씩 닫고 라우터에는 알리지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  await click("날씨 열기");
  expect(history.length).toBe(start + 2);
  expect(history.state).toMatchObject({ __NA: true, tree: "map" });
  await back();
  expect(opened()).toEqual(["상세"]);
  await back();
  expect(opened()).toEqual([]);
  expect(router).not.toHaveBeenCalled();
  await expectNoTrace();
});

it.each(["상세 닫기", "모두 닫기"])("%s로 닫아도 방문 기록이 남지 않는다", async name => {
  render(<Screens />);
  await click("상세 열기");
  if (name === "모두 닫기") await click("날씨 열기");
  await click(name);
  expect(opened()).toEqual([]);
  await expectNoTrace();
});

it("Strict Mode에서도 기록을 하나만 더하고, 함께 열린 창은 바깥 것이 아래에 온다", async () => {
  const closed: string[] = [];
  function Outer() {
    useBackDismiss({ open: true, onDismiss: () => closed.push("바깥") });
    return <Layer name="안" onDismiss={() => closed.push("안")} />;
  }
  const single = render(<StrictMode><Screens initial={["상세"]} /></StrictMode>);
  await settle();
  expect(history.length).toBe(start + 1);
  single.unmount();
  await settle();
  render(<StrictMode><Outer /></StrictMode>);
  await settle();
  expect(history.length).toBe(start + 2);
  dismissTopLayer();
  expect(closed).toEqual(["안"]);
});

it("한 번에 다른 창으로 바꾸면 기록을 다시 쓴다", async () => {
  render(<Screens />);
  await click("상세 열기");
  await click("바꾸기");
  expect(opened()).toEqual(["유가"]);
  expect(history.length).toBe(start + 1);
  await back();
  expect(opened()).toEqual([]);
  await expectNoTrace();
});

it("두 칸을 한 번에 가면 두 개만 닫고 페이지에 남는다", async () => {
  render(<Screens initial={["상세", "날씨"]} />);
  await settle();
  history.go(-2);
  await settle();
  expect(opened()).toEqual([]);
  await expectNoTrace();
});

it("앱이 닫지 않으면 기록을 되돌리고, 나중에 닫혀도 남기지 않는다", async () => {
  const asked = vi.fn();
  function Editor() {
    const [open, setOpen] = useState(true);
    const [asking, setAsking] = useState(false);
    useBackDismiss({ open, onDismiss: () => { asked(); setAsking(true); } });
    return <>{open && <p>쓰던 내용</p>}
      <ControlledConfirm open={asking} backDismiss onCancel={() => setAsking(false)}>
        <AlertDialogTitle>저장하지 않은 내용이 있어요</AlertDialogTitle>
        <button onClick={() => { setAsking(false); setOpen(false); }}>버리기</button>
      </ControlledConfirm></>;
  }
  render(<Editor />);
  await settle();
  await back();
  expect(screen.getByRole("alertdialog")).toBeVisible();
  // 조작 전에 더한 기록은 Chrome이 건너뛰므로 확인 창의 기록은 아직 없다. 뒤로 가기 키는 조작이 아니다.
  expect(history.state.ktBack.above).toBe(1);
  fireEvent.keyDown(document.body, { key: "ArrowLeft", altKey: true });
  await settle();
  expect(history.state.ktBack.above).toBe(1);
  // 확인 창에서 뒤로 가기는 취소다. 입력 창은 남는다.
  await back();
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(screen.getByText("쓰던 내용")).toBeVisible();
  expect(location.pathname).toBe("/map");
  await back();
  expect(asked).toHaveBeenCalledTimes(2);
  fireEvent.pointerUp(document.body);
  await settle();
  expect(history.state.ktBack.above).toBe(2);
  fireEvent.click(screen.getByRole("button", { name: "버리기" }));
  await settle();
  expect(screen.queryByText("쓰던 내용")).toBeNull();
  await expectNoTrace();
});

it("닫자마자 다른 페이지로 가도 이동이 취소되지 않고 사이에 기록이 남지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
  await Promise.resolve();
  history.pushState({ __NA: true, tree: "trip" }, "", "/trips/1");
  await settle();
  expect(location.pathname).toBe("/trips/1");
  expect(history.state).toEqual({ __NA: true, tree: "trip" });
  await back();
  await expectNoTraceAfterRoute();
});
async function expectNoTraceAfterRoute() {
  expect(location.pathname).toBe("/map");
  await back();
  expect(location.pathname).toBe("/previous");
}

it("링크 이동으로 창이 사라지면 돌아올 때 닫힌 창의 기록을 건너뛴다", async () => {
  const view = render(<><BackDismissRoot /><Screens initial={["상세", "날씨"]} /></>);
  await settle();
  history.pushState({ ...history.state, tree: "trip" }, "", "/trips/1");
  view.rerender(<><BackDismissRoot /></>);
  await settle();
  expect(history.state).toEqual({ __NA: true, tree: "trip" });
  await back();
  expect(router).toHaveBeenCalledTimes(1);
  await expectNoTraceAfterRoute();
});

it("창이 열린 동안 바뀐 주소는 닫은 뒤에도 유지한다", async () => {
  render(<Screens />);
  await click("상세 열기");
  history.replaceState({ __NA: true, tree: "map" }, "", "/map?zoom=9");
  await click("날씨 열기");
  await back();
  expect(location.search).toBe("?zoom=9");
  await click("상세 닫기");
  expect(location.search).toBe("?zoom=9");
  // 앞으로 가기는 닫은 창을 열지 않고, 그 사이 다시 바뀐 주소도 되돌리지 않는다.
  history.replaceState({ __NA: true, tree: "map" }, "", "/map?zoom=3");
  await forward();
  expect(opened()).toEqual([]);
  expect(location.search).toBe("?zoom=3");
  await expectNoTrace();
});

/** 이전 문서가 남긴 기록에서 새 문서가 시작한 것처럼 만든다. */
function reloadOnRecord() {
  const native = History.prototype;
  native.replaceState.call(history, { ...history.state, ktBack: { id: 1, above: 0 } }, "");
  native.pushState.call(history, { ...history.state, ktBack: { id: 1, above: 1 } }, "");
  window.dispatchEvent(new PopStateEvent("popstate", { state: history.state }));
  router.mockClear();
}
it("새로 고침으로 남은 기록은 열린 창이 없으면 치운다", async () => {
  reloadOnRecord();
  render(<BackDismissRoot />);
  await settle();
  await expectNoTrace();
});
it("새로 고침 뒤 바로 다시 열린 창은 남은 기록을 이어서 쓴다", async () => {
  reloadOnRecord();
  render(<Screens initial={["상세"]} />);
  await settle();
  expect(history.length).toBe(start + 1);
  await back();
  expect(opened()).toEqual([]);
  await expectNoTrace();
});

it("이동할 자리가 없어도 멈추지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  const go = vi.spyOn(history, "go").mockImplementation(() => {});
  await click("상세 닫기");
  go.mockRestore();
  await pause(1100);
  await click("날씨 열기");
  await back();
  expect(opened()).toEqual([]);
});

it("문서를 떠나는 중에는 기록을 움직이지 않고 돌아오면 치운다", async () => {
  render(<Screens />);
  await click("상세 열기");
  fireEvent(window, new Event("pagehide"));
  await click("상세 닫기");
  expect(history.state.ktBack.above).toBe(1);
  show(true);
  await settle();
  await expectNoTrace();
});

it("닫자마자 뒤로 가면 이전 페이지로 간다", async () => {
  render(<Screens />);
  await click("상세 열기");
  fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
  await back();
  expect(location.pathname).toBe("/previous");
});

it("기록을 치우기 전에 시험 환경이 끝나도 오류가 나지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  vi.useFakeTimers();
  try {
    fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
    await Promise.resolve();
    expect(vi.getTimerCount()).toBeGreaterThan(0);
    vi.stubGlobal("window", undefined);
    vi.stubGlobal("history", undefined);
    expect(() => vi.runAllTimers()).not.toThrow();
  } finally {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  }
  show(true);
  await settle();
  await expectNoTrace();
});

it("닫으면서 시작한 새 문서로의 이동은 기록 정리가 끊지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  const go = vi.spyOn(history, "go");
  fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
  await act(async () => {});
  window.dispatchEvent(new Event("beforeunload"));
  await settle();
  expect(go).not.toHaveBeenCalled();
  // 이전 화면 캐시에서 돌아온 경우.
  show(true);
  await settle();
  expect(go).toHaveBeenCalledTimes(1);
  go.mockRestore();
  await expectNoTrace();
});

it("Dialog와 AlertDialog는 켠 것만 뒤로 가기로 닫고, 기본값은 기록을 더하지 않는다", async () => {
  const change = vi.fn();
  const view = render(<Dialog defaultOpen onOpenChange={change}><DialogContent aria-describedby={undefined}><DialogTitle>기본</DialogTitle></DialogContent></Dialog>);
  await settle();
  expect(history.length).toBe(start);
  view.unmount();
  render(<Dialog backDismiss onOpenChange={change}><DialogTrigger>열기</DialogTrigger>
    <DialogContent aria-describedby={undefined}><DialogTitle>켠 창</DialogTitle>
      <AlertDialog backDismiss defaultOpen><AlertDialogContent aria-describedby={undefined}><AlertDialogTitle>확인</AlertDialogTitle><AlertDialogCancel>취소</AlertDialogCancel></AlertDialogContent></AlertDialog>
    </DialogContent></Dialog>);
  await click("열기");
  expect(history.length).toBe(start + 2);
  await back();
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(screen.getByRole("dialog", { name: "켠 창" })).toBeVisible();
  fireEvent.keyDown(document.activeElement!, { key: "Escape" });
  await settle();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(change.mock.calls).toEqual([[true], [false]]);
  await expectNoTrace();
});

it("처리 중인 확인 창은 뒤로 가기로 닫히지 않는다", async () => {
  const cancel = vi.fn();
  const view = (busy: boolean) => <ControlledConfirm open busy={busy} backDismiss onCancel={cancel}><AlertDialogTitle>삭제</AlertDialogTitle></ControlledConfirm>;
  const { rerender } = render(view(true));
  await settle();
  await back();
  expect(cancel).not.toHaveBeenCalled();
  expect(location.pathname).toBe("/map");
  rerender(view(false));
  await back();
  expect(cancel).toHaveBeenCalledOnce();
});

it("닫으면서 옮긴 페이지가 바로 주소를 바꿔도 순서대로 반영한다", async () => {
  render(<Screens />);
  await click("상세 열기");
  fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
  await Promise.resolve();
  history.pushState({ __NA: true, tree: "trip" }, "", "/trips/1");
  history.replaceState({ __NA: true, tree: "trip-day" }, "", "/trips/1?day=1");
  await settle();
  expect(location.pathname + location.search).toBe("/trips/1?day=1");
  expect(history.state).toEqual({ __NA: true, tree: "trip-day" });
  await back();
  expect(location.pathname + location.search).toBe("/map?zoom=7");
  expect(history.state.tree).toBe("map");
  await back();
  expect(location.pathname).toBe("/previous");
});

it("위 창을 닫자마자 누른 뒤로 가기는 남은 창을 닫는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  await click("날씨 열기");
  fireEvent.click(screen.getByRole("button", { name: "날씨 닫기" }));
  await back();
  expect(opened()).toEqual([]);
  await expectNoTrace();
});

it("닫자마자 누른 뒤로 가기를 앱이 거절해도 남은 창의 기록이 돌아온다", async () => {
  render(<Screens initial={["상세", "날씨"]} keep="상세" />);
  await settle();
  fireEvent.click(screen.getByRole("button", { name: "날씨 닫기" }));
  await back();
  expect(opened()).toEqual(["상세"]);
  expect(history.state.ktBack.above).toBe(1);
  await back();
  expect(location.pathname).toBe("/map");
});

it("문서를 처음 읽을 때 늦게 온 pageshow는 정리를 두 번 하지 않는다", async () => {
  reloadOnRecord();
  const native = history.go.bind(history);
  const go = vi.spyOn(history, "go").mockImplementation(delta => { native(delta); show(false); });
  render(<BackDismissRoot />);
  await settle();
  expect(go).toHaveBeenCalledTimes(1);
  go.mockRestore();
  await expectNoTrace();
});

it("정리하는 중에 떠났다 돌아와도 미룬 이동을 버리지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  const go = vi.spyOn(history, "go").mockImplementation(() => {});
  await click("상세 닫기");
  history.pushState({ __NA: true, tree: "trip" }, "", "/trips/1");
  fireEvent(window, new Event("pagehide"));
  go.mockRestore();
  show(true);
  await settle();
  expect(location.pathname).toBe("/trips/1");
  await back();
  await expectNoTraceAfterRoute();
});

it("주소가 바뀐 뒤에도 남은 창을 먼저 닫아도 새 창의 기록은 남는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  history.pushState({ __NA: true, tree: "trip" }, "", "/trips/1");
  await click("날씨 열기");
  await click("상세 닫기");
  expect(history.state.ktBack.above).toBe(1);
  await back();
  expect(opened()).toEqual([]);
  expect(location.pathname).toBe("/trips/1");
  await back();
  await expectNoTraceAfterRoute();
});

it("뒤 페이지에서 연 창이 앞 페이지까지 남아도 뒤로 가기로 닫힌다", async () => {
  render(<Screens />);
  await click("상세 열기");
  history.pushState({ __NA: true, tree: "trip" }, "", "/trips/1");
  await click("날씨 열기");
  history.go(-2);
  await settle();
  expect(location.pathname).toBe("/map");
  await back();
  expect(opened()).toEqual(["상세"]);
  await back();
  expect(opened()).toEqual([]);
  expect(location.pathname).toBe("/map");
});

it("닫으면서 전화 앱을 열어 정리하지 못한 기록에서 뒤로 가기가 헛돌지 않는다", async () => {
  render(<Screens />);
  await click("상세 열기");
  fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
  await act(async () => {});
  window.dispatchEvent(new Event("beforeunload"));
  await settle();
  expect(history.state.ktBack.above).toBe(1);
  await back();
  expect(location.pathname).toBe("/previous");
});

it("Popover는 뒤로 가기로 맨 위의 것만 닫고, 끄면 방문 기록을 남기지 않는다", async () => {
  function Station({ mobile }: { mobile?: boolean }) {
    const [open, setOpen] = useState(true);
    useBackDismiss({ open, onDismiss: () => setOpen(false) });
    return <>{open && <p>상세</p>}<Popover backDismiss={mobile}><PopoverTrigger>안내</PopoverTrigger><PopoverContent>설명</PopoverContent></Popover></>;
  }
  const view = render(<Station mobile />);
  await settle();
  await click("안내");
  expect(history.length).toBe(start + 2);
  // 열린 채 넓은 화면이 되면 이 풍선의 기록만 치우고 풍선은 그대로 둔다. 다시 좁아지면 다시 더한다.
  view.rerender(<Station mobile={false} />);
  await settle();
  expect(screen.getByText("설명")).toBeVisible();
  expect(history.state.ktBack.above).toBe(1);
  view.rerender(<Station mobile />);
  fireEvent.pointerUp(document.body);
  await settle();
  expect(history.state.ktBack.above).toBe(2);
  await back();
  expect(screen.queryByText("설명")).toBeNull();
  expect(screen.getByText("상세")).toBeVisible();
  await back();
  expect(screen.queryByText("상세")).toBeNull();
  await expectNoTrace();
});

it.each([
  ["앱", "auto"], ["브라우저", "auto"],
  ["앱", "manual"], ["브라우저", "manual"],
] as const)("닫으며 미룬 push와 replace 직후 %s에서 뒤로 가면 지도와 스크롤 복원 방식 %s를 유지한다", async (source, scroll) => {
  const previous = history.scrollRestoration;
  try {
    history.scrollRestoration = scroll;
    render(<Screens initial={["상세"]} />);
    await settle();
    // jsdom은 기록별 복원 방식을 저장하지 않는다. 창 아래 지도에 남은 값을 재현한다.
    history.scrollRestoration = "manual";
    fireEvent.click(screen.getByRole("button", { name: "상세 닫기" }));
    await Promise.resolve();
    history.pushState({ tree: "trip" }, "", "/trips/1");
    history.replaceState({ tree: "day" }, "", "/trips/1?day=1");
    if (source === "앱") history.back();
    else History.prototype.back.call(history);
    await settle();
    expect(location.pathname + location.search).toBe("/map?zoom=7");
    expect(history.scrollRestoration).toBe(scroll);
    await forward();
    expect(location.pathname + location.search).toBe("/trips/1?day=1");
  } finally {
    history.scrollRestoration = previous;
  }
});

it("정리 이동이 처리 중이면 앱의 뒤로 가기를 합치지 않고 뒤에 보낸다", async () => {
  render(<Screens initial={["상세", "날씨"]} />);
  await settle();
  // 정리 이동을 붙잡아 둔다. 도착하기 전에는 두 번째 이동이 실제 기록에 닿아선 안 된다.
  const go = history.go.bind(history);
  const travel = vi.spyOn(history, "go").mockImplementation(() => {});
  try {
    fireEvent.click(screen.getByRole("button", { name: "날씨 닫기" }));
    await pause(40);
    expect(travel).toHaveBeenCalledExactlyOnceWith(-1);
    history.back();
    await pause(40);
    expect(history.state.ktBack.above).toBe(2);
    go(-1);
    await settle();
    expect(opened()).toEqual([]);
    expect(location.pathname).toBe("/map");
    expect(history.state.ktBack.above).toBe(0);
  } finally {
    travel.mockRestore();
  }
});
