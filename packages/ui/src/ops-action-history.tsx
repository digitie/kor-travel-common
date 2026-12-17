// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 대상별 동작 감사 이력(parity G2, `GET {ops}/actions?target_kind=&target_id=`)과 결과 미상(`unknown`)의 운영자 확정
// (`POST {ops}/actions/{action_id}/resolve`). 운영자는 동작 ID(멱등 키)로 감사 행을 찾고, 결과를 모르는 동작은 대상
// 상태를 직접 확인한 뒤 "반영됨"·"반영 안 됨"과 사유를 남겨 확정한다. 같은 키로 새 요청을 보내지 않는다.
"use client";

import * as React from "react";
import type { OpsActionRecord, OpsMeta } from "./ops-contract.gen.js";
import type { OpsActionRunResponse } from "./ops-action-button.js";
import { OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { isReasonValid, OPS_REASON_MIN_LENGTH } from "./ops-confirm.js";
import { CursorPager, type CursorPagerProps } from "./ops-cursor-pager.js";
import { pyStrip } from "./ops-redaction.js";
import { disabledReasonLabel } from "./ops-status.js";
import { KstTime } from "./ops-time.js";
import { OpsGeneratedAt, OpsScreenFallback, OpsSourceNotice, opsActionLabel, type OpsScreenStateProps } from "./ops-screen-parts.js";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "./alert-dialog.js";
import { Button } from "./button.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { Textarea } from "./textarea.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type OpsActionResolutionBody = { resolution: "applied" | "not_applied"; reason: string };

export type ActionHistoryProps = OpsScreenStateProps & {
  items: OpsActionRecord[] | null;
  meta?: OpsMeta | null;
  pager?: Pick<CursorPagerProps, "hasPrev" | "nextCursor" | "onFirst" | "onNext" | "pageSize" | "onPageSize"> | null;
  /** 운영자 확정. 주지 않으면 확정 버튼을 그리지 않는다. 네트워크 오류는 throw로 알린다. */
  resolve?: (actionId: string, body: OpsActionResolutionBody) => Promise<OpsActionRunResponse>;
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
  return (
    <span className="grid gap-0.5 text-xs">
      <OpsToneBadge entry={registry.get("action_result", record.result)} data-value={record.result} />
      {record.reason_code && <span className="text-muted-foreground">{disabledReasonLabel(record.reason_code)}</span>}
    </span>
  );
}

function ResolutionCell({ record }: { record: OpsActionRecord }) {
  if (!record.resolved_by) return <span className="text-muted-foreground">—</span>;
  return (
    <span className="grid gap-0.5 text-xs" data-slot="ops-action-history-resolution" data-resolved-by={record.resolved_by}>
      <span>{RESOLVED_BY_LABELS[record.resolved_by] ?? record.resolved_by}</span>
      {record.resolution_actor && <span className="text-muted-foreground">확인자 {record.resolution_actor}</span>}
      {record.resolution_reason && <span className="text-muted-foreground [overflow-wrap:anywhere]">{record.resolution_reason}</span>}
    </span>
  );
}

/** 결과 미상 동작의 운영자 확정 대화. 사유는 5자 이상(서버도 검사, 가린 뒤 저장). */
export function ResolveActionDialog({ record, resolve, onResolved, label }: {
  record: OpsActionRecord;
  resolve: NonNullable<ActionHistoryProps["resolve"]>;
  onResolved?: ActionHistoryProps["onResolved"];
  label: string;
}) {
  const id = React.useId();
  const [resolution, setResolution] = React.useState<"applied" | "not_applied" | "">("");
  const [reason, setReason] = React.useState("");
  const [pending, setPending] = React.useState(false);
  const [status, setStatus] = React.useState<string | null>(null);
  const valid = resolution !== "" && isReasonValid(reason);
  const submit = async () => {
    if (resolution === "") return;
    setPending(true);
    setStatus(null);
    try {
      const response = await resolve(record.action_id, { resolution, reason: pyStrip(reason) });
      setStatus(response.result === "rejected" || (response.result === "blocked" && response.reason_code && response.reason_code !== "OPERATOR_CONFIRMED_NOT_APPLIED")
        ? disabledReasonLabel(response.reason_code) || "확정하지 못했습니다."
        : "확정했습니다.");
      onResolved?.(record.action_id, response);
    } catch {
      setStatus("요청을 보내지 못했습니다. 다시 시도하세요.");
    } finally {
      setPending(false);
    }
  };
  return (
    <span className="inline-flex flex-wrap items-center gap-2" data-slot="ops-action-resolve">
      <AlertDialog onOpenChange={(open) => { if (!open) { setResolution(""); setReason(""); } }}>
        <AlertDialogTrigger asChild>
          <Button variant="outline" size="sm" loading={pending}>결과 확인 처리</Button>
        </AlertDialogTrigger>
        <AlertDialogContent data-slot="ops-action-resolve-dialog">
          <AlertDialogHeader>
            <AlertDialogTitle>결과 확인 처리 — {label}</AlertDialogTitle>
            <AlertDialogDescription>
              이 요청은 결과를 확인하지 못했습니다. 대상의 실제 상태를 확인한 뒤 결과를 기록합니다. 같은 요청을 다시 보내지 않습니다.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <p className="text-xs text-muted-foreground">요청 ID <code className="font-mono select-text">{record.action_id}</code></p>
          <div className="grid gap-1.5">
            <Label htmlFor={`${id}-resolution`}>확인 결과</Label>
            <NativeSelect id={`${id}-resolution`} value={resolution} onChange={(event) => setResolution(event.target.value as "applied" | "not_applied" | "")}>
              <NativeSelectOption value="">선택하세요</NativeSelectOption>
              <NativeSelectOption value="not_applied">반영되지 않았음</NativeSelectOption>
              <NativeSelectOption value="applied">반영되었음</NativeSelectOption>
            </NativeSelect>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor={`${id}-reason`}>확인 근거(감사 기록, {OPS_REASON_MIN_LENGTH}자 이상)</Label>
            <Textarea id={`${id}-reason`} value={reason} onChange={(event) => setReason(event.target.value)} aria-describedby={`${id}-hint`} />
            <p id={`${id}-hint`} className="text-xs text-muted-foreground">비밀번호·키·개인정보는 적지 마세요. 저장 전에 가립니다.</p>
          </div>
          <AlertDialogFooter>
            <AlertDialogCancel>닫기</AlertDialogCancel>
            <AlertDialogAction disabled={!valid} onClick={() => void submit()}>기록하고 확정</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      {status && <span role="status" className="text-xs text-muted-foreground">{status}</span>}
    </span>
  );
}

export function ActionHistory({ items, meta, pager, resolve, onResolved, actionLabel = opsActionLabel, highlightActionId, loading, error, onRetry, className }: ActionHistoryProps) {
  const columns = React.useMemo<ColumnDef<OpsActionRecord>[]>(() => [
    { id: "at", header: "시각", cell: ({ row }) => <KstTime value={row.original.created_at} className="text-xs" /> },
    {
      id: "action", header: "동작", meta: { rowHeader: true, wrap: true },
      cell: ({ row }) => (
        <span className="grid gap-0.5">
          <span>{actionLabel(row.original.action)}{row.original.dry_run ? <span className="text-xs text-muted-foreground"> (미리보기)</span> : null}</span>
          <code className="font-mono text-xs text-muted-foreground select-text" data-slot="ops-action-history-id">{row.original.action_id}</code>
        </span>
      ),
    },
    { id: "result", header: "결과", cell: ({ row }) => <ResultCell record={row.original} /> },
    { id: "actor", header: "요청자", cell: ({ row }) => <span className="text-xs">{row.original.actor}{row.original.attempt > 1 ? <span className="text-muted-foreground"> · 시도 {row.original.attempt}</span> : null}</span> },
    { id: "reason", header: "사유", meta: { wrap: true }, cell: ({ row }) => row.original.reason ? <span className="text-xs [overflow-wrap:anywhere]">{row.original.reason}</span> : <span className="text-muted-foreground">—</span> },
    { id: "resolution", header: "확정", meta: { wrap: true }, cell: ({ row }) => <ResolutionCell record={row.original} /> },
    {
      id: "ops", header: "처리",
      cell: ({ row }) => resolve && row.original.state === "done" && row.original.result === "unknown"
        ? <ResolveActionDialog record={row.original} resolve={resolve} onResolved={onResolved} label={actionLabel(row.original.action)} />
        : null,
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
        <VirtualTable columns={columns} data={items} getRowId={(record) => record.action_id} ariaLabel="동작 이력"
          containerRole="region" containerAriaLabel="동작 이력" tableSlot="ops-action-history-table" wrapCells
          isRowActive={highlightActionId ? (record) => record.action_id === highlightActionId : undefined}
          rowProps={(record) => ({ "data-result": record.result ?? "in_progress" } as React.ComponentProps<"tr">)}
          emptyMessage="이 대상의 동작 기록이 없습니다." />
      )}
      {pager && <CursorPager {...pager} />}
    </div>
  );
}
