// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffectEvent, useLayoutEffect, useMemo, useSyncExternalStore } from "react";
// react-doctor-disable-next-line react-doctor/no-flush-sync -- 앱이 닫았는지 거절했는지 같은 이벤트 안에서 알아야 다음 뒤로 가기가 페이지를 벗어나지 않는다.
import { flushSync } from "react-dom";

declare const process: { env: { NODE_ENV?: string } } | undefined;

/**
 * 열린 창마다 같은 주소의 방문 기록을 하나 두고, 뒤로 가기가 오면 마지막에 연 창만 닫는다.
 *
 * 기록에는 "이 페이지에서 몇 번째 창의 기록인가"를 적고, 창에는 어느 묶음에 기록했는지를 적는다. 창이 열리고 닫힐 때마다
 * 둘을 맞추므로(settle) 어떤 방법으로 닫아도, 두 개를 함께 닫아도, 바로 다른 창을 열어도 남는 기록이 없다.
 */
const KEY = "ktBack";
type Mark = {
  /** 같은 페이지 자리에서 이어서 더한 기록의 묶음. 나중에 만든 묶음이 방문 기록에서도 뒤에 있으므로 만든 시각을 쓴다. */
  id: number;
  /** 묶음의 첫 자리(원래 페이지)에서 몇 칸 위인가. */
  above: number;
  /** 창이 열린 동안 주소나 라우터 상태가 바뀌었다. 옆 칸으로 옮길 때 함께 가져간다. */
  changed?: boolean;
  /** 위에 기록을 더하기 전의 스크롤 복원 방식. */
  scroll?: ScrollRestoration;
};
type Entry = { mark?: Mark; state: unknown; href: string };
/** `group`은 이 창의 기록이 있는 묶음이다. 없으면 아직 기록하지 않았다. */
type Layer = { order: number; dismiss: () => void; group?: number; closed?: boolean };
type Move = {
  /** 도착할 자리(above). 더 아래에 닿으면 그만큼은 그 사이 사용자가 누른 뒤로 가기다. */
  target: number;
  /** 이동이 끝난 뒤 순서대로 실행할 다른 코드의 기록 변경. */
  calls: (() => void)[];
  timer: ReturnType<typeof setTimeout>;
  started: boolean;
  queuedPush: boolean;
};

const layers: Layer[] = [];
let sequence = 0;
let lastGroup = 0;
let push: History["pushState"] | undefined;
let replace: History["replaceState"];
/** 마지막으로 확인한 자리. 뒤로 가기가 온 뒤에는 떠난 자리를 읽을 수 없어 따로 기억한다. */
let here: Entry;
/** 우리가 요청한 이동. 끝날 때까지 다른 코드의 기록 추가는 미룬다. */
let moving: Move | undefined;
let scheduled = false;
let leaving = false;
/** 방문 기록을 이동한 뒤 아직 사용자 조작이 없다. */
let untouched = false;
/**
 * 라우터보다 먼저 popstate를 받는가. Firefox와 WebKit은 capture 등록을 앞세우지만, Chromium은 window에서 등록한 순서대로
 * 부르므로 `BackDismissRoot`가 첫 화면과 함께 연결됐을 때만 먼저다. 나중이면 라우터가 우리의 정리 이동까지 사용자의 이동으로 보고
 * 진행 중인 이동을 끊는다. 그때는 닫힌 창의 기록을 바로 치우지 않고, 다음 이동이 그 자리를 쓰거나 건너뛰게 한다.
 */
let first = false;
/** `BackDismissRoot`가 첫 화면과 함께 연결됐다. 없어도 `first`인 브라우저가 있어 경고에는 따로 쓴다. */
let rooted = false;
let warned = false;
/** 라우터에 고친 주소를 알리려고 우리가 보낸 popstate다. */
let telling = false;
/** 라우터가 popstate를 먼저 받아 그린 화면에서 줄어든 창의 수. 이 창들은 이번 뒤로 가기가 이미 닫았다. */
let gone = 0;

function entry(): Entry {
  const state: unknown = history.state;
  const mark = state && typeof state === "object" && KEY in state ? (state[KEY] as Mark) : undefined;
  return { mark, state, href: location.href };
}

function marked(state: unknown, mark: Mark | undefined) {
  const { [KEY]: _old, ...rest } = (state && typeof state === "object" ? state : {}) as Record<string, unknown>;
  return mark ? { ...rest, [KEY]: mark } : state && typeof state === "object" ? rest : state;
}

function write(mark: Mark, from = entry()) {
  replace(marked(from.state, mark), "", from.href);
  here = entry();
}

/** 개발 모드에서 루트 없이 창을 열면 한 번 알린다. 번들러가 `process.env.NODE_ENV`를 상수로 바꿔 운영 빌드에는 남지 않는다. */
function warnWithoutRoot() {
  if (typeof process === "undefined" || process.env.NODE_ENV !== "development" || rooted || warned) return;
  warned = true;
  console.warn("[back-dismiss] BackDismissRoot가 첫 화면과 함께 연결되지 않았습니다. 최상위 app/layout.tsx의 <body> 바로 아래에 두세요. 없으면 주소로 여닫는 창이 뒤로 가기로 닫히지 않을 수 있습니다. 이미 두었다면 Suspense 안에 있는지, 첫 화면의 hydration 오류가 있는지 확인하세요.");
}

/** 이 페이지에서 뒤로 가기로 닫을 창. 다른 페이지에 기록한 창은 그 페이지로 돌아갔을 때 닫는다. */
const closable = (mark: Mark | undefined) => layers.filter(({ group }) => !group || group === mark?.id);

/** 자리가 바뀌었는데 아직 popstate를 받지 못했다. 먼저 받은 라우터가 화면을 그리고 기록을 고치는 중이다. */
function passed() {
  const { mark } = entry();
  return mark?.id !== here.mark?.id || mark?.above !== here.mark?.above;
}

/** 이 자리에 기록한 열린 창의 수. */
const count = (mark: Mark | undefined) => layers.filter(({ group }) => group && group === mark?.id).length;

/** Navigation API가 없으면 비어 있어 갈 자리가 있는지 알 수 없다. */
const reach = () => (window as { navigation?: { canGoBack: boolean; canGoForward: boolean } }).navigation;

/**
 * 창이 사라진 뒤에 기록을 치우므로 컴포넌트가 없어져도 취소하지 않는다. 시험 환경(jsdom)이 먼저 끝나 window가 없으면 그만둔다.
 */
function later(run: () => void, ms = 0) {
  return setTimeout(() => {
    if (typeof window !== "undefined") run();
  }, ms);
}

function schedule() {
  if (scheduled) return;
  scheduled = true;
  queueMicrotask(() => {
    scheduled = false;
    settle();
  });
}

function move(delta: number) {
  // 창을 닫고 바로 새 문서로 가는 화면이 있다. go()가 그 이동을 지우므로 조금 기다리고, 그 사이 이동이 시작되면 그만둔다.
  const timer = later(() => {
    moving!.started = true;
    // 갈 자리가 없으면 popstate가 오지 않는다. 그때는 지금 자리를 원래 페이지로 보고 계속한다.
    moving!.timer = later(() => {
      for (const layer of layers) if (layer.group === here.mark!.id) layer.group = undefined;
      write({ ...here.mark!, above: 0 });
      resume();
      schedule();
    }, 1000);
    history.go(delta);
  }, delta < 0 ? 20 : 0);
  moving = { target: here.mark!.above + delta, calls: [], timer, started: false, queuedPush: false };
}

function resume() {
  if (!moving) return;
  const { calls, timer } = moving;
  moving = undefined;
  clearTimeout(timer);
  for (const call of calls) call();
}

/** 지금 자리의 기록 수를 열린 창의 수에 맞춘다. */
function settle() {
  // 문서를 떠나는 중에 기록을 움직이면 그 이동이 취소된다. 돌아왔을 때 맞춘다.
  if (moving || leaving || document.visibilityState === "hidden") return;
  if (passed()) {
    // popstate는 같은 차례에 이어서 온다. 오지 않으면 우리를 거치지 않은 기록 변경이므로 지금 자리에서 다시 맞춘다.
    later(() => {
      if (!passed()) return;
      here = entry();
      gone = 0;
      schedule();
    });
    return;
  }
  here = entry();
  let { mark } = here;
  const above = mark?.above ?? 0;
  const waiting: Layer[] = [];
  let recorded = 0;
  for (const layer of layers) {
    // 뒤에 있는 페이지에 기록한 창이 이 페이지까지 남았다. 그 기록은 앞으로 가기 쪽에 있으므로 여기에 다시 둔다.
    if (mark && layer.group && layer.group > mark.id) layer.group = undefined;
    if (!layer.group) waiting.push(layer);
    else if (layer.group === mark?.id) recorded++;
  }
  // 앱이 닫기를 거절했다. 방금 지나온 기록으로 돌아간다.
  if (recorded > above) return move(recorded - above);
  // 닫힌 창의 기록이 남아 있으면 새로 열린 창이 이어서 쓴다.
  while (recorded < above && waiting.length) {
    waiting.shift()!.group = mark!.id;
    recorded++;
  }
  if (recorded < above && first) return move(recorded - above);
  // 이 이벤트를 듣는 페이지를 뒤로 가기 캐시에서 빼는 브라우저가 있어 창이나 남은 기록이 있는 동안만 듣는다.
  if (layers.length) window.addEventListener("beforeunload", onBeforeUnload);
  else window.removeEventListener("beforeunload", onBeforeUnload);
  if (layers.length) warnWithoutRoot();
  // Chrome의 뒤로 가기 버튼은 사용자 조작 없이 더한 기록과 그 아래를 건너뛴다. 아래 창의 기록까지 잃지 않게 다음 조작을 기다린다.
  // 그 전에 온 뒤로 가기는 아래 창의 기록을 쓰고, 이 창만 닫은 뒤 되돌린다.
  if (!waiting.length || (untouched && above)) return;
  if (!above) mark = { id: lastGroup = Math.max(Date.now(), lastGroup + 1), above: 0 };
  for (const layer of waiting) {
    // 같은 페이지의 기록을 오갈 때 브라우저가 옛 스크롤 위치로 되돌리지 않게 한다.
    const scroll = mark!.scroll ?? history.scrollRestoration;
    write({ ...mark!, scroll });
    history.scrollRestoration = "manual";
    mark = { id: mark!.id, above: mark!.above + 1 };
    push!(marked(history.state, mark), "");
    history.scrollRestoration = scroll;
    here = entry();
    layer.group = mark.id;
  }
}

function onPopState(event: PopStateEvent) {
  if (telling) return;
  const from = here;
  const closed = Math.max(gone, 0);
  gone = 0;
  here = entry();
  untouched = true;
  const { mark } = here;
  if (!mark || mark.id !== from.mark?.id) {
    // 다른 페이지로 갔거나 다른 페이지에서 돌아왔다. 라우터가 처리한 뒤 닫힌 창의 기록만 건너뛴다.
    resume();
    return schedule();
  }
  // 같은 페이지의 기록이다. 라우터가 이동으로 보고 진행 중인 이동을 취소하거나 화면을 되돌리지 않게 한다.
  event.stopImmediatePropagation();
  // 라우터가 이 자리의 주소로 창을 닫았으면 그 주소가 맞다. 열린 동안의 주소를 되살리지 않는다.
  if (from.mark.changed && !closed) {
    write({ ...mark, changed: true }, from);
    // 먼저 받은 라우터는 이 자리의 옛 주소로 돌아갔다. 고친 주소를 다시 읽게 한다.
    if (!first) {
      telling = true;
      window.dispatchEvent(new PopStateEvent("popstate", { state: history.state }));
      telling = false;
    }
  }
  // 미룬 push가 새 기록에 현재 복원 방식을 물려준다. 그 뒤에는 원래 자리를 고칠 수 없으므로
  // 앱의 정리 이동과 브라우저의 선행 이동 모두 새 기록을 쓰기 전에 복원한다.
  if (moving?.queuedPush && mark.above === moving.target && mark.scroll) {
    history.scrollRestoration = mark.scroll;
  }
  // 기다리는 사이에 온 뒤로 가기는 이미 닫힌 창 다음의 요청이다. 예정한 이동을 그대로 더하면 원래 갈 곳에 닿는다.
  if (moving && !moving.started) {
    // 닫으며 요청한 새 페이지가 대기 중인데 사용자가 먼저 원래 자리에 왔다.
    // 정리를 한 칸 더 하지 않고 새 페이지를 기록한 뒤 그곳에서 한 번 돌아온다.
    if (moving.queuedPush && mark.above === moving.target) {
      resume();
      history.back();
    }
    return;
  }
  // Safari는 popstate가 끝난 뒤 스크롤을 되돌리므로 그다음에 원래 방식으로 바꾼다.
  const { scroll } = mark;
  if (scroll) later(() => {
    const now = entry().mark;
    if (now?.id === mark.id && now.above === mark.above) history.scrollRestoration = scroll;
  });
  const expected = moving?.target ?? from.mark.above;
  resume();
  const open = closable(mark).length;
  // 앞으로 가기로 닫힌 창의 기록에 왔다. 그 앞에 다른 페이지가 있으면 거기까지 간다.
  if (mark.above > expected && mark.above > open && reach()?.canGoForward) return move(1);
  let steps = expected - mark.above - closed;
  for (; steps > 0; steps--) {
    const top = closable(mark).at(-1);
    if (!top) break;
    flushSync(top.dismiss);
    // 앱이 닫지 않았다(저장하지 않은 내용, 저장 중). settle이 방금 지나온 기록으로 되돌린다.
    if (!top.closed) return schedule();
  }
  // 치우지 못한 기록(닫으면서 연 전화 앱 등)에서 눌렀다. 헛돌지 않게 그만큼 더 간다.
  const stale = Math.min(steps, expected - open);
  if (stale > 0) {
    // 앞에 이 사이트의 페이지가 없다. 다른 사이트면 문서를 떠나고, 새 탭이면 아무 일도 없으므로 도착을 기다리지 않는다.
    if (!mark.above && reach()?.canGoBack === false) return history.go(-stale);
    return move(-mark.above - stale);
  }
  schedule();
}

/** 창을 닫으면서 새 문서로 이동할 때, 바로 이어지는 기록 정리가 그 이동을 취소하지 않게 한 번 건너뛴다. */
function onBeforeUnload() {
  leaving = true;
  setTimeout(() => { leaving = false; });
  if (!moving?.started) resume();
}

/** 브라우저가 사용자 조작으로 인정하는 입력이 오면 미룬 기록을 더한다. 터치는 손을 뗄 때 인정되므로 pointerdown은 보지 않는다. */
function onInput(event: Event) {
  if (!untouched || navigator.userActivation?.isActive === false) return;
  // Alt+←처럼 뒤로 가기에 쓰는 키는 조작이 아니다.
  if (event instanceof KeyboardEvent && (event.altKey || event.ctrlKey || event.metaKey || /^(Alt|Control|Meta|Shift|Escape|Browser.*|GoBack)$/.test(event.key))) return;
  untouched = false;
  if (layers.length) schedule();
}

/** window의 capture 등록을 먼저 부르는 브라우저인가. */
function capturesFirst() {
  let captured = false;
  let result = false;
  const type = "kt-back-order";
  window.addEventListener(type, () => { result = captured; }, { once: true });
  window.addEventListener(type, () => { captured = true; }, { once: true, capture: true });
  window.dispatchEvent(new Event(type));
  return result;
}

/** 이 훅을 쓰는 화면에서만 한 번 연결한다. */
function connect() {
  if (push) return schedule();
  push = history.pushState.bind(history);
  replace = history.replaceState.bind(history);
  here = entry();
  first = capturesFirst();
  // 일부 엔진은 history.go가 끝나기 전에 호출한 back을 같은 이동으로 합친다.
  // 닫힌 창을 정리하거나 거절한 창의 기록을 복원할 때 앱의 요청을 순서대로 보낸다.
  const back = history.back.bind(history);
  history.back = () => {
    if (moving) return void moving.calls.push(back);
    back();
  };
  history.pushState = (...call) => {
    if (moving) {
      moving.queuedPush = true;
      moving.calls.push(() => history.pushState(...call));
      return;
    }
    const [state, title, url] = call;
    const { mark } = entry();
    // 닫힌 창의 기록이 맨 끝에 남아 있으면 새 페이지가 그 자리를 쓴다. 바뀐 주소가 이 자리에만 있으면 돌아올 때 필요하므로 남긴다.
    const reuse = !first && mark && !mark.changed && mark.above > count(mark) && reach()?.canGoForward === false;
    (reuse ? replace : push!)(marked(state, undefined), title, url);
    here = entry();
  };
  history.replaceState = (...call) => {
    // 미룬 추가 다음에 온 교체는 새 페이지의 것이다. 순서를 지킨다.
    if (moving?.queuedPush) return void moving.calls.push(() => history.replaceState(...call));
    const [state, title, url] = call;
    const { mark } = entry();
    if (passed()) {
      // 라우터가 우리보다 먼저 popstate를 받아 도착한 자리를 고친다. 떠난 자리는 우리 차례까지 기억한다.
      first = false;
      rooted = false;
      return replace(marked(state, mark), title, url);
    }
    replace(marked(state, mark && { ...mark, changed: true }), title, url);
    here = entry();
  };
  window.addEventListener("popstate", onPopState, true);
  window.addEventListener("pagehide", () => { leaving = true; }, true);
  window.addEventListener("pageshow", (event) => {
    // 처음 읽을 때의 pageshow는 이미 시작한 정리보다 늦게 올 수 있다. 이전 화면 캐시에서 돌아온 때만 다시 맞춘다.
    if (!event.persisted) return;
    leaving = false;
    here = entry();
    // 떠나면서 끊긴 이동은 popstate가 오지 않는다. 기다리던 기록 변경을 실행하고 돌아온 자리에서 맞춘다.
    resume();
    schedule();
  }, true);
  for (const type of ["pointerup", "keydown", "click"]) window.addEventListener(type, onInput, true);
  document.addEventListener("visibilitychange", schedule);
  schedule();
}

export interface BackDismissOptions {
  open: boolean;
  /**
   * 뒤로 가기로 닫기를 요청한다. 닫기 버튼과 같은 함수를 준다. 닫지 않으면(저장하지 않은 내용을 묻거나 저장 중이면)
   * `open`을 그대로 둔다. 방문 기록은 원래대로 돌아오고, 나중에 닫혀도 남지 않는다.
   */
  onDismiss: () => void;
}

/** 뒤로 가기로 마지막에 연 창 하나만 닫는다. 열려 있지 않을 때도 호출해 두면 새로 고침 뒤 남은 기록을 치운다. */
export function useBackDismiss({ open, onDismiss }: BackDismissOptions) {
  const dismiss = useEffectEvent(onDismiss);
  // effect는 자식이 먼저 실행된다. 함께 열린 부모와 자식도 바깥 창이 아래에 오도록 렌더 순서를 쓴다.
  const order = useMemo(() => (open ? ++sequence : 0), [open]);
  useLayoutEffect(connect, []);
  useLayoutEffect(() => {
    if (!order) return;
    const layer: Layer = { order, dismiss: () => dismiss() };
    layers.push(layer);
    layers.sort((a, b) => a.order - b.order);
    if (passed()) gone--;
    schedule();
    return () => {
      layer.closed = true;
      layers.splice(layers.indexOf(layer), 1);
      if (passed()) gone++;
      schedule();
    };
  }, [order]);
}

const subscribe = () => () => {};

/**
 * 루트 레이아웃의 `<body>` 바로 아래에 한 번 둔다. 라우터보다 먼저 연결돼 창을 닫는 이동을 라우터에 보이지 않게 하고,
 * 창이 없는 화면에서도 새로 고침이나 링크 이동 뒤 남은 기록을 치운다.
 */
export function BackDismissRoot() {
  // 서버가 그린 첫 화면과 함께 연결되면 라우터의 effect보다 먼저 등록된다. 링크로 옮긴 뒤 나타나면 이미 늦었다.
  const hydrating = useSyncExternalStore(subscribe, () => false, () => true);
  useLayoutEffect(() => {
    connect();
    if (hydrating) first = rooted = true;
  }, [hydrating]);
  return null;
}

/** 뒤로 가기와 같은 순서로 마지막 창에 닫기를 요청한다. Escape를 직접 처리하는 화면에 쓴다. */
export function dismissTopLayer() {
  layers.at(-1)?.dismiss();
}
