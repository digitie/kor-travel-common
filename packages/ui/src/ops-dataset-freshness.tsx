// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 데이터셋 신선도(설계 §3.2 화면 7, §4.8a): 상태(freshness), 플래그(격리·대기 시간·한도 소진), 설정 주기 vs 실제, SLA,
// 연속 실패, quota 막대, 완결성, 정책 revision, `dataset.refresh`(미리보기 dry-run 포함). 신선도 판정·quota 원천은 앱 소유다.
// parity G8: 차원 열(provider·sync_scope 등)·다음 실행·이슈·진행 중 작업 링크, 내장 검색·상태 필터·요약, 행 선택.
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsMeta, OpsWorkItemRef } from "./ops-contract.gen.js";
import type { OpsDatasetItem } from "./ops-contract-pipeline.js";
import { OpsFlagBadges, OpsStatusBadge } from "./ops-badges.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs } from "./ops-time-format.js";
import {
  OpsActionBar, OpsGeneratedAt, OpsLink, OpsMeter, OpsScreenAction, OpsScreenFallback, OpsSourceNotice, formatCount, formatRatio, opsEmptyMessage,
  type OpsActionHandlers, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { JsonViewer } from "./ops-json.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { OpsActionStateProvider, useOpsActionDraft, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type DatasetFreshnessLinks = {
  dataset?: (datasetKey: string) => string;
  /** 진행 중·최근 작업(`active_work_item`·`latest_work_item`) 링크. */
  workItem?: (ref: OpsWorkItemRef) => string;
  /** 무결성 이슈 목록 링크(이슈가 있을 때만 쓴다). */
  issues?: (item: OpsDatasetItem) => string;
};

/** 내장 상태 필터 값. */
export type DatasetFreshnessPreset = "all" | "failing" | "stale" | "never_run" | "disabled" | "unknown" | "issues";

const PRESET_LABELS: ReadonlyArray<readonly [DatasetFreshnessPreset, string]> = [
  ["all", "전체"], ["failing", "실패"], ["stale", "SLA 초과"], ["never_run", "미실행"], ["disabled", "비활성"],
  ["unknown", "확인 불가"], ["issues", "이슈 있음"],
];

/** 프리셋 판정(요약 수와 같은 규칙). */
export function datasetMatchesPreset(item: OpsDatasetItem, preset: DatasetFreshnessPreset): boolean {
  switch (preset) {
    case "failing": return item.consecutive_failures > 0;
    case "stale": return item.state === "stale";
    case "never_run": return item.state === "never_run";
    case "disabled": return item.state === "disabled";
    case "unknown": return item.state === "unknown";
    case "issues": return (item.issues?.open_count ?? 0) > 0;
    default: return true;
  }
}

/** 검색어(대소문자 무시)가 라벨·key·차원 값 중 하나에 들어 있는가. */
export function datasetMatchesSearch(item: OpsDatasetItem, query: string): boolean {
  const q = query.trim().toLocaleLowerCase("ko-KR");
  if (!q) return true;
  const texts = [item.label, item.dataset_key, ...(item.dimensions ?? []).map((d) => d.value ?? "")];
  return texts.some((text) => text.toLocaleLowerCase("ko-KR").includes(q));
}

/** 차원 열 정의: 항목들의 `dimensions[].key`를 처음 본 순서대로(라벨은 처음 본 값). */
export function datasetDimensionColumns(items: readonly OpsDatasetItem[]): Array<{ key: string; label: string }> {
  const seen = new Map<string, string>();
  for (const item of items) for (const d of item.dimensions ?? []) if (!seen.has(d.key)) seen.set(d.key, d.label);
  return [...seen].map(([key, label]) => ({ key, label }));
}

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
  /** 내장 검색·상태 필터·요약 줄(opt-in, 기본 꺼짐). */
  filters?: boolean;
  /** "상태" 뒤에 둘 차원의 key. 좁은 화면에서 상태가 먼저 보여야 할 때 숫자 차원을 넘긴다. 기본은 모든 차원이 상태 앞이다. */
  dimensionsAfterState?: readonly string[];
  /** 선택된 행(`dataset_key`). 바뀌면 그 행을 화면 안으로 스크롤한다. */
  selectedKey?: string | null;
  /** 행 클릭·Enter로 선택. 주면 행이 선택 가능해진다. */
  onSelect?: (item: OpsDatasetItem) => void;
};

const NO_SOURCES: readonly string[] = [];

const dimensionColumn = (dimension: { key: string; label: string }): ColumnDef<OpsDatasetItem> => ({
  id: `dim:${dimension.key}`, header: dimension.label, meta: { wrap: true },
  cell: ({ row }) => {
    const value = (row.original.dimensions ?? []).find((d) => d.key === dimension.key)?.value;
    return value ? <span className="font-mono text-xs" data-dimension={dimension.key}>{value}</span> : <span className="text-muted-foreground">—</span>;
  },
});

type PreviewDraft = { effect: Record<string, unknown> | null; fingerprint: string } | undefined;

/** 데이터셋 상태가 바뀌었는지 보는 지문. 바뀌면 앞 미리보기 계획은 낡은 것이라 보이지 않는다. */
function datasetFingerprint(item: OpsDatasetItem): string {
  return JSON.stringify([item.state, item.policy.revision, item.actual.last_attempt_at, item.actual.last_success_at, item.consecutive_failures,
    item.cooldown_until, item.flags]);
}

export function RefreshActions({ item, handlers, renderPlan }: {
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

function WorkItemLink({ label, item, href }: { label: string; item: OpsWorkItemRef; href?: (ref: OpsWorkItemRef) => string }) {
  return (
    <span className="flex flex-wrap items-center gap-1 text-xs">
      <span className="text-muted-foreground">{label}</span>
      <OpsLink href={href?.(item)} className="font-mono">{item.label ?? `${item.kind}:${item.item_id.slice(0, 8)}`}</OpsLink>
      <OpsStatusBadge domain="work_item" value={item.status} />
    </span>
  );
}

function severityTitle(counts: Readonly<Record<string, number>> | undefined): string | undefined {
  const entries = Object.entries(counts ?? {}).filter(([, n]) => n > 0);
  return entries.length ? entries.map(([k, n]) => `${k} ${n}`).join(" · ") : undefined;
}

function DatasetFilters({ query, onQuery, preset, onPreset, counts }: {
  query: string;
  onQuery: (value: string) => void;
  preset: DatasetFreshnessPreset;
  onPreset: (value: DatasetFreshnessPreset) => void;
  counts: { rows: number; failing: number; stale: number; neverRun: number; issues: number };
}) {
  const id = React.useId();
  return (
    <div data-slot="dataset-freshness-filters" className="flex flex-wrap items-end gap-3">
      <div className="grid gap-1">
        <Label htmlFor={`${id}-q`}>검색</Label>
        <Input id={`${id}-q`} type="search" value={query} placeholder="이름·key·범위" onChange={(event) => onQuery(event.target.value)} className="w-56" />
      </div>
      <div className="grid gap-1">
        <Label htmlFor={`${id}-preset`}>상태</Label>
        <NativeSelect id={`${id}-preset`} value={preset} onChange={(event) => onPreset(event.target.value as DatasetFreshnessPreset)}>
          {PRESET_LABELS.map(([value, label]) => <NativeSelectOption key={value} value={value}>{label}</NativeSelectOption>)}
        </NativeSelect>
      </div>
      <p data-slot="dataset-freshness-summary" className="flex flex-wrap gap-3 text-xs tabular-nums text-muted-foreground" aria-live="polite">
        <span data-count="rows">행 {formatCount(counts.rows)}</span>
        <span data-count="failing" className={cn(counts.failing > 0 && "font-medium text-destructive")}>실패 {formatCount(counts.failing)}</span>
        <span data-count="stale" className={cn(counts.stale > 0 && "font-medium text-kt-warning")}>SLA 초과 {formatCount(counts.stale)}</span>
        <span data-count="never_run">미실행 {formatCount(counts.neverRun)}</span>
        <span data-count="issues" className={cn(counts.issues > 0 && "font-medium text-destructive")}>이슈 {formatCount(counts.issues)}</span>
      </p>
    </div>
  );
}

export function DatasetFreshness({ actionStore, snapshotVersion, items, meta, links, actions, renderDryRunPlan, listSources = NO_SOURCES, height, loading, error, onRetry, className, filters = false, dimensionsAfterState = NO_SOURCES, selectedKey, onSelect }: DatasetFreshnessProps) {
  const [query, setQuery] = React.useState("");
  const [preset, setPreset] = React.useState<DatasetFreshnessPreset>("all");
  const dimensionColumns = React.useMemo(() => datasetDimensionColumns(items ?? []), [items]);
  const visible = React.useMemo(
    () => (items ?? []).filter((item) => datasetMatchesSearch(item, query) && datasetMatchesPreset(item, preset)),
    [items, query, preset],
  );
  const counts = React.useMemo(() => {
    const all = items ?? [];
    return {
      rows: all.length,
      failing: all.filter((item) => datasetMatchesPreset(item, "failing")).length,
      stale: all.filter((item) => datasetMatchesPreset(item, "stale")).length,
      neverRun: all.filter((item) => datasetMatchesPreset(item, "never_run")).length,
      issues: all.reduce((sum, item) => sum + (item.issues?.open_count ?? 0), 0),
    };
  }, [items]);
  const rootRef = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => {
    if (!selectedKey) return;
    const rows = rootRef.current?.querySelectorAll<HTMLElement>('[data-slot="dataset-freshness-table"] tr[data-dataset-key]') ?? [];
    for (const row of rows) {
      if (row.dataset.datasetKey === selectedKey) {
        row.scrollIntoView?.({ block: "nearest" });
        break;
      }
    }
  }, [selectedKey]);
  // 앱이 배열을 그릴 때마다 새로 만들어 넘겨도 열을 다시 만들지 않는다.
  const afterKeys = JSON.stringify(dimensionsAfterState);
  const columns = React.useMemo<ColumnDef<OpsDatasetItem>[]>(() => {
    const after = new Set(JSON.parse(afterKeys) as string[]);
    return [
    {
      id: "dataset", header: "데이터셋", meta: { rowHeader: true, wrap: true },
      cell: ({ row }) => (
        <span className="grid gap-0.5">
          <OpsLink href={links?.dataset?.(row.original.dataset_key)} className="font-medium">{row.original.label}</OpsLink>
          <code className="text-xs text-muted-foreground">{row.original.dataset_key}</code>
          {row.original.active_work_item && <WorkItemLink label="진행 중" item={row.original.active_work_item} href={links?.workItem} />}
          {!row.original.active_work_item && row.original.latest_work_item && <WorkItemLink label="최근" item={row.original.latest_work_item} href={links?.workItem} />}
        </span>
      ),
    },
    ...dimensionColumns.filter((dimension) => !after.has(dimension.key)).map(dimensionColumn),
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
    ...dimensionColumns.filter((dimension) => after.has(dimension.key)).map(dimensionColumn),
    {
      id: "interval", header: "주기(설정 / 실제)",
      cell: ({ row }) => {
        const { policy, actual } = row.original;
        return (
          <span className="grid gap-0.5 text-xs tabular-nums">
            <span>{formatDurationMs(policy.expected_interval_ms)} / {formatDurationMs(actual.observed_interval_p50_ms)}</span>
            <span className="text-muted-foreground">SLA {formatDurationMs(policy.sla_ms)} · 정책 r{policy.revision}</span>
            {policy.enabled === false && <span data-slot="dataset-freshness-policy-off" className="text-muted-foreground line-through">정책 꺼짐</span>}
            {policy.summary && <span className="text-muted-foreground">{policy.summary}</span>}
          </span>
        );
      },
    },
    {
      id: "next", header: "다음 실행",
      cell: ({ row }) => {
        const { next_run_at: next, schedule_names: names = [] } = row.original;
        if (!next && !names.length) return <span className="text-xs text-muted-foreground">스케줄 없음</span>;
        return (
          <span className="text-xs" title={names.length ? names.join(", ") : undefined} data-slot="dataset-freshness-next">
            {next ? <KstTime value={next} relative /> : <span className="text-muted-foreground">—</span>}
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
    {
      id: "issues", header: "이슈", meta: { align: "right" },
      cell: ({ row }) => {
        const issues = row.original.issues;
        if (!issues) return <span className="text-muted-foreground">—</span>;
        const count = issues.open_count;
        const text = <span className={cn("tabular-nums", count > 0 && "font-medium text-destructive")} title={severityTitle(issues.severity_counts)}>{formatCount(count)}</span>;
        return <span data-slot="dataset-freshness-issues">{count > 0 && links?.issues ? <OpsLink href={links.issues(row.original)} label={`${row.original.label} 이슈 ${count}건`}>{text}</OpsLink> : text}</span>;
      },
    },
    {
      id: "actions", header: "동작",
      // 동작 대화(portal)의 클릭·키가 React 트리로 행까지 올라가 행 선택을 일으키지 않게 막는다.
      cell: ({ row }) => (
        <div role="presentation" data-row-action="" onClick={(event) => event.stopPropagation()}
          onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") event.stopPropagation(); }}>
          <RefreshActions item={row.original} handlers={actions} renderPlan={renderDryRunPlan} />
        </div>
      ),
    },
    ];
  }, [links, actions, renderDryRunPlan, dimensionColumns, afterKeys]);
  const filtered = filters && (query.trim() !== "" || preset !== "all");

  return (
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div ref={rootRef} data-slot="dataset-freshness" className={cn("grid gap-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {items !== null && filters && (
        <DatasetFilters query={query} onQuery={setQuery} preset={preset} onPreset={setPreset} counts={counts} />
      )}
      {items === null ? (
        <OpsScreenFallback slot="dataset-freshness" loading={loading} error={error} onRetry={onRetry} />
      ) : (
        <VirtualTable columns={columns} data={filters ? visible : items} getRowId={(item) => item.dataset_key} ariaLabel="데이터셋 신선도 표"
          containerRole="region" containerAriaLabel="데이터셋 신선도 표" tableSlot="dataset-freshness-table" wrapCells
          virtualized={height !== undefined} height={height} stickyHeader={height !== undefined}
          onRowClick={onSelect} isRowActive={selectedKey != null ? (item) => item.dataset_key === selectedKey : undefined}
          rowProps={(item) => ({
            "data-freshness": item.state,
            "data-dataset-key": item.dataset_key,
            "data-selected": selectedKey != null && item.dataset_key === selectedKey ? "" : undefined,
            "aria-current": selectedKey != null && item.dataset_key === selectedKey ? "true" : undefined,
          } as React.ComponentProps<"tr">)}
          emptyMessage={filtered && (items?.length ?? 0) > 0 ? "조건에 맞는 데이터셋이 없습니다." : opsEmptyMessage(meta, listSources, "등록된 데이터셋이 없습니다.")} />
      )}
    </div>
    </OpsActionStateProvider>
  );
}
