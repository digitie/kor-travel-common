// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { OpsLogRecord } from "../src/ops-contract";
import { OPS_LIVE_TIMING } from "../src/ops-live-client";
import type { OpsLiveConnection } from "../src/ops-live";
import type { LogExplorerProps } from "../src/ops-log-viewer";
import { OpsLogWorkspace } from "../src/ops-log-workspace";

const at = "2026-12-14T01:00:00Z";
const row = (message: string): OpsLogRecord => ({ log_id: message, message, at, source: "system", level: "INFO" });
const page = (liveCursor = "10", message = "기준 행") => ({
  items: [row(message)], nextCursor: null, liveCursor, ledgerId: "L1",
});
const messages = () => Array.from(document.querySelectorAll('[data-slot="ops-log-message"]'), el => el.textContent);
const event = (subId: string, seq: string, message: string, source = "system") => ({
  type: "event" as const, sub_ids: [subId], seq, key: message, topic: "log.tail", ts: at,
  kind: "log.line", data: { ...row(message), source },
});

// 전송 경계만 대체한다. 구독 이름·세대는 실제 클라이언트가 보낸 프레임에서 얻는다.
class Socket {
  static latest: Socket | undefined;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number }) => void) | null = null;
  subscription?: { sub_id: string; since: string };
  closed = false;
  greeted = false;
  constructor() { Socket.latest = this; }
  send(text: string) {
    const frame = JSON.parse(text);
    if (frame.type === "subscribe") this.subscription = frame.subs[0];
    if (frame.type === "unsubscribe") this.subscription = undefined;
  }
  close() { this.closed = true; }
  receive(frame: unknown) { this.onmessage?.({ data: JSON.stringify(frame) }); }
}

function current() {
  const ws = Socket.latest;
  if (!ws || ws.closed) throw new Error("열린 실시간 연결이 없습니다.");
  if (!ws.greeted) act(() => ws.receive({
    type: "hello", conn_id: "c", ledger_id: "L1", server_time: at, lease_expires_at: at,
    hb_interval_ms: 15000, max_frame_bytes: 65536, replay: { purged_through: "0", max_events: 1000 }, topics_allowed: [],
  }));
  ws.greeted = true;
  expect(ws.subscription).toMatchObject({ topic: "log.tail", filter: { source: "system" } });
  return { ws, sub: ws.subscription! };
}

async function advance(ms: number) {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

async function openLive(poll?: OpsLiveConnection["poll"]) {
  const fetchPage = vi.fn<LogExplorerProps["fetchPage"]>().mockResolvedValue(page());
  const live = {
    fetchPage, url: poll ? null : "wss://api.test/ops/live", getTicket: async () => "kt1.a.b", poll: poll ?? vi.fn(),
  };
  render(<OpsLogWorkspace live={live} loadTimeline={vi.fn()}
    loadLogs={async () => ({ data: { items: [], first_cursor: "first" }, meta: { request_id: "r", duration_ms: 1 } })} />);
  expect(fetchPage).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "실시간 로그 보기" }));
  await advance(0);
  expect(messages()).toContain("기준 행");
  return fetchPage;
}

beforeEach(() => {
  Socket.latest = undefined;
  vi.useFakeTimers();
  vi.stubGlobal("WebSocket", Socket);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("저장 로그와 실시간 로그 전환", () => {
  it("시스템 첫 쪽의 원장 위치 이후부터 시스템 이벤트만 표시한다", async () => {
    const fetchPage = await openLive();
    expect(fetchPage).toHaveBeenCalledWith(expect.objectContaining({ cursor: null, filters: { source: "system" } }), expect.any(AbortSignal));
    const { ws, sub } = current();
    expect(sub.since).toBe("10");
    act(() => {
      ws.receive(event(sub.sub_id, "10", "이미 포함된 행"));
      ws.receive(event(sub.sub_id, "11", "다른 원천", "run"));
      ws.receive(event(sub.sub_id, "12", "새 시스템 행"));
    });
    expect(messages()).toEqual(["새 시스템 행", "기준 행"]);
  });

  it.each([["공백만 입력", ["   "]], ["검색 지연 중 원상 복귀", ["임시", ""]]] as const)(
    "%s 후에도 실제 이벤트가 들어온다", async (_, changes) => {
      const fetchPage = await openLive();
      current();
      for (const value of changes) fireEvent.change(screen.getByLabelText("검색"), { target: { value } });
      await advance(400);
      expect(fetchPage.mock.calls.some(([query]) => query.filters.q)).toBe(false);
      const { ws, sub } = current();
      act(() => ws.receive(event(sub.sub_id, "11", "변경 뒤 도착")));
      expect(messages()).toContain("변경 뒤 도착");
    },
  );

  it("확정된 검색어로 되돌리면 중간 검색어는 조회하지 않고 기존 필터로 실시간 행을 받는다", async () => {
    const fetchPage = await openLive();
    current();
    const change = (value: string) => fireEvent.change(screen.getByLabelText("검색"), { target: { value } });
    change(" 지연 ");
    await advance(400);
    expect(fetchPage.mock.calls.at(-1)?.[0].filters.q).toBe("지연");
    current();
    change("지연 시간");
    await advance(50);
    change("지연");
    await advance(400);
    expect(fetchPage.mock.calls.some(([query]) => query.filters.q === "지연 시간")).toBe(false);
    const { ws, sub } = current();
    act(() => {
      ws.receive(event(sub.sub_id, "11", "다른 기록"));
      ws.receive(event(sub.sub_id, "12", "처리 지연"));
    });
    expect(messages()).toContain("처리 지연");
    expect(messages()).not.toContain("다른 기록");
  });

  it("4403 종료는 거부 처리기가 없어도 첫 쪽과 실시간 행을 모두 지운다", async () => {
    await openLive();
    const { ws, sub } = current();
    act(() => ws.receive(event(sub.sub_id, "11", "추가 행")));
    expect(messages()).toEqual(["추가 행", "기준 행"]);
    act(() => ws.onclose?.({ code: 4403 }));
    expect(messages()).toEqual([]);
    expect(document.body.textContent).not.toMatch(/추가 행|기준 행/);
  });

  it("폴링 HTTP 403은 거부 처리기가 없어도 행을 지우고 재시도하지 않는다", async () => {
    const poll = vi.fn<OpsLiveConnection["poll"]>().mockImplementationOnce(async encoded => {
      const [sub] = JSON.parse(atob(encoded.replace(/-/g, "+").replace(/_/g, "/")));
      return { ledger_id: "L1", events: [event(sub.sub_id, "11", "폴링 행")], resets: [], delivered_through: {} };
    }).mockRejectedValue(Object.assign(new Error("접근 거부"), { status: 403 }));
    await openLive(poll);
    expect(messages()).toEqual(["폴링 행", "기준 행"]);
    await advance(OPS_LIVE_TIMING.pollIntervalMs);
    expect(poll).toHaveBeenCalledTimes(2);
    expect(messages()).toEqual([]);
    await advance(OPS_LIVE_TIMING.pollIntervalMs);
    expect(poll).toHaveBeenCalledTimes(2);
  });

  it("reset 뒤 새 첫 쪽의 원장 위치로 구독하고 그 이후의 행만 더한다", async () => {
    const fetchPage = await openLive();
    const { ws, sub } = current();
    fetchPage.mockResolvedValueOnce(page("70", "새 기준 행"));
    act(() => ws.receive({ type: "reset", sub_id: sub.sub_id, reason: "window_exceeded" }));
    await advance(0);
    expect(fetchPage).toHaveBeenCalledTimes(2);
    expect(fetchPage.mock.calls[1]?.[0].cursor).toBeNull();
    expect(messages()).toEqual(["새 기준 행"]);
    const next = current();
    expect(next.sub.since).toBe("70");
    act(() => {
      next.ws.receive(event(next.sub.sub_id, "69", "이전 행"));
      next.ws.receive(event(next.sub.sub_id, "71", "재개 행"));
    });
    expect(messages()).toEqual(["재개 행", "새 기준 행"]);
  });
});

it("첫 조회·연결 대기나 구독 거절을 실시간 수신으로 표시하지 않는다", async () => {
  await openLive();
  expect(screen.queryByText("실시간 수신 중")).toBeNull();
  const { ws } = current();
  expect(screen.getByText("실시간 수신 중")).toBeVisible();
  act(() => ws.receive({ type: "error", id: "r1", code: "UNAVAILABLE" }));
  expect(screen.getByText(/구독을 거절했습니다/)).toBeVisible();
  expect(screen.queryByText("실시간 수신 중")).toBeNull();
  expect(document.querySelector('[data-state="live"]')).toBeNull();
  expect(messages()).toEqual(["기준 행"]);
  expect(ws.closed).toBe(true);
});

it.each(["SCOPE_DENIED", "FORBIDDEN", "UNAUTHORIZED"])("%s면 정지 중인 로그까지 숨기고 자동 재구독하지 않는다", async code => {
  const fetchPage = await openLive();
  const { ws, sub } = current();
  fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
  act(() => ws.receive(event(sub.sub_id, "11", "대기 행")));
  act(() => ws.receive({ type: "error", id: "r1", code }));
  await advance(60_000);
  expect(messages()).toEqual([]);
  expect(screen.queryByText("실시간 수신 중")).toBeNull();
  expect(screen.queryByRole("button", { name: "실시간 재개" })).toBeNull();
  expect(fetchPage).toHaveBeenCalledOnce();
  expect(ws.closed).toBe(true);
});
