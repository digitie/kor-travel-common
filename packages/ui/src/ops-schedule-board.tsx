// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 스케줄·센서(설계 §3.2 화면 6, §4.8a): 상태, 코드 기본값(`default_status`) 대비 현재와 `override` 플래그, `overdue`(tick 지연),
// 동결·순환 hold, 마지막·다음 tick, cron 설명, 켜기·끄기·되돌리기 동작(서버 `allowed_actions`만).
// parity G4·G5: cron override(코드 기본값·저장된 override·실제 반영 여부), tick 오류 문구, 행 선택·강조(deep link).
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsMeta } from "./ops-contract.gen.js";
import type { OpsScheduleHold, OpsScheduleItem, OpsTickSummary } from "./ops-contract-pipeline.js";
import { OpsFlagBadges, OpsStatusBadge, OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import type { OpsStatusEntry, OpsStatusRegistry } from "./ops-status.js";
import { KstTime } from "./ops-time.js";
import { describeCron } from "./dagster-model.js";
import {
  OpsActionBar, OpsGeneratedAt, OpsLink, OpsScreenFallback, OpsSourceNotice, codeLabel, opsEmptyMessage,
  type OpsActionHandlers, type OpsScreenStateProps, identityLabel,
} from "./ops-screen-parts.js";
import { OpsActionStateProvider, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type ScheduleBoardLinks = {
  job?: (jobKey: string) => string;
  run?: (runId: string) => string;
  schedule?: (item: OpsScheduleItem) => string;
};

export type ScheduleBoardProps = OpsScreenStateProps & {
  items: OpsScheduleItem[] | null;
  meta?: OpsMeta | null;
  links?: ScheduleBoardLinks;
  actions?: OpsActionHandlers;
  /** 동작 상태 저장소. 주면 화면이 다시 mount돼도 진행 중 동작·초안이 남는다. 기본은 화면마다 하나. */
  actionStore?: OpsActionStateStore;
  /** 스냅샷 토큰. 기본은 `meta.generated_at`. 바뀌면 동작 버튼의 반영 대기가 풀린다. 둘 다 없으면 잠그지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  jobLabel?: (jobKey: string) => string;
  /** 목록 원천 이름(`meta.sources`). 확인 불가면 빈 목록을 "없음"으로 보이지 않는다. */
  listSources?: readonly string[];
  /** hold 이유 코드 → 문구(앱 정의 hold, 예: `PROD_FREEZE`). */
  holdReasonLabels?: Readonly<Record<string, string>>;
  height?: React.CSSProperties["height"];
  /** 강조할 행(`scheduleItemKey` 값). 바뀌면 그 행으로 스크롤한다(deep link `?schedule=`). */
  selectedKey?: string | null;
  /** 행 선택(클릭·Enter). 앱이 URL에 반영한다. */
  onSelect?: (item: OpsScheduleItem) => void;
  className?: string;
};

/** 행 선택 key — `<kind>:<name>`(같은 이름의 스케줄·센서를 가른다). */
export function scheduleItemKey(item: Pick<OpsScheduleItem, "kind" | "name">): string {
  return `${item.kind}:${item.name}`;
}

const SCHEDULE_ACTION_NOTES: Readonly<Record<string, string>> = {
  "schedule.reset": "운영 override를 지우고 코드 기본값으로 되돌립니다.",
  "sensor.reset": "운영 override를 지우고 코드 기본값으로 되돌립니다.",
  "schedule.set_cron": "운영 cron override를 저장합니다. 코드 위치를 다시 읽은 뒤 반영되므로 바로 적용되지 않을 수 있습니다.",
  "schedule.clear_cron": "운영 cron override를 지우고 코드 기본 cron으로 되돌립니다.",
  "job.launch": "이 스케줄의 job을 지금 한 번 실행합니다. 상위 API 호출이 함께 일어날 수 있습니다.",
};

/**
 * 같은 이름의 스케줄·센서가 여러 저장소·코드 위치에 있을 수 있어 행·동작 상태를 (`repository`, 코드 위치)로 나눈다.
 * 코드 위치는 `code_location`, 없으면 `job_key` 접두다. 셋 다 없으면(job 없는 센서에 위치·저장소를 주지 않은 서버)
 * 범위를 알 수 없다 — null을 돌려주고 동작은 `SCOPE_UNKNOWN`으로 막는다(다른 센서와 상태를 섞지 않게).
 */
export function opsScheduleScope(item: Pick<OpsScheduleItem, "code_location" | "job_key" | "repository">): string | null {
  const location = item.code_location || item.job_key?.split(":")[0] || "";
  const repository = item.repository || "";
  if (!location && !repository) return null;
  return JSON.stringify([repository, location]);
}

function scopedActions(item: OpsScheduleItem): OpsScheduleItem["allowed_actions"] {
  if (opsScheduleScope(item) !== null) return item.allowed_actions;
  return item.allowed_actions.map((a) => ({ ...a, disabled_reason: a.disabled_reason ?? "SCOPE_UNKNOWN" }));
}

function rowScope(item: OpsScheduleItem): string {
  return opsScheduleScope(item) ?? `unscoped:${item.name}`;
}

const DAGSTER_SOURCES: readonly string[] = ["dagster"];
const NO_LABELS: Readonly<Record<string, string>> = {};
const HOLD_KIND_LABELS: Readonly<Record<string, string>> = { freeze: "동결", rotation: "순환" };

/** Dagster tick 상태 → 레지스트리 `tick` domain 항목. */
export function tickStatusEntry(registry: OpsStatusRegistry, status: string | null | undefined): OpsStatusEntry {
  return registry.get("tick", status);
}

function Tick({ tick, runHref }: { tick: OpsTickSummary | null; runHref?: (runId: string) => string }) {
  const registry = useOpsStatusRegistry();
  if (!tick) return <span className="text-muted-foreground">—</span>;
  return (
    <span className="grid gap-0.5 text-xs" data-slot="schedule-board-last-tick">
      <span className="flex flex-wrap items-center gap-1">
        <OpsToneBadge entry={tickStatusEntry(registry, tick.status)} data-value={tick.status} />
        <KstTime value={tick.at} relative />
      </span>
      {tick.run_id && <OpsLink href={runHref?.(tick.run_id)} className="font-mono text-muted-foreground" label="tick이 만든 실행">실행 보기</OpsLink>}
      {tick.error_code && <span className="text-muted-foreground">{codeLabel({}, tick.error_code, "오류")}</span>}
      {tick.error_message && <span data-slot="schedule-board-tick-error" className="block min-w-32 text-destructive wrap-anywhere">{tick.error_message}</span>}
    </span>
  );
}

function Holds({ holds, reasonLabels }: { holds: readonly OpsScheduleHold[]; reasonLabels: Readonly<Record<string, string>> }) {
  if (!holds.length) return null;
  return (
    <ul className="grid gap-0.5 text-xs" data-slot="schedule-board-holds">
      {holds.map((hold) => (
        <li key={`${hold.kind}|${hold.source}|${hold.reason_code}|${hold.since ?? ""}`} className="flex flex-wrap items-center gap-1" data-kind={hold.kind}>
          <span className="font-medium">{codeLabel(HOLD_KIND_LABELS, hold.kind, "보류")}</span>
          <span>{codeLabel(reasonLabels, hold.reason_code, "사유")}</span>
          <span className="text-muted-foreground"><KstTime value={hold.since} /> ~ {hold.until ? <KstTime value={hold.until} /> : "해제 시까지"}</span>
        </li>
      ))}
    </ul>
  );
}

function CronCell({ item }: { item: OpsScheduleItem }) {
  const { cron, timezone, default_cron: defaultCron, override_cron: overrideCron, override_effective: effective, note } = item;
  if (!cron && !defaultCron && !overrideCron) return <>—</>;
  return (
    <span className="grid gap-0.5 text-xs" data-slot="schedule-board-cron">
      {cron && <span title={cron}>{describeCron(cron)}{timezone ? <span className="text-muted-foreground"> ({timezone})</span> : null}</span>}
      {overrideCron && (
        <span className="text-muted-foreground" data-slot="schedule-board-override">
          운영 override <code className="font-mono">{overrideCron}</code>
          {effective === true && <span> · 반영됨</span>}
          {effective === false && <span className="text-kt-warning" data-slot="schedule-board-override-mismatch"> · 저장값과 실제가 다름</span>}
        </span>
      )}
      {defaultCron && defaultCron !== cron && (
        <span className="text-muted-foreground">코드 기본값 <code className="font-mono">{defaultCron}</code></span>
      )}
      {note && <span className="text-muted-foreground">{note}</span>}
    </span>
  );
}

export function ScheduleBoard({ actionStore, snapshotVersion, listSources = DAGSTER_SOURCES, items, meta, links, actions, jobLabel = identityLabel, holdReasonLabels = NO_LABELS, height, selectedKey, onSelect, loading, error, onRetry, className }: ScheduleBoardProps) {
  const rootRef = React.useRef<HTMLDivElement>(null);
  const hasSelected = Boolean(selectedKey) && (items ?? []).some((item) => scheduleItemKey(item) === selectedKey);
  React.useEffect(() => {
    if (!selectedKey || !hasSelected) return;
    const rows = rootRef.current?.querySelectorAll<HTMLElement>("[data-schedule-key]") ?? [];
    for (const row of rows) {
      if (row.dataset.scheduleKey === selectedKey) {
        row.scrollIntoView?.({ block: "nearest" });
        break;
      }
    }
  }, [selectedKey, hasSelected]);
  const columns = React.useMemo<ColumnDef<OpsScheduleItem>[]>(() => [
    {
      id: "name", header: "이름", size: 224, meta: { rowHeader: true, wrap: true },
      cell: ({ row }) => {
        const item = row.original;
        return (
          <span className="grid gap-0.5">
            <span className="flex items-center gap-2">
              <span className="shrink-0 text-xs text-muted-foreground">{item.kind === "schedule" ? "스케줄" : "센서"}</span>
              <OpsLink href={links?.schedule?.(item)} className="font-mono text-sm">{item.name}</OpsLink>
            </span>
            {item.job_key && <OpsLink href={links?.job?.(item.job_key)} className="text-xs text-muted-foreground">{jobLabel(item.job_key)}</OpsLink>}
          </span>
        );
      },
    },
    {
      id: "status", header: "상태", meta: { wrap: true, className: "min-w-32" },
      cell: ({ row }) => {
        const item = row.original;
        const domain = item.kind === "sensor" ? "sensor" : "schedule";
        return (
          <span className="grid gap-1" data-slot="schedule-board-status">
            <span className="flex flex-wrap items-center gap-1">
              <OpsStatusBadge domain={domain} value={item.status} />
              <OpsFlagBadges flags={{ override: item.flags.override, overdue: item.flags.overdue, held: item.holds.length > 0 }} />
            </span>
            {item.default_status && (
              <DefaultStatus domain={domain} value={item.default_status} />
            )}
          </span>
        );
      },
    },
    { id: "cron", header: "주기", meta: { wrap: true }, cell: ({ row }) => <CronCell item={row.original} /> },
    { id: "holds", header: "보류", meta: { wrap: true, className: "min-w-32" }, cell: ({ row }) => row.original.holds.length ? <Holds holds={row.original.holds} reasonLabels={holdReasonLabels} /> : "—" },
    { id: "last", header: "마지막 tick", cell: ({ row }) => <Tick tick={row.original.last_tick} runHref={links?.run} /> },
    { id: "next", header: "다음 tick", cell: ({ row }) => <KstTime value={row.original.next_tick_at} relative className="text-xs" /> },
    {
      id: "actions", header: "동작", size: 192,
      cell: ({ row }) => {
        const item = row.original;
        const target: OpsActionTarget = { kind: item.kind, id: item.name };
        // 동작 대화(portal) 안의 클릭이 React 트리로 올라와 행 선택이 되지 않게 막는다.
        return (
          <div role="presentation" data-row-action="" onClick={(event) => event.stopPropagation()}
            onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") event.stopPropagation(); }}>
            <OpsActionBar actions={scopedActions(item)} target={target} handlers={actions} stateScope={rowScope(item)}
              describe={(action) => SCHEDULE_ACTION_NOTES[action]}
              initialParams={(action) => action === "schedule.set_cron" ? { cron: item.override_cron ?? item.cron ?? item.default_cron ?? "" } : undefined} />
          </div>
        );
      },
    },
  ], [links, actions, jobLabel, holdReasonLabels]);

  return (
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div ref={rootRef} data-slot="schedule-board" className={cn("grid gap-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {items === null ? (
        <OpsScreenFallback slot="schedule-board" loading={loading} error={error} onRetry={onRetry} />
      ) : (
        <VirtualTable columns={columns} data={items} getRowId={(item) => `${item.kind}:${rowScope(item)}:${item.name}`} ariaLabel="스케줄·센서 표"
          containerRole="region" containerAriaLabel="스케줄·센서 표" tableSlot="schedule-board-table" wrapCells
          virtualized={height !== undefined} height={height} stickyHeader={height !== undefined}
          rowProps={(item) => ({ "data-kind": item.kind, "data-override": item.flags.override || undefined, "data-overdue": item.flags.overdue || undefined,
            "data-schedule-key": scheduleItemKey(item), "aria-current": selectedKey && scheduleItemKey(item) === selectedKey ? "true" : undefined } as React.ComponentProps<"tr">)}
          onRowClick={onSelect} isRowActive={selectedKey ? (item) => scheduleItemKey(item) === selectedKey : undefined}
          emptyMessage={opsEmptyMessage(meta, listSources, "스케줄·센서가 없습니다.")} />
      )}
    </div>
    </OpsActionStateProvider>
  );
}

function DefaultStatus({ domain, value }: { domain: "schedule" | "sensor"; value: string }) {
  const registry = useOpsStatusRegistry();
  return (
    <span className="text-xs text-muted-foreground" data-slot="schedule-board-default-status" data-value={value}>
      코드 기본값: {registry.get(domain, value).label}
    </span>
  );
}
