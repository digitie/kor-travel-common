// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { LiveEvent, LogRecord } from "../src/ops-contract.gen";
import type { OpsPage } from "../src/ops-explorer-parts";
import { LogExplorer, createOpsLogTailFeed, logRecordFromLiveEvent, logTailFilter, matchesLogFilters,
  type OpsLogPageRequest } from "../src/ops-log-viewer";

const log = (id: string, extra: Partial<LogRecord> = {}): LogRecord => ({
  log_id: id, source: "system", level: "ERROR", at: "2026-12-12T10:00:00.000+09:00", message: `msg ${id}`,
  logger: "app.mod", event: "x.failed", request_id: null, run_id: null, ...extra,
});

const tail = (record: LogRecord): LiveEvent => ({
  type: "event", sub_ids: ["logs"], topic: "log.tail", key: record.log_id, seq: "1", ts: record.at, kind: "log.line",
  data: record as unknown as Record<string, unknown>,
});

function setup(pages: Record<string, OpsPage<LogRecord>> = { first: { items: [log("a"), log("b")], nextCursor: "c2" } }) {
  const fetchPage = vi.fn(async (request: OpsLogPageRequest) => pages[request.cursor ?? "first"] ?? { items: [], nextCursor: null });
  const feed = createOpsLogTailFeed();
  const view = render(<LogExplorer fetchPage={fetchPage} live={feed} searchDebounceMs={0}
    requestHref={(id) => `/ops/timeline/${id}`} runHref={(id) => `javascript:alert('${id}')`} />);
  return { fetchPage, feed, ...view };
}

const messages = (container: HTMLElement) => [...container.querySelectorAll('[data-slot="ops-log-message"]')].map((n) => n.textContent);

describe("LogExplorer", () => {
  it("첫 쪽을 읽고 수준은 레지스트리 배지, 요청 ID는 교차 링크, 안전하지 않은 주소는 텍스트", async () => {
    const { container, fetchPage } = setup({ first: { items: [log("a", { request_id: "req-1", run_id: "run-1", level: "WARNING" })], nextCursor: null } });
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    expect(fetchPage.mock.calls[0]?.[0]).toEqual({ cursor: null, pageSize: 50, filters: { source: "system" } });
    expect(container.querySelector('[data-domain="log_level"]')).toHaveAttribute("data-tone", "warning");
    expect(container.querySelector('[data-domain="log_level"]')?.textContent).toBe("경고");
    expect(screen.getByRole("link", { name: "req-1" })).toHaveAttribute("href", "/ops/timeline/req-1");
    expect(screen.queryByRole("link", { name: "run-1" })).toBeNull();
    expect(screen.getByTitle("run-1").tagName).toBe("SPAN");
  });

  it("메시지는 텍스트로만 그린다(HTML 주입 없음)", async () => {
    const { container } = setup({ first: { items: [log("x", { message: "<img src=x onerror=alert(1)><b>bold</b>" })], nextCursor: null } });
    await waitFor(() => expect(messages(container)).toHaveLength(1));
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
    expect(messages(container)[0]).toBe("<img src=x onerror=alert(1)><b>bold</b>");
  });

  it("cursor 다음·처음, 필터를 바꾸면 첫 쪽으로", async () => {
    const { fetchPage, container } = setup({
      first: { items: [log("a")], nextCursor: "c2" },
      c2: { items: [log("z")], nextCursor: null },
    });
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    await waitFor(() => expect(messages(container)).toEqual(["msg z"]));
    expect(fetchPage).toHaveBeenLastCalledWith(expect.objectContaining({ cursor: "c2" }), expect.any(AbortSignal));
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "ERROR" } });
    await waitFor(() => expect(fetchPage).toHaveBeenLastCalledWith(
      { cursor: null, pageSize: 50, filters: { source: "system", min_level: "ERROR" } }, expect.any(AbortSignal)));
    fireEvent.change(screen.getByLabelText("검색"), { target: { value: " timeout " } });
    await waitFor(() => expect(fetchPage).toHaveBeenLastCalledWith(
      expect.objectContaining({ filters: { source: "system", min_level: "ERROR", q: "timeout" } }), expect.any(AbortSignal)));
  });

  it("원천 탭(source)을 바꾸면 그 원천으로 다시 읽는다", async () => {
    const { fetchPage } = setup();
    await waitFor(() => expect(fetchPage).toHaveBeenCalled());
    const tab = screen.getByRole("tab", { name: "감사" });
    fireEvent.mouseDown(tab, { button: 0 });
    fireEvent.click(tab);
    await waitFor(() => expect(fetchPage).toHaveBeenLastCalledWith(
      expect.objectContaining({ filters: { source: "audit" } }), expect.any(AbortSignal)));
  });

  it("실시간 줄은 맨 위에 더하고, 일시정지 중에는 대기 건수만 세며 재개하면 한 번에 넣는다", async () => {
    const { container, feed } = setup();
    await waitFor(() => expect(messages(container)).toEqual(["msg a", "msg b"]));
    act(() => feed.push(tail(log("n1"))));
    expect(messages(container)).toEqual(["msg n1", "msg a", "msg b"]);
    act(() => feed.push(tail(log("n1")))); // 같은 log_id 재생은 한 번만
    act(() => feed.push(tail(log("a"))));
    expect(messages(container)).toEqual(["msg n1", "msg a", "msg b"]);

    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    act(() => { feed.push(tail(log("p1"))); feed.push(tail(log("p2"))); });
    expect(messages(container)).toEqual(["msg n1", "msg a", "msg b"]);
    expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("일시정지됨 · 새 로그 2건 대기");

    fireEvent.click(screen.getByRole("button", { name: "실시간 재개" }));
    expect(messages(container)).toEqual(["msg p2", "msg p1", "msg n1", "msg a", "msg b"]);
    expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("실시간 tail 중");
  });

  it("일시정지 대기분은 보존 상한을 넘으면 오래된 것부터 버리고 그 사실을 알린다", async () => {
    const fetchPage = vi.fn(async () => ({ items: [], nextCursor: null }));
    const feed = createOpsLogTailFeed();
    const { container } = render(<LogExplorer fetchPage={fetchPage} live={feed} maxLiveRows={2} searchDebounceMs={0} />);
    await waitFor(() => expect(fetchPage).toHaveBeenCalled());
    await waitFor(() => expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("실시간 tail 중"));
    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    act(() => { for (const id of ["1", "2", "3"]) feed.push(tail(log(id))); });
    expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("일시정지됨 · 새 로그 3건 대기(최근 2건만 보존)");
    fireEvent.click(screen.getByRole("button", { name: "실시간 재개" }));
    expect(messages(container)).toEqual(["msg 3", "msg 2"]);
  });

  it("필터에 맞지 않는 실시간 줄·첫 쪽이 아닐 때의 줄은 넣지 않는다", async () => {
    const { container, feed } = setup({ first: { items: [log("a")], nextCursor: "c2" }, c2: { items: [log("z")], nextCursor: null } });
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    act(() => feed.push(tail(log("other", { source: "audit" }))));
    expect(messages(container)).toEqual(["msg a"]);
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    await waitFor(() => expect(messages(container)).toEqual(["msg z"]));
    act(() => feed.push(tail(log("late"))));
    expect(messages(container)).toEqual(["msg z"]);
    expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("첫 쪽에서만 실시간 줄을 더합니다.");
  });

  it("원천 상태 띠: unavailable 원천은 보이고 불완전 결과 안내", async () => {
    const { container } = setup({ first: { items: [], nextCursor: null, sources: [
      { name: "ops_log", status: "ok", checked_at: "2026-12-12T10:00:00.000+09:00" },
      { name: "dagster", status: "unavailable", checked_at: "2026-12-12T10:00:00.000+09:00", reason: "TIMEOUT" },
    ] } });
    await waitFor(() => expect(container.querySelector('[data-slot="ops-sources-strip"]')).not.toBeNull());
    const dagster = container.querySelector('[data-slot="ops-source"][data-name="dagster"]') as HTMLElement;
    expect(within(dagster).getByText("확인 불가")).toBeInTheDocument();
    expect(dagster.textContent).toContain("사유 TIMEOUT");
    expect(screen.getByRole("note").textContent).toContain("불완전");
  });

  it("조회 실패는 원문 없이 알리고 다시 시도한다", async () => {
    const fetchPage = vi.fn().mockRejectedValueOnce(new Error("https://h.test/?token=secret")).mockResolvedValue({ items: [log("a")], nextCursor: null });
    const { container } = render(<LogExplorer fetchPage={fetchPage} searchDebounceMs={0} />);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("로그를 불러오지 못했습니다.");
    expect(container.textContent).not.toContain("secret");
    fireEvent.click(within(alert).getByRole("button", { name: "다시 시도" }));
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
  });

  it("행 JSON 보기는 가린 값을 보인다", async () => {
    const { container } = setup({ first: { items: [log("a", { detail: { api_key: "k-1", url: "https://h.test/?serviceKey=abc" } })], nextCursor: null } });
    await waitFor(() => expect(messages(container)).toHaveLength(1));
    fireEvent.click(screen.getByRole("button", { name: "로그 a JSON 보기" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog.textContent).not.toContain("k-1");
    expect(dialog.textContent).not.toContain("serviceKey=abc");
  });
});

describe("log.tail 도우미", () => {
  it("이벤트 → LogRecord, 모양이 틀리면 null, 다른 topic은 무시", () => {
    expect(logRecordFromLiveEvent(tail(log("a")))?.log_id).toBe("a");
    expect(logRecordFromLiveEvent({ data: { log_id: "a", source: "system", level: "WARN", at: "x", message: "m" } })).toBeNull();
    expect(logRecordFromLiveEvent({ data: { log_id: "a", source: "x", level: "INFO", at: "x", message: "m" } })).toBeNull();
    const feed = createOpsLogTailFeed();
    const listener = vi.fn();
    const off = feed.subscribe(listener);
    feed.push({ ...tail(log("a")), topic: "dagster.run" });
    expect(listener).not.toHaveBeenCalled();
    feed.push(tail(log("a")));
    expect(listener).toHaveBeenCalledTimes(1);
    off();
    feed.push(tail(log("b")));
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("구독 filter와 지역 필터 판정", () => {
    expect(logTailFilter({ source: "run" })).toEqual({ source: "run" });
    expect(logTailFilter({ source: "run", min_level: "ERROR" })).toEqual({ source: "run", min_level: "ERROR" });
    expect(matchesLogFilters(log("a", { level: "WARNING" }), { source: "system", min_level: "ERROR" })).toBe(false);
    expect(matchesLogFilters(log("a", { level: "CRITICAL" }), { source: "system", min_level: "ERROR" })).toBe(true);
    expect(matchesLogFilters(log("a", { message: "Upstream TIMEOUT" }), { source: "system", q: "timeout" })).toBe(true);
    expect(matchesLogFilters(log("a"), { source: "system", q: "nothing" })).toBe(false);
  });
});
