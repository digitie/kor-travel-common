// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 실행 상세(설계 §3.2 화면 4, §4.5): 머리(상태·실시간 경과·트리거·시도·부모/뿌리 run·프로세스), step 간트(시도를 칸으로,
// 재시도가 보이게), 실패 원인 사슬(run → step → 예외 → 상위 호출, 바깥 → 안), 정체 추정(§7.3), 실시간 지표 자리(앱이
// 채운다), 이벤트 로그(오류만 보기·step 묶음·cursor), 서버가 내려 준 동작, JSON 창.
// 로그·예외 message는 React text로만 그린다(HTML 해석 없음, §10).
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsMeta } from "./ops-contract.gen.js";
import type {
  OpsFailureChainLink, OpsRun, OpsRunDetail, OpsRunEvent, OpsStallEstimate, OpsStallEvidence, OpsStallLastEventEvidence, OpsStallPgActivityEvidence, OpsStep, OpsStepAttempt,
} from "./ops-contract-pipeline.js";
import { OpsHttpStatusBadge, OpsLevelBadge, OpsStatusBadge, OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { JsonModal } from "./ops-json.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs, formatKst, toKstDate } from "./ops-time-format.js";
import {
  OPS_TONE_FILL, OPS_TRIGGER_LABELS, OpsActionBar, OpsFacts, OpsGeneratedAt, OpsHeadingBaseContext, OpsLink, OpsScreenFallback, OpsSection, OpsSourceNotice,
  opsHeadingTag, type OpsHeadingLevel,
  codeLabel, formatCount, useSecondTicker, type OpsActionHandlers, type OpsScreenStateProps, identityLabel,
} from "./ops-screen-parts.js";
import type { OpsTone } from "./ops-status.js";
import { Button } from "./button.js";
import { Label } from "./label.js";
import { Switch } from "./switch.js";
import { OpsActionStateProvider, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { cn } from "./utils.js";
import { ErrorText } from "./request-id-note.js";

export type RunDetailLinks = {
  run?: (runId: string) => string;
  job?: (jobKey: string) => string;
  signature?: (signature: string) => string;
  call?: (callId: string) => string;
};

/** 정체 추정(`GET .../stall`, 요청 시점 계산). 조회는 앱이 한다. */
export type RunStallState = {
  estimate: OpsStallEstimate | null;
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
};

/** 이벤트 로그 한 쪽(`GET .../events`). `errors_only`는 서버 질의이므로 앱이 다시 읽는다. */
export type RunEventLog = {
  items: OpsRunEvent[];
  nextCursor: string | null | undefined;
  hasPrev: boolean;
  onFirst: () => void;
  onNext: (cursor: string) => void;
  errorsOnly: boolean;
  onErrorsOnlyChange: (errorsOnly: boolean) => void;
  /**
   * 서버 step 필터(`GET .../events?step_key=`). `onStepKeyChange`를 주면 step 선택이 보이고, 바꾸면 앱이 첫 쪽부터
   * 다시 읽는다(화면 안 묶기와 달리 페이지 밖 이벤트까지 걸러진다). null은 전체.
   */
  stepKey?: string | null;
  onStepKeyChange?: (stepKey: string | null) => void;
  pageSize?: number;
  onPageSize?: (size: number) => void;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
};

export type RunDetailProps = OpsScreenStateProps & {
  data: OpsRunDetail | null;
  meta?: OpsMeta | null;
  stall?: RunStallState | null;
  events?: RunEventLog | null;
  /** 실시간 CPU·메모리·lock 대기·네트워크(`metrics.run` 휘발 topic) 자리. 주지 않으면 "확인 불가". */
  renderLiveMetrics?: (run: OpsRun) => React.ReactNode;
  links?: RunDetailLinks;
  actions?: OpsActionHandlers;
  /** 동작 상태 저장소. 주면 화면이 다시 mount돼도 진행 중 동작·초안이 남는다. 기본은 화면마다 하나. */
  actionStore?: OpsActionStateStore;
  /** 스냅샷 토큰. 기본은 `meta.generated_at`. 바뀌면 동작 버튼의 반영 대기가 풀린다. 둘 다 없으면 잠그지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  /** job_key → 사람이 읽는 이름. */
  jobLabel?: (jobKey: string) => string;
  /** 화면 제목의 heading 수준(기본 2 — 앱 페이지가 h1을 가진다). 구역 제목은 한 단계씩 아래다. */
  headingLevel?: OpsHeadingLevel;
  className?: string;
};

const ACTIVE_RUN = new Set(["QUEUED", "NOT_STARTED", "STARTING", "STARTED", "SUSPENDED", "CANCELING"]);

/** 실패 사유 코드(Dagster `failure_reason`·§8 제외 집합) 문구. */
export const OPS_FAILURE_REASON_LABELS: Readonly<Record<string, string>> = {
  STEP_FAILURE: "step 실패",
  RUN_EXCEPTION: "실행 예외",
  START_TIMEOUT: "시작 시간 초과",
  UNEXPECTED_TERMINATION: "예기치 않은 종료",
  RUN_WORKER_RESTART: "worker 재시작",
  JOB_INITIALIZATION_FAILURE: "job 초기화 실패",
  UNKNOWN: "알 수 없음",
};

/** 정체 추정 어휘(§4.5). */
export const OPS_STALL_ESTIMATE_LABELS: Readonly<Record<string, string>> = {
  LOCK_WAIT: "DB lock 대기",
  IDLE_IN_TX: "transaction을 연 채 멈춤",
  DB_ACTIVE: "긴 DB 쿼리 실행 중",
  UPSTREAM_WAIT: "상위 API 응답 대기",
  CPU_BOUND: "CPU 사용 중(DB 세션 없음)",
  NO_PROCESS: "worker 프로세스 없음(좀비 실행 의심)",
  SLOT_WAIT: "동시성 slot 대기",
  UNKNOWN: "원인 불명",
};

const CONFIDENCE_LABELS: Readonly<Record<string, string>> = { high: "높음", medium: "보통", low: "낮음" };
const STALL_BASIS_LABELS: Readonly<Record<string, string>> = {
  max_runtime: "최대 실행 시간 기준",
  no_events: "무이벤트 기준",
  default_threshold: "기본 실행 경과 시간 기준",
};
const CHAIN_LEVEL_LABELS: Readonly<Record<OpsFailureChainLink["level"], string>> = {
  run: "실행", step: "step", exception: "예외", upstream: "상위 호출",
};

function ms(value: string | null | undefined): number | null {
  return toKstDate(value)?.getTime() ?? null;
}

/**
 * 이 스냅샷을 받은 뒤 지난 시간(ms). 브라우저 시계의 차이만 쓰므로 서버와 시계가 어긋나도 튀지 않는다(서버 시각
 * `started_at`과 브라우저 `Date.now()`를 직접 빼지 않는다). 꺼져 있거나 서버 렌더·hydration 중이면 null.
 */
function useSinceSnapshot(snapshotKey: unknown, active: boolean): number | null {
  const now = useSecondTicker(active);
  const [anchor, setAnchor] = React.useState<{ key: unknown; at: number } | null>(null);
  React.useEffect(() => {
    if (active) setAnchor({ key: snapshotKey, at: Date.now() });
  }, [snapshotKey, active]);
  if (!active || now === null || !anchor || anchor.key !== snapshotKey) return null;
  return Math.max(0, now - anchor.at);
}

/** 진행 중이면 서버 경과(`elapsed_ms`, 없으면 `generated_at − started_at`) + 스냅샷 뒤 지난 시간, 아니면 서버 값. */
function LiveElapsed({ run, generatedAt }: { run: OpsRun; generatedAt: string | null | undefined }) {
  const started = ms(run.started_at);
  const generated = ms(generatedAt);
  const base = run.elapsed_ms ?? (started !== null && generated !== null ? Math.max(0, generated - started) : null);
  const active = ACTIVE_RUN.has(run.status) && run.ended_at === null && base !== null;
  const since = useSinceSnapshot(`${generatedAt ?? ""}|${run.elapsed_ms ?? ""}`, active);
  const elapsed = base !== null && since !== null ? base + since : base;
  return (
    <span data-slot="run-detail-elapsed" data-live={active || undefined} className="tabular-nums">
      {formatDurationMs(elapsed)}
      {run.max_runtime_ms !== null && <span className="text-muted-foreground"> / 상한 {formatDurationMs(run.max_runtime_ms)}</span>}
    </span>
  );
}

function RunHeader({ data, links, jobLabel, generatedAt }: { data: OpsRunDetail; links?: RunDetailLinks; jobLabel: (key: string) => string; generatedAt?: string | null }) {
  const { run } = data;
  const tags = Object.entries(run.tags);
  return (
    <OpsFacts slot="run-detail-facts" items={[
      ["job", <OpsLink href={links?.job?.(run.job_key)}>{jobLabel(run.job_key)}</OpsLink>],
      ["실행 ID", <code className="text-xs">{run.run_id}</code>],
      ["경과", <LiveElapsed run={run} generatedAt={generatedAt} />],
      ["트리거", run.trigger ? <>{codeLabel(OPS_TRIGGER_LABELS, run.trigger.kind)}{run.trigger.name ? <code className="ml-1 text-xs text-muted-foreground">{run.trigger.name}</code> : null}</> : null],
      ["시도", run.attempt === null ? null : `${formatCount(run.attempt)}번째`],
      ["부모 실행", run.parent_run_id ? <OpsLink href={links?.run?.(run.parent_run_id)} className="font-mono text-xs">{run.parent_run_id}</OpsLink> : null],
      ["뿌리 실행", run.root_run_id ? <OpsLink href={links?.run?.(run.root_run_id)} className="font-mono text-xs">{run.root_run_id}</OpsLink> : null],
      ["생성", <KstTime value={run.created_at} />],
      ["시작", <KstTime value={run.started_at} />],
      ["종료", <KstTime value={run.ended_at} />],
      ["프로세스", run.process ? (
        <span className="font-mono text-xs">
          {[run.process.host, run.process.container, run.process.pid !== null ? `pid ${run.process.pid}` : null].filter(Boolean).join(" · ") || "—"}
        </span>
      ) : null],
      ["tag", tags.length ? (
        <ul className="flex flex-wrap gap-1">
          {tags.map(([key, value]) => <li key={key}><code className="rounded bg-muted px-1 text-xs">{key}={value}</code></li>)}
        </ul>
      ) : null],
    ]} />
  );
}

type Segment = { key: string; status: string; start: number; end: number | null; n: number | null; label: string; tone: OpsTone; prefix: string };

/** 시각이 있는 시도 칸. 닫힌 칸의 문구는 여기서 한 번만 만든다(1초 갱신 때 다시 만들지 않는다). */
function buildSegments(step: OpsStep, registry: ReturnType<typeof useOpsStatusRegistry>): Segment[] {
  const attempts: readonly (OpsStepAttempt | null)[] = step.attempts.length ? step.attempts : [null];
  const segments: Segment[] = [];
  for (const attempt of attempts) {
    const start = ms(attempt ? attempt.started_at : step.started_at);
    if (start === null) continue;
    const end = ms(attempt ? attempt.ended_at : step.ended_at);
    const status = attempt ? attempt.status : step.status;
    const entry = registry.get("step", status);
    const n = attempt ? attempt.n : null;
    const prefix = `${step.step_key} · ${n !== null ? `시도 ${n} · ` : ""}${entry.label} · ${formatKst(start) ?? ""} · `;
    segments.push({
      key: attempt ? `a${attempt.n}` : "step", status, start, end, n, tone: entry.tone, prefix,
      label: end !== null ? `${prefix}${formatDurationMs(end - start)}` : "",
    });
  }
  return segments;
}

/**
 * step 간트. 칸 하나 = 시도 하나, 색은 레지스트리 tone, 의미는 텍스트(접근성 이름·title)가 갖는다.
 * 열린 칸의 끝은 서버 기준 시각(`generatedAt`, 없으면 알려진 마지막 시각) + 스냅샷 뒤 지난 시간이다.
 */
export function StepGantt({ steps, running, generatedAt, className }: {
  steps: readonly OpsStep[];
  running: boolean;
  generatedAt?: string | null;
  className?: string;
}) {
  const registry = useOpsStatusRegistry();
  const model = React.useMemo(() => {
    const rows = steps.map((step) => ({ step, segments: buildSegments(step, registry) }));
    let min = Number.POSITIVE_INFINITY;
    let maxKnown = Number.NEGATIVE_INFINITY;
    let hasOpen = false;
    for (const row of rows) {
      for (const segment of row.segments) {
        if (segment.start < min) min = segment.start;
        const known = segment.end ?? segment.start;
        if (known > maxKnown) maxKnown = known;
        if (segment.end === null) hasOpen = true;
      }
    }
    return { rows, min, maxKnown, hasOpen };
  }, [steps, registry]);
  const serverNow = ms(generatedAt) ?? (Number.isFinite(model.maxKnown) ? model.maxKnown : null);
  const since = useSinceSnapshot(generatedAt ?? model.maxKnown, running && model.hasOpen);
  if (!steps.length) return <p className="text-sm text-muted-foreground">step 정보가 없습니다.</p>;
  const openEnd = serverNow !== null ? serverNow + (since ?? 0) : null;
  const endOf = (segment: Segment) => segment.end ?? Math.max(segment.start, openEnd ?? segment.start);
  let max = model.maxKnown;
  if (model.hasOpen && openEnd !== null && openEnd > max) max = openEnd;
  const min = Number.isFinite(model.min) ? model.min : 0;
  const rawSpan = Math.max(1, (Number.isFinite(max) ? max : min) - min);
  // 진행 중에는 폭을 다음 분 단위로 올려 둔다 — 1초마다 모든 칸의 비율이 바뀌어 다시 그려지지 않게(열린 칸만 자란다).
  const span = running && model.hasOpen ? Math.ceil(rawSpan / 60_000) * 60_000 : rawSpan;
  return (
    <ol aria-label="step 진행" data-slot="run-detail-gantt" className={cn("grid gap-1.5", className)}>
      {model.rows.map(({ step, segments }) => (
        <li key={step.step_key} data-slot="run-detail-gantt-row" data-step={step.step_key}
          className="grid grid-cols-[minmax(8rem,14rem)_1fr] items-center gap-3">
          <span className="flex min-w-0 items-center gap-2">
            <OpsStatusBadge domain="step" value={step.status} />
            <span className="truncate font-mono text-xs" title={step.step_key}>{step.step_key}</span>
            {step.attempts.length > 1 && <span className="shrink-0 text-xs text-muted-foreground">시도 {step.attempts.length}회</span>}
          </span>
          <span className="relative h-4 rounded-sm bg-muted" data-slot="run-detail-gantt-track">
            {segments.map((segment) => {
              const end = endOf(segment);
              const text = segment.end !== null ? segment.label : `${segment.prefix}${formatDurationMs(end - segment.start)} 경과`;
              return (
                <span key={segment.key} role="img" aria-label={text} title={text} data-slot="run-detail-gantt-segment"
                  data-value={segment.status} data-tone={segment.tone} data-attempt={segment.n ?? undefined}
                  className={cn("absolute top-0 h-full min-w-1 rounded-sm border-l border-background", OPS_TONE_FILL[segment.tone])}
                  style={{ left: `${((segment.start - min) / span) * 100}%`, width: `${((end - segment.start) / span) * 100}%` }} />
              );
            })}
          </span>
        </li>
      ))}
    </ol>
  );
}

function ChainLink({ link, links }: { link: OpsFailureChainLink; links?: RunDetailLinks }) {
  switch (link.level) {
    case "run":
      return (
        <span className="flex flex-wrap items-center gap-2">
          <span>{codeLabel(OPS_FAILURE_REASON_LABELS, link.code, "실패 사유")}</span>
          <KstTime value={link.at} className="text-xs text-muted-foreground" />
        </span>
      );
    case "step":
      return (
        <span className="flex flex-wrap items-center gap-2">
          <code className="text-xs">{link.step_key}</code>
          {link.attempt !== null && <span className="text-xs text-muted-foreground">시도 {link.attempt}</span>}
          <KstTime value={link.at} className="text-xs text-muted-foreground" />
        </span>
      );
    case "exception":
      return (
        <span className="grid gap-1">
          <code className="text-xs font-medium">{link.class}</code>
          {link.message
            ? <span data-slot="run-detail-chain-message" className="text-sm break-words whitespace-pre-wrap">{link.message}</span>
            : <span data-slot="run-detail-chain-message" data-empty="" className="text-xs text-muted-foreground">message 없음(로그 권한이 없거나 기록되지 않음)</span>}
          {(link.app_frame || link.sqlstate) && (
            <span className="flex flex-wrap gap-3 text-xs text-muted-foreground">
              {link.app_frame && <span>앱 위치 <code>{link.app_frame}</code></span>}
              {link.sqlstate && <span>SQLSTATE <code>{link.sqlstate}</code></span>}
            </span>
          )}
        </span>
      );
    case "upstream":
      return (
        <span className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs">{link.target}{link.operation ? ` · ${link.operation}` : ""}</span>
          {link.status !== null && <OpsHttpStatusBadge status={link.status} />}
          {link.result_code && <span className="text-xs">결과 코드 <code>{link.result_code}</code></span>}
          {link.quota_state && <span className="text-xs text-muted-foreground">quota <code>{link.quota_state}</code></span>}
          <OpsLink href={links?.call?.(link.call_id)} className="font-mono text-xs text-muted-foreground" label={`호출 상세: ${link.call_id}`}>{link.call_id}</OpsLink>
        </span>
      );
    default:
      return null;
  }
}

/** 고리의 안정 key(내용 식별자). 한 사슬에서 같은 단계·같은 식별자가 겹치지 않는다. */
function chainKey(link: OpsFailureChainLink): string {
  switch (link.level) {
    case "run": return `run|${link.code}`;
    case "step": return `step|${link.step_key}|${link.attempt ?? ""}`;
    case "exception": return `exception|${link.class}|${link.app_frame ?? ""}`;
    case "upstream": return `upstream|${link.call_id}`;
    default: return "other";
  }
}

/** 실패 원인 사슬(바깥 → 안). */
export function FailureChain({ data, links }: { data: OpsRunDetail; links?: RunDetailLinks }) {
  const { failure } = data;
  if (!failure) return null;
  return (
    <div className="grid gap-3">
      <ol aria-label="실패 원인, 바깥에서 안으로" data-slot="run-detail-failure-chain" className="grid gap-2 border-l-2 border-kt-border pl-4">
        {failure.chain.map((link, index) => (
          <li key={chainKey(link)} data-slot="run-detail-chain-link" data-level={link.level} className="grid gap-1">
            <span className="text-xs text-muted-foreground">{index + 1}. {CHAIN_LEVEL_LABELS[link.level] ?? "기타"}</span>
            <ChainLink link={link} links={links} />
          </li>
        ))}
      </ol>
      {data.signature && (
        <p className="flex flex-wrap items-center gap-2 text-sm" data-slot="run-detail-signature">
          <span className="text-muted-foreground">실패 서명</span>
          <OpsLink href={links?.signature?.(data.signature)} className="font-mono text-xs">{data.signature}</OpsLink>
          {data.same_signature_count_30d !== null && <span className="text-muted-foreground">30일 동안 {formatCount(data.same_signature_count_30d)}회</span>}
        </p>
      )}
    </div>
  );
}

function PgActivityEvidence({ item }: { item: OpsStallPgActivityEvidence }) {
  return (
    <OpsFacts slot="run-detail-stall-evidence" items={[
      ["DB 세션", <code className="text-xs">pid {item.pid}</code>],
      ["상태", item.state ? <code className="text-xs">{item.state}</code> : null],
      ["대기", item.wait_event_type ? <code className="text-xs">{[item.wait_event_type, item.wait_event].filter(Boolean).join("/")}</code> : null],
      ["막은 세션", item.blocked_by.length ? <code className="text-xs">{item.blocked_by.join(", ")}</code> : null],
      ["transaction 나이", item.xact_age_ms === null ? null : formatDurationMs(item.xact_age_ms)],
      ["쿼리", item.query_fingerprint ? <code className="text-xs break-all whitespace-pre-wrap">{item.query_fingerprint}</code> : null],
    ]} />
  );
}

function LastEventEvidence({ item }: { item: OpsStallLastEventEvidence }) {
  return (
    <OpsFacts slot="run-detail-stall-evidence" items={[
      ["마지막 이벤트", <KstTime value={item.at} />],
      ["지난 시간", item.age_ms === null ? null : formatDurationMs(item.age_ms)],
      ["step", item.step_key ? <code className="text-xs">{item.step_key}</code> : null],
    ]} />
  );
}

function Evidence({ item }: { item: OpsStallEvidence }) {
  if (item.kind === "pg_activity") return <PgActivityEvidence item={item} />;
  if (item.kind === "last_event") return <LastEventEvidence item={item} />;
  const kind = (item as { kind?: unknown }).kind;
  return <p className="text-xs text-muted-foreground">기타 증거({typeof kind === "string" ? kind : "형식 없음"}) — JSON 보기에서 확인하세요.</p>;
}

function evidenceKey(item: OpsStallEvidence): string {
  if (item.kind === "pg_activity") return `pg|${item.pid}`;
  if (item.kind === "last_event") return `last|${item.at ?? ""}|${item.step_key ?? ""}`;
  return `other|${JSON.stringify(item)}`;
}

function StallEstimateView({ estimate }: { estimate: OpsStallEstimate }) {
  return (
    <div className="grid gap-2">
      <p className="flex flex-wrap items-center gap-2 text-sm" data-slot="run-detail-stall-estimate" data-estimate={estimate.estimate ?? undefined}>
        <span className="font-medium">추정 원인: {codeLabel(OPS_STALL_ESTIMATE_LABELS, estimate.estimate, "추정")}</span>
        {estimate.confidence && <span className="text-xs text-muted-foreground">확신도 {codeLabel(CONFIDENCE_LABELS, estimate.confidence)}</span>}
      </p>
      <p className="text-xs text-muted-foreground">추정은 표시용이며 자동 동작을 일으키지 않습니다.</p>
      {estimate.evidence.length > 0 && (
        <ul className="grid gap-2" aria-label="정체 증거">
          {estimate.evidence.map((item) => <li key={evidenceKey(item)} className="rounded-md bg-muted/50 p-2"><Evidence item={item} /></li>)}
        </ul>
      )}
    </div>
  );
}

function StallHeadline({ suspected, summary }: { suspected: boolean; summary: OpsRunDetail["stall"] }) {
  const registry = useOpsStatusRegistry();
  return (
    <p className="flex flex-wrap items-center gap-2 text-sm">
      {suspected
        ? <OpsToneBadge entry={registry.get("run", "STALLED")} data-value="STALLED" />
        : <span className="text-muted-foreground">정체 징후가 없습니다.</span>}
      {summary && (
        <span className="text-xs text-muted-foreground">
          {codeLabel(STALL_BASIS_LABELS, summary.basis, "기준")}{summary.threshold_ms !== null ? ` · ${formatDurationMs(summary.threshold_ms)}` : ""}
        </span>
      )}
    </p>
  );
}

function StallBody({ stall }: { stall: RunStallState }) {
  if (stall.error) {
    return (
      <p role="alert" className="flex flex-wrap items-center gap-2 text-sm">
        <ErrorText className="text-destructive">{stall.error}</ErrorText>
        {stall.onRefresh && <Button variant="outline" size="sm" onClick={stall.onRefresh}>다시 시도</Button>}
      </p>
    );
  }
  if (stall.loading) return <p role="status" aria-busy="true" className="text-sm text-muted-foreground">불러오는 중…</p>;
  return (
    <>
      {stall.estimate && <StallEstimateView estimate={stall.estimate} />}
      {stall.onRefresh && <div><Button variant="outline" size="sm" onClick={stall.onRefresh}>{stall.estimate ? "다시 추정" : "원인 추정"}</Button></div>}
    </>
  );
}

function StallBlock({ data, stall }: { data: OpsRunDetail; stall?: RunStallState | null }) {
  const suspected = Boolean(data.stall?.suspected || stall?.estimate?.suspected);
  return (
    <div className="grid gap-3" data-slot="run-detail-stall" data-suspected={suspected || undefined}>
      <StallHeadline suspected={suspected} summary={data.stall} />
      {stall && <StallBody stall={stall} />}
    </div>
  );
}

const EVENT_COLUMNS: ColumnDef<OpsRunEvent>[] = [
  { id: "at", header: "시각", cell: ({ row }) => <KstTime value={row.original.at} className="text-xs tabular-nums" /> },
  { id: "level", header: "수준", cell: ({ row }) => <OpsLevelBadge level={row.original.level} /> },
  { id: "step", header: "step", cell: ({ row }) => row.original.step_key ? <code className="text-xs">{row.original.step_key}</code> : "—" },
  { id: "event", header: "이벤트", cell: ({ row }) => <code className="text-xs">{row.original.event}</code> },
  {
    id: "message", header: "message", meta: { wrap: true, className: "min-w-52" },
    cell: ({ row }) => row.original.message
      ? <span className="text-xs break-words whitespace-pre-wrap">{row.original.message}</span>
      : "—",
  },
];

const RUN_LEVEL_STEP = "__run__";

function EventLog({ events, stepKeys }: { events: RunEventLog; stepKeys: readonly string[] }) {
  const [grouped, setGrouped] = React.useState(false);
  const id = React.useId();
  const GroupHeading = opsHeadingTag(React.useContext(OpsHeadingBaseContext) + 2);
  const selectedStep = events.stepKey ?? null;
  const stepOptions = selectedStep !== null && !stepKeys.includes(selectedStep) ? [...stepKeys, selectedStep] : stepKeys;
  const groups = React.useMemo(() => {
    const map = new Map<string, OpsRunEvent[]>();
    for (const item of events.items) {
      const key = item.step_key ?? RUN_LEVEL_STEP;
      const list = map.get(key);
      if (list) list.push(item);
      else map.set(key, [item]);
    }
    return [...map.entries()];
  }, [events.items]);
  const tableProps = {
    columns: EVENT_COLUMNS, getRowId: (item: OpsRunEvent) => item.log_id, isLoading: events.loading,
    isError: Boolean(events.error), error: events.error ? { message: events.error } : null, onRetry: events.onRetry,
    emptyMessage: events.errorsOnly ? "오류 이벤트가 없습니다." : "이벤트가 없습니다.",
  };
  return (
    <div className="grid gap-3">
      <div role="group" aria-label="이벤트 보기 설정" className="flex flex-wrap items-center gap-4">
        <span className="flex items-center gap-2">
          <Switch id={`${id}-errors`} checked={events.errorsOnly} onCheckedChange={(checked) => events.onErrorsOnlyChange(checked)} />
          <Label htmlFor={`${id}-errors`}>오류만 보기</Label>
        </span>
        <span className="flex items-center gap-2">
          <Switch id={`${id}-group`} checked={grouped} onCheckedChange={setGrouped} />
          <Label htmlFor={`${id}-group`}>step별로 묶기</Label>
        </span>
        {events.onStepKeyChange && (
          <span className="flex items-center gap-2" data-slot="run-detail-event-step-filter">
            <Label htmlFor={`${id}-step`}>step</Label>
            <NativeSelect id={`${id}-step`} size="sm" value={selectedStep ?? ""}
              onChange={(event) => events.onStepKeyChange?.(event.target.value === "" ? null : event.target.value)}>
              <NativeSelectOption value="">전체</NativeSelectOption>
              {stepOptions.map((key) => <NativeSelectOption key={key} value={key}>{key}</NativeSelectOption>)}
            </NativeSelect>
          </span>
        )}
      </div>
      {grouped && events.items.length > 0 ? (
        <div className="grid gap-3" data-slot="run-detail-event-groups">
          {groups.map(([step, items]) => {
            const title = step === RUN_LEVEL_STEP ? "실행 전체" : `step ${step}`;
            return (
              <section key={step} aria-label={title} data-slot="run-detail-event-group" data-step={step === RUN_LEVEL_STEP ? undefined : step}>
                <GroupHeading className="mb-1 text-sm font-medium">{title} <span className="text-xs text-muted-foreground">{formatCount(items.length)}건</span></GroupHeading>
                <VirtualTable {...tableProps} data={items} ariaLabel={`${title} 이벤트 표`} tableSlot="run-detail-event-table" />
              </section>
            );
          })}
        </div>
      ) : (
        <VirtualTable {...tableProps} data={events.items} ariaLabel="실행 이벤트 표" containerRole="region"
          containerAriaLabel="실행 이벤트 표" tableSlot="run-detail-event-table" />
      )}
      <CursorPager hasPrev={events.hasPrev} nextCursor={events.nextCursor} onFirst={events.onFirst} onNext={events.onNext}
        pageSize={events.pageSize} onPageSize={events.onPageSize} />
    </div>
  );
}

export function RunDetail({ actionStore, snapshotVersion, data, meta, stall, events, renderLiveMetrics, links, actions, jobLabel = identityLabel, headingLevel = 2, loading, error, onRetry, className }: RunDetailProps) {
  const Title = opsHeadingTag(headingLevel);
  const [jsonOpen, setJsonOpen] = React.useState(false);
  if (!data) {
    return <div data-slot="run-detail" className={className}><OpsScreenFallback slot="run-detail" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  const { run } = data;
  const target: OpsActionTarget = { kind: "run", id: run.run_id };
  const running = ACTIVE_RUN.has(run.status) && run.ended_at === null;
  const metrics = renderLiveMetrics?.(run);
  return (
    <OpsHeadingBaseContext.Provider value={headingLevel}>
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div data-slot="run-detail" data-status={run.status} className={cn("grid gap-4", className)}>
      <header className="grid gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <Title className="text-xl font-semibold">{jobLabel(run.job_key)}</Title>
          <OpsStatusBadge domain="run" value={run.status} />
          {data.stall?.suspected && <OpsStatusBadge domain="run" value="STALLED" />}
          <Button variant="outline" size="sm" className="ml-auto" onClick={() => setJsonOpen(true)}>JSON 보기</Button>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <OpsSourceNotice meta={meta} />
          <OpsGeneratedAt meta={meta} />
        </div>
        <OpsActionBar actions={data.allowed_actions} target={target} handlers={actions} />
      </header>

      <OpsSection title="실행 정보" slot="run-detail-header">
        <RunHeader data={data} links={links} jobLabel={jobLabel} generatedAt={meta?.generated_at} />
      </OpsSection>

      <OpsSection title="step 진행" slot="run-detail-steps">
        <StepGantt steps={data.steps} running={running} generatedAt={meta?.generated_at} />
      </OpsSection>

      {data.failure && (
        <OpsSection title="실패 원인" slot="run-detail-failure">
          <FailureChain data={data} links={links} />
        </OpsSection>
      )}

      {(running || data.stall?.suspected || stall) && (
        <OpsSection title="정체 추정" slot="run-detail-stall-section">
          <StallBlock data={data} stall={stall} />
        </OpsSection>
      )}

      <OpsSection title="실시간 지표" slot="run-detail-live-metrics">
        {metrics ?? (
          <p data-slot="run-detail-live-metrics-unavailable" className="text-sm text-muted-foreground">실시간 지표를 확인할 수 없습니다.</p>
        )}
      </OpsSection>

      {events && (
        <OpsSection title="이벤트 로그" slot="run-detail-events">
          <EventLog events={events} stepKeys={data.steps.map((step) => step.step_key)} />
        </OpsSection>
      )}

      {jsonOpen && <JsonModal value={data} title="실행 상세 JSON" open onOpenChange={setJsonOpen} />}
    </div>
    </OpsActionStateProvider>
    </OpsHeadingBaseContext.Provider>
  );
}
