// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@d9ab353f228cb193eb636380b06662a03349454d packages/kor-travel-map-admin/frontend/src/app/ops/logs/console.ts (GPL-3.0-or-later)
// Derived-From: Map의 publicLog, sample, createLogReader
// Modified: 2026-12-14 — 공개 열 가림과 원천별 표본 병합, 첫 쪽 복귀 및 선택적 재사용을 공용화했다.
import type { OpsEnvelope, OpsLogListData, OpsLogRecord, OpsMeta, OpsSourceStatus } from "./ops-contract.js";
import { isOpsLogLevel, isOpsLogSource, isPartialSources, matchesLogFilters } from "./ops-explorer-model.js";
import { isOpsAccessDenied } from "./ops-live-client.js";
import { projectOpsLog } from "./ops-log-adapter.js";
import type { OpsLogConsoleProps, OpsLogQuery } from "./ops-log-console-model.js";
import { redactRequestId, redactText } from "./ops-redaction.js";
import { toKstDate } from "./ops-time-format.js";

type StoredSource = Exclude<OpsLogRecord["source"], "run">;
const stored: StoredSource[] = ["system", "audit", "request"];
const sampleSize = 100;

type ReadSource = (
  filters: { source: StoredSource; min_level?: OpsLogQuery["min_level"]; page_size: number },
  signal: AbortSignal,
) => Promise<OpsEnvelope<OpsLogListData>>;

function sourcesFor(source: OpsLogQuery["source"]): StoredSource[] {
  if (source === "all") return stored;
  return [source === "run" ? "system" : source];
}

// 가려야 할 값은 검색·연결에 쓸 수 있는 ID가 아니다.
function publicId(value: string | null | undefined, redact = redactText) {
  return value && redact(value) !== value ? null : value;
}

/** 검색 전과 실시간 표시 전에 같은 공개 열만 남긴다. */
export function projectOpsSampleLog(record: OpsLogRecord): OpsLogRecord {
  const row = projectOpsLog(record);
  return {
    ...row,
    message: redactText(row.message),
    logger: row.logger && redactText(row.logger),
    event: row.event && redactText(row.event),
    request_id: publicId(row.request_id, redactRequestId),
    run_id: publicId(row.run_id),
  };
}

async function sample(read: ReadSource, query: OpsLogQuery, signal: AbortSignal) {
  const sources = sourcesFor(query.source);
  const min_level = query.min_level;
  // 검색을 서버에 넘기면 가리기 전의 값으로 후보가 바뀐다. 원천마다 첫 쪽만 읽는다.
  const pages = await Promise.all(sources.map(async (source) => {
    try {
      return await read({ source, min_level, page_size: sampleSize }, signal);
    } catch (error) {
      signal.throwIfAborted();
      if (isOpsAccessDenied(error) || (error instanceof Error && error.name === "AbortError")) throw error;
      return null;
    }
  }));
  signal.throwIfAborted();
  const received = Date.now();
  const rows: OpsLogRecord[] = [];
  const statuses: OpsSourceStatus[] = [];
  let meta: OpsMeta | undefined;
  for (const [index, page] of pages.entries()) {
    const name = sources[index]!;
    if (!page) {
      statuses.push({ name, status: "unavailable", checked_at: new Date(received).toISOString() });
      continue;
    }
    meta ??= page.meta;
    statuses.push(...(page.meta.sources ?? []));
    if (!Array.isArray(page.data.items) || page.data.items.length > sampleSize) {
      throw new Error("로그 표본 크기를 확인하세요.");
    }
    for (const row of page.data.items) {
      if (row.source === name) rows.push(projectOpsSampleLog(row));
    }
  }
  if (!meta) throw new Error("로그 원천 조회 실패");
  const anchor = toKstDate(meta.generated_at ?? received);
  if (!anchor) throw new Error("로그 조회 시각을 확인하세요.");
  rows.sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  return {
    rows, sources: new Set(sources), min_level, received, anchor: anchor.getTime(),
    meta: { ...meta, sources: statuses },
  };
}

type Sample = Awaited<ReturnType<typeof sample>>;

function reusable(snapshot: Sample, query: OpsLogQuery, reuseMs: number) {
  const age = Date.now() - snapshot.received;
  return Number.isFinite(reuseMs) && age >= 0 && age < reuseMs &&
    snapshot.min_level === query.min_level && !isPartialSources(snapshot.meta.sources) &&
    sourcesFor(query.source).every((source) => snapshot.sources.has(source));
}

function pageOf(snapshot: Sample, query: OpsLogQuery) {
  const since = snapshot.anchor - query.minutes * 60_000;
  const items = snapshot.rows.filter((row) => {
    if (query.source === "run") {
      if (row.source !== "system" || !row.run_id) return false;
    } else if (query.source !== "all" && query.source !== row.source) return false;
    return Date.parse(row.at) >= since && matchesLogFilters(row, {
      source: row.source, min_level: query.min_level, q: query.q,
    });
  });
  const start = Number(query.cursor ?? 0);
  if (!Number.isSafeInteger(start) || start < 0 || start % query.page_size !== 0 ||
      (query.cursor != null && String(start) !== query.cursor) || (start > 0 && start >= items.length)) {
    throw new Error("로그 조회 위치가 올바르지 않습니다.");
  }
  const end = start + query.page_size;
  // 단일 원천의 전체 건수와 서명 커서는 병합 표본의 페이지에 적용할 수 없다.
  return {
    data: { items: items.slice(start, end), first_cursor: "0" },
    meta: {
      ...snapshot.meta,
      page: { page_size: query.page_size, next_cursor: end < items.length ? String(end) : null },
    },
  };
}

/** 세션 경계 안에서 화면마다 새로 만든다. 원천별 서버 페이지와 실시간 연결은 별도로 읽는다. */
export function createOpsSampleLogReader(
  read: ReadSource,
  { reuseMs = 0 }: { reuseMs?: number } = {},
): OpsLogConsoleProps["loadLogs"] {
  let snapshot: Sample | undefined;
  let previous: string | undefined;
  let generation = 0;
  return async (query, signal) => {
    signal.throwIfAborted();
    if (!Number.isSafeInteger(query.page_size) || query.page_size <= 0 ||
        !Number.isSafeInteger(query.minutes) || query.minutes <= 0 ||
        (query.q != null && typeof query.q !== "string") ||
        (query.source !== "all" && !isOpsLogSource(query.source)) ||
        (query.min_level != null && !isOpsLogLevel(query.min_level))) {
      throw new Error("로그 조회 조건을 확인하세요.");
    }
    const key = JSON.stringify([query.source, query.minutes, query.min_level, query.q, query.page_size]);
    if (query.cursor == null) {
      const current = ++generation;
      // 같은 조건을 다시 요청하면 새로고침이다. 부분 응답은 다음 조회에 재사용하지 않는다.
      if (!snapshot || key === previous || !reusable(snapshot, query, reuseMs)) {
        snapshot = undefined;
        const fresh = await sample(read, query, signal);
        signal.throwIfAborted();
        if (generation !== current) throw new DOMException("새 로그 조회가 시작됐습니다.", "AbortError");
        snapshot = fresh;
      }
      previous = key;
    }
    if (!snapshot || previous !== key) throw new Error("로그 조회 기준이 변경됐습니다.");
    return pageOf(snapshot, query);
  };
}
