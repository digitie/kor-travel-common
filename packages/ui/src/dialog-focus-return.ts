// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-concierge@c016447d7e017e3974e571b9d19eb7a8b7bd25d9 frontend/src/lib/dialog-focus-return.ts (GPL-3.0-or-later)
// Derived-From: useDialogFocusReturn
// Modified: 2026-12-16 — 초기·복귀 대상과 호출 요소가 사라졌을 때의 대체 대상을 선택할 수 있게 한다.
"use client";

import { useRef, type RefObject } from "react";

type FocusTarget = RefObject<HTMLElement | null> | (() => HTMLElement | null);
type FocusOptions = {
  initialFocus?: FocusTarget;
  finalFocus?: FocusTarget;
  fallbackFocus?: FocusTarget;
  onOpenAutoFocus?: (event: Event) => void;
  onCloseAutoFocus?: (event: Event) => void;
};

function resolve(target?: FocusTarget) {
  return typeof target === "function" ? target() : target?.current;
}

function focus(target: HTMLElement | null | undefined): boolean {
  if (!target?.isConnected || target === document.body || target.matches(":disabled, [aria-disabled=true]") ||
      target.closest("[hidden], [inert], [aria-hidden=true]")) return false;
  target.focus({ preventScroll: true });
  return document.activeElement === target;
}

/**
 * 별도 Trigger 없이 여는 DialogContent와 AlertDialogContent에 두 핸들러를 함께 전달한다.
 * 소비자가 preventDefault로 직접 처리하거나 다른 곳으로 초점을 옮겼으면 복귀를 강제하지 않는다.
 */
export function useDialogFocusReturn({
  initialFocus, finalFocus, fallbackFocus, onOpenAutoFocus, onCloseAutoFocus,
}: FocusOptions = {}) {
  const opener = useRef<HTMLElement | null>(null);
  return {
    onOpenAutoFocus(event: Event) {
      const active = document.activeElement;
      opener.current = active instanceof HTMLElement && active !== document.body ? active : null;
      onOpenAutoFocus?.(event);
      if (event.defaultPrevented) return;
      const target = resolve(initialFocus);
      if (event.currentTarget instanceof HTMLElement && !event.currentTarget.contains(target ?? null)) return;
      if (focus(target)) event.preventDefault();
    },
    onCloseAutoFocus(event: Event) {
      const origin = opener.current;
      opener.current = null;
      onCloseAutoFocus?.(event);
      if (event.defaultPrevented) return;
      // Radix의 닫힘 처리가 지연되는 동안 다른 창이나 이동한 페이지가 이미 초점을 받았을 수 있다.
      const active = document.activeElement;
      if (active && active !== document.body && active !== origin) {
        event.preventDefault();
        return;
      }
      if (focus(resolve(finalFocus)) || focus(origin) || focus(resolve(fallbackFocus))) event.preventDefault();
    },
  };
}
