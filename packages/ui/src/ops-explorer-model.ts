// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 로그·호출·타임라인 화면의 순수 함수와 상수(설계 §4.8·§5.4·§9.1·§9.3). "use client"가 없어 서버 컴포넌트에서도
// 쓴다(예: 경로 매개변수 `isValidRequestId` 검사). 그리는 부품은 ops-log-viewer·ops-call-tables 등에 있다.
import type { OpsDependencyStatus, OpsLiveEvent, OpsLogRecord, OpsQuotaUsage, OpsSourceStatus, OpsTimelineItem } from "./ops-contract.gen.js";
import { toKstDate } from "./ops-time-format.js";

// 교차 링크 ------------------------------------------------------------------------

// 앱이 만든 주소라도 `javascript:`·`data:` 같은 scheme은 링크로 쓰지 않는다(상대 경로·http(s)만).
const SAFE_HREF = /^(?:\/(?![/\\])|\.{1,2}\/|\?|#|https?:\/\/)/i;

/** 링크로 쓸 수 있는 주소인가. 상대 경로(`/`·`./`·`?`·`#`)와 http(s)만 허용한다. */
export function isSafeOpsHref(href: string | null | undefined): href is string {
  return typeof href === "string" && SAFE_HREF.test(href);
}

/** 원천 하나라도 `ok`가 아니면 결과가 불완전하다(§2.1-3). */
export function isPartialSources(sources: readonly OpsSourceStatus[] | null | undefined): boolean {
  return Boolean(sources?.some((source) => source.status !== "ok"));
}

/** 원장 seq(10진 bigint 문자열) 비교. 둘 중 하나라도 해석할 수 없으면 null. */
export function compareSeq(a: string | null | undefined, b: string | null | undefined): number | null {
  if (!a || !b || !/^\d+$/.test(a) || !/^\d+$/.test(b)) return null;
  const x = BigInt(a);
  const y = BigInt(b);
  return x === y ? 0 : x < y ? -1 : 1;
}

// 요청 ID(§9.1, openapi M4.1) -----------------------------------------------------

const REQUEST_ID = /^(?:[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[47][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}|[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{26})$/;

/**
 * M4.1 요청 ID 형식인가(UUID v4/v7 하이픈 36자 또는 ULID 26자). Python
 * `kortravelcommon.ops.request_id.is_valid_request_id`와 같은 식이다. 앞뒤 공백·줄바꿈은 받지 않는다.
 */
export function isValidRequestId(value: unknown): value is string {
  return typeof value === "string" && REQUEST_ID.test(value);
}

// 로그(§4.8·§5.4 `log.tail`) -------------------------------------------------------

export type OpsLogSource = OpsLogRecord["source"];
export type OpsLogLevel = OpsLogRecord["level"];

export const OPS_LOG_SOURCES: readonly OpsLogSource[] = ["system", "run", "audit", "request"];
export const OPS_LOG_LEVELS: readonly OpsLogLevel[] = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];

/** 로그 탭 라벨. */
export const OPS_LOG_SOURCE_LABELS: Readonly<Record<OpsLogSource, string>> = {
  system: "시스템",
  run: "실행",
  audit: "감사",
  request: "요청",
};

/** 실시간으로 받아 보존하는 줄 수 기본값. */
export const OPS_LOG_LIVE_MAX_ROWS = 500;

export type OpsLogFilters = { source: OpsLogSource; min_level?: OpsLogLevel; q?: string };

/** 실시간 줄 하나와 그 원장 seq(재생·스냅샷 경계 판정용, 없으면 null). */
export type OpsLiveLogLine = { record: OpsLogRecord; seq: string | null };

/** 실시간 줄 공급원. `subscribe`는 해제 함수를 돌려준다. */
export type OpsLogLiveFeed = {
  subscribe: (listener: (line: OpsLiveLogLine) => void) => () => void;
};

const LEVEL_RANK: Readonly<Record<OpsLogLevel, number>> = { DEBUG: 10, INFO: 20, WARNING: 30, ERROR: 40, CRITICAL: 50 };

export function isOpsLogLevel(value: unknown): value is OpsLogLevel {
  return typeof value === "string" && Object.hasOwn(LEVEL_RANK, value);
}

export function isOpsLogSource(value: unknown): value is OpsLogSource {
  return typeof value === "string" && (OPS_LOG_SOURCES as readonly string[]).includes(value);
}

const optionalText = (value: unknown): string | null => (typeof value === "string" ? value : null);

/** `log.tail` 이벤트 `data` → `OpsLogRecord`. 모양이 맞지 않으면 null(그리지 않는다). */
export function logRecordFromLiveEvent(event: Pick<OpsLiveEvent, "data">): OpsLogRecord | null {
  const data = event.data;
  if (!data || typeof data !== "object") return null;
  const { log_id, source, level, at, message, detail } = data as Record<string, unknown>;
  if (typeof log_id !== "string" || !log_id || !isOpsLogSource(source) || !isOpsLogLevel(level) || typeof at !== "string"
    || typeof message !== "string") return null;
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
 * 이벤트를 무시하고 envelope `seq`를 함께 넘긴다. 화면 수명 동안 하나를 유지한다
 * (`React.useState(() => createOpsLogTailFeed())`).
 */
export function createOpsLogTailFeed(): OpsLogLiveFeed & { push: (event: OpsLiveEvent) => void } {
  const listeners = new Set<(line: OpsLiveLogLine) => void>();
  return {
    subscribe(listener) {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    push(event) {
      if (event.topic !== "log.tail") return;
      const record = logRecordFromLiveEvent(event);
      if (!record) return;
      const line: OpsLiveLogLine = { record, seq: event.seq ?? null };
      for (const listener of listeners) listener(line);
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
export function matchesLogFilters(record: OpsLogRecord, filters: OpsLogFilters): boolean {
  if (record.source !== filters.source) return false;
  if (filters.min_level && LEVEL_RANK[record.level] < LEVEL_RANK[filters.min_level]) return false;
  const q = filters.q?.trim().toLocaleLowerCase("ko-KR");
  if (!q) return true;
  return [record.message, record.event, record.logger, record.request_id, record.run_id].some((text) => text?.toLocaleLowerCase("ko-KR").includes(q));
}

// 호출(§3.2 API 호출·§9.4 quota) ---------------------------------------------------

/** 사용량이 한도의 이 비율 이상이면 막대를 경고 tone으로 그린다. */
export const OPS_QUOTA_WARNING_RATIO = 0.8;

export type OpsQuotaLevel = "normal" | "near" | "exhausted" | "unknown";

/** quota 상태. 서버 플래그(`quota_exhausted`)가 우선이고, 없으면 사용량 비율로 `near`·`exhausted`를 고른다. */
export function quotaLevel(quota: OpsQuotaUsage | null | undefined, exhausted = false): OpsQuotaLevel {
  if (exhausted) return "exhausted";
  if (!quota || !Number.isFinite(quota.used) || !Number.isFinite(quota.limit) || quota.limit <= 0 || quota.used < 0) return "unknown";
  const ratio = quota.used / quota.limit;
  if (ratio >= 1) return "exhausted";
  if (ratio >= OPS_QUOTA_WARNING_RATIO) return "near";
  return "normal";
}

/** 오류율 표기. 호출이 없으면 `—`. */
export function formatErrorRate(errors: number, calls: number): string {
  if (!Number.isFinite(calls) || calls <= 0 || !Number.isFinite(errors) || errors < 0) return "—";
  const rate = (errors / calls) * 100;
  return `${rate < 10 && rate > 0 ? rate.toFixed(1) : Math.round(rate)}%`;
}

// 의존성(§5.4 `dependency.health`) -------------------------------------------------

export type OpsDependencyState = OpsDependencyStatus["status"];

const KNOWN_DEPENDENCY: readonly OpsDependencyState[] = ["ok", "stale", "unavailable"];

export function isKnownDependencyState(value: unknown): value is OpsDependencyState {
  return typeof value === "string" && (KNOWN_DEPENDENCY as readonly string[]).includes(value);
}

/**
 * 화면에 보일 상태. 서버 값이 레지스트리 밖이거나 `checked_at`을 해석할 수 없으면 `unavailable`,
 * `staleAfterMs`와 기준 시각이 있고 `ok`의 확인 시각이 그보다 오래됐으면 `stale`이다.
 */
export function effectiveDependencyStatus(item: Pick<OpsDependencyStatus, "status" | "checked_at">, now: number | null,
  staleAfterMs?: number): OpsDependencyState {
  const checked = toKstDate(item.checked_at);
  if (!isKnownDependencyState(item.status) || !checked) return "unavailable";
  if (item.status === "ok" && staleAfterMs !== undefined && now !== null && now - checked.getTime() > staleAfterMs) return "stale";
  return item.status;
}

/** `dependency.health` 이벤트 `data` → `OpsDependencyStatus`. 모양이 맞지 않으면 null. */
export function dependencyStatusFromLiveEvent(event: Pick<OpsLiveEvent, "data">): OpsDependencyStatus | null {
  const { name, status, checked_at, reason } = (event.data ?? {}) as Record<string, unknown>;
  if (typeof name !== "string" || !name || typeof status !== "string" || typeof checked_at !== "string") return null;
  return { name, status: status as OpsDependencyState, checked_at, reason: typeof reason === "string" ? reason : null };
}

/**
 * 목록에 이벤트 하나를 반영한다. 같은 이름이면 확인 시각이 더 늦을 때만 바꾸고, 없던 이름은 끝에 더한다.
 * 바뀌지 않으면 받은 배열을 그대로 돌려준다(memo 유지).
 */
export function mergeDependencyStatus(items: readonly OpsDependencyStatus[], next: OpsDependencyStatus): readonly OpsDependencyStatus[] {
  const index = items.findIndex((item) => item.name === next.name);
  if (index < 0) return [...items, next];
  const prevAt = toKstDate(items[index]?.checked_at)?.getTime() ?? Number.NEGATIVE_INFINITY;
  const nextAt = toKstDate(next.checked_at)?.getTime();
  if (nextAt === undefined || nextAt < prevAt) return items;
  return items.map((item, i) => (i === index ? next : item));
}

// 타임라인(§4.8·§9.3) --------------------------------------------------------------

export type OpsTimelineKind = OpsTimelineItem["kind"];

/** 항목 종류 라벨. */
export const OPS_TIMELINE_KIND_LABELS: Readonly<Record<OpsTimelineKind, string>> = {
  request: "요청",
  call: "호출",
  log: "로그",
  action: "동작",
  run_event: "실행 이벤트",
};

/** 시각 오름차순(같은 시각은 받은 순서). 시각을 해석할 수 없는 항목은 끝에 둔다. */
export function sortTimelineItems(items: readonly OpsTimelineItem[]): OpsTimelineItem[] {
  return items
    .map((item, order) => ({ item, order, at: toKstDate(item.at)?.getTime() ?? Number.POSITIVE_INFINITY }))
    .sort((a, b) => (a.at === b.at ? a.order - b.order : a.at < b.at ? -1 : 1))
    .map(({ item }) => item);
}
