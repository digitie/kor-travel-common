// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect, useId, type ReactNode } from "react";
import { Button } from "./button.js";

type TimeKey = string | number;
type Move = "ArrowLeft" | "ArrowRight" | "Home" | "End";

/** 과거에서 최신 순으로 받은 시각을 탐색한다. 여러 시리즈의 같은 시각은 한 번만 방문한다. */
export function nextChartTime<T extends TimeKey>(times: readonly T[], selected: T | null, key: Move): T | null {
  const unique = [...new Set(times)];
  const last = unique.length - 1;
  if (last < 0) return null;
  if (key === "Home") return unique[0]!;
  if (key === "End") return unique[last]!;
  const index = selected === null ? -1 : unique.indexOf(selected);
  const start = index < 0 ? last : index;
  return unique[Math.max(0, Math.min(last, start + (key === "ArrowLeft" ? -1 : 1)))]!;
}

export interface ChartTimeSelectorProps<T extends TimeKey> {
  label: string;
  times: readonly T[];
  selected: T | null;
  onChange: (time: T | null) => void;
  /** 시각과 단위, 결측 안내를 포함한 한 시점의 값. */
  renderValue: (time: T) => ReactNode;
  clearOnEscape?: boolean;
  toggleOnClick?: boolean;
}

/** 차트의 이미지 역할 영역 바깥에 놓는다. 시점이 사라지면 다른 값으로 이동하지 않고 해제한다. */
export function ChartTimeSelector<T extends TimeKey>({
  label, times, selected, onChange, renderValue, clearOnEscape, toggleOnClick,
}: ChartTimeSelectorProps<T>) {
  const hintId = useId();
  const missing = selected !== null && !times.includes(selected);
  const active = missing ? null : selected;
  useEffect(() => {
    if (missing) onChange(null);
  }, [missing, onChange]);

  function select(next: T | null) {
    if (next !== active) onChange(next);
  }

  return (
    <div data-slot="chart-time-selector" className="flex flex-wrap items-center gap-2 text-kt-sm">
      <Button
        type="button" variant="outline" size="sm" disabled={!times.length}
        aria-describedby={hintId}
        aria-pressed={toggleOnClick ? active !== null : undefined}
        onClick={() => select(toggleOnClick && active !== null ? null : nextChartTime(times, active, "End"))}
        onKeyDown={(event) => {
          if (event.defaultPrevented || event.nativeEvent.isComposing || event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
          const key = event.key;
          if (key === "Escape" && clearOnEscape && active !== null) {
            event.preventDefault();
            event.stopPropagation();
            select(null);
          } else if (key === "ArrowLeft" || key === "ArrowRight" || key === "Home" || key === "End") {
            event.preventDefault();
            select(nextChartTime(times, active, key));
          }
        }}
      >
        {label}
      </Button>
      <span id={hintId} className="text-kt-xs text-kt-text-secondary">
        {times.length ? "← → 이동 · Home 처음 · End 최신" : "선택할 시점 없음"}
        {clearOnEscape && times.length > 0 && " · Esc 해제"}
      </span>
      <div role="status" aria-atomic="true" className="basis-full tabular-nums text-kt-text-primary empty:sr-only">
        {active !== null && renderValue(active)}
      </div>
    </div>
  );
}
