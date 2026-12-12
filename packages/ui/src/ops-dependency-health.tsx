// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 의존 서비스 상태 목록(설계 §3.2 API 호출·§5.4 `dependency.health`). 상태는 레지스트리 `source` domain
// (정상·오래됨·확인 불가)만 쓴다. 모르는 값·해석할 수 없는 확인 시각·너무 오래된 `ok`는 정상으로 보이지 않는다
// (§2.1-3 — 마지막 값을 정상값처럼 보이지 않는다).
"use client";

import * as React from "react";
import { OpsStatusBadge } from "./ops-badges.js";
import type { DependencyStatus, LiveEvent } from "./ops-contract.gen.js";
import { toKstDate } from "./ops-time-format.js";
import { KstTime, useOpsClock } from "./ops-time.js";
import { cn } from "./utils.js";

export type OpsDependencyState = DependencyStatus["status"];

const KNOWN: readonly OpsDependencyState[] = ["ok", "stale", "unavailable"];
const SEVERITY: Readonly<Record<OpsDependencyState, number>> = { unavailable: 0, stale: 1, ok: 2 };

/**
 * 화면에 보일 상태. 서버 값이 레지스트리 밖이거나 `checked_at`을 해석할 수 없으면 `unavailable`,
 * `staleAfterMs`를 주었고 `ok`의 확인 시각이 그보다 오래됐으면 `stale`이다.
 */
export function effectiveDependencyStatus(item: Pick<DependencyStatus, "status" | "checked_at">, now: number | null,
  staleAfterMs?: number): OpsDependencyState {
  const checked = toKstDate(item.checked_at);
  if (!(KNOWN as readonly string[]).includes(item.status) || !checked) return "unavailable";
  if (item.status === "ok" && staleAfterMs !== undefined && now !== null && now - checked.getTime() > staleAfterMs) return "stale";
  return item.status;
}

/** `dependency.health` 이벤트 `data` → `DependencyStatus`. 모양이 맞지 않으면 null. */
export function dependencyStatusFromLiveEvent(event: Pick<LiveEvent, "data">): DependencyStatus | null {
  const { name, status, checked_at, reason } = (event.data ?? {}) as Record<string, unknown>;
  if (typeof name !== "string" || !name || typeof status !== "string" || typeof checked_at !== "string") return null;
  return { name, status: status as OpsDependencyState, checked_at, reason: typeof reason === "string" ? reason : null };
}

/** 목록에 이벤트 하나를 반영한다. 같은 이름이면 확인 시각이 더 늦을 때만 바꾸고, 없던 이름은 끝에 더한다. */
export function mergeDependencyStatus(items: readonly DependencyStatus[], next: DependencyStatus): DependencyStatus[] {
  const index = items.findIndex((item) => item.name === next.name);
  if (index < 0) return [...items, next];
  const prevAt = toKstDate(items[index]?.checked_at)?.getTime() ?? Number.NEGATIVE_INFINITY;
  const nextAt = toKstDate(next.checked_at)?.getTime();
  if (nextAt === undefined || nextAt < prevAt) return [...items];
  return items.map((item, i) => (i === index ? next : item));
}

export type DependencyHealthListProps = {
  items: readonly DependencyStatus[];
  /** 이 시간보다 오래된 `ok`는 `stale`로 보인다(앱 health 주기의 2~3배 권장). 주지 않으면 서버 판정만 쓴다. */
  staleAfterMs?: number;
  /** 기준 시각(시험·고정 화면). 주지 않으면 공유 30초 시계(서버 렌더 중에는 오래됨 판정을 미룬다). */
  now?: number | Date;
  className?: string;
};

/** 의존 서비스 상태 목록. 확인 불가 → 오래됨 → 정상 순으로 보이고 같은 단계 안에서는 받은 순서를 지킨다. */
export function DependencyHealthList({ items, staleAfterMs, now, className }: DependencyHealthListProps) {
  const clock = useOpsClock(now === undefined && staleAfterMs !== undefined);
  const base = now === undefined ? (clock > 0 ? clock : null) : now instanceof Date ? now.getTime() : now;
  const rows = items
    .map((item, order) => ({ item, order, state: effectiveDependencyStatus(item, base, staleAfterMs) }))
    .sort((a, b) => SEVERITY[a.state] - SEVERITY[b.state] || a.order - b.order);
  if (!rows.length) {
    return <p data-slot="ops-dependency-health" data-empty="" className={cn("text-sm text-muted-foreground", className)}>등록된 의존 서비스가 없습니다.</p>;
  }
  return (
    <ul data-slot="ops-dependency-health" aria-label="의존 서비스 상태" className={cn("grid gap-2", className)}>
      {rows.map(({ item, state }) => (
        <li key={item.name} data-slot="ops-dependency" data-name={item.name} data-status={state}
          className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border p-2 text-sm">
          <span className="font-medium">{item.name}</span>
          <OpsStatusBadge domain="source" value={state} />
          <span className="text-xs text-muted-foreground">확인 <KstTime value={item.checked_at} relative now={now} /></span>
          {item.reason && <span className="font-mono text-xs text-muted-foreground">사유 {item.reason}</span>}
          {state === "stale" && item.status === "ok" && (
            <span data-slot="ops-dependency-aged" className="text-xs text-kt-warning">확인한 지 오래되어 정상으로 보지 않습니다.</span>
          )}
        </li>
      ))}
    </ul>
  );
}
