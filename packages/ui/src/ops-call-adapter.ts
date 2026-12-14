// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { CallExplorerProps } from "./ops-call-tables.js";
import type { OpsCallRecord, OpsInboundRequestRecord, OpsOutboundTargetStats, OpsSourceStatus } from "./ops-contract.js";
import type { OpsPage, OpsPageRequest } from "./ops-explorer-parts.js";
import { toKstDate } from "./ops-time-format.js";

type Readers = Pick<CallExplorerProps, "fetchOutbound" | "fetchCalls" | "fetchInbound">;
const text = (v: unknown) => typeof v === "string" && v.trim().length > 0 && !/[\r\n]/.test(v);
const time = (v: unknown) => typeof v === "string" && toKstDate(v) !== null;
const count = (v: number) => Number.isSafeInteger(v) && v >= 0;
const statusCode = (v: number) => count(v) && v >= 100 && v <= 599;
function check(ok: unknown): asserts ok {
  if (!ok) throw new Error("호출 응답 형식이 올바르지 않습니다.");
}

function sources(rows?: readonly OpsSourceStatus[] | null) {
  check(rows == null || Array.isArray(rows));
  return rows?.map(({ name, status, reason, checked_at }) => {
    check(text(name) && time(checked_at) && ["ok", "stale", "unavailable"].includes(status));
    check(reason == null || typeof reason === "string");
    return { name, status, reason, checked_at };
  });
}

function aggregate(row: OpsOutboundTargetStats): OpsOutboundTargetStats {
  const { target, calls, errors, p95_ms, last_call_at, quota, quota_exhausted } = row;
  check(text(target) && count(calls) && count(errors) && errors <= calls);
  check((p95_ms == null || count(p95_ms)) && (last_call_at == null || time(last_call_at)));
  check(quota_exhausted == null || typeof quota_exhausted === "boolean");
  if (quota != null) check(count(quota.limit) && count(quota.used) && (quota.resets_at == null || time(quota.resets_at)));
  return { target, calls, errors, p95_ms, last_call_at, quota_exhausted,
    quota: quota && { limit: quota.limit, used: quota.used, resets_at: quota.resets_at } };
}

/** 표·상세·복사 모두 같은 공개 열을 쓴다. 서버의 접근 제어와 가림은 별도로 유지한다. */
export function publicOpsCall(row: OpsCallRecord): OpsCallRecord {
  const { call_id, target, method, status, duration_ms, started_at, ended_at, request_id, run_id,
    error_class, operation, result_code, attempt, direction } = row;
  check(text(call_id) && text(target) && text(method) && time(started_at) && time(ended_at) && count(duration_ms));
  check(direction == null || direction === "outbound");
  check((status == null || statusCode(status)) && (attempt == null || (count(attempt) && attempt > 0)));
  check([request_id, run_id, error_class, operation, result_code].every(v => v == null || typeof v === "string"));
  return { call_id, target, method, status, duration_ms, started_at, ended_at, request_id, run_id,
    error_class, operation, result_code, attempt, direction, url: "[REDACTED]" };
}

function inbound(row: OpsInboundRequestRecord, allowMissingId: boolean): OpsInboundRequestRecord {
  const { request_log_id, request_id, at, method, route, status, duration_ms, error_code } = row;
  check(text(request_log_id) && (text(request_id) || (allowMissingId && request_id === "")) && text(method) && time(at) && typeof route === "string");
  check(statusCode(status) && count(duration_ms) && (error_code == null || typeof error_code === "string"));
  const path = /^\/(?!\/)/.test(route) && !/[\\\p{Cc}]/u.test(route) ? route.split(/[?#]/, 1)[0]! : "—";
  return { request_log_id, request_id, at, method, route: path, status, duration_ms, error_code };
}

function pageReader<Q extends OpsPageRequest, T>(
  read: (query: Q, signal: AbortSignal) => Promise<OpsPage<T>>, project: (row: T) => T, key: (row: T) => string,
) {
  return async (query: Q, signal: AbortSignal): Promise<OpsPage<T>> => {
    signal.throwIfAborted();
    check(count(query.pageSize) && query.pageSize > 0 && (query.cursor === null || text(query.cursor)));
    const page = await read(query, signal);
    signal.throwIfAborted();
    const { nextCursor, liveCursor, ledgerId } = page;
    check(nextCursor == null || (text(nextCursor) && nextCursor !== query.cursor));
    check(Array.isArray(page.items) && page.items.length <= query.pageSize);
    const items = page.items.map(project);
    check(new Set(items.map(key)).size === items.length);
    return { items, nextCursor, sources: sources(page.sources), liveCursor, ledgerId };
  };
}

/** 단독 요청 표도 표준 응답 검증과 공개 열 투영을 거친다. 원천에 식별자가 없는 행은 링크를 만들지 않는다. */
export function createOpsInboundReader(read: NonNullable<Readers["fetchInbound"]>,
  options: { allowMissingRequestId?: boolean } = {}) {
  return pageReader(read, row => inbound(row, options.allowMissingRequestId === true), row => row.request_log_id);
}

/** 경로, 추가 검색 조건과 조회 권한은 앱이 결정한다. 없는 조회 함수는 탭을 만들지 않는다. */
export function createOpsCallAdapter(readers: Readers): Readers {
  return {
    async fetchOutbound(signal) {
      signal.throwIfAborted();
      const result = await readers.fetchOutbound(signal);
      signal.throwIfAborted();
      const { targets, window_from, window_to } = result.data;
      check(time(window_from) && time(window_to) && Date.parse(window_from) <= Date.parse(window_to));
      check(Array.isArray(targets));
      const rows = targets.map(aggregate);
      check(new Set(rows.map(r => r.target)).size === rows.length);
      return { data: { targets: rows, window_from, window_to }, sources: sources(result.sources) };
    },
    fetchInbound: readers.fetchInbound && createOpsInboundReader(readers.fetchInbound),
    fetchCalls: readers.fetchCalls && pageReader(readers.fetchCalls, publicOpsCall, row => row.call_id),
  };
}
