// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { toKstDate } from "./ops-time-format.js";
import type { OpsMeta, OpsLogRecord, OpsTimelineItem } from "./ops-contract.js";
import type { OpsLogConsoleProps, OpsConsoleLogs, OpsConsoleTimeline } from "./ops-log-console-model.js";
import { isOpsLogLevel, isOpsLogSource, isValidRequestId } from "./ops-explorer-model.js";

type Readers = Pick<OpsLogConsoleProps, "loadLogs" | "loadTimeline">;
type Options = {
  /** 최초 페이지도 동일한 스냅샷을 요구하는 소비자만 지정한다. */
  requireFirstCursor?: boolean;
  /** 공개 권한을 서버에서 확인한 경우에만 추가 열을 허용한다. */
  include?: readonly ("actor" | "detail")[];
};
function check(ok: unknown): asserts ok {
  if (!ok) throw new Error("로그 응답 형식이 올바르지 않습니다.");
}
const text = (v: unknown) => typeof v === "string" && v.length > 0;
const instant = (v: unknown) => typeof v === "string" && toKstDate(v) !== null;
const count = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;

function validateMeta(meta: OpsMeta) {
  check(text(meta?.request_id) && count(meta.duration_ms));
  check(meta.generated_at == null || instant(meta.generated_at));
  check(
    meta.sources == null ||
      (Array.isArray(meta.sources) &&
        meta.sources.every(
          (s) =>
            text(s?.name) &&
            instant(s.checked_at) &&
            ["ok", "stale", "unavailable"].includes(s.status) &&
            (s.reason == null || typeof s.reason === "string"),
        )),
  );
  const page = meta.page;
  if (page != null) {
    check(count(page.page_size) && page.page_size > 0);
    check(page.total == null || count(page.total));
    check(page.next_cursor == null || text(page.next_cursor));
  }
}
export function projectOpsLog(row: OpsLogRecord, include?: Options["include"]): OpsLogRecord {
  check(text(row?.log_id) && instant(row.at) && isOpsLogSource(row.source) && isOpsLogLevel(row.level));
  const { log_id, at, source, level, app, logger, event, message, request_id, run_id } = row;
  check(
    typeof message === "string" &&
      [app, logger, event, request_id, run_id].every((v) => v == null || typeof v === "string"),
  );
  const result: OpsLogRecord = { log_id, at, source, level, app, logger, event, message, request_id, run_id };
  if (include?.includes("actor")) {
    check(row.actor == null || typeof row.actor === "string");
    result.actor = row.actor;
  }
  if (include?.includes("detail")) {
    check(row.detail == null || (typeof row.detail === "object" && !Array.isArray(row.detail)));
    result.detail = row.detail;
  }
  return result;
}
function timelineItem(item: OpsTimelineItem, id: string): OpsTimelineItem {
  check(instant(item?.at) && text(item.app) && text(item.ref) && typeof item.summary === "string");
  const { kind, at, app, ref, level, summary } = item;
  check(["request", "log", "call", "action", "run_event"].includes(kind) && (kind !== "request" || ref === id));
  check(level == null || isOpsLogLevel(level));
  return { kind, at, app, ref, level, summary };
}
/** 앱이 인증·경로·표본 범위를 정한다. 취소된 요청과 다른 요청의 응답은 전달하지 않는다. */
export function createOpsLogAdapter(readers: Readers, options: Options = {}): Readers {
  return {
    async loadLogs(query, signal) {
      signal.throwIfAborted();
      check(query.cursor == null || text(query.cursor));
      const { data, meta } = await readers.loadLogs(query, signal);
      signal.throwIfAborted();
      validateMeta(meta);
      check(Array.isArray(data?.items) && data.items.length <= query.page_size);
      const { counts, first_cursor } = data;
      check(first_cursor == null ? !options.requireFirstCursor : text(first_cursor));
      if (meta.page?.next_cursor != null)
        check(meta.page.next_cursor !== query.cursor && meta.page.next_cursor !== first_cursor);
      if (counts != null)
        check(typeof counts === "object" && !Array.isArray(counts) && Object.values(counts).every(count));
      const items = data.items.map((row) => projectOpsLog(row, options.include));
      check(new Set(items.map((r) => r.log_id)).size === items.length);
      return { data: { items, counts, first_cursor } satisfies OpsConsoleLogs, meta };
    },
    async loadTimeline(id, signal) {
      signal.throwIfAborted();
      check(isValidRequestId(id));
      const { data, meta } = await readers.loadTimeline(id, signal);
      signal.throwIfAborted();
      validateMeta(meta);
      check(data?.request_id === id && Array.isArray(data.items));
      const items = data.items.map((item) => timelineItem(item, id));
      const result: OpsConsoleTimeline = { request_id: id, items };
      if (data.http != null) {
        const { method, route, status, duration_ms } = data.http;
        check(text(method) && text(route) && count(status) && count(duration_ms));
        result.http = { method, route, status, duration_ms };
      }
      return { data: result, meta };
    },
  };
}
