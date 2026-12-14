// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import * as React from "react";
import {
  Search,
  Clock3,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
  X,
  SlidersHorizontal,
  ArrowDown,
  Inbox,
  RefreshCw,
} from "lucide-react";
import { LogInspector, LogLevel } from "./ops-log-inspector.js";
import type { OpsEnvelope, OpsLogRecord } from "./ops-contract.js";
import {
  isPartialSources,
  isValidRequestId,
  OPS_LOG_LEVELS,
  OPS_LOG_SOURCE_LABELS,
  OPS_LOG_SOURCES,
} from "./ops-explorer-model.js";
import { formatKst } from "./ops-time-format.js";
import {
  logClock,
  safeRecord,
  type OpsLogConsoleProps,
  type OpsConsoleLogs,
  type OpsLogQuery,
} from "./ops-log-console-model.js";

const first: OpsLogQuery = { source: "all", minutes: 60, page_size: 9 };
const labels = { all: "전체", ...OPS_LOG_SOURCE_LABELS };
const sources = ["all", ...OPS_LOG_SOURCES] as const;
const media = "(max-width: 1099px)";
function subscribe(callback: () => void) {
  const query = window.matchMedia?.(media);
  query?.addEventListener("change", callback);
  return () => query?.removeEventListener("change", callback);
}
const compact = () => Boolean(window.matchMedia?.(media).matches);
const server = () => false;

type State = {
  query: OpsLogQuery;
  previous: (string | undefined)[];
  selected?: OpsLogRecord;
  lookup?: string;
  minHeight?: number;
};
function useLogs(query: OpsLogQuery, load: OpsLogConsoleProps["loadLogs"]) {
  const [result, receive] = React.useState<{
    load: typeof load;
    query: OpsLogQuery;
    response: OpsEnvelope<OpsConsoleLogs> | null;
    limited?: boolean;
  }>();
  React.useEffect(() => {
    const controller = new AbortController();
    async function read() {
      try {
        const { data, meta } = await load(query, controller.signal);
        const response = { meta, data: { ...data, items: data.items.map(safeRecord) } };
        if (!controller.signal.aborted) receive({ load, query, response });
      } catch (error) {
        const limited = !!error && typeof error === "object" && "code" in error && error.code === "LOG_SEARCH_LIMIT";
        if (!controller.signal.aborted) receive({ load, query, response: null, limited });
      }
    }
    const timer = setTimeout(() => void read(), query.q && !query.cursor ? 280 : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, load]);
  return result?.query === query && result.load === load ? result : undefined;
}

function Row({ row, selected, pick, day }: { row: OpsLogRecord; selected: boolean; pick: () => void; day?: string }) {
  const at = formatKst(row.at);
  return (
    <button type="button" data-slot="ops-log-row" className="cols row" aria-pressed={selected} onClick={pick}>
      <time dateTime={row.at}>
        {at && at.slice(0, 10) !== day && <small>{at.slice(5, 10)} </small>}
        {logClock(row.at)}
      </time>
      <LogLevel value={row.level} />
      <span className="message">
        <strong>{row.message || "—"}</strong>
        <small>
          {[OPS_LOG_SOURCE_LABELS[row.source], row.logger ?? row.event, row.run_id && "실행 " + row.run_id.slice(0, 8)]
            .filter(Boolean)
            .join(" · ")}
        </small>
      </span>
      <code title={row.request_id ?? ""}>{row.request_id?.slice(0, 8) || "—"}</code>
      <ChevronRight />
    </button>
  );
}

// 현재 문서에서 상세를 열었다가 세션 재확인으로 닫힌 경우만 기억한다.
// 새 탭·새 문서 또는 다른 페이지에서 남은 기록으로 이동하지 않는다.
let detachedSheet: string | undefined;
function useRestoreList(opened: boolean) {
  React.useEffect(() => {
    if (opened || !detachedSheet || document.visibilityState !== "visible") return;
    const key = detachedSheet;
    detachedSheet = undefined;
    if (history.state?.opsLogSheet === key && history.state.opsLogPage === location.pathname) history.back();
  }, [opened]);
}

function Sheet({ children, close }: { children: (dismiss: () => void) => React.ReactNode; close: () => void }) {
  const dismissed = React.useRef(false);
  function dismiss() {
    dismissed.current = true;
    close();
  }
  const ref = React.useRef<HTMLDialogElement>(null);
  const exit = React.useEffectEvent(close);
  React.useLayoutEffect(() => {
    const dialog = ref.current!;
    const opener = document.activeElement;
    dialog.showModal();
    const key = crypto.randomUUID?.() ?? String(performance.now());
    let mounted = true;
    queueMicrotask(() => {
      if (!mounted) return;
      const state = { ...history.state, opsLogSheet: key, opsLogPage: location.pathname };
      // 세션 재확인으로 사라진 상세를 다시 열면 같은 페이지의 방문 기록을 재사용한다.
      if (detachedSheet && history.state?.opsLogSheet === detachedSheet && history.state.opsLogPage === location.pathname)
        history.replaceState(state, "");
      else history.pushState(state, "");
      detachedSheet = undefined;
    });
    function back() {
      exit();
    }
    window.addEventListener("popstate", back);
    return () => {
      mounted = false;
      window.removeEventListener("popstate", back);
      dialog.close();
      if (history.state?.opsLogSheet === key) {
        if (dismissed.current) history.back();
        else detachedSheet = key;
      }
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label="선택 로그 상세"
      onCancel={(e) => {
        e.preventDefault();
        dismiss();
      }}
    >
      {children(dismiss)}
    </dialog>
  );
}

export function OpsLogConsole({
  loadLogs,
  loadTimeline,
  initialRequestId,
  requestNote,
  scopeNote,
  searchLimitNote,
}: OpsLogConsoleProps) {
  const [state, set] = React.useState<State>(() => ({
    query: { ...first, q: initialRequestId },
    previous: [],
    lookup: isValidRequestId(initialRequestId) ? initialRequestId : undefined,
  }));
  const { query, previous, selected, lookup } = state;

  const root = React.useRef<HTMLElement>(null);
  const list = React.useRef<HTMLDivElement>(null);
  const narrow = React.useSyncExternalStore(subscribe, compact, server);
  const current = useLogs(query, loadLogs);
  const result = current?.response;
  const rows = result?.data.items ?? [];
  const page = result?.meta.page;

  const date = formatKst(result?.meta.generated_at);
  const id = query.q?.trim();
  const chosen = lookup ? undefined : (rows.find((r) => r.log_id === selected?.log_id) ?? rows[0]);
  const key = lookup ?? chosen?.log_id;
  const [opened, show] = React.useState(Boolean(lookup));
  useRestoreList(opened);
  function applyFilters(next: OpsLogQuery) {
    show(false);
    // 필터 변경·초기화로 목록이 짧아져도 스크롤이 당겨지지 않도록
    // 화면 하단까지의 높이만 유지한다. 이전 행과 집계는 즉시 폐기한다.
    const bounds = window.scrollY > 0 ? root.current?.getBoundingClientRect() : undefined;
    const minHeight = bounds && Math.min(bounds.height, Math.ceil(window.innerHeight - bounds.top));
    set({ query: next, previous: [], minHeight });
  }
  function update(change: Partial<OpsLogQuery>) {
    applyFilters({ ...query, ...change, cursor: undefined });
  }
  function reset() {
    applyFilters({ ...first });
  }
  function turn(next: boolean) {
    list.current?.focus({ preventScroll: true });
    const cursor = next ? page?.next_cursor : previous.at(-1);
    set({
      query: { ...query, cursor: cursor ?? undefined },
      previous: next ? [...previous, query.cursor ?? result?.data.first_cursor ?? undefined] : previous.slice(0, -1),
    });
  }
  function pick(row?: OpsLogRecord) {
    set({ ...state, selected: row, lookup: row ? undefined : id });
    show(narrow);
  }
  const inspect = (close?: () => void) => (
    <LogInspector
      key={lookup ? "request-" + lookup : "log-" + key}
      row={chosen}
      requestId={lookup}
      loadTimeline={loadTimeline}
      close={close}
    />
  );
  return (
    <section
      ref={root}
      data-slot="ops-log-console"
      aria-label="로그·요청 타임라인"
      style={{ minHeight: state.minHeight }}
    >
      <div className="title between">
        <h2>로그·요청 타임라인</h2>
        <div className="line">
          <span className="small">
            {date && (
              <>
                <Clock3 />
                {date.slice(5, 16)} KST 기준
              </>
            )}
          </span>
          <button type="button" aria-label="로그 새로고침" className="icon" onClick={() => update({})}>
            <RefreshCw />
          </button>
        </div>
      </div>
      <Filters query={query} result={result} update={update} reset={reset} pick={pick} />
      <LogNotices
        query={query}
        result={result}
        scopeNote={scopeNote}
        requestNote={requestNote}
        searchLimitNote={searchLimitNote}
      />
      <div className="work" ref={list} tabIndex={-1} role="group" aria-label="로그 조회 결과">
        <LogList
          result={result}
          limited={current?.limited}
          searchLimitNote={searchLimitNote}
          chosen={chosen}
          previous={previous}
          pick={pick}
          retry={() => set({ ...state, query: { ...query } })}
          reset={reset}
          turn={turn}
        />
        {narrow ? (
          opened && <Sheet close={() => show(false)}>{inspect}</Sheet>
        ) : (
          <section className="card inspector" aria-label="선택 로그">
            {inspect()}
          </section>
        )}
      </div>
    </section>
  );
}

function Filters({
  query,
  result,
  update,
  reset,
  pick,
}: {
  query: OpsLogQuery;
  result: OpsEnvelope<OpsConsoleLogs> | null | undefined;
  update: (change: Partial<OpsLogQuery>) => void;
  reset: () => void;
  pick: () => void;
}) {
  const input = React.useRef<HTMLInputElement>(null);
  const id = query.q?.trim();
  React.useEffect(() => {
    function focus(e: KeyboardEvent) {
      if (
        e.key === "/" &&
        !e.defaultPrevented &&
        (e.ctrlKey || e.metaKey) &&
        !e.altKey &&
        e.target instanceof HTMLElement &&
        !e.target.closest("input,textarea,select,[contenteditable]") &&
        !document.querySelector("dialog[open],[role=dialog]")
      ) {
        e.preventDefault();
        input.current?.focus();
      }
    }
    window.addEventListener("keydown", focus);
    return () => window.removeEventListener("keydown", focus);
  }, []);
  return (
    <div className="filters card">
      <div className="controls">
        <div className="search">
          <Search />
          <input
            ref={input}
            aria-label="로그 검색"
            maxLength={120}
            placeholder="메시지, 로거, 이벤트, 요청·실행 ID 검색"
            value={query.q ?? ""}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing && isValidRequestId(id)) {
                e.preventDefault();
                pick();
              }
            }}
            onChange={(e) => update({ q: e.target.value || undefined })}
          />
          {query.q ? (
            <button
              type="button"
              className="icon"
              aria-label="검색 지우기"
              onClick={() => {
                update({ q: undefined });
                input.current?.focus();
              }}
            >
              <X />
            </button>
          ) : (
            <kbd>Ctrl /</kbd>
          )}
        </div>
        <label>
          <Clock3 />
          <select
            aria-label="조회 기간"
            value={query.minutes}
            onChange={(e) => update({ minutes: Number(e.target.value) })}
          >
            <option value="15">최근 15분</option>
            <option value="60">최근 1시간</option>
            <option value="1440">최근 24시간</option>
          </select>
        </label>
        <label>
          <SlidersHorizontal />
          <select
            aria-label="최소 로그 수준"
            value={query.min_level ?? ""}
            onChange={(e) => update({ min_level: OPS_LOG_LEVELS.find((level) => level === e.target.value) })}
          >
            <option value="">모든 수준</option>
            {OPS_LOG_LEVELS.map((l) => (
              <option value={l} key={l}>
                {l}
                {l !== "CRITICAL" && " 이상"}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="btn" aria-label="필터 초기화" onClick={reset}>
          <RotateCcw />
          <span>초기화</span>
        </button>
      </div>
      {isValidRequestId(id) && (
        <button type="button" className="btn direct" onClick={() => pick()}>
          요청 ID로 타임라인 열기
        </button>
      )}
      {/* 선택 집계의 자릿수와 줄 수가 바뀌어도 검색 입력은 같은 위치에 둔다. */}
      <div className="tabs" aria-label="로그 원천" role="group">
        {sources.map((name) => {
          const count = result?.data.counts?.[name];
          return (
            <button
              type="button"
              aria-pressed={query.source === name}
              key={name}
              onClick={() => update({ source: name })}
            >
              {labels[name]}
              {count != null && <span>{count.toLocaleString("ko-KR")}</span>}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function LogList({
  limited,
  searchLimitNote,
  result,
  chosen,
  previous,
  pick,
  retry,
  reset,
  turn,
}: {
  result: OpsEnvelope<OpsConsoleLogs> | null | undefined;
  limited?: boolean;
  searchLimitNote?: string;
  chosen?: OpsLogRecord;
  previous: State["previous"];
  pick: (row: OpsLogRecord) => void;
  retry: () => void;
  reset: () => void;
  turn: (next: boolean) => void;
}) {
  const page = result?.meta.page;
  const total = page?.total;
  const rows = result?.data.items ?? [];
  const date = formatKst(result?.meta.generated_at);
  return (
    <section className="card logs" aria-label="로그 목록" aria-busy={result === undefined}>
      <div className="listtop between">
        <div className="line">
          <b>로그 목록</b>
          <span aria-live="polite">
            {result && (total != null ? total.toLocaleString("ko-KR") + "건" : "현재 " + rows.length + "건")}
          </span>
        </div>
        <span className="small">
          <ArrowDown />
          최신순
        </span>
      </div>
      {result === undefined ? (
        <div className="empty" role="status">
          로그를 읽고 있습니다.
        </div>
      ) : result === null ? (
        <div className="empty" role="alert">
          {failureMessage(limited, searchLimitNote)}
          <button type="button" className="btn" onClick={retry}>
            다시 조회
          </button>
        </div>
      ) : (
        <>
          {!rows.length ? (
            <div className="empty">
              <Inbox />
              {emptyMessage(result.meta)}
              <button type="button" className="btn" onClick={reset}>
                조건 지우기
              </button>
            </div>
          ) : (
            <>
              <div className="cols head">
                <span>시각 (KST)</span>
                <span>수준</span>
                <span>메시지</span>
                <span>요청 ID</span>
              </div>
              {rows.map((row) => (
                <Row
                  key={row.log_id}
                  row={row}
                  selected={chosen === row}
                  day={date?.slice(0, 10)}
                  pick={() => pick(row)}
                />
              ))}
            </>
          )}
          <footer className="between">
            <span>현재 {rows.length}건</span>
            <div className="line">
              <button
                type="button"
                className="icon"
                aria-label="이전 페이지"
                disabled={!previous.length}
                onClick={() => turn(false)}
              >
                <ChevronLeft />
              </button>
              <span aria-current="page" className="icon">
                {previous.length + 1}
              </span>
              <button
                type="button"
                className="icon"
                aria-label="다음 페이지"
                disabled={!page?.next_cursor}
                onClick={() => turn(true)}
              >
                <ChevronRight />
              </button>
            </div>
          </footer>
        </>
      )}
    </section>
  );
}

function emptyMessage(meta: OpsEnvelope<OpsConsoleLogs>["meta"]) {
  if (meta.page?.next_cursor && meta.sources?.some(s => s.reason === "LOG_SEARCH_LIMIT")) return "현재 페이지에서 일치하는 항목을 찾지 못했습니다.";
  return isPartialSources(meta.sources)
    ? "현재 받은 기록에서 일치하는 항목을 찾지 못했습니다."
    : "조건에 맞는 기록이 없습니다.";
}

function failureMessage(limited?: boolean, note?: string) {
  if (!limited) return "로그를 불러오지 못했습니다.";
  return note || "검색 한도에 도달했습니다. 기간을 줄이거나 조건을 좁혀 주세요.";
}

function LogNotices({
  query,
  result,
  scopeNote,
  requestNote,
  searchLimitNote,
}: Pick<OpsLogConsoleProps, "scopeNote" | "requestNote" | "searchLimitNote"> & {
  query: OpsLogQuery;
  result?: OpsEnvelope<OpsConsoleLogs> | null;
}) {
  const bounded = result?.meta.sources?.some((s) => s.reason === "LOG_SEARCH_LIMIT");
  const page = result?.meta.page;
  return (
    <>
      {scopeNote && <p className="small source-note">{scopeNote}</p>}
      {requestNote && (query.source === "request" || query.source === "all") && (
        <p className="small source-note">{requestNote}</p>
      )}
      {bounded && (
        <div role="status" className="notice">
          {page?.next_cursor
            ? "검색 한도에 도달했습니다. 다음 페이지에서 검색을 이어갈 수 있습니다."
            : failureMessage(true, searchLimitNote)}
        </div>
      )}
      {isPartialSources(result?.meta.sources?.filter((s) => s.reason !== "LOG_SEARCH_LIMIT")) && (
        <div role="status" className="notice">
          일부 원천에서 최신 기록을 받지 못했습니다.
        </div>
      )}
    </>
  );
}
