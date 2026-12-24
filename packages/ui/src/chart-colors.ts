// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-transport@29ef9582aebb54658e2968caa8b39a36d203f43f packages/kor-travel-transport-admin/frontend/components/fuel-price-chart.tsx (GPL-3.0-or-later)
// Derived-From: FuelPriceChart, FuelDistributionChart
// Modified: 2026-12-25 — 색을 읽는 부분만 훅으로 나누고 읽을 이름을 인자로 받는다.
"use client";

import { useEffect, useState, type RefObject } from "react";
import { normalizeColor } from "./chart-runtime.js";

const NONE: readonly string[] = [];
const THEME = { attributes: true, attributeFilter: ["class", "data-theme", "style"] };

/**
 * canvas 차트에 줄 색을 CSS 변수에서 읽는다. `names`와 같은 순서로 돌려주고, 처음 읽기 전에는 빈 배열이다.
 * 밝은·어두운 화면이 바뀌면 다시 읽고, 값이 같으면 같은 배열을 돌려준다.
 */
export function useChartColors(host: RefObject<HTMLElement | null>, names: readonly string[]): readonly string[] {
  const [colors, setColors] = useState(NONE);
  const key = names.join(" ");
  useEffect(() => {
    const read = () => {
      if (!host.current) return;
      const style = getComputedStyle(host.current);
      const next = key ? key.split(" ").map(name => normalizeColor(style.getPropertyValue(name))) : NONE;
      setColors(last => last.join("|") === next.join("|") ? last : next);
    };
    read();
    const observer = new MutationObserver(read);
    observer.observe(document.documentElement, THEME);
    observer.observe(document.body, THEME);
    const dark = window.matchMedia?.("(prefers-color-scheme: dark)");
    dark?.addEventListener("change", read);
    return () => {
      observer.disconnect();
      dark?.removeEventListener("change", read);
    };
  }, [host, key]);
  return colors;
}
