// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import * as React from "react";
import {
  Copy,
  Check,
  ChevronDown,
  ArrowDown,
  ArrowRightLeft,
  FileText,
  TriangleAlert,
  CircleX,
  X,
  Play,
  Activity,
} from "lucide-react";
import type { OpsLogRecord, OpsTimelineItem, OpsEnvelope } from "./ops-contract.js";
import { formatKst, toKstDate } from "./ops-time-format.js";
import { OpsLink } from "./ops-screen-parts.js";
import { logClock, timelineRefHref, type OpsTimelineLinks, type OpsLogConsoleProps, type OpsConsoleTimeline } from "./ops-log-console-model.js";
import {
  isPartialSources,
  isValidRequestId,
  OPS_LOG_SOURCE_LABELS,
  OPS_TIMELINE_KIND_LABELS,
  sortTimelineItems,
} from "./ops-explorer-model.js";
import { redactObservation, redactText } from "./ops-redaction.js";
import { ErrorText } from "./request-id-note.js";
import { thrownRequestId, withRequestId } from "./request-id.js";

export function LogLevel({ value }: { value: OpsLogRecord["level"] }) {
  return (
    <span className={"level " + value}>
      <i />
      {value}
    </span>
  );
}
function CopyValue({ value, label }: { value: string; label: string }) {
  const [status, change] = React.useState("");
  const timer = React.useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  React.useEffect(() => () => clearTimeout(timer.current), []);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      change("복사됨");
    } catch {
      change("직접 선택해 복사하세요");
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => change(""), 2000);
  }
  return (
    <button type="button" className="copy icon" aria-label={label + " 복사"} onClick={copy}>
      {status === "복사됨" ? <Check /> : <Copy />}
      <span role="status">{status}</span>
    </button>
  );
}
function Details({ row: r, links }: { row: OpsLogRecord; links?: OpsTimelineLinks }) {
  const json = redactObservation(r);
  const raw = json.ok ? JSON.stringify(json.value, null, 2) : "JSON으로 표시할 수 없는 값입니다.";
  const fields = [
    ["앱", r.app],
    ["원천", OPS_LOG_SOURCE_LABELS[r.source]],
    ["로거", r.logger],
    ["이벤트", r.event],
    ["로그 ID", r.log_id],
    ["요청 번호", r.request_id, isValidRequestId(r.request_id) ? links?.requestHref : undefined],
    ["실행 ID", r.run_id, links?.runHref],
    ["작업자", r.actor],
  ] as const;
  return (
    <div className="inside">
      <div className="line">
        <LogLevel value={r.level} />
        <span>
          {formatKst(r.at)?.slice(0, 10)} {logClock(r.at)} KST
        </span>
      </div>
      <h3>{r.message}</h3>
      <dl>
        {fields.map(
          ([name, value, href]) =>
            value && (
              <div key={name}>
                <dt>{name}</dt>
                <dd>
                  {href ? <OpsLink href={href(value)}>{value}</OpsLink> : value}
                  {name.endsWith("ID") && <CopyValue label={name} value={value} />}
                </dd>
              </div>
            ),
        )}
      </dl>
      <div className="between">
        <b>로그 상세 JSON</b>
        <CopyValue label="로그 JSON" value={raw} />
      </div>
      <pre>{raw}</pre>
    </div>
  );
}

const refLabels = { request: "요청 번호", log: "로그 ID", call: "호출 ID", action: "동작 ID", run_event: "실행 ID" };
const icons = { request: ArrowDown, call: ArrowRightLeft, log: FileText, action: Play, run_event: Activity };
function Events({ items, selected, links }: {
  items: OpsTimelineItem[];
  selected?: OpsLogRecord;
  links?: OpsTimelineLinks;
}) {
  const ordered = sortTimelineItems(items);
  const first = toKstDate(ordered[0]?.at)?.getTime();
  const seen = new Map<string, number>();
  return (
    <>
      <div className="between">
        <b>요청 흐름</b>
        <span className="small">첫 이벤트 기준 · KST</span>
      </div>
      <ol data-slot="ops-timeline-items">
        {ordered.map((item) => {
          const { at, kind, level, app, ref } = item;
          const base = JSON.stringify([at, kind, app, ref]);
          const sequence = (seen.get(base) ?? 0) + 1;
          seen.set(base, sequence);
          const stamp = toKstDate(at)?.getTime();
          const delta = stamp !== undefined && first !== undefined ? stamp - first : null;
          const current = selected !== undefined && matchesEvent(selected, item, ordered);
          const tone = level === "WARNING" ? "warn" : level === "ERROR" || level === "CRITICAL" ? "error" : "info";
          const Glyph = tone === "warn" ? TriangleAlert : tone === "error" ? CircleX : (icons[kind] ?? FileText);
          return (
            <li key={base + sequence} className={tone}>
              <span className="node">
                <Glyph />
              </span>
              <details open={current}>
                <summary>
                  <span className="stamp">
                    {formatKst(at)?.slice(5, 10)} {logClock(at)}{" "}
                    <em>{delta === null ? "—" : "+" + delta.toLocaleString("ko-KR") + " ms"}</em>
                  </span>
                  <strong>{redactText(item.summary)}</strong>
                  <span className="small">
                    {OPS_TIMELINE_KIND_LABELS[kind]} · {app}
                    {level && " · " + level}
                  </span>
                  <ChevronDown />
                </summary>
                <div className="ref">
                  {refLabels[kind]} <code>{links ? <OpsLink href={timelineRefHref(item, links)}>{ref}</OpsLink> : ref}</code>
                  {current && <b>선택한 로그</b>}
                </div>
              </details>
            </li>
          );
        })}
      </ol>
    </>
  );
}
function Timeline({ result, selected, links }: {
  result: OpsEnvelope<OpsConsoleTimeline>;
  selected?: OpsLogRecord;
  links?: OpsTimelineLinks;
}) {
  const {
    data: { http, items, request_id },
  } = result;
  const code = http?.status;
  return (
    <div className="inside" data-slot="ops-request-timeline">
      {http && (
        <div className="line route">
          <b>{http.method}</b>
          <code>{redactText(http.route)}</code>
          <span className={http.status >= 400 ? "error" : "ok"}>{code}</span>
        </div>
      )}
      <div className="line small">
        요청 번호 <CopyValue label="요청 번호" value={request_id} />
      </div>
      <code className="id">
        {links?.requestHref ? <OpsLink href={links.requestHref(request_id)}>{request_id}</OpsLink> : request_id}
      </code>
      <Summary result={result} />
      {items.length ? (
        <Events items={items} selected={selected} links={links} />
      ) : (
        <p>
          {isPartialSources(result.meta.sources)
            ? "현재 받은 기록에는 이벤트가 없습니다."
            : "조회된 이벤트가 없습니다."}
        </p>
      )}
    </div>
  );
}

type InspectorProps = Pick<OpsLogConsoleProps, "loadTimeline" | "links"> & {
  row?: OpsLogRecord;
  requestId?: string;
  close?: () => void;
};
function Lookup({ requestId, loadTimeline, row, links }: InspectorProps & { requestId: string }) {
  const [reply, setReply] = React.useState<{
    load: typeof loadTimeline;
    result: OpsEnvelope<OpsConsoleTimeline> | null;
    failedId?: string | null;
  }>();
  const result = reply?.load === loadTimeline ? reply.result : undefined;
  const [attempt, retry] = React.useReducer((n) => n + 1, 0);
  React.useEffect(() => {
    const controller = new AbortController();
    let active = true;
    async function read() {
      try {
        const response = await loadTimeline(requestId, controller.signal);
        const valid = response.data.request_id === requestId && Array.isArray(response.data.items);
        if (active) setReply({ load: loadTimeline, result: valid ? response : null });
      } catch (error) {
        if (active) setReply({ load: loadTimeline, result: null, failedId: thrownRequestId(error) });
      }
    }
    void read();
    return () => {
      active = false;
      controller.abort();
    };
  }, [requestId, loadTimeline, attempt]);
  if (result === undefined)
    return (
      <p role="status" className="empty">
        요청 기록을 읽고 있습니다.
      </p>
    );
  if (!result)
    return (
      <div role="alert" className="empty">
        <ErrorText>{withRequestId("요청 기록을 불러오지 못했습니다.", reply?.failedId)}</ErrorText>
        <button
          type="button"
          className="btn"
          onClick={() => {
            setReply(undefined);
            retry();
          }}
        >
          다시 조회
        </button>
      </div>
    );
  return <Timeline result={result} selected={row} links={links} />;
}
export function LogInspector({ row, requestId, loadTimeline, links, close }: InspectorProps) {
  const id = requestId ?? row?.request_id;
  const valid = isValidRequestId(id);
  const [view, select] = React.useState(valid ? "timeline" : "log");
  if (!row && !valid)
    return (
      <div className="empty">
        <FileText />
        확인할 로그를 선택하세요.
      </div>
    );
  return (
    <>
      <div className="tabs paneltabs">
        {valid && (
          <button type="button" aria-pressed={view === "timeline"} onClick={() => select("timeline")}>
            요청 타임라인
          </button>
        )}
        {row && (
          <button type="button" aria-pressed={view === "log"} onClick={() => select("log")}>
            로그 상세
          </button>
        )}
        {close && (
          <button type="button" className="icon close" aria-label="상세 닫기" onClick={close}>
            <X />
          </button>
        )}
      </div>
      {view === "timeline" && valid ? (
        <Lookup key={id} row={row} requestId={id} loadTimeline={loadTimeline} links={links} />
      ) : (
        row && <Details row={row} links={links} />
      )}
    </>
  );
}

function Summary({ result }: { result: OpsEnvelope<OpsConsoleTimeline> }) {
  const {
    data: { http, items },
    meta: { sources },
  } = result;
  const partial = isPartialSources(sources);
  const truncated = sources?.length === 1 && sources[0]?.reason === "TIMELINE_TRUNCATED";
  const status = partial ? "일부 누락" : sources?.length ? "정상" : "미제공";
  return (
    <>
      {" "}
      <div className="summary">
        <div>
          응답 시간<strong>{http ? http.duration_ms.toLocaleString("ko-KR") + " ms" : "—"}</strong>
        </div>
        <div>
          이벤트<strong>{items.length}건</strong>
        </div>
        <div>
          조회 상태
          <strong className={partial ? "attention" : sources?.length ? "ok" : ""}>
            {sources?.length ? <i /> : null}
            {sources?.length === 1 ? sources[0]?.name + " " : ""}
            {status}
          </strong>
        </div>
      </div>
      {partial && (
        <p className="notice" role="status">
          {truncated
            ? "시간순으로 처음 " + items.length + "건만 표시합니다. 이후 이벤트는 생략했습니다."
            : "일부 원천의 기록이 누락됐습니다."}
        </p>
      )}
      {(partial || (sources?.length ?? 0) > 1) && (
        <ul>
          {sources?.map((s) => (
            <li key={s.name}>
              {s.name} ·{" "}
              {s.reason === "TIMELINE_TRUNCATED"
                ? "표시 한도 초과"
                : s.status === "ok"
                  ? "정상"
                  : s.status === "stale"
                    ? "이전 결과"
                    : "조회 실패"}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function matchesEvent(row: OpsLogRecord, item: OpsTimelineItem, events: OpsTimelineItem[]) {
  if (row.app && row.app !== item.app) return false;
  if (item.kind === "log") return row.log_id === item.ref;
  if (item.kind === "action") return row.source === "audit" && row.log_id === item.ref;
  if (item.kind !== "request" || row.source !== "request" || row.request_id !== item.ref) return false;
  const time = toKstDate(row.at)?.getTime();
  return (
    time !== undefined &&
    time === toKstDate(item.at)?.getTime() &&
    events.filter(
      (e) =>
        e.kind === "request" &&
        e.ref === item.ref &&
        (!row.app || e.app === row.app) &&
        toKstDate(e.at)?.getTime() === time,
    ).length === 1
  );
}
