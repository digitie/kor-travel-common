// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: pinvi@efc0db1837f16fee70336d430ae3fabe274cf87a apps/web/lib/useSheetSwipe.ts (GPL-3.0-or-later)
// Derived-From: useSheetSwipe
// Modified: 2026-12-25 — 앱의 끌기 손잡이를 `ignore`로 받고, 펼치지 않는 시트도 쓴다.
"use client";

import { type RefObject, useLayoutEffect, useRef, useState } from "react";

const DECIDE = 6;
/**
 * 머리의 단추에서는 이만큼 움직여야 민 것으로 본다. 6px에서 가져오면 손가락이 조금 흔들린 누름이 사라진다.
 * Chromium은 15px을 넘긴 첫 움직임을 막지 않으면 그 뒤로 막을 수 없으므로 이보다 크게 두지 않는다.
 */
const DECIDE_ON_CONTROL = 15;
const CONTROL = "a[href], button, input, select, textarea, label, summary, [role=button]";
const FLING = 0.5;
const SETTLE_MS = 180;
/** 미는 동안과 놓은 뒤에 시트에 직접 적는 값. 끝나면 모두 지운다. */
const MOVED = [
  "transform",
  "height",
  "transition-property",
  "transition-timing-function",
  "transition-duration",
];

/** 전체 높이로 펼칠 수 있는 시트만 셋을 함께 준다. 빼면 위로 미는 손짓은 내용 스크롤에 맡긴다. */
type SheetExpansion =
  | {
      expanded: boolean;
      /** 다 펼쳤을 때의 높이(px). */
      fullHeight: () => number;
      onExpand: () => void;
    }
  | { expanded?: undefined; fullHeight?: undefined; onExpand?: undefined };

export type SheetSwipeOptions = {
  /** 밀 시트. 아직 없으면 `null`. ref 대신 상태로 들고 있어야 시트가 생긴 때를 안다. */
  sheet: HTMLElement | null;
  /** 같은 시트에서 대상을 바꿀 때 이전 손짓과 예약한 닫기·펼치기를 취소한다. */
  contentKey?: string;
  /** 시트 안에서 스크롤하는 요소. */
  scrollSelector: string;
  /** 아래에서 올라온 시트일 때만 켠다. 넓은 화면의 옆 패널에서는 끈다. */
  enabled: boolean;
  /** 아래로 밀면 펼친 상태에서도 한 번에 닫는다. */
  onClose: () => void;
  /** 여기서 시작한 손짓은 받지 않는다(예: 줄을 끄는 손잡이). */
  ignore?: string;
} & SheetExpansion;

/** 초점이 있으면 자판이 열리는 칸. 고르거나 누르는 종류는 뺀다. */
const TYPING = 'input:not([type="checkbox" i], [type="radio" i], [type="button" i], [type="submit" i], [type="reset" i], [type="image" i], [type="file" i], [type="range" i], [type="color" i]), textarea, [contenteditable]';

/**
 * 손을 뗄 때까지만 `swiping`을 켠다. 미는 도중 화면을 돌려 훅이 꺼지거나 처음 닿은 요소가 사라져도 꺼지도록, 훅의 효과와 따로 그 요소에서 듣는다.
 * 손을 뗀 이벤트를 끝내 받지 못했으면 다음 손짓의 첫 손가락이 끈다.
 */
function hold(swiping: RefObject<boolean>, target: HTMLElement) {
  const listening = new AbortController();
  const { signal } = listening;
  const release = () => {
    swiping.current = false;
    listening.abort();
  };
  swiping.current = true;
  target.addEventListener("touchend", release, { signal });
  target.addEventListener("touchcancel", release, { signal });
  window.addEventListener("touchstart", (event) => { if (event.touches.length === 1) release(); }, { signal, capture: true, passive: true });
  return release;
}

/** 미는 도중 내용이 바뀌어 처음 닿은 요소가 빠지면 이벤트가 그 요소에만 오고 시트까지 올라오지 않는다. 그때만 그 요소에서 이어 받는다. */
function follow(sheet: HTMLElement, target: HTMLElement, move: (event: TouchEvent) => void, end: (event: TouchEvent) => void) {
  const listening = new AbortController();
  const { signal } = listening;
  const away = (handle: (event: TouchEvent) => void) => (event: TouchEvent) => { if (!sheet.contains(target)) handle(event); };
  target.addEventListener("touchmove", away(move), { signal, passive: false });
  target.addEventListener("touchend", away(end), { signal });
  target.addEventListener("touchcancel", away(end), { signal });
  return () => listening.abort();
}

const scrolls = (element: HTMLElement | null) =>
  element != null && element.scrollHeight > element.clientHeight && /auto|scroll/.test(getComputedStyle(element).overflowY);

/**
 * 아래에서 올라온 시트를 손가락으로 민다. 위로 밀면 펼치고 이어서 스크롤하며, 아래로 밀면 닫는다.
 * 머리(`[data-sheet-grab]`)는 그 안에서 스크롤한 칸이 아니면 언제나, 내용은 맨 위에 있을 때 시작한 밀기만 아래로 받는다.
 * 낮은 화면처럼 시트가 통째로 스크롤되면 내용은 시트도 맨 위에 있어야 아래로 받는다.
 * 손짓만 맡는다. 같은 일을 하는 단추, 시트의 모양과 높이, 뒤로 가기는 앱이나 `DetailSheet`가 갖는다.
 * 돌려주는 ref는 미는 동안 `true`이고 손을 떼면 반드시 풀린다. 다른 끌기가 같은 손짓을 한 번 더 처리하지 않게 할 때 본다.
 */
export function useSheetSwipe({ sheet, contentKey, scrollSelector, enabled, onClose, ignore, ...expansion }: SheetSwipeOptions): RefObject<boolean> {
  const swiping = useRef(false);
  // 회전으로 밀기만 꺼질 때는 손을 뗄 때까지 포인터를 막되 새 대상의 조작은 막지 않는다.
  const release = useRef<(() => void) | undefined>(undefined);
  useLayoutEffect(() => () => {
    release.current?.();
    release.current = undefined;
  }, [contentKey]);
  const latest = useRef({ expansion, onClose, ignore });
  useLayoutEffect(() => {
    latest.current = { expansion, onClose, ignore };
  });
  useLayoutEffect(() => {
    if (!sheet || !enabled) return;
    const quick = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : SETTLE_MS;
    let touch: {
      x: number;
      y: number;
      grab: boolean;
      decide: number;
      atTop: boolean;
      height: number;
      scroller: HTMLElement | null;
      /** 밀기 전 내용의 자리. */
      scrolled: number;
      mode: "wait" | "swipe" | "off";
      dy: number;
      trail: { y: number; at: number }[];
      target: HTMLElement;
    } | null = null;
    let unfollow = () => {};
    let timer = 0;
    let frame = 0;
    /** 앞 손짓이 예약한 정리를 거둔다. 남기면 다시 미는 시트의 값을 지워 자리가 튄다. */
    const drop = () => {
      window.clearTimeout(timer);
      cancelAnimationFrame(frame);
    };
    const clear = () => {
      for (const name of MOVED) sheet.style.removeProperty(name);
    };
    const settle = (style: Record<string, string>, done?: () => void) => {
      sheet.style.transitionProperty = "transform, height";
      sheet.style.transitionTimingFunction = "ease-out";
      sheet.style.transitionDuration = `${quick}ms`;
      for (const [name, value] of Object.entries(style)) sheet.style.setProperty(name, value);
      timer = window.setTimeout(() => {
        frame = requestAnimationFrame(clear);
        done?.();
      }, quick);
    };
    const start = (event: TouchEvent) => {
      if (event.touches.length !== 1) {
        if (touch?.mode === "swipe") settle({ transform: "none", height: `${touch.height}px` });
        release.current?.();
        touch = null;
        return;
      }
      drop();
      clear();
      const target = event.target as HTMLElement;
      const { ignore: skip } = latest.current;
      const body = sheet.querySelector<HTMLElement>(scrollSelector);
      const scroller = !scrolls(body) && scrolls(sheet) ? sheet : body;
      const typing = document.activeElement?.matches(TYPING);
      let atTop = sheet.scrollTop <= 0;
      for (let node: HTMLElement | null = target; node && node !== sheet; node = node.parentElement)
        if (node.scrollTop > 0) atTop = false;
      const at = event.touches[0]!;
      const head = target.closest("[data-sheet-grab]");
      let grab = head != null;
      // 머리 안에서 따로 스크롤한 칸(긴 이름)은 맨 위로 돌아온 뒤에 민다.
      for (let node: HTMLElement | null = target; grab && node && node !== head; node = node.parentElement)
        if (node.scrollTop > 0) grab = false;
      touch = {
        x: at.clientX,
        y: at.clientY,
        grab,
        decide: grab && target.closest(CONTROL) ? DECIDE_ON_CONTROL : DECIDE,
        atTop,
        height: sheet.offsetHeight,
        scroller,
        scrolled: scroller?.scrollTop ?? 0,
        // 입력 중(자판이 열린 때), `⋯` 같은 작은 창이 열린 때, 앱이 뺀 곳에서는 밀지 않는다.
        mode:
          typing ||
          sheet.querySelector('[aria-haspopup][data-state="open"]') ||
          (skip && target.closest(skip))
            ? "off"
            : "wait",
        dy: 0,
        trail: [],
        target,
      };
      unfollow();
      unfollow = follow(sheet, target, move, end);
    };
    const move = (event: TouchEvent) => {
      const state = touch;
      if (!state || state.mode === "off") return;
      // 안쪽(줄 끌기 등)이 이미 가져간 움직임이다.
      if (state.mode === "wait" && event.defaultPrevented) return void (state.mode = "off");
      const { expansion: expand } = latest.current;
      const at = event.touches[0]!;
      const dx = at.clientX - state.x;
      const dy = at.clientY - state.y;
      if (state.mode === "wait") {
        if (Math.hypot(dx, dy) < state.decide) return;
        const down = dy > 0 && (state.grab || state.atTop);
        const up = dy < 0 && expand.expanded === false;
        if (Math.abs(dx) > Math.abs(dy) || !(down || up) || !event.cancelable) {
          state.mode = "off";
          return;
        }
        state.mode = "swipe";
        release.current = hold(swiping, state.target);
        sheet.style.transitionDuration = "0s";
      }
      event.preventDefault();
      state.dy = dy;
      state.trail = [
        ...state.trail.filter((p) => event.timeStamp - p.at < 80),
        { y: at.clientY, at: event.timeStamp },
      ];
      if (dy >= 0) {
        sheet.style.height = `${state.height}px`;
        sheet.style.transform = `translateY(${dy}px)`;
      } else if (expand.expanded === false) {
        const full = expand.fullHeight();
        const height = Math.min(full, state.height - dy);
        sheet.style.transform = "none";
        sheet.style.height = `${height}px`;
        // 다 펼친 뒤 남은 만큼은 그대로 내용 스크롤로 이어진다.
        if (!state.grab && state.scroller)
          state.scroller.scrollTop = state.scrolled + Math.max(0, state.height - dy - full);
      }
    };
    const end = (event: TouchEvent) => {
      const state = touch;
      touch = null;
      release.current?.();
      if (state?.mode !== "swipe") return;
      const first = state.trail[0];
      const last = state.trail[state.trail.length - 1];
      const speed =
        first && last && last.at > first.at && event.timeStamp - last.at < 100
          ? (last.y - first.y) / (last.at - first.at)
          : 0;
      const { onClose: close, expansion: expand } = latest.current;
      if (event.type === "touchcancel")
        return settle({ transform: "none", height: `${state.height}px` });
      if (
        state.dy > 0 &&
        speed > -FLING &&
        (state.dy > Math.min(120, state.height / 4) || (speed > FLING && state.dy > 24))
      )
        return settle({ transform: "translateY(100%)" }, close);
      if (expand.onExpand && state.dy < 0 && speed < FLING && (state.dy < -48 || speed < -FLING))
        return settle({ height: `${expand.fullHeight()}px` }, expand.onExpand);
      settle({ transform: "none", height: `${state.height}px` });
    };
    sheet.addEventListener("touchstart", start, { passive: true });
    sheet.addEventListener("touchmove", move, { passive: false });
    sheet.addEventListener("touchend", end);
    sheet.addEventListener("touchcancel", end);
    return () => {
      unfollow();
      drop();
      clear();
      sheet.removeEventListener("touchstart", start);
      sheet.removeEventListener("touchmove", move);
      sheet.removeEventListener("touchend", end);
      sheet.removeEventListener("touchcancel", end);
    };
  }, [sheet, enabled, scrollSelector, contentKey]);
  return swiping;
}

export interface DetailSheetSwipeOptions {
  /** DetailSheet에도 전달할 상세 대상의 ID. */
  contentKey?: string;
  enabled: boolean;
  expanded: boolean;
  fullHeight: (sheet: HTMLElement) => number;
  onExpandedChange: (expanded: boolean) => void;
  onClose: () => void;
}

/**
 * 본문까지 손가락으로 미는 상세 화면에서만 쓴다. 반환값을 DetailSheet에 펼쳐 준다.
 * 머리글과 손잡이의 포인터가 같은 손짓을 먼저 끝내도 높이나 닫기 단계는 한 번만 바꾼다.
 */
export function useDetailSheetSwipe({ contentKey, enabled, expanded, fullHeight, onExpandedChange, onClose }: DetailSheetSwipeOptions) {
  const [sheet, ref] = useState<HTMLElement | null>(null);
  const swiping = useSheetSwipe({
    sheet, contentKey, scrollSelector: '[data-slot="detail-sheet-body"]', enabled, expanded, onClose,
    fullHeight: () => sheet ? fullHeight(sheet) : window.innerHeight,
    onExpand: () => onExpandedChange(true),
  });
  return {
    ref, expanded, ...(contentKey === undefined ? {} : { contentKey }),
    onExpandedChange: (next: boolean) => { if (!swiping.current) onExpandedChange(next); },
    onClose: () => { if (!swiping.current) onClose(); },
  };
}
