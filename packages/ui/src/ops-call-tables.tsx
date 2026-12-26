// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// API 호출 화면 부품(설계 §3.2 API 호출·§4.8·§9.2·§9.4):
// - `OutboundTargetTable`: 상위 API별 집계(호출·오류율·p95·quota 막대). quota 소진은 서버 판정 플래그로 보인다.
// - `OutboundCallTable`: 아웃바운드 호출 한 건씩(§4.8 call record). HTTP 상태 tone은 레지스트리 `http`(UX-G5.4).
// - `InboundRequestTable`: 인바운드 요청(§9.2 `ops_request_log`).
// - `CallExplorer`: 위 셋과 의존성 상태를 탭으로 묶는다. 데이터 조회는 앱이 주입한다.
// URL·본문은 표에 싣지 않고 JSON 보기(가림 이중 적용)에서만 보인다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { OpsFlagBadges, OpsHttpStatusBadge, useOpsStatusRegistry } from "./ops-badges.js";
import type { OpsCallRecord, OpsDependencyStatus, OpsInboundRequestRecord, OpsOutboundCallsData, OpsOutboundTargetStats, OpsQuotaUsage,
  OpsSourceStatus } from "./ops-contract.gen.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { DependencyHealthList } from "./ops-dependency-health.js";
import { OpsRecordJsonButton } from "./ops-json.js";
import { OpsListError, OpsRefLink, OpsSourcesStrip, useOpsCursorList, type OpsExplorerLinks, type OpsPage,
  type OpsPageRequest } from "./ops-explorer-parts.js";
import { formatErrorRate, quotaLevel } from "./ops-explorer-model.js";
import type { OpsTone } from "./ops-status.js";
import { formatDurationMs } from "./ops-time-format.js";
import { KstTime } from "./ops-time.js";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs.js";
import { cn } from "./utils.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { thrownRequestId, withRequestId } from "./request-id.js";

const STATUS_TEXT: Readonly<Record<OpsTone, string>> = {
  neutral: "text-muted-foreground",
  info: "text-kt-info",
  success: "text-kt-success",
  warning: "text-kt-warning",
  destructive: "text-destructive",
};
const QUOTA_BAR_CLASS: Readonly<Record<OpsTone, string>> = {
  neutral: "bg-muted-foreground/40",
  info: "bg-kt-info",
  success: "bg-kt-success",
  warning: "bg-kt-warning",
  destructive: "bg-destructive",
};

const numberFormat = new Intl.NumberFormat("ko-KR");

/** 한도 대비 사용량 막대(`role="meter"`). quota가 없으면 `—`. */
export function QuotaBar({ quota, exhausted = false, label = "quota 사용량", className }: {
  quota: OpsQuotaUsage | null | undefined;
  /** 서버 판정 `quota_exhausted`. */
  exhausted?: boolean;
  /** meter 접근 이름. 표에서는 대상 이름을 넣는다(`<target> quota 사용량`). */
  label?: string;
  className?: string;
}) {
  const registry = useOpsStatusRegistry();
  const level = quotaLevel(quota, exhausted);
  if (!quota || level === "unknown") {
    return (
      <span data-slot="ops-quota" data-level={exhausted ? "exhausted" : "unknown"} className={cn("inline-flex items-center gap-2 text-muted-foreground", className)}>
        —{exhausted && <OpsFlagBadges flags={["quota_exhausted"]} />}
      </span>
    );
  }
  const flag = level === "normal" ? null : registry.get("flag", "quota_" + level);
  const tone = flag?.tone ?? "info";
  const percent = Math.min(100, Math.max(0, (quota.used / quota.limit) * 100));
  const text = `${numberFormat.format(quota.used)} / ${numberFormat.format(quota.limit)} (${Math.floor((quota.used / quota.limit) * 100)}%)`;
  return (
    <span data-slot="ops-quota" data-level={level} data-tone={tone} className={cn("grid min-w-40 gap-1 text-xs", className)}>
      <meter className="sr-only" aria-label={label} min={0} max={quota.limit} value={Math.min(quota.used, quota.limit)}
        aria-valuetext={text}>{text}</meter>
      <span aria-hidden="true" className="relative block h-1.5 w-full overflow-hidden rounded-full bg-muted">
        <span data-slot="ops-quota-fill" className={cn("absolute inset-y-0 left-0 rounded-full", QUOTA_BAR_CLASS[tone])} style={{ width: `${percent}%` }} />
      </span>
      <span className="flex flex-wrap items-center gap-1.5">
        <span className="tabular-nums" aria-hidden="true">{text}</span>
        {level === "exhausted" && <OpsFlagBadges flags={["quota_exhausted"]} />}
        {level === "near" && <span data-slot="ops-quota-near" className={STATUS_TEXT[tone]}>{flag?.label}</span>}
        {quota.resets_at && <span className="text-muted-foreground">초기화 <KstTime value={quota.resets_at} relative /></span>}
      </span>
    </span>
  );
}

// 좁은 화면에서는 열 제목을 셀 안에도 표시한다. CSS를 가져오지 않으면 빈 표식이고,
// 보조 기술은 중복 안내 없이 원래의 th[scope=col]을 읽는다.
function labeledCells<T extends object>(columns: ColumnDef<T>[], render: (row: T, id: string) => React.ReactNode) {
  const labels = new Map(columns.map(({ id, header }) => [id, typeof header === "string" ? header : undefined]));
  return (row: T, id: string) => (
    <>
      <span aria-hidden="true" data-call-field={id} data-label={labels.get(id)} />
      {render(row, id)}
    </>
  );
}

const TARGET_COLUMNS: ColumnDef<OpsOutboundTargetStats>[] = [
  { id: "target", header: "대상", meta: { headerClassName: "ops-call-target" } },
  { id: "calls", header: "호출", meta: { align: "right" } },
  { id: "error_rate", header: "오류율", meta: { align: "right" } },
  { id: "p95", header: "p95 지연", meta: { align: "right" } },
  { id: "quota", header: "quota", meta: { headerClassName: "ops-call-quota" } },
  { id: "last", header: "마지막 호출" },
];

export type OutboundTargetTableProps = {
  targets: readonly OpsOutboundTargetStats[];
  /** 대상 행을 고르면(예: 그 대상의 호출 목록으로) 부른다. */
  onSelectTarget?: (target: string) => void;
  selectedTarget?: string | null;
  isLoading?: boolean;
  className?: string;
};

export function OutboundTargetTable({ targets, onSelectTarget, selectedTarget, isLoading, className }: OutboundTargetTableProps) {
  const renderCell = (row: OpsOutboundTargetStats, id: string): React.ReactNode => {
    switch (id) {
      case "target":
        return onSelectTarget
          ? <Button type="button" variant="link" size="xs" className="h-auto px-0 font-mono max-md:min-h-11" aria-pressed={row.target === selectedTarget}
              onClick={() => onSelectTarget(row.target)}>{row.target}</Button>
          : <span className="font-mono">{row.target}</span>;
      case "calls": return <span className="tabular-nums">{numberFormat.format(row.calls)}</span>;
      case "error_rate":
        return <span className="tabular-nums" data-errors={row.errors} title={`오류 ${numberFormat.format(row.errors)}건`}>{formatErrorRate(row.errors, row.calls)}</span>;
      case "p95": return <span className="tabular-nums">{formatDurationMs(row.p95_ms)}</span>;
      case "quota": return <QuotaBar quota={row.quota} exhausted={row.quota_exhausted ?? false} label={`${row.target} quota 사용량`} />;
      case "last": return <KstTime value={row.last_call_at} relative />;
      default: return null;
    }
  };
  return (
    <VirtualTable columns={TARGET_COLUMNS} data={[...targets]} getRowId={(row) => row.target} renderCell={labeledCells(TARGET_COLUMNS, renderCell)}
      isLoading={isLoading && targets.length === 0} ariaLabel="상위 API별 아웃바운드 집계" tableSlot="ops-outbound-target-table"
      containerClassName={className} emptyMessage="집계할 아웃바운드 호출이 없습니다."
      rowProps={(row) => ({ "data-target": row.target, "data-selected": row.target === selectedTarget || undefined } as React.ComponentProps<"tr">)} />
  );
}

/** 호출 결과 칸: HTTP 상태 배지, 응답이 없으면 예외 형식. */
function CallStatus({ call }: { call: OpsCallRecord }) {
  const registry = useOpsStatusRegistry();
  if (call.status === null || call.status === undefined) {
    const missing = registry.get("call", "no_response");
    return (
      <span data-slot="ops-call-no-response" className="inline-flex flex-wrap items-center gap-1 text-xs">
        <span className={STATUS_TEXT[missing.tone]}>{missing.label}</span>
        {call.error_class && <span className="font-mono text-muted-foreground">{call.error_class}</span>}
      </span>
    );
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      <OpsHttpStatusBadge status={call.status} />
      {call.result_code && <span className="font-mono text-xs text-muted-foreground" title="결과 코드">{call.result_code}</span>}
    </span>
  );
}

const CALL_COLUMNS: ColumnDef<OpsCallRecord>[] = [
  { id: "started", header: "시작" },
  { id: "target", header: "대상·operation" },
  { id: "status", header: "결과" },
  { id: "duration", header: "소요", meta: { align: "right" } },
  { id: "attempt", header: "시도", meta: { align: "right" } },
  { id: "request", header: "요청" },
  { id: "run", header: "실행" },
  { id: "detail", header: "상세" },
];

export type OutboundCallTableProps = OpsExplorerLinks & {
  calls: readonly OpsCallRecord[];
  /** 호출 행 상세(`GET {ops}/calls/{call_id}`)를 앱이 따로 보일 때. 없으면 `callHref`·JSON 보기만. */
  onOpenCall?: (call: OpsCallRecord) => void;
  isLoading?: boolean;
  className?: string;
};

export function OutboundCallTable({ calls, onOpenCall, isLoading, requestHref, runHref, callHref, className }: OutboundCallTableProps) {
  const renderCell = (row: OpsCallRecord, id: string): React.ReactNode => {
    switch (id) {
      case "started": return <KstTime value={row.started_at} relative />;
      case "target":
        return (
          <span className="grid text-xs">
            <span className="font-mono font-medium">{row.target}</span>
            <span className="font-mono text-muted-foreground">{row.method}{row.operation ? ` ${row.operation}` : ""}</span>
          </span>
        );
      case "status": return <CallStatus call={row} />;
      case "duration": return <span className="tabular-nums">{formatDurationMs(row.duration_ms)}</span>;
      case "attempt": return <span className="tabular-nums">{row.attempt ?? 1}</span>;
      case "request": return <OpsRefLink id={row.request_id} href={requestHref} />;
      case "run": return <OpsRefLink id={row.run_id} href={runHref} />;
      case "detail":
        return (
          <span className="inline-flex items-center gap-1">
            {onOpenCall
              ? <Button type="button" variant="ghost" size="xs" className="max-md:min-h-11 pointer-coarse:min-h-11" aria-label={`호출 ${row.call_id} 상세`} onClick={() => onOpenCall(row)}>상세</Button>
              : callHref && <OpsRefLink id={row.call_id} href={callHref} label="상세" className="inline-flex min-h-6 items-center px-2 max-md:min-h-11 pointer-coarse:min-h-11" ariaLabel={`호출 ${row.call_id} 상세`} />}
            <OpsRecordJsonButton value={row} title={`호출 ${row.call_id} JSON 보기`} />
          </span>
        );
      default: return null;
    }
  };
  return (
    <VirtualTable columns={CALL_COLUMNS} data={[...calls]} getRowId={(row) => row.call_id} renderCell={renderCell}
      isLoading={isLoading && calls.length === 0} ariaLabel="아웃바운드 호출" tableSlot="ops-outbound-call-table"
      containerClassName={className} emptyMessage="조건에 맞는 호출이 없습니다."
      rowProps={(row) => ({ "data-status": row.status ?? undefined } as React.ComponentProps<"tr">)} />
  );
}

const INBOUND_COLUMNS: ColumnDef<OpsInboundRequestRecord>[] = [
  { id: "at", header: "시각" },
  { id: "route", header: "경로", meta: { headerClassName: "ops-call-route" } },
  { id: "status", header: "상태" },
  { id: "duration", header: "소요", meta: { align: "right" } },
  { id: "actor", header: "사용자" },
  { id: "error", header: "오류 코드" },
  { id: "request", header: "요청", meta: { headerClassName: "ops-call-request" } },
  { id: "json", header: "JSON", meta: { headerClassName: "ops-call-json" } },
];

export type InboundRequestTableProps = Pick<OpsExplorerLinks, "requestHref"> & {
  requests: readonly OpsInboundRequestRecord[];
  isLoading?: boolean;
  className?: string;
};

export function InboundRequestTable({ requests, isLoading, requestHref, className }: InboundRequestTableProps) {
  const renderCell = (row: OpsInboundRequestRecord, id: string): React.ReactNode => {
    switch (id) {
      case "at": return <KstTime value={row.at} relative />;
      case "route": return <span className="font-mono text-xs">{row.method} {row.route}</span>;
      case "status": return <OpsHttpStatusBadge status={row.status} />;
      case "duration": return <span className="tabular-nums">{formatDurationMs(row.duration_ms)}</span>;
      case "actor": return <span className="font-mono text-xs">{row.actor ?? "—"}</span>;
      case "error": return <span className="font-mono text-xs">{row.error_code ?? "—"}</span>;
      case "request": return <OpsRefLink id={row.request_id} href={requestHref} />;
      case "json": return <OpsRecordJsonButton value={row} title={`요청 ${row.request_id} JSON 보기`} />;
      default: return null;
    }
  };
  return (
    <VirtualTable columns={INBOUND_COLUMNS} data={[...requests]} getRowId={(row) => row.request_log_id} renderCell={labeledCells(INBOUND_COLUMNS, renderCell)}
      isLoading={isLoading && requests.length === 0} ariaLabel="인바운드 요청" tableSlot="ops-inbound-request-table"
      containerClassName={className} emptyMessage="기록된 인바운드 요청이 없습니다."
      rowProps={(row) => ({ "data-status": row.status } as React.ComponentProps<"tr">)} />
  );
}

export type OpsCallsQuery = { target: string | null };

export type CallExplorerTab = "outbound" | "calls" | "inbound" | "dependencies";

export type CallExplorerProps = OpsExplorerLinks & {
  /** `GET {ops}/calls/outbound`. */
  fetchOutbound: (signal: AbortSignal) => Promise<{ data: OpsOutboundCallsData; sources?: readonly OpsSourceStatus[] | null }>;
  /** 아웃바운드 호출 한 건씩(keyset). 없으면 탭을 그리지 않는다. */
  fetchCalls?: (request: OpsPageRequest & { filters: OpsCallsQuery }, signal: AbortSignal) => Promise<OpsPage<OpsCallRecord>>;
  /** `GET {ops}/calls/inbound`(keyset). 없으면 탭을 그리지 않는다. */
  fetchInbound?: (request: OpsPageRequest & { filters: Record<string, never> }, signal: AbortSignal) => Promise<OpsPage<OpsInboundRequestRecord>>;
  /** 의존성 상태(`GET {ops}/dependencies` + `dependency.health`로 앱이 유지). 없으면 탭을 그리지 않는다. */
  dependencies?: readonly OpsDependencyStatus[];
  onOpenCall?: (call: OpsCallRecord) => void;
  /**
   * 바뀌면 열린 목록을 다시 읽는다(reset·무효화). `call.outbound`는 대상·분마다 오므로 이벤트마다 바꾸지 말고
   * 앱이 묶어서(예: 1분에 한 번) 바꾼다 — 바뀔 때마다 보던 쪽을 다시 읽는다.
   */
  refreshKey?: unknown;
  pageSize?: number;
  defaultTab?: CallExplorerTab;
  className?: string;
};

const NO_FILTERS: Record<string, never> = {};

function OutboundSection({ fetchOutbound, refreshKey, onSelectTarget, selectedTarget }: Pick<CallExplorerProps, "fetchOutbound" | "refreshKey"> & {
  onSelectTarget?: (target: string) => void;
  selectedTarget: string | null;
}) {
  const [attempt, setAttempt] = React.useState(0);
  const [state, setState] = React.useState<{ status: "loading" | "ready" | "error"; data: OpsOutboundCallsData | null; sources: readonly OpsSourceStatus[] | null; requestId?: string | null }>(
    { status: "loading", data: null, sources: null });
  const load = React.useEffectEvent((signal: AbortSignal) => fetchOutbound(signal));
  React.useEffect(() => {
    const controller = new AbortController();
    setState((prev) => ({ ...prev, status: "loading" }));
    load(controller.signal).then(
      (result) => { if (!controller.signal.aborted) setState({ status: "ready", data: result.data, sources: result.sources ?? null }); },
      (error: unknown) => { if (!controller.signal.aborted) setState((prev) => ({ ...prev, status: "error", requestId: thrownRequestId(error) })); },
    );
    return () => controller.abort();
  }, [attempt, refreshKey]);
  const targets = state.data?.targets ?? [];
  return (
    <div className="grid gap-2" data-call-view="outbound">
      {state.data && (
        <p data-slot="ops-outbound-window" className="text-xs text-muted-foreground">
          집계 구간 <KstTime value={state.data.window_from} /> ~ <KstTime value={state.data.window_to} />
        </p>
      )}
      <OpsSourcesStrip sources={state.sources} />
      {state.status === "error" && <OpsListError message={withRequestId("아웃바운드 집계를 불러오지 못했습니다.", state.requestId)} onRetry={() => setAttempt((n) => n + 1)} />}
      {(state.status !== "error" || targets.length > 0) && (
        <OutboundTargetTable targets={targets} isLoading={state.status === "loading"} onSelectTarget={onSelectTarget}
          selectedTarget={selectedTarget} />
      )}
    </div>
  );
}

function CallsSection({ fetchCalls, target, onClearTarget, pageSize, refreshKey, ...rest }: OpsExplorerLinks & {
  fetchCalls: NonNullable<CallExplorerProps["fetchCalls"]>;
  target: string | null;
  onClearTarget: () => void;
  pageSize?: number;
  refreshKey?: unknown;
  onOpenCall?: (call: OpsCallRecord) => void;
}) {
  const filters = React.useMemo(() => ({ target }), [target]);
  const list = useOpsCursorList(fetchCalls, filters, { filterKey: JSON.stringify(filters), pageSize, refreshKey });
  return (
    <div className="grid gap-2">
      {target && (
        <p className="flex items-center gap-2 text-sm" data-slot="ops-calls-target">
          대상 <span className="font-mono">{target}</span>
          <Button type="button" size="xs" variant="outline" onClick={onClearTarget}>대상 필터 해제</Button>
        </p>
      )}
      <OpsSourcesStrip sources={list.sources} />
      {list.status === "error" && <OpsListError message={withRequestId("호출 목록을 불러오지 못했습니다.", list.requestId)} onRetry={list.reload} />}
      {(list.status !== "error" || list.items.length > 0) && (
        <OutboundCallTable calls={list.items} isLoading={list.status === "loading"} {...rest} />
      )}
      <CursorPager hasPrev={list.cursor !== null} nextCursor={list.nextCursor} onFirst={list.goFirst} onNext={list.goNext}
        pageSize={list.pageSize} onPageSize={list.setPageSize} />
    </div>
  );
}

function InboundSection({ fetchInbound, pageSize, refreshKey, requestHref }: {
  fetchInbound: NonNullable<CallExplorerProps["fetchInbound"]>;
  pageSize?: number;
  refreshKey?: unknown;
  requestHref?: OpsExplorerLinks["requestHref"];
}) {
  const list = useOpsCursorList(fetchInbound, NO_FILTERS, { filterKey: "", pageSize, refreshKey });
  return (
    <div className="grid gap-2" data-call-view="inbound">
      <OpsSourcesStrip sources={list.sources} />
      {list.status === "error" && <OpsListError message={withRequestId("인바운드 요청을 불러오지 못했습니다.", list.requestId)} onRetry={list.reload} />}
      {(list.status !== "error" || list.items.length > 0) && (
        <InboundRequestTable requests={list.items} isLoading={list.status === "loading"} requestHref={requestHref} />
      )}
      <CursorPager hasPrev={list.cursor !== null} nextCursor={list.nextCursor} onFirst={list.goFirst} onNext={list.goNext}
        pageSize={list.pageSize} onPageSize={list.setPageSize} />
    </div>
  );
}

const TAB_LABELS: Readonly<Record<CallExplorerTab, string>> = {
  outbound: "상위 API별",
  calls: "아웃바운드 호출",
  inbound: "인바운드 요청",
  dependencies: "의존성 상태",
};

/** API 호출 화면(§3.2). 앱이 주는 조회 함수가 있는 탭만 그린다. 집계 행의 대상을 고르면 호출 탭으로 옮긴다. */
export function CallExplorer({ fetchOutbound, fetchCalls, fetchInbound, dependencies, onOpenCall, refreshKey, pageSize,
  defaultTab = "outbound", requestHref, runHref, callHref, className }: CallExplorerProps) {
  const tabs = (["outbound", "calls", "inbound", "dependencies"] as const).filter((tab) =>
    tab === "outbound" || (tab === "calls" && fetchCalls) || (tab === "inbound" && fetchInbound) || (tab === "dependencies" && dependencies));
  const [tab, setTab] = React.useState<CallExplorerTab>(tabs.includes(defaultTab) ? defaultTab : "outbound");
  const [target, setTarget] = React.useState<string | null>(null);
  // 한 번 연 탭은 계속 붙여 둔다(탭을 오가도 cursor·행이 남는다). 열지 않은 탭은 읽지 않는다.
  const [visited, setVisited] = React.useState<ReadonlySet<CallExplorerTab>>(() => new Set([tab]));
  const open = (next: CallExplorerTab) => {
    setTab(next);
    setVisited((prev) => (prev.has(next) ? prev : new Set([...prev, next])));
  };
  const links = { requestHref, runHref, callHref };
  const panel = "data-[state=inactive]:hidden";
  return (
    <section data-slot="ops-call-explorer" aria-label="API 호출" className={cn("grid gap-3", className)}>
      <Tabs value={tab} onValueChange={(value) => open(value as CallExplorerTab)}>
        <TabsList aria-label="API 호출 보기">
          {tabs.map((name) => <TabsTrigger key={name} value={name} data-slot="ops-call-tab">{TAB_LABELS[name]}</TabsTrigger>)}
        </TabsList>
        <TabsContent value="outbound" forceMount className={panel}>
          {visited.has("outbound") && <OutboundSection fetchOutbound={fetchOutbound} refreshKey={refreshKey} selectedTarget={target}
            onSelectTarget={fetchCalls ? (next) => { setTarget(next); open("calls"); } : undefined} />}
        </TabsContent>
        {fetchCalls && visited.has("calls") && (
          <TabsContent value="calls" forceMount className={panel}>
            <CallsSection fetchCalls={fetchCalls} target={target} onClearTarget={() => setTarget(null)} pageSize={pageSize}
              refreshKey={refreshKey} onOpenCall={onOpenCall} {...links} />
          </TabsContent>
        )}
        {fetchInbound && visited.has("inbound") && (
          <TabsContent value="inbound" forceMount className={panel}>
            <InboundSection fetchInbound={fetchInbound} pageSize={pageSize} refreshKey={refreshKey} requestHref={requestHref} />
          </TabsContent>
        )}
        {dependencies && visited.has("dependencies") && (
          <TabsContent value="dependencies" forceMount className={panel}>
            <DependencyHealthList items={dependencies} />
          </TabsContent>
        )}
      </Tabs>
    </section>
  );
}
