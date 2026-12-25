// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 수집 목록·부하·설명 화면이 함께 쓰는 작은 부품.
"use client";

import { AlertTriangle, Lock } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import type { OpsCollection, OpsCollectionRun, OpsCronView, OpsLoopRun } from "./ops-contract.js";
import { Badge } from "./badge.js";
import { formatSize, formatSpan, formatWhen, isOverlapUnknown, targetsText } from "./ops-collection-model.js";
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

/** 겹침을 아직 계산하고 있을 때 다시 읽는 간격(ms). */
export const PENDING_REFRESH = 5000;

// 이름 칸은 글자를 크게 해도 35%를 넘지 않는다. 값이 들어갈 자리를 남긴다.
export const SMALL_LIST = "grid grid-cols-[minmax(0,min(5.5rem,35%))_minmax(0,1fr)] gap-x-2 gap-y-1 text-xs break-keep wrap-anywhere [&_dt]:text-kt-text-secondary [&_dd]:min-w-0";

export function CronText({ view, children }: { view: OpsCronView; children?: ReactNode }) {
  return (
    <span className="grid min-w-0 gap-0.5 break-keep wrap-anywhere">
      <span>{view.text}</span>
      {view.notes.map((note) => <span key={note} className="text-xs text-kt-text-secondary">{note}</span>)}
      {children}
    </span>
  );
}

/** 화면에서 바꾸지 않는 간격. 추천과 견주지 않는다. */
function FixedInterval({ main, notes, problem }: { main: string; notes?: string; problem: string | null }) {
  return (
    <span className="grid min-w-0 gap-0.5 break-keep wrap-anywhere">
      <span>{main}</span>
      {notes && <span className="text-xs text-kt-text-secondary">{notes}</span>}
      {problem && <span className="text-xs text-kt-warning">{problem}</span>}
    </span>
  );
}

export function CollectionInterval({ item }: { item: OpsCollection }) {
  if (item.loop) return <FixedInterval main={item.current.text} problem={item.problem} />;
  if (item.targets) {
    const [main, note] = targetsText(item.targets);
    const notes = [note, item.targets.count ? `대상 ${item.targets.count.toLocaleString("ko-KR")}개` : null].filter(Boolean).join(", ");
    return <FixedInterval main={main} notes={notes} problem={item.problem} />;
  }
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

/** 좁은 화면에서 글자를 크게 하면 배지의 글도 줄을 바꾼다. */
const WRAPPING_BADGE = "h-auto min-h-5 max-w-full shrink justify-start whitespace-normal";

/** 많이 겹치는 회차의 시각, 수, 상대와 최근 실제로 가장 많이 함께 돈 수. */
export function CrowdedRuns({ item: { crowded_runs: count, crowd, recent_together: real, often, targets, loop, overlap_pending: pending, recent_together_pending: realPending } }: { item: OpsCollection }) {
  const actual = (real !== null || realPending) && <span className="text-xs text-kt-text-secondary xl:whitespace-nowrap">최근 3일 실제 {real === null ? "계산 중" : `최대 ${real}개`}</span>;
  if (targets || loop) return <span className="grid gap-0.5 break-keep"><span className="text-kt-text-secondary">계산하지 않음</span>{actual}</span>;
  if (count === null) return <span className="grid gap-0.5 break-keep"><span className="text-kt-text-secondary">{pending ? "계산 중" : "—"}</span>{actual}</span>;
  if (!count || !crowd) return <span className="grid gap-0.5 break-keep"><span className="text-kt-text-secondary">없음</span>{actual}</span>;
  const times = `${crowd.at.slice(0, 3).join(", ")}${crowd.at.length > 3 ? " 등" : ""}`;
  const more = crowd.others.length > 2 ? ` 외 ${crowd.others.length - 2}개` : "";
  return (
    <span className="grid min-w-0 grid-cols-[minmax(0,1fr)] justify-items-start gap-0.5 break-keep wrap-anywhere">
      {isOverlapUnknown(count, often) ? <Badge variant="neutral" className={WRAPPING_BADGE}>기록이 모자람</Badge>
        : <Badge variant="warning" className={WRAPPING_BADGE}><AlertTriangle aria-hidden="true" />{often?.text ?? `하루 ${count}번`}</Badge>}
      <span className="text-xs">{times}, 최대 {crowd.together}개</span>
      <span className="text-xs text-kt-text-secondary">함께: {crowd.others.slice(0, 2).join(", ")}{more}</span>
      {actual}
    </span>
  );
}

/** `reading`이면 서버가 최근 실행을 아직 읽고 있다. 비어 있어도 기록이 없는 것이 아니다. */
export function LastRun({ run, now, unusual, reading }: { run: OpsCollectionRun | null; now: number; unusual?: boolean; reading?: boolean }) {
  if (!run) return <span className="text-kt-text-secondary">{reading ? "읽는 중" : "기록 없음"}</span>;
  const span = run.seconds === null ? "" : `, ${formatSpan(run.seconds)}`;
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <OpsStatusBadge domain="run" value={run.status} />
      <span className="xl:whitespace-nowrap">{formatWhen(run.started_at, now)}{span}</span>
      {unusual && <span className="text-kt-warning">평소보다 큼</span>}
    </span>
  );
}

const LOOP_RESULTS = { success: "SUCCEEDED", failure: "FAILED", skipped: "SKIPPED", running: "RUNNING" } as const;

export function LoopResult({ result, interrupted }: Pick<OpsLoopRun, "result"> & { interrupted?: boolean }) {
  return <OpsStatusBadge domain="step" value={interrupted ? "INTERRUPTED" : LOOP_RESULTS[result]} className={WRAPPING_BADGE} />;
}

/** 수집의 최근 실행. 앱의 프로세스 안에서 도는 수집은 실패하거나 건너뛴 까닭도 함께 적는다. */
export function LatestRun({ item: { loop, last_run: run, problem, overlap_pending: reading }, now }: { item: OpsCollection; now: number }) {
  if (!loop) return <LastRun run={run} now={now} reading={reading} />;
  if (!loop.last) return <span className="text-kt-text-secondary">{problem ? "읽지 못함" : reading ? "읽는 중" : "기록 없음"}</span>;
  const { result, started_at: at, seconds, note } = loop.last;
  return (
    <span className="grid justify-items-start gap-0.5 break-keep wrap-anywhere">
      <span className="inline-flex flex-wrap items-center gap-1.5"><LoopResult result={result} />{formatWhen(at, now)}{seconds !== null && `, ${formatSpan(seconds)}`}</span>
      {note && <span className="text-xs text-kt-text-secondary">{note}</span>}
    </span>
  );
}

/** 대상 가운데 가장 빠른 다음 확인. `note`는 옆이나 아래에 작게 붙인다. */
export function nextCheck({ enabled, targets }: OpsCollection, now: number): readonly [when: string, note: string | null] {
  if (enabled === false) return ["꺼 둠", null];
  if (targets?.due) return ["곧 확인", `기다리는 대상 ${targets.due.toLocaleString("ko-KR")}개`];
  if (!targets?.count) return [targets?.interval_seconds && targets.count === null ? "정해진 시각 없음" : "—", null];
  return targets.next_check_at ? [formatWhen(targets.next_check_at, now), "가장 빠른 대상"] : ["확인 시각 모름", null];
}

/** 다음 실행을 모르는 까닭. 옛 서버는 이 칸을 주지 않는다. */
const NEXT_MISSING = { not_registered: "등록되지 않음", unread: "읽지 못함" } as const;

/** 다음 실행의 시각이 없을 때. 까닭을 모르면 줄표다. */
function NoNextRun({ item: { loop, enabled, next_run_missing: missing, overlap_pending: reading } }: { item: OpsCollection }) {
  if (missing && !loop) return <span className={cn("break-keep whitespace-normal", missing === "not_registered" ? "text-kt-warning" : "text-kt-text-secondary")}>{NEXT_MISSING[missing]}</span>;
  if (loop && enabled) return <span className="text-kt-text-secondary">시각 모름</span>;
  if (reading) return <span className="text-kt-text-secondary">읽는 중</span>;
  return loop ? <span className="text-kt-text-secondary">읽지 못함</span> : "—";
}

export function NextRun({ item, now }: { item: OpsCollection; now: number }) {
  if (item.enabled === false) return <span className="text-kt-text-secondary">꺼 둠</span>;
  if (item.targets) {
    const [when, note] = nextCheck(item, now);
    return <>{when}{note && <span className="text-xs text-kt-text-secondary"> ({note})</span>}</>;
  }
  if (!item.next_run_at) return <NoNextRun item={item} />;
  return <>{formatWhen(item.next_run_at, now)}{item.next_run_may_skip && <span className="text-xs text-kt-text-secondary"> ({item.cadence === "check" ? "때가 아니면" : item.kind === "internal" ? "이미 했으면" : "이미 받았으면"} 건너뜀)</span>}</>;
}

const UNMEASURED = { too_short: "너무 짧아 재지 않음", missed: "재지 못함" } as const;

/** 값은 끝까지 잰 마지막 실행의 것이다. 그 뒤의 실행에 기록이 없으면 까닭을 함께 적는다. */
export function PeakMemory({ item: { last_load: load, last_run_unmeasured: why, loop, overlap_pending: reading }, inline }: { item: Pick<OpsCollection, "last_load" | "last_run_unmeasured" | "loop" | "overlap_pending">; inline?: boolean }) {
  if (loop) return <span className="text-kt-text-secondary">재지 않음</span>;
  const tone = why === "missed" ? "text-kt-warning" : "text-kt-text-secondary";
  if (!load) return <span className={cn("break-keep whitespace-normal", tone)}>{why ? UNMEASURED[why] : reading ? "읽는 중" : "기록 없음"}</span>;
  return (
    <>
      {formatSize(load.peak_rss_bytes)}
      {load.unusual.length > 0 && <span className={cn("text-xs text-kt-warning", !inline && "block")}>{inline && " · "}평소보다 큼</span>}
      {why && <span className={cn("text-xs break-keep whitespace-normal", tone, !inline && "block min-w-24")}>{inline && " · "}최근 실행은 {UNMEASURED[why]}</span>}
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
