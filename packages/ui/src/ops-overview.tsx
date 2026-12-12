// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 개요(설계 §3.2 화면 1): 열린 실패 서명·진행 중 run·정체 run·SLA 초과 데이터셋·의존성·호스트 압력·최근 동작.
// 카드마다 의존 원천(`meta.sources`의 이름)을 갖는다. 원천이 확인 불가이거나 카드 값이 null이면 그 카드만
// "확인 불가"로 보이고 값을 지어내지 않는다. 원천이 오래됨이면 값을 보이되 "오래됨"과 확인 시각을 붙인다.
"use client";

import * as React from "react";
import type { OpsMeta } from "./ops-contract.gen.js";
import type { OpsOverviewData, OpsOverviewRun } from "./ops-contract-pipeline.js";
import { OpsStatusBadge, OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs } from "./ops-time-format.js";
import {
  OpsGeneratedAt, OpsLink, codeLabel, OpsScreenFallback, OpsSourceNotice, formatBytes, formatCount, opsActionLabel, rollupSources,
  type OpsScreenStateProps, identityLabel,
} from "./ops-screen-parts.js";
import { cn } from "./utils.js";

export type OpsOverviewCardKey =
  | "open_signatures" | "running_runs" | "stalled_runs" | "sla_exceeded_datasets" | "dependencies" | "host_pressure" | "recent_actions";

/** 카드 → 의존 원천 이름 기본값. 원장(앱 DB)에서 읽는 카드는 기본 원천이 없다. 앱이 `cardSources`로 바꾼다. */
export const OPS_OVERVIEW_DEFAULT_SOURCES: Readonly<Record<OpsOverviewCardKey, readonly string[]>> = {
  open_signatures: [],
  running_runs: ["dagster"],
  stalled_runs: ["dagster"],
  sla_exceeded_datasets: [],
  dependencies: [],
  host_pressure: ["prometheus"],
  recent_actions: [],
};

export type OpsOverviewLinks = {
  run?: (runId: string) => string;
  job?: (jobKey: string) => string;
  signature?: (signature: string) => string;
  dataset?: (datasetKey: string) => string;
  failures?: () => string;
  datasets?: () => string;
};

export type OpsOverviewProps = OpsScreenStateProps & {
  data: OpsOverviewData | null;
  meta?: OpsMeta | null;
  links?: OpsOverviewLinks;
  cardSources?: Partial<Record<OpsOverviewCardKey, readonly string[]>>;
  /** job_key → 사람이 읽는 이름. 기본은 job_key. */
  jobLabel?: (jobKey: string) => string;
  className?: string;
};

type CardState = { status: "ok" | "stale" | "unavailable"; checkedAt: string | null };

function OverviewCard({ title, cardKey, state, count, countHref, children }: {
  title: string;
  cardKey: OpsOverviewCardKey;
  /** null이면 앱이 이 카드를 제공하지 않는다(그리지 않는다). */
  state: CardState | null;
  count?: number | null;
  countHref?: string | null;
  children?: React.ReactNode;
}) {
  const registry = useOpsStatusRegistry();
  const id = React.useId();
  if (!state) return null;
  const unavailable = state.status === "unavailable";
  return (
    <section aria-labelledby={id} data-slot="ops-overview-card" data-card={cardKey} data-state={state.status}
      className="grid content-start gap-2 rounded-lg border border-kt-border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={id} className="text-sm font-medium">{title}</h2>
        {state.status !== "ok" && (
          <span className="inline-flex items-center gap-1 text-xs">
            <OpsToneBadge entry={registry.get("source", state.status)} data-value={state.status} />
            {state.checkedAt && <span className="text-muted-foreground">확인 <KstTime value={state.checkedAt} relative /></span>}
          </span>
        )}
      </div>
      {unavailable ? (
        <p data-slot="ops-overview-unavailable" className="text-sm text-muted-foreground">원천을 확인하지 못해 값을 표시하지 않습니다.</p>
      ) : (
        <>
          {count !== undefined && (
            <p data-slot="ops-overview-count" className="text-2xl font-semibold tabular-nums">
              <OpsLink href={countHref}>{formatCount(count)}</OpsLink>
            </p>
          )}
          {children}
        </>
      )}
    </section>
  );
}

function RunList({ runs, links, jobLabel, empty }: { runs: readonly OpsOverviewRun[]; links?: OpsOverviewLinks; jobLabel: (key: string) => string; empty: string }) {
  if (!runs.length) return <p className="text-xs text-muted-foreground">{empty}</p>;
  return (
    <ul className="grid gap-1 text-xs">
      {runs.map((run) => (
        <li key={run.run_id} className="flex flex-wrap items-center gap-2">
          <OpsStatusBadge domain="run" value={run.status} />
          <OpsLink href={links?.run?.(run.run_id)} label={`실행 상세: ${jobLabel(run.job_key)}`}>{jobLabel(run.job_key)}</OpsLink>
          <span className="text-muted-foreground tabular-nums">{formatDurationMs(run.elapsed_ms)} 경과</span>
        </li>
      ))}
    </ul>
  );
}

function cardState(data: OpsOverviewData, meta: OpsMeta | null | undefined, key: OpsOverviewCardKey,
  cardSources: OpsOverviewProps["cardSources"]): CardState | null {
  if (!Object.hasOwn(data, key) || data[key] === undefined) return null;
  const rolled = rollupSources(meta?.sources, cardSources?.[key] ?? OPS_OVERVIEW_DEFAULT_SOURCES[key]);
  const checkedAt = rolled.source?.checked_at ?? null;
  return data[key] === null ? { status: "unavailable", checkedAt } : { status: rolled.status, checkedAt };
}

function SignatureItems({ items, links }: { items: NonNullable<OpsOverviewData["open_signatures"]>["items"]; links?: OpsOverviewLinks }) {
  if (!items.length) return null;
  return (
    <ul className="grid gap-1 text-xs">
      {items.map((item) => (
        <li key={item.signature} className="flex flex-wrap items-center gap-2">
          <OpsStatusBadge domain="alert" value={item.state} />
          <OpsLink href={links?.signature?.(item.signature)} className="font-mono">{item.signature}</OpsLink>
          <span className="text-muted-foreground">24시간 {formatCount(item.count_24h)}회 · <KstTime value={item.last_seen_at} relative /></span>
        </li>
      ))}
    </ul>
  );
}

function DatasetItems({ items, links }: { items: NonNullable<OpsOverviewData["sla_exceeded_datasets"]>["items"]; links?: OpsOverviewLinks }) {
  if (!items.length) return null;
  return (
    <ul className="grid gap-1 text-xs">
      {items.map((item) => (
        <li key={item.dataset_key} className="flex flex-wrap items-center gap-2">
          <OpsStatusBadge domain="freshness" value={item.state} />
          <OpsLink href={links?.dataset?.(item.dataset_key)}>{item.label}</OpsLink>
        </li>
      ))}
    </ul>
  );
}

function DependencyItems({ items }: { items: NonNullable<OpsOverviewData["dependencies"]> }) {
  if (!items.length) return <p className="text-xs text-muted-foreground">등록된 의존 서비스가 없습니다.</p>;
  return (
    <ul className="grid gap-1 text-xs">
      {items.map((dep) => (
        <li key={dep.name} data-slot="ops-overview-dependency" className="flex flex-wrap items-center gap-2">
          <span className="font-mono">{dep.name}</span>
          <OpsStatusBadge domain="source" value={dep.status} />
          {dep.reason && <span className="text-muted-foreground">{codeLabel({}, dep.reason, "원인")}</span>}
          <span className="text-muted-foreground"><KstTime value={dep.checked_at} relative /></span>
        </li>
      ))}
    </ul>
  );
}

function fixed(value: number | null, digits: number, suffix = ""): string {
  return value === null || !Number.isFinite(value) ? "—" : `${value.toFixed(digits)}${suffix}`;
}

function HostItems({ items }: { items: NonNullable<OpsOverviewData["host_pressure"]> }) {
  if (!items.length) return <p className="text-xs text-muted-foreground">표본이 없습니다.</p>;
  return (
    <ul className="grid gap-1 text-xs">
      {items.map((host) => (
        <li key={host.host} data-slot="ops-overview-host" className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="font-mono">{host.host}</span>
          <span className="tabular-nums">CPU {fixed(host.cpu_pct, 1, "%")}</span>
          <span className="tabular-nums">메모리 {formatBytes(host.mem_used_bytes)} / {formatBytes(host.mem_total_bytes)}</span>
          <span className="tabular-nums">IO PSI {fixed(host.io_some_avg10, 1)}</span>
          <span className="text-muted-foreground"><KstTime value={host.sampled_at} relative /></span>
        </li>
      ))}
    </ul>
  );
}

function ActionItems({ items }: { items: NonNullable<OpsOverviewData["recent_actions"]> }) {
  if (!items.length) return <p className="text-xs text-muted-foreground">최근 동작이 없습니다.</p>;
  return (
    <ul className="grid gap-1 text-xs">
      {items.map((item) => (
        <li key={item.action_id} data-slot="ops-overview-action" className="flex flex-wrap items-center gap-2">
          <OpsStatusBadge domain="action_result" value={item.result} />
          <span>{opsActionLabel(item.action)}</span>
          <span className="font-mono text-muted-foreground">{item.target.id}</span>
          <span className="text-muted-foreground">{item.actor} · <KstTime value={item.at} relative /></span>
        </li>
      ))}
    </ul>
  );
}

export function OpsOverview({ data, meta, links, cardSources, jobLabel = identityLabel, loading, error, onRetry, className }: OpsOverviewProps) {
  if (!data) {
    return <div data-slot="ops-overview" className={className}><OpsScreenFallback slot="ops-overview" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  const stateOf = (key: OpsOverviewCardKey) => cardState(data, meta, key, cardSources);
  const { open_signatures: sig, running_runs: running, stalled_runs: stalled, sla_exceeded_datasets: datasets } = data;
  return (
    <div data-slot="ops-overview" className={cn("grid gap-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <OverviewCard title="열린 실패 서명" cardKey="open_signatures" state={stateOf("open_signatures")} count={sig?.count ?? null}
          countHref={links?.failures?.()}>
          {sig && <SignatureItems items={sig.items} links={links} />}
        </OverviewCard>
        <OverviewCard title="진행 중 실행" cardKey="running_runs" state={stateOf("running_runs")} count={running?.count ?? null}>
          {running && <RunList runs={running.items} links={links} jobLabel={jobLabel} empty="진행 중인 실행이 없습니다." />}
        </OverviewCard>
        <OverviewCard title="정체 의심 실행" cardKey="stalled_runs" state={stateOf("stalled_runs")} count={stalled?.count ?? null}>
          {stalled && <RunList runs={stalled.items} links={links} jobLabel={jobLabel} empty="정체 의심 실행이 없습니다." />}
        </OverviewCard>
        <OverviewCard title="SLA 초과 데이터셋" cardKey="sla_exceeded_datasets" state={stateOf("sla_exceeded_datasets")}
          count={datasets?.count ?? null} countHref={links?.datasets?.()}>
          {datasets && <DatasetItems items={datasets.items} links={links} />}
        </OverviewCard>
        <OverviewCard title="의존성 상태" cardKey="dependencies" state={stateOf("dependencies")}>
          {data.dependencies && <DependencyItems items={data.dependencies} />}
        </OverviewCard>
        <OverviewCard title="호스트 압력" cardKey="host_pressure" state={stateOf("host_pressure")}>
          {data.host_pressure && <HostItems items={data.host_pressure} />}
        </OverviewCard>
        <OverviewCard title="최근 동작" cardKey="recent_actions" state={stateOf("recent_actions")}>
          {data.recent_actions && <ActionItems items={data.recent_actions} />}
        </OverviewCard>
      </div>
    </div>
  );
}
