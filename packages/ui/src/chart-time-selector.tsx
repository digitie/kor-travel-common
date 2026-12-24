// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect, useId, useMemo, useState, type KeyboardEvent, type ReactNode } from "react";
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
  /** 터치 환경에서도 임의 시각까지 이동할 수 있게 한다. 기본은 기존 단일 버튼이다. */
  stepButtons?: boolean;
}

export interface ChartTimeKeysOptions<T extends TimeKey> {
  /** 과거에서 최신 순. */
  times: readonly T[];
  selected: T | null;
  onChange: (time: T | null) => void;
  clearOnEscape?: boolean;
}

/**
 * 화살표, Home, End로 시점을 고르는 동작만 맡는다. 단추와 문구는 앱이 그리고 `onKeyDown`을 단추에 준다.
 * 고른 시점이 목록에서 사라지면 다른 시점으로 옮기지 않고 해제한다. `active`는 목록에 있는 선택만이다.
 */
export function useChartTimeKeys<T extends TimeKey>({ times, selected, onChange, clearOnEscape }: ChartTimeKeysOptions<T>) {
  const missing = selected !== null && !times.includes(selected);
  const active = missing ? null : selected;
  useEffect(() => {
    if (missing) onChange(null);
  }, [missing, onChange]);

  function select(next: T | null) {
    if (next !== active) onChange(next);
  }

  function onKeyDown(event: KeyboardEvent<HTMLElement>) {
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
  }

  return { active, select, onKeyDown };
}

/** 차트의 이미지 역할 영역 바깥에 놓는다. 시점이 사라지면 다른 값으로 이동하지 않고 해제한다. */
export function ChartTimeSelector<T extends TimeKey>({
  label, times, selected, onChange, renderValue, clearOnEscape, toggleOnClick, stepButtons,
}: ChartTimeSelectorProps<T>) {
  const hintId = useId();
  const { active, select, onKeyDown } = useChartTimeKeys({ times, selected, onChange, clearOnEscape });

  // 경계에 도착해도 포커스가 사라지지 않게 한다. 같은 시각을 다시 선택하면 select가 무시한다.
  const previous = stepButtons ? nextChartTime(times, active, "ArrowLeft") : null;
  const next = stepButtons ? nextChartTime(times, active, "ArrowRight") : null;

  return (
    <div data-slot="chart-time-selector" className="flex flex-wrap items-center gap-2 text-kt-sm">
      <Button
        type="button" variant="outline" size="sm" disabled={!times.length}
        aria-describedby={hintId}
        aria-pressed={toggleOnClick ? active !== null : undefined}
        onClick={() => select(toggleOnClick && active !== null ? null : nextChartTime(times, active, "End"))}
        onKeyDown={onKeyDown}
      >
        {label}
      </Button>
      {stepButtons && (
        <>
          <Button type="button" variant="outline" size="sm" disabled={!times.length}
            aria-label={label + " 이전 시점"} aria-disabled={previous === active}
            onKeyDown={onKeyDown} onClick={() => select(previous)}>
            이전
          </Button>
          <Button type="button" variant="outline" size="sm" disabled={!times.length}
            aria-label={label + " 다음 시점"} aria-disabled={next === active}
            onKeyDown={onKeyDown} onClick={() => select(next)}>
            다음
          </Button>
        </>
      )}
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

export interface ChartRowTimeSelectorProps<Row, T extends TimeKey>
  extends Pick<ChartTimeSelectorProps<T>, "label" | "clearOnEscape" | "toggleOnClick" | "stepButtons"> {
  /** 오래된 시각부터 정렬된 차트 행. 결측값을 가진 행도 포함한다. */
  rows: readonly Row[];
  /** 축 라벨 대신 원시 시각을 반환한다. 시각을 모르는 행은 null로 제외한다. */
  timeOf: (row: Row, index: number) => T | null;
  /** 같은 시각의 모든 행을 입력 순서대로 받는다. 단위와 결측 표현은 앱이 정한다. */
  renderValue: (time: T, rows: readonly Row[]) => ReactNode;
}

/** 차트 바깥의 독립 선택기. 관측 대상이 바뀌면 앱이 React key로 선택을 초기화한다. */
export function ChartRowTimeSelector<Row, T extends TimeKey>({
  rows, timeOf, renderValue, ...options
}: ChartRowTimeSelectorProps<Row, T>) {
  const [selected, setSelected] = useState<T | null>(null);
  const groups = useMemo(() => {
    const byTime = new Map<T, Row[]>();
    rows.forEach((row, index) => {
      const time = timeOf(row, index);
      if (time === null || (typeof time === "number" ? !Number.isFinite(time) : !time.trim())) return;
      const group = byTime.get(time);
      if (group) group.push(row);
      else byTime.set(time, [row]);
    });
    return byTime;
  }, [rows, timeOf]);
  return (
    <ChartTimeSelector {...options} times={[...groups.keys()]} selected={selected} onChange={setSelected}
      renderValue={time => renderValue(time, groups.get(time)!)} />
  );
}
