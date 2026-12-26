// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { useMemo } from "react";
import { OPS_LOG_LEVELS, OpsLogConsole, type OpsLogConsoleProps, type OpsLogRecord } from "@kor-travel/ui/ops";
import "@kor-travel/ui/ops-log-console.css";

const id = "8f3a91c2-36bc-40ad-818f-2cd003be5a69";
const at = "2026-12-14T01:41:47.936Z";
const meta = { request_id: id, duration_ms: 2, generated_at: "2026-12-14T01:42:00Z" };
const items: OpsLogRecord[] = [
  {
    log_id: "72581",
    at,
    app: "geo",
    source: "request",
    logger: "geo.api",
    message: "도로명주소 조회 시간 초과",
    level: "ERROR",
    request_id: id,
  },
  {
    log_id: "72580",
    at: "2026-12-14T01:41:46.024Z",
    app: "geo",
    source: "run",
    logger: "geo.indexer",
    message: "주소 색인 갱신 완료",
    level: "INFO",
    run_id: "long_id_".repeat(35),
  },
  {
    log_id: "72579",
    at: "2026-12-14T01:41:45.450Z",
    app: "geo",
    source: "request",
    logger: "geo.search",
    message: "주소 검색 지연 감지",
    level: "WARNING",
    request_id: id,
  },
  {
    log_id: "72578",
    at: "2026-12-14T01:41:44.916Z",
    app: "geo",
    source: "request",
    logger: "geo.api",
    message: "도로명주소 조회 시작",
    level: "INFO",
    request_id: id,
  },
  {
    log_id: "72577",
    at: "2026-12-14T01:41:40.761Z",
    app: "geo",
    source: "audit",
    logger: "geo.admin",
    message: "데이터셋 동기화 요청",
    level: "INFO",
  },
  {
    log_id: "72576",
    at: "2026-12-14T01:41:35.813Z",
    app: "geo",
    source: "system",
    logger: "geo.cache",
    message: "좌표 변환 캐시 적중",
    level: "DEBUG",
  },
  {
    log_id: "72575",
    at: "2026-12-14T01:41:27.433Z",
    app: "geo",
    source: "request",
    logger: "geo.api",
    message: "역지오코딩 요청 처리 완료",
    level: "INFO",
  },
  {
    log_id: "72574",
    at: "2026-12-14T01:41:02.957Z",
    app: "geo",
    source: "run",
    logger: "geo.ingest",
    message: "원천 파일 다운로드 재시도",
    level: "WARNING",
  },
  {
    log_id: "72573",
    at: "2026-12-14T01:40:15.270Z",
    app: "geo",
    source: "system",
    logger: "geo.db",
    message: "데이터베이스 연결 확인",
    level: "INFO",
  },
];
const logLoader = (example?: string): OpsLogConsoleProps["loadLogs"] => async (q) => {
  if (example === "failed") throw Object.assign(new Error("예시 조회 실패"), { requestId: id });
  // 긴 집계를 제공하는 예제는 검색 응답을 늦춰 조회 중과 완료 후를 따로 확인한다.
  if (example === "long-counts" && q.q) await new Promise((resolve) => setTimeout(resolve, 200));
  const filtered = items.filter(
    (r) =>
      OPS_LOG_LEVELS.indexOf(r.level) >= OPS_LOG_LEVELS.indexOf(q.min_level ?? "DEBUG") &&
      [r.message, r.logger, r.request_id, r.run_id].some((field) => field?.includes(q.q ?? "")),
  );
  const counts = { all: filtered.length, system: 0, run: 0, audit: 0, request: 0 };
  for (const item of filtered) counts[item.source]++;
  const count = q.q ? 1_234_567_890 : 2_251_799_813_685_247;
  const totals = example === "no-counts" ? undefined : example === "long-counts"
    ? { all: count * 4, system: count, run: count, audit: count, request: count }
    : counts;
  return {
    meta: { ...meta, page: { page_size: q.page_size, total: totals?.[q.source] } },
    data: { items: filtered.filter((r) => q.source === "all" || q.source === r.source), counts: totals },
  };
};
const loadTimeline: OpsLogConsoleProps["loadTimeline"] = async (requestId) => {
  if (requestId !== id) throw new Error("예시 조회 실패");
  return {
    meta: { ...meta, sources: [{ name: "geo", status: "ok", checked_at: at }] },
    data: {
      request_id: id,
      http: { method: "GET", route: "/v1/geocode", duration_ms: 3024, status: 504 },
      items: [
        { at: "2026-12-14T01:41:44.912Z", app: "geo", kind: "request", summary: "API 요청 수신", ref: id },
        {
          at: "2026-12-14T01:41:44.930Z",
          app: "geo",
          kind: "call",
          summary: "주소 검색 서비스 호출",
          ref: "c04271",
        },
        ...items
          .filter((r) => r.request_id)
          .map((r) => ({
            at: r.at,
            app: "geo",
            kind: "log" as const,
            summary: r.message,
            level: r.level,
            ref: r.log_id,
          })),
      ],
    },
  };
};
export function Logs({ example }: { example?: string }) {
  const loadLogs = useMemo(() => logLoader(example), [example]);
  return <OpsLogConsole loadLogs={loadLogs} loadTimeline={loadTimeline} />;
}
