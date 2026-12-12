// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 시각 표시 컴포넌트(설계 §2.2). 순수 함수는 서버에서도 쓰도록 ops-time-format.ts에 둔다.
// 상대 시각("3분 전")은 화면 전체가 공유하는 30초 시계로 다시 그린다("방금"이 그대로 남지 않게).
// 서버 렌더·hydration 중에는 시계가 없으므로 절대 시각을 보이고, 붙은 뒤 상대 표기로 바꾼다.
"use client";

import * as React from "react";
import { formatKst, formatRelativeKo, toKstDate, type KstTimeValue } from "./ops-time-format.js";

export const OPS_RELATIVE_TICK_MS = 30_000;

const listeners = new Set<() => void>();
let current = 0;
let timer: ReturnType<typeof setInterval> | null = null;

function tick() {
  current = Date.now();
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    timer = setInterval(tick, OPS_RELATIVE_TICK_MS);
    tick();
  }
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0 && timer !== null) {
      clearInterval(timer);
      timer = null;
    }
  };
}

const noSubscribe = () => () => {};
const getSnapshot = () => {
  if (current === 0) current = Date.now();
  return current;
};
const getStopped = () => 0;

/** 공유 상대 시각 시계(ms). 꺼져 있거나 서버·hydration 중이면 0. */
export function useOpsClock(enabled = true): number {
  return React.useSyncExternalStore(enabled ? subscribe : noSubscribe, enabled ? getSnapshot : getStopped, getStopped);
}

/** 시각 표시. `relative`면 상대 표기를 보이고 절대 시각(KST)을 `title`에 둔다. 해석할 수 없으면 `—`. */
export function KstTime({ value, relative = false, now, className }: {
  value: KstTimeValue;
  relative?: boolean;
  /** 기준 시각을 고정한다(주면 공유 시계를 쓰지 않는다). */
  now?: number | Date;
  className?: string;
}) {
  const clock = useOpsClock(relative && now === undefined);
  const date = toKstDate(value);
  const absolute = formatKst(date);
  if (!date || !absolute) return <span data-slot="kst-time" data-empty="" className={className}>—</span>;
  const base = now ?? (clock > 0 ? clock : null);
  const text = relative && base !== null ? (formatRelativeKo(date, base) ?? absolute) : absolute;
  return (
    <time data-slot="kst-time" dateTime={date.toISOString()} title={`${absolute} KST`} className={className}>
      {text}
    </time>
  );
}
