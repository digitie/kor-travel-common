// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { OpsLiveEvent, OpsLogRecord } from "../src/ops-contract.gen";
import { createOpsLogTailFeed, logRecordFromLiveEvent, logTailFilter, matchesLogFilters } from "../src/ops-explorer-model";
import type { OpsPage } from "../src/ops-explorer-parts";
import { LogExplorer, type OpsLogPageRequest } from "../src/ops-log-viewer";

const log = (id: string, extra: Partial<OpsLogRecord> = {}): OpsLogRecord => ({
  log_id: id, source: "system", level: "ERROR", at: "2026-12-12T10:00:00.000+09:00", message: `msg ${id}`,
  logger: "app.mod", event: "x.failed", request_id: null, run_id: null, ...extra,
});

const tail = (record: OpsLogRecord, seq: string | null = null): OpsLiveEvent => ({
  type: "event", sub_ids: ["logs"], topic: "log.tail", key: record.log_id, seq, ts: record.at, kind: "log.line",
  data: record as unknown as Record<string, unknown>,
});

function setup(pages: Record<string, OpsPage<OpsLogRecord>> = { first: { items: [log("a"), log("b")], nextCursor: "c2" } }) {
  const fetchPage = vi.fn(async (request: OpsLogPageRequest) => pages[request.cursor ?? "first"] ?? { items: [], nextCursor: null });
  const feed = createOpsLogTailFeed();
  const view = render(<LogExplorer fetchPage={fetchPage} live={feed} searchDebounceMs={0}
    requestHref={(id) => `/ops/timeline/${id}`} runHref={(id) => `javascript:alert('${id}')`} />);
  return { fetchPage, feed, ...view };
}

const messages = (container: HTMLElement) => [...container.querySelectorAll('[data-slot="ops-log-message"]')].map((n) => n.textContent);

describe("LogExplorer", () => {
  it("실시간 로그 JSON에서도 메시지는 가리고 행의 요청 ID만 보존한다", async () => {
    const { container, feed } = setup();
    await waitFor(() => expect(messages(container)).toEqual(["msg a", "msg b"]));
    const request_id = "00000a02-1234-4123-8123-abcdefabcdef";
    act(() => feed.push(tail(log("live", { request_id, message: `${request_id} 010-1234-5678` }))));
    fireEvent.click(await screen.findByRole("button", { name: "로그 live JSON 보기" }));
    const dialog = await screen.findByRole("dialog");
    expect(JSON.parse(dialog.querySelector("pre")!.textContent!)).toMatchObject({
      request_id, message: `${request_id} [REDACTED:pii]`,
    });
  });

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
    expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("일시정지됨");
    await screen.findByText("새 로그 2건 대기");

    fireEvent.click(screen.getByRole("button", { name: "실시간 재개" }));
    expect(messages(container)).toEqual(["msg p2", "msg p1", "msg n1", "msg a", "msg b"]);
    expect(container.querySelector('[data-slot="ops-log-tail-status"]')?.textContent).toBe("실시간 수신 중");
  });

  it("보존 상한을 넘으면 오래된 실시간 줄부터 버리고, 스냅샷과의 빈틈을 알리며 다시 읽기를 준다", async () => {
    const fetchPage = vi.fn(async () => ({ items: [log("s1")], nextCursor: null }));
    const feed = createOpsLogTailFeed();
    const { container } = render(<LogExplorer fetchPage={fetchPage} live={feed} maxLiveRows={2} searchDebounceMs={0} />);
    await waitFor(() => expect(messages(container)).toEqual(["msg s1"]));
    act(() => { for (const id of ["1", "2", "3"]) feed.push(tail(log(id))); });
    await waitFor(() => expect(messages(container)).toEqual(["msg 3", "msg 2", "msg s1"]));
    const note = container.querySelector('[data-slot="ops-log-tail-omitted"]') as HTMLElement;
    expect(note.textContent).toContain("1건을 생략");
    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    act(() => { feed.push(tail(log("4"))); feed.push(tail(log("5"))); feed.push(tail(log("6"))); });
    // 일시정지 중에는 보던 줄을 지우지 않고, 대기 줄만 상한(2)까지 남긴다(가장 오래된 대기 줄 4를 버림).
    expect(messages(container)).toEqual(["msg 3", "msg 2", "msg s1"]);
    await screen.findByText("새 로그 2건 대기");
    expect(container.querySelector('[data-slot="ops-log-tail-omitted"]')?.textContent).toContain("2건을 생략");
    fireEvent.click(screen.getByRole("button", { name: "실시간 재개" }));
    expect(messages(container)).toEqual(["msg 6", "msg 5", "msg s1"]);
    expect(container.querySelector('[data-slot="ops-log-tail-omitted"]')?.textContent).toContain("4건을 생략");
    fireEvent.click(within(container.querySelector('[data-slot="ops-log-tail-omitted"]') as HTMLElement)
      .getByRole("button", { name: "처음부터 다시 읽기" }));
    await waitFor(() => expect(fetchPage).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(messages(container)).toEqual(["msg s1"]));
    expect(container.querySelector('[data-slot="ops-log-tail-omitted"]')).toBeNull();
  });

  it("스냅샷을 읽는 중에 온 줄은 모았다가 합친다 — seq ≤ liveCursor는 스냅샷에 든 줄이라 버린다", async () => {
    let release: (page: OpsPage<OpsLogRecord>) => void = () => {};
    const fetchPage = vi.fn()
      .mockResolvedValueOnce({ items: [log("a")], nextCursor: null, liveCursor: "10", ledgerId: "L" })
      .mockImplementationOnce(() => new Promise<OpsPage<OpsLogRecord>>((resolve) => { release = resolve; }));
    const feed = createOpsLogTailFeed();
    const onSnapshot = vi.fn();
    const { container, rerender } = render(<LogExplorer fetchPage={fetchPage} live={feed} onSnapshot={onSnapshot} refreshKey={1} searchDebounceMs={0} />);
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    expect(onSnapshot).toHaveBeenLastCalledWith({ filters: { source: "system" }, liveCursor: "10", ledgerId: "L" });
    rerender(<LogExplorer fetchPage={fetchPage} live={feed} onSnapshot={onSnapshot} refreshKey={2} searchDebounceMs={0} />);
    await waitFor(() => expect(fetchPage).toHaveBeenCalledTimes(2));
    act(() => { feed.push(tail(log("in-snap"), "11")); feed.push(tail(log("late"), "13")); });
    await act(async () => { release({ items: [log("in-snap"), log("a")], nextCursor: null, liveCursor: "12", ledgerId: "L" }); });
    await waitFor(() => expect(messages(container)).toEqual(["msg late", "msg in-snap", "msg a"]));
    expect(onSnapshot).toHaveBeenLastCalledWith({ filters: { source: "system" }, liveCursor: "12", ledgerId: "L" });
    act(() => feed.push(tail(log("old-replay"), "12"))); // 스냅샷 경계 이하 재생은 버린다
    expect(messages(container)).toEqual(["msg late", "msg in-snap", "msg a"]);
  });

  it("스냅샷 응답 뒤 커밋 전에 온 줄도 잃지 않는다(경계는 tail 상태에서 판정)", async () => {
    let release: (page: OpsPage<OpsLogRecord>) => void = () => {};
    const fetchPage = vi.fn()
      .mockResolvedValueOnce({ items: [log("a")], nextCursor: null, liveCursor: "10" })
      .mockImplementationOnce(() => new Promise<OpsPage<OpsLogRecord>>((resolve) => { release = resolve; }));
    const feed = createOpsLogTailFeed();
    const { container, rerender } = render(<LogExplorer fetchPage={fetchPage} live={feed} refreshKey={1} searchDebounceMs={0} />);
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    rerender(<LogExplorer fetchPage={fetchPage} live={feed} refreshKey={2} searchDebounceMs={0} />);
    await waitFor(() => expect(fetchPage).toHaveBeenCalledTimes(2));
    await act(async () => {
      release({ items: [log("a")], nextCursor: null, liveCursor: "11" });
      await Promise.resolve();
      await Promise.resolve();
      feed.push(tail(log("gap"), "12")); // 응답 콜백은 돌았고 렌더는 아직
    });
    await waitFor(() => expect(messages(container)).toEqual(["msg gap", "msg a"]));
    act(() => feed.push(tail(log("next"), "13")));
    await waitFor(() => expect(messages(container)).toEqual(["msg next", "msg gap", "msg a"]));
  });

  it("읽는 중 상한을 넘어 버린 줄이 스냅샷에 들어 있으면 생략으로 세지 않는다", async () => {
    let release: (page: OpsPage<OpsLogRecord>) => void = () => {};
    const fetchPage = vi.fn()
      .mockResolvedValueOnce({ items: [], nextCursor: null, liveCursor: "1" })
      .mockImplementationOnce(() => new Promise<OpsPage<OpsLogRecord>>((resolve) => { release = resolve; }));
    const feed = createOpsLogTailFeed();
    const { container, rerender } = render(<LogExplorer fetchPage={fetchPage} live={feed} maxLiveRows={2} refreshKey={1} searchDebounceMs={0} />);
    await waitFor(() => expect(fetchPage).toHaveBeenCalledTimes(1));
    rerender(<LogExplorer fetchPage={fetchPage} live={feed} maxLiveRows={2} refreshKey={2} searchDebounceMs={0} />);
    await waitFor(() => expect(fetchPage).toHaveBeenCalledTimes(2));
    act(() => { feed.push(tail(log("1"), "5")); feed.push(tail(log("2"), "6")); feed.push(tail(log("3"), "7")); });
    await act(async () => { release({ items: [log("1")], nextCursor: null, liveCursor: "5" }); });
    await waitFor(() => expect(messages(container)).toEqual(["msg 3", "msg 2", "msg 1"]));
    expect(container.querySelector('[data-slot="ops-log-tail-omitted"]')).toBeNull();
  });

  it("조회 오류가 이어지는 동안 받은 줄은 유계로만 두고, 다음 성공 때 생략으로 센다", async () => {
    const fetchPage = vi.fn()
      .mockRejectedValueOnce(new Error("down"))
      .mockResolvedValueOnce({ items: [], nextCursor: null, liveCursor: "0" });
    const feed = createOpsLogTailFeed();
    const { container } = render(<LogExplorer fetchPage={fetchPage} live={feed} maxLiveRows={2} searchDebounceMs={0} />);
    await screen.findByRole("alert");
    act(() => { for (let i = 1; i <= 50; i += 1) feed.push(tail(log(`e${i}`), String(i))); });
    fireEvent.click(within(screen.getByRole("alert")).getByRole("button", { name: "다시 시도" }));
    await waitFor(() => expect(fetchPage).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(messages(container)).toEqual([]));
    expect(container.querySelector('[data-slot="ops-log-tail-omitted"]')).toBeNull(); // 새 스냅샷 기준으로 다시 모은다
  });

  it("필터가 바뀌면 옛 행·옛 cursor를 보이지 않고, A→B→A에서도 옛 2쪽 cursor가 되살아나지 않는다", async () => {
    let releaseB: (page: OpsPage<OpsLogRecord>) => void = () => {};
    const fetchPage = vi.fn(async (request: OpsLogPageRequest) => {
      if (request.filters.min_level === "ERROR") return new Promise<OpsPage<OpsLogRecord>>((resolve) => { releaseB = resolve; });
      return request.cursor === "c2" ? { items: [log("z")], nextCursor: null } : { items: [log("a")], nextCursor: "c2" };
    });
    const { container } = render(<LogExplorer fetchPage={fetchPage} searchDebounceMs={0} />);
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    await waitFor(() => expect(messages(container)).toEqual(["msg z"]));
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "ERROR" } });
    await waitFor(() => expect(messages(container)).toEqual([]));
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    await act(async () => { releaseB({ items: [log("e")], nextCursor: "e2" }); });
    await waitFor(() => expect(messages(container)).toEqual(["msg e"]));
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "" } });
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
    expect(fetchPage).toHaveBeenLastCalledWith({ cursor: null, pageSize: 50, filters: { source: "system" } }, expect.any(AbortSignal));
  });

  it("늦게 온 옛 응답은 버린다", async () => {
    const resolvers: Array<(page: OpsPage<OpsLogRecord>) => void> = [];
    const fetchPage = vi.fn(() => new Promise<OpsPage<OpsLogRecord>>((resolve) => { resolvers.push(resolve); }));
    const { container } = render(<LogExplorer fetchPage={fetchPage} searchDebounceMs={0} />);
    await waitFor(() => expect(resolvers).toHaveLength(1));
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "ERROR" } });
    await waitFor(() => expect(resolvers).toHaveLength(2));
    await act(async () => { resolvers[1]?.({ items: [log("new")], nextCursor: null }); });
    await act(async () => { resolvers[0]?.({ items: [log("stale")], nextCursor: null }); });
    expect(messages(container)).toEqual(["msg new"]);
  });

  it("검색어를 지우고 다시 입력해도 옛 검색어로 다시 읽지 않는다", async () => {
    vi.useFakeTimers();
    try {
      const fetchPage = vi.fn(async (_request: OpsLogPageRequest) => ({ items: [], nextCursor: null }));
      render(<LogExplorer fetchPage={fetchPage} />);
      await act(async () => { await vi.runOnlyPendingTimersAsync(); });
      const input = screen.getByLabelText("검색");
      fireEvent.change(input, { target: { value: "alpha" } });
      await act(async () => { await vi.advanceTimersByTimeAsync(400); });
      fireEvent.change(input, { target: { value: "" } });
      await act(async () => { await vi.advanceTimersByTimeAsync(10); });
      fireEvent.change(input, { target: { value: "b" } });
      await act(async () => { await vi.advanceTimersByTimeAsync(400); });
      expect(fetchPage.mock.calls.map(([request]) => request.filters.q ?? null)).toEqual([null, "alpha", null, "b"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("제어형 필터는 onFiltersChange로만 바뀌고, 검색어 debounce 뒤 한 번 읽는다", async () => {
    vi.useFakeTimers();
    try {
      const fetchPage = vi.fn(async () => ({ items: [], nextCursor: null }));
      const change = vi.fn();
      const { rerender } = render(<LogExplorer fetchPage={fetchPage} filters={{ source: "run" }} onFiltersChange={change} />);
      await act(async () => { await vi.runOnlyPendingTimersAsync(); });
      expect(fetchPage).toHaveBeenLastCalledWith(expect.objectContaining({ filters: { source: "run" } }), expect.any(AbortSignal));
      fireEvent.change(screen.getByLabelText("검색"), { target: { value: "boom" } });
      expect(change).toHaveBeenLastCalledWith({ source: "run", q: "boom" });
      rerender(<LogExplorer fetchPage={fetchPage} filters={{ source: "run", q: "boom" }} onFiltersChange={change} />);
      const calls = fetchPage.mock.calls.length;
      await act(async () => { await vi.advanceTimersByTimeAsync(299); });
      expect(fetchPage.mock.calls.length).toBe(calls);
      await act(async () => { await vi.advanceTimersByTimeAsync(1); });
      expect(fetchPage).toHaveBeenLastCalledWith(expect.objectContaining({ filters: { source: "run", q: "boom" } }), expect.any(AbortSignal));
    } finally {
      vi.useRealTimers();
    }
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
    expect(dagster.textContent).toContain("응답 시간 초과");
    expect(dagster.textContent).not.toContain("TIMEOUT");
    expect(screen.getByRole("note").textContent).toContain("불완전");
  });

  it("조회 실패는 원문 없이 알리고 다시 시도한다", async () => {
    const fetchPage = vi.fn().mockRejectedValueOnce(new Error("https://h.test/?q=leak-marker-91")).mockResolvedValue({ items: [log("a")], nextCursor: null });
    // 오류 화면에서는 다음 쪽으로 가지 않는다(옛 cursor 재사용 금지).
    const { container } = render(<LogExplorer fetchPage={fetchPage} searchDebounceMs={0} />);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("로그를 불러오지 못했습니다.");
    expect(container.textContent).not.toContain("leak-marker-91");
    fireEvent.click(within(alert).getByRole("button", { name: "다시 시도" }));
    await waitFor(() => expect(messages(container)).toEqual(["msg a"]));
  });

  it("행 JSON 보기는 가린 값을 보인다", async () => {
    const { container } = setup({ first: { items: [log("a", { detail: { credential: "k-1", url: "https://h.test/?serviceKey=abc" } })], nextCursor: null } });
    await waitFor(() => expect(messages(container)).toHaveLength(1));
    fireEvent.click(screen.getByRole("button", { name: "로그 a JSON 보기" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog.textContent).not.toContain("k-1");
    expect(dialog.textContent).not.toContain("serviceKey=abc");
  });
});

describe("log.tail 도우미", () => {
  it("이벤트 → OpsLogRecord, 모양이 틀리면 null, 다른 topic은 무시", () => {
    expect(logRecordFromLiveEvent(tail(log("a")))?.log_id).toBe("a");
    expect(logRecordFromLiveEvent({ data: { log_id: "a", source: "system", level: "WARN", at: "x", message: "m" } })).toBeNull();
    expect(logRecordFromLiveEvent({ data: { log_id: "a", source: "x", level: "INFO", at: "x", message: "m" } })).toBeNull();
    const feed = createOpsLogTailFeed();
    const listener = vi.fn();
    const off = feed.subscribe(listener);
    feed.push({ ...tail(log("a")), topic: "dagster.run" });
    expect(listener).not.toHaveBeenCalled();
    feed.push(tail(log("a"), "7"));
    expect(listener).toHaveBeenCalledTimes(1);
    expect(listener.mock.calls[0]?.[0]).toMatchObject({ seq: "7", record: { log_id: "a" } });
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

it("조회 직전 커서보다 새 이벤트도 목록에 포함된 기록이면 한 번만 표시한다", async () => {
  const { container, feed } = setup({first:{ items:[log("overlap")], nextCursor:null, liveCursor:"10" }});
  await screen.findByText("msg overlap");
  act(() => feed.push(tail(log("overlap"),"11")));
  expect(messages(container)).toEqual(["msg overlap"]);
});

describe("실시간 표시 프레임의 수명", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it("표시 전에 정지하면 도착한 줄까지 확정하고, 재개하면 아직 세지 않은 대기 줄도 합친다", async () => {
    const { feed, container } = setup({ first: { items: [log("기준")], nextCursor: null, liveCursor: "10" } });
    await act(async () => {});
    act(() => {
      feed.push(tail(log("1"), "11"));
      feed.push(tail(log("2"), "12"));
      feed.push(tail(log("2"), "12"));
      feed.push(tail(log("경계"), "10"));
    });
    expect(messages(container)).toEqual(["msg 1", "msg 기준"]);
    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    expect(messages(container)).toEqual(["msg 2", "msg 1", "msg 기준"]);
    act(() => {
      feed.push(tail(log("3"), "13"));
      feed.push(tail(log("4"), "14"));
      feed.push(tail(log("4"), "14"));
    });
    expect(screen.getByText("새 로그 1건 대기")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "실시간 재개" }));
    expect(messages(container)).toEqual(["msg 4", "msg 3", "msg 2", "msg 1", "msg 기준"]);
    act(() => feed.push(tail(log("5"), "15")));
    act(() => { vi.advanceTimersByTime(200); });
    expect(messages(container)).toEqual(["msg 5", "msg 4", "msg 3", "msg 2", "msg 1", "msg 기준"]);
  });

  it("타이머가 지연되는 동안 정지한 줄은 기본 상한 500건만 보존하고 생략 수를 표시한다", async () => {
    const { feed, container } = setup();
    await act(async () => {});
    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    const timers = vi.getTimerCount();
    act(() => {
      for (let i = 0; i < 1500; i++) feed.push(tail(log(String(i))));
      feed.push(tail(log("1499")));
    });
    expect(vi.getTimerCount()).toBe(timers + 1);
    act(() => { vi.advanceTimersByTime(100); });
    expect(screen.getByText("새 로그 500건 대기")).toBeVisible();
    expect(screen.getByRole("note")).toHaveTextContent("1000건을 생략");
    expect(messages(container)).toEqual(["msg a", "msg b"]);
  });

  it("공급원 교체와 구독 해제 뒤에는 이전 줄·대기·타이머를 남기지 않는다", async () => {
    const first = createOpsLogTailFeed();
    const second = createOpsLogTailFeed();
    const fetchPage = vi.fn(async () => ({ items: [log("기준")], nextCursor: null, liveCursor: "10" }));
    const { container, rerender, unmount } = render(<LogExplorer fetchPage={fetchPage} live={first} />);
    await act(async () => {});
    act(() => first.push(tail(log("이전"), "11")));
    fireEvent.click(screen.getByRole("button", { name: "일시정지" }));
    act(() => {
      first.push(tail(log("대기"), "12"));
      first.push(tail(log("표시 전"), "13"));
    });
    rerender(<LogExplorer fetchPage={fetchPage} live={second} />);
    expect(screen.queryByText("실시간 재개")).toBeNull();
    act(() => {
      first.push(tail(log("늦은 줄"), "14"));
      second.push(tail(log("경계"), "10"));
      second.push(tail(log("기준"), "11"));
      second.push(tail(log("새 줄"), "12"));
    });
    expect(messages(container)).toEqual(["msg 새 줄", "msg 기준"]);
    act(() => { vi.advanceTimersByTime(200); });
    expect(messages(container)).toEqual(["msg 새 줄", "msg 기준"]);
    act(() => {
      second.push(tail(log("새 줄 2"), "13"));
      second.push(tail(log("새 줄 3"), "14"));
    });
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("필터가 바뀌면 이전 프레임을 버리고 새 경계를 적용한 첫 줄을 바로 표시한다", async () => {
    const { feed, container, fetchPage } = setup();
    await act(async () => {});
    act(() => {
      feed.push(tail(log("이전")));
      feed.push(tail(log("이전 대기")));
    });
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "ERROR" } });
    await act(async () => {});
    expect(fetchPage).toHaveBeenCalledTimes(2);
    act(() => {
      feed.push(tail(log("수준 미달", { level: "INFO" })));
      feed.push(tail(log("변경 뒤")));
    });
    expect(messages(container)).toEqual(["msg 변경 뒤", "msg a", "msg b"]);
    act(() => { vi.advanceTimersByTime(200); });
    expect(messages(container)).toEqual(["msg 변경 뒤", "msg a", "msg b"]);
  });
});
