// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { createOpsSampleLogReader } from "../src/ops-sample-reader";
import { OpsLogConsole } from "../src/ops-log-console";
import type { OpsLogRecord } from "../src/ops-contract";
import type { OpsLogConsoleProps } from "../src/ops-log-console-model";

const id = "8f3a91c2-36bc-40ad-818f-2cd003be5a69";
const at = "2026-12-13T15:00:00.006Z";
const meta = { request_id: id, duration_ms: 1, generated_at: at };
const row: OpsLogRecord = {
  log_id: "r1",
  at,
  source: "system",
  message: "조회 지연",
  level: "WARNING",
  request_id: id,
  detail: { session: crypto.randomUUID() },
};
const next = { ...row, log_id: "r2", request_id: null, message: "캐시 조회" };
const list = async () => ({ data: { items: [row, next] }, meta });
const trace: OpsLogConsoleProps["loadTimeline"] = async () => ({
  data: {
    request_id: id,
    items: [
      { app: "geo", at, kind: "log", summary: "경고 도착", ref: "r1" },
      { app: "geo", at: "2026-12-13T14:59:59.998Z", kind: "request", summary: "요청 시작", ref: id },
    ],
  },
  meta: { ...meta, sources: [{ name: "geo", status: "stale", checked_at: at }] },
});
describe("로그·요청 타임라인", () => {
  it("표본에서 선택한 요청 ID를 그대로 타임라인 조회와 링크에 쓴다", async () => {
    const request_id = "00000a02-1234-4123-8123-abcdefabcdef";
    const loadLogs = createOpsSampleLogReader(async ({ source }) => ({
      data: { items: source === "system" ? [{ ...row, request_id }] : [] }, meta,
    }));
    const loadTimeline = vi.fn(async () => ({ data: { request_id, items: [] }, meta }));
    render(<OpsLogConsole loadLogs={loadLogs} loadTimeline={loadTimeline} links={{ requestHref: key => "/t/" + key }} />);
    expect(await screen.findByRole("link", { name: request_id })).toHaveAttribute("href", "/t/" + request_id);
    expect(loadTimeline).toHaveBeenCalledWith(request_id, expect.any(AbortSignal));
  });

  it("로그 상세와 복사본은 행의 요청 ID를 보존하고 메시지·상세의 개인정보·비밀은 가린다", async () => {
    const request_id = "00000a02-1234-4123-8123-abcdefabcdef";
    const phone = `${request_id} 010-1234-5678`;
    const entry = { ...row, request_id, message: phone, detail: { request_id: phone, pwd: "hidden" } };
    const writeText = vi.fn(async (_text: string) => {});
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    render(<OpsLogConsole loadLogs={async () => ({ data: { items: [entry] }, meta })}
      loadTimeline={async () => ({ data: { request_id, items: [] }, meta })} />);
    const panel = within(await screen.findByLabelText("선택 로그"));
    fireEvent.click(await panel.findByText("로그 상세"));
    const raw = panel.getByText(/^\{/).textContent!;
    const masked = `${request_id} [REDACTED:pii]`;
    expect(JSON.parse(raw)).toMatchObject({ request_id, message: masked, detail: { request_id: masked, pwd: "[REDACTED]" } });
    fireEvent.click(panel.getByRole("button", { name: "로그 JSON 복사" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(raw));
  });

  it("경과와 원천 누락을 구분하고 요청 없는 행은 가린 상세만 보인다", async () => {
    render(<OpsLogConsole loadLogs={list} loadTimeline={trace} />);
    expect(await screen.findByText("+8 ms")).toBeTruthy();
    expect(screen.getByText(/일부 원천/)).toBeTruthy();
    const panel = within(screen.getByLabelText("선택 로그"));
    fireEvent.click(panel.getByText("로그 상세"));
    expect(panel.getByText(/로그 상세 JSON/)).toBeTruthy();
    expect(JSON.parse(panel.getByText(/^\{/).textContent!).detail.session).toBe("[REDACTED]");
    fireEvent.click(screen.getByText("캐시 조회"));
    expect(panel.queryByRole("button", { name: "요청 타임라인" })).toBeNull();
    expect(panel.getByRole("heading").textContent).toBe("캐시 조회");
  });
  it("커서 스택과 검색 조건을 분리하고 필터 변경 시 선택을 비운다", async () => {
    const load = vi.fn<OpsLogConsoleProps["loadLogs"]>(async (q) => ({
      data: { first_cursor: "anchor", items: q.min_level ? [] : q.cursor === "later" ? [next] : [row] },
      meta: { ...meta, page: { page_size: 9, next_cursor: q.cursor ? null : "later" } },
    }));
    render(<OpsLogConsole loadLogs={load} loadTimeline={trace} />);
    fireEvent.click(await screen.findByLabelText("다음 페이지"));
    await screen.findByRole("heading", { name: "캐시 조회" });
    expect(load.mock.lastCall?.[0].cursor).toBe("later");
    fireEvent.click(screen.getByLabelText("이전 페이지"));
    await screen.findByText("요청 시작");
    expect(load.mock.lastCall?.[0].cursor).toBe("anchor");
    fireEvent.change(screen.getByLabelText("최소 로그 수준"), { target: { value: "ERROR" } });
    await screen.findByText("조건에 맞는 기록이 없습니다.");
    expect(load.mock.lastCall?.[0]).toMatchObject({ min_level: "ERROR", cursor: undefined });
    expect(screen.queryByText("요청 시작")).toBeNull();
  });
  it("늦게 돌아온 이전 응답을 버린다", async () => {
    const task = Promise.withResolvers<Awaited<ReturnType<typeof trace>>>();
    const load = vi.fn(() => task.promise);
    render(<OpsLogConsole loadLogs={list} loadTimeline={load} />);
    await waitFor(() => expect(load).toHaveBeenCalled());
    fireEvent.click(screen.getByText("캐시 조회"));
    task.resolve(await trace(id, new AbortController().signal));
    await screen.findByRole("heading", { name: "캐시 조회" });
    expect(screen.queryByText("경고 도착")).toBeNull();
  });
  it("다른 요청 ID 응답을 거절하고 재시도로 회복한다", async () => {
    const load = vi.fn(trace).mockResolvedValueOnce({ data: { items: [], request_id: "different" }, meta });
    render(<OpsLogConsole loadLogs={list} loadTimeline={load} />);
    fireEvent.click(await screen.findByText("다시 조회"));
    await screen.findByText("경고 도착");
  });
});

it("로그와 요청 기록을 읽지 못하면 요청 번호만 꺼내 보이고 서버 원문은 숨긴다", async () => {
  const failed = Object.assign(new Error("private"), { requestId: "req-list-1" });
  const loadLogs = vi.fn(list).mockRejectedValueOnce(failed);
  const loadTimeline = vi.fn(trace).mockRejectedValueOnce(new Error("private (요청 번호 req-trace-2)"));
  render(<OpsLogConsole loadLogs={loadLogs} loadTimeline={loadTimeline} />);
  const logs = await screen.findByRole("alert");
  expect(logs).toHaveTextContent("로그를 불러오지 못했습니다.요청 번호req-list-1");
  expect(within(logs).getByRole("button", { name: "요청 번호 복사" })).toBeTruthy();
  expect(logs).not.toHaveTextContent("private");
  fireEvent.click(within(logs).getByText("다시 조회"));
  await screen.findByText("req-trace-2");
  const timeline = screen.getByRole("alert");
  expect(timeline).toHaveTextContent("요청 기록을 불러오지 못했습니다.요청 번호req-trace-2");
  expect(timeline).not.toHaveTextContent("private");
});

it("번호가 없는 실패에는 문구만 보인다", async () => {
  render(<OpsLogConsole loadLogs={async () => { throw new Error("private"); }} loadTimeline={trace} />);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("로그를 불러오지 못했습니다.");
  expect(alert).not.toHaveTextContent(/요청 번호|private/);
});

it("검색 한도 오류는 서버 원문을 숨기고 앱의 범위 안내를 표시한다", async () => {
  const load = async () => { throw { code: "LOG_SEARCH_LIMIT", message: "private" }; };
  render(<OpsLogConsole loadLogs={load} loadTimeline={trace} searchLimitNote="15분으로 좁혀 주세요." />);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("15분으로 좁혀 주세요.");
  expect(alert.textContent).not.toContain("private");
});
it("다음 쪽에서 검색을 계속할 수 있는 부분 결과는 전체 빈 결과와 구분한다", async () => {
  const load = async () => ({
    data: { items: [] },
    meta: { ...meta, page: { page_size:9, next_cursor:"more" },
      sources: [{name:"logs.search",status:"stale" as const,reason:"LOG_SEARCH_LIMIT",checked_at:at}] }
  });
  render(<OpsLogConsole loadLogs={load} loadTimeline={trace} scopeNote="원천별 표본" />);
  await screen.findByText(/다음 페이지에서 검색/);
  expect(screen.getByText("원천별 표본")).toBeTruthy();
  expect(screen.getByLabelText("다음 페이지").hasAttribute("disabled")).toBe(false);
  expect(screen.queryByText("조건에 맞는 기록이 없습니다.")).toBeNull();
});

it("첫 쪽에서 같은 조건으로 새로고침해 새 행을 받는다", async () => {
  const read = vi.fn().mockResolvedValueOnce({ data: { items: [row] }, meta })
    .mockResolvedValueOnce({ data: { items: [next] }, meta });
  render(<OpsLogConsole loadLogs={read} loadTimeline={trace} />);
  await screen.findAllByText(row.message);
  fireEvent.click(screen.getByRole("button", { name: "로그 새로고침" }));
  await screen.findAllByText(next.message);
  expect(read).toHaveBeenCalledTimes(2);
  expect(read.mock.calls[1]?.[0]).toEqual(read.mock.calls[0]?.[0]);
});
