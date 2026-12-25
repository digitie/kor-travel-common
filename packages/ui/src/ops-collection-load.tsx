// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 부하: 지금 서버와 도는 수집(5초), 고른 수집의 실행 기록과 평소 범위.
"use client";

import { AlertTriangle } from "lucide-react";
import { useState } from "react";
import type { OpsCollectionDetail, OpsCollectionLive, OpsCollectionLoad, OpsLiveRun } from "./ops-contract.js";
import { AdminSectionCard } from "./admin-section-card.js";
import { Alert, AlertDescription, AlertTitle } from "./alert.js";
import { EChartsLineChart, type ChartConfig } from "./echarts-line-chart.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { formatSize, formatSpan, formatWhen } from "./ops-collection-model.js";
import { CollectionRecords, SMALL_LIST, useVisibleInterval } from "./ops-collection-parts.js";
import { useOpsQuery } from "./ops-query.js";
import { OpsScreenFallback } from "./ops-screen-parts.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { cn } from "./utils.js";

function Meter({ label, value, sub, ratio, warn }: { label: string; value: string; sub: string; ratio: number | null; warn?: boolean }) {
  return (
    <div className="grid content-start gap-1.5">
      <span className="text-xs text-kt-text-secondary">{label}</span>
      <span className="text-kt-xl font-semibold tabular-nums">{value}</span>
      <span aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-kt-surface-muted">
        {ratio !== null && <span className={cn("block h-full rounded-full", warn ? "bg-kt-warning" : "bg-kt-info")} style={{ width: `${Math.min(1, Math.max(0, ratio)) * 100}%` }} />}
      </span>
      <span className={cn("text-xs", warn ? "text-kt-warning" : "text-kt-text-secondary")}>{sub}</span>
    </div>
  );
}

const percent = (value: number | null | undefined) => (value === null || value === undefined ? "—" : `${Math.round(value)}%`);

function CpuMeter({ cpu, cores }: { cpu: number | null; cores: number | null }) {
  return <Meter label="CPU" value={percent(cpu)} ratio={cpu === null ? null : cpu / 100} warn={cpu !== null && cpu >= 90}
    sub={cpu !== null && cores ? `${cores}코어 중 ${((cpu / 100) * cores).toFixed(1)}코어` : "최근 2분 평균"} />;
}

function MemoryMeter({ used, total }: { used: number | null; total: number | null }) {
  if (used === null || !total) return <Meter label="메모리" value={formatSize(used)} ratio={null} sub="읽지 못함" />;
  return <Meter label="메모리" value={formatSize(used)} ratio={used / total} warn={used / total >= 0.8} sub={`${formatSize(total)} 중, 여유 ${formatSize(total - used)}`} />;
}

function DatabaseMeter({ db }: { db: OpsCollectionLive["db"] }) {
  if (!db) return <Meter label="이 앱의 DB" value="—" ratio={null} sub="읽지 못함" />;
  return <Meter label="이 앱의 DB" value={`쿼리 ${db.active}개`} ratio={db.active / 20} warn={db.waiting > 0} sub={db.waiting ? `잠금 대기 ${db.waiting}개` : "잠금 대기 없음"} />;
}

function ServerNow({ live: { server, db } }: { live: OpsCollectionLive }) {
  const wait = server?.io_wait_pct ?? null;
  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-4 lg:grid-cols-4">
      <CpuMeter cpu={server?.cpu_pct ?? null} cores={server?.cpu_count ?? null} />
      <MemoryMeter used={server?.mem_used_bytes ?? null} total={server?.mem_total_bytes ?? null} />
      <Meter label="디스크 대기" value={percent(wait)} ratio={wait === null ? null : wait / 100} sub="최근 2분 평균" />
      <DatabaseMeter db={db} />
    </div>
  );
}

function runningNow(run: OpsLiveRun, now: number) {
  const elapsed = run.started_at ? Math.max(0, (now - Date.parse(run.started_at)) / 1000) : null;
  const load = run.load;
  const db = load && (load.db_waiting ? `연결 ${load.db_sessions}, 잠금 대기` : load.db_active ? `연결 ${load.db_sessions}, 쓰는 중` : load.db_sessions ? `연결 ${load.db_sessions}, 쉬는 중` : "연결 없음");
  return {
    elapsed: elapsed === null ? "—" : `${formatSpan(elapsed)}째`,
    usual: run.typical_seconds === null ? "평소 기록 없음" : `평소 ${formatSpan(run.typical_seconds)}`,
    late: elapsed !== null && run.long_seconds !== null && elapsed > run.long_seconds,
    values: load && [`${load.cpu_cores.toFixed(1)}코어`, formatSize(load.rss_bytes), `${formatSize(load.read_per_second)} / ${formatSize(load.write_per_second)} (초당)`, db],
    // 다른 앱의 값은 그 앱의 화면에서 본다.
    missing: run.own ? "아직 재지 못함" : `${run.app} 앱의 관리 화면에서 볼 수 있습니다`,
    start: run.started_at ? formatWhen(run.started_at, now) : "—",
  };
}

const LIVE_HEAD = ["CPU", "메모리", "디스크 읽기 / 쓰기", "DB"];

function RunningNow({ runs, now }: { runs: readonly OpsLiveRun[]; now: number }) {
  if (!runs.length) return <p className="text-sm text-kt-text-secondary">지금 도는 수집이 없습니다.</p>;
  const rows = runs.map((run) => ({ run, view: runningNow(run, now) }));
  return (
    <>
      <div className="hidden lg:block">
        <Table aria-label="지금 도는 수집">
          <TableHeader><TableRow>{["수집", "시작", "걸린 시간", ...LIVE_HEAD].map((name) => <TableHead key={name}>{name}</TableHead>)}</TableRow></TableHeader>
          <TableBody>{rows.map(({ run, view }) => (
            <TableRow key={run.run_id} className="tabular-nums">
              <TableCell className="whitespace-normal"><span className="font-medium">{run.label}</span><span className="block text-xs text-kt-text-secondary">{run.app}</span></TableCell>
              <TableCell>{view.start}</TableCell>
              <TableCell>{view.elapsed}<span className={cn("block text-xs", view.late ? "text-kt-warning" : "text-kt-text-secondary")}>{view.usual}</span></TableCell>
              {view.values ? view.values.map((value, index) => <TableCell key={LIVE_HEAD[index]}>{value}</TableCell>)
                : <TableCell colSpan={4} className="whitespace-normal text-kt-text-secondary">{view.missing}</TableCell>}
            </TableRow>
          ))}</TableBody>
        </Table>
      </div>
      <ul aria-label="지금 도는 수집" className="m-0 list-none divide-y divide-kt-border p-0 lg:hidden">{rows.map(({ run, view }) => (
        <li key={run.run_id} className="grid gap-1.5 py-3 text-sm first:pt-0">
          <div className="flex justify-between gap-2"><span className="min-w-0 font-medium">{run.label} <span className="text-xs font-normal text-kt-text-secondary">{run.app}</span></span><span className="shrink-0">{view.elapsed}</span></div>
          <div className={cn("text-xs", view.late ? "text-kt-warning" : "text-kt-text-secondary")}>{view.start} 시작, {view.usual}</div>
          {view.values ? <dl className={SMALL_LIST}>{view.values.map((value, index) => <div key={LIVE_HEAD[index]} className="contents"><dt>{index === 2 ? "읽기 / 쓰기" : LIVE_HEAD[index]}</dt><dd>{value}</dd></div>)}</dl>
            : <p className="text-xs text-kt-text-secondary">{view.missing}</p>}
        </li>
      ))}</ul>
    </>
  );
}

// "12월 24일 08:05"는 좁은 화면에서 잘린다. 시각을 둘째 줄에 적는다.
const twoLines = (when: string) => when.replace(/ (?=\S+$)/, "\n");
const line = (label: string, color: string): ChartConfig[string] => ({ label, colors: { light: [color], dark: [color] } });
const TREND: ChartConfig = { value: line("이 실행", "var(--kt-info)"), high: line("평소 범위의 위쪽", "var(--kt-warning)") };

function Trend({ title, unit, loads, field, scale, high, now }: {
  title: string; unit: string; loads: readonly OpsCollectionLoad[]; field: "seconds" | "peak_rss_bytes"; scale: number; high: number | undefined; now: number;
}) {
  const data = loads.slice(0, 15).reverse().map((load) => ({
    at: formatWhen(load.started_at, now), value: Math.round((load[field] / scale) * 10) / 10,
    ...(high === undefined ? {} : { high: Math.round((high / scale) * 10) / 10 }),
  }));
  return (
    <figure className="m-0 grid min-w-0 grid-cols-[minmax(0,1fr)] gap-1">
      <figcaption className="text-sm font-medium">{title} <span className="text-xs font-normal text-kt-text-secondary">{unit}</span></figcaption>
      <EChartsLineChart data={data} config={TREND} xDataKey="at" animation={false} renderer="svg" className="h-44 w-full">
        <EChartsLineChart.Grid /><EChartsLineChart.XAxis dataKey="at" tickFormatter={twoLines} /><EChartsLineChart.YAxis /><EChartsLineChart.Tooltip />
        {high !== undefined && <EChartsLineChart.Line dataKey="high" strokeVariant="dashed" strokeWidth={1.5} />}
        {/* 기록이 하나면 선이 없어 점으로 보인다. */}
        <EChartsLineChart.Line dataKey="value" strokeWidth={2}>{data.length === 1 && <EChartsLineChart.Dot />}</EChartsLineChart.Line>
      </EChartsLineChart>
    </figure>
  );
}

const FIELD_NAMES: Readonly<Record<string, string>> = {
  seconds: "걸린 시간", cpu_seconds: "CPU 시간", peak_rss_bytes: "최대 메모리", read_bytes: "디스크 읽기", write_bytes: "디스크 쓰기",
  db_active_seconds: "DB 작업", db_wal_bytes: "DB 변경량",
};

function LoadHistory({ detail, now }: { detail: OpsCollectionDetail; now: number }) {
  const { loads, usual, collection: { last_run: run, last_run_unmeasured: why } } = detail;
  const latest = loads[0];
  const gap = why && <p className={cn("text-sm break-keep", why === "missed" ? "text-kt-warning" : "text-kt-text-secondary")}>
    {run?.started_at && `${formatWhen(run.started_at, now)} `}실행은 {why === "missed" ? "끝났지만 부하 기록이 없습니다. 측정이 멈췄는지 확인해 주세요." : "너무 짧아 재지 않았습니다."}
  </p>;
  if (!latest) return gap || <p className="text-sm break-keep text-kt-text-secondary">아직 잰 실행이 없습니다. 다음 실행부터 기록합니다. 몇 초 만에 끝난 실행은 재지 않습니다.</p>;
  const high = (field: string) => usual.find((item) => item.field === field)?.high;
  const cell = (load: OpsCollectionLoad, field: string, text: string) => load.unusual.includes(field) ? <span className="font-medium text-kt-warning">{text}</span> : text;
  return (
    <>
      {gap}
      {latest.unusual.length > 0 && (
        <Alert className="border-kt-warning bg-kt-warning-tint"><AlertTriangle aria-hidden="true" className="text-kt-warning" />
          <AlertTitle>{formatWhen(latest.started_at, now)} 실행이 평소보다 컸습니다</AlertTitle>
          <AlertDescription className="text-kt-text-primary">
            평소보다 큰 것: {latest.unusual.map((name) => FIELD_NAMES[name] ?? name).join(", ")}. {formatSpan(latest.seconds)} 걸렸고 메모리를 {formatSize(latest.peak_rss_bytes)}까지 썼습니다.
            {!!latest.together && latest.together > 1 && ` 같은 때 수집 ${latest.together}개가 함께 돌았습니다.`}
          </AlertDescription></Alert>
      )}
      <div className="grid gap-6 lg:grid-cols-2">
        <Trend title="걸린 시간" unit="분" loads={loads} field="seconds" scale={60} high={high("seconds")} now={now} />
        <Trend title="최대 메모리" unit="MB" loads={loads} field="peak_rss_bytes" scale={1e6} high={high("peak_rss_bytes")} now={now} />
      </div>
      <CollectionRecords caption="실행별 부하" head={["실행", "걸린 시간", "CPU 시간", "최대 메모리", "읽기", "쓰기", "DB 작업", "함께 돈 수집"]}
        rows={loads.slice(0, 15).map((load) => ({ key: load.run_id, cells: [
          formatWhen(load.started_at, now), cell(load, "seconds", formatSpan(load.seconds)), cell(load, "cpu_seconds", formatSpan(load.cpu_seconds)),
          cell(load, "peak_rss_bytes", formatSize(load.peak_rss_bytes)), cell(load, "read_bytes", formatSize(load.read_bytes)), cell(load, "write_bytes", formatSize(load.write_bytes)),
          cell(load, "db_active_seconds", formatSpan(load.db_active_seconds)), load.together ? `${load.together}개` : "—",
        ] }))} />
      <p className="text-xs break-keep text-kt-text-secondary">CPU 시간에는 실행을 준비한 시간도 들어 있어, 짧은 실행에서는 걸린 시간보다 길 수 있습니다. DB 작업은 이 실행의 DB 연결이 일한 시간을 어림한 값입니다. DB 서버의 CPU와 네트워크는 수집별로 나눌 수 없습니다.</p>
    </>
  );
}

export function CollectionLoadView({ loadLive, loadDetail, collections, initial }: {
  loadLive: (signal: AbortSignal) => Promise<OpsCollectionLive>;
  loadDetail: (schedule: string, signal: AbortSignal) => Promise<OpsCollectionDetail>;
  collections: readonly { schedule: string; label: string }[];
  initial?: string;
}) {
  const [chosen, setChosen] = useState(initial);
  const schedule = collections.some((item) => item.schedule === chosen) ? chosen : collections[0]?.schedule;
  const live = useOpsQuery("collection-live", async (signal) => ({ data: await loadLive(signal), at: Date.now() }));
  useVisibleInterval(live.failed ? live.retry : live.refresh, 5000);
  const detail = useOpsQuery(["collection-load", schedule ?? ""], async (signal) => ({ data: await loadDetail(schedule ?? "", signal), at: Date.now() }), { enabled: !!schedule });
  return (
    <>
      <AdminSectionCard title="지금 서버" description="DB를 뺀 값은 서버 전체 값입니다. 이 화면을 보는 동안만 5초마다 새로 읽습니다.">
        {live.data ? <ServerNow live={live.data.data} /> : <OpsScreenFallback slot="collection-live" loading={live.loading} error={live.failed ? "지금 상태를 읽지 못했습니다." : null} onRetry={live.retry} />}
      </AdminSectionCard>
      {live.data && <AdminSectionCard title={`지금 도는 수집 ${live.data.data.runs.length}개`}><RunningNow runs={live.data.data.runs} now={live.data.at} /></AdminSectionCard>}
      <AdminSectionCard title="실행 기록" description="최근 15번. 점선은 지난 기록에서 구한 평소 범위의 위쪽입니다." contentClassName="grid gap-4"
        actions={<NativeSelect aria-label="수집" value={schedule} onChange={(event) => setChosen(event.target.value)}>{collections.map((item) => <NativeSelectOption key={item.schedule} value={item.schedule}>{item.label}</NativeSelectOption>)}</NativeSelect>}>
        {detail.data ? <LoadHistory detail={detail.data.data} now={detail.data.at} /> : <OpsScreenFallback slot="collection-load" loading={detail.loading} error={detail.failed ? "실행 기록을 읽지 못했습니다." : null} onRetry={detail.retry} />}
      </AdminSectionCard>
    </>
  );
}
