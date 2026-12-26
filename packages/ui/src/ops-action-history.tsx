// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 대상별 동작 감사 이력(parity G2, `GET {ops}/actions?target_kind=&target_id=`)과 결과 미상(`unknown`)의 운영자 확정
// (`POST {ops}/actions/{action_id}/resolve`). 운영자는 요청자와 동작 ID(멱등 키)로 감사 행을 찾고, 결과를 모르는 동작은 대상
// 상태를 직접 확인한 뒤 "반영됨"·"반영 안 됨"과 사유를 남겨 확정한다. 같은 키로 새 요청을 보내지 않는다.
"use client";

import * as React from "react";
import type { OpsActionRecord, OpsMeta } from "./ops-contract.gen.js";
import type { OpsActionRunResponse } from "./ops-action-button.js";
import { overlapNote } from "./ops-collection-model.js";
import { OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { CursorPager, type CursorPagerProps } from "./ops-cursor-pager.js";
import { disabledReasonLabel } from "./ops-status.js";
import { KstTime } from "./ops-time.js";
import { OpsGeneratedAt, OpsScreenFallback, OpsSourceNotice, opsActionLabel, type OpsScreenStateProps } from "./ops-screen-parts.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { ResolveActionDialog, type OpsActionResolve } from "./ops-action-resolve.js";
import { actionRecordKey, ResolveProgressProvider } from "./ops-action-progress.js";
import { cn } from "./utils.js";

export type ActionHistoryProps = OpsScreenStateProps & {
  items: OpsActionRecord[] | null;
  meta?: OpsMeta | null;
  pager?: Pick<CursorPagerProps, "hasPrev" | "nextCursor" | "onFirst" | "onNext" | "pageSize" | "onPageSize"> | null;
  /** 운영자 확정. 주지 않으면 확정 버튼을 그리지 않는다. 네트워크 오류는 throw로 알린다. */
  resolve?: OpsActionResolve;
  /** 확정 결과를 받은 뒤(목록 다시 읽기 등). */
  onResolved?: (actionId: string, response: OpsActionRunResponse) => void;
  /** 동작 이름. 기본 `opsActionLabel`. */
  actionLabel?: (action: string) => string;
  /** 강조할 동작 ID(예: 방금 보낸 요청). */
  highlightActionId?: string | null;
  className?: string;
};

const RESOLVED_BY_LABELS: Readonly<Record<string, string>> = { requery: "재조회로 확정", operator: "운영자 확인으로 확정" };

function ResultCell({ record }: { record: OpsActionRecord }) {
  const registry = useOpsStatusRegistry();
  if (record.state === "in_progress" || !record.result) {
    return <span className="text-xs text-muted-foreground" data-slot="ops-action-history-pending">처리 중</span>;
  }
  const overlap = overlapNote(record.effect?.overlap);
  return (
    <span className="grid gap-0.5 text-xs">
      <OpsToneBadge entry={registry.get("action_result", record.result)} data-value={record.result} />
      {record.reason_code && <span className="text-muted-foreground">{disabledReasonLabel(record.reason_code)}</span>}
      {overlap && <span className="text-muted-foreground">{overlap}</span>}
    </span>
  );
}

function ResolutionCell({ record }: { record: OpsActionRecord }) {
  if (!record.resolved_by) return <span className="text-muted-foreground">—</span>;
  return (
    <span className="grid gap-0.5 text-xs" data-slot="ops-action-history-resolution" data-resolved-by={record.resolved_by}>
      <span>{RESOLVED_BY_LABELS[record.resolved_by] ?? `기타 확정(${record.resolved_by})`}</span>
      {record.resolution_actor && <span className="text-muted-foreground">확인자 {record.resolution_actor}</span>}
      {record.resolution_reason && <span className="text-muted-foreground wrap-anywhere">{record.resolution_reason}</span>}
    </span>
  );
}

type ResolveProps = Pick<ActionHistoryProps, "resolve" | "onResolved"> & { record: OpsActionRecord; label: string; buttonClassName?: string };

function ResolveCell({ record, resolve, label, ...props }: ResolveProps) {
  if (!resolve || record.state !== "done" || record.result !== "unknown") return null;
  return <ResolveActionDialog actionId={record.action_id} actor={record.actor} resolve={resolve} label={label} {...props} />;
}

export function ActionHistory({ items, meta, pager, resolve, onResolved, actionLabel = opsActionLabel, highlightActionId, loading, error, onRetry, className }: ActionHistoryProps) {
  const columns = React.useMemo<ColumnDef<OpsActionRecord>[]>(() => [
    // 결과가 먼저 볼 값이다. 표가 놓인 칸이 30rem보다 좁으면 시각과 처리 열을 없애고 동작 이름 아래에 둔다. 둘 중 하나는 늘
    // display:none이라 화면 읽기 프로그램은 한 번만 읽는다.
    { id: "result", header: "결과", meta: { className: "min-w-36 @max-[30rem]/ops-history:min-w-28" }, cell: ({ row }) => <ResultCell record={row.original} /> },
    {
      id: "action", header: "동작", meta: { rowHeader: true, wrap: true, className: "min-w-44 @max-[30rem]/ops-history:min-w-40" },
      cell: ({ row }) => (
        <span className="grid gap-0.5 wrap-anywhere">
          <span>{actionLabel(row.original.action)}{row.original.dry_run ? <span className="text-xs text-muted-foreground"> (미리보기)</span> : null}</span>
          <code className="font-mono text-xs text-muted-foreground select-text" data-slot="ops-action-history-id">{row.original.action_id}</code>
          <KstTime value={row.original.created_at} className="hidden text-xs text-muted-foreground @max-[30rem]/ops-history:block" />
          <span className="hidden @max-[30rem]/ops-history:not-empty:block">
            <ResolveCell record={row.original} resolve={resolve} onResolved={onResolved} label={actionLabel(row.original.action)} buttonClassName="my-1.5 min-h-11" />
          </span>
        </span>
      ),
    },
    { id: "at", header: "시각", meta: { className: "@max-[30rem]/ops-history:hidden" }, cell: ({ row }) => <KstTime value={row.original.created_at} className="text-xs whitespace-nowrap" /> },
    { id: "actor", header: "요청자", cell: ({ row }) => <span className="text-xs">{row.original.actor_name ?? row.original.actor}{row.original.attempt > 1 ? <span className="text-muted-foreground"> · 시도 {row.original.attempt}</span> : null}</span> },
    { id: "reason", header: "사유", meta: { wrap: true, className: "min-w-44" }, cell: ({ row }) => row.original.reason ? <span className="text-xs wrap-anywhere">{row.original.reason}</span> : <span className="text-muted-foreground">—</span> },
    { id: "resolution", header: "확정", meta: { wrap: true, className: "min-w-44" }, cell: ({ row }) => <ResolutionCell record={row.original} /> },
    {
      id: "ops", header: "처리", meta: { className: "@max-[30rem]/ops-history:hidden" },
      cell: ({ row }) => <ResolveCell record={row.original} resolve={resolve} onResolved={onResolved} label={actionLabel(row.original.action)} />,
    },
  ], [actionLabel, resolve, onResolved]);

  return (
    <div data-slot="ops-action-history" className={cn("grid gap-3", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {items === null ? (
        <OpsScreenFallback slot="ops-action-history" loading={loading} error={error} onRetry={onRetry} />
      ) : (
        <ResolveProgressProvider><div className="@container/ops-history min-w-0">
          <VirtualTable columns={columns} data={items} getRowId={(record) => actionRecordKey(record.actor, record.action_id)} ariaLabel="동작 이력"
            containerRole="region" containerAriaLabel="동작 이력" tableSlot="ops-action-history-table" wrapCells
            isRowActive={highlightActionId ? (record) => record.action_id === highlightActionId : undefined}
            rowProps={(record) => ({ "data-result": record.result ?? "in_progress" } as React.ComponentProps<"tr">)}
            emptyMessage="이 대상의 동작 기록이 없습니다." />
        </div></ResolveProgressProvider>
      )}
      {pager && <CursorPager {...pager} />}
    </div>
  );
}
