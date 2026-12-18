// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { OpsCapabilities, OpsEnvelope, OpsLivePollData, OpsLiveTicket, OpsCallRecord, OpsInboundRequestRecord, OpsOutboundCallsData } from "./ops-contract.js";
import type { OpsConsoleLogs, OpsConsoleTimeline, OpsLogConsoleProps } from "./ops-log-console-model.js";
import { createOpsCallAdapter } from "./ops-call-adapter.js";
import { isOpsAccessDenied } from "./ops-live-client.js";

type Params = Record<string, string | number | boolean | null | undefined>;
export type OpsGet = <T>(path: string, params?: Params, signal?: AbortSignal) => Promise<OpsEnvelope<T>>;

/** 앱은 인증을 포함한 GET 한 개와 세션 무효화 신호를 연결한다. */
export function createOpsReaders(get: OpsGet, onDenied: () => void, options: { outboundRecords?: boolean; localTimeline?: boolean } = {}) {
  async function read<T>(signal: AbortSignal, path: string, params?: Params) {
    signal.throwIfAborted();
    try {
      const response = await get<T>(path, params, signal);
      signal.throwIfAborted();
      return response;
    } catch (error) {
      if (!signal.aborted && isOpsAccessDenied(error)) onDenied();
      throw error;
    }
  }
  const logs: Pick<OpsLogConsoleProps, "loadLogs" | "loadTimeline"> = {
    loadLogs: (query, signal) => read<OpsConsoleLogs>(signal, "/logs", query),
    loadTimeline: (id, signal) => read<OpsConsoleTimeline>(signal, "/timeline/" + encodeURIComponent(id), options.localTimeline ? { local_only: true } : undefined),
  };
  const calls = createOpsCallAdapter({
    async fetchOutbound(signal) {
      const { data, meta } = await read<OpsOutboundCallsData>(signal, "/calls/outbound");
      return { data, sources: meta.sources };
    },
    fetchCalls: options.outboundRecords ? async ({ pageSize, cursor, filters }, signal) => {
      const { data, meta } = await read<{ items: OpsCallRecord[] }>(signal, "/calls/outbound/records",
        { page_size: pageSize, cursor, target: filters.target });
      return { items: data.items, nextCursor: meta.page?.next_cursor, sources: meta.sources };
    } : undefined,
    async fetchInbound({ pageSize, cursor }, signal) {
      const { data, meta } = await read<{ items: OpsInboundRequestRecord[] }>(signal, "/calls/inbound", { page_size: pageSize, cursor });
      return { items: data.items, nextCursor: meta.page?.next_cursor, sources: meta.sources };
    },
  });
  return { logs, calls, read };
}


/** 같은 인증 경로를 통해 1회용 ticket 또는 원장 폴링을 사용한다. */
export function createOpsLiveReaders(get: OpsGet, request: (path: string, init: RequestInit) => Promise<Response>,
  failure: (response: Response) => Promise<Error>) {
  async function getTicket(signal?: AbortSignal) {
    const response = await request("/live/ticket", {
      method: "POST", headers: { accept: "application/json" }, cache: "no-store", signal,
    });
    signal?.throwIfAborted();
    if (!response.ok) throw await failure(response);
    const body = (await response.json()) as OpsEnvelope<OpsLiveTicket>;
    if (typeof body?.data?.ticket !== "string" || !body.data.ticket.trim()) throw new Error("실시간 연결을 확인하세요.");
    return body.data.ticket;
  }
  async function poll(subs: string, signal?: AbortSignal) {
    const result = await get<OpsLivePollData>("/live/events", { subs, max_events: 500 }, signal);
    return result.data;
  }
  return { getTicket, poll };
}

/** 권한 순서만 바뀌면 같은 화면을 유지하고, 동작 회수 시에는 열린 확인창도 폐기한다. */
export function opsCapabilitiesKey(data: OpsCapabilities | null | undefined): string {
  return JSON.stringify([data?.capabilities, data?.topics, data?.actions]
    // 응답 형식이 틀려도(배열이 아님·문자열 아닌 값) 화면 키 계산에서 던지지 않는다(AC-17).
    .map(values => [...new Set(Array.isArray(values) ? values.filter(value => typeof value === "string") : [])].sort()));
}
