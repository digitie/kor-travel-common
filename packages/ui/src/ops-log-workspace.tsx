// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { createOpsLogTailFeed, logTailFilter, logRecordFromLiveEvent, type OpsLogFilters } from "./ops-explorer-model.js";
import { OpsLiveRejection } from "./ops-screen-parts.js";
import { opsLiveTransport, useOpsLive, type OpsLiveConnection } from "./ops-live.js";
import { LogExplorer, type LogExplorerProps, type OpsLogSnapshot } from "./ops-log-viewer.js";
import type { OpsLogConsoleProps } from "./ops-log-console-model.js";
import { OpsLogConsole } from "./ops-log-console.js";
import { isOpsAccessDenied } from "./ops-live-client.js";
import { createOpsLogAdapter, projectOpsLog } from "./ops-log-adapter.js";
import { safeRecord } from "./ops-log-console-model.js";

type LiveLogs = OpsLiveConnection & Pick<LogExplorerProps, "requestHref" | "runHref"> & {
  /** 서버가 발행하는 시스템 로그의 첫 목록. 검색·추가 조건은 앱별로 더 제한할 수 있다. */
  fetchPage?: LogExplorerProps["fetchPage"];
  accept?: (row: NonNullable<ReturnType<typeof logRecordFromLiveEvent>>) => boolean;
  onDenied?: () => void;
};

type Selection = { include?: readonly ("actor" | "detail")[] };

function LiveView({ live, loadLogs, include }: Selection & { live: LiveLogs; loadLogs: OpsLogConsoleProps["loadLogs"] }) {
  const [feed] = React.useState(createOpsLogTailFeed);
  const [snapshot, setSnapshot] = React.useState<OpsLogSnapshot | null>(null);
  const [reason, setReason] = React.useState<string | null>(null);
  const [generation, refresh] = React.useReducer(n => n + 1, 0);
  const [filters, setFilters] = React.useState<OpsLogFilters>({ source: "system" });
  function deny() {
    setReason("error:SCOPE_DENIED");
    setSnapshot(null);
    live.onDenied?.();
  }
  const name = "logs-" + generation;
  const pipe = useOpsLive({
    ...opsLiveTransport(live),
    onDenied: deny,
    enabled: snapshot !== null && !reason,
    subs: snapshot ? [{ name, topic: "log.tail", filter: logTailFilter(snapshot.filters),
      since: snapshot.liveCursor, ledgerId: snapshot.ledgerId }] : [],
    onEvent: (subscription, event) => {
      if (subscription !== name || !snapshot || reason || event.topic !== "log.tail") return;
      const row = logRecordFromLiveEvent(event);
      if (!row || row.source !== "system" || live.accept?.(row) === false) return;
      try {
        feed.push({ ...event, data: safeRecord(projectOpsLog(row, include)) });
      } catch {
        setReason("error:INVALID_EVENT");
      }
    },
    onReset: (subscription, why) => {
      if (name !== subscription) return;
      if (why.startsWith("error:")) {
        setReason(why);
        return;
      }
      // 원장 교체 후에는 이전 줄·일시정지 큐·2쪽 위치를 버리고 첫 목록부터 다시 구독한다.
      setSnapshot(null);
      refresh();
    },
  });
  const read: LogExplorerProps["fetchPage"] = async (query, signal) => {
    if (!query.cursor) {
      setSnapshot(null);
      setReason(null);
    }
    const standard: LogExplorerProps["fetchPage"] = async ({ filters, cursor, pageSize }, abort) => {
      const { data, meta } = await loadLogs({ ...filters, source: "system", minutes: 60,
        cursor: cursor ?? undefined, page_size: pageSize }, abort);
      return { items: data.items, nextCursor: meta.page?.next_cursor, sources: meta.sources,
        liveCursor: meta.live_cursor, ledgerId: meta.ledger_id };
    };
    const page = await (live.fetchPage ?? standard)(query, signal).catch(error => {
      if (!signal.aborted && isOpsAccessDenied(error)) deny();
      throw error;
    });
    signal.throwIfAborted();
    if (!query.cursor && (!page.liveCursor || !/^\d+$/.test(page.liveCursor) || !page.ledgerId?.trim()))
      throw new Error("실시간 로그 조회 기준이 없습니다.");
    if (!Array.isArray(page.items) || page.items.length > query.pageSize ||
      new Set(page.items.map(row => row.log_id)).size !== page.items.length ||
      (page.nextCursor != null && (!page.nextCursor || page.nextCursor === query.cursor)))
      throw new Error("실시간 로그 목록 응답을 확인하세요.");
    const items = page.items.map(row => {
      if (row.source !== "system") throw new Error("다른 로그 원천을 수신했습니다.");
      return safeRecord(projectOpsLog(row, include));
    });
    return { ...page, items };
  };
  if (reason === "error:SCOPE_DENIED") return <OpsLiveRejection reason={reason} />;
  return <>
    <OpsLiveRejection reason={reason} />
    <LogExplorer key={generation} sources={["system"]} fetchPage={read} filters={filters}
      onFiltersChange={setFilters}
      requestHref={live.requestHref} runHref={live.runHref}
      live={reason ? undefined : feed} liveState={snapshot && !reason ? pipe.state : undefined} lastEventAt={pipe.lastEventAt}
      onSnapshot={setSnapshot} />
  </>;
}

/** 저장 페이지의 서명 커서와 실시간 원장 위치는 각 화면의 수명 안에서만 유지한다. */
export function OpsLogWorkspace({ live, actions, loadLogs, loadTimeline, include, ...props }: OpsLogConsoleProps & Selection & {
  live?: LiveLogs;
  actions?: React.ReactNode;
}) {
  const [tail, setTail] = React.useState(false);
  const readers = React.useMemo(() => createOpsLogAdapter({ loadLogs, loadTimeline }, { requireFirstCursor: true, include }),
    [loadLogs, loadTimeline, include]);
  const stored = <OpsLogConsole key={JSON.stringify([...new Set(include)].sort())} {...props} {...readers} />;
  if (!live && !actions) return stored;
  return <div className="grid min-w-0 gap-3">
    <div className="flex flex-wrap items-center gap-3">
      {live && <Button type="button" onClick={() => setTail(active => !active)}>
        {tail ? "기간별 로그 검색으로 돌아가기" : "실시간 로그 보기"}
      </Button>}
      {actions}
    </div>
    {tail && live ? <LiveView key={JSON.stringify([live.url, include])}
      include={include} live={live} loadLogs={readers.loadLogs} /> : stored}
  </div>;
}
