// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-concierge@c016447d7e017e3974e571b9d19eb7a8b7bd25d9 frontend/src/lib/dialog-focus-return.ts (GPL-3.0-or-later)
// Derived-From: useDialogFocusReturn
// Modified: 2026-12-16 — 초기·복귀 대상과 호출 요소가 사라졌을 때의 대체 대상을 선택할 수 있게 한다; 2026-12-25 — 연 요소가 든 창이 먼저 닫혔으면 그 창을 연 요소로 돌아간다.
"use client";

import { useRef, type RefObject } from "react";

type FocusTarget = RefObject<HTMLElement | null> | (() => HTMLElement | null);
type FocusOptions = {
  initialFocus?: FocusTarget;
  finalFocus?: FocusTarget;
  fallbackFocus?: FocusTarget;
  /** 창에 딸린 단추. 누른 단추가 초점을 받지 않는 브라우저(Safari)에서도 그 단추로 돌아간다. */
  trigger?: (content: HTMLElement) => HTMLElement | null;
  onOpenAutoFocus?: (event: Event) => void;
  onCloseAutoFocus?: (event: Event) => void;
};

function resolve(target?: FocusTarget) {
  return typeof target === "function" ? target() : target?.current;
}

function focus(target: HTMLElement | null | undefined): boolean {
  // 확인을 누른 뒤 처리 중(`aria-busy`)인 단추는 초점을 받는다. 다른 곳으로 보내면 결과를 기다리던 자리를 잃는다.
  if (!target?.isConnected || target === document.body || target.matches(":disabled, [aria-disabled=true]:not([aria-busy=true])") ||
      target.closest("[hidden], [inert], [aria-hidden=true]")) return false;
  target.focus({ preventScroll: true });
  return document.activeElement === target;
}

/** 열린 창과 그 창을 연 요소. */
const openers = new WeakMap<Element, HTMLElement>();

/** 연 요소, 그 요소가 든 창을 연 요소의 차례. 메뉴에서 상세를 열면 메뉴가 먼저 사라지므로 메뉴를 연 단추까지 기억한다. */
function openerChain(active: Element | null): HTMLElement[] {
  const chain = new Set<HTMLElement>();
  let node = active instanceof HTMLElement && active !== document.body ? active : undefined;
  while (node && !chain.has(node)) {
    chain.add(node);
    let box = node.parentElement;
    while (box && !openers.has(box)) box = box.parentElement;
    node = box ? openers.get(box) : undefined;
  }
  return [...chain];
}

/**
 * 별도 Trigger 없이 여는 DialogContent와 AlertDialogContent에 두 핸들러를 함께 전달한다.
 * 소비자가 preventDefault로 직접 처리하거나 다른 곳으로 초점을 옮겼으면 복귀를 강제하지 않는다.
 */
export function useDialogFocusReturn({
  initialFocus, finalFocus, fallbackFocus, trigger, onOpenAutoFocus, onCloseAutoFocus,
}: FocusOptions = {}) {
  const opener = useRef<HTMLElement[]>([]);
  /** 열 때 초점이 있던 요소. */
  const before = useRef<Element | null>(null);
  return {
    onOpenAutoFocus(event: Event) {
      before.current = document.activeElement;
      const button = event.currentTarget instanceof HTMLElement ? trigger?.(event.currentTarget) : null;
      opener.current = [...new Set([...openerChain(button ?? null), ...openerChain(before.current)])];
      if (event.currentTarget instanceof HTMLElement && opener.current[0]) openers.set(event.currentTarget, opener.current[0]);
      onOpenAutoFocus?.(event);
      if (event.defaultPrevented) return;
      const target = resolve(initialFocus);
      if (event.currentTarget instanceof HTMLElement && !event.currentTarget.contains(target ?? null)) return;
      if (focus(target)) event.preventDefault();
    },
    onCloseAutoFocus(event: Event) {
      const origins = opener.current;
      opener.current = [];
      onCloseAutoFocus?.(event);
      if (event.defaultPrevented) return;
      // Radix의 닫힘 처리가 지연되는 동안 다른 창이나 이동한 페이지가 이미 초점을 받았을 수 있다.
      const active = document.activeElement;
      if (active && active !== document.body && active !== origins[0] && active !== before.current) {
        event.preventDefault();
        return;
      }
      if (focus(resolve(finalFocus)) || origins.some(focus) || focus(resolve(fallbackFocus))) event.preventDefault();
    },
  };
}
