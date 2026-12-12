// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 데이터셋 신선도(설계 §3.2 화면 7, §4.8a): 상태(freshness), 플래그(격리·대기 시간·한도 소진), 설정 주기 vs 실제, SLA,
// 연속 실패, quota 막대, 완결성, 정책 revision, `dataset.refresh`(미리보기 dry-run 포함). 신선도 판정·quota 원천은 앱 소유다.
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsMeta } from "./ops-contract.gen.js";
import type { OpsDatasetItem } from "./ops-contract-pipeline.js";
import { OpsFlagBadges, OpsStatusBadge } from "./ops-badges.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs } from "./ops-time-format.js";
import {
  OpsActionBar, OpsGeneratedAt, OpsLink, OpsMeter, OpsScreenAction, OpsScreenFallback, OpsSourceNotice, formatCount, formatRatio, opsEmptyMessage,
  type OpsActionHandlers, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { JsonViewer } from "./ops-json.js";
import { OpsActionStateProvider, useOpsActionDraft, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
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
  /** 동작 상태 저장소. 주면 화면이 다시 mount돼도 진행 중 동작·초안이 남는다. 기본은 화면마다 하나. */
  actionStore?: OpsActionStateStore;
  /** 스냅샷 토큰. 기본은 `meta.generated_at`. 바뀌면 동작 버튼의 반영 대기가 풀린다. 둘 다 없으면 잠그지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  /** 미리보기 결과(`data.effect`) 표시. 기본은 가린 JSON. */
  renderDryRunPlan?: (item: OpsDatasetItem, effect: Record<string, unknown>) => React.ReactNode;
  /** 목록 원천 이름(`meta.sources`). 확인 불가면 빈 목록을 "없음"으로 보이지 않는다. 기본은 없음(앱 레지스트리). */
  listSources?: readonly string[];
  height?: React.CSSProperties["height"];
  className?: string;
};

const NO_SOURCES: readonly string[] = [];

type PreviewDraft = { effect: Record<string, unknown> | null; fingerprint: string } | undefined;

/** 데이터셋 상태가 바뀌었는지 보는 지문. 바뀌면 앞 미리보기 계획은 낡은 것이라 보이지 않는다. */
function datasetFingerprint(item: OpsDatasetItem): string {
  return JSON.stringify([item.state, item.policy.revision, item.actual.last_attempt_at, item.actual.last_success_at, item.consecutive_failures,
    item.cooldown_until, item.flags]);
}

function RefreshActions({ item, handlers, renderPlan }: {
  item: OpsDatasetItem;
  handlers?: OpsActionHandlers;
  renderPlan?: DatasetFreshnessProps["renderDryRunPlan"];
}) {
  const [draft, setPreview] = useOpsActionDraft<PreviewDraft>(`dataset-preview:${item.dataset_key}`, undefined);
  if (!handlers) return null;
  const fingerprint = datasetFingerprint(item);
  const preview = draft?.fingerprint === fingerprint ? draft : undefined;
  const target: OpsActionTarget = { kind: "dataset", id: item.dataset_key };
  const refresh = item.allowed_actions.find((a) => a.action === "dataset.refresh" && !a.dry_run);
  const dry = item.allowed_actions.find((a) => a.action === "dataset.refresh" && a.dry_run) ?? null;
  // 두 버튼이 같은 이유로 막혔으면 이유 문구는 한 번만 보인다(접근성 설명은 둘 다 유지).
  const sameReason = Boolean(refresh?.disabled_reason) && refresh?.disabled_reason === dry?.disabled_reason;
  return (
    <div className="grid gap-1" data-slot="dataset-freshness-actions">
      {refresh && (
        <OpsScreenAction allowed={refresh} target={target} handlers={handlers}
          description={`${item.label} 데이터셋을 지금 다시 수집합니다.`} />
      )}
      {dry && (
        <OpsScreenAction allowed={dry} target={target} handlers={handlers} dryRun label="미리보기(dry-run)"
          description="효과 없이 갱신 계획만 확인합니다." disabledReasonDisplay={sameReason ? "sr-only" : "visible"}
          onResult={(response) => {
            if (response.result === "accepted" || response.result === "unchanged") setPreview({ effect: response.effect ?? null, fingerprint });
          }} />
      )}
      {preview && (
        <div data-slot="dataset-freshness-plan" className="grid gap-1">
          <span className="text-xs text-muted-foreground">미리보기 계획(효과 없음)</span>
          {preview.effect
            ? (renderPlan ? renderPlan(item, preview.effect) : <JsonViewer value={preview.effect} className="max-h-48" />)
            : <span className="text-xs text-muted-foreground">서버가 계획을 돌려주지 않았습니다.</span>}
        </div>
      )}
      <OpsActionBar actions={item.allowed_actions} exclude={["dataset.refresh"]} target={target} handlers={handlers} />
    </div>
  );
}

export function DatasetFreshness({ actionStore, snapshotVersion, items, meta, links, actions, renderDryRunPlan, listSources = NO_SOURCES, height, loading, error, onRetry, className }: DatasetFreshnessProps) {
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
    { id: "actions", header: "동작", cell: ({ row }) => <RefreshActions item={row.original} handlers={actions} renderPlan={renderDryRunPlan} /> },
  ], [links, actions, renderDryRunPlan]);

  return (
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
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
          emptyMessage={opsEmptyMessage(meta, listSources, "등록된 데이터셋이 없습니다.")} />
      )}
    </div>
    </OpsActionStateProvider>
  );
}
