// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// job 상세(설계 §3.2 화면 3): 정책(동시성 키·tag·max runtime·재시도·스케줄), 소요 추이, 실패 원인 분포(서명별),
// 트리거 분포, 자원 사용(실행별 최대 CPU·RSS, 원천이 없으면 확인 불가), 연결 asset, 실행 이력(cursor).
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsMeta } from "./ops-contract.gen.js";
import type { OpsJobDetail, OpsJobDurationPoint, OpsRunListItem } from "./ops-contract-pipeline.js";
import { OpsStatusBadge, OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { redactText } from "./ops-redaction.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs, formatKst } from "./ops-time-format.js";
import { describeCron } from "./dagster-model.js";
import {
  OPS_TONE_FILL, OPS_TRIGGER_LABELS, OpsActionBar, OpsFacts, OpsGeneratedAt, OpsHeadingBaseContext, OpsLink, OpsMeter, OpsScreenFallback, OpsSection,
  opsHeadingTag, type OpsHeadingLevel,
  OpsSourceNotice, codeLabel, opsSafeHref, opsRovingKeyDown, formatBytes, formatCount, formatRatio, type OpsActionHandlers, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { OpsActionStateProvider, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { Button } from "./button.js";
import { JsonModal } from "./ops-json.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type JobDetailLinks = {
  run?: (runId: string) => string;
  signature?: (signature: string) => string;
  schedule?: (name: string) => string;
  asset?: (assetKey: string) => string;
};

/** 실행 이력 한 쪽(`GET {ops}/dagster/runs?job_key=`). cursor 이동은 앱이 한다. */
export type JobRunHistory = {
  items: OpsRunListItem[];
  nextCursor: string | null | undefined;
  hasPrev: boolean;
  onFirst: () => void;
  onNext: (cursor: string) => void;
  pageSize?: number;
  onPageSize?: (size: number) => void;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
};

export type JobDetailProps = OpsScreenStateProps & {
  data: OpsJobDetail | null;
  meta?: OpsMeta | null;
  runs?: JobRunHistory | null;
  links?: JobDetailLinks;
  actions?: OpsActionHandlers;
  /** 동작 상태 저장소. 주면 화면이 다시 mount돼도 진행 중 동작·초안이 남는다. 기본은 화면마다 하나. */
  actionStore?: OpsActionStateStore;
  /** 스냅샷 토큰. 기본은 `meta.generated_at`. 바뀌면 동작 버튼의 반영 대기가 풀린다. 둘 다 없으면 잠그지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  /** 화면 제목의 heading 수준(기본 2 — 앱 페이지가 h1을 가진다). 구역 제목은 한 단계씩 아래다. */
  headingLevel?: OpsHeadingLevel;
  className?: string;
};

function DurationTrend({ points, runHref }: { points: readonly OpsJobDurationPoint[]; runHref?: (runId: string) => string }) {
  const registry = useOpsStatusRegistry();
  const max = Math.max(0, ...points.map((point) => point.duration_ms ?? 0));
  if (!points.length) return <p className="text-sm text-muted-foreground">실행 기록이 없습니다.</p>;
  return (
    <ol aria-label="실행별 소요 시간, 오래된 것부터" data-slot="job-detail-duration-trend" onKeyDown={opsRovingKeyDown}
      className="flex h-28 items-end overflow-x-auto overflow-y-hidden px-1 pt-1 pb-1">
      {points.map((point, index) => {
        const entry = registry.get("run", point.status);
        const ratio = max > 0 && point.duration_ms !== null ? point.duration_ms / max : 0;
        const text = `${formatKst(point.started_at) ?? "시작 시각 없음"} · ${formatDurationMs(point.duration_ms)} · ${entry.label}`;
        const bar = (
          <span aria-hidden="true" className={cn("block w-2 rounded-t-sm", OPS_TONE_FILL[entry.tone], point.duration_ms === null && "opacity-30")}
            style={{ height: `${Math.max(4, ratio * 96)}px` }} />
        );
        const href = opsSafeHref(runHref?.(point.run_id));
        return (
          <li key={point.run_id} data-slot="job-detail-duration-bar" data-tone={entry.tone} title={text} className="flex h-full items-end">
            {/* 누르는 영역은 막대 높이와 무관하게 칸 전체 높이 × 24px 이상이다(WCAG 2.5.8). 보이는 막대는 그대로 좁다. */}
            {href
              ? <a href={href} data-roving="" tabIndex={index === points.length - 1 ? 0 : -1} aria-label={`실행 상세: ${text}`}
                className="flex h-full min-w-6 items-end justify-center rounded-sm focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-kt-focus">{bar}</a>
              : <span className="block px-px">{bar}<span className="sr-only">{text}</span></span>}
          </li>
        );
      })}
    </ol>
  );
}

function RunHistory({ runs, links }: { runs: JobRunHistory; links?: JobDetailLinks }) {
  const columns = React.useMemo<ColumnDef<OpsRunListItem>[]>(() => [
    { id: "status", header: "상태", cell: ({ row }) => <OpsStatusBadge domain="run" value={row.original.status} /> },
    {
      id: "run", header: "실행", meta: { rowHeader: true },
      cell: ({ row }) => <OpsLink href={links?.run?.(row.original.run_id)} className="font-mono text-xs">{row.original.run_id}</OpsLink>,
    },
    { id: "started", header: "시작", cell: ({ row }) => <KstTime value={row.original.started_at} /> },
    { id: "duration", header: "소요", meta: { align: "right" }, cell: ({ row }) => <span className="tabular-nums">{formatDurationMs(row.original.duration_ms)}</span> },
    {
      id: "trigger", header: "트리거",
      cell: ({ row }) => {
        const trigger = row.original.trigger;
        if (!trigger) return "—";
        return <span>{codeLabel(OPS_TRIGGER_LABELS, trigger.kind)}{trigger.name ? <span className="ml-1 font-mono text-xs text-muted-foreground">{trigger.name}</span> : null}</span>;
      },
    },
    {
      id: "signature", header: "실패 서명",
      cell: ({ row }) => row.original.signature
        ? <OpsLink href={links?.signature?.(row.original.signature)} className="font-mono text-xs">{row.original.signature}</OpsLink>
        : "—",
    },
  ], [links]);
  return (
    <div className="grid gap-2">
      <VirtualTable columns={columns} data={runs.items} getRowId={(run) => run.run_id} ariaLabel="실행 이력 표"
        containerRole="region" containerAriaLabel="실행 이력 표" tableSlot="job-detail-run-table"
        isLoading={runs.loading} isError={Boolean(runs.error)} error={runs.error ? { message: runs.error } : null} onRetry={runs.onRetry}
        emptyMessage="실행 이력이 없습니다." />
      <CursorPager hasPrev={runs.hasPrev} nextCursor={runs.nextCursor} onFirst={runs.onFirst} onNext={runs.onNext}
        pageSize={runs.pageSize} onPageSize={runs.onPageSize} />
    </div>
  );
}

function PolicySection({ data, links }: { data: OpsJobDetail; links?: JobDetailLinks }) {
  const { policy } = data;
  const tags = Object.entries(policy.tags);
  const retry = policy.retry;
  const retryText = retry
    ? [`최대 ${formatCount(retry.max_retries)}회`, retry.delay_ms !== null ? `간격 ${formatDurationMs(retry.delay_ms)}` : null, retry.backoff || null]
      .filter(Boolean).join(" · ")
    : "재시도 없음";
  const stats = data.stats_7d;
  return (
    <OpsSection title="정책" slot="job-detail-policy">
      <OpsFacts items={[
        ["코드 위치", <span className="font-mono">{data.location}</span>],
        ["동시성 키", policy.concurrency_key ? <span className="font-mono">{policy.concurrency_key}</span> : null],
        ["최대 실행 시간", policy.max_runtime_ms === null ? null : formatDurationMs(policy.max_runtime_ms)],
        ["재시도", retryText],
        ["tag", tags.length ? (
          <ul className="flex flex-wrap gap-1">
            {tags.map(([key, value]) => <li key={key}><code className="rounded bg-muted px-1 text-xs">{key}={value}</code></li>)}
          </ul>
        ) : null],
        ["7일 성공률", stats ? `${formatRatio(stats.success_rate)} (${formatCount(stats.runs)}회)` : null],
        ["7일 평균 / p95", stats ? `${formatDurationMs(stats.avg_ms)} / ${formatDurationMs(stats.p95_ms)}` : null],
      ]} />
      {policy.schedules.length > 0 && (
        <ul aria-label="스케줄" data-slot="job-detail-schedules" className="grid gap-1 text-sm">
          {policy.schedules.map((schedule) => (
            <li key={schedule.name} className="flex flex-wrap items-center gap-2">
              <OpsStatusBadge domain="schedule" value={schedule.status} />
              <OpsLink href={links?.schedule?.(schedule.name)} className="font-mono text-xs">{schedule.name}</OpsLink>
              {schedule.cron && <span className="text-xs text-muted-foreground" title={schedule.cron}>{describeCron(schedule.cron)}{schedule.timezone ? ` (${schedule.timezone})` : ""}</span>}
            </li>
          ))}
        </ul>
      )}
    </OpsSection>
  );
}

function FailureCausesSection({ causes, total, links }: { causes: OpsJobDetail["failure_causes"]; total: number | null | undefined; links?: JobDetailLinks }) {
  return (
    <OpsSection title="실패 원인 분포" slot="job-detail-failure-causes">
      {causes.length ? (
        <ul className="grid gap-2 text-sm">
          {causes.map((cause) => {
            const ratio = typeof total === "number" && total > 0 ? cause.count / total : null;
            return (
              <li key={cause.signature} data-slot="job-detail-failure-cause" className="grid gap-1">
                <span className="flex flex-wrap items-center gap-2">
                  {cause.state && <OpsStatusBadge domain="alert" value={cause.state} />}
                  <OpsLink href={links?.signature?.(cause.signature)} className="font-mono text-xs">{cause.signature}</OpsLink>
                  {cause.error_class && <code className="text-xs">{cause.error_class}</code>}
                  {cause.step_key && <span className="text-xs text-muted-foreground">step {cause.step_key}</span>}
                </span>
                {ratio === null
                  ? <span className="text-xs tabular-nums">{formatCount(cause.count)}회</span>
                  : <OpsMeter ratio={ratio} label={`${cause.signature} 비율`} tone="destructive" text={`${formatCount(cause.count)}회 (${formatRatio(ratio, 0)})`} />}
              </li>
            );
          })}
        </ul>
      ) : <p className="text-sm text-muted-foreground">기간 안의 실패가 없습니다.</p>}
    </OpsSection>
  );
}

function TriggersSection({ items }: { items: OpsJobDetail["trigger_distribution"] }) {
  const total = items.reduce((sum, item) => sum + item.count, 0);
  return (
    <OpsSection title="트리거 분포" slot="job-detail-triggers">
      {items.length ? (
        <ul className="grid gap-1 text-sm">
          {items.map((item) => {
            const label = codeLabel(OPS_TRIGGER_LABELS, item.kind);
            return (
              <li key={item.kind} data-slot="job-detail-trigger" className="flex flex-wrap items-center justify-between gap-2">
                <span>{label}</span>
                <OpsMeter ratio={total ? item.count / total : null} label={`${label} 비율`} text={`${formatCount(item.count)}회`} />
              </li>
            );
          })}
        </ul>
      ) : <p className="text-sm text-muted-foreground">실행 기록이 없습니다.</p>}
    </OpsSection>
  );
}

function ResourcesSection({ provided, usage, links }: { provided: boolean; usage: OpsJobDetail["resource_usage"]; links?: JobDetailLinks }) {
  const registry = useOpsStatusRegistry();
  if (!provided) return null;
  let body: React.ReactNode;
  if (usage === null || usage === undefined) {
    body = (
      <p data-slot="job-detail-resources-unavailable" className="flex items-center gap-2 text-sm text-muted-foreground">
        <OpsToneBadge entry={registry.get("source", "unavailable")} data-value="unavailable" />
        자원 표본 원천이 없어 표시하지 않습니다.
      </p>
    );
  } else if (!usage.length) {
    body = <p className="text-sm text-muted-foreground">표본이 없습니다.</p>;
  } else {
    body = (
      <table className="w-full text-sm break-keep" data-slot="job-detail-resource-table">
        <caption className="sr-only">실행별 최대 CPU·RSS</caption>
        <thead><tr className="text-left text-xs text-muted-foreground"><th scope="col">실행</th><th scope="col" className="text-right">CPU(코어당)</th><th scope="col" className="text-right">RSS</th></tr></thead>
        <tbody>
          {usage.map((point) => (
            <tr key={point.run_id}>
              <th scope="row" className="font-normal"><OpsLink href={links?.run?.(point.run_id)}><KstTime value={point.started_at} /></OpsLink></th>
              <td className="text-right tabular-nums">{point.max_cpu_pct_per_core === null ? "—" : `${point.max_cpu_pct_per_core.toFixed(0)}%`}</td>
              <td className="text-right tabular-nums">{formatBytes(point.max_rss_bytes)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
  return <OpsSection title="자원 사용(실행별 최대)" slot="job-detail-resources">{body}</OpsSection>;
}

function AssetsSection({ assets, links }: { assets: OpsJobDetail["assets"]; links?: JobDetailLinks }) {
  const registry = useOpsStatusRegistry();
  return (
    <OpsSection title="연결 asset" slot="job-detail-assets">
      {assets.length ? (
        <ul className="flex flex-wrap gap-2 text-sm">
          {assets.map((asset) => (
            <li key={asset.asset_key} className="inline-flex flex-wrap items-center gap-1">
              <OpsLink href={links?.asset?.(asset.asset_key)} className="font-mono text-xs">{asset.asset_key}</OpsLink>
              {asset.stale && <OpsToneBadge entry={registry.get("source", "stale")} data-value="stale" />}
              {asset.description && (
                <span data-slot="job-detail-asset-description" className="text-xs text-muted-foreground [overflow-wrap:anywhere]">{redactText(asset.description)}</span>
              )}
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-muted-foreground">연결된 asset이 없습니다.</p>}
    </OpsSection>
  );
}

export function JobDetail({ actionStore, snapshotVersion, data, meta, runs, links, actions, headingLevel = 2, loading, error, onRetry, className }: JobDetailProps) {
  const Title = opsHeadingTag(headingLevel);
  const [jsonOpen, setJsonOpen] = React.useState(false);
  if (!data) {
    return <div data-slot="job-detail" className={className}><OpsScreenFallback slot="job-detail" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  const target: OpsActionTarget = { kind: "job", id: data.job_key };
  return (
    <OpsHeadingBaseContext.Provider value={headingLevel}>
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div data-slot="job-detail" className={cn("grid gap-4", className)}>
      <header className="grid gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <Title className="text-xl font-semibold">{data.label || data.name}</Title>
          <code className="text-xs text-muted-foreground">{data.job_key}</code>
          <Button variant="outline" size="sm" className="ml-auto" onClick={() => setJsonOpen(true)}>JSON 보기</Button>
        </div>
        {data.description && <p className="text-sm text-muted-foreground">{data.description}</p>}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <OpsSourceNotice meta={meta} />
          <OpsGeneratedAt meta={meta} />
        </div>
        <OpsActionBar actions={data.allowed_actions} target={target} handlers={actions} />
      </header>
      <div className="grid gap-4 lg:grid-cols-2">
        <PolicySection data={data} links={links} />
        <OpsSection title="소요 추이" slot="job-detail-duration">
          <DurationTrend points={data.duration_trend} runHref={links?.run} />
        </OpsSection>
        <FailureCausesSection causes={data.failure_causes} total={data.failure_total} links={links} />
        <TriggersSection items={data.trigger_distribution} />
        <ResourcesSection provided={data.resource_usage_provided === true} usage={data.resource_usage} links={links} />
        <AssetsSection assets={data.assets} links={links} />
      </div>
      {runs && (
        <OpsSection title="실행 이력" slot="job-detail-runs">
          <RunHistory runs={runs} links={links} />
        </OpsSection>
      )}
      {jsonOpen && <JsonModal value={data} title="job 상세 JSON" open onOpenChange={setJsonOpen} />}
    </div>
    </OpsActionStateProvider>
    </OpsHeadingBaseContext.Provider>
  );
}
