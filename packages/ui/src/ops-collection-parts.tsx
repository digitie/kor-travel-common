// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 수집 목록·부하·설명 화면이 함께 쓰는 작은 부품.
"use client";

import { AlertTriangle, Lock } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import type { OpsCollection, OpsCollectionLoad, OpsCollectionRun, OpsCronView } from "./ops-contract.js";
import { Badge } from "./badge.js";
import { formatSize, formatSpan, formatWhen } from "./ops-collection-model.js";
import { OpsStatusBadge } from "./ops-badges.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { cn } from "./utils.js";

/** 화면이 보일 때만 되풀이한다. 가리거나 닫으면 요청도 멈춘다. */
export function useVisibleInterval(refresh: () => void, ms: number, enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    let timer: ReturnType<typeof setInterval> | undefined;
    const sync = (event?: Event) => {
      clearInterval(timer);
      timer = undefined;
      if (document.visibilityState !== "visible") return;
      if (event) refresh();
      timer = setInterval(refresh, ms);
    };
    sync();
    document.addEventListener("visibilitychange", sync);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", sync); };
  }, [refresh, ms, enabled]);
}

export const SMALL_LIST = "grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-2 gap-y-1 text-xs [&_dt]:text-kt-text-secondary";

export function CronText({ view, children }: { view: OpsCronView; children?: ReactNode }) {
  return (
    <span className="grid min-w-0 gap-0.5 break-keep wrap-anywhere">
      <span>{view.text}</span>
      {view.notes.map((note) => <span key={note} className="text-xs text-kt-text-secondary">{note}</span>)}
      {children}
    </span>
  );
}

export function CollectionInterval({ item }: { item: OpsCollection }) {
  return (
    <CronText view={item.current}>
      {item.matches_recommended ? <span className="text-xs text-kt-text-secondary">추천과 같음</span>
        : <span className="text-xs text-kt-info">추천: {item.recommended.notes.length ? `${item.recommended.text}, ${item.recommended.notes[0]}` : item.recommended.text}</span>}
      {!item.applied && <span className="text-xs text-kt-warning">저장한 주기를 아직 반영하지 못했습니다. 몇 분 안에 다시 시도합니다.</span>}
      {item.problem && <span className="text-xs text-kt-warning">{item.problem}</span>}
    </CronText>
  );
}

export function LockedReason({ reason }: { reason: string }) {
  return <span className="inline-flex items-center gap-1 text-xs text-kt-text-secondary"><Lock aria-hidden="true" className="size-3 shrink-0" />{reason}</span>;
}

/** 많이 겹치는 회차의 시각, 수, 상대와 최근 실제로 가장 많이 함께 돈 수. */
export function CrowdedRuns({ item: { crowded_runs: count, crowd, recent_together: real } }: { item: OpsCollection }) {
  const actual = real !== null && <span className="text-xs whitespace-nowrap text-kt-text-secondary">최근 3일 실제 최대 {real}개</span>;
  if (count === null) return <span className="grid gap-0.5 break-keep"><span className="text-kt-text-secondary">—</span>{actual}</span>;
  if (!count || !crowd) return <span className="grid gap-0.5 break-keep"><span className="text-kt-text-secondary">없음</span>{actual}</span>;
  const times = `${crowd.at.slice(0, 3).join(", ")}${crowd.at.length > 3 ? " 등" : ""}`;
  const more = crowd.others.length > 2 ? ` 외 ${crowd.others.length - 2}개` : "";
  return (
    <span className="grid justify-items-start gap-0.5 break-keep wrap-anywhere">
      <Badge variant="warning"><AlertTriangle aria-hidden="true" />하루 {count}번</Badge>
      <span className="text-xs">{times}, 최대 {crowd.together}개</span>
      <span className="text-xs text-kt-text-secondary">함께: {crowd.others.slice(0, 2).join(", ")}{more}</span>
      {actual}
    </span>
  );
}

export function LastRun({ run, now, unusual }: { run: OpsCollectionRun | null; now: number; unusual?: boolean }) {
  if (!run) return <span className="text-kt-text-secondary">기록 없음</span>;
  const span = run.seconds === null ? "" : `, ${formatSpan(run.seconds)}`;
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <OpsStatusBadge domain="run" value={run.status} />
      <span className="whitespace-nowrap">{formatWhen(run.started_at, now)}{span}</span>
      {unusual && <span className="text-kt-warning">평소보다 큼</span>}
    </span>
  );
}

export function NextRun({ item, now }: { item: OpsCollection; now: number }) {
  if (item.enabled === false) return <span className="text-kt-text-secondary">꺼 둠</span>;
  return <>{formatWhen(item.next_run_at, now)}{item.next_run_may_skip && <span className="text-xs text-kt-text-secondary"> ({item.cadence === "check" ? "때가 아니면" : item.kind === "internal" ? "이미 했으면" : "이미 받았으면"} 건너뜀)</span>}</>;
}

export function PeakMemory({ load, inline }: { load: OpsCollectionLoad | null; inline?: boolean }) {
  if (!load) return <span className="text-kt-text-secondary">기록 없음</span>;
  return (
    <>
      {formatSize(load.peak_rss_bytes)}
      {load.unusual.length > 0 && <span className={cn("text-xs text-kt-warning", !inline && "block")}>{inline && " · "}평소보다 큼</span>}
    </>
  );
}

/** 넓은 화면은 표, 좁은 화면은 행마다 카드. 첫 칸이 카드의 제목이다. */
export function CollectionRecords({ caption, head, rows }: {
  caption: string;
  head: readonly string[];
  rows: readonly { key: string; cells: readonly ReactNode[] }[];
}) {
  return (
    <>
      <div className="hidden lg:block">
        <Table aria-label={caption}>
          <TableHeader><TableRow>{head.map((name) => <TableHead key={name}>{name}</TableHead>)}</TableRow></TableHeader>
          <TableBody>{rows.map(({ key, cells }) => (
            <TableRow key={key}>{cells.map((cell, index) => <TableCell key={head[index]} className="whitespace-normal tabular-nums">{cell}</TableCell>)}</TableRow>
          ))}</TableBody>
        </Table>
      </div>
      <ul aria-label={caption} className="m-0 list-none divide-y divide-kt-border border-t border-kt-border p-0 lg:hidden">
        {rows.map(({ key, cells }) => (
          <li key={key} className="grid gap-1.5 py-3 text-sm">
            <span className="font-medium">{cells[0]}</span>
            <dl className={SMALL_LIST}>
              {cells.slice(1).map((cell, index) => <div key={head[index + 1]} className="contents"><dt>{head[index + 1]}</dt><dd className="min-w-0 wrap-anywhere">{cell}</dd></div>)}
            </dl>
          </li>
        ))}
      </ul>
    </>
  );
}
