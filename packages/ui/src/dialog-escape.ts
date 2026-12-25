// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useRef, type Ref, type RefCallback } from "react";

/** 나보다 나중에 열린 창이 화면에 있는지. 창은 연 차례대로 body 끝에 붙는다. */
function covered(own: HTMLElement): boolean {
  return [...own.ownerDocument.querySelectorAll('[role="dialog"][data-state="open"], [role="alertdialog"][data-state="open"]')]
    .some((other) => (own.compareDocumentPosition(other) & (Node.DOCUMENT_POSITION_FOLLOWING | Node.DOCUMENT_POSITION_CONTAINED_BY)) === Node.DOCUMENT_POSITION_FOLLOWING);
}

/**
 * Radix는 창을 그린 뒤 한 박자 늦게 그 창에 Esc를 넘긴다. 그 사이에 누른 Esc는 아래 창을 닫아 쓰던 내용을 잃는다.
 * 위에 창이 떠 있으면 아래 창은 Esc를 받지 않는다.
 */
export function useCoveredEscape(ref: Ref<HTMLDivElement> | undefined, onEscapeKeyDown: ((event: KeyboardEvent) => void) | undefined) {
  const own = useRef<HTMLDivElement | null>(null);
  return {
    ref: useCallback<RefCallback<HTMLDivElement>>((node) => {
      own.current = node;
      if (typeof ref === "function") return ref(node);
      if (ref) ref.current = node;
      return undefined;
    }, [ref]),
    onEscapeKeyDown(event: KeyboardEvent) {
      if (own.current && covered(own.current)) event.preventDefault();
      else onEscapeKeyDown?.(event);
    },
  };
}
