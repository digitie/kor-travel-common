// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { OpsStatusProvider } from "../src/ops-badges";
import { createOpsStatusRegistry } from "../src/ops-status";
import { CallExplorer, InboundRequestTable, OutboundCallTable, OutboundTargetTable, QuotaBar } from "../src/ops-call-tables";
import type { OpsCallRecord, OpsDependencyStatus, OpsInboundRequestRecord, OpsOutboundTargetStats, OpsTimelineItem } from "../src/ops-contract.gen";
import { DependencyHealthList } from "../src/ops-dependency-health";
import { compareSeq, dependencyStatusFromLiveEvent, effectiveDependencyStatus, formatErrorRate, isSafeOpsHref, isValidRequestId,
  mergeDependencyStatus, quotaLevel, sortTimelineItems } from "../src/ops-explorer-model";
import { OpsRefLink, OpsSourcesStrip } from "../src/ops-explorer-parts";
import { RequestExplorer } from "../src/ops-request-explorer";
import { RequestTimeline } from "../src/ops-request-timeline";

const AT = "2026-12-12T10:00:00.000+09:00";

const call = (id: string, extra: Partial<OpsCallRecord> = {}): OpsCallRecord => ({
  call_id: id, direction: "outbound", target: "data-go-kr", operation: "getVilageFcst", method: "GET",
  url: "https://api.test/VilageFcst?serviceKey=SECRET123&nx=60", status: 200, result_code: "00", duration_ms: 812,
  attempt: 1, started_at: AT, ended_at: AT, request_id: "req-1", run_id: null, ...extra,
});

describe("quota 막대", () => {
  it("비율 경계: 80% 미만 normal, 80% 이상 near, 100% 이상·서버 플래그 exhausted", () => {
    expect(quotaLevel({ used: 79, limit: 100 })).toBe("normal");
    expect(quotaLevel({ used: 80, limit: 100 })).toBe("near");
    expect(quotaLevel({ used: 100, limit: 100 })).toBe("exhausted");
    expect(quotaLevel({ used: 120, limit: 100 })).toBe("exhausted");
    expect(quotaLevel({ used: 1, limit: 100 }, true)).toBe("exhausted");
    expect(quotaLevel(null)).toBe("unknown");
    expect(quotaLevel({ used: 1, limit: 0 })).toBe("unknown");
  });

  it("meter 역할·tone·한도 소진 플래그(레지스트리 라벨)", () => {
    const { container, rerender } = render(<QuotaBar quota={{ used: 50, limit: 100 }} />);
    const meter = screen.getByRole("meter", { name: "quota 사용량" });
    expect(meter).toBeInTheDocument();
    expect(meter).toHaveAttribute("value", "50");
    expect(meter).toHaveAttribute("aria-valuetext", "50 / 100 (50%)");
    expect(container.querySelector('[data-slot="ops-quota"]')).toHaveAttribute("data-tone", "info");

    rerender(<QuotaBar quota={{ used: 90, limit: 100 }} />);
    expect(container.querySelector('[data-slot="ops-quota"]')).toHaveAttribute("data-tone", "warning");
    expect(container.textContent).toContain("한도 임박");

    rerender(<QuotaBar quota={{ used: 1200, limit: 1000 }} />);
    expect(screen.getByRole("meter")).toHaveAttribute("value", "1000");
    expect((container.querySelector('[data-slot="ops-quota-fill"]') as HTMLElement).style.width).toBe("100%");
    const flag = container.querySelector('[data-slot="ops-flag-badge"][data-value="quota_exhausted"]');
    expect(flag?.textContent).toBe("한도 소진");
    expect(flag).toHaveAttribute("data-tone", "warning");

    rerender(<QuotaBar quota={null} exhausted />);
    expect(screen.queryByRole("meter")).toBeNull();
    expect(container.querySelector('[data-value="quota_exhausted"]')).not.toBeNull();
  });

  it("오류율 표기", () => {
    expect(formatErrorRate(0, 0)).toBe("—");
    expect(formatErrorRate(1, 200)).toBe("0.5%");
    expect(formatErrorRate(30, 100)).toBe("30%");
  });
});

describe("호출 표", () => {
  it("한도 임박과 응답 없음의 문구와 색상을 앱의 레지스트리에서 읽는다", () => {
    const registry = createOpsStatusRegistry({
      flag: { quota_near: { label: "잔여량 확인", tone: "info" } },
      call: { no_response: { label: "응답 미수신", tone: "warning" } },
    });
    const { container } = render(<OpsStatusProvider registry={registry}>
      <QuotaBar quota={{ used: 80, limit: 100 }} />
      <OutboundCallTable calls={[call("c1", { status: null, error_class: "ConnectTimeout" })]} />
    </OpsStatusProvider>);
    expect(container.querySelector('[data-slot="ops-quota"]')).toHaveAttribute("data-tone", "info");
    expect(screen.getByText("잔여량 확인")).toHaveClass("text-kt-info");
    expect(screen.getByText("응답 미수신")).toHaveClass("text-kt-warning");
    expect(container.querySelector('[data-slot="ops-call-no-response"]')).toHaveTextContent("ConnectTimeout");
  });

  it("집계 표: 오류율·p95·quota, 대상 선택", () => {
    const onSelect = vi.fn();
    const targets: OpsOutboundTargetStats[] = [
      { target: "data-go-kr", calls: 100, errors: 5, p95_ms: 1500, quota: { used: 9500, limit: 10000 }, quota_exhausted: false },
      { target: "vworld", calls: 0, errors: 0, p95_ms: null, quota: null },
    ];
    const { container } = render(<OutboundTargetTable targets={targets} onSelectTarget={onSelect} selectedTarget="vworld" />);
    const row = container.querySelector('tr[data-target="data-go-kr"]') as HTMLElement;
    expect(row.textContent).toContain("5.0%");
    expect(row.textContent).toContain("1.5초");
    expect(within(row).getByRole("meter", { name: "data-go-kr quota 사용량" })).toBeInTheDocument();
    expect(container.querySelector('tr[data-target="vworld"]')?.textContent).toContain("—");
    fireEvent.click(screen.getByRole("button", { name: "data-go-kr" }));
    expect(onSelect).toHaveBeenCalledWith("data-go-kr");
    expect(screen.getByRole("button", { name: "vworld" })).toHaveAttribute("aria-pressed", "true");
  });

  it("호출 표: http tone(UX-G5.4), 응답 없음, URL은 표에 없고 JSON 보기에서 가린다", async () => {
    const onOpen = vi.fn();
    const request_id = "00000a02-1234-4123-8123-abcdefabcdef";
    const calls = [call("c1", { request_id }), call("c2", { status: 503 }), call("c3", { status: 429 }), call("c4", { status: null, error_class: "ConnectTimeout" })];
    const { container } = render(<OutboundCallTable calls={calls} onOpenCall={onOpen} requestHref={(id) => `/t/${id}`} />);
    const tones = [...container.querySelectorAll('[data-slot="ops-http-status-badge"]')].map((n) => n.getAttribute("data-tone"));
    expect(tones).toEqual(["neutral", "destructive", "warning"]);
    expect(container.querySelector('[data-slot="ops-call-no-response"]')?.textContent).toContain("ConnectTimeout");
    expect(container.textContent).not.toContain("SECRET123");
    fireEvent.click(screen.getByRole("button", { name: "호출 c2 상세" }));
    expect(onOpen).toHaveBeenCalledWith(calls[1]);
    fireEvent.click(screen.getByRole("button", { name: "호출 c1 JSON 보기" }));
    const dialog = await screen.findByRole("dialog");
    expect(JSON.parse(dialog.querySelector("pre")!.textContent!).request_id).toBe(request_id);
    expect(dialog.textContent).toContain("serviceKey=[REDACTED]");
    expect(dialog.textContent).not.toContain("SECRET123");
  });

  it.each(["00000a02-1234-4123-8123-abcdefabcdef", "00000a02-1234-7123-8123-abcdefabcdef",
    "01JABC01012345678DEFABCDEF"])("인바운드 링크·JSON과 복사본에 같은 요청 번호를 쓴다: %s", async request_id => {
    const writeText = vi.fn(async (_text: string) => {});
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const row = { request_log_id: "q1", request_id, at: AT, method: "GET", route: "/v1", status: 200, duration_ms: 1 };
    render(<InboundRequestTable requests={[row]} requestHref={id => "/t/" + id} />);
    expect(screen.getByRole("link", { name: request_id })).toHaveAttribute("href", "/t/" + request_id);
    fireEvent.click(screen.getByRole("button", { name: "요청 " + request_id + " JSON 보기" }));
    const dialog = await screen.findByRole("dialog");
    const raw = dialog.querySelector("pre")!.textContent!;
    expect(JSON.parse(raw)).toEqual(row);
    fireEvent.click(within(dialog).getByRole("button", { name: "JSON 복사" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(raw));
  });

  it("인바운드 표: route·상태·오류 코드·요청 링크", () => {
    const rows: OpsInboundRequestRecord[] = [{ request_log_id: "q1", request_id: "r-9", at: AT, method: "POST", route: "/v1/ops/actions",
      status: 409, duration_ms: 12, actor: "u_1", error_code: "IDEMPOTENCY_IN_PROGRESS" }];
    const { container } = render(<InboundRequestTable requests={rows} requestHref={(id) => `/t/${id}`} />);
    expect(container.textContent).toContain("POST /v1/ops/actions");
    expect(container.querySelector('[data-slot="ops-http-status-badge"]')).toHaveAttribute("data-tone", "warning");
    expect(screen.getByRole("link", { name: "r-9" })).toHaveAttribute("href", "/t/r-9");
  });

  it("CallExplorer: 집계 → 대상 고르면 호출 탭으로 옮겨 그 대상으로 읽는다", async () => {
    const fetchOutbound = vi.fn(async () => ({
      data: { window_from: AT, window_to: AT, targets: [{ target: "data-go-kr", calls: 1, errors: 0, p95_ms: 10, quota: null }] },
      sources: [{ name: "quota", status: "stale" as const, checked_at: AT }],
    }));
    const fetchCalls = vi.fn(async () => ({ items: [call("c1")], nextCursor: "n2" }));
    const { container } = render(<CallExplorer fetchOutbound={fetchOutbound} fetchCalls={fetchCalls} dependencies={[]} />);
    await screen.findByRole("button", { name: "data-go-kr" });
    expect(container.querySelector('[data-slot="ops-sources-partial"]')).not.toBeNull();
    expect(screen.queryByRole("tab", { name: "인바운드 요청" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "data-go-kr" }));
    await waitFor(() => expect(fetchCalls).toHaveBeenLastCalledWith(
      { cursor: null, pageSize: 50, filters: { target: "data-go-kr" } }, expect.any(AbortSignal)));
    expect(await screen.findByRole("button", { name: "호출 c1 JSON 보기" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    await waitFor(() => expect(fetchCalls).toHaveBeenLastCalledWith(
      { cursor: "n2", pageSize: 50, filters: { target: "data-go-kr" } }, expect.any(AbortSignal)));
  });
});

describe("CallExplorer 탭", () => {
  it.each(["outbound", "inbound", "calls"] as const)("첫 조회 실패는 빈 결과와 구별하고 다시 시도할 수 있다 · %s", async (tab) => {
    const fetchOutbound = vi.fn().mockRejectedValueOnce(new Error("내부 오류"))
      .mockResolvedValue({ data: { window_from: AT, window_to: AT, targets: [] } });
    const fetchInbound = vi.fn().mockRejectedValueOnce(new Error("내부 오류")).mockResolvedValue({ items: [], nextCursor: null });
    const fetchCalls = vi.fn().mockRejectedValueOnce(new Error("내부 오류")).mockResolvedValue({ items: [], nextCursor: null });
    const empty = tab === "calls" ? "조건에 맞는 호출이 없습니다."
      : tab === "outbound" ? "집계할 아웃바운드 호출이 없습니다." : "기록된 인바운드 요청이 없습니다.";
    render(<CallExplorer defaultTab={tab} fetchOutbound={fetchOutbound} fetchInbound={fetchInbound} fetchCalls={fetchCalls} />);
    const alert = await screen.findByRole("alert");
    expect(alert).not.toHaveTextContent("내부 오류");
    expect(screen.queryByText(empty)).toBeNull();
    fireEvent.click(within(alert).getByRole("button", { name: "다시 시도" }));
    expect(await screen.findByText(empty)).toBeVisible();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it.each(["outbound", "inbound"] as const)("같은 쪽 재조회 실패 시 이전 행과 오류를 함께 보인다 · %s", async (tab) => {
    const fetchOutbound = vi.fn().mockResolvedValueOnce({ data: {
      window_from: AT, window_to: AT, targets: [{ target: "juso", calls: 3, errors: 0 }],
    } }).mockRejectedValue(new Error());
    const fetchInbound = vi.fn().mockResolvedValueOnce({
      items: [{ request_log_id: "q1", request_id: "req1", at: AT, method: "GET", route: "/geo", status: 200, duration_ms: 1 }],
      nextCursor: null,
    }).mockRejectedValue(new Error());
    const view = (refreshKey: number) =>
      <CallExplorer defaultTab={tab} fetchOutbound={fetchOutbound} fetchInbound={fetchInbound} refreshKey={refreshKey} />;
    const { rerender } = render(view(1));
    const value = tab === "outbound" ? "juso" : "GET /geo";
    await screen.findByText(value);
    const table = screen.getByRole("table");
    const labels = [...table.querySelectorAll("[data-call-field]")];
    expect(labels.map(node => node.getAttribute("data-label"))).toEqual(
      within(table).getAllByRole("columnheader").map(node => node.textContent),
    );
    expect(labels.every(node => node.getAttribute("aria-hidden") === "true" && !node.textContent)).toBe(true);
    rerender(view(2));
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.getByText(value)).toBeVisible();
  });

  it("열지 않은 탭은 읽지 않고, 한 번 연 탭은 오가도 다시 읽지 않는다", async () => {
    const fetchOutbound = vi.fn(async () => ({ data: { window_from: AT, window_to: AT, targets: [] } }));
    const fetchInbound = vi.fn(async () => ({ items: [], nextCursor: null }));
    render(<CallExplorer fetchOutbound={fetchOutbound} fetchInbound={fetchInbound} />);
    await waitFor(() => expect(fetchOutbound).toHaveBeenCalledTimes(1));
    expect(fetchInbound).not.toHaveBeenCalled();
    const inbound = screen.getByRole("tab", { name: "인바운드 요청" });
    fireEvent.mouseDown(inbound, { button: 0 });
    fireEvent.click(inbound);
    await waitFor(() => expect(fetchInbound).toHaveBeenCalledTimes(1));
    const outbound = screen.getByRole("tab", { name: "상위 API별" });
    fireEvent.mouseDown(outbound, { button: 0 });
    fireEvent.click(outbound);
    fireEvent.mouseDown(inbound, { button: 0 });
    fireEvent.click(inbound);
    expect(fetchOutbound).toHaveBeenCalledTimes(1);
    expect(fetchInbound).toHaveBeenCalledTimes(1);
  });
});

describe("의존성 상태", () => {
  const now = Date.parse("2026-12-12T10:10:00+09:00");
  it("모르는 값·해석할 수 없는 시각·오래된 ok는 정상으로 보이지 않는다", () => {
    expect(effectiveDependencyStatus({ status: "ok", checked_at: AT }, now)).toBe("ok");
    expect(effectiveDependencyStatus({ status: "ok", checked_at: AT }, now, 60_000)).toBe("stale");
    expect(effectiveDependencyStatus({ status: "ok", checked_at: "2026-12-12 10:00" }, now)).toBe("unavailable");
    expect(effectiveDependencyStatus({ status: "unknown" as OpsDependencyStatus["status"], checked_at: AT }, now)).toBe("unavailable");
  });

  it("목록은 확인 불가 → 오래됨 → 정상 순, source domain 라벨·tone", () => {
    const items: OpsDependencyStatus[] = [
      { name: "a-ok", status: "ok", checked_at: "2026-12-12T10:09:50.000+09:00" },
      { name: "b-old", status: "ok", checked_at: AT },
      { name: "c-down", status: "unavailable", checked_at: AT, reason: "TIMEOUT" },
    ];
    const { container } = render(<DependencyHealthList items={items} staleAfterMs={120_000} now={now} />);
    const rows = [...container.querySelectorAll('[data-slot="ops-dependency"]')];
    expect(rows.map((n) => [n.getAttribute("data-name"), n.getAttribute("data-status")]))
      .toEqual([["c-down", "unavailable"], ["b-old", "stale"], ["a-ok", "ok"]]);
    expect(within(rows[1] as HTMLElement).getByText("오래됨").closest('[data-slot="ops-status-badge"]')).toHaveAttribute("data-tone", "warning");
    expect(rows[1]?.querySelector('[data-slot="ops-dependency-aged"]')).not.toBeNull();
    expect(rows[0]?.textContent).toContain("응답 시간 초과");
    expect(rows[0]?.textContent).not.toContain("TIMEOUT");
  });

  it("원천과 의존성은 미등록 분류 코드에만 대체 문구를 붙이고 예외 원문은 숨긴다", () => {
    const items: OpsDependencyStatus[] = [
      { name: "geo", status: "unavailable", checked_at: AT, reason: "NEW_REASON_1" },
      { name: "weather", status: "stale", checked_at: AT, reason: "내부 예외 원문" },
    ];
    const { container } = render(<>
      <OpsSourcesStrip sources={items} now={now} />
      <DependencyHealthList items={items} now={now} />
    </>);
    expect(screen.getAllByText("기타 사유(NEW_REASON_1)")).toHaveLength(2);
    expect(screen.getAllByText("사유 확인 불가")).toHaveLength(2);
    expect(container.textContent).not.toContain("내부 예외 원문");
  });

  it("이벤트 병합은 더 늦은 확인만 반영한다", () => {
    const items: OpsDependencyStatus[] = [{ name: "geo", status: "ok", checked_at: "2026-12-12T10:05:00.000+09:00" }];
    const older = dependencyStatusFromLiveEvent({ data: { name: "geo", status: "unavailable", checked_at: AT } })!;
    expect(mergeDependencyStatus(items, older)).toBe(items); // 바뀌지 않으면 같은 배열
    const newer = { ...older, checked_at: "2026-12-12T10:06:00.000+09:00" };
    expect(mergeDependencyStatus(items, newer)[0]?.status).toBe("unavailable");
    expect(mergeDependencyStatus(items, { ...newer, name: "weather" })).toHaveLength(2);
    expect(dependencyStatusFromLiveEvent({ data: { name: 1 } })).toBeNull();
  });
});

describe("요청 탐색기", () => {
  it("M4.1 형식(UUID v4/v7·ULID)만 받는다", () => {
    expect(isValidRequestId("018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77")).toBe(true); // v7
    expect(isValidRequestId("9b2c1f1e-3a4b-4c5d-8e6f-0a1b2c3d4e5f")).toBe(true); // v4
    expect(isValidRequestId("01ARZ3NDEKTSV4RRFFQ69G5FAV")).toBe(true); // ULID
    expect(isValidRequestId("9b2c1f1e-3a4b-1c5d-8e6f-0a1b2c3d4e5f")).toBe(false); // v1
    expect(isValidRequestId("01ARZ3NDEKTSV4RRFFQ69G5FAU!")).toBe(false);
    expect(isValidRequestId("01ARZ3NDEKTSV4RRFFQ69G5FIL")).toBe(false); // I·L 제외 문자
    expect(isValidRequestId(" 01ARZ3NDEKTSV4RRFFQ69G5FAV")).toBe(false);
    expect(isValidRequestId("01ARZ3NDEKTSV4RRFFQ69G5FAV\n")).toBe(false);
  });

  it("잘못된 값은 오류를 알리고, 올바른 값은 공백을 지워 연다", () => {
    const onOpen = vi.fn();
    render(<RequestExplorer onOpen={onOpen} />);
    const input = screen.getByLabelText("요청 번호");
    fireEvent.change(input, { target: { value: "not-an-id" } });
    fireEvent.click(screen.getByRole("button", { name: "타임라인 보기" }));
    expect(onOpen).not.toHaveBeenCalled();
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert").id).toBe(input.getAttribute("aria-describedby"));
    fireEvent.change(input, { target: { value: "  01ARZ3NDEKTSV4RRFFQ69G5FAV " } });
    expect(input).not.toHaveAttribute("aria-invalid");
    fireEvent.click(screen.getByRole("button", { name: "타임라인 보기" }));
    expect(onOpen).toHaveBeenCalledWith("01ARZ3NDEKTSV4RRFFQ69G5FAV");
  });
});

describe("요청 타임라인", () => {
  const items: OpsTimelineItem[] = [
    { at: "2026-12-12T10:00:01.500+09:00", app: "geo", kind: "log", ref: "l_1", summary: "<script>alert(1)</script>", level: "ERROR" },
    { at: "2026-12-12T10:00:00.000+09:00", app: "pinvi", kind: "request", ref: "req-1", summary: "POST /trips" },
    { at: "2026-12-12T10:00:00.300+09:00", app: "pinvi", kind: "call", ref: "c_1", summary: "GET geo /v2/reverse" },
  ];

  it("시각순 병합·앱 배지·종류 라벨·수준 tone·오프셋, 요약은 텍스트로만", () => {
    const { container } = render(<RequestTimeline data={{ request_id: "req-1", items }} refHref={(item) => (item.kind === "call" ? `/calls/${item.ref}` : null)} />);
    const rows = [...container.querySelectorAll('[data-slot="ops-timeline-item"]')];
    expect(rows.map((n) => n.getAttribute("data-kind"))).toEqual(["request", "call", "log"]);
    expect(rows.map((n) => n.querySelector('[data-slot="ops-timeline-app"]')?.textContent)).toEqual(["pinvi", "pinvi", "geo"]);
    expect(rows.map((n) => n.querySelector('[data-slot="ops-timeline-kind"]')?.textContent)).toEqual(["요청", "호출", "로그"]);
    expect(rows.map((n) => n.querySelector('[data-slot="ops-timeline-offset"]')?.textContent)).toEqual(["+0ms", "+300ms", "+1.5초"]);
    expect(rows[2]?.querySelector('[data-domain="log_level"]')).toHaveAttribute("data-tone", "destructive");
    expect(container.querySelector("script")).toBeNull();
    expect(rows[2]?.querySelector('[data-slot="ops-timeline-summary"]')?.textContent).toBe("<script>alert(1)</script>");
    expect(screen.getByRole("link", { name: "c_1" })).toHaveAttribute("href", "/calls/c_1");
    expect(screen.queryByRole("link", { name: "req-1" })).toBeNull();
    expect(container.querySelector('[data-slot="ops-timeline-clock-note"]')).not.toBeNull();
  });

  it("앱 하나가 unavailable이면 띠에 보이고 불완전 결과로 표시한다", () => {
    const { container } = render(<RequestTimeline data={{ request_id: "req-1", items: items.slice(1) }} sources={[
      { name: "pinvi", status: "ok", checked_at: AT },
      { name: "geo", status: "unavailable", checked_at: AT, reason: "TIMEOUT" },
    ]} />);
    expect(container.querySelector('[data-slot="ops-request-timeline"]')).toHaveAttribute("data-partial", "true");
    const geo = container.querySelector('[data-slot="ops-source"][data-name="geo"]') as HTMLElement;
    expect(geo).toHaveAttribute("data-status", "unavailable");
    expect(within(geo).getByText("확인 불가")).toBeInTheDocument();
    expect(screen.getByRole("note").textContent).toContain("불완전");
  });

  it("빈 결과·로딩·오류", () => {
    const retry = vi.fn();
    const { container, rerender } = render(<RequestTimeline data={null} isLoading />);
    expect(container.querySelector('[data-slot="ops-timeline-loading"]')).not.toBeNull();
    rerender(<RequestTimeline data={{ request_id: "r", items: [] }} />);
    expect(container.querySelector('[data-slot="ops-timeline-empty"]')?.textContent).toBe("이 요청 번호로 기록된 항목이 없습니다.");
    rerender(<RequestTimeline data={null} isError />);
    expect(screen.getByRole("alert").textContent).toContain("요청 타임라인을 불러오지 못했습니다.");
    expect(screen.queryByRole("button", { name: "다시 시도" })).toBeNull();
    rerender(<RequestTimeline data={null} isError onRetry={retry} />);
    fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    expect(retry).toHaveBeenCalled();
  });

  it("정렬: 같은 시각은 받은 순서, 해석할 수 없는 시각은 끝", () => {
    const sorted = sortTimelineItems([
      { at: "bad", app: "a", kind: "log", ref: "1", summary: "" },
      { at: AT, app: "a", kind: "log", ref: "2", summary: "" },
      { at: AT, app: "a", kind: "log", ref: "3", summary: "" },
    ]);
    expect(sorted.map((item) => item.ref)).toEqual(["2", "3", "1"]);
  });
});

describe("교차 링크", () => {
  it("상대 경로·http(s)만 링크로 쓴다", () => {
    expect(isSafeOpsHref("/ops/runs/1")).toBe(true);
    expect(isSafeOpsHref("https://ops.test/x")).toBe(true);
    expect(isSafeOpsHref("//evil.test/x")).toBe(false);
    expect(isSafeOpsHref("/\\evil.test/x")).toBe(false);
    expect(isSafeOpsHref("javascript:alert(1)")).toBe(false);
    expect(isSafeOpsHref(" JavaScript:alert(1)")).toBe(false);
    expect(isSafeOpsHref("data:text/html,x")).toBe(false);
    const { container, rerender } = render(<OpsRefLink id={null} />);
    expect(container.textContent).toBe("—");
    rerender(<OpsRefLink id="c_1" href={(id) => `/calls/${id}`} label="상세" ariaLabel="호출 c_1 상세" />);
    expect(screen.getByRole("link", { name: "호출 c_1 상세" })).toHaveTextContent("상세");
    rerender(<OpsRefLink id="c_1" href={() => "javascript:alert(1)"} label="상세" />);
    expect(container.textContent).toBe(""); // 링크가 아니면 눌리지 않는 "상세" 글자를 남기지 않는다
    expect(compareSeq("9", "10")).toBe(-1);
    expect(compareSeq("9007199254740993", "9007199254740992")).toBe(1);
    expect(compareSeq(null, "1")).toBeNull();
  });
});
