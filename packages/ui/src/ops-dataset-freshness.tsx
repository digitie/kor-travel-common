// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 데이터셋 신선도(설계 §3.2 화면 7, §4.8a): 상태(freshness), 플래그(격리·대기 시간·한도 소진), 설정 주기 vs 실제, SLA,
// 연속 실패, quota 막대, 완결성, 정책 revision, `dataset.refresh`(미리보기 dry-run 포함). 신선도 판정·quota 원천은 앱 소유다.
"use client";

import * as React from "react";
import type { ActionTarget, OpsMeta } from "./ops-contract.gen.js";
import type { OpsDatasetItem } from "./ops-contract-pipeline.js";
import { OpsFlagBadges, OpsStatusBadge } from "./ops-badges.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs } from "./ops-time-format.js";
import {
  OpsActionBar, OpsGeneratedAt, OpsLink, OpsMeter, OpsScreenAction, OpsScreenFallback, OpsSourceNotice, formatCount, formatRatio,
  type OpsActionHandlers, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type DatasetFreshnessLinks = {
  dataset?: (datasetKey: string) => string;
};

export type DatasetFreshnessProps = OpsScreenStateProps & {
  items: OpsDatasetItem[] | null;
  meta?: OpsMeta | null;
  links?: DatasetFreshnessLinks;
  actions?: OpsActionHandlers;
  height?: React.CSSProperties["height"];
  className?: string;
};

function RefreshActions({ item, handlers }: { item: OpsDatasetItem; handlers?: OpsActionHandlers }) {
  if (!handlers) return null;
  const target: ActionTarget = { kind: "dataset", id: item.dataset_key };
  const refresh = item.allowed_actions.find((a) => a.action === "dataset.refresh");
  return (
    <div className="grid gap-1" data-slot="dataset-freshness-actions">
      {refresh && (
        <>
          <OpsScreenAction allowed={refresh} target={target} handlers={handlers}
            description={`${item.label} 데이터셋을 지금 다시 수집합니다.`} />
          <OpsScreenAction allowed={refresh} target={target} handlers={handlers} dryRun label="미리보기(dry-run)"
            description="효과 없이 갱신 계획만 확인합니다." />
        </>
      )}
      <OpsActionBar actions={item.allowed_actions} exclude={["dataset.refresh"]} target={target} handlers={handlers} />
    </div>
  );
}

export function DatasetFreshness({ items, meta, links, actions, height, loading, error, onRetry, className }: DatasetFreshnessProps) {
  const columns = React.useMemo<ColumnDef<OpsDatasetItem>[]>(() => [
    {
      id: "dataset", header: "데이터셋", meta: { rowHeader: true, wrap: true },
      cell: ({ row }) => (
        <span className="grid gap-0.5">
          <OpsLink href={links?.dataset?.(row.original.dataset_key)} className="font-medium">{row.original.label}</OpsLink>
          <code className="text-xs text-muted-foreground">{row.original.dataset_key}</code>
        </span>
      ),
    },
    {
      id: "state", header: "상태", meta: { wrap: true },
      cell: ({ row }) => {
        const item = row.original;
        return (
          <span className="grid gap-1">
            <span className="flex flex-wrap items-center gap-1">
              <OpsStatusBadge domain="freshness" value={item.state} />
              <OpsFlagBadges flags={item.flags} />
            </span>
            {item.flags.cooldown && item.cooldown_until && (
              <span className="text-xs text-muted-foreground">대기 ~ <KstTime value={item.cooldown_until} /></span>
            )}
          </span>
        );
      },
    },
    {
      id: "interval", header: "주기(설정 / 실제)",
      cell: ({ row }) => {
        const { policy, actual } = row.original;
        return (
          <span className="grid gap-0.5 text-xs tabular-nums">
            <span>{formatDurationMs(policy.expected_interval_ms)} / {formatDurationMs(actual.observed_interval_p50_ms)}</span>
            <span className="text-muted-foreground">SLA {formatDurationMs(policy.sla_ms)} · 정책 r{policy.revision}</span>
          </span>
        );
      },
    },
    {
      id: "last", header: "마지막 성공·시도",
      cell: ({ row }) => (
        <span className="grid gap-0.5 text-xs">
          <span>성공 <KstTime value={row.original.actual.last_success_at} relative /></span>
          <span className="text-muted-foreground">시도 <KstTime value={row.original.actual.last_attempt_at} relative /></span>
        </span>
      ),
    },
    {
      id: "failures", header: "연속 실패", meta: { align: "right" },
      cell: ({ row }) => (
        <span className={cn("tabular-nums", row.original.consecutive_failures > 0 && "font-medium text-destructive")}>
          {formatCount(row.original.consecutive_failures)}
        </span>
      ),
    },
    {
      id: "quota", header: "quota",
      cell: ({ row }) => {
        const { quota } = row.original;
        if (!quota) return "—";
        const ratio = quota.limit > 0 ? quota.used / quota.limit : null;
        return (
          <span className="grid gap-0.5">
            <OpsMeter ratio={ratio} label={`${row.original.label} quota 사용률`} tone={ratio !== null && ratio >= 1 ? "warning" : "info"}
              text={`${formatCount(quota.used)} / ${formatCount(quota.limit)}`} slot="dataset-freshness-quota" />
            {quota.resets_at && <span className="text-xs text-muted-foreground">초기화 <KstTime value={quota.resets_at} relative /></span>}
          </span>
        );
      },
    },
    {
      id: "completeness", header: "완결성",
      cell: ({ row }) => {
        const { completeness } = row.original;
        if (!completeness) return "—";
        return (
          <span className="grid gap-0.5 text-xs tabular-nums">
            <span>{formatRatio(completeness.ratio)}</span>
            {completeness.quarantined_rows > 0 && <span className="text-muted-foreground">격리 {formatCount(completeness.quarantined_rows)}행</span>}
          </span>
        );
      },
    },
    { id: "actions", header: "동작", cell: ({ row }) => <RefreshActions item={row.original} handlers={actions} /> },
  ], [links, actions]);

  return (
    <div data-slot="dataset-freshness" className={cn("grid gap-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {items === null ? (
        <OpsScreenFallback slot="dataset-freshness" loading={loading} error={error} onRetry={onRetry} />
      ) : (
        <VirtualTable columns={columns} data={items} getRowId={(item) => item.dataset_key} ariaLabel="데이터셋 신선도 표"
          containerRole="region" containerAriaLabel="데이터셋 신선도 표" tableSlot="dataset-freshness-table" wrapCells
          virtualized={height !== undefined} height={height} stickyHeader={height !== undefined}
          rowProps={(item) => ({ "data-state": item.state } as React.ComponentProps<"tr">)}
          emptyMessage="등록된 데이터셋이 없습니다." />
      )}
    </div>
  );
}
