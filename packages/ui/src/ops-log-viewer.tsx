// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 로그 화면(`LogExplorer`, 설계 §3.2 로그·§4.8·§5.4 `log.tail`·§10).
// - 탭: `source=system|run|audit|request`. 필터: `min_level`·`q`. 목록은 keyset cursor(앱이 `fetchPage` 주입).
// - 실시간 tail: 앱이 `useOpsLive`의 `log.tail` 이벤트를 `createOpsLogTailFeed()`로 넘긴다. 첫 쪽에서만 맨 위에
//   끼우고(목록은 최신순), 일시정지 중에는 끼우지 않고 대기 건수만 센다. 재개하면 대기분을 한 번에 넣는다.
// - 메시지는 React text로만 그린다(HTML 해석 없음, §10 로그 주입). 행 JSON은 `JsonModal`이 한 번 더 가린다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { OpsLevelBadge, OpsLiveBadge } from "./ops-badges.js";
import type { LiveEvent, LogRecord } from "./ops-contract.gen.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { OpsJsonButton, OpsListError, OpsRefLink, OpsSourcesStrip, useOpsCursorList, type OpsExplorerLinks, type OpsPage,
  type OpsPageRequest } from "./ops-explorer-parts.js";
import { FilterBar, type FilterValues } from "./ops-filter-bar.js";
import { OPS_STATUS_TABLE, type OpsLiveState } from "./ops-status.js";
import { KstTime } from "./ops-time.js";
import { Tabs, TabsList, TabsTrigger } from "./tabs.js";
import { cn } from "./utils.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";

export type OpsLogSource = LogRecord["source"];
export type OpsLogLevel = LogRecord["level"];

export const OPS_LOG_SOURCES: readonly OpsLogSource[] = ["system", "run", "audit", "request"];
export const OPS_LOG_LEVELS: readonly OpsLogLevel[] = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];

/** 로그 탭 라벨. */
export const OPS_LOG_SOURCE_LABELS: Readonly<Record<OpsLogSource, string>> = {
  system: "시스템",
  run: "실행",
  audit: "감사",
  request: "요청",
};

/** 실시간으로 받아 보존하는 줄 수 기본값(넘치면 오래된 줄부터 버린다). */
export const OPS_LOG_LIVE_MAX_ROWS = 500;

export type OpsLogFilters = { source: OpsLogSource; min_level?: OpsLogLevel; q?: string };

export type OpsLogPageRequest = OpsPageRequest & { filters: OpsLogFilters };

/** 실시간 줄 공급원. `subscribe`는 해제 함수를 돌려준다. */
export type OpsLogLiveFeed = {
  subscribe: (listener: (record: LogRecord) => void) => () => void;
};

const LEVEL_RANK: Readonly<Record<OpsLogLevel, number>> = { DEBUG: 10, INFO: 20, WARNING: 30, ERROR: 40, CRITICAL: 50 };

function isLevel(value: unknown): value is OpsLogLevel {
  return typeof value === "string" && Object.hasOwn(LEVEL_RANK, value);
}

function isSource(value: unknown): value is OpsLogSource {
  return typeof value === "string" && (OPS_LOG_SOURCES as readonly string[]).includes(value);
}

const optionalText = (value: unknown): string | null => (typeof value === "string" ? value : null);

/** `log.tail` 이벤트 `data` → `LogRecord`. 모양이 맞지 않으면 null(그리지 않는다). */
export function logRecordFromLiveEvent(event: Pick<LiveEvent, "data">): LogRecord | null {
  const data = event.data;
  if (!data || typeof data !== "object") return null;
  const { log_id, source, level, at, message } = data as Record<string, unknown>;
  if (typeof log_id !== "string" || !log_id || !isSource(source) || !isLevel(level) || typeof at !== "string" || typeof message !== "string") return null;
  const detail = (data as Record<string, unknown>).detail;
  return {
    log_id, source, level, at, message,
    app: optionalText(data.app),
    logger: optionalText(data.logger),
    event: optionalText(data.event),
    request_id: optionalText(data.request_id),
    run_id: optionalText(data.run_id),
    actor: optionalText(data.actor),
    detail: detail && typeof detail === "object" && !Array.isArray(detail) ? (detail as Record<string, unknown>) : null,
  };
}

/**
 * `useOpsLive`의 `onEvent`와 `LogExplorer`를 잇는 공급원. `push(event)`는 `log.tail`이 아닌 이벤트·모양이 틀린
 * 이벤트를 무시한다. 공급원 하나를 화면 수명 동안 유지한다(`React.useState(() => createOpsLogTailFeed())`).
 */
export function createOpsLogTailFeed(): OpsLogLiveFeed & { push: (event: LiveEvent) => void } {
  const listeners = new Set<(record: LogRecord) => void>();
  return {
    subscribe(listener) {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    push(event) {
      if (event.topic !== "log.tail") return;
      const record = logRecordFromLiveEvent(event);
      if (!record) return;
      for (const listener of listeners) listener(record);
    },
  };
}

/** `log.tail` 구독 filter(§5.4 허용 키 `source`·`min_level`). */
export function logTailFilter(filters: Pick<OpsLogFilters, "source" | "min_level">): Record<string, string> {
  const filter: Record<string, string> = { source: filters.source };
  if (filters.min_level) filter.min_level = filters.min_level;
  return filter;
}

/**
 * 실시간 줄이 지금 필터에 맞는가. `q`는 message·event·logger 부분 문자열(대소문자 무시)로 근사한다 —
 * 서버 검색과 다를 수 있어, 정확한 결과는 첫 쪽을 다시 읽어 얻는다.
 */
export function matchesLogFilters(record: LogRecord, filters: OpsLogFilters): boolean {
  if (record.source !== filters.source) return false;
  if (filters.min_level && LEVEL_RANK[record.level] < LEVEL_RANK[filters.min_level]) return false;
  const q = filters.q?.trim().toLocaleLowerCase("ko-KR");
  if (!q) return true;
  return [record.message, record.event, record.logger].some((text) => text?.toLocaleLowerCase("ko-KR").includes(q));
}

export type LogExplorerProps = OpsExplorerLinks & {
  /** `GET {ops}/logs?source=&min_level=&q=&cursor=&page_size=`. 목록은 최신순이어야 한다. */
  fetchPage: (request: OpsLogPageRequest, signal: AbortSignal) => Promise<OpsPage<LogRecord>>;
  /** 보일 탭(앱이 제공하는 원천). 기본은 네 개 전부. */
  sources?: readonly OpsLogSource[];
  /** 제어형 필터(URL 동기화 등). 주지 않으면 내부 상태를 쓴다. */
  filters?: OpsLogFilters;
  onFiltersChange?: (filters: OpsLogFilters) => void;
  defaultFilters?: Partial<OpsLogFilters>;
  /** 실시간 tail 공급원(`createOpsLogTailFeed`). 없으면 tail 칸을 그리지 않는다. */
  live?: OpsLogLiveFeed;
  /** 연결 상태 배지(`useOpsLive().state`)와 마지막 갱신 시각. */
  liveState?: OpsLiveState;
  lastEventAt?: number | null;
  /** 바뀌면 지금 쪽을 다시 읽는다(실시간 reset·무효화). */
  refreshKey?: unknown;
  pageSize?: number;
  /** 보존할 실시간 줄 수(일시정지 대기분 포함). 기본 500. */
  maxLiveRows?: number;
  /** 검색어 입력 뒤 조회까지 기다리는 시간. 기본 300ms. */
  searchDebounceMs?: number;
  className?: string;
};

function useDebounced<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = React.useState(value);
  React.useEffect(() => {
    if (delayMs <= 0) { setDebounced(value); return; }
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return delayMs <= 0 ? value : debounced;
}

const LEVEL_OPTIONS = OPS_LOG_LEVELS.map((level) => ({ value: level, label: `${OPS_STATUS_TABLE.log_level[level]?.label ?? level} 이상` }));

const COLUMNS: ColumnDef<LogRecord>[] = [
  { id: "at", header: "시각" },
  { id: "level", header: "수준" },
  { id: "origin", header: "위치" },
  { id: "message", header: "메시지", meta: { wrap: true } },
  { id: "request", header: "요청" },
  { id: "run", header: "실행" },
  { id: "json", header: "JSON" },
];

type LiveState = { rows: LogRecord[]; pending: LogRecord[]; dropped: number };

const EMPTY_LIVE: LiveState = { rows: [], pending: [], dropped: 0 };

function keepNewest(rows: LogRecord[], max: number): { kept: LogRecord[]; dropped: number } {
  return rows.length <= max ? { kept: rows, dropped: 0 } : { kept: rows.slice(0, max), dropped: rows.length - max };
}

export function LogExplorer({ fetchPage, sources = OPS_LOG_SOURCES, filters: controlled, onFiltersChange, defaultFilters, live,
  liveState, lastEventAt, refreshKey, pageSize, maxLiveRows = OPS_LOG_LIVE_MAX_ROWS, searchDebounceMs = 300, requestHref, runHref,
  className }: LogExplorerProps) {
  const firstSource = sources[0] ?? "system";
  const [internal, setInternal] = React.useState<OpsLogFilters>(() => ({ source: firstSource, ...defaultFilters }));
  const filters = controlled ?? internal;
  const setFilters = (next: OpsLogFilters) => {
    if (!controlled) setInternal(next);
    onFiltersChange?.(next);
  };
  const debouncedQ = useDebounced(filters.q ?? "", searchDebounceMs);
  const effective = React.useMemo<OpsLogFilters>(() => {
    const value: OpsLogFilters = { source: filters.source };
    if (filters.min_level) value.min_level = filters.min_level;
    if (debouncedQ.trim()) value.q = debouncedQ.trim();
    return value;
  }, [filters.source, filters.min_level, debouncedQ]);
  const filterKey = JSON.stringify(effective);
  const list = useOpsCursorList(fetchPage, effective, { filterKey, pageSize, refreshKey });

  // 실시간 줄은 필터·쪽·다시 읽기마다 비운다(스냅샷이 다시 기준이 된다).
  const [paused, setPaused] = React.useState(false);
  const [liveRows, setLiveRows] = React.useState<LiveState>(EMPTY_LIVE);
  const onFirstPage = list.cursor === null;
  const resetKey = `${filterKey}|${String(list.cursor)}|${list.status}`;
  React.useEffect(() => { setLiveRows(EMPTY_LIVE); }, [resetKey, refreshKey]);

  const accept = React.useEffectEvent((record: LogRecord) => {
    if (!onFirstPage || list.status !== "ready" || !matchesLogFilters(record, effective)) return;
    setLiveRows((prev) => {
      const seen = (row: LogRecord) => row.log_id === record.log_id;
      if (prev.rows.some(seen) || prev.pending.some(seen) || list.items.some(seen)) return prev;
      if (paused) {
        const { kept, dropped } = keepNewest([record, ...prev.pending], maxLiveRows);
        return { ...prev, pending: kept, dropped: prev.dropped + dropped };
      }
      const { kept } = keepNewest([record, ...prev.rows], maxLiveRows);
      return { ...prev, rows: kept };
    });
  });
  React.useEffect(() => live?.subscribe((record) => accept(record)), [live]);

  const resume = () => {
    setPaused(false);
    setLiveRows((prev) => ({ rows: keepNewest([...prev.pending, ...prev.rows], maxLiveRows).kept, pending: [], dropped: 0 }));
  };

  const rows = React.useMemo(() => (liveRows.rows.length ? [...liveRows.rows, ...list.items] : [...list.items]), [liveRows.rows, list.items]);
  const waiting = liveRows.pending.length + liveRows.dropped;

  const filterValues: FilterValues = { min_level: filters.min_level ?? "", q: filters.q ?? "" };
  const onFilterBar = (values: FilterValues) => {
    const next: OpsLogFilters = { source: filters.source };
    if (isLevel(values.min_level)) next.min_level = values.min_level;
    if (typeof values.q === "string" && values.q) next.q = values.q;
    setFilters(next);
  };

  const renderCell = (row: LogRecord, id: string): React.ReactNode => {
    switch (id) {
      case "at": return <KstTime value={row.at} relative />;
      case "level": return <OpsLevelBadge level={row.level} />;
      case "origin":
        return (
          <span className="grid text-xs">
            {row.app && <span className="font-medium">{row.app}</span>}
            <span className="font-mono text-muted-foreground">{row.logger ?? "—"}</span>
            {row.event && <span className="font-mono">{row.event}</span>}
          </span>
        );
      case "message":
        return <span data-slot="ops-log-message" className="font-mono text-xs whitespace-pre-wrap break-all">{row.message}</span>;
      case "request": return <OpsRefLink id={row.request_id} href={requestHref} />;
      case "run": return <OpsRefLink id={row.run_id} href={runHref} />;
      case "json": return <OpsJsonButton value={row} title={`로그 ${row.log_id} JSON 보기`} />;
      default: return null;
    }
  };

  return (
    <section data-slot="ops-log-explorer" aria-label="로그" className={cn("grid gap-3", className)}>
      <div className="flex flex-wrap items-center gap-3">
        {sources.length > 1 && (
          <Tabs value={filters.source} onValueChange={(value) => { if (isSource(value)) setFilters({ ...filters, source: value }); }}>
            <TabsList aria-label="로그 원천">
              {sources.map((source) => (
                <TabsTrigger key={source} value={source} data-slot="ops-log-source-tab">{OPS_LOG_SOURCE_LABELS[source]}</TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
        )}
        {liveState && <OpsLiveBadge state={liveState} lastUpdatedAt={lastEventAt ?? null} className="ml-auto" />}
      </div>
      <FilterBar label="로그 필터" values={filterValues} onChange={onFilterBar} onReset={() => setFilters({ source: filters.source })}
        fields={[
          { kind: "select", name: "min_level", label: "최소 수준", options: LEVEL_OPTIONS, allLabel: "모든 수준" },
          { kind: "text", name: "q", label: "검색", placeholder: "메시지·이벤트·logger" },
        ]} />
      {live && (
        <div data-slot="ops-log-tail" data-paused={paused || undefined} className="flex flex-wrap items-center gap-2 text-sm">
          {paused
            ? <Button type="button" size="sm" variant="outline" onClick={resume}>실시간 재개</Button>
            : <Button type="button" size="sm" variant="outline" onClick={() => setPaused(true)}>일시정지</Button>}
          <span role="status" aria-live="polite" data-slot="ops-log-tail-status" className="text-muted-foreground">
            {!onFirstPage
              ? "첫 쪽에서만 실시간 줄을 더합니다."
              : paused
                ? `일시정지됨 · 새 로그 ${waiting}건 대기${liveRows.dropped ? `(최근 ${liveRows.pending.length}건만 보존)` : ""}`
                : "실시간 tail 중"}
          </span>
        </div>
      )}
      <OpsSourcesStrip sources={list.sources} />
      {list.status === "error" && <OpsListError message="로그를 불러오지 못했습니다." onRetry={list.retry} />}
      <VirtualTable columns={COLUMNS} data={rows} getRowId={(row) => row.log_id} renderCell={renderCell}
        isLoading={list.status === "loading" && rows.length === 0} ariaLabel="로그 표" tableSlot="ops-log-table"
        rowProps={(row) => ({ "data-level": row.level } as React.ComponentProps<"tr">)}
        emptyMessage={list.status === "error" ? "표시할 로그가 없습니다." : "조건에 맞는 로그가 없습니다."} />
      <CursorPager hasPrev={!onFirstPage} nextCursor={list.nextCursor} onFirst={list.goFirst} onNext={list.goNext}
        pageSize={list.pageSize} onPageSize={list.setPageSize} />
    </section>
  );
}
