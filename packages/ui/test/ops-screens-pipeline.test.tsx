// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { OpsMeta } from "../src/ops-contract.gen";
import type {
  OpsDagsterCatalog, OpsDatasetItem, OpsFailureSignature, OpsJobDetail, OpsOverviewData, OpsRunDetail, OpsRunEvent, OpsScheduleItem,
} from "../src/ops-contract-pipeline";
import { OPS_ACTION_EMPTY_ENTRY, OPS_ACTION_STORE_MAX_SETTLED, createOpsActionStateStore } from "../src/ops-action-state";
import { OpsLink, OpsScreenAction, opsSafeHref, rollupSources, type OpsActionHandlers, type OpsScreenActionRequest } from "../src/ops-screen-parts";
import { OpsOverview } from "../src/ops-overview";
import { DagsterCatalog } from "../src/ops-dagster-catalog";
import { JobDetail } from "../src/ops-job-detail";
import { RunDetail, type RunEventLog } from "../src/ops-run-detail";
import { FailureInbox } from "../src/ops-failure-inbox";
import { ScheduleBoard } from "../src/ops-schedule-board";
import { DatasetFreshness } from "../src/ops-dataset-freshness";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

const T = (hm: string) => `2026-12-12T${hm}:00+09:00`;

function meta(sources: OpsMeta["sources"] = []): OpsMeta {
  return { request_id: "r1", duration_ms: 5, generated_at: T("10:15"), sources };
}

function handlers(results: Array<{ result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected" } | Error> = []) {
  const calls: OpsScreenActionRequest[] = [];
  const run = vi.fn(async (request: OpsScreenActionRequest) => {
    calls.push(request);
    const next = results.shift() ?? { result: "accepted" as const };
    if (next instanceof Error) throw next;
    return next;
  });
  const value: OpsActionHandlers = { run, checkStatus: vi.fn(async () => ({ result: "unknown" as const })) };
  return { handlers: value, calls, run };
}

describe("공용 부품", () => {
  it("원천 묶음: 응답에 없는 원천은 정상, 가장 나쁜 상태가 이기고 처음 보는 값은 확인 불가", () => {
    const sources = [
      { name: "dagster", status: "stale" as const, checked_at: T("10:00") },
      { name: "prometheus", status: "unavailable" as const, checked_at: T("10:01") },
      { name: "odd", status: "weird" as unknown as "ok", checked_at: T("10:02") },
    ];
    expect(rollupSources(sources, ["valkey"]).status).toBe("ok");
    expect(rollupSources(sources, ["dagster"]).status).toBe("stale");
    expect(rollupSources(sources, ["dagster", "prometheus"]).source?.name).toBe("prometheus");
    expect(rollupSources(sources, ["odd"]).status).toBe("unavailable");
    expect(rollupSources(null, ["dagster"]).status).toBe("ok");
  });

  it("동작 저장소는 확정 항목만 상한을 넘으면 오래된 것부터 지우고, 진행 중 의도는 지우지 않는다", () => {
    const store = createOpsActionStateStore();
    const intent = { action: "failure.ack", actionId: "k0" };
    store.updateEntry("busy", (e) => ({ ...e, intent }));
    for (let i = 0; i < OPS_ACTION_STORE_MAX_SETTLED + 5; i += 1) store.updateEntry(`done-${i}`, (e) => ({ ...e }));
    expect(store.getEntry("busy").intent).toEqual(intent);
    expect(store.getEntry("done-0")).toBe(OPS_ACTION_EMPTY_ENTRY);
    expect(store.getEntry(`done-${OPS_ACTION_STORE_MAX_SETTLED + 4}`).updatedAt).toBeGreaterThan(0);
    store.setDraft("params:x", { value: 1 });
    store.deleteDraft("params:x");
    expect(store.getDraft("params:x")).toBeUndefined();
  });

  it("href 빌더가 준 주소 중 안전한 것만 링크로 쓴다", () => {
    expect(opsSafeHref("/ops/runs/1")).toBe("/ops/runs/1");
    expect(opsSafeHref("https://dagster.example/runs/1")).toBe("https://dagster.example/runs/1");
    expect(opsSafeHref("javascript:alert(1)")).toBeNull();
    expect(opsSafeHref("//evil.example")).toBeNull();
    expect(opsSafeHref("/\\evil.example")).toBeNull();
    expect(opsSafeHref("/\t/evil.example")).toBeNull();
    expect(opsSafeHref("/ops\nx")).toBeNull();
    const { container } = render(<OpsLink href="javascript:alert(1)">실행</OpsLink>);
    expect(container.querySelector("a")).toBeNull();
    expect(container.textContent).toBe("실행");
  });

  it("동작 매개변수는 의도(멱등 키) 하나당 처음 보낸 값으로 고정되고 대상이 붙는다", async () => {
    const { handlers: h, calls } = handlers([new Error("network"), { result: "accepted" }]);
    const { rerender } = render(<OpsScreenAction allowed={{ action: "failure.ack", tier: 0 }} target={{ kind: "failure_signature", id: "v1:a" }}
      handlers={h} params={{ memo: "처음" }} />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 처리" })); });
    rerender(<OpsScreenAction allowed={{ action: "failure.ack", tier: 0 }} target={{ kind: "failure_signature", id: "v1:a" }}
      handlers={h} params={{ memo: "바뀜" }} />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "다시 시도" })); });
    expect(calls).toHaveLength(2);
    expect(calls[1]!.actionId).toBe(calls[0]!.actionId);
    expect(calls[1]!.params).toEqual({ memo: "처음" });
    expect(calls[0]!.target).toEqual({ kind: "failure_signature", id: "v1:a" });
  });
});

const overview: OpsOverviewData = {
  provided: ["open_signatures", "running_runs", "stalled_runs", "sla_exceeded_datasets", "dependencies", "host_pressure", "recent_actions"],
  open_signatures: { count: 3, items: [{ signature: "v1:9c2e51d0a4b7", job_keys: ["loc:sync"], count_24h: 4, last_seen_at: T("10:00"), state: "open" }] },
  running_runs: { count: 1, items: [{ run_id: "run-1", job_key: "loc:sync", status: "STARTED", started_at: T("09:00"), elapsed_ms: 60_000 }] },
  stalled_runs: { count: 0, items: [] },
  sla_exceeded_datasets: null,
  dependencies: [{ name: "data-go-kr", status: "unavailable", checked_at: T("10:00"), reason: "TIMEOUT" }],
  host_pressure: [{ host: "n150", cpu_pct: 71.2, mem_used_bytes: 6.1e9, mem_total_bytes: 8e9, io_some_avg10: 31, sampled_at: T("10:14") }],
  recent_actions: [],
};

describe("운영 개요", () => {
  it("원천이 확인 불가인 카드만 값을 숨기고, null 카드도 확인 불가다", () => {
    const { container } = render(<OpsOverview data={overview} meta={meta([
      { name: "prometheus", status: "unavailable", checked_at: T("10:14"), reason: "TIMEOUT" },
      { name: "dagster", status: "stale", checked_at: T("10:10") },
    ])} links={{ run: (id) => `/runs/${id}`, failures: () => "/failures" }} />);
    const card = (key: string) => container.querySelector(`[data-slot="ops-overview-card"][data-card="${key}"]`)!;
    expect(card("host_pressure")).toHaveAttribute("data-state", "unavailable");
    expect(card("host_pressure").textContent).not.toContain("71.2");
    expect(card("sla_exceeded_datasets")).toHaveAttribute("data-state", "unavailable");
    expect(card("running_runs")).toHaveAttribute("data-state", "stale");
    expect(within(card("running_runs") as HTMLElement).getByRole("link")).toHaveAttribute("href", "/runs/run-1");
    expect(card("open_signatures")).toHaveAttribute("data-state", "ok");
    expect(within(card("open_signatures") as HTMLElement).getByRole("link", { name: "3" })).toHaveAttribute("href", "/failures");
    expect(card("dependencies").textContent).toContain("원인(TIMEOUT)");
    expect(card("recent_actions").textContent).toContain("최근 동작이 없습니다.");
    expect(container.querySelector('[data-slot="ops-source-notice"]')?.textContent).toContain("prometheus");
  });

  it("provided에 없는 카드(원천 미제공)는 그리지 않고, 제공하는데 null인 카드만 확인 불가다", () => {
    const { container } = render(<OpsOverview data={{ ...overview, provided: overview.provided.filter((key) => key !== "host_pressure") }} />);
    expect(container.querySelector('[data-card="host_pressure"]')).toBeNull();
    expect(container.querySelector('[data-card="sla_exceeded_datasets"]')).toHaveAttribute("data-state", "unavailable");
  });

  it("스냅샷이 없으면 로딩 문구만, 오류면 다시 시도", () => {
    const retry = vi.fn();
    const { rerender } = render(<OpsOverview data={null} loading />);
    expect(screen.getByRole("status").textContent).toBe("불러오는 중…");
    rerender(<OpsOverview data={null} error="개요를 불러오지 못했습니다." onRetry={retry} />);
    fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    expect(retry).toHaveBeenCalled();
  });
});

const catalog: OpsDagsterCatalog = {
  locations: [{
    name: "kor_travel_map", load_status: "LOADED", error_code: null, updated_at: T("09:58"), asset_count: 118, schedule_count: 9,
    sensor_count: 6, assets_stale: 3,
    jobs: [{
      job_key: "kor_travel_map:feature_sync", name: "feature_sync", label: "Feature 동기화",
      last_runs: [
        { run_id: "a", status: "FAILURE", started_at: T("08:00"), duration_ms: 1000 },
        { run_id: "b", status: "SUCCESS", started_at: T("09:00"), duration_ms: 812_000 },
      ],
      stats_7d: { runs: 42, success_rate: 0.952, avg_ms: 790_000, p95_ms: 1_210_000 },
      next_run_at: T("11:00"), schedule_names: ["feature_sync_hourly"], open_signatures: 1,
    }],
  }, { name: "broken", load_status: "LOAD_ERROR", error_code: "IMPORT_ERROR", updated_at: null, jobs: [], asset_count: 0, schedule_count: 0, sensor_count: 0, assets_stale: null }],
};

describe("Dagster 카탈로그", () => {
  it("job 행: 최근 실행 띠(오래된 → 최신, 레지스트리 tone), 성공률·소요, 링크는 주입한 빌더", () => {
    const { container } = render(<DagsterCatalog data={catalog} meta={meta()}
      links={{ job: (k) => `/jobs/${k}`, run: (id) => `/runs/${id}`, failures: (k) => `/failures?job=${k}` }} />);
    const items = [...container.querySelectorAll('[data-slot="ops-run-strip-item"]')];
    expect(items.map((n) => n.getAttribute("data-tone"))).toEqual(["destructive", "success"]);
    expect(items[1]!.querySelector("a")).toHaveAttribute("href", "/runs/b");
    expect(items[1]!.querySelector("a")?.getAttribute("aria-label")).toContain("성공");
    expect(screen.getByRole("link", { name: "Feature 동기화" })).toHaveAttribute("href", "/jobs/kor_travel_map:feature_sync");
    expect(screen.getByRole("link", { name: "1" })).toHaveAttribute("href", "/failures?job=kor_travel_map:feature_sync");
    const row = container.querySelector('[data-slot="dagster-catalog-job-table"] tbody tr')!;
    expect(row.textContent).toContain("95.2%");
    expect(row.textContent).toContain("13분 10초 / 20분 10초");
  });

  it("dagster 원천이 확인 불가면 빈 job 표를 '없음'으로 보이지 않는다, 띠는 탭 정지 하나에 방향키로 이동", () => {
    const { rerender, container } = render(<DagsterCatalog data={{ locations: [] }} meta={meta([{ name: "dagster", status: "unavailable", checked_at: T("10:00") }])} />);
    expect(screen.queryByText("job이 없습니다.")).toBeNull();
    expect(screen.getAllByText("원천을 확인하지 못해 목록을 표시하지 않습니다.").length).toBeGreaterThan(0);
    rerender(<DagsterCatalog data={catalog} links={{ run: (id) => `/runs/${id}` }} />);
    const links = [...container.querySelectorAll<HTMLAnchorElement>('[data-slot="ops-run-strip"] a')];
    expect(links.map((a) => a.tabIndex)).toEqual([-1, 0]);
    links[1]!.focus();
    fireEvent.keyDown(links[1]!, { key: "ArrowLeft" });
    expect(document.activeElement).toBe(links[0]);
    expect(links.map((a) => a.tabIndex)).toEqual([0, -1]);
  });

  it("코드 위치 로드 오류는 확인 불가와 오류 코드 문구로 보인다", () => {
    const { container } = render(<DagsterCatalog data={catalog} />);
    const broken = container.querySelector('[data-location="broken"]')!;
    expect(broken.querySelector('[data-slot="ops-status-badge"]')?.textContent).toBe("로드 오류");
    expect(broken.querySelector('[data-slot="ops-status-badge"]')).toHaveAttribute("data-tone", "destructive");
    expect(broken.textContent).toContain("오류(IMPORT_ERROR)");
    expect(broken.textContent).not.toContain("LOAD_ERROR");
  });
});

const job: OpsJobDetail = {
  job_key: "loc:sync", name: "sync", label: "동기화", location: "loc",
  policy: { concurrency_key: "kma_api", tags: { team: "map" }, max_runtime_ms: 21_600_000, retry: { max_retries: 3, delay_ms: 30_000 },
    schedules: [{ name: "sync_hourly", cron: "0 * * * *", timezone: "Asia/Seoul", status: "RUNNING" }] },
  stats_7d: { runs: 10, success_rate: 0.9, avg_ms: 60_000, p95_ms: 120_000 },
  duration_trend: [{ run_id: "a", started_at: T("08:00"), duration_ms: 60_000, status: "SUCCESS" }, { run_id: "b", started_at: T("09:00"), duration_ms: 30_000, status: "FAILURE" }],
  failure_causes: [{ signature: "v1:aaa", count: 3, state: "open", error_class: "httpx.ReadTimeout" }, { signature: "v1:bbb", count: 1 }],
  failure_total: 4,
  trigger_distribution: [{ kind: "schedule", count: 8 }, { kind: "manual", count: 2 }],
  resource_usage_provided: true,
  resource_usage: null,
  assets: [{ asset_key: "kma/vilage", stale: true }],
  allowed_actions: [{ action: "job.launch", tier: 2, disabled_reason: null }],
};

describe("job 상세", () => {
  it("정책·분포·자원 원천 없음·실행 이력 cursor", () => {
    const next = vi.fn();
    const { handlers: h } = handlers();
    const { container } = render(<JobDetail data={job} actions={h} links={{ signature: (s) => `/sig/${s}` }}
      runs={{ items: [{ run_id: "b", job_key: "loc:sync", status: "FAILURE", started_at: T("09:00"), ended_at: T("09:01"), duration_ms: 30_000, trigger: { kind: "manual" }, signature: "v1:aaa" }],
        nextCursor: "c2", hasPrev: false, onFirst: vi.fn(), onNext: next }} />);
    expect(container.querySelector('[data-slot="job-detail-policy"]')?.textContent).toContain("최대 3회 · 간격 30초");
    expect(container.querySelector('[data-slot="job-detail-schedules"]')?.textContent).toContain("매시 정각");
    expect(container.querySelector('[data-slot="job-detail-resources-unavailable"]')).not.toBeNull();
    expect([...container.querySelectorAll('[data-slot="job-detail-trigger"]')].map((n) => n.textContent)).toEqual(
      expect.arrayContaining([expect.stringContaining("스케줄"), expect.stringContaining("수동")]));
    expect((screen.getAllByRole("meter")[0] as HTMLMeterElement).value).toBe(0.75);
    expect(container.querySelector('[data-slot="job-detail-run-table"]')?.textContent).toContain("수동");
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    expect(next).toHaveBeenCalledWith("c2");
    expect(screen.getByRole("button", { name: "실행 시작" })).toBeEnabled();
  });
});

const runDetail: OpsRunDetail = {
  run: {
    run_id: "5f0c1a2b-0000", job_key: "loc:sync", status: "FAILURE", created_at: T("09:59"), started_at: T("10:00"), ended_at: T("10:10"),
    elapsed_ms: 600_000, max_runtime_ms: 21_600_000, trigger: { kind: "schedule", name: "sync_hourly" }, parent_run_id: "p-1", root_run_id: null,
    attempt: 2, tags: { "dagster/partition": "2026-12-12" }, process: { container: "code-server", pid: 4123, host: "n150" },
  },
  steps: [
    { step_key: "fetch", status: "FAILED", started_at: T("10:00"), ended_at: T("10:09"), attempts: [
      { n: 1, started_at: T("10:00"), ended_at: T("10:03"), status: "FAILED", error_class: "ReadTimeout" },
      { n: 2, started_at: T("10:04"), ended_at: T("10:09"), status: "FAILED" },
    ] },
    { step_key: "load", status: "SKIPPED", started_at: null, ended_at: null, attempts: [] },
  ],
  stall: { suspected: false, basis: "max_runtime", threshold_ms: 21_600_000 },
  failure: { reason: "STEP_FAILURE", chain: [
    { level: "run", code: "STEP_FAILURE", at: T("10:10") },
    { level: "step", step_key: "fetch", attempt: 2, at: T("10:09") },
    { level: "exception", class: "httpx.HTTPStatusError", app_frame: "kortravelmap.providers.kma:fetch" },
    { level: "upstream", call_id: "c_01", target: "data-go-kr", operation: "getVilageFcst", status: 429, result_code: "22", quota_state: "exhausted" },
  ] },
  signature: "v1:9c2e51d0a4b7", same_signature_count_30d: 7, event_cursor: "e1",
  allowed_actions: [
    { action: "run.reexecute", tier: 1, disabled_reason: null },
    { action: "run.force_terminate", tier: 3, disabled_reason: "NOT_CANCELING", confirm_phrase: "5f0c1a2b" },
  ],
};

const events: OpsRunEvent[] = [
  { log_id: "1", at: T("10:00"), level: "INFO", step_key: null, event: "RUN_START" },
  { log_id: "2", at: T("10:03"), level: "ERROR", step_key: "fetch", event: "STEP_FAILURE", message: "<b>not html</b>" },
  { log_id: "3", at: T("10:09"), level: "ERROR", step_key: "fetch", event: "STEP_FAILURE" },
];

function eventLog(over: Partial<RunEventLog> = {}): RunEventLog {
  return { items: events, nextCursor: null, hasPrev: false, onFirst: vi.fn(), onNext: vi.fn(), errorsOnly: false, onErrorsOnlyChange: vi.fn(), ...over };
}

describe("실행 상세", () => {
  it("간트는 시도를 칸으로 보이고(재시도 보임), 시각이 없는 step은 칸이 없다", () => {
    const { container } = render(<RunDetail data={runDetail} />);
    const fetch = container.querySelector('[data-slot="run-detail-gantt-row"][data-step="fetch"]')!;
    const segments = [...fetch.querySelectorAll('[data-slot="run-detail-gantt-segment"]')];
    expect(segments.map((s) => s.getAttribute("data-attempt"))).toEqual(["1", "2"]);
    expect(segments[0]!.getAttribute("aria-label")).toContain("시도 1 · 실패");
    expect(fetch.textContent).toContain("시도 2회");
    expect(container.querySelector('[data-step="load"] [data-slot="run-detail-gantt-segment"]')).toBeNull();
  });

  it("실패 원인 사슬은 바깥 → 안 순서, message가 빠져도 그린다", () => {
    const { container } = render(<RunDetail data={runDetail} links={{ call: (id) => `/calls/${id}`, signature: (s) => `/sig/${s}` }} />);
    const levels = [...container.querySelectorAll('[data-slot="run-detail-chain-link"]')].map((n) => n.getAttribute("data-level"));
    expect(levels).toEqual(["run", "step", "exception", "upstream"]);
    expect(container.querySelector('[data-slot="run-detail-chain-message"]')).toHaveAttribute("data-empty", "");
    expect(container.querySelector('[data-level="run"]')?.textContent).toContain("step 실패");
    expect(container.querySelector('[data-slot="ops-http-status-badge"]')).toHaveAttribute("data-tone", "warning");
    expect(screen.getByRole("link", { name: "호출 상세: c_01" })).toHaveAttribute("href", "/calls/c_01");
    expect(container.querySelector('[data-slot="run-detail-signature"]')?.textContent).toContain("30일 동안 7회");
  });

  it("동작은 서버 목록·이유 그대로, JSON 창을 연다, 실시간 지표 자리는 기본 확인 불가", async () => {
    const { handlers: h, calls } = handlers();
    const { container, rerender } = render(<RunDetail data={runDetail} actions={h} links={{ run: (id) => `/runs/${id}` }} />);
    expect(screen.getByRole("button", { name: "강제 종료" })).toBeDisabled();
    expect(container.textContent).toContain("취소 중인 실행이 아닙니다.");
    expect(screen.getByRole("link", { name: "p-1" })).toHaveAttribute("href", "/runs/p-1");
    expect(container.querySelector('[data-slot="run-detail-live-metrics-unavailable"]')).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "재실행" }));
    await act(async () => { fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "재실행" })); });
    expect(calls[0]).toMatchObject({ action: "run.reexecute", target: { kind: "run", id: "5f0c1a2b-0000" } });
    fireEvent.click(screen.getByRole("button", { name: "JSON 보기" }));
    expect(screen.getByRole("dialog").textContent).toContain("5f0c1a2b-0000");
    rerender(<RunDetail data={runDetail} renderLiveMetrics={(run) => <p>지표 {run.run_id}</p>} />);
    expect(screen.getByText("지표 5f0c1a2b-0000")).toBeTruthy();
  });

  it("tier 3 강제 종료는 사유와 정확 문구를 받은 뒤에만 보낸다", async () => {
    const { handlers: h, calls } = handlers();
    const canceling: OpsRunDetail = { ...runDetail, failure: null, run: { ...runDetail.run, status: "CANCELING", ended_at: null },
      allowed_actions: [{ action: "run.force_terminate", tier: 3, disabled_reason: null, confirm_phrase: "5f0c1a2b" }] };
    render(<RunDetail data={canceling} actions={h} />);
    fireEvent.click(screen.getByRole("button", { name: "강제 종료" }));
    const dialog = screen.getByRole("alertdialog");
    const confirm = within(dialog).getByRole("button", { name: "강제 종료" });
    fireEvent.change(within(dialog).getByLabelText(/사유/), { target: { value: "워커가 응답하지 않음" } });
    expect(confirm).toBeDisabled();
    fireEvent.change(within(dialog).getByLabelText("확인 문구"), { target: { value: "5f0c1a2b" } });
    await act(async () => { fireEvent.click(confirm); });
    expect(calls[0]).toMatchObject({ action: "run.force_terminate", confirm_text: "5f0c1a2b", reason: "워커가 응답하지 않음" });
  });

  it("이벤트 로그: 오류만 보기는 앱에 알리고, step 묶음은 화면에서 묶고, message는 텍스트로만", () => {
    const toggle = vi.fn();
    const { container } = render(<RunDetail data={runDetail} events={eventLog({ onErrorsOnlyChange: toggle })} />);
    expect(container.querySelector("b")).toBeNull();
    expect(container.textContent).toContain("<b>not html</b>");
    fireEvent.click(screen.getByRole("switch", { name: "오류만 보기" }));
    expect(toggle).toHaveBeenCalledWith(true);
    fireEvent.click(screen.getByRole("switch", { name: "step별로 묶기" }));
    const groups = [...container.querySelectorAll('[data-slot="run-detail-event-group"]')];
    expect(groups.map((g) => g.getAttribute("aria-label"))).toEqual(["실행 전체", "step fetch"]);
    expect(groups[1]!.querySelectorAll("tbody tr")).toHaveLength(2);
  });

  it("운영 콘솔 동작 트리거와 기본 정체 기준을 표시한다", () => {
    render(<RunDetail data={{
      ...runDetail,
      run: { ...runDetail.run, trigger: { kind: "action" }, status: "STARTED" },
      stall: { suspected: true, basis: "default_threshold", threshold_ms: 60_000 }
    }} />);
    expect(screen.getByText("운영 콘솔 동작")).toBeTruthy();
    expect(screen.getByText(/기본 실행 경과 시간 기준/)).toBeTruthy();
  });

  it("진행 중 실행은 경과를 1초마다 다시 그리고, 정체 추정은 어휘 문구로", () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "Date"] });
    vi.setSystemTime(new Date(T("10:05")));
    const running: OpsRunDetail = { ...runDetail, failure: null, run: { ...runDetail.run, status: "STARTED", ended_at: null, elapsed_ms: 290_000 },
      stall: { suspected: true, basis: "max_runtime", threshold_ms: 600_000 } };
    const { container } = render(<RunDetail data={running} stall={{ estimate: { suspected: true, estimate: "LOCK_WAIT", confidence: "high",
      evidence: [{ kind: "pg_activity", pid: 81234, state: "active", wait_event_type: "Lock", wait_event: "transactionid", blocked_by: [80011], xact_age_ms: 1_520_000, query_fingerprint: "UPDATE t SET a = $1" }] } }} />);
    const elapsed = () => container.querySelector('[data-slot="run-detail-elapsed"]')!.textContent;
    // 서버 경과(elapsed_ms 4분 50초)에서 시작해 브라우저 시계 차이만 더한다(started_at과 브라우저 시각을 빼지 않는다).
    expect(elapsed()).toContain("4분 50초");
    act(() => { vi.advanceTimersByTime(2000); });
    expect(elapsed()).toContain("4분 52초");
    expect(container.querySelectorAll('[data-value="STALLED"]').length).toBeGreaterThan(0);
    expect(container.querySelector('[data-slot="run-detail-stall-estimate"]')?.textContent).toContain("DB lock 대기");
    expect(container.textContent).toContain("80011");
  });

  it("정체 추정이 실패하면 요청 번호를 복사할 수 있다", () => {
    render(<RunDetail data={runDetail} stall={{ estimate: null, error: "추정하지 못했습니다. (요청 번호 req-1)" }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("추정하지 못했습니다.");
    expect(screen.getByRole("button", { name: "요청 번호 복사" })).toBeTruthy();
  });
});

const signature: OpsFailureSignature = {
  signature: "v1:9c2e51d0a4b7", state: "open", job_keys: ["loc:sync"], reason: "STEP_FAILURE", step_key: "fetch", error_class: "httpx.HTTPStatusError",
  sqlstate: null, upstream: "data-go-kr:4xx", first_seen_at: T("08:00"), last_seen_at: T("10:00"), count_24h: 4, count_total: 17, last_run_id: "r9",
  ack: null, mute_until: null, delivery: { channel: "telegram", status: "sent", at: T("10:00"), error_code: null },
  allowed_actions: [{ action: "failure.ack", tier: 0, disabled_reason: null }, { action: "failure.mute", tier: 2, disabled_reason: null }],
};

function inbox(items: OpsFailureSignature[] | null, extra: Partial<React.ComponentProps<typeof FailureInbox>> = {}) {
  return <FailureInbox items={items} meta={meta()} filters={{}} onFiltersChange={vi.fn()} hasPrev={false} onFirst={vi.fn()} onNext={vi.fn()} {...extra} />;
}

describe("실패 알림", () => {
  it("전달 상태·횟수, 자유 텍스트가 빠져도 그린다", () => {
    const { container } = render(inbox([signature, { ...signature, signature: "v1:b", state: "acked", ack: { by: "admin", at: T("09:00") }, delivery: null }]));
    const rows = container.querySelectorAll('[data-slot="failure-inbox-table"] tbody tr');
    expect(rows).toHaveLength(2);
    expect(rows[0]!.querySelector('[data-domain="delivery"]')?.textContent).toBe("보냄");
    expect(rows[0]!.textContent).toContain("Telegram");
    expect(rows[0]!.textContent).toContain("4 / 17");
    expect(rows[0]!.querySelector('[data-slot="failure-inbox-sample"]')).toBeNull();
    expect(rows[1]!.querySelector('[data-slot="failure-inbox-ack"]')?.textContent).toContain("admin");
    expect(rows[1]!.querySelector('[data-slot="failure-inbox-memo"]')).toBeNull();
  });

  it("ack는 메모를 params.memo로, mute는 사유 입력 뒤 params.hours(기본 24)로 보낸다", async () => {
    const { handlers: h, calls } = handlers();
    render(inbox([signature], { actions: h }));
    fireEvent.change(screen.getByLabelText("확인 메모(선택)"), { target: { value: "  내일 0시 재개  " } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 처리" })); });
    expect(calls[0]).toMatchObject({ action: "failure.ack", target: { kind: "failure_signature", id: "v1:9c2e51d0a4b7" }, params: { memo: "내일 0시 재개" } });
    expect(screen.getByLabelText("음소거 시간")).toHaveValue("24");
    fireEvent.click(screen.getByRole("button", { name: "음소거" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog.textContent).toContain("24시간");
    fireEvent.change(within(dialog).getByRole("textbox"), { target: { value: "공공데이터 한도 소진" } });
    await act(async () => { fireEvent.click(within(dialog).getByRole("button", { name: "음소거" })); });
    expect(calls[1]).toMatchObject({ action: "failure.mute", params: { hours: 24 }, reason: "공공데이터 한도 소진" });
  });

  it("네트워크 오류 뒤 행이 다시 그려져도(가상 스크롤) 의도·고정 params가 남고, 확정 전에는 메모를 고칠 수 없다", async () => {
    const { handlers: h, calls } = handlers([new Error("network"), { result: "accepted" }]);
    const { rerender } = render(inbox([signature], { actions: h }));
    fireEvent.change(screen.getByLabelText("확인 메모(선택)"), { target: { value: "처음 메모" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 처리" })); });
    expect(screen.getByLabelText("확인 메모(선택)")).toBeDisabled();
    // 행 unmount → 다시 mount(스크롤 밖으로 나갔다 돌아옴).
    rerender(inbox([], { actions: h }));
    rerender(inbox([signature], { actions: h }));
    expect(screen.getByLabelText("확인 메모(선택)")).toHaveValue("처음 메모");
    expect(screen.getByRole("button", { name: "확인 처리" })).toBeDisabled();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "다시 시도" })); });
    expect(calls).toHaveLength(2);
    expect(calls[1]!.actionId).toBe(calls[0]!.actionId);
    expect(calls[1]!.params).toEqual({ memo: "처음 메모" });
    // accepted 뒤 메모는 비우고, 같은 서버 항목이 그대로인 동안 반영 대기.
    expect(screen.getByLabelText("확인 메모(선택)")).toHaveValue("");
    expect(screen.getByRole("button", { name: "확인 처리" })).toBeDisabled();
    expect(screen.getByText(/반영 대기/)).toBeTruthy();
    // 새 스냅샷(generated_at 변화)이면 같은 내용의 항목이 다시 와도 풀린다.
    rerender(inbox([signature], { actions: h, meta: { ...meta(), generated_at: T("10:16") } }));
    expect(screen.getByRole("button", { name: "확인 처리" })).toBeEnabled();
  });

  it("같은 이름의 스케줄이 두 코드 위치에 있으면 동작 상태를 나눈다", async () => {
    const { handlers: h } = handlers([{ result: "accepted" }]);
    const a = { ...schedule, job_key: "loc_a:sync", allowed_actions: [{ action: "schedule.stop", tier: 0 as const, disabled_reason: null }] };
    const b = { ...a, job_key: "loc_b:sync" };
    const { container } = render(<ScheduleBoard items={[a, b]} actions={h} meta={meta()} />);
    const rows = container.querySelectorAll('[data-slot="schedule-board-table"] tbody tr');
    expect(rows).toHaveLength(2);
    await act(async () => { fireEvent.click(within(rows[0] as HTMLElement).getByRole("button", { name: "스케줄 끄기" })); });
    expect(within(rows[0] as HTMLElement).getByRole("button", { name: "스케줄 끄기" })).toBeDisabled();
    expect(within(rows[1] as HTMLElement).getByRole("button", { name: "스케줄 끄기" })).toBeEnabled();
  });

  it("job이 없는 같은 이름 센서는 code_location으로 상태를 나눈다", async () => {
    const { handlers: h } = handlers([{ result: "accepted" }]);
    const base = { ...schedule, kind: "sensor" as const, job_key: null, cron: null, allowed_actions: [{ action: "sensor.stop", tier: 0 as const, disabled_reason: null }] };
    const { container } = render(<ScheduleBoard items={[{ ...base, code_location: "loc_a" }, { ...base, code_location: "loc_b" }]} actions={h} meta={meta()} />);
    const rows = container.querySelectorAll('[data-slot="schedule-board-table"] tbody tr');
    expect(rows).toHaveLength(2);
    await act(async () => { fireEvent.click(within(rows[0] as HTMLElement).getByRole("button", { name: "센서 끄기" })); });
    expect(within(rows[1] as HTMLElement).getByRole("button", { name: "센서 끄기" })).toBeEnabled();
  });

  it("CANCELED 포함 토글은 필터로 알린다", () => {
    const change = vi.fn();
    render(inbox([], { onFiltersChange: change }));
    fireEvent.click(screen.getByRole("switch", { name: "사람이 한 취소 포함" }));
    expect(change).toHaveBeenCalledWith({ state: undefined, include_canceled: true });
    expect(screen.getByText("열린 실패가 없습니다.")).toBeTruthy();
  });
});

const schedule: OpsScheduleItem = {
  name: "feature_sync_hourly", kind: "schedule", job_key: "loc:sync", status: "RUNNING", default_status: "STOPPED", cron: "0 * * * *", timezone: "Asia/Seoul",
  flags: { override: true, overdue: true },
  holds: [{ kind: "freeze", reason_code: "PROD_FREEZE", since: T("08:00"), until: null, source: "x.map.freeze" }],
  last_tick: { status: "SKIPPED", at: T("10:00"), run_id: null, error_code: null }, next_tick_at: T("11:00"), src_ver: "1",
  allowed_actions: [{ action: "schedule.stop", tier: 1, disabled_reason: null }, { action: "schedule.reset", tier: 2, disabled_reason: null }],
};

describe("스케줄·센서", () => {
  it("override·overdue·hold 플래그, 코드 기본값, tick 상태는 레지스트리 라벨", () => {
    const { handlers: h } = handlers();
    const { container } = render(<ScheduleBoard items={[schedule, { ...schedule, name: "s2", kind: "sensor", status: "STOPPED", default_status: null, flags: { override: false, overdue: false }, holds: [], last_tick: null, cron: null, allowed_actions: [] }]}
      actions={h} holdReasonLabels={{ PROD_FREEZE: "운영 동결" }} />);
    const rows = container.querySelectorAll('[data-slot="schedule-board-table"] tbody tr');
    expect([...rows[0]!.querySelectorAll('[data-slot="ops-flag-badge"]')].map((n) => n.getAttribute("data-value"))).toEqual(["override", "overdue", "held"]);
    expect(rows[0]!.querySelector('[data-slot="schedule-board-default-status"]')?.textContent).toBe("코드 기본값: 중지");
    expect(rows[0]!.querySelector('[data-slot="schedule-board-holds"]')?.textContent).toContain("동결운영 동결");
    expect(rows[0]!.querySelector('[data-slot="schedule-board-last-tick"]')?.textContent).toContain("건너뜀");
    expect(rows[0]!.textContent).toContain("매시 정각");
    expect(rows[0]!.textContent).not.toContain("SKIPPED");
    expect(within(rows[0] as HTMLElement).getByRole("button", { name: "스케줄 끄기" })).toBeEnabled();
    expect(within(rows[0] as HTMLElement).getByRole("button", { name: "코드 기본값으로 되돌리기" })).toBeEnabled();
    expect(rows[1]!.querySelector('[data-slot="ops-flag-badges"]')).toBeNull();
    expect(rows[1]!.querySelector('[data-domain="sensor"]')?.textContent).toBe("중지");
  });
});

const dataset: OpsDatasetItem = {
  dataset_key: "kma.vilage_fcst", label: "단기예보", state: "stale", flags: { quarantined: false, cooldown: true, quota_exhausted: false },
  policy: { revision: 7, expected_interval_ms: 10_800_000, sla_ms: 14_400_000 },
  actual: { last_success_at: T("06:00"), last_attempt_at: T("09:00"), observed_interval_p50_ms: 10_900_000 },
  consecutive_failures: 2, cooldown_until: T("10:30"), quota: { used: 9800, limit: 10000, resets_at: T("23:59") },
  completeness: { ratio: 0.97, quarantined_rows: 12 },
  allowed_actions: [
    { action: "dataset.refresh", tier: 1, disabled_reason: null },
    { action: "dataset.refresh", dry_run: true, tier: 0, disabled_reason: null },
  ],
};

describe("데이터셋 신선도", () => {
  it("상태·플래그·quota 막대·완결성, 갱신과 dry-run 미리보기", async () => {
    const { handlers: h, calls } = handlers();
    const { container } = render(<DatasetFreshness items={[dataset]} actions={h} />);
    const row = container.querySelector('[data-slot="dataset-freshness-table"] tbody tr')!;
    expect(row.querySelector('[data-domain="freshness"]')?.textContent).toBe("SLA 초과");
    expect([...row.querySelectorAll('[data-slot="ops-flag-badge"]')].map((n) => n.textContent)).toEqual(["대기 시간"]);
    expect((within(row as HTMLElement).getByRole("meter") as HTMLMeterElement).value).toBe(0.98);
    expect(row.textContent).toContain("97.0%");
    expect(row.textContent).toContain("격리 12행");
    expect(row.textContent).toContain("정책 r7");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "미리보기(dry-run)" })); });
    expect(calls[0]).toMatchObject({ action: "dataset.refresh", dry_run: true, target: { kind: "dataset", id: "kma.vilage_fcst" } });
  });

  it("미리보기는 서버 dry_run_action으로 따로 판정되고(대기 시간 중에도), 결과는 효과 없음 문구와 계획으로 보인다", async () => {
    const results: Array<{ result: "accepted"; effect: Record<string, unknown> }> = [{ result: "accepted", effect: { would_fetch: 12 } }];
    const run = vi.fn(async () => results.shift()!);
    const onResult = vi.fn();
    const h: OpsActionHandlers = { run, checkStatus: vi.fn(), onResult };
    const cooling = { ...dataset, allowed_actions: [{ action: "dataset.refresh", tier: 1 as const, disabled_reason: "COOLDOWN" }, dataset.allowed_actions[1]!] };
    const plan = (item: OpsDatasetItem, effect: Record<string, unknown>) => <p>계획 {item.dataset_key} {String(effect.would_fetch)}</p>;
    const { container, rerender } = render(<DatasetFreshness items={[cooling]} actions={h} renderDryRunPlan={plan} />);
    expect(screen.getByRole("button", { name: "지금 갱신" })).toBeDisabled();
    const preview = screen.getByRole("button", { name: "미리보기(dry-run)" });
    expect(preview).toBeEnabled();
    await act(async () => { fireEvent.click(preview); });
    expect(container.querySelector('[data-dry-run] [data-slot="ops-action-status"]')?.textContent).toBe("미리보기 완료 — 효과 없음");
    expect(screen.getByText("계획 kma.vilage_fcst 12")).toBeTruthy();
    expect(onResult).toHaveBeenCalledWith(expect.objectContaining({ result: "accepted" }), expect.objectContaining({ dryRun: true, action: "dataset.refresh" }));
    expect(screen.getByRole("button", { name: "미리보기(dry-run)" })).toBeEnabled();
    // 같은 내용으로 다시 읽으면 계획이 남고, 데이터셋 상태가 바뀌면 낡은 계획을 지운다.
    rerender(<DatasetFreshness items={[{ ...cooling }]} actions={h} renderDryRunPlan={plan} />);
    expect(screen.getByText("계획 kma.vilage_fcst 12")).toBeTruthy();
    rerender(<DatasetFreshness items={[{ ...cooling, actual: { ...cooling.actual, last_attempt_at: T("10:20") } }]} actions={h} renderDryRunPlan={plan} />);
    expect(screen.queryByText("계획 kma.vilage_fcst 12")).toBeNull();
  });

  it("서버가 미리보기를 내려 주지 않으면 버튼이 없고, 같은 이유면 이유 문구는 한 번만 보인다", () => {
    const { handlers: h } = handlers();
    const { rerender } = render(<DatasetFreshness items={[{ ...dataset, allowed_actions: [dataset.allowed_actions[0]!] }]} actions={h} />);
    expect(screen.queryByRole("button", { name: "미리보기(dry-run)" })).toBeNull();
    const blocked = { action: "dataset.refresh", tier: 1 as const, disabled_reason: "COOLDOWN" };
    rerender(<DatasetFreshness items={[{ ...dataset, allowed_actions: [blocked, { ...blocked, tier: 0, dry_run: true }] }]} actions={h} />);
    expect(screen.getAllByText("대기 시간이 끝나지 않았습니다.").filter((n) => !n.classList.contains("sr-only"))).toHaveLength(1);
  });

  it("목록 원천이 확인 불가면 빈 목록을 '없음'으로 보이지 않는다", () => {
    render(<DatasetFreshness items={[]} listSources={["registry"]} meta={meta([{ name: "registry", status: "unavailable", checked_at: T("10:00") }])} />);
    expect(screen.queryByText("등록된 데이터셋이 없습니다.")).toBeNull();
    expect(screen.getByText("원천을 확인하지 못해 목록을 표시하지 않습니다.")).toBeTruthy();
  });

  it("서버가 막은 갱신은 이유와 함께 비활성", () => {
    const { handlers: h } = handlers();
    render(<DatasetFreshness items={[{ ...dataset, allowed_actions: [{ action: "dataset.refresh", tier: 1, disabled_reason: "COOLDOWN" }] }]} actions={h} />);
    expect(screen.queryByRole("button", { name: "미리보기(dry-run)" })).toBeNull();
    expect(screen.getByRole("button", { name: "지금 갱신" })).toBeDisabled();
    expect(screen.getAllByText("대기 시간이 끝나지 않았습니다.").length).toBeGreaterThan(0);
  });
});
