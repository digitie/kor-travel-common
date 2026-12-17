// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 상태 배지(UX-G5.3 dot + 텍스트). 라벨·tone은 레지스트리(ops-status.ts)만 쓴다.
"use client";

import * as React from "react";
import { Badge } from "./badge.js";
import { KstTime } from "./ops-time.js";
import { opsStatusRegistry, type OpsAnyStatusDomain, type OpsLiveState, type OpsStatusEntry, type OpsStatusRegistry, type OpsTone } from "./ops-status.js";
import { cn } from "./utils.js";

const OpsStatusRegistryContext = React.createContext<OpsStatusRegistry>(opsStatusRegistry);

/** 앱 확장 레지스트리(`createOpsStatusRegistry(overrides)`)를 하위 배지·동작 버튼에 준다. */
export function OpsStatusProvider({ registry, children }: { registry: OpsStatusRegistry; children: React.ReactNode }) {
  return <OpsStatusRegistryContext.Provider value={registry}>{children}</OpsStatusRegistryContext.Provider>;
}

export function useOpsStatusRegistry(): OpsStatusRegistry {
  return React.useContext(OpsStatusRegistryContext);
}

const toneClass: Record<OpsTone, string> = {
  neutral: "bg-muted text-muted-foreground",
  info: "bg-kt-info-tint text-kt-info",
  success: "bg-kt-success-tint text-kt-success",
  warning: "bg-kt-warning-tint text-kt-warning",
  destructive: "",
};

/** tone 하나와 라벨 하나를 그리는 바탕 배지. 도메인 배지는 모두 이것을 쓴다. */
export function OpsToneBadge({ entry, slot = "ops-status-badge", className, ...props }:
  Omit<React.ComponentProps<"span">, "children"> & { entry: OpsStatusEntry; slot?: string }) {
  return (
    <Badge
      variant={entry.tone === "destructive" ? "destructive" : "secondary"}
      className={cn(toneClass[entry.tone], className)}
      {...props}
      data-slot={slot}
      data-tone={entry.tone}
    >
      <span aria-hidden="true" data-slot="ops-status-dot" className="size-1.5 shrink-0 rounded-full bg-current" />
      {entry.label}
    </Badge>
  );
}

export function OpsStatusBadge({ domain, value, className }: {
  domain: OpsAnyStatusDomain;
  value: string | null | undefined;
  className?: string;
}) {
  const registry = useOpsStatusRegistry();
  return <OpsToneBadge entry={registry.get(domain, value)} data-domain={domain} data-value={value ?? undefined} className={className} />;
}

export function OpsLevelBadge({ level, className }: { level: string | null | undefined; className?: string }) {
  return <OpsStatusBadge domain="log_level" value={level} className={className} />;
}

export function OpsHttpStatusBadge({ status, className }: { status: number | null | undefined; className?: string }) {
  const registry = useOpsStatusRegistry();
  return <OpsToneBadge entry={registry.http(status)} slot="ops-http-status-badge" data-value={status ?? undefined} className={className} />;
}

/** 동시에 성립할 수 있는 성질(플래그)을 여러 배지로 보인다. 목록 또는 `{flag: boolean}`을 받는다. */
export function OpsFlagBadges({ flags, className }: {
  flags: readonly string[] | Readonly<Record<string, boolean | null | undefined>> | null | undefined;
  className?: string;
}) {
  const registry = useOpsStatusRegistry();
  const names = !flags ? [] : Array.isArray(flags) ? flags : Object.entries(flags).filter(([, on]) => on).map(([name]) => name);
  if (!names.length) return null;
  return (
    <span data-slot="ops-flag-badges" className={cn("inline-flex flex-wrap gap-1", className)}>
      {names.map((name) => (
        <OpsToneBadge key={name} entry={registry.get("flag", name)} slot="ops-flag-badge" data-value={name} />
      ))}
    </span>
  );
}

/** 실시간 연결 배지. `polling`·`offline`에서는 마지막 갱신 시각을 함께 보인다(§2.2). */
export function OpsLiveBadge({ state, lastUpdatedAt, now, className }: {
  state: OpsLiveState;
  lastUpdatedAt?: string | number | Date | null;
  now?: number | Date;
  className?: string;
}) {
  const registry = useOpsStatusRegistry();
  const showUpdated = state === "polling" || state === "offline";
  return (
    <span data-slot="ops-live-badge" data-state={state} className={cn("inline-flex items-center gap-2 text-xs", className)}>
      <OpsToneBadge entry={registry.get("live", state)} slot="ops-live-state" />
      {showUpdated && (
        <span data-slot="ops-live-updated" className="text-muted-foreground">
          마지막 갱신 <KstTime value={lastUpdatedAt ?? null} relative now={now} />
        </span>
      )}
    </span>
  );
}
