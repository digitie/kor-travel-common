// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import type { ReactNode } from "react";
import { OpsLiveBadge, OpsToneBadge } from "./ops-badges.js";
import type { OpsMeta } from "./ops-contract.gen.js";
import { redactText } from "./ops-redaction.js";
import { opsNavLabel } from "./ops-navigation.js";
import { formatBytes, OpsSourceNotice, opsSafeHref, rollupSources } from "./ops-screen-parts.js";
import type { OpsLiveState, OpsStatusEntry } from "./ops-status.js";
import { formatDurationMs, formatKst } from "./ops-time-format.js";

const metrics = [
  ["running", "실행 중"], ["queued", "대기열"], ["failed24h", "24시간 실패"],
  ["delayed", "지연된 스케줄"], ["stale", "신선도 위반"], ["heartbeat", "데몬 · code server"],
] as const;
type Summary = Partial<Record<typeof metrics[number][0], {
  value: string | number | null; note?: string; lastGoodAt?: string; href?: string; warning?: boolean;
}>>;
type Job = { id: string; app: string; job: string; href?: string; at: string | null; status: OpsStatusEntry };
export type OpsDashboardRun = Job & {
  elapsedMs: number | null; progress?: number | null; step?: string; cpuPct?: number | null; memoryBytes?: number | null;
};
export type OpsDashboardFailure = Job & { reason?: string | null; repeats?: string };
export type OpsDashboardApp = {
  name: string; status: OpsStatusEntry; host?: string; location?: string; schedules?: string; sensors?: string;
  lastSuccess?: string | null; cpuPct?: number | null; jobs?: number; href?: string;
};

/** 앱이 허용한 단일 범위의 스냅샷. null은 미수집, 빈 배열은 조회 결과 없음이다. */
export type OpsDashboardProps = {
  meta: OpsMeta;
  live?: OpsLiveState;
  scope?: {
    apps: readonly string[]; allowAll: boolean; value: string; snapshot: string; onChange: (value: string) => void;
  };
  lastSuccessAt?: Partial<Record<"runs" | "failures" | "apps" | "notices", string>>;
  sources?: Partial<Record<keyof Summary | "runs" | "failures" | "apps" | "notices", readonly string[]>>;
  search?: { label: string; submit: (query: string) => void };
  summary: Summary;
  notices?: readonly string[];
  runs?: readonly OpsDashboardRun[] | null;
  failures?: readonly OpsDashboardFailure[] | null;
  apps?: readonly OpsDashboardApp[] | null;
  failuresHref?: string;
  refreshLabel?: string;
  runLabel?: string;
  failureLabel?: string;
  headingLevel?: 1 | 2;
};

const card = "min-w-0 rounded-xl border border-kt-border bg-kt-surface-card p-4";
const link = "text-kt-brand hover:underline focus-visible:outline-2 focus-visible:outline-kt-focus";
const muted = "text-kt-2xs text-kt-text-secondary";

function timestamp(value?: string | null) {
  const formatted = formatKst(value);
  return formatted ? <time dateTime={value ?? undefined} title={formatted + " KST"}>{formatted.slice(5, 16)}</time> : "—";
}

function Meter({ value, label }: { value?: number | null; label: string }) {
  if (value == null || !Number.isFinite(value) || value < 0 || value > 100) return null;
  return <progress className="block h-1.5 w-full overflow-hidden rounded-full accent-kt-brand" aria-label={label} max={100} value={value} />;
}

function cpu(value?: number | null) {
  return value != null && Number.isFinite(value) && value >= 0 ? value + "%" : "—";
}

function JobName({ job }: { job: Job }) {
  const href = opsSafeHref(job.href);
  return href ? <a className={link} href={href}>{job.job}</a> : job.job;
}

function GridTable({ label, columns, children, count }: {
  label: string; columns: string[]; children: ReactNode; count?: number;
}) {
  if (!count) return <p className={card}>{count === 0 ? "해당 항목이 없습니다." : "확인 불가"}</p>;
  return <div className="overflow-x-auto rounded-xl border border-kt-border bg-kt-surface-card focus-visible:outline-2 focus-visible:outline-kt-focus"
    tabIndex={0} role="region" aria-label={label}>
    <table className="w-full min-w-[48rem] border-collapse text-left text-kt-xs [&_th]:px-3 [&_th]:py-2 [&_td]:border-t [&_td]:border-kt-border [&_td]:px-3 [&_td]:py-2 [&_td]:align-top" aria-label={label}>
      <thead className="bg-kt-surface-subtle text-kt-2xs text-kt-text-secondary"><tr>
        {columns.map(column => <th key={column} scope="col" className="whitespace-nowrap font-semibold">{column}</th>)}
      </tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>;
}

/** 여러 원천의 지표가 있는 앱용. 기존 OpsOverview의 응답 계약과 데이터 소유권은 유지한다. */
export function OpsDashboard(props: OpsDashboardProps) {
  const { scope, search, meta, live, headingLevel = 2 } = props;
  const names = [...new Set(scope?.apps ?? [])].filter(name => name && name !== "전체");
  const options = scope?.allowAll && names.length > 1 ? ["전체", ...names] : names;
  const pending = scope && (!options.includes(scope.value) || scope.snapshot !== scope.value);
  const Title = headingLevel === 1 ? "h1" : "h2";
  return <div data-slot="ops-dashboard" className="grid min-w-0 grid-cols-1 gap-5 font-kt-sans text-kt-sm text-kt-text-primary tabular-nums [overflow-wrap:anywhere]">
    <div className="flex flex-wrap items-center gap-3">
      <Title className="text-[1.75rem] leading-tight font-extrabold">{opsNavLabel("overview")}</Title>
      {scope && options.length > 1 && <div role="group" aria-label="앱 범위" className="flex min-w-0 flex-wrap gap-1.5">
        {options.map(name => <button key={name} type="button" aria-pressed={scope.value === name}
          onClick={() => scope.onChange(name)}
          className="min-h-11 rounded-full border border-kt-control-line bg-kt-surface-card px-3 text-kt-xs font-semibold hover:border-kt-brand focus-visible:outline-2 focus-visible:outline-kt-focus aria-pressed:border-kt-brand aria-pressed:bg-kt-brand aria-pressed:text-kt-brand-foreground">{name}</button>)}
      </div>}
      {!pending && <div className="ml-auto flex min-w-0 flex-wrap items-center gap-2">
        {search && <form role="search" className="min-w-0 max-w-full" onSubmit={event => {
          event.preventDefault();
          search.submit(String(new FormData(event.currentTarget).get("query") ?? "").trim());
        }}>
          <input type="search" name="query" aria-label={search.label} placeholder={search.label}
            className="min-h-11 w-[16.25rem] max-w-full rounded-lg border border-kt-control-line bg-kt-surface-card px-3 text-kt-xs focus-visible:outline-2 focus-visible:outline-kt-focus" />
        </form>}
        {live && <OpsLiveBadge state={live} lastUpdatedAt={meta.generated_at} className="flex-wrap" />}
        {meta.generated_at && formatKst(meta.generated_at) && <span className={muted}>응답 {timestamp(meta.generated_at)} KST</span>}
      </div>}
    </div>
    {pending ? <p role="status">선택한 앱의 자료를 기다리고 있습니다.</p> : <Snapshot {...props} />}
  </div>;
}

type SectionProps = { Section: "h2" | "h3"; freshness: ReactNode };

function Running({ Section, freshness, runs, refreshLabel, runLabel = "지금 실행 중" }: OpsDashboardProps & SectionProps) {
  return <section className="grid min-w-0 grid-cols-1 gap-2">
      <div className="flex flex-wrap items-baseline gap-3"><Section className="text-kt-md font-bold">{runLabel}</Section>
        {refreshLabel && <span className={muted}>{refreshLabel}</span>}</div>
      {freshness}<GridTable label={runLabel} columns={["앱", "job", "시작", "경과", "진행", "CPU", "메모리", "상태"]} count={runs?.length}>
        {runs?.map(run => <tr key={run.id}>
          <td>{run.app}</td><td className="max-w-64"><JobName job={run} /><div className={muted}>run {run.id}</div></td>
          <td>{timestamp(run.at)}</td><td>{formatDurationMs(run.elapsedMs)}</td>
          <td className="min-w-40"><Meter label={run.job + " 진행률"} value={run.progress} /><span className={muted}>{run.step ? redactText(run.step) : null}</span></td>
          <td>{cpu(run.cpuPct)}</td><td>{formatBytes(run.memoryBytes)}</td><td><OpsToneBadge entry={run.status} /></td>
        </tr>)}
      </GridTable>
    </section>;
}

function Failures({ Section, freshness, failures, failuresHref, failureLabel = "최근 실패" }: OpsDashboardProps & SectionProps) {
  return <section className="grid min-w-0 grid-cols-1 gap-2">
      <div className="flex flex-wrap items-baseline gap-3"><Section className="text-kt-md font-bold">{failureLabel}</Section>
        {opsSafeHref(failuresHref) && <a className={link} href={failuresHref}>실패 알림 전체 보기</a>}</div>
      {freshness}<GridTable label={failureLabel} columns={["시각", "앱", "job", "원인", "같은 원인", "확인"]} count={failures?.length}>
        {failures?.map(failure => <tr key={failure.id}>
          <td>{timestamp(failure.at)}</td><td>{failure.app}</td><td className="max-w-60"><JobName job={failure} /></td>
          <td>{failure.reason ? redactText(failure.reason) : "상세 원인 미제공"}</td><td>{failure.repeats ? redactText(failure.repeats) : "—"}</td><td><OpsToneBadge entry={failure.status} /></td>
        </tr>)}
      </GridTable>
    </section>;
}

function Apps({ Section, freshness, apps }: OpsDashboardProps & SectionProps) {
  return <section className="grid min-w-0 grid-cols-1 gap-2">
      <Section className="text-kt-md font-bold">앱별 상태</Section>{freshness}
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,200px),1fr))] gap-3">
        {apps?.length ? apps.map(app => <div key={app.name} className={card}>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-1"><strong>{app.name}</strong><OpsToneBadge entry={app.status} /></div>
          <div className={muted}>{app.host}<br />코드 위치 {app.location ?? "—"}<br />스케줄 {app.schedules ?? "—"} · 센서 {app.sensors ?? "—"}
            <br />마지막 성공 {timestamp(app.lastSuccess)}<br />CPU {cpu(app.cpuPct)}</div>
          <Meter label={app.name + " CPU"} value={app.cpuPct} />
          {opsSafeHref(app.href) && <a href={app.href} className={link + " mt-2 inline-block text-kt-xs"}>job {app.jobs != null ? app.jobs + "개 " : ""}보기</a>}
        </div>) : <p>{apps ? "해당 항목이 없습니다." : "확인 불가"}</p>}
      </div>
    </section>;
}

function Snapshot(props: OpsDashboardProps) {
  const { meta, summary, sources, lastSuccessAt, headingLevel = 2 } = props;
  let { notices } = props;
  const Section = headingLevel === 1 ? "h2" : "h3";
  function sourceState(key: keyof NonNullable<OpsDashboardProps["sources"]>) {
    const available = meta.sources ?? [];
    const required = sources?.[key] ?? available.map(source => source.name);
    if (required.some(name => !available.some(source => source.name === name))) return "unavailable";
    return rollupSources(available, required).status;
  }
  function freshness(key: keyof NonNullable<OpsDashboardProps["sources"]>) {
    if (sourceState(key) !== "stale") return null;
    const at = key === "runs" || key === "failures" || key === "apps" || key === "notices" ? lastSuccessAt?.[key] : null;
    return <span className="text-kt-xs text-kt-warning">오래됨{at && formatKst(at) ? <> · 마지막 정상 {timestamp(at)}</> : null}</span>;
  }
  if (sourceState("notices") === "unavailable") notices = [];
  return <>
    <OpsSourceNotice meta={meta} />
    <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,170px),1fr))] gap-3">
      {metrics.map(([key, label]) => {
        const item = summary[key];
        if (!item) return null;
        if (sourceState(key) === "unavailable") return <div key={key} className={card}><div className={muted}>{label}</div>확인 불가</div>;
        const value = typeof item.value === "number" && !Number.isFinite(item.value) ? null : item.value;
        const body = <><div className={muted}>{label}</div>
          <div className="my-1 text-[1.75rem] leading-tight font-extrabold">{value ?? "—"}</div>
          <div className={item.warning ? "text-kt-2xs text-kt-warning" : muted}>{item.lastGoodAt && <>마지막 정상 {timestamp(item.lastGoodAt)} · </>}{item.note != null ? redactText(item.note) : (value == null ? "확인 불가" : null)}</div>{freshness(key)}</>;
        const href = opsSafeHref(item.href);
        return href ? <a key={key} href={href} className={card + " hover:border-kt-brand focus-visible:outline-2 focus-visible:outline-kt-focus"}>{body}</a>
          : <div key={key} className={card}>{body}</div>;
      })}
    </div>
    {!!notices?.length && <aside className="flex flex-wrap gap-3 rounded-xl border border-kt-border bg-kt-warning-tint p-3 text-kt-xs text-kt-warning">
      {freshness("notices")}<strong>실행 성공 ≠ 자료 최신화</strong>{notices.map(note => <span key={note}>{redactText(note)}</span>)}
    </aside>}
    {props.runs !== undefined && <Running {...props} Section={Section} freshness={freshness("runs")}
      runs={sourceState("runs") === "unavailable" ? null : props.runs} />}
    {props.failures !== undefined && <Failures {...props} Section={Section} freshness={freshness("failures")}
      failures={sourceState("failures") === "unavailable" ? null : props.failures} />}
    {props.apps !== undefined && <Apps {...props} Section={Section} freshness={freshness("apps")}
      apps={sourceState("apps") === "unavailable" ? null : props.apps} />}
  </>;
}
