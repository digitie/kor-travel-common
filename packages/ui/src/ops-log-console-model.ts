// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { OpsEnvelope, OpsLogListData, OpsTimelineData, OpsTimelineItem, OpsLogRecord } from "./ops-contract.js";
import type { OpsExplorerLinks } from "./ops-explorer-parts.js";
import type { OpsLogSource, OpsLogLevel } from "./ops-explorer-model.js";
import { redactText, redactValue } from "./ops-redaction.js";
import { formatKst, toKstDate } from "./ops-time-format.js";

export type OpsLogQuery = {
  source: "all" | OpsLogSource;
  minutes: number;
  page_size: number;
  q?: string;
  min_level?: OpsLogLevel;
  cursor?: string;
};
/** 집계는 기간·수준·검색을 적용한 뒤 원천을 선택하기 전의 값이다. */
export type OpsConsoleLogs = OpsLogListData & {
  first_cursor?: string | null;
  counts?: Partial<Record<OpsLogQuery["source"], number>> | null;
};
/** 한 요청을 대표하는 HTTP 기록이 명확할 때만 제공한다. */
export type OpsConsoleTimeline = OpsTimelineData & {
  http?: { method: string; route: string; status: number; duration_ms: number } | null;
};
export type OpsTimelineLinks = OpsExplorerLinks & {
  /** 앱·종류별 경로를 직접 판정한다. 지정한 경우 반환값이 없어도 기본 경로로 대체하지 않는다. */
  refHref?: (item: OpsTimelineItem) => string | null | undefined;
};

export function timelineRefHref(item: OpsTimelineItem, links?: OpsTimelineLinks) {
  if (links?.refHref) return links.refHref(item);
  switch (item.kind) {
    case "request": return links?.requestHref?.(item.ref);
    case "call": return links?.callHref?.(item.ref);
    case "run_event": return links?.runHref?.(item.ref);
  }
}

export type OpsLogConsoleProps = {
  links?: OpsTimelineLinks;
  loadLogs: (query: OpsLogQuery, signal: AbortSignal) => Promise<OpsEnvelope<OpsConsoleLogs>>;
  loadTimeline: (requestId: string, signal: AbortSignal) => Promise<OpsEnvelope<OpsConsoleTimeline>>;
  initialRequestId?: string;
  requestNote?: string;
  /** 전 원천의 표본 범위와 한도 초과 시 앱이 허용하는 검색 범위. */
  scopeNote?: string;
  searchLimitNote?: string;
};

export function logClock(value: string) {
  const at = toKstDate(value);
  const kst = formatKst(at);
  return at && kst ? kst.slice(11) + "." + String(at.getMilliseconds()).padStart(3, "0") : "—";
}

/** 서버에서 가린 로그에 표시·복사 전 공통 가림 규칙을 한 번 더 적용한다. */
export function safeRecord(r: OpsLogRecord): OpsLogRecord {
  return {
    at: r.at,
    level: r.level,
    source: r.source,
    app: r.app,
    log_id: r.log_id,
    request_id: r.request_id,
    run_id: r.run_id,
    message: redactText(r.message),
    actor: r.actor && redactText(r.actor),
    logger: r.logger && redactText(r.logger),
    event: r.event && redactText(r.event),
    detail: redactValue(r.detail) as OpsLogRecord["detail"],
  };
}
