// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useLayoutEffect, useState, type RefObject } from "react";

/** 칸이 스크롤되는지 지금 한 번, 그리고 칸의 크기나 안의 내용이 바뀔 때마다 알린다. 돌려주는 함수로 그만둔다. */
function watchScrolls(node: HTMLElement, report: (scrolls: boolean) => void) {
  if (typeof ResizeObserver === "undefined") return undefined;
  const measure = () => report(node.scrollHeight > node.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(node).overflowY));
  const sizes = new ResizeObserver(measure);
  // 새로 보기 시작하면 배치가 끝난 뒤 한 번 알려 주므로, 내용이 바뀔 때 직접 재지 않는다.
  const watch = () => {
    sizes.disconnect();
    sizes.observe(node);
    for (const child of node.children) sizes.observe(child);
  };
  const changes = new MutationObserver(watch);
  changes.observe(node, { childList: true, characterData: true, subtree: true });
  watch();
  measure();
  return () => {
    sizes.disconnect();
    changes.disconnect();
    report(false);
  };
}

export function useVerticalScroll(box: RefObject<HTMLElement | null>, active = true) {
  const [scrolls, setScrolls] = useState(false);
  useLayoutEffect(() => (active && box.current ? watchScrolls(box.current, setScrolls) : undefined), [box, active]);
  return scrolls;
}
