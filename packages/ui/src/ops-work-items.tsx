// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 작업 단위(`OpsWorkItem`, parity §3.2 G7) 목록·상세. Dagster run 위에 앱이 묶는 작업(갱신 요청·import job·crawl run 등)을
// 한 모양으로 보인다. 필터·"새 작업" 수·deep link chip의 값과 조회는 앱이 주고, 화면은 그리기·선택·동작만 맡는다.
"use client";

import * as React from "react";
import type {
  OpsActionTarget, OpsMeta, OpsRunEvent, OpsWorkItem, OpsWorkItemDetail, OpsWorkItemMember, OpsWorkItemRelation,
} from "./ops-contract.gen.js";
import { OpsLevelBadge, OpsStatusBadge } from "./ops-badges.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { JsonViewer } from "./ops-json.js";
import { KstTime } from "./ops-time.js";
import {
  OpsActionBar, OpsFacts, OpsGeneratedAt, OpsHeadingBaseContext, OpsLink, OpsMeter, OpsScreenFallback, OpsSection, OpsSourceNotice,
  codeLabel, formatCount, formatRatio, opsEmptyMessage, opsHeadingTag,
  type OpsActionHandlers, type OpsHeadingLevel, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { disabledReasonLabel } from "./ops-status.js";
import { OpsActionStateProvider, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { Button } from "./button.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export type WorkItemLinks = {
  workItem?: (kind: string, itemId: string) => string;
  run?: (runId: string) => string;
  dataset?: (datasetKey: string) => string;
  /** 연결 항목(`related[]`) 경로. 없으면 링크 없이 보인다. */
  related?: (relation: OpsWorkItemRelation) => string | null | undefined;
};

export type WorkItemChip = { key: string; label: string; onRemove: () => void };

export type WorkItemPager = {
  hasPrev: boolean;
  nextCursor: string | null | undefined;
  onFirst: () => void;
  onNext: (cursor: string) => void;
  /** 0부터 센 지금 쪽(표시용). */
  pageIndex?: number;
  pageSize?: number;
  onPageSize?: (size: number) => void;
};

/** 작업 목록 행 key(`kind:item_id`). `selectedKey`와 같은 형식이다. */
export function workItemKey(item: Pick<OpsWorkItem, "kind" | "item_id">): string {
  return `${item.kind}:${item.item_id}`;
}

const NO_LABELS: Readonly<Record<string, string>> = {};
const LIST_SOURCES: readonly string[] = [];
const CANCELLATION_LABELS: Readonly<Record<string, string>> = {
  requested: "취소 요청됨", in_progress: "취소 진행 중", done: "취소 완료", failed: "취소 실패",
};
const RELATION_LABELS: Readonly<Record<string, string>> = {
  parent: "상위", child: "하위", projected: "대표 작업", batch: "적재 묶음", request: "요청", run: "Dagster 실행",
};
const CANCEL_DESCRIPTION = "best-effort 취소입니다. 이미 실행 중인 외부 호출은 끝까지 갈 수 있습니다.";

function describeAction(action: string): React.ReactNode {
  return action === "request.cancel" ? CANCEL_DESCRIPTION : undefined;
}

function kindLabel(labels: Readonly<Record<string, string>>, kind: string): string {
  return Object.hasOwn(labels, kind) ? (labels[kind] as string) : kind;
}

function Dimensions({ item }: { item: Pick<OpsWorkItem, "dimensions"> }) {
  const dimensions = item.dimensions ?? [];
  if (!dimensions.length) return null;
  return (
    <span data-slot="work-item-dimensions" className="flex flex-wrap gap-1">
      {dimensions.map((dim) => (
        <span key={dim.key} data-key={dim.key} title={dim.label} className="max-w-full rounded-control bg-muted px-1.5 py-0.5 font-mono text-2xs wrap-anywhere text-muted-foreground">
          {dim.key}={dim.value ?? "—"}
        </span>
      ))}
    </span>
  );
}

function Progress({ item }: { item: OpsWorkItem }) {
  const progress = item.progress;
  if (!progress || (progress.ratio == null && !progress.stage)) return <span className="text-muted-foreground">—</span>;
  return (
    <span className="grid gap-0.5">
      {progress.ratio != null && (
        <OpsMeter ratio={progress.ratio} label={`${item.label ?? item.item_id} 진행률`} text={formatRatio(progress.ratio, 0)} slot="work-item-progress" />
      )}
      {progress.stage && <span className="text-xs text-muted-foreground">{progress.stage}</span>}
    </span>
  );
}

function Cancellation({ item }: { item: OpsWorkItem }) {
  if (!item.cancellation) return null;
  return (
    <span data-slot="work-item-cancellation" data-state={item.cancellation.state} className="text-xs text-kt-warning">
      {codeLabel(CANCELLATION_LABELS, item.cancellation.state, "취소")}
    </span>
  );
}

function stop(event: React.SyntheticEvent) {
  event.stopPropagation();
}

export type WorkItemListProps = OpsScreenStateProps & {
  items: OpsWorkItem[] | null;
  meta?: OpsMeta | null;
  /** 선택된 행(`kind:item_id`). 바뀌면 그 행으로 스크롤한다. */
  selectedKey?: string | null;
  onSelect?: (item: OpsWorkItem) => void;
  links?: WorkItemLinks;
  /** 앱 필터 막대 자리(목록 위). */
  filters?: React.ReactNode;
  /** deep link로 걸린 조건(적재 묶음·부모 등). 제거 버튼을 함께 그린다. */
  chips?: readonly WorkItemChip[];
  pager?: WorkItemPager | null;
  /** 첫 쪽이 아닐 때 그 뒤에 생긴 작업 수(앱이 센다). 50 이상이면 "50+". */
  newerCount?: number | null;
  onJumpToFirst?: () => void;
  kindLabels?: Readonly<Record<string, string>>;
  actions?: OpsActionHandlers;
  actionStore?: OpsActionStateStore;
  snapshotVersion?: OpsSnapshotVersion;
  /** 목록 원천 이름(`meta.sources`). 기본은 없음(앱 DB). */
  listSources?: readonly string[];
  height?: React.CSSProperties["height"];
  className?: string;
};

export function WorkItemList({
  items, meta, selectedKey, onSelect, links, filters, chips, pager, newerCount, onJumpToFirst, kindLabels = NO_LABELS,
  actions, actionStore, snapshotVersion, listSources = LIST_SOURCES, height, loading, error, onRetry, className,
}: WorkItemListProps) {
  const rootRef = React.useRef<HTMLDivElement>(null);
  const columns = React.useMemo<ColumnDef<OpsWorkItem>[]>(() => [
    { id: "kind", header: "종류", cell: ({ row }) => <span className="text-xs">{kindLabel(kindLabels, row.original.kind)}</span> },
    {
      id: "target", header: "대상", size: 160, meta: { rowHeader: true, wrap: true, className: "min-w-40" },
      cell: ({ row }) => {
        const item = row.original;
        return (
          <span className="grid gap-0.5">
            <span role="presentation" onClick={stop} onKeyDown={stop}>
              <OpsLink href={links?.workItem?.(item.kind, item.item_id)} className="font-medium">{item.label || item.item_id}</OpsLink>
            </span>
            {item.label && <code className="text-xs text-muted-foreground">{item.item_id}</code>}
            {item.summary && <span className="text-xs text-muted-foreground">{item.summary}</span>}
            <Dimensions item={item} />
          </span>
        );
      },
    },
    {
      id: "status", header: "상태", meta: { wrap: true, className: "min-w-24" },
      cell: ({ row }) => (
        <span className="grid gap-0.5">
          <OpsStatusBadge domain="work_item" value={row.original.status} />
          <Cancellation item={row.original} />
        </span>
      ),
    },
    { id: "progress", header: "진행", cell: ({ row }) => <Progress item={row.original} /> },
    { id: "created", header: "생성", cell: ({ row }) => <KstTime value={row.original.created_at} relative className="text-xs" /> },
    {
      id: "run", header: "Dagster 실행",
      cell: ({ row }) => {
        const run = row.original.run;
        if (!run) return <span className="text-muted-foreground">—</span>;
        return (
          <span role="presentation" className="grid gap-0.5" onClick={stop} onKeyDown={stop}>
            <OpsLink href={links?.run?.(run.run_id)} className="font-mono text-xs">{run.run_id.slice(0, 8)}</OpsLink>
            {run.status && <OpsStatusBadge domain="run" value={run.status} />}
          </span>
        );
      },
    },
    {
      id: "actions", header: "동작",
      cell: ({ row }) => {
        const item = row.original;
        const target: OpsActionTarget = { kind: item.kind, id: item.item_id };
        return (
          <span role="presentation" onClick={stop} onKeyDown={stop}>
            <OpsActionBar actions={item.allowed_actions} target={target} handlers={actions} describe={describeAction} />
          </span>
        );
      },
    },
  ], [kindLabels, links, actions]);

  React.useEffect(() => {
    if (!selectedKey || !rootRef.current) return;
    const row = [...rootRef.current.querySelectorAll<HTMLElement>("[data-work-item-key]")].find((el) => el.dataset.workItemKey === selectedKey);
    row?.scrollIntoView?.({ block: "nearest" });
  }, [selectedKey, items]);

  const showNewer = Boolean(pager?.hasPrev && newerCount && newerCount > 0 && onJumpToFirst);
  return (
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div ref={rootRef} data-slot="work-item-list" className={cn("grid gap-3", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {filters}
      {chips && chips.length > 0 && (
        <ul aria-label="걸린 조건" data-slot="work-item-chips" className="flex flex-wrap gap-2">
          {chips.map((chip) => (
            <li key={chip.key} data-key={chip.key} className="inline-flex items-center gap-1 rounded-control border border-kt-border px-2 py-0.5 text-xs">
              <span>{chip.label}</span>
              <Button variant="ghost" size="sm" className="max-md:min-h-11 max-md:min-w-11" aria-label={`${chip.label} 조건 빼기`} onClick={chip.onRemove}>×</Button>
            </li>
          ))}
        </ul>
      )}
      {showNewer && (
        <Button variant="outline" size="sm" data-slot="work-item-newer" className="justify-self-start" onClick={onJumpToFirst}>
          새 작업 {(newerCount as number) >= 50 ? "50+" : formatCount(newerCount)}건 — 처음으로
        </Button>
      )}
      {items === null ? (
        <OpsScreenFallback slot="work-item-list" loading={loading} error={error} onRetry={onRetry} />
      ) : (
        <VirtualTable columns={columns} data={items} getRowId={workItemKey} ariaLabel="작업 표"
          containerRole="region" containerAriaLabel="작업 표" tableSlot="work-item-table" wrapCells
          virtualized={height !== undefined} height={height} stickyHeader={height !== undefined}
          onRowClick={onSelect} isRowActive={selectedKey ? (item) => workItemKey(item) === selectedKey : undefined}
          rowProps={(item) => ({
            "data-work-item-key": workItemKey(item), "data-status": item.status,
            "aria-current": selectedKey && workItemKey(item) === selectedKey ? "true" : undefined,
          } as React.ComponentProps<"tr">)}
          emptyMessage={opsEmptyMessage(meta, listSources, "작업이 없습니다.")} />
      )}
      {pager && (
        <div className="flex flex-wrap items-center gap-3">
          {pager.pageIndex !== undefined && items && (
            <span data-slot="work-item-page" className="text-xs text-muted-foreground">{pager.pageIndex + 1}쪽 · 이 쪽 {formatCount(items.length)}행</span>
          )}
          <CursorPager hasPrev={pager.hasPrev} nextCursor={pager.nextCursor} onFirst={pager.onFirst} onNext={pager.onNext}
            pageSize={pager.pageSize} onPageSize={pager.onPageSize} className="flex-1" />
        </div>
      )}
    </div>
    </OpsActionStateProvider>
  );
}

// ── 상세 ───────────────────────────────────────────────────────────────

export const OPS_EVENT_MIN_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] as const;
export type OpsEventMinLevel = (typeof OPS_EVENT_MIN_LEVELS)[number];

/** 작업 이벤트 로그 한 쪽(`GET {ops}/work-items/{kind}/{id}/events?min_level=`). 조회·cursor는 앱이 한다. */
export type WorkItemEventLog = {
  items: OpsRunEvent[];
  nextCursor: string | null | undefined;
  hasPrev: boolean;
  onFirst: () => void;
  onNext: (cursor: string) => void;
  /** 서버 최소 수준 필터. null은 전체. 바꾸면 앱이 첫 쪽부터 다시 읽는다. */
  minLevel?: OpsEventMinLevel | null;
  onMinLevelChange?: (level: OpsEventMinLevel | null) => void;
  pageSize?: number;
  onPageSize?: (size: number) => void;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
};

export type WorkItemDetailProps = OpsScreenStateProps & {
  data: OpsWorkItemDetail | null;
  meta?: OpsMeta | null;
  links?: WorkItemLinks;
  actions?: OpsActionHandlers;
  actionStore?: OpsActionStateStore;
  snapshotVersion?: OpsSnapshotVersion;
  /** 주지 않으면 `data.events`(첫 쪽)만 보인다. */
  events?: WorkItemEventLog | null;
  onClose?: () => void;
  headingLevel?: OpsHeadingLevel;
  kindLabels?: Readonly<Record<string, string>>;
  className?: string;
};

const EVENT_COLUMNS: ColumnDef<OpsRunEvent>[] = [
  { id: "at", header: "시각", cell: ({ row }) => <KstTime value={row.original.at} className="text-xs tabular-nums" /> },
  { id: "level", header: "수준", cell: ({ row }) => <OpsLevelBadge level={row.original.level} /> },
  { id: "step", header: "단계", cell: ({ row }) => row.original.step_key ? <code className="text-xs">{row.original.step_key}</code> : "—" },
  { id: "event", header: "이벤트", cell: ({ row }) => <code className="text-xs">{row.original.event}</code> },
  {
    id: "message", header: "message", meta: { wrap: true, className: "min-w-52" },
    cell: ({ row }) => row.original.message ? <span className="whitespace-pre-wrap break-words text-xs">{row.original.message}</span> : "—",
  },
];

function EventLog({ events }: { events: WorkItemEventLog }) {
  const id = React.useId();
  return (
    <div className="grid gap-3">
      {events.onMinLevelChange && (
        <span className="flex items-center gap-2" data-slot="work-item-event-level">
          <Label htmlFor={`${id}-level`}>최소 수준</Label>
          <NativeSelect id={`${id}-level`} size="sm" value={events.minLevel ?? ""}
            onChange={(event) => events.onMinLevelChange?.(event.target.value === "" ? null : event.target.value as OpsEventMinLevel)}>
            <NativeSelectOption value="">전체</NativeSelectOption>
            {OPS_EVENT_MIN_LEVELS.map((level) => <NativeSelectOption key={level} value={level}>{level}</NativeSelectOption>)}
          </NativeSelect>
        </span>
      )}
      <VirtualTable columns={EVENT_COLUMNS} data={events.items} getRowId={(item) => item.log_id} ariaLabel="작업 이벤트 표"
        containerRole="region" containerAriaLabel="작업 이벤트 표" tableSlot="work-item-event-table"
        isLoading={events.loading} isError={Boolean(events.error)} error={events.error ? { message: events.error } : null} onRetry={events.onRetry}
        emptyMessage="이벤트가 없습니다." />
      <CursorPager hasPrev={events.hasPrev} nextCursor={events.nextCursor} onFirst={events.onFirst} onNext={events.onNext}
        pageSize={events.pageSize} onPageSize={events.onPageSize} />
    </div>
  );
}

function Members({ members, links }: { members: readonly OpsWorkItemMember[]; links?: WorkItemLinks }) {
  const columns = React.useMemo<ColumnDef<OpsWorkItemMember>[]>(() => [
    {
      id: "label", header: "구성원", meta: { rowHeader: true, wrap: true },
      cell: ({ row }) => (
        <span className="grid gap-0.5">
          <span>{row.original.label}</span>
          <code className="text-xs text-muted-foreground">{row.original.key}</code>
        </span>
      ),
    },
    { id: "status", header: "상태", cell: ({ row }) => <OpsStatusBadge domain="work_item" value={row.original.status} /> },
    {
      id: "run", header: "Dagster 실행",
      cell: ({ row }) => row.original.run_id
        ? <OpsLink href={links?.run?.(row.original.run_id)} className="font-mono text-xs">{row.original.run_id.slice(0, 8)}</OpsLink>
        : "—",
    },
    {
      id: "error", header: "오류", meta: { wrap: true, className: "min-w-44" },
      cell: ({ row }) => {
        const err = row.original.error;
        if (!err) return "—";
        return (
          <span className="grid gap-0.5 text-xs">
            {err.code && <code>{err.code}</code>}
            {err.message && <span className="break-words text-muted-foreground">{err.message}</span>}
          </span>
        );
      },
    },
  ], [links]);
  return (
    <VirtualTable columns={columns} data={[...members]} getRowId={(m) => m.key} ariaLabel="구성원 표" tableSlot="work-item-member-table" wrapCells
      emptyMessage="구성원이 없습니다." />
  );
}

function Related({ related, links }: { related: readonly OpsWorkItemRelation[]; links?: WorkItemLinks }) {
  return (
    <ul data-slot="work-item-related" className="grid gap-1 text-sm">
      {related.map((rel) => (
        <li key={`${rel.relation}|${rel.kind}|${rel.id}`} data-relation={rel.relation} className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">{codeLabel(RELATION_LABELS, rel.relation, "연결")}</span>
          <OpsLink href={links?.related?.(rel) ?? undefined}>{rel.label || rel.id}</OpsLink>
          <code className="text-xs text-muted-foreground">{rel.kind}</code>
        </li>
      ))}
    </ul>
  );
}

/** 같은 문자열이 여러 번 와도 안정된 key(내용 + 몇 번째 출현). */
export function occurrenceKeys(values: readonly string[]): Array<readonly [string, string]> {
  const seen = new Map<string, number>();
  return values.map((value) => {
    const n = (seen.get(value) ?? 0) + 1;
    seen.set(value, n);
    return [`${value}#${n}`, value] as const;
  });
}

function WorkItemSummary({ item, links }: { item: OpsWorkItem; links?: WorkItemLinks }) {
  return (
    <OpsSection title="요약" slot="work-item-summary">
      <OpsFacts items={[
        ["식별자", <code key="id" className="text-xs">{item.item_id}</code>],
        ["진행", <Progress key="p" item={item} />],
        ["우선순위", item.priority != null ? formatCount(item.priority) : null],
        ["요청자", item.actor],
        ["생성", <KstTime key="c" value={item.created_at} />],
        ["시작", item.started_at ? <KstTime key="s" value={item.started_at} /> : null],
        ["종료", item.finished_at ? <KstTime key="f" value={item.finished_at} /> : null],
        ["범위", (item.dimensions ?? []).length ? <Dimensions key="d" item={item} /> : null],
        ["설명", item.summary],
        ["Dagster 실행", item.run
          ? <span key="r" className="inline-flex items-center gap-2"><OpsLink href={links?.run?.(item.run.run_id)} className="font-mono text-xs">{item.run.run_id}</OpsLink>{item.run.status && <OpsStatusBadge domain="run" value={item.run.status} />}</span>
          : null],
        ["상위", item.parent ? <OpsLink key="parent" href={links?.workItem?.(item.parent.kind, item.parent.item_id)}>{item.parent.label || item.parent.item_id}</OpsLink> : null],
      ]} />
      {item.error && (item.error.code || item.error.message) && (
        <div role="alert" data-slot="work-item-error" className="grid gap-0.5 rounded-lg border border-destructive/40 p-3 text-sm">
          {item.error.code && <code className="text-xs">{item.error.code}</code>}
          {item.error.message && <span className="break-words">{item.error.message}</span>}
        </div>
      )}
    </OpsSection>
  );
}

function ProblemBox({ slot, code, message }: { slot: string; code: React.ReactNode; message: string | null | undefined }) {
  return (
    <div role="alert" data-slot={slot} className="grid gap-0.5 rounded-lg border border-destructive/40 p-3 text-sm">
      {code}
      {message && <span className="break-words text-muted-foreground">{message}</span>}
    </div>
  );
}

function KeyList({ slot, title, keys, render }: { slot: string; title: string; keys: readonly string[]; render: (key: string) => React.ReactNode }) {
  if (!keys.length) return null;
  return (
    <div data-slot={slot} className="grid gap-1 text-sm">
      <span className="text-muted-foreground">{title}</span>
      <ul className="flex flex-wrap gap-x-3 gap-y-1">
        {occurrenceKeys(keys).map(([key, value]) => <li key={key}>{render(value)}</li>)}
      </ul>
    </div>
  );
}

function CancellationSection({ cancellation, links }: { cancellation: NonNullable<OpsWorkItem["cancellation"]>; links?: WorkItemLinks }) {
  const { error, warnings = [], failed_members: members = [], failed_runs: runs = [] } = cancellation;
  return (
    <OpsSection title="취소 상태" slot="work-item-cancellation-section">
      <OpsFacts items={[
        ["상태", codeLabel(CANCELLATION_LABELS, cancellation.state, "취소")],
        ["사유", cancellation.reason],
        ["미해결 구성원", formatCount(cancellation.unresolved ?? 0)],
        ["다시 시도", cancellation.retryable ? "가능" : "불가"],
      ]} />
      {error && (error.code || error.message) && (
        <ProblemBox slot="work-item-cancellation-error" code={error.code ? <span>{disabledReasonLabel(error.code)}</span> : null} message={error.message} />
      )}
      {warnings.length > 0 && (
        <ul aria-label="취소 경고" data-slot="work-item-cancellation-warnings" className="grid gap-0.5 text-xs text-kt-warning">
          {occurrenceKeys(warnings).map(([key, warning]) => <li key={key}>{warning}</li>)}
        </ul>
      )}
      <KeyList slot="work-item-cancellation-failed-members" title="취소하지 못한 구성원" keys={members}
        render={(key) => <code className="text-xs">{key}</code>} />
      <KeyList slot="work-item-cancellation-failed-runs" title="취소하지 못한 Dagster 실행" keys={runs}
        render={(runId) => <OpsLink href={links?.run?.(runId)} className="font-mono text-xs">{runId}</OpsLink>} />
    </OpsSection>
  );
}

function DetailHeader({ item, meta, onClose, headingLevel, kindLabels }: {
  item: OpsWorkItem; meta?: OpsMeta | null; onClose?: () => void; headingLevel: OpsHeadingLevel; kindLabels: Readonly<Record<string, string>>;
}) {
  const Title = opsHeadingTag(headingLevel);
  return (
    <header className="grid gap-2">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-xs text-muted-foreground">{kindLabel(kindLabels, item.kind)}</span>
        <Title className="text-xl font-semibold [overflow-wrap:anywhere]">{item.label || item.item_id}</Title>
        <OpsStatusBadge domain="work_item" value={item.status} />
        {onClose && <Button variant="outline" size="sm" className="ml-auto" onClick={onClose}>닫기</Button>}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
    </header>
  );
}

function firstPageLog(data: OpsWorkItemDetail, events: WorkItemEventLog | null | undefined): WorkItemEventLog | null {
  if (events) return events;
  if (!data.events?.length) return null;
  return { items: data.events, nextCursor: null, hasPrev: false, onFirst: () => {}, onNext: () => {} };
}

function DetailBody({ data, links, actions, events }: Pick<WorkItemDetailProps, "links" | "actions" | "events"> & { data: OpsWorkItemDetail }) {
  const { item } = data;
  const target: OpsActionTarget = { kind: item.kind, id: item.item_id };
  const log = firstPageLog(data, events);
  const members = data.members ?? [];
  const related = data.related ?? [];
  const hasActions = Boolean(actions) && (item.allowed_actions ?? []).length > 0;
  return (
    <>
      <WorkItemSummary item={item} links={links} />
      {item.cancellation && <CancellationSection cancellation={item.cancellation} links={links} />}
      {hasActions && (
        <OpsSection title="동작" slot="work-item-actions">
          <OpsActionBar actions={item.allowed_actions} target={target} handlers={actions} describe={describeAction} />
        </OpsSection>
      )}
      {members.length > 0 && (
        <OpsSection title="구성원" slot="work-item-members"><Members members={members} links={links} /></OpsSection>
      )}
      {related.length > 0 && (
        <OpsSection title="연결 항목" slot="work-item-related-section"><Related related={related} links={links} /></OpsSection>
      )}
      {data.payload && (
        <OpsSection title="요청 내용(JSON)" slot="work-item-payload"><JsonViewer value={data.payload} className="max-h-72" /></OpsSection>
      )}
      {log && (
        <OpsSection title="이벤트 로그" slot="work-item-events"><EventLog events={log} /></OpsSection>
      )}
    </>
  );
}

export function WorkItemDetail({
  data, meta, links, actions, actionStore, snapshotVersion, events, onClose, headingLevel = 2, kindLabels = NO_LABELS,
  loading, error, onRetry, className,
}: WorkItemDetailProps) {
  if (!data) {
    return <div data-slot="work-item-detail" className={className}><OpsScreenFallback slot="work-item-detail" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  const version = snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined);
  return (
    <OpsHeadingBaseContext.Provider value={headingLevel}>
    <OpsActionStateProvider store={actionStore} snapshotVersion={version}>
    <div data-slot="work-item-detail" data-status={data.item.status} className={cn("grid gap-4", className)}>
      <DetailHeader item={data.item} meta={meta} onClose={onClose} headingLevel={headingLevel} kindLabels={kindLabels} />
      <DetailBody data={data} links={links} actions={actions} events={events} />
    </div>
    </OpsActionStateProvider>
    </OpsHeadingBaseContext.Provider>
  );
}
