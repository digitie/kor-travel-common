// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BackupHistoryTable, RestorePhaseList, RestoreSwapDialog } from "../src/backup-restore";
import {
  RESTORE_PHASES, RestoreRejectedError, formatBytes, isBackupStale, isRestoreReasonValid, phaseStatuses,
  type BackupRecord, type RestorePlan, type RestoreRun,
} from "../src/backup-restore-model";

function record(over: Partial<BackupRecord> = {}): BackupRecord {
  return {
    role: "map_app", backup_id: "20261217T030000Z-1a2b3c4d", state: "available", reason: null,
    pinned: false, created_at: "2026-12-17T03:00:00Z", database: "kor_travel_map",
    size_bytes: 23_456_789, sha256: "abcdef0123456789".repeat(4), schema_revision: "476_x",
    server_version: "18.1", source_instance: "shared", retention: "default", labels: {}, ...over,
  };
}

const PLAN: RestorePlan = {
  run_id: "20261217T040000Z-00aa11bb", backup_id: "20261217T030000Z-1a2b3c4d",
  database: "kor_travel_map", staging: "kor_travel_map__rs_00aa11bb",
  previous: "kor_travel_map__prev_20261217040000",
  confirm_phrase: "RESTORE kor_travel_map FROM 20261217T030000Z-1a2b3c4d", plan_digest: "t".repeat(64),
  findings: [{ code: "PG_MAJOR_UPGRADE", blocking: false, message: "높은 major" }],
  steps: [...RESTORE_PHASES], notes: ["이전 DB가 남습니다."], can_run: true,
  current_oid: 1, dump_sha256: "a".repeat(64),
};

function run(state: RestoreRun["state"], phases: RestoreRun["phases"]): RestoreRun {
  return {
    run_id: PLAN.run_id, kind: "restore_swap", role: "map_app", backup_id: PLAN.backup_id,
    database: { name: PLAN.database, oid: 1 }, state, phases, executor: "ops", requester: null,
    reason: "복원 시험", started_at: "2026-12-17T04:00:00Z", finished_at: null,
  };
}

afterEach(() => vi.useRealTimers());

describe("백업 모델", () => {
  it("사유·신선도·크기·단계 상태를 계산한다", () => {
    expect(isRestoreReasonValid("  abcd ")).toBe(false);
    expect(isRestoreReasonValid("장애 복구 요청")).toBe(true);
    expect(isRestoreReasonValid("x".repeat(501))).toBe(false);
    const now = new Date("2026-12-18T10:00:00Z");
    expect(isBackupStale("2026-12-17T03:00:00Z", 24, now)).toBe(true);
    expect(isBackupStale("2026-12-17T20:00:00Z", 24, now)).toBe(false);
    expect(isBackupStale(null, 24, now)).toBeNull();
    expect(formatBytes(1536)).toBe("1.5 KiB");
    expect(formatBytes(null)).toBe("—");
    const rows = phaseStatuses(run("running", [
      { name: "preflight", status: "done", started_at: null, finished_at: null, code: null, message: "" },
      { name: "restoring", status: "running", started_at: null, finished_at: null, code: null, message: "" },
    ]));
    expect(rows.map((row) => row.status).slice(0, 3)).toEqual(["done", "running", "pending"]);
  });
});

describe("백업 이력 표", () => {
  it("열·상태 배지·고정 표시와 신선도 경고를 보인다", () => {
    render(
      <BackupHistoryTable
        items={[record({ state: "verified", pinned: true }), record({ backup_id: "20261216T030000Z-00000000", state: "unreadable", reason: "MANIFEST_INVALID", sha256: null })]}
        expectedIntervalHours={{ map_app: 24, map_dagster: 24 }}
        now={new Date("2026-12-19T10:00:00Z")}
        renderActions={(item) => <button type="button">복원 {item.backup_id.slice(-4)}</button>}
      />,
    );
    expect(screen.getByText("검증됨")).toBeTruthy();
    expect(screen.getByText("고정")).toBeTruthy();
    expect(screen.getByText("MANIFEST_INVALID")).toBeTruthy();
    expect(screen.getByText("abcdef012345")).toBeTruthy();
    expect(screen.getAllByText("22.4 MiB")).toHaveLength(2);
    const stale = screen.getByRole("status");
    expect(stale.textContent).toContain("map_app: 최근 백업이 기대 간격보다 오래됨");
    expect(stale.textContent).toContain("map_dagster: 백업 없음");
    expect(screen.getByRole("button", { name: "복원 3c4d" })).toBeTruthy();
  });

  it("로딩 중에는 신선도 경고를 내지 않는다", () => {
    render(<BackupHistoryTable items={[]} isLoading expectedIntervalHours={{ map_app: 24 }} />);
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText("불러오는 중…")).toBeTruthy();
  });
});

describe("단계 목록", () => {
  it("조회 실패 중 진행 단계는 확인 불가로 둔다", () => {
    render(<RestorePhaseList pollFailed run={run("running", [
      { name: "switching", status: "running", started_at: null, finished_at: null, code: null, message: "" },
    ])} />);
    expect(screen.getByText("확인 불가")).toBeTruthy();
    expect(document.querySelector('[data-status="done"]')).toBeNull();
    expect(document.querySelector('[data-status="unknown"]')).not.toBeNull();
  });
});

describe("복원 교체 대화", () => {
  async function openDialog(plan: RestorePlan = PLAN) {
    const execute = vi.fn(async () => ({ run_id: plan.run_id }));
    let current = run("running", [
      { name: "preflight", status: "done", started_at: null, finished_at: null, code: null, message: "" },
      { name: "restoring", status: "running", started_at: null, finished_at: null, code: null, message: "" },
    ]);
    const loadRun = vi.fn(async () => current);
    const onOpenChange = vi.fn();
    render(<RestoreSwapDialog open onOpenChange={onOpenChange} loadPlan={async () => plan} execute={execute} loadRun={loadRun} />);
    await screen.findByText(plan.previous);
    return { execute, loadRun, onOpenChange, setRun: (next: RestoreRun) => { current = next; } };
  }

  it("blocking finding이 있으면 입력 없이 실행할 수 없다", async () => {
    await openDialog({ ...PLAN, can_run: false, findings: [{ code: "UNTRUSTED_ARTIFACT", blocking: true, message: "group 쓰기 권한" }] });
    expect(screen.getByRole("alert").textContent).toContain("UNTRUSTED_ARTIFACT");
    expect(screen.queryByLabelText("확인 문구")).toBeNull();
    expect(screen.getByRole("button", { name: "복원 교체 실행" })).toBeDisabled();
  });

  it("사유와 정확 문구가 맞아야 실행하고, 실행 중에는 닫히지 않는다", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { execute, loadRun, onOpenChange, setRun } = await openDialog();
    const submit = screen.getByRole("button", { name: "복원 교체 실행" });
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: "RESTORE kor_travel_map" } });
    expect(submit).toBeDisabled();
    expect(screen.getByText("문구가 일치하지 않습니다.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: PLAN.confirm_phrase } });
    expect(submit).toBeEnabled();
    fireEvent.click(submit);
    await waitFor(() => expect(execute).toHaveBeenCalledWith({
      backup_id: PLAN.backup_id, run_id: PLAN.run_id, plan_digest: PLAN.plan_digest,
      confirm: PLAN.confirm_phrase, reason: "장애 복구 요청",
    }));
    await waitFor(() => expect(loadRun).toHaveBeenCalled());
    expect(screen.getByRole("button", { name: "닫기" })).toBeDisabled();
    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
    setRun(run("done", RESTORE_PHASES.map((name) => ({ name, status: "done" as const, started_at: null, finished_at: null, code: null, message: "" }))));
    await act(async () => { await vi.advanceTimersByTimeAsync(2100); });
    await screen.findByText(/교체를 마쳤습니다/);
    for (const button of screen.getAllByRole("button", { name: "닫기" })) expect(button).toBeEnabled();
  });

  it("확정 거부면 오류를 보이고 계획을 다시 조회할 수 있다", async () => {
    const execute = vi.fn(async () => { throw new RestoreRejectedError("PLAN_CHANGED"); });
    render(<RestoreSwapDialog open onOpenChange={() => {}} loadPlan={async () => PLAN} execute={execute} loadRun={vi.fn()} />);
    await screen.findByText(PLAN.previous);
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: PLAN.confirm_phrase } });
    fireEvent.click(screen.getByRole("button", { name: "복원 교체 실행" }));
    expect(await screen.findByText(/실행 요청이 거부되었습니다\(PLAN_CHANGED\)/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "계획 다시 조회" })).toBeTruthy();
  });

  it("결과 불명 실패는 계획의 run_id로 진행을 조회한다", async () => {
    const execute = vi.fn(async () => { throw new TypeError("network"); });
    const loadRun = vi.fn(async () => run("running", []));
    render(<RestoreSwapDialog open onOpenChange={() => {}} loadPlan={async () => PLAN} execute={execute} loadRun={loadRun} />);
    await screen.findByText(PLAN.previous);
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: PLAN.confirm_phrase } });
    fireEvent.click(screen.getByRole("button", { name: "복원 교체 실행" }));
    await waitFor(() => expect(loadRun).toHaveBeenCalledWith(PLAN.run_id));
    expect(screen.getByRole("button", { name: "닫기" })).toBeDisabled();
  });

  it("부모가 새 callback으로 다시 그려도 입력과 진행을 유지한다", async () => {
    const loadPlan = vi.fn(async () => PLAN);
    const props = { open: true, onOpenChange: () => {}, execute: async () => ({ run_id: PLAN.run_id }), loadRun: async () => run("running", []) };
    const { rerender } = render(<RestoreSwapDialog {...props} loadPlan={loadPlan} />);
    await screen.findByText(PLAN.previous);
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    rerender(<RestoreSwapDialog {...props} loadPlan={async () => PLAN} execute={async () => ({ run_id: PLAN.run_id })} />);
    expect((screen.getByLabelText(/사유/) as HTMLTextAreaElement).value).toBe("장애 복구 요청");
    expect(loadPlan).toHaveBeenCalledTimes(1);
  });

  async function startPolling() {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const dialog = await openDialog();
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: PLAN.confirm_phrase } });
    fireEvent.click(screen.getByRole("button", { name: "복원 교체 실행" }));
    await waitFor(() => expect(dialog.loadRun).toHaveBeenCalled());
    return dialog;
  }

  it("작업자가 사라지면 진행 단계를 미확인으로 두고 재실행 없이 닫는다", async () => {
    const { execute, loadRun, onOpenChange, setRun } = await startPolling();
    setRun({ ...run("running", [
      { name: "switching", status: "running", started_at: null, finished_at: null, code: null, message: "" },
    ]), abandoned: true });
    await act(async () => { await vi.advanceTimersByTimeAsync(2100); });
    expect(screen.getByRole("alert")).toHaveTextContent(PLAN.run_id);
    expect(screen.getByText("확인 불가")).toBeTruthy();
    await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
    expect(loadRun).toHaveBeenCalledTimes(2);
    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(execute).toHaveBeenCalledTimes(1);
  });

  it("교체 확인 실패 후 복원본을 유지한 경우 교체 전 중단으로 표시하지 않는다", async () => {
    const { setRun } = await startPolling();
    setRun({ ...run("failed", []), resolution: "kept_restored" });
    await act(async () => { await vi.advanceTimersByTimeAsync(2100); });
    expect(screen.getByRole("alert")).toHaveTextContent("복원본을 유지");
    expect(screen.queryByText(/교체 전 단계/)).toBeNull();
  });

  it("알 수 없는 실행 상태는 성공으로 간주하지 않는다", async () => {
    const { setRun } = await startPolling();
    setRun(run("unexpected" as RestoreRun["state"], []));
    await act(async () => { await vi.advanceTimersByTimeAsync(2100); });
    expect(screen.getByRole("alert")).toHaveTextContent(PLAN.run_id);
  });

  it.each(["pending", "hung"])("%s 조회도 5분 뒤 멈추고 닫기를 허용한다", async (mode) => {
    const { execute, loadRun, setRun } = await startPolling();
    const pending = { ...run("running", []), pending: true };
    setRun(pending);
    if (mode === "hung") loadRun.mockImplementation(() => new Promise<RestoreRun>(() => {}));
    await act(async () => { await vi.advanceTimersByTimeAsync(2100); });
    await act(async () => { await vi.advanceTimersByTimeAsync(300000); });
    expect(screen.getByText(new RegExp(PLAN.run_id))).toBeTruthy();
    for (const button of screen.getAllByRole("button", { name: "닫기" })) expect(button).toBeEnabled();
    const calls = loadRun.mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
    expect(loadRun).toHaveBeenCalledTimes(calls);
    expect(execute).toHaveBeenCalledTimes(1);
  });

  it("연속 조회 실패가 쌓이면 실행 ID를 알리고 닫을 수 있게 한다", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const loadRun = vi.fn(async () => { throw new Error("502"); });
    render(<RestoreSwapDialog open onOpenChange={() => {}} loadPlan={async () => PLAN} execute={async () => ({ run_id: PLAN.run_id })} loadRun={loadRun} />);
    await screen.findByText(PLAN.previous);
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: PLAN.confirm_phrase } });
    fireEvent.click(screen.getByRole("button", { name: "복원 교체 실행" }));
    await waitFor(() => expect(loadRun).toHaveBeenCalled());
    for (let i = 0; i < 6; i += 1) await act(async () => { await vi.advanceTimersByTimeAsync(2100); });
    expect(screen.getByText(new RegExp(PLAN.run_id))).toBeTruthy();
    for (const button of screen.getAllByRole("button", { name: "닫기" })) expect(button).toBeEnabled();
  });

  it("실행 대기 중 부모가 닫았다 다시 열어도 잠기지 않는다", async () => {
    let resolve: (value: { run_id: string }) => void = () => {};
    const execute = vi.fn(() => new Promise<{ run_id: string }>((done) => { resolve = done; }));
    const onOpenChange = vi.fn();
    const props = { onOpenChange, loadPlan: async () => PLAN, execute, loadRun: async () => run("running", []) };
    const { rerender } = render(<RestoreSwapDialog open {...props} />);
    await screen.findByText(PLAN.previous);
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
    fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: PLAN.confirm_phrase } });
    fireEvent.click(screen.getByRole("button", { name: "복원 교체 실행" }));
    rerender(<RestoreSwapDialog open={false} {...props} />);
    await act(async () => { resolve({ run_id: PLAN.run_id }); });
    rerender(<RestoreSwapDialog open {...props} />);
    await screen.findByText(PLAN.previous);
    for (const button of screen.getAllByRole("button", { name: "닫기" })) expect(button).toBeEnabled();
    fireEvent.click(screen.getAllByRole("button", { name: "닫기" })[0]!);
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });
});
