// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import * as React from "react";
import { useBackDismiss } from "./back-dismiss.js";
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
import { useTypedBeforeReady } from "./typed-before-ready.js";
import { useOpsQuery } from "./ops-query.js";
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
import { ErrorText } from "./request-id-note.js";
import { thrownRequestId, withRequestId } from "./request-id.js";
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
  const key = JSON.stringify(query);
  const result = useOpsQuery(key, async signal => {
    const { data, meta } = await load(query, signal);
    return { meta, data: { ...data, items: data.items.map(safeRecord) } };
  }, { delayMs: query.q && !query.cursor ? 280 : 0 });
  if (result.loading) return undefined;
  const { error } = result;
  const limited = !!error && typeof error === "object" && "code" in error && error.code === "LOG_SEARCH_LIMIT";
  return { response: result.data ?? null, limited, requestId: thrownRequestId(error), retry: result.retry };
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

function Sheet({ children, close }: { children: React.ReactNode; close: () => void }) {
  const ref = React.useRef<HTMLDialogElement>(null);
  useBackDismiss({ open: true, onDismiss: close });
  React.useLayoutEffect(() => {
    const dialog = ref.current!;
    const opener = document.activeElement;
    dialog.showModal();
    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label="선택 로그 상세"
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      {children}
    </dialog>
  );
}

export function OpsLogConsole({
  loadLogs,
  loadTimeline,
  links,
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
  function applyFilters(change: (query: OpsLogQuery) => OpsLogQuery) {
    show(false);
    // 필터 변경·초기화로 목록이 짧아져도 스크롤이 당겨지지 않도록
    // 화면 하단까지의 높이만 유지한다. 이전 행과 집계는 즉시 폐기한다.
    const bounds = window.scrollY > 0 ? root.current?.getBoundingClientRect() : undefined;
    const minHeight = bounds && Math.min(bounds.height, Math.ceil(window.innerHeight - bounds.top));
    if (JSON.stringify(change(query)) === JSON.stringify(query)) current?.retry();
    // 화면이 준비되기 전에 여러 칸을 바꿨으면 이어서 불린다. 앞 상태에서 만들어야 먼저 바꾼 것이 남는다.
    set((state) => ({ query: change(state.query), previous: [], minHeight }));
  }
  function update(change: Partial<OpsLogQuery>) {
    applyFilters((query) => ({ ...query, ...change, cursor: undefined }));
  }
  function reset() {
    applyFilters(() => ({ ...first }));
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
      links={links}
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
          requestId={current?.requestId}
          searchLimitNote={searchLimitNote}
          chosen={chosen}
          previous={previous}
          pick={pick}
          retry={() => current?.retry()}
          reset={reset}
          turn={turn}
        />
        {narrow ? (
          opened && <Sheet close={() => show(false)}>{inspect(() => show(false))}</Sheet>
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
  const onSearch = (e: React.ChangeEvent<HTMLInputElement>) => update({ q: e.target.value || undefined });
  useTypedBeforeReady(input, query.q ?? "", onSearch);
  const minutes = React.useRef<HTMLSelectElement>(null);
  const onMinutes = (e: React.ChangeEvent<HTMLSelectElement>) => update({ minutes: Number(e.target.value) });
  useTypedBeforeReady(minutes, query.minutes, onMinutes);
  const level = React.useRef<HTMLSelectElement>(null);
  const onLevel = (e: React.ChangeEvent<HTMLSelectElement>) => update({ min_level: OPS_LOG_LEVELS.find((l) => l === e.target.value) });
  useTypedBeforeReady(level, query.min_level ?? "", onLevel);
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
            onChange={onSearch}
          />
          <kbd aria-hidden={Boolean(query.q)}>Ctrl /</kbd>
          {query.q && (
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
          )}
        </div>
        <label>
          <Clock3 />
          <select
            ref={minutes}
            aria-label="조회 기간"
            value={query.minutes}
            onChange={onMinutes}
          >
            <option value="15">최근 15분</option>
            <option value="60">최근 1시간</option>
            <option value="1440">최근 24시간</option>
          </select>
        </label>
        <label>
          <SlidersHorizontal />
          <select
            ref={level}
            aria-label="최소 로그 수준"
            value={query.min_level ?? ""}
            onChange={onLevel}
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
          요청 번호로 타임라인 열기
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
  requestId,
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
  requestId?: string | null;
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
          {limited ? searchLimitMessage(searchLimitNote) : <ErrorText>{withRequestId("로그를 불러오지 못했습니다.", requestId)}</ErrorText>}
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
                <span>요청 번호</span>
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

function searchLimitMessage(note?: string) {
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
            : searchLimitMessage(searchLimitNote)}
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
