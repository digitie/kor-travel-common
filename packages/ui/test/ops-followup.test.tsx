// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { OpsFailureSignature, OpsRunDetail, OpsScheduleItem } from "../src/ops-contract-pipeline";
import { RunDetail, type RunEventLog } from "../src/ops-run-detail";
import { JobDetail } from "../src/ops-job-detail";
import { FailureSignatureDetail } from "../src/ops-failure-inbox";
import { ScheduleBoard, opsScheduleScope } from "../src/ops-schedule-board";
import { RunStrip } from "../src/ops-dagster-catalog";

const T = (hm: string) => `2026-12-12T${hm}:00+09:00`;

const runDetail: OpsRunDetail = {
  run: {
    run_id: "5f0c1a2b-0000", job_key: "loc:sync", status: "STARTED", created_at: T("09:59"), started_at: T("10:00"), ended_at: null,
    elapsed_ms: 60_000, max_runtime_ms: null, trigger: null, parent_run_id: null, root_run_id: null, attempt: 1, tags: {}, process: null,
  },
  steps: [
    { step_key: "fetch", status: "RUNNING", started_at: T("10:00"), ended_at: null, attempts: [] },
    { step_key: "load", status: "PENDING", started_at: null, ended_at: null, attempts: [] },
  ],
  stall: null, failure: null, signature: null, same_signature_count_30d: null, event_cursor: null,
  allowed_actions: [{ action: "run.cancel", tier: 2, disabled_reason: null }],
};

function eventLog(over: Partial<RunEventLog> = {}): RunEventLog {
  return { items: [], nextCursor: null, hasPrev: false, onFirst: vi.fn(), onNext: vi.fn(), errorsOnly: false, onErrorsOnlyChange: vi.fn(), ...over };
}

describe("heading 수준", () => {
  it("실행 상세 제목은 기본 h2, 구역은 h3 — 앱 페이지의 h1과 겹치지 않는다", () => {
    render(<RunDetail data={runDetail} />);
    expect(screen.queryAllByRole("heading", { level: 1 })).toHaveLength(0);
    expect(screen.getByRole("heading", { level: 2 }).textContent).toBe("loc:sync");
    expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toContain("step 진행");
  });

  it("headingLevel로 바꿀 수 있고 구역은 한 단계 아래를 따른다", () => {
    render(<JobDetail headingLevel={3} data={{
      job_key: "loc:sync", name: "sync", location: "loc", policy: { concurrency_key: null, tags: {}, max_runtime_ms: null, retry: null, schedules: [] },
      stats_7d: null, duration_trend: [], failure_causes: [], trigger_distribution: [], assets: [], allowed_actions: [],
    }} />);
    expect(screen.getByRole("heading", { level: 3 }).textContent).toBe("sync");
    expect(screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent)).toContain("정책");
  });
});

describe("실행 이벤트 서버 step 필터", () => {
  it("onStepKeyChange를 주면 step 선택이 보이고 바꾸면 앱에 알린다(전체 = null)", () => {
    const change = vi.fn();
    const { rerender } = render(<RunDetail data={runDetail} events={eventLog({ onStepKeyChange: change, stepKey: null })} />);
    const select = screen.getByLabelText("step") as HTMLSelectElement;
    expect([...select.options].map((o) => o.value)).toEqual(["", "fetch", "load"]);
    fireEvent.change(select, { target: { value: "load" } });
    expect(change).toHaveBeenLastCalledWith("load");
    rerender(<RunDetail data={runDetail} events={eventLog({ onStepKeyChange: change, stepKey: "load" })} />);
    fireEvent.change(screen.getByLabelText("step"), { target: { value: "" } });
    expect(change).toHaveBeenLastCalledWith(null);
  });

  it("주지 않으면 step 선택이 없다", () => {
    render(<RunDetail data={runDetail} events={eventLog()} />);
    expect(screen.queryByLabelText("step")).toBeNull();
  });
});

describe("센서 조작 상태 범위", () => {
  const sensor: OpsScheduleItem = {
    name: "s", kind: "sensor", job_key: null, status: "RUNNING", default_status: null, flags: { override: false, overdue: false },
    holds: [], last_tick: null, next_tick_at: null, src_ver: "1", allowed_actions: [{ action: "sensor.stop", tier: 0, disabled_reason: null }],
  };

  it("저장소·위치를 모르면 범위가 없고 동작은 SCOPE_UNKNOWN 사유로 막힌다", () => {
    expect(opsScheduleScope(sensor)).toBeNull();
    expect(opsScheduleScope({ ...sensor, repository: "repo" })).toBe(JSON.stringify(["repo", ""]));
    const { container } = render(<ScheduleBoard items={[sensor]} actions={{ run: vi.fn(), checkStatus: vi.fn() }} />);
    expect(screen.getByRole("button", { name: "센서 끄기" })).toBeDisabled();
    expect(container.textContent).toContain("코드 위치·저장소를 알 수 없어 조작할 수 없습니다.");
  });

  it("같은 위치라도 저장소가 다르면 범위가 다르다", () => {
    expect(opsScheduleScope({ ...sensor, code_location: "loc", repository: "a" }))
      .not.toBe(opsScheduleScope({ ...sensor, code_location: "loc", repository: "b" }));
  });
});

describe("최근 실행 띠", () => {
  it("링크의 누르는 영역은 24px 이상(보이는 칸은 그대로)", () => {
    const { container } = render(<RunStrip runs={[{ run_id: "r1", status: "SUCCESS", started_at: T("10:00"), duration_ms: 1000 }]} runHref={(id) => `/runs/${id}`} />);
    const link = container.querySelector("a")!;
    expect(link.className).toContain("min-h-6");
    expect(link.className).toContain("min-w-6");
    expect(link.querySelector("span")!.className).toContain("h-4 w-2");
  });
});

describe("실패 서명 상세", () => {
  const signature: OpsFailureSignature = {
    signature: "v1:9c2e51d0a4b7", state: "acked", job_keys: ["loc:sync"], reason: "STEP_FAILURE", step_key: "fetch", error_class: "httpx.ReadTimeout",
    sqlstate: null, upstream: "data-go-kr", first_seen_at: T("08:00"), last_seen_at: T("10:00"), count_24h: 3, count_total: 9, last_run_id: "r9",
    sample_message: "<b>timeout</b>", ack: { by: "admin", at: T("10:05"), memo: "상위 장애" }, mute_until: null,
    delivery: { channel: "telegram", status: "sent", at: T("10:01"), error_code: null },
    allowed_actions: [{ action: "failure.unmute", tier: 0, disabled_reason: null }],
  };

  it("원인·발생·영향 job·대표 message(텍스트로만)·확인·전달·동작", () => {
    const { container } = render(<FailureSignatureDetail data={signature} links={{ run: (id) => `/runs/${id}`, job: (k) => `/jobs/${k}` }}
      actions={{ run: vi.fn(), checkStatus: vi.fn() }} />);
    expect(screen.getByRole("heading", { level: 2 }).textContent).toBe("v1:9c2e51d0a4b7");
    expect(container.textContent).toContain("step 실패");
    expect(container.textContent).toContain("24시간 3 · 전체 9");
    expect(container.querySelector("b")).toBeNull();
    expect(container.querySelector('[data-slot="failure-signature-sample"]')?.textContent).toBe("<b>timeout</b>");
    expect(screen.getByRole("link", { name: "r9" })).toHaveAttribute("href", "/runs/r9");
    expect(container.textContent).toContain("상위 장애");
    expect(container.querySelector('[data-slot="failure-inbox-delivery"]')).not.toBeNull();
  });

  it("데이터가 없으면 대체 화면", () => {
    const { container } = render(<FailureSignatureDetail data={null} loading />);
    expect(container.querySelector('[data-slot="failure-signature-detail"]')).not.toBeNull();
  });
});
