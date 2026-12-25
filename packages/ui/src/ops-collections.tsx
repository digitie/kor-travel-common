// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 수집 일정·부하·설명 화면(설계 docs/architecture/schedule-settings.md §11). 앱은 인증을 포함한 GET 하나와 동작 처리기를 준다.
"use client";

import { useState, type ReactNode } from "react";
import type {
  OpsCollection, OpsCollectionDetail, OpsCollectionList, OpsCollectionLive, OpsCollectionPreview, OpsCollectionTimeline, OpsEnvelope,
} from "./ops-contract.js";
import { AdminSectionCard } from "./admin-section-card.js";
import { Button } from "./button.js";
import { CollectionDetailView } from "./ops-collection-detail.js";
import { isCounting, isOverlapUnknown } from "./ops-collection-model.js";
import { CollectionEditor } from "./ops-collection-editor.js";
import { CollectionLoadView } from "./ops-collection-load.js";
import { CollectionInterval, CrowdedRuns, LatestRun, LockedReason, NextRun, PeakMemory, PENDING_REFRESH, SMALL_LIST, useVisibleInterval } from "./ops-collection-parts.js";
import { CollectionTimeline } from "./ops-collection-timeline.js";
import { useOpsQuery } from "./ops-query.js";
import { OpsLink, OpsScreenFallback, type OpsActionHandlers } from "./ops-screen-parts.js";
import { disabledReasonLabel } from "./ops-status.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { cn } from "./utils.js";

export { CollectionTimeline } from "./ops-collection-timeline.js";

export type OpsCollectionsView = { name: "list" } | { name: "load"; schedule?: string } | { name: "detail"; schedule: string };

export type OpsCollectionsScreenProps = {
  /** 운영 API 접두어와 인증을 붙인 GET. `createOpsReaders(...).read`와 같은 순서다. */
  read: <T>(signal: AbortSignal, path: string, params?: Record<string, string>) => Promise<OpsEnvelope<T>>;
  /** 없으면 보기만 한다. */
  actions?: Pick<OpsActionHandlers, "run" | "checkStatus">;
  view: OpsCollectionsView;
  links: { list: string; load: string; detail: (schedule: string) => string };
  /** 목록 위에 더할 안내. */
  notice?: ReactNode;
  /** 이 화면이 여는 창(주기 바꾸기)에 더할 class. */
  dialogClassName?: string;
};

type Edit = { item: OpsCollection; cron?: string };

function canEdit(item: OpsCollection): boolean {
  return item.allowed_actions.some((action) => action.action === "schedule.set_cron" && !action.disabled_reason);
}

function Tabs({ active, links }: { active: "list" | "load"; links: OpsCollectionsScreenProps["links"] }) {
  return (
    <nav aria-label="수집 화면" className="inline-flex w-fit items-center rounded-lg bg-muted p-[3px] text-sm">
      {([["list", "일정", links.list], ["load", "부하", links.load]] as const).map(([name, label, href]) => (
        <a key={name} href={href} aria-current={name === active ? "page" : undefined}
          className={cn("rounded-md px-2 py-1 font-medium text-kt-text-secondary max-md:min-h-11 max-md:content-center max-md:px-4 pointer-coarse:min-h-11 pointer-coarse:content-center pointer-coarse:px-4", name === active && "bg-card text-kt-text-primary shadow-sm")}>{label}</a>
      ))}
    </nav>
  );
}

function lockedText(item: OpsCollection): string | null {
  if (item.edit.locked_reason) return item.edit.locked_reason;
  const blocked = item.allowed_actions.find((action) => action.action === "schedule.set_cron")?.disabled_reason;
  return blocked ? disabledReasonLabel(blocked) : null;
}

function ChangeButton({ item, onEdit }: { item: OpsCollection; onEdit?: (edit: Edit) => void }) {
  if (!onEdit || lockedText(item) || !canEdit(item)) return null;
  return <Button variant="outline" size="sm" className="max-md:min-h-11 pointer-coarse:min-h-11" aria-label={`${item.label} 주기 바꾸기`} onClick={() => onEdit({ item })}>바꾸기</Button>;
}

/** 줄은 낱말 사이에서만 바꾸고, 낱말이 칸보다 길 때만 낱말 안에서 꺾는다. 칸마다 가장 긴 낱말이 들어갈 최소 폭을 함께 준다. */
const WRAPPING_CELL = "whitespace-normal break-keep wrap-break-word";

function CollectionTable({ items, now, links, onEdit }: {
  items: readonly OpsCollection[]; now: number; links: OpsCollectionsScreenProps["links"]; onEdit?: (edit: Edit) => void;
}) {
  const locked = (item: OpsCollection) => { const reason = lockedText(item); return reason && <LockedReason reason={reason} />; };
  return (
    <>
      {/* 표는 옆 메뉴를 펼친 1280px부터 다 들어간다. 그보다 좁으면 "바꾸기"가 밀려나 카드로 보인다. */}
      <div className="hidden xl:block">
        <Table aria-label="수집">
          <TableHeader><TableRow>{["수집", "간격과 시각", "다음 실행", "최근 실행", "최대 메모리", "겹침"].map((name) => <TableHead key={name}>{name}</TableHead>)}<TableHead><span className="sr-only">바꾸기</span></TableHead></TableRow></TableHeader>
          <TableBody>{items.map((item) => (
            <TableRow key={item.schedule} className="tabular-nums">
              <TableCell className={cn(WRAPPING_CELL, "min-w-36")}><OpsLink href={links.detail(item.schedule)} className="font-medium">{item.label}</OpsLink><span className="block text-xs text-kt-text-secondary">{item.kind_label}</span></TableCell>
              <TableCell className={cn(WRAPPING_CELL, "min-w-40")}><CollectionInterval item={item} /></TableCell>
              <TableCell className={cn(WRAPPING_CELL, "min-w-28")}><NextRun item={item} now={now} /></TableCell>
              <TableCell className="whitespace-normal"><LatestRun item={item} now={now} /></TableCell>
              <TableCell><PeakMemory item={item} /></TableCell>
              <TableCell className="whitespace-normal"><CrowdedRuns item={item} /></TableCell>
              <TableCell className={cn(WRAPPING_CELL, "text-right")}>{locked(item) ?? <ChangeButton item={item} onEdit={onEdit} />}</TableCell>
            </TableRow>
          ))}</TableBody>
        </Table>
      </div>
      <ul aria-label="수집" className="m-0 list-none divide-y divide-kt-border p-0 xl:hidden">{items.map((item) => (
        <li key={item.schedule} className="grid grid-cols-[minmax(0,1fr)] gap-2 py-3 text-sm first:pt-0">
          <div className="flex items-start justify-between gap-3">
            <span className="min-w-0 flex-1 break-keep wrap-anywhere"><OpsLink href={links.detail(item.schedule)} className="font-medium max-md:inline-flex max-md:min-h-11 max-md:min-w-[min(2.75rem,100%)] max-md:items-center pointer-coarse:min-w-[min(2.75rem,100%)]">{item.label}</OpsLink> <span className="text-xs text-kt-text-secondary">{item.kind_label}</span></span>
            <span className="shrink-0"><ChangeButton item={item} onEdit={onEdit} /></span>
          </div>
          {locked(item)}
          <CollectionInterval item={item} />
          <dl className={cn(SMALL_LIST, "tabular-nums lg:grid-cols-[repeat(2,minmax(0,min(5.5rem,17%))_minmax(0,1fr))]")}>
            <dt>다음 실행</dt><dd><NextRun item={item} now={now} /></dd>
            <dt>최근 실행</dt><dd><LatestRun item={item} now={now} /></dd>
            <dt>최대 메모리</dt><dd><PeakMemory item={item} inline /></dd>
            <dt>겹침</dt><dd><CrowdedRuns item={item} /></dd>
          </dl>
        </li>
      ))}</ul>
    </>
  );
}

function summary(items: readonly OpsCollection[]): string {
  const different = items.filter((item) => !item.matches_recommended).length;
  // 기록이 모자라 얼마나 자주인지 모르는 수집은 세지 않는다.
  const crowded = items.filter((item) => item.crowded_runs && !isOverlapUnknown(item.crowded_runs, item.often)).length;
  const scheduled = items.filter((item) => !item.targets && !item.loop);
  const varies = items.length - scheduled.length ? `정해진 시각이 없는 수집 ${items.length - scheduled.length}개` : "";
  if (varies && !scheduled.length) return varies;
  const rest = varies && `, ${varies}`;
  if (items.some((item) => item.overlap_pending)) return `추천과 다른 수집 ${different}개${rest}. 겹침은 계산하고 있습니다.`;
  if (scheduled.every((item) => item.crowded_runs === null)) return `추천과 다른 수집 ${different}개${rest}. 겹침은 지금 계산할 수 없습니다.`;
  return `추천과 다른 수집 ${different}개, 많이 겹치는 수집 ${crowded}개${rest}`;
}

const detailPath = (schedule: string) => `/collections/${encodeURIComponent(schedule)}`;

/** 바꾸기 창과 저장 뒤 알림. `refresh`는 저장이 확정된 뒤 화면을 다시 읽는다. */
function useEditor({ read, actions, dialogClassName }: Pick<OpsCollectionsScreenProps, "read" | "actions" | "dialogClassName">, refresh: () => void) {
  const [edit, setEdit] = useState<Edit | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  return {
    open: actions ? setEdit : undefined,
    editing: edit !== null,
    node: (
      <>
        <p role="status" className="rounded-kt-control border border-kt-border bg-kt-info-tint px-3 py-2 text-sm empty:hidden">{message}</p>
        {edit && actions && <CollectionEditor key={edit.item.schedule} item={edit.item} initialCron={edit.cron} actions={actions} dialogClassName={dialogClassName} onClose={() => setEdit(null)}
          loadPreview={async (schedule, cron, windowId, signal) => (await read<OpsCollectionPreview>(signal, `${detailPath(schedule)}/preview`, { cron, window: windowId })).data}
          onSaved={(text) => { setEdit(null); setMessage(text); refresh(); }} />}
      </>
    ),
  };
}

function useCollections(read: OpsCollectionsScreenProps["read"]) {
  return useOpsQuery("collections", async (signal) => ({ items: (await read<OpsCollectionList>(signal, "/collections")).data.items, at: Date.now() }), { keep: true });
}

/** 다시 읽지 못해 앞의 내용을 보이고 있다. */
function StaleNote({ stale }: { stale: boolean }) {
  return <p role="status" className="text-sm text-kt-text-secondary break-keep empty:hidden">{stale ? "새로 읽지 못해 앞에서 읽은 내용을 보입니다." : null}</p>;
}

type ViewProps = Omit<OpsCollectionsScreenProps, "view" | "notice">;

function ListView({ read, actions, links, dialogClassName }: ViewProps) {
  const list = useCollections(read);
  const timeline = useOpsQuery("collection-timeline", async (signal) => (await read<OpsCollectionTimeline>(signal, "/collections/timeline")).data, { keep: true });
  const editor = useEditor({ read, actions, dialogClassName }, () => { list.refresh(); timeline.refresh(); });
  // 겹침을 계산하는 동안에는 자주 읽어 곧 채운다.
  const pending = list.data?.items.some(isCounting);
  useVisibleInterval(list.refresh, pending ? PENDING_REFRESH : 60_000, !editor.editing);
  useVisibleInterval(timeline.refresh, 60_000, !editor.editing);
  return (
    <>
      {editor.node}
      <AdminSectionCard title="오늘 하루" description="같은 서버에서 도는 수집을 함께 보입니다. 막대 길이는 최근 20번의 걸린 시간입니다.">
        <StaleNote stale={timeline.stale} />
        {timeline.data ? <CollectionTimeline data={timeline.data} folded unscheduled={list.data?.items.filter((item) => item.targets).map((item) => item.label)} /> : <OpsScreenFallback slot="collection-timeline" loading={timeline.loading} error={timeline.failed ? "시간표를 읽지 못했습니다." : null} onRetry={timeline.retry} />}
      </AdminSectionCard>
      <AdminSectionCard title={list.data ? `수집 ${list.data.items.length}개` : "수집"} description={list.data ? summary(list.data.items) : undefined}>
        <StaleNote stale={list.stale} />
        {list.data ? <CollectionTable items={list.data.items} now={list.data.at} links={links} onEdit={editor.open} /> : <OpsScreenFallback slot="collections" loading={list.loading} error={list.failed ? "수집 목록을 읽지 못했습니다." : null} onRetry={list.retry} />}
      </AdminSectionCard>
    </>
  );
}

function LoadView({ read, schedule }: Pick<ViewProps, "read"> & { schedule?: string }) {
  const list = useCollections(read);
  if (!list.data) return <OpsScreenFallback slot="collections" loading={list.loading} error={list.failed ? "수집 목록을 읽지 못했습니다." : null} onRetry={list.retry} />;
  return <CollectionLoadView key={schedule} initial={schedule} collections={list.data.items.filter((item) => !item.loop)}
    loadLive={async (signal) => (await read<OpsCollectionLive>(signal, "/collections/live")).data}
    loadDetail={async (name, signal) => (await read<OpsCollectionDetail>(signal, detailPath(name))).data} />;
}

function DetailView({ read, actions, links, schedule, dialogClassName }: Pick<ViewProps, "read" | "actions" | "links" | "dialogClassName"> & { schedule: string }) {
  const detail = useOpsQuery(["collection", schedule], async (signal) => ({ data: (await read<OpsCollectionDetail>(signal, detailPath(schedule))).data, at: Date.now() }), { keep: true });
  const { open, editing, node } = useEditor({ read, actions, dialogClassName }, detail.refresh);
  const data = detail.data?.data;
  const pending = !!data && (isCounting(data.collection) || !!data.recommended_pending);
  // 저장한 뒤의 읽기가 실패하면 앞의 주기가 남으므로 읽을 때까지 다시 읽는다.
  useVisibleInterval(detail.refresh, pending ? PENDING_REFRESH : 60_000, !editing && (pending || detail.stale));
  const back = <OpsLink href={links.list} className="w-fit text-sm text-kt-brand max-md:min-h-11 max-md:content-center">수집 목록으로</OpsLink>;
  if (!detail.data || !data) return <>{back}<OpsScreenFallback slot="collection" loading={detail.loading} error={detail.failed ? "수집 설명을 읽지 못했습니다." : null} onRetry={detail.retry} /></>;
  return (
    <>
      <div className="grid gap-1">{back}<h2 className="text-kt-lg font-semibold break-keep wrap-anywhere">{data.collection.label}</h2></div>
      {node}
      <StaleNote stale={detail.stale} />
      <CollectionDetailView detail={data} now={detail.data.at} onEdit={open && canEdit(data.collection) ? (cron) => open({ item: data.collection, cron }) : undefined} />
    </>
  );
}

export function OpsCollectionsScreen({ read, actions, view, links, notice, dialogClassName }: OpsCollectionsScreenProps) {
  return (
    <div data-slot="ops-collections" className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5">
      {(view.name !== "detail" || notice) && <div className="flex flex-wrap items-center justify-between gap-3">{view.name !== "detail" && <Tabs active={view.name} links={links} />}{notice}</div>}
      {view.name === "list" && <ListView read={read} actions={actions} links={links} dialogClassName={dialogClassName} />}
      {view.name === "load" && <LoadView read={read} schedule={view.schedule} />}
      {view.name === "detail" && <DetailView key={view.schedule} read={read} actions={actions} links={links} schedule={view.schedule} dialogClassName={dialogClassName} />}
    </div>
  );
}
