// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 하루 시간표(00~24시). 막대는 실행, 옅은 띠는 많이 겹치는 때다. 그날 돌지 않는 줄은 막대·격자·"지금" 선 없이
// 다음 날짜만 적는다 — 어느 시각에도 선이 글자를 지나지 않는다.
"use client";

import { useId, useState, type CSSProperties, type ReactNode } from "react";
import type { OpsCollectionTimeline, OpsTimelineLoop, OpsTimelineRow } from "./ops-contract.js";
import { Button } from "./button.js";
import { TIMELINE_BINS, crowdedBands, formatDay, formatEvery, timelineBins } from "./ops-collection-model.js";
import { formatKst } from "./ops-time-format.js";
import { cn } from "./utils.js";

const GRID = "grid grid-cols-1 sm:grid-cols-[11rem_minmax(0,1fr)] sm:items-center sm:gap-x-3";
const TONES = {
  own: ["bg-kt-info/30", "bg-kt-info", "border-kt-info"],
  other: ["bg-kt-icon/25", "bg-kt-icon", "border-kt-icon"],
  before: ["bg-kt-text-disabled/40", "bg-kt-text-disabled", "border-kt-text-disabled"],
} as const;
type Tone = keyof typeof TONES;
type Row = { row: OpsTimelineRow; label?: string; tone?: Tone };

const pct = (part: number) => `${part * 100}%`;
const bin = (index: number) => pct(index / TIMELINE_BINS);
const CADENCE_BADGES = { retry: "재시도 기간", resume: "나눠 받기", check: null } as const;

function Tag({ children }: { children: ReactNode }) {
  return <span className="shrink-0 rounded-full border border-kt-control-line px-1.5 text-kt-2xs text-kt-text-secondary">{children}</span>;
}

function runsText(row: OpsTimelineRow): string {
  const times = row.runs.slice(0, 4).map((run) => formatKst(run.start)?.slice(11, 16)).join(", ");
  return `${row.runs.length}번 실행, ${times}${row.runs.length > 4 ? " 등" : ""}`;
}

function TimelineRow({ row, label, tone = row.own ? "own" : "other", scale, marks, sameDay, divided }: Row & {
  scale: { origin: number; span: number };
  marks: ReactNode;
  sameDay: boolean;
  divided: boolean;
}) {
  const [long, typical, line] = TONES[tone];
  const badge = row.cadence ? CADENCE_BADGES[row.cadence] : null;
  const style = (start: string, seconds: number): CSSProperties => {
    const left = (Date.parse(start) - scale.origin) / scale.span;
    return { left: pct(left), width: pct(Math.min((seconds * 1000) / scale.span, 1 - left)) };
  };
  return (
    <li data-slot="collection-timeline-row" data-own={row.own}
      className={cn(GRID, divided && "mt-2 border-t border-kt-border pt-2")}>
      <span className="flex min-w-0 items-center gap-1.5 pt-1 text-xs sm:pt-0">
        <span className="truncate" title={label ?? row.label}>{label ?? row.label}</span>
        {!row.own && <span className="max-w-24 shrink-0 truncate text-kt-text-secondary">{row.app}</span>}
        {row.seasonal && <Tag>계절별</Tag>}
        {badge && <Tag>{badge}</Tag>}
      </span>
      {row.runs.length === 0 ? (
        <span className="min-w-0 py-0.5 text-xs text-kt-text-secondary sm:leading-5">
          {sameDay ? "오늘은" : "이날은"} 실행하지 않음{row.next_run_at && ` (다음 ${formatDay(row.next_run_at)})`}
        </span>
      ) : (
        <div className="relative h-4 sm:h-6">
          <span className="sr-only">{runsText(row)}</span>
          <div aria-hidden="true">
            {marks}
            {row.runs.map((run) => run.may_skip ? (
              <span key={run.start} data-slot="collection-timeline-may-skip" className={cn("absolute top-1 h-2 min-w-[5px] rounded-xs border border-dashed sm:h-4", line)}
                style={style(run.start, row.long_seconds)} />
            ) : (
              <span key={run.start}>
                <span className={cn("absolute top-1 h-2 rounded-xs sm:h-4", long)} style={style(run.start, row.long_seconds)} />
                <span className={cn("absolute top-1 h-2 min-w-[3px] rounded-xs sm:h-4", typical)} style={style(run.start, row.typical_seconds)} />
              </span>
            ))}
          </div>
        </div>
      )}
    </li>
  );
}

/** 앱 안에서 도는 수집. 회차가 너무 많아 하루를 잇는 한 줄로 보인다. 겹침에는 세지 않는다. */
function LoopRow({ label, interval_seconds: seconds, enabled }: OpsTimelineLoop) {
  const text = `${formatEvery(seconds)}마다`;
  return (
    <li data-slot="collection-timeline-loop" className={GRID}>
      <span className="truncate pt-1 text-xs sm:pt-0" title={label}>{label}</span>
      {enabled === false ? <span className="min-w-0 py-0.5 text-xs text-kt-text-secondary sm:leading-5">꺼 둠 ({text})</span>
        : <span className="my-0.5 min-w-0 rounded-xs border border-kt-info bg-kt-info-tint px-1.5 text-xs text-kt-text-primary">{text}{enabled === null && " (켜져 있는지 읽지 못함)"}</span>}
    </li>
  );
}

function CountChart({ data, bins, marks }: { data: OpsCollectionTimeline; bins: readonly number[]; marks: ReactNode }) {
  const max = Math.max(...bins);
  return (
    <div className={GRID}>
      <span className="text-xs text-kt-text-secondary">
        함께 도는 수집 수, 최대 {max}개
        {data.recent_max !== null && <span className="sm:block"><span className="sm:hidden">. </span>최근 3일 실제 최대 {data.recent_max}개</span>}
      </span>
      <div aria-hidden="true" className="relative mt-1 h-14 sm:mt-0">
        {marks}
        {bins.map((count, index) => count > 0 && (
          // 칸은 시각 순서로 고정돼 있어 순서가 곧 이름이다.
          <span key={index} className={cn("absolute bottom-0", data.crowd_limit !== null && count >= data.crowd_limit ? "bg-kt-warning" : "bg-kt-control-line/45")}
            style={{ left: pct((index + 0.07) / TIMELINE_BINS), width: pct(0.86 / TIMELINE_BINS), height: pct((count / Math.max(1, max)) * 0.82) }} />
        ))}
      </div>
    </div>
  );
}

function Legend({ data, rows, showNow }: { data: OpsCollectionTimeline; rows: readonly Row[]; showNow: boolean }) {
  return (
    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-kt-text-secondary [&>span]:inline-flex [&>span]:items-center [&>span]:gap-1.5">
      <span><i className="h-2.5 w-4 rounded-xs bg-kt-info" />이 앱</span>
      {rows.some(({ row }) => !row.own) && <span><i className="h-2.5 w-4 rounded-xs bg-kt-icon" />같은 서버의 다른 앱</span>}
      <span><i className="h-2.5 w-4 rounded-xs bg-kt-info/30" />오래 걸릴 때</span>
      {rows.some(({ row }) => row.runs.some((run) => run.may_skip)) && <span><i className="h-2.5 w-4 rounded-xs border border-dashed border-kt-info" />조건이 맞을 때만 돎</span>}
      {data.crowd_limit !== null && <span><i className="h-2.5 w-4 rounded-xs border border-kt-warning bg-kt-warning-tint" />{data.crowd_limit}개 이상 1분 넘게 겹침</span>}
      {showNow && <span><i className="h-3 w-0.5 bg-kt-destructive" />지금 {formatKst(data.now)?.slice(11, 16)}</span>}
    </div>
  );
}

/** 수집 화면의 하루 시간표. `before`는 주기를 바꾸기 전 모습이고 맨 위에 그린다. */
export function CollectionTimeline({ data, before, legend = true, sameDay = true, folded = false, unscheduled = [] }: {
  data: OpsCollectionTimeline;
  before?: OpsTimelineRow | null;
  legend?: boolean;
  /** 오늘이면 "지금" 선을 긋는다. */
  sameDay?: boolean;
  /** 좁은 화면에서 수집별 줄을 접어 둔다. 아래에 있는 목록이 먼저 보이게 한다. */
  folded?: boolean;
  /** 감지기로 돌아 정해진 시각이 없는 수집의 이름. */
  unscheduled?: readonly string[];
}) {
  const id = useId();
  const [open, setOpen] = useState(!folded);
  const origin = Date.parse(data.start);
  const span = Date.parse(data.end) - origin;
  const now = (Date.parse(data.now) - origin) / span;
  const showNow = sameDay && now >= 0 && now < 1;
  const bins = timelineBins(data);
  const bands = crowdedBands(bins, data.crowd_limit);
  const marks: ReactNode = <>
    {bands.map(([start, length]) => <span key={start} className="absolute inset-y-0 bg-kt-warning-tint" style={{ left: bin(start), width: bin(length) }} />)}
    {[3, 6, 9, 12, 15, 18, 21].map((hour) => <span key={hour} className="absolute inset-y-0 w-px bg-kt-border" style={{ left: pct(hour / 24) }} />)}
    {showNow && <span data-slot="collection-timeline-now" className="absolute inset-y-0 z-10 w-0.5 bg-kt-destructive" style={{ left: `min(${pct(now)}, 100% - 0.125rem)` }} />}
  </>;
  const rows: Row[] = [
    ...(before ? [{ row: before, label: "바꾸기 전", tone: "before" as const }] : []),
    ...data.rows.map((row, index) => (before && index === 0 ? { row, label: "바꾼 뒤" } : { row })),
  ];
  const loops = data.loops ?? [];
  const firstOther = rows.findIndex(({ row }) => !row.own);
  const own = firstOther < 0 ? rows : rows.slice(0, firstOther);
  const line = (one: Row, divided = false) => (
    <TimelineRow key={`${one.label ?? ""}|${one.row.app}|${one.row.schedule}`} {...one} scale={{ origin, span }} marks={marks} sameDay={sameDay} divided={divided} />
  );
  return (
    <div data-slot="collection-timeline" className="min-w-0">
      <CountChart data={data} bins={bins} marks={marks} />
      {folded && (
        <Button variant="outline" size="sm" className="mt-2 h-auto min-h-7 w-full py-0.5 whitespace-normal md:hidden" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
          {open ? "수집별 시간표 접기" : `수집별 시간표 보기 (${rows.length + loops.length}개)`}
        </Button>
      )}
      <ul id={id} className={cn("m-0 list-none p-0", !open && "max-md:hidden")}>
        {own.map((one) => line(one))}
        {loops.map((loop) => <LoopRow key={loop.schedule} {...loop} />)}
        {rows.slice(own.length).map((one, index) => line(one, index === 0 && own.length + loops.length > 0))}
      </ul>
      {/* 좁은 화면에서 글자를 크게 하면 18시와 24시가 겹쳐 18시를 뺀다. */}
      <div aria-hidden="true" className={GRID}>
        <span />
        <div className="@container relative h-5 text-kt-2xs text-kt-text-secondary tabular-nums">
          {[0, 6, 12, 18].map((hour) => <span key={hour} className={cn("absolute top-1", hour === 18 && "@max-[14rem]:hidden")} style={{ left: pct(hour / 24) }}>{hour}시</span>)}
          <span className="absolute top-1 right-0">24시</span>
        </div>
      </div>
      {legend && <Legend data={data} rows={rows} showNow={showNow} />}
      {data.crowd_limit === null && <p className="mt-2 text-xs text-kt-text-secondary">동시 실행 기준을 읽지 못했습니다. 읽을 때까지 겹침 경고를 보이지 않습니다.</p>}
      {unscheduled.length > 0 && <p className="mt-2 text-xs break-keep wrap-anywhere text-kt-text-secondary">정해진 시각이 없어 시간표와 겹침 계산에 넣지 않은 수집: {unscheduled.join(", ")}</p>}
      {data.missing.length > 0 && <p className="mt-2 text-xs text-kt-text-secondary">시간대가 다르거나 주기를 읽지 못해 넣지 못한 일정: {data.missing.join(", ")}</p>}
    </div>
  );
}
