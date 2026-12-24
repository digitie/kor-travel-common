// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Dagster 카탈로그(설계 §3.2 화면 2, §4.4): 코드 위치(로드 상태)와 job별 최근 20회 띠·7일 성공률·평균/p95 소요·
// 다음 실행·열린 서명 수. 링크는 앱이 주입한 href 빌더(`job_key`·`run_id`)로만 만든다.
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsAllowedAction, OpsMeta } from "./ops-contract.gen.js";
import type { OpsCatalogJob, OpsCodeLocation, OpsDagsterCatalog, OpsRunStripItem } from "./ops-contract-pipeline.js";
import { OpsStatusBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { redactText } from "./ops-redaction.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs, formatKst } from "./ops-time-format.js";
import {
  OPS_TONE_FILL, OPS_TRIGGER_LABELS, OpsActionBar, OpsGeneratedAt, OpsLink, OpsScreenFallback, OpsSourceNotice, codeLabel, opsSafeHref, opsRovingKeyDown, opsEmptyMessage, formatCount, formatRatio,
  type OpsActionHandlers, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { OpsActionStateProvider, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type DagsterCatalogLinks = {
  job?: (jobKey: string) => string;
  run?: (runId: string) => string;
  /** 열린 실패 서명 목록(그 job으로 거른). */
  failures?: (jobKey: string) => string;
};

export type DagsterCatalogProps = OpsScreenStateProps & {
  data: OpsDagsterCatalog | null;
  meta?: OpsMeta | null;
  links?: DagsterCatalogLinks;
  /** 코드 위치 동작(`location.reload`)이 서버 목록에 있을 때만 쓴다. 카탈로그 payload에는 동작 목록이 없어 앱이 준다. */
  locationActions?: (location: OpsCodeLocation) => readonly OpsAllowedAction[] | undefined;
  actions?: OpsActionHandlers;
  /** 동작 상태 저장소. 주면 화면이 다시 mount돼도 진행 중 동작·초안이 남는다. 기본은 화면마다 하나. */
  actionStore?: OpsActionStateStore;
  /** 스냅샷 토큰. 기본은 `meta.generated_at`. 바뀌면 동작 버튼의 반영 대기가 풀린다. 둘 다 없으면 잠그지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  /** 목록 원천 이름(`meta.sources`). 확인 불가면 빈 목록을 "없음"으로 보이지 않는다. */
  listSources?: readonly string[];
  /** 표 높이(가상 스크롤). 기본은 내용 높이. */
  height?: React.CSSProperties["height"];
  className?: string;
};

const DAGSTER_SOURCES: readonly string[] = ["dagster"];

type Row = { location: string; job: OpsCatalogJob };

/**
 * 최근 실행 띠(오래된 → 최신). 칸 색은 레지스트리 tone, 의미는 접근성 이름·title 텍스트가 갖는다. 탭 정지는 최신 칸 하나(←→로 이동).
 * 링크의 누르는 영역은 24×24px 이상이다(WCAG 2.5.8) — 보이는 칸은 그대로 작고 padding이 영역을 넓힌다.
 */
export function RunStrip({ runs, runHref, className }: {
  runs: readonly OpsRunStripItem[];
  runHref?: (runId: string) => string;
  className?: string;
}) {
  const registry = useOpsStatusRegistry();
  if (!runs.length) return <span data-slot="ops-run-strip" data-empty="" className="text-xs text-muted-foreground">실행 없음</span>;
  const last = runs.length - 1;
  return (
    <ol aria-label={`최근 ${runs.length}회 실행, 오래된 것부터`} data-slot="ops-run-strip" onKeyDown={opsRovingKeyDown}
      className={cn("flex items-center", className)}>
      {runs.map((run, index) => {
        const entry = registry.get("run", run.status);
        const text = `${entry.label} · ${formatKst(run.started_at) ?? "시작 시각 없음"} · ${formatDurationMs(run.duration_ms)}`;
        const cell = <span aria-hidden="true" className={cn("block h-4 w-2 rounded-sm", OPS_TONE_FILL[entry.tone])} />;
        const href = opsSafeHref(runHref?.(run.run_id));
        return (
          <li key={run.run_id} data-slot="ops-run-strip-item" data-value={run.status} data-tone={entry.tone} title={text}>
            {href
              ? <a href={href} data-roving="" tabIndex={index === last ? 0 : -1} aria-label={`실행 상세: ${text}`}
                className="flex min-h-6 min-w-6 max-md:min-h-11 pointer-coarse:min-h-11 items-center justify-center rounded-sm">{cell}</a>
              : <span className="block px-px py-1">{cell}<span className="sr-only">{text}</span></span>}
          </li>
        );
      })}
    </ol>
  );
}

const LOCATION_ERROR_LABELS: Readonly<Record<string, string>> = {};
const MISSING_KIND_LABELS: Readonly<Record<string, string>> = { job: "job", schedule: "스케줄", sensor: "센서", asset: "asset" };

/** 코드 위치 로드 상태(레지스트리 `location` domain). `error_code`가 있으면 로드 오류다. */
function LocationState({ location }: { location: OpsCodeLocation }) {
  const status = location.error_code !== null ? "LOAD_ERROR" : location.load_status;
  return (
    <span data-slot="dagster-catalog-location-state" data-load-status={location.load_status} className="inline-flex items-center gap-2 text-xs">
      <OpsStatusBadge domain="location" value={status} />
      {location.error_code && <span className="text-muted-foreground">{codeLabel(LOCATION_ERROR_LABELS, location.error_code, "오류")}</span>}
    </span>
  );
}

function LocationHeader({ location, actions, handlers }: {
  location: OpsCodeLocation;
  actions?: readonly OpsAllowedAction[];
  handlers?: OpsActionHandlers;
}) {
  const target: OpsActionTarget = { kind: "location", id: location.name };
  return (
    <li data-slot="dagster-catalog-location" data-location={location.name} className="grid gap-2 rounded-lg border border-kt-border p-3">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="min-w-0 font-mono text-sm font-medium [overflow-wrap:anywhere]">{location.name}</h3>
        <LocationState location={location} />
        <span className="text-xs text-muted-foreground">갱신 <KstTime value={location.updated_at} relative /></span>
        {location.dagster_version && <span data-slot="dagster-catalog-version" className="text-xs text-muted-foreground">Dagster {location.dagster_version}</span>}
      </div>
      <p className="flex flex-wrap gap-x-4 gap-y-1 text-xs tabular-nums">
        <span>job {formatCount(location.jobs.length)}</span>
        <span>asset {formatCount(location.asset_count)}</span>
        <span>오래된 asset {formatCount(location.assets_stale)}</span>
        <span>스케줄 {formatCount(location.schedule_count)}</span>
        <span>센서 {formatCount(location.sensor_count)}</span>
      </p>
      {location.missing && location.missing.length > 0 && (
        <div role="status" data-slot="dagster-catalog-missing" className="grid gap-1 text-xs text-kt-warning">
          <span>등록부에는 있으나 적재되지 않음:</span>
          <ul className="flex flex-wrap gap-x-3 gap-y-1">
            {location.missing.map((item) => (
              <li key={`${item.kind}:${item.name}`} data-kind={item.kind} className="font-mono">{MISSING_KIND_LABELS[item.kind] ?? item.kind} {item.name}</li>
            ))}
          </ul>
        </div>
      )}
      <OpsActionBar actions={actions} target={target} handlers={handlers} />
    </li>
  );
}

export function DagsterCatalog({ actionStore, snapshotVersion, listSources = DAGSTER_SOURCES, data, meta, links, locationActions, actions, height, loading, error, onRetry, className }: DagsterCatalogProps) {
  const rows = React.useMemo<Row[]>(
    () => (data?.locations ?? []).flatMap((location) => location.jobs.map((job) => ({ location: location.name, job }))),
    [data],
  );
  const columns = React.useMemo<ColumnDef<Row>[]>(() => [
    {
      id: "job", header: "job", meta: { rowHeader: true },
      cell: ({ row }) => {
        const { job } = row.original;
        return (
          <span className="grid gap-0.5">
            <OpsLink href={links?.job?.(job.job_key)} className="font-medium">{job.label || job.name}</OpsLink>
            <code className="text-xs text-muted-foreground">{job.job_key}</code>
            {job.description && (
              <span data-slot="dagster-catalog-job-description" className="text-xs text-muted-foreground [overflow-wrap:anywhere]">{redactText(job.description)}</span>
            )}
            {job.triggers && (
              <span data-slot="dagster-catalog-job-triggers" data-triggers={job.triggers.join(" ")} className="text-xs text-muted-foreground">
                시작 {job.triggers.length ? job.triggers.map((kind) => codeLabel(OPS_TRIGGER_LABELS, kind)).join(" · ") : "자동 시작 없음"}
              </span>
            )}
            {job.registered === false && <span data-slot="dagster-catalog-unregistered" className="text-xs text-kt-warning">등록부 밖</span>}
          </span>
        );
      },
    },
    // 높이를 고정한 표는 열 폭이 정해져 있다. 막대 20개와 칸 여백 16px의 폭이고, 링크면 막대마다 누르는 자리가 24px이다.
    { id: "runs", header: "최근 20회", size: links?.run ? 496 : 216, cell: ({ row }) => <RunStrip runs={row.original.job.last_runs} runHref={links?.run} /> },
    {
      id: "success", header: "7일 성공률", meta: { align: "right" },
      cell: ({ row }) => {
        const stats = row.original.job.stats_7d;
        return <span className="tabular-nums">{formatRatio(stats.success_rate)} <span className="text-xs text-muted-foreground">({formatCount(stats.runs)}회)</span></span>;
      },
    },
    {
      id: "duration", header: "평균 / p95", meta: { align: "right" },
      cell: ({ row }) => {
        const stats = row.original.job.stats_7d;
        return <span className="tabular-nums">{formatDurationMs(stats.avg_ms)} / {formatDurationMs(stats.p95_ms)}</span>;
      },
    },
    { id: "next", header: "다음 실행", cell: ({ row }) => <KstTime value={row.original.job.next_run_at} relative /> },
    {
      id: "signatures", header: "열린 서명", meta: { align: "right" },
      cell: ({ row }) => {
        const { job } = row.original;
        const count = formatCount(job.open_signatures);
        return job.open_signatures > 0
          ? <OpsLink href={links?.failures?.(job.job_key)} className="font-medium text-destructive tabular-nums">{count}</OpsLink>
          : <span className="tabular-nums text-muted-foreground">{count}</span>;
      },
    },
  ], [links]);

  if (!data) {
    return <div data-slot="dagster-catalog" className={className}><OpsScreenFallback slot="dagster-catalog" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  return (
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div data-slot="dagster-catalog" className={cn("grid gap-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      <section aria-label="코드 위치" data-slot="dagster-catalog-locations">
        {data.locations.length ? (
          <ul className="grid gap-3 md:grid-cols-2">
            {data.locations.map((location) => (
              <LocationHeader key={location.name} location={location} actions={locationActions?.(location)} handlers={actions} />
            ))}
          </ul>
        ) : <p className="text-sm text-muted-foreground">{opsEmptyMessage(meta, listSources, "이 앱의 코드 위치가 없습니다.")}</p>}
      </section>
      <VirtualTable columns={columns} data={rows} getRowId={(row) => row.job.job_key} ariaLabel="Dagster job 표"
        containerRole="region" containerAriaLabel="Dagster job 표" tableSlot="dagster-catalog-job-table"
        virtualized={height !== undefined} height={height} stickyHeader={height !== undefined}
        rowProps={(row) => ({ "data-location": row.location } as React.ComponentProps<"tr">)}
        emptyMessage={opsEmptyMessage(meta, listSources, "job이 없습니다.")} />
    </div>
    </OpsActionStateProvider>
  );
}
