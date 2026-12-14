// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { Profiler } from "react";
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

async function openLive(poll?: OpsLiveConnection["poll"], onRender = () => {}) {
  const fetchPage = vi.fn<LogExplorerProps["fetchPage"]>().mockResolvedValue(page());
  const live = {
    fetchPage, url: poll ? null : "wss://api.test/ops/live", getTicket: async () => "kt1.a.b", poll: poll ?? vi.fn(),
  };
  render(<Profiler id="workspace" onRender={onRender}><OpsLogWorkspace live={live} loadTimeline={vi.fn()}
    loadLogs={async () => ({ data: { items: [], first_cursor: "first" }, meta: { request_id: "r", duration_ms: 1 } })} /></Profiler>);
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
    act(() => ws.receive(event(sub.sub_id, "12", "표시 전 행")));
    act(() => ws.onclose?.({ code: 4403 }));
    await advance(200);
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
    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    act(() => {
      ws.receive(event(sub.sub_id, "11", "정지 중"));
      ws.receive(event(sub.sub_id, "12", "대기 중"));
    });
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
    await advance(200);
    expect(messages()).toEqual(["재개 행", "새 기준 행"]);
    expect(screen.queryByText("실시간 재개")).toBeNull();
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

it("첫 줄은 바로 표시하고 서로 다른 이벤트에서 도착한 줄은 100ms마다 한 번만 그린다", async () => {
  const renders = vi.fn();
  await openLive(undefined, renders);
  const { ws, sub } = current();
  const send = (seq: number) => act(() => ws.receive(event(sub.sub_id, String(seq), "행 " + seq)));
  send(11);
  expect(messages()).toEqual(["행 11", "기준 행"]);
  renders.mockClear();
  for (let seq = 12; seq <= 20; seq++) {
    await advance(10);
    send(seq);
  }
  await advance(9);
  expect(renders).not.toHaveBeenCalled();
  expect(messages()).toEqual(["행 11", "기준 행"]);
  await advance(1);
  expect(renders).toHaveBeenCalledOnce();
  expect(messages()).toEqual([...Array.from({ length: 10 }, (_, i) => "행 " + (20 - i)), "기준 행"]);
  send(21);
  send(22);
  await advance(99);
  expect(renders).toHaveBeenCalledOnce();
  await advance(1);
  expect(renders).toHaveBeenCalledTimes(2);
  expect(messages().slice(0, 3)).toEqual(["행 22", "행 21", "행 20"]);
  await advance(200);
  expect(renders).toHaveBeenCalledTimes(2);
  send(23);
  expect(messages()[0]).toBe("행 23");
});

it("구독이 끝나고 같은 실시간 탭을 다시 열면 이전 프레임을 버린다", async () => {
  await openLive();
  const { ws, sub } = current();
  act(() => {
    ws.receive(event(sub.sub_id, "11", "이전 첫 줄"));
    ws.receive(event(sub.sub_id, "12", "이전 다음 줄"));
  });
  fireEvent.click(screen.getByRole("button", { name: "기간별 로그 검색으로 돌아가기" }));
  expect(ws.closed).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "실시간 로그 보기" }));
  await advance(0);
  const next = current();
  act(() => next.ws.receive(event(next.sub.sub_id, "11", "다른 세션")));
  await advance(200);
  expect(messages()).toEqual(["다른 세션", "기준 행"]);
});

it.each(["연결", "열 권한"])("%s 교체 시 이전 표시와 아직 그리지 않은 줄을 모두 비운다", async change => {
  const fetchPage = vi.fn<LogExplorerProps["fetchPage"]>().mockResolvedValueOnce(page()).mockResolvedValue(page("50", "새 목록"));
  const view = (changed: boolean) => <OpsLogWorkspace
    live={{ url: changed && change === "연결" ? "wss://new.test/live" : "wss://api.test/live",
      getTicket: async () => "kt1.a.b", poll: vi.fn(), fetchPage }}
    include={changed && change === "열 권한" ? [] : ["detail"]}
    loadTimeline={vi.fn()} loadLogs={async () => ({ data: { items: [], first_cursor: "first" }, meta: { request_id: "r", duration_ms: 1 } })} />;
  const { rerender } = render(view(false));
  fireEvent.click(screen.getByRole("button", { name: "실시간 로그 보기" }));
  await advance(0);
  const { ws, sub } = current();
  act(() => {
    ws.receive(event(sub.sub_id, "11", "이전 사용자"));
    ws.receive(event(sub.sub_id, "12", "이전 대기"));
  });
  rerender(view(false));
  expect(messages()).toEqual(["이전 사용자", "기준 행"]);
  rerender(view(true));
  expect(ws.closed).toBe(true);
  expect(messages()).toEqual([]);
  await advance(0);
  const next = current();
  expect(next.sub.since).toBe("50");
  act(() => next.ws.receive(event(next.sub.sub_id, "51", "새 줄")));
  await advance(200);
  expect(messages()).toEqual(["새 줄", "새 목록"]);
});

it("저장 로그의 열 권한을 줄이면 재조회 전에 선택 행·상세·복사 내용을 비운다", async () => {
  const writeText = vi.fn<Clipboard["writeText"]>().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  const fields = { actor: "이전 작업자", detail: { step: "비공개 단계" } };
  const reply = (message: string) => ({
    data: { first_cursor: "first", items: [{ ...row(message), ...fields }] },
    meta: { request_id: "r", duration_ms: 1 },
  });
  const next = Promise.withResolvers<ReturnType<typeof reply>>();
  const loadLogs = vi.fn().mockResolvedValueOnce(reply("이전 행")).mockReturnValueOnce(next.promise);
  const view = (include: ("actor" | "detail")[]) =>
    <OpsLogWorkspace include={include} loadLogs={loadLogs} loadTimeline={vi.fn()} />;
  const { rerender } = render(view(["actor", "detail"]));
  await advance(0);
  fireEvent.click(screen.getByRole("button", { name: /이전 행/ }));
  expect(screen.getByText("이전 작업자")).toBeVisible();
  expect(screen.getByText(/비공개 단계/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "로그 JSON 복사" }));
  await advance(0);
  expect(JSON.parse(writeText.mock.calls[0]![0])).toMatchObject(fields);

  rerender(view(["detail", "actor"]));
  expect(screen.getByText("이전 작업자")).toBeVisible();
  expect(loadLogs).toHaveBeenCalledOnce();
  rerender(view([]));
  expect(document.querySelector('[data-slot="ops-log-row"]')).toBeNull();
  expect(document.body.textContent).not.toMatch(/이전 행|이전 작업자|비공개 단계|로그 상세 JSON|복사됨/);
  expect(screen.queryByRole("button", { name: "로그 JSON 복사" })).toBeNull();

  // 새 응답에 두 필드가 있어도 화면과 복사본에는 허용된 내용만 남는다.
  next.resolve(reply("새 행"));
  await advance(0);
  expect(loadLogs).toHaveBeenCalledTimes(2);
  expect(document.body.textContent).not.toMatch(/이전 행|이전 작업자|비공개 단계/);
  fireEvent.click(screen.getByRole("button", { name: "로그 JSON 복사" }));
  await advance(0);
  const copied = JSON.parse(writeText.mock.calls[1]![0]);
  expect(copied.message).toBe("새 행");
  expect(copied).not.toHaveProperty("actor");
  expect(copied).not.toHaveProperty("detail");
});
