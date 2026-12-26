// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 로그 화면(`LogExplorer`, 설계 §3.2 로그·§4.8·§5.4 `log.tail`·§5.6·§10).
// - 탭: `source=system|run|audit|request`. 필터: `min_level`·`q`. 목록은 keyset cursor(앱이 `fetchPage` 주입, 최신순).
// - 실시간 tail: 앱이 `useOpsLive`의 `log.tail` 이벤트를 `createOpsLogTailFeed()`로 넘긴다. 첫 쪽에서만 맨 위에 끼운다.
//   스냅샷을 읽는 중에 온 줄은 모아 두었다가 스냅샷이 오면 합친다 — `seq`와 스냅샷 `liveCursor`가 있으면
//   `seq <= liveCursor`(스냅샷에 이미 든 줄)를 버리고, 항상 `log_id`로도 중복을 거른다(§5.6 빈틈 없음).
//   일시정지 중에는 끼우지 않고 대기 건수만 보이며 재개하면 한 번에 넣는다. 보존 상한을 넘어 버린 줄이 있으면
//   그 사실과 "처음부터 다시 읽기"를 보인다(실시간 줄과 스냅샷 사이가 비었기 때문이다).
// - 메시지는 React text로만 그린다(HTML 해석 없음, §10 로그 주입). 행 JSON은 `JsonModal`이 한 번 더 가린다.
// - 실시간 줄은 도착(원장 commit) 순서로 맨 위에 쌓는다. `at`으로 다시 정렬하지 않는다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { OpsLevelBadge, OpsLiveBadge } from "./ops-badges.js";
import type { OpsLogRecord } from "./ops-contract.gen.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { OpsRecordJsonButton } from "./ops-json.js";
import { OpsListError, OpsRefLink, OpsSourcesStrip, useOpsCursorList, type OpsCursorListState, type OpsExplorerLinks,
  type OpsPage, type OpsPageLoaded, type OpsPageRequest } from "./ops-explorer-parts.js";
import { OPS_LOG_LEVELS, OPS_LOG_LIVE_MAX_ROWS, OPS_LOG_SOURCE_LABELS, OPS_LOG_SOURCES, compareSeq, isOpsLogLevel, isOpsLogSource,
  matchesLogFilters, type OpsLiveLogLine, type OpsLogFilters, type OpsLogLiveFeed, type OpsLogSource } from "./ops-explorer-model.js";
import { FilterBar, type FilterValues } from "./ops-filter-bar.js";
import { OPS_STATUS_TABLE, type OpsLiveState } from "./ops-status.js";
import { KstTime } from "./ops-time.js";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs.js";
import { cn } from "./utils.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { withRequestId } from "./request-id.js";

export type OpsLogPageRequest = OpsPageRequest & { filters: OpsLogFilters };

/** 첫 쪽 스냅샷을 받을 때마다 부른다. 앱은 `liveCursor`·`ledgerId`로 `log.tail`을 (다시) 구독한다(§5.6·§5.9). */
export type OpsLogSnapshot = { filters: OpsLogFilters; liveCursor: string | null; ledgerId: string | null };

export type LogExplorerProps = OpsExplorerLinks & {
  /** `GET {ops}/logs?source=&min_level=&q=&cursor=&page_size=`. 목록은 최신순이어야 한다. */
  fetchPage: (request: OpsLogPageRequest, signal: AbortSignal) => Promise<OpsPage<OpsLogRecord>>;
  /** 보일 탭(앱이 제공하는 원천). 기본은 네 개 전부. */
  sources?: readonly OpsLogSource[];
  /** 제어형 필터(URL 동기화 등). 주지 않으면 내부 상태를 쓴다. */
  filters?: OpsLogFilters;
  onFiltersChange?: (filters: OpsLogFilters) => void;
  defaultFilters?: Partial<OpsLogFilters>;
  /** 실시간 tail 공급원(`createOpsLogTailFeed`). 없으면 tail 칸을 그리지 않는다. */
  live?: OpsLogLiveFeed;
  /** 첫 쪽 스냅샷의 원장 위치. 구독 filter는 `logTailFilter(snapshot.filters)`. */
  onSnapshot?: (snapshot: OpsLogSnapshot) => void;
  /** 연결 상태 배지(`useOpsLive().state`)와 마지막 갱신 시각. */
  liveState?: OpsLiveState;
  lastEventAt?: number | null;
  /** 바뀌면 지금 쪽을 다시 읽는다(실시간 reset·무효화). */
  refreshKey?: unknown;
  pageSize?: number;
  /** 보존할 실시간 줄 수. 기본 500. 일시정지 중에는 보던 줄과 별도로 대기 줄도 이만큼 둔다(재개 때 합을 이 수로 맞춘다). */
  maxLiveRows?: number;
  /** 검색어 입력 뒤 조회까지 기다리는 시간. 기본 300ms(검색어를 지우면 바로 읽는다). */
  searchDebounceMs?: number;
  className?: string;
};

function useDebounced(value: string, delayMs: number): string {
  const [debounced, setDebounced] = React.useState(value);
  // 지운 값은 바로 쓰고 저장값도 비운다 — 지운 뒤 다시 입력할 때 옛 검색어가 되살아나지 않게(렌더 중 상태 맞춤).
  if (value === "" && debounced !== "") setDebounced("");
  React.useEffect(() => {
    if (delayMs <= 0 || value === "") return;
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return delayMs <= 0 || value === "" ? value : debounced;
}

const LEVEL_OPTIONS = OPS_LOG_LEVELS.map((level) => ({ value: level, label: `${OPS_STATUS_TABLE.log_level[level]?.label ?? level} 이상` }));

const COLUMNS: ColumnDef<OpsLogRecord>[] = [
  { id: "at", header: "시각" },
  { id: "level", header: "수준" },
  { id: "origin", header: "위치" },
  { id: "message", header: "메시지", meta: { wrap: true, className: "min-w-52" } },
  { id: "request", header: "요청" },
  { id: "run", header: "실행" },
  { id: "json", header: "JSON" },
];

/**
 * 한 스냅샷(generation) 기준의 실시간 상태. 줄 배열은 모두 최신순. 스냅샷 경계(`phase`·`liveCursor`·`ids`)도
 * 여기에 둔다 — 실시간 줄을 끼울지 모을지는 커밋된 렌더가 아니라 이 상태로 판정한다(렌더 사이에 온 줄 유실 방지).
 */
type LiveState = {
  gen: number;
  filterKey: string | null;
  phase: "loading" | "ready";
  liveCursor: string | null;
  ids: ReadonlySet<string>;
  rows: OpsLogRecord[];
  pending: OpsLogRecord[];
  loading: OpsLiveLogLine[];
  /** 읽는 중 보존 상한을 넘어 버린 줄의 seq·id(스냅샷이 오면 스냅샷에 든 줄은 생략으로 세지 않는다). */
  droppedLoading: Array<{ seq: string | null; id: string }>;
  /** `droppedLoading` 상한(= 보존 상한)을 넘어 판정 없이 생략으로 세는 수(조회 오류가 길어질 때 메모리 유계). */
  droppedExtra: number;
  omitted: number;
};

const NO_IDS: ReadonlySet<string> = new Set();

const emptyLive = (gen: number): LiveState => ({
  gen, filterKey: null, phase: "loading", liveCursor: null, ids: NO_IDS, rows: [], pending: [], loading: [], droppedLoading: [], droppedExtra: 0, omitted: 0,
});

/** 스냅샷에 이미 든 줄인가: seq를 비교할 수 있으면 `seq ≤ liveCursor`, 아니면 스냅샷 `log_id`. */
function coveredBySnapshot(seq: string | null, id: string, liveCursor: string | null, ids: ReadonlySet<string>): boolean {
  const order = compareSeq(seq, liveCursor);
  return ids.has(id) || (order !== null && order <= 0);
}

/**
 * 보존 상한을 넘으면 버리고 버린 수를 센다. 일시정지 중에는 보던 줄(`rows`)을 건드리지 않고 대기 줄만 상한까지
 * 남긴다(오래된 대기 줄부터 버림). 흐르는 중에는 실시간 줄 + 대기 줄 합을 상한으로 맞춘다(오래된 쪽부터).
 */
function capLive(state: LiveState, max: number, paused: boolean): LiveState {
  if (paused) {
    const over = state.pending.length - max;
    return over > 0 ? { ...state, pending: state.pending.slice(0, max), omitted: state.omitted + over } : state;
  }
  let over = state.rows.length + state.pending.length - max;
  if (over <= 0) return state;
  const omitted = state.omitted + over;
  const trim = (rows: OpsLogRecord[]) => {
    const drop = Math.min(over, rows.length);
    over -= drop;
    return drop ? rows.slice(0, rows.length - drop) : rows;
  };
  const rows = trim(state.rows);
  return { ...state, rows, pending: trim(state.pending), omitted };
}

type LogTailOptions = {
  filterKey: string;
  live: OpsLogLiveFeed | undefined;
  max: number;
  onSnapshot: LogExplorerProps["onSnapshot"];
};

type LogTail = {
  paused: boolean;
  pause: () => void;
  resume: () => void;
  live: LiveState;
  onLoaded: (loaded: OpsPageLoaded<OpsLogRecord>) => void;
};

const LOG_FRAME_MS = 100;

function appendLine(prev: LiveState, line: OpsLiveLogLine, max: number, paused: boolean): LiveState {
  const id = line.record.log_id;
  if (prev.rows.some((row) => row.log_id === id) || prev.pending.some((row) => row.log_id === id)
    || prev.loading.some((item) => item.record.log_id === id)) return prev;
  if (prev.phase === "loading") {
    const next = [line, ...prev.loading];
    if (next.length <= max) return { ...prev, loading: next };
    const dropped = [...prev.droppedLoading, ...next.slice(max).map((item) => ({ seq: item.seq, id: item.record.log_id }))];
    const extra = Math.max(0, dropped.length - max);
    return { ...prev, loading: next.slice(0, max), droppedLoading: extra ? dropped.slice(extra) : dropped,
      droppedExtra: prev.droppedExtra + extra };
  }
  if (coveredBySnapshot(line.seq, id, prev.liveCursor, prev.ids)) return prev;
  return capLive(paused ? { ...prev, pending: [line.record, ...prev.pending] } : { ...prev, rows: [line.record, ...prev.rows] },
    max, paused);
}

/** 실시간 tail 상태. 스냅샷 응답 콜백(`onLoaded`)에서 스냅샷 경계를 세우고 읽는 중에 모은 줄을 합친다. */
function useLogTail(list: OpsCursorListState<OpsLogRecord, OpsLogFilters>, { live, max, onSnapshot, filterKey }: LogTailOptions): LogTail {
  const [shown, setShown] = React.useState(() => ({ feed: live, paused: false, state: emptyLive(0) }));
  // 수신 즉시 중복과 보존 상한을 적용한다. 타이머가 지연돼도 별도 이벤트 큐는 쌓이지 않는다.
  const latest = React.useRef(shown);
  const timer = React.useRef<ReturnType<typeof setTimeout> | null>(null);

  function cancelFrame() {
    if (timer.current !== null) clearTimeout(timer.current);
    timer.current = null;
  }

  function publishFrame() {
    const frame = latest.current;
    setShown(frame);
    timer.current = setTimeout(() => {
      timer.current = null;
      if (latest.current !== frame && frame.state.gen === list.currentRequest().generation) publishFrame();
    }, LOG_FRAME_MS);
  }

  const accept = React.useEffectEvent((line: OpsLiveLogLine) => {
    if (latest.current.feed !== live) return;
    const request = list.currentRequest();
    if (request.cursor !== null || !request.filters || !matchesLogFilters(line.record, request.filters)) return;
    const { state, paused } = latest.current;
    const prev = state.gen === request.generation ? state : emptyLive(request.generation);
    const next = appendLine(prev, line, max, paused);
    if (next === prev) return;
    latest.current = { feed: live, paused, state: next };
    // 첫 줄은 바로 표시한다. 조회 중인 줄은 스냅샷과 합칠 때만 화면에 반영한다.
    if (next.phase === "ready" && timer.current === null) publishFrame();
  });

  React.useEffect(() => {
    if (latest.current.feed !== live) {
      // 공급원만 교체한 경우 현재 목록의 중복 판정 기준만 유지한다.
      const { gen, phase, liveCursor, ids, filterKey } = latest.current.state;
      latest.current = { feed: live, paused: false, state: { ...emptyLive(gen), phase, liveCursor, ids, filterKey } };
      setShown(latest.current);
    }
    let active = true;
    const unsubscribe = live?.subscribe((line) => { if (active) accept(line); });
    return () => {
      active = false;
      cancelFrame();
      unsubscribe?.();
    };
  }, [live]);

  // 스냅샷 응답 직후(커밋 전) 경계를 세운다. 이전 타이머가 새 첫 줄의 표시를 늦추지 않게 한다.
  const onLoaded = ({ page, cursor, generation }: OpsPageLoaded<OpsLogRecord>) => {
    if (cursor !== null) return;
    cancelFrame();
    const ids: ReadonlySet<string> = new Set(page.items.map((row) => row.log_id));
    const liveCursor = page.liveCursor ?? null;
    const { state, paused } = latest.current;
    const prev = state.gen === generation ? state : emptyLive(generation);
    const fresh = prev.loading.filter(({ record, seq }) => !coveredBySnapshot(seq, record.log_id, liveCursor, ids)).map(({ record }) => record);
    const lost = prev.droppedLoading.filter(({ seq, id }) => !coveredBySnapshot(seq, id, liveCursor, ids)).length;
    const ready: LiveState = {
      ...prev, phase: "ready", filterKey, liveCursor, ids, loading: [], droppedLoading: [], droppedExtra: 0,
      omitted: prev.omitted + lost + prev.droppedExtra,
      ...(paused ? { pending: [...prev.pending, ...fresh] } : { rows: [...prev.rows, ...fresh] }),
    };
    latest.current = { feed: live, paused, state: capLive(ready, max, paused) };
    setShown(latest.current);
    onSnapshot?.({ filters: list.currentRequest().filters ?? { source: "system" }, liveCursor, ledgerId: page.ledgerId ?? null });
  };

  // 클릭 전까지 받은 줄은 즉시 확정한다. 재개할 때는 아직 화면에 세지 않은 대기 줄도 함께 옮긴다.
  const changePause = (paused: boolean) => {
    cancelFrame();
    const { generation } = list.currentRequest();
    const prev = latest.current.state.gen === generation ? latest.current.state : emptyLive(generation);
    const state = paused ? prev : capLive({ ...prev, rows: [...prev.pending, ...prev.rows], pending: [] }, max, false);
    latest.current = { feed: live, paused, state };
    setShown(latest.current);
  };

  // 필터가 바뀐 첫 렌더에서는 아직 이전 조회의 generation일 수 있다.
  const liveNow = shown.feed === live && shown.state.gen === list.generation && shown.state.filterKey === filterKey && list.cursor === null
    ? shown.state : emptyLive(list.generation);
  return { paused: shown.feed === live && shown.paused, pause: () => changePause(true), resume: () => changePause(false), live: liveNow, onLoaded };
}

function renderLogCell(row: OpsLogRecord, id: string, links: OpsExplorerLinks): React.ReactNode {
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
      return <span data-slot="ops-log-message" className="font-mono text-xs whitespace-pre-wrap wrap-anywhere">{row.message}</span>;
    case "request": return <OpsRefLink id={row.request_id} href={links.requestHref} />;
    case "run": return <OpsRefLink id={row.run_id} href={links.runHref} />;
    case "json": return <OpsRecordJsonButton value={row} title={`로그 ${row.log_id} JSON 보기`} />;
    default: return null;
  }
}

function logTailStatus(tail: LogTail, onFirstPage: boolean, state?: OpsLiveState) {
  if (!onFirstPage) return "첫 쪽에서만 실시간 줄을 더합니다.";
  if (tail.paused) return "일시정지됨";
  if (tail.live.phase === "loading") return "실시간 로그 대기 중";
  if (state === "polling") return "주기적으로 로그 조회 중";
  return state && state !== "live" ? "실시간 수신 대기 중" : "실시간 수신 중";
}

function LogTailBar({ tail, onFirstPage, state }: { tail: LogTail; onFirstPage: boolean; state?: OpsLiveState }) {
  const mode = logTailStatus(tail, onFirstPage, state);
  return (
    <div data-slot="ops-log-tail" data-paused={tail.paused || undefined} className="flex flex-wrap items-center gap-2 text-sm">
      {tail.paused
        ? <Button type="button" size="sm" variant="outline" onClick={tail.resume}>실시간 재개</Button>
        : <Button type="button" size="sm" variant="outline" onClick={tail.pause}>일시정지</Button>}
      {/* 상태 전환만 알린다. 대기 건수는 줄마다 바뀌어 live region 밖에 둔다. */}
      <span role="status" aria-live="polite" data-slot="ops-log-tail-status" className="text-muted-foreground">{mode}</span>
      {tail.paused && onFirstPage && (
        <span data-slot="ops-log-tail-pending" className="text-muted-foreground">새 로그 {tail.live.pending.length}건 대기</span>
      )}
    </div>
  );
}

function LogOmittedNote({ omitted, max, onReload }: { omitted: number; max: number; onReload: () => void }) {
  if (omitted <= 0) return null;
  return (
    <div role="note" data-slot="ops-log-tail-omitted" className="flex flex-wrap items-center gap-2 text-sm text-kt-warning">
      실시간 줄이 보존 상한({max}건)을 넘어 {omitted}건을 생략했습니다. 보이는 줄 사이에 빠진 줄이 있습니다.
      <Button type="button" size="xs" variant="outline" onClick={onReload}>처음부터 다시 읽기</Button>
    </div>
  );
}

function filtersFromBar(source: OpsLogSource, values: FilterValues): OpsLogFilters {
  const next: OpsLogFilters = { source };
  if (isOpsLogLevel(values.min_level)) next.min_level = values.min_level;
  if (typeof values.q === "string" && values.q) next.q = values.q;
  return next;
}

function useEffectiveLogFilters(filters: OpsLogFilters, searchDebounceMs: number): OpsLogFilters {
  const debouncedQ = useDebounced(filters.q?.trim() ?? "", searchDebounceMs);
  return React.useMemo<OpsLogFilters>(() => {
    const value: OpsLogFilters = { source: filters.source };
    if (filters.min_level) value.min_level = filters.min_level;
    if (debouncedQ) value.q = debouncedQ;
    return value;
  }, [filters.source, filters.min_level, debouncedQ]);
}

function LogSourceTabs({ sources, value, onChange, badge, children }: {
  sources: readonly OpsLogSource[];
  value: OpsLogSource;
  onChange: (source: OpsLogSource) => void;
  badge: React.ReactNode;
  children: React.ReactNode;
}) {
  if (sources.length <= 1) {
    return <>{badge && <div className="flex flex-wrap items-center gap-3">{badge}</div>}{children}</>;
  }
  return (
    <Tabs value={value} onValueChange={(next) => { if (isOpsLogSource(next)) onChange(next); }} className="grid gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <TabsList aria-label="로그 원천">
          {sources.map((source) => (
            <TabsTrigger key={source} value={source} data-slot="ops-log-source-tab">{OPS_LOG_SOURCE_LABELS[source]}</TabsTrigger>
          ))}
        </TabsList>
        {badge}
      </div>
      <TabsContent value={value} data-slot="ops-log-panel">{children}</TabsContent>
    </Tabs>
  );
}

export function LogExplorer({ fetchPage, sources = OPS_LOG_SOURCES, filters: controlled, onFiltersChange, defaultFilters, live,
  onSnapshot, liveState, lastEventAt, refreshKey, pageSize, maxLiveRows = OPS_LOG_LIVE_MAX_ROWS, searchDebounceMs = 300, requestHref,
  runHref, className }: LogExplorerProps) {
  const [internal, setInternal] = React.useState<OpsLogFilters>(() => ({ source: sources[0] ?? "system", ...defaultFilters }));
  const filters = controlled ?? internal;
  const setFilters = (next: OpsLogFilters) => {
    if (!controlled) setInternal(next);
    onFiltersChange?.(next);
  };
  const effective = useEffectiveLogFilters(filters, searchDebounceMs);
  const max = Math.max(1, maxLiveRows);
  // onLoaded는 응답 뒤(렌더가 끝난 뒤)에만 불려 아래 `tail`을 읽는다. hook이 마지막 렌더의 콜백을 부른다.
  const filterKey = JSON.stringify(effective);
  const list = useOpsCursorList(fetchPage, effective, {
    filterKey, pageSize, refreshKey, onLoaded: (loaded) => tail.onLoaded(loaded),
  });
  const tail = useLogTail(list, { live, max, onSnapshot, filterKey });
  const onFirstPage = list.cursor === null;
  const rows = React.useMemo(() => (tail.live.rows.length ? [...tail.live.rows, ...list.items] : [...list.items]), [tail.live.rows, list.items]);
  const links = { requestHref, runHref };

  return (
    <section data-slot="ops-log-explorer" aria-label="로그" className={cn("grid gap-3", className)}>
      <LogSourceTabs sources={sources} value={filters.source} onChange={(source) => setFilters({ ...filters, source })}
        badge={liveState && <OpsLiveBadge state={liveState} lastUpdatedAt={lastEventAt ?? null} className="ml-auto" />}>
        <div className="grid gap-3">
          <FilterBar label="로그 필터" values={{ min_level: filters.min_level ?? "", q: filters.q ?? "" }}
            onChange={(values) => setFilters(filtersFromBar(filters.source, values))} onReset={() => setFilters({ source: filters.source })}
            fields={[
              { kind: "select", name: "min_level", label: "최소 수준", options: LEVEL_OPTIONS, allLabel: "모든 수준" },
              { kind: "text", name: "q", label: "검색", placeholder: "메시지·이벤트·logger" },
            ]} />
          {live && <LogTailBar tail={tail} onFirstPage={onFirstPage} state={liveState} />}
          <LogOmittedNote omitted={tail.live.omitted} max={max} onReload={list.reload} />
          <OpsSourcesStrip sources={list.sources} />
          {list.status === "error" && <OpsListError message={withRequestId("로그를 불러오지 못했습니다.", list.requestId)} onRetry={list.reload} />}
          <VirtualTable columns={COLUMNS} data={rows} getRowId={(row) => row.log_id} renderCell={(row, id) => renderLogCell(row, id, links)}
            isLoading={list.status === "loading" && rows.length === 0} ariaLabel="로그 표" tableSlot="ops-log-table"
            rowProps={(row) => ({ "data-level": row.level } as React.ComponentProps<"tr">)}
            emptyMessage={list.status === "error" ? "표시할 로그가 없습니다." : "조건에 맞는 로그가 없습니다."} />
          <CursorPager hasPrev={!onFirstPage} nextCursor={list.nextCursor} onFirst={list.goFirst} onNext={list.goNext}
            pageSize={list.pageSize} onPageSize={list.setPageSize} />
        </div>
      </LogSourceTabs>
    </section>
  );
}
