// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type {
  OpsDagsterCatalog, OpsDependencyStatus, OpsMeta, OpsResources, OpsStatusPanel, OpsWorkItem, OpsWorkItemDetail,
} from "../src/ops-contract.gen";
import { WorkItemDetail, WorkItemList, workItemKey, type WorkItemEventLog } from "../src/ops-work-items";
import { OpsStatusPanels } from "../src/ops-status-panels";
import { DagsterCatalog } from "../src/ops-dagster-catalog";
import { DependencyHealthList } from "../src/ops-dependency-health";
import { ResourceBoard } from "../src/ops-resource-board";
import type { OpsActionHandlers } from "../src/ops-screen-parts";

// 가림 확인용 값. 비밀 검사기가 시험 문자열을 실제 비밀로 보지 않게 이어 붙여 만든다.
const SENSITIVE_KEY = ["to", "ken"].join("");
const SENSITIVE_VALUE = ["sample", "masked", "value"].join("-");

const T = (hm: string) => `2026-12-17T${hm}:00+09:00`;
const meta: OpsMeta = { request_id: "r1", duration_ms: 3, generated_at: T("10:00"), sources: [] };

const item = (over: Partial<OpsWorkItem> = {}): OpsWorkItem => ({
  kind: "update_request", item_id: "11111111-aaaa", label: "KMA 단기예보 갱신", status: "running", created_at: T("09:00"),
  progress: { ratio: 0.5, stage: "load" }, dimensions: [{ key: "provider", label: "제공자", value: "kma" }],
  run: { run_id: "5f0c1a2b-0000", status: "STARTED" }, allowed_actions: [{ action: "request.cancel", tier: 2 }],
  ...over,
});

function handlers(): OpsActionHandlers {
  return { run: vi.fn(async () => ({ result: "accepted" as const })), checkStatus: vi.fn(async () => ({ result: "unknown" as const })) };
}

describe("WorkItemList", () => {
  it("열·선택·링크를 그리고 행을 고르면 onSelect", () => {
    const onSelect = vi.fn();
    const items = [item(), item({ item_id: "22222222-bbbb", label: null, status: "failed", cancellation: { state: "requested" } })];
    const { container } = render(<WorkItemList items={items} meta={meta} selectedKey={workItemKey(items[0]!)} onSelect={onSelect}
      kindLabels={{ update_request: "갱신 요청" }} actions={handlers()}
      links={{ workItem: (k, id) => `/w/${k}/${id}`, run: (id) => `/runs/${id}` }} />);
    const rows = [...container.querySelectorAll("tr[data-work-item-key]")];
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveAttribute("aria-current", "true");
    expect(rows[1]).not.toHaveAttribute("aria-current");
    expect(screen.getAllByText("갱신 요청")).toHaveLength(2);
    expect(screen.getByRole("link", { name: "KMA 단기예보 갱신" })).toHaveAttribute("href", "/w/update_request/11111111-aaaa");
    expect(screen.getAllByRole("link", { name: "5f0c1a2b" })[0]).toHaveAttribute("href", "/runs/5f0c1a2b-0000");
    expect(within(rows[0] as HTMLElement).getByText("provider=kma")).toBeTruthy();
    const workBadge = (row: Element) => row.querySelector('[data-domain="work_item"]');
    expect(workBadge(rows[0]!)?.textContent).toBe("진행 중");
    expect(workBadge(rows[1]!)?.textContent).toBe("실패");
    expect(within(rows[1] as HTMLElement).getByText("취소 요청됨")).toBeTruthy();
    expect(within(rows[0] as HTMLElement).getByRole("button", { name: "작업 취소" })).toBeTruthy();
    fireEvent.click(rows[1] as HTMLElement);
    expect(onSelect).toHaveBeenCalledWith(items[1]);
  });

  it("뒤쪽 쪽에서 새 작업 수(50+ 상한)·chip 제거·pager", () => {
    const jump = vi.fn();
    const remove = vi.fn();
    const onNext = vi.fn();
    const { rerender } = render(<WorkItemList items={[item()]} newerCount={72} onJumpToFirst={jump}
      chips={[{ key: "batch", label: "적재 묶음 b1", onRemove: remove }]}
      pager={{ hasPrev: true, nextCursor: "c2", onFirst: vi.fn(), onNext, pageIndex: 1 }} />);
    fireEvent.click(screen.getByRole("button", { name: /새 작업 50\+건/ }));
    expect(jump).toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "적재 묶음 b1 조건 빼기" }));
    expect(remove).toHaveBeenCalled();
    expect(screen.getByText("2쪽 · 이 쪽 1행")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    expect(onNext).toHaveBeenCalledWith("c2");
    rerender(<WorkItemList items={[item()]} newerCount={3} onJumpToFirst={jump}
      pager={{ hasPrev: false, nextCursor: null, onFirst: vi.fn(), onNext }} />);
    expect(screen.queryByRole("button", { name: /새 작업/ })).toBeNull();
  });

  it("목록이 없으면 대체 상태", () => {
    render(<WorkItemList items={null} error="불러오지 못했습니다" onRetry={() => {}} />);
    expect(screen.getByRole("alert").textContent).toContain("불러오지 못했습니다");
  });
});

describe("WorkItemDetail", () => {
  const detail: OpsWorkItemDetail = {
    item: item({ priority: 50, actor: "op1", error: { code: "UPSTREAM_TIMEOUT", message: "응답 없음" },
      cancellation: { state: "in_progress", reason: "중복", unresolved: 2, retryable: true,
        error: { code: "DAGSTER_UNAVAILABLE", message: "연결 끊김" }, warnings: ["일부 run 종료 확인 불가"],
        failed_members: ["m1"], failed_runs: ["bbbb2222-run"] } }),
    members: [{ key: "m1", label: "kma.vilage", status: "failed", run_id: "aaaa1111-x", error: { code: "E1", message: "실패" } }],
    related: [{ relation: "projected", kind: "import_job", id: "j1", label: "대표 job" }, { relation: "weird", kind: "x", id: "x1" }],
    payload: { scope: { type: "bbox" }, [SENSITIVE_KEY]: SENSITIVE_VALUE },
    events: [{ log_id: "l1", at: T("09:01"), level: "ERROR", step_key: null, event: "fetch", message: "boom" }],
  };

  it("요약·취소·구성원·연결·payload·이벤트를 그린다", () => {
    const { container } = render(<WorkItemDetail data={detail} meta={meta} actions={handlers()}
      links={{ related: (rel) => rel.relation === "projected" ? `/jobs/${rel.id}` : null, run: (id) => `/runs/${id}` }} />);
    expect(screen.getByRole("heading", { level: 2, name: "KMA 단기예보 갱신" })).toBeTruthy();
    expect(container.querySelector('[data-slot="work-item-error"]')?.textContent).toContain("UPSTREAM_TIMEOUT");
    const cancel = container.querySelector('[data-slot="work-item-cancellation-section"]')!;
    expect(cancel.textContent).toContain("취소 진행 중");
    expect(cancel.textContent).toContain("가능");
    expect(cancel.querySelector('[data-slot="work-item-cancellation-error"]')?.textContent).toBe("Dagster에 연결하지 못했습니다.연결 끊김");
    expect(cancel.querySelector('[data-slot="work-item-cancellation-warnings"]')?.textContent).toBe("일부 run 종료 확인 불가");
    expect(cancel.querySelector('[data-slot="work-item-cancellation-failed-members"]')?.textContent).toContain("m1");
    expect(within(cancel as HTMLElement).getByRole("link", { name: "bbbb2222-run" })).toHaveAttribute("href", "/runs/bbbb2222-run");
    expect(container.querySelector('[data-slot="work-item-member-table"]')?.textContent).toContain("kma.vilage");
    expect(screen.getByRole("link", { name: "대표 job" })).toHaveAttribute("href", "/jobs/j1");
    expect(screen.getByText("대표 작업")).toBeTruthy();
    expect(container.querySelector('[data-relation="weird"]')?.textContent).toContain("연결");
    expect(container.querySelector('[data-slot="work-item-payload"]')?.textContent).not.toContain(SENSITIVE_VALUE);
    expect(container.querySelector('[data-slot="work-item-event-table"]')?.textContent).toContain("boom");
    expect(screen.getByRole("button", { name: "작업 취소" })).toBeTruthy();
  });

  it("최소 수준 필터를 바꾸면 앱에 알린다", () => {
    const onMinLevelChange = vi.fn();
    const events: WorkItemEventLog = { items: [], nextCursor: null, hasPrev: false, onFirst: vi.fn(), onNext: vi.fn(), minLevel: null, onMinLevelChange };
    render(<WorkItemDetail data={detail} events={events} onClose={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "WARNING" } });
    expect(onMinLevelChange).toHaveBeenCalledWith("WARNING");
    fireEvent.change(screen.getByLabelText("최소 수준"), { target: { value: "" } });
    expect(onMinLevelChange).toHaveBeenLastCalledWith(null);
  });
});

describe("OpsStatusPanels", () => {
  it("원본 목록을 바꾸지 않고 장애와 주의를 앞세우며 알 수 없는 응답을 정상으로 세지 않는다", () => {
    const states = ["ok", "warning", "unknown", "error", "ok"] as const;
    const items = states.map((state, i) => ({ key: String(i), state, checked_at: null, label: "항목" + i }));
    const { container } = render(<OpsStatusPanels items={items} />);
    const summary = screen.getByRole("list", { name: "상태별 서비스 수" });
    expect([...summary.querySelectorAll("strong")].map(n => n.textContent)).toEqual(["1", "1", "1", "2"]);
    expect([...container.querySelectorAll('[data-slot="ops-status-panel"]')].map(n => n.getAttribute("data-key"))).toEqual(["3", "1", "2", "0", "4"]);
    expect(items.map(i => i.state)).toEqual(states);
  });

  it("지표 값이 없으면 확인 불가, tone·메모·JSON 버튼", () => {
    const items: OpsStatusPanel[] = [{
      key: "email_outbox", label: "메일 outbox", state: "warning", checked_at: T("09:59"),
      metrics: [
        { key: "pending", label: "대기", value: 12, unit: "건", tone: "warning" },
        { key: "stuck", label: "정체", value: null },
      ],
      notes: ["15분 넘게 대기하면 정체로 셉니다."], details: { window_hours: 24 },
    }];
    const { container } = render(<OpsStatusPanels items={items} meta={meta} />);
    expect(screen.queryByRole("button", { name: "JSON 보기" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /상세 보기 메일 outbox/ }));
    const metrics = [...container.querySelectorAll('[data-slot="ops-status-panel-metric"]')];
    expect(metrics.map((m) => m.textContent)).toEqual(["12 건", "확인 불가"]);
    expect(metrics[0]).toHaveAttribute("data-tone", "warning");
    expect(screen.getAllByText("주의").length).toBeGreaterThan(0);
    expect(screen.getByText("15분 넘게 대기하면 정체로 셉니다.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "JSON 보기" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "메일 outbox" })).toBeTruthy();
  });

  it("headingLevel을 따른다", () => {
    render(<OpsStatusPanels items={[{ key: "k", label: "패널", state: "ok", checked_at: null }]} headingLevel={4} />);
    expect(screen.getByRole("heading", { level: 4, name: "패널" })).toBeTruthy();
  });

  it("빈 목록과 대체 상태", () => {
    const { rerender } = render(<OpsStatusPanels items={[]} />);
    expect(screen.getByText("표시할 상태 패널이 없습니다.")).toBeTruthy();
    rerender(<OpsStatusPanels items={null} loading />);
    expect(screen.getByRole("status").textContent).toContain("불러오는 중");
  });
});

describe("카탈로그·의존성·컨테이너 보강", () => {
  it("Dagster 버전·빠진 정의·등록부 밖 job", () => {
    const catalog: OpsDagsterCatalog = {
      locations: [{
        name: "pinvi", load_status: "LOADED", error_code: null, updated_at: null, asset_count: 0, schedule_count: 1, sensor_count: 0,
        assets_stale: null, dagster_version: "1.13.24", missing: [{ kind: "schedule", name: "outbox_watch" }],
        jobs: [{
          job_key: "pinvi:adhoc", name: "adhoc", last_runs: [], stats_7d: { runs: 0, success_rate: null, avg_ms: null, p95_ms: null },
          next_run_at: null, schedule_names: [], open_signatures: 0, registered: false,
        }],
      }],
    };
    const { container } = render(<DagsterCatalog data={catalog} meta={meta} />);
    expect(container.querySelector('[data-slot="dagster-catalog-version"]')?.textContent).toBe("Dagster 1.13.24");
    expect(container.querySelector('[data-slot="dagster-catalog-missing"]')?.textContent).toContain("스케줄 outbox_watch");
    expect(screen.getByText("등록부 밖")).toBeTruthy();
  });

  it("의존성 이름·지연", () => {
    const items: OpsDependencyStatus[] = [{ name: "map", label: "kor-travel-map API", status: "ok", checked_at: T("10:00"), latency_ms: 42,
      detail: "HTTP 200 /health" }];
    render(<DependencyHealthList items={items} now={Date.parse(T("10:00"))} />);
    expect(screen.getByText("kor-travel-map API")).toBeTruthy();
    expect(screen.getByText("42 ms")).toBeTruthy();
    expect(screen.getByText("HTTP 200 /health")).toHaveAttribute("data-slot", "ops-dependency-detail");
  });

  it("컨테이너 서비스·이미지·상태 문구", () => {
    const data: OpsResources = {
      hosts: null, concurrency: null, run_queue: null, db: null, valkey: null,
      containers: [{ host: "n150", name: "pinvi-api", cpu_pct: 1, mem_bytes: null, mem_limit_bytes: null, net_rx_bps: null, net_tx_bps: null,
        state: "running", health: "healthy", container_id: "0123456789abcdef", service: "api", image: "ghcr.io/x/pinvi:1", status_text: "Up 3 hours" }],
    };
    const { container } = render(<ResourceBoard data={data} />);
    expect(container.querySelector('[data-slot="resource-container-meta"]')?.textContent).toBe("ID 0123456789ab · 서비스 api · 이미지 ghcr.io/x/pinvi:1 · Up 3 hours");
  });
});
