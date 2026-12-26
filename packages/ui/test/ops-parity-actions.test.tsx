// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// parity §3.1: 매개변수 명세·대상 재정의·확인 대화 입력·결과 미상 고정 지속·감사 이력·운영자 확정·스케줄 cron override.
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { OpsActionParam, OpsActionRecord, OpsScheduleItem } from "../src/ops-contract.gen";
import { buildActionParams, initialParamDraft, splitList, validateCron, visibleParams } from "../src/ops-action-params";
import { ConfirmAction } from "../src/ops-confirm";
import { OpsActionStateProvider, clearOpsActionStorage, createOpsActionStateStore } from "../src/ops-action-state";
import { OpsActionBar } from "../src/ops-screen-parts";
import { pruneParamDraft } from "../src/ops-action-params";
import { OpsScreenAction, type OpsActionHandlers, type OpsScreenActionRequest } from "../src/ops-screen-parts";
import { ActionHistory } from "../src/ops-action-history";
import { ScheduleBoard, scheduleItemKey } from "../src/ops-schedule-board";

afterEach(() => {
  vi.restoreAllMocks();
});

const T = (hm: string) => `2026-12-17T${hm}:00+09:00`;

const SCOPE_SPEC: OpsActionParam[] = [
  { name: "scope_type", label: "범위 유형", kind: "select", required: true, options: [
    { value: "provider_dataset", label: "데이터셋" }, { value: "bbox", label: "사각 영역" }, { value: "feature_ids", label: "feature ID" },
  ] },
  { name: "dataset", label: "데이터셋", kind: "select", required: true, when: { scope_type: ["provider_dataset"] }, options: [
    { value: "1", label: "축제" }, { value: "2", label: "날씨" },
  ] },
  { name: "sync_scope", label: "동기화 범위", kind: "select", required: true, when: { scope_type: ["provider_dataset"] }, options: [
    { value: "all", label: "전체", when: { dataset: ["1", "2"] } }, { value: "kma:grid", label: "격자", when: { dataset: ["2"] } },
  ] },
  { name: "min_lon", label: "최소 경도", kind: "number", required: true, min: -180, max: 180, when: { scope_type: ["bbox"] } },
  { name: "feature_ids", label: "ID", kind: "list", required: true, max_items: 3, max_length: 8, when: { scope_type: ["feature_ids"] } },
  { name: "priority", label: "우선순위", kind: "integer", min: 0, max: 1000, default: 50 },
  { name: "dry", label: "즉시", kind: "boolean" },
];

describe("매개변수 명세", () => {
  it("cron: 5필드·범위·분 간격 제한", () => {
    expect(validateCron("0 * * * *")).toBe(true);
    expect(validateCron("*/15 1-5 * * 1,3", 10)).toBe(true);
    expect(validateCron("*/5 * * * *", 10)).toBe(false);
    expect(validateCron("1,2 * * * *", 10)).toBe(false);
    expect(validateCron("60 * * * *")).toBe(false);
    expect(validateCron("0 * * *")).toBe(false);
    expect(validateCron("5-1 * * * *")).toBe(false);
    expect(validateCron("0 0 32 * *")).toBe(false);
  });

  it("조건부 표시·연쇄 선택지·숨은 값은 보내지 않는다", () => {
    const draft = { ...initialParamDraft(SCOPE_SPEC), scope_type: "provider_dataset", dataset: "1", sync_scope: "kma:grid", min_lon: "300" };
    expect(visibleParams(SCOPE_SPEC, draft).map((p) => p.name)).toEqual(["scope_type", "dataset", "sync_scope", "priority", "dry"]);
    const wrong = buildActionParams(SCOPE_SPEC, draft);
    expect(wrong).toEqual({ ok: false, errors: { sync_scope: "목록에서 고르세요." } });
    const ok = buildActionParams(SCOPE_SPEC, { ...draft, dataset: "2" });
    expect(ok).toEqual({ ok: true, params: { scope_type: "provider_dataset", dataset: "2", sync_scope: "kma:grid", priority: 50, dry: false } });
  });

  it("목록·숫자 범위·필수", () => {
    const base = { ...initialParamDraft(SCOPE_SPEC), scope_type: "feature_ids" };
    expect(splitList("a, b\nc\n\n")).toEqual(["a", "b", "c"]);
    expect(buildActionParams(SCOPE_SPEC, { ...base, feature_ids: "" })).toMatchObject({ ok: false, errors: { feature_ids: "필수 입력입니다." } });
    expect(buildActionParams(SCOPE_SPEC, { ...base, feature_ids: "a,a" })).toMatchObject({ ok: false });
    expect(buildActionParams(SCOPE_SPEC, { ...base, feature_ids: "a,b,c,d" })).toMatchObject({ ok: false, errors: { feature_ids: "최대 3개까지 입력할 수 있습니다." } });
    expect(buildActionParams(SCOPE_SPEC, { ...base, feature_ids: "a,b", priority: "1.5" })).toMatchObject({ ok: false, errors: { priority: "정수를 입력하세요." } });
    expect(buildActionParams(SCOPE_SPEC, { ...base, feature_ids: "a,b", priority: "" })).toEqual({ ok: true, params: { scope_type: "feature_ids", feature_ids: ["a", "b"], dry: false } });
  });
});

function dialogConfirm() {
  return screen.getByRole("alertdialog").querySelector<HTMLButtonElement>('button[data-slot="alert-dialog-action"]')!;
}

describe("확인 대화 입력", () => {
  it("tier 0이라도 명세가 있으면 대화를 열고, 올바를 때만 params를 넘긴다", () => {
    const confirm = vi.fn();
    const spec: OpsActionParam[] = [{ name: "cron", label: "cron", kind: "cron", required: true, min_minute_step: 10 }];
    render(<ConfirmAction tier={0} label="cron 변경" paramsSpec={spec} initialParams={{ cron: "0 * * * *" }} onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "cron 변경" }));
    const input = screen.getByLabelText(/cron/, { selector: "input" });
    expect((input as HTMLInputElement).value).toBe("0 * * * *");
    fireEvent.change(input, { target: { value: "*/5 * * * *" } });
    expect(dialogConfirm()).toBeDisabled();
    expect(screen.getByRole("alertdialog").textContent).toContain("cron 형식");
    fireEvent.change(input, { target: { value: "*/30 * * * *" } });
    fireEvent.click(dialogConfirm());
    expect(confirm).toHaveBeenCalledWith({ reason: null, confirm_text: null, params: { cron: "*/30 * * * *" } });
  });
});

function handlers() {
  const calls: OpsScreenActionRequest[] = [];
  const value: OpsActionHandlers = {
    run: vi.fn(async (request: OpsScreenActionRequest) => {
      calls.push(request);
      return { result: "unknown" as const };
    }),
    checkStatus: vi.fn(async () => ({ result: "unknown" as const })),
  };
  return { handlers: value, calls };
}

describe("대상 재정의·결과 미상 지속", () => {
  it("서버 target이 행 대상보다 우선하고 대화 params가 요청에 실린다", async () => {
    const { handlers: h, calls } = handlers();
    render(
      <OpsActionStateProvider>
        <OpsScreenAction allowed={{ action: "job.launch", tier: 1, target: { kind: "job", id: "loc:sync" }, params: [{ name: "note", label: "메모", kind: "text" }] }}
          target={{ kind: "schedule", id: "sync_hourly" }} handlers={h} />
      </OpsActionStateProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "실행 시작" }));
    fireEvent.change(screen.getByLabelText("메모"), { target: { value: "수동" } });
    await act(async () => { fireEvent.click(dialogConfirm()); });
    expect(calls[0]).toMatchObject({ action: "job.launch", target: { kind: "job", id: "loc:sync" }, params: { note: "수동" } });
    // 결과 미상: 다시 시도는 같은 키·같은 params
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "다시 시도" })); });
    expect(calls[1]).toEqual(calls[0]);
  });

  it("storage를 주면 확정되지 않은 의도만 남고 새 저장소가 이어받는다", () => {
    const data = new Map<string, string>();
    const storage = { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => void data.set(k, v), removeItem: (k: string) => void data.delete(k) };
    expect(() => createOpsActionStateStore({ storage })).toThrow();
    const store = createOpsActionStateStore({ storage, namespace: "schedules", owner: "op1" });
    store.setDraft("params:abc", { cron: "0 * * * *" });
    store.setDraft("memo", "비밀 메모");
    store.updateEntry("k1", (entry) => ({ ...entry, intent: { action: "schedule.set_cron", actionId: "abc" }, outcome: { kind: "result", response: { result: "unknown" } } }));
    store.updateEntry("k2", (entry) => ({ ...entry, intent: null, outcome: { kind: "result", response: { result: "accepted" } } }));
    const raw = data.get("kt-ops-actions:schedules:op1")!;
    expect(raw).toContain("abc");
    expect(raw).not.toContain("비밀 메모");
    expect(createOpsActionStateStore({ storage, namespace: "schedules", owner: "op2" }).getEntry("k1").intent).toBeNull();
    const restored = createOpsActionStateStore({ storage, namespace: "schedules", owner: "op1" });
    expect(restored.getEntry("k1").intent?.actionId).toBe("abc");
    expect(restored.getEntry("k1").pending).toBe(false);
    expect(restored.getEntry("k2").outcome).toBeNull();
    expect(restored.getDraft("params:abc")).toEqual({ cron: "0 * * * *" });
    restored.updateEntry("k1", (entry) => ({ ...entry, intent: null }));
    expect(data.has("kt-ops-actions:schedules:op1")).toBe(false);
  });

  it("깨진 저장 값과 쓰기 실패는 무시한다", () => {
    const storage = { getItem: () => "{oops", setItem: () => { throw new Error("quota"); }, removeItem: () => {} };
    const store = createOpsActionStateStore({ storage, owner: "op1" });
    expect(() => store.updateEntry("k", (entry) => ({ ...entry, intent: { action: "a", actionId: "x" } }))).not.toThrow();
  });
});

const RECORD: OpsActionRecord = {
  action_id: "0b0f6c1e-4f6a-4d0a-8f1e-2f6c1e4f6a4d", action: "schedule.set_cron", target: { kind: "schedule", id: "sync_hourly" },
  actor: "op1", tier: 2, dry_run: false, state: "done", result: "unknown", reason_code: "DAGSTER_UNKNOWN", reason: "야간 부하 분산",
  effect: null, attempt: 1, request_id: "r1", created_at: T("10:00"), updated_at: T("10:01"),
};

describe("동작 이력·운영자 확정", () => {
  it("동작 ID·결과·사유·확정 정보를 보이고 결과 미상만 확정 버튼이 있다", () => {
    render(<ActionHistory items={[RECORD, { ...RECORD, action_id: "1b0f6c1e-4f6a-4d0a-8f1e-2f6c1e4f6a4d", result: "accepted", reason_code: null,
      resolved_by: "operator", resolution_actor: "op2", resolution_reason: "Dagster 화면에서 확인" }]} resolve={vi.fn()} />);
    const rows = screen.getAllByRole("row").slice(1);
    expect(screen.getAllByRole("columnheader").slice(0, 3).map((cell) => cell.textContent)).toEqual(["결과", "동작", "시각"]);
    expect(rows[0]!.textContent).toContain(RECORD.action_id);
    expect(rows[0]!.textContent).toContain("결과 미확정");
    // 좁은 칸의 단추는 동작 칸에, 넓은 칸의 단추는 처리 칸에 있고 CSS가 하나만 보인다.
    expect(within(rows[0]!).getAllByRole("button", { name: "결과 확인 처리" }).map((button) => button.closest("th,td")!.tagName)).toEqual(["TH", "TD"]);
    expect(within(rows[1]!).queryByRole("button", { name: "결과 확인 처리" })).toBeNull();
    expect(rows[1]!.querySelector('[data-resolved-by="operator"]')?.textContent).toContain("확인자 op2");
  });

  it("겹침을 모르는 채 저장한 동작은 결과 아래에 그렇다고 적는다", () => {
    const saved = { ...RECORD, result: "accepted" as const, reason_code: null };
    render(<ActionHistory items={[{ ...saved, effect: { overlap: "pending" } }, { ...saved, action_id: "b", effect: { overlap: null } }]} />);
    const rows = screen.getAllByRole("row").slice(1);
    expect(within(rows[0]!).getByText("겹침 계산 전")).toBeTruthy();
    expect(rows[1]!.textContent).not.toContain("겹침");
  });

  it("요청자는 이름으로 보이고 확정에는 원래 값을 넘긴다", async () => {
    const resolve = vi.fn(async () => ({ result: "blocked" as const, reason_code: "OPERATOR_CONFIRMED_NOT_APPLIED" }));
    render(<ActionHistory items={[{ ...RECORD, actor_name: "김운영" }]} resolve={resolve} />);
    expect(screen.getByText("김운영")).toBeTruthy();
    expect(screen.queryByText("op1")).toBeNull();
    fireEvent.click(screen.getAllByRole("button", { name: "결과 확인 처리" })[0]!);
    fireEvent.change(screen.getByLabelText("확인 결과"), { target: { value: "not_applied" } });
    fireEvent.change(screen.getByLabelText(/확인 근거/), { target: { value: "스케줄이 그대로임" } });
    fireEvent.click(dialogConfirm());
    await waitFor(() => expect(resolve).toHaveBeenCalled());
    expect(JSON.stringify(resolve.mock.calls[0])).toContain("op1");
    expect(JSON.stringify(resolve.mock.calls[0])).not.toContain("김운영");
  });

  it("진행과 결과는 같은 요청자의 두 칸에만 보이고 ID가 같은 다른 요청자에게 보이지 않는다", async () => {
    let done = (_: { result: "accepted" }) => {};
    render(<ActionHistory items={[RECORD, { ...RECORD, actor: "op2" }]} resolve={() => new Promise((ok) => { done = ok; })} />);
    const buttons = () => screen.getAllByRole("button", { name: "결과 확인 처리" });
    fireEvent.click(buttons()[0]!);
    fireEvent.change(screen.getByLabelText("확인 결과"), { target: { value: "applied" } });
    fireEvent.change(screen.getByLabelText(/확인 근거/), { target: { value: "실행 기록에서 확인" } });
    fireEvent.click(dialogConfirm());
    expect(buttons().map((button) => button.getAttribute("aria-busy"))).toEqual(["true", "true", null, null]);
    await act(async () => done({ result: "accepted" }));
    expect(screen.getAllByRole("status").map((status) => status.textContent)).toEqual(["확정했습니다.", "확정했습니다."]);
  });

  it("확정은 결과 선택과 사유 5자가 있어야 보내진다", async () => {
    const resolve = vi.fn(async () => ({ result: "blocked" as const, reason_code: "OPERATOR_CONFIRMED_NOT_APPLIED" }));
    const resolved = vi.fn();
    render(<ActionHistory items={[RECORD]} resolve={resolve} onResolved={resolved} />);
    fireEvent.click(screen.getAllByRole("button", { name: "결과 확인 처리" })[0]!);
    expect(dialogConfirm()).toBeDisabled();
    fireEvent.change(screen.getByLabelText("확인 결과"), { target: { value: "not_applied" } });
    fireEvent.change(screen.getByLabelText(/확인 근거/), { target: { value: " 스케줄 cron이 그대로임 " } });
    await act(async () => { fireEvent.click(dialogConfirm()); });
    expect(resolve).toHaveBeenCalledWith(RECORD.action_id, { resolution: "not_applied", reason: "스케줄 cron이 그대로임", actor: "op1" });
    expect(resolved).toHaveBeenCalled();
    expect(screen.getAllByRole("status")[0]!.textContent).toBe("확정했습니다.");
  });
});

const SCHEDULE: OpsScheduleItem = {
  name: "sync_hourly", kind: "schedule", job_key: "loc:sync", status: "RUNNING", default_status: "RUNNING", cron: "*/30 * * * *", timezone: "Asia/Seoul",
  flags: { override: true, overdue: false }, holds: [], next_tick_at: T("11:00"), src_ver: "1",
  last_tick: { status: "FAILURE", at: T("10:00"), run_id: null, error_code: "SENSOR_ERROR", error_message: "timeout talking to upstream" },
  default_cron: "0 * * * *", override_cron: "*/30 * * * *", override_effective: false, note: "야간 분산",
  allowed_actions: [
    { action: "schedule.set_cron", tier: 2, params: [{ name: "cron", label: "cron", kind: "cron", required: true, min_minute_step: 10 }] },
    { action: "job.launch", tier: 2, target: { kind: "job", id: "loc:sync" } },
  ],
};

describe("스케줄 cron override·선택", () => {
  it("override·코드 기본값·불일치·tick 오류 문구를 보인다", () => {
    const { container } = render(<ScheduleBoard items={[SCHEDULE]} />);
    const cron = container.querySelector('[data-slot="schedule-board-cron"]')!;
    expect(cron.textContent).toContain("운영 override */30 * * * *");
    expect(cron.querySelector('[data-slot="schedule-board-override-mismatch"]')).toBeTruthy();
    expect(cron.textContent).toContain("코드 기본값 0 * * * *");
    expect(cron.textContent).toContain("야간 분산");
    expect(container.querySelector('[data-slot="schedule-board-tick-error"]')?.textContent).toBe("timeout talking to upstream");
  });

  it("cron 변경 대화는 지금 override로 시작하고 run-now는 job 대상으로 간다", async () => {
    const { handlers: h, calls } = handlers();
    render(<ScheduleBoard items={[SCHEDULE]} actions={h} />);
    fireEvent.click(screen.getByRole("button", { name: "cron 변경" }));
    expect((screen.getByLabelText(/cron/, { selector: "input" }) as HTMLInputElement).value).toBe("*/30 * * * *");
    fireEvent.click(screen.getByRole("button", { name: "닫기" }));
    fireEvent.click(screen.getByRole("button", { name: "실행 시작" }));
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "운영자 수동 실행" } });
    await act(async () => { fireEvent.click(dialogConfirm()); });
    expect(calls[0]).toMatchObject({ action: "job.launch", target: { kind: "job", id: "loc:sync" }, reason: "운영자 수동 실행" });
  });

  it("selectedKey 행을 강조·스크롤하고 클릭은 onSelect", () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const select = vi.fn();
    const other = { ...SCHEDULE, name: "other", allowed_actions: [] };
    const { container } = render(<ScheduleBoard items={[other, SCHEDULE]} selectedKey={scheduleItemKey(SCHEDULE)} onSelect={select} />);
    const row = container.querySelector('[data-schedule-key="schedule:sync_hourly"]')!;
    expect(row.getAttribute("data-state")).toBe("selected");
    expect(row.getAttribute("aria-current")).toBe("true");
    expect(scroll).toHaveBeenCalled();
    fireEvent.click(container.querySelector('[data-schedule-key="schedule:other"]')!);
    expect(select).toHaveBeenCalledWith(other);
  });
});

describe("리뷰 보강", () => {
  it("연쇄 선택: 앞 선택이 바뀌면 사라진 선택지 값은 비운다", () => {
    const draft = { ...initialParamDraft(SCOPE_SPEC), scope_type: "provider_dataset", dataset: "1", sync_scope: "kma:grid" };
    expect(pruneParamDraft(SCOPE_SPEC, draft).sync_scope).toBe("");
    const kept = { ...draft, dataset: "2" };
    expect(pruneParamDraft(SCOPE_SPEC, kept)).toBe(kept);
  });

  it("저장 slot 정리·깨진 결과 모양은 버린다", () => {
    const data = new Map<string, string>([["kt-ops-actions:a:op1", "x"], ["other", "y"]]);
    const storage = {
      get length() { return data.size; },
      key: (i: number) => [...data.keys()][i] ?? null,
      getItem: (k: string) => data.get(k) ?? null,
      setItem: (k: string, v: string) => void data.set(k, v),
      removeItem: (k: string) => void data.delete(k),
    };
    clearOpsActionStorage(storage);
    expect([...data.keys()]).toEqual(["other"]);
    data.set("kt-ops-actions:default:op1", JSON.stringify({ v: 1, params: [], entries: [["k", { intent: { action: "a", actionId: "x" }, outcome: { kind: "result" } }]] }));
    const store = createOpsActionStateStore({ storage, owner: "op1" });
    expect(store.getEntry("k").intent?.actionId).toBe("x");
    expect(store.getEntry("k").outcome).toBeNull();
  });

  it("미리보기 항목은 실행 대화 안으로 합쳐지고 입력이 바뀌면 앞 계획을 숨긴다", async () => {
    const calls: OpsScreenActionRequest[] = [];
    const h: OpsActionHandlers = {
      run: vi.fn(async (request: OpsScreenActionRequest) => {
        calls.push(request);
        return request.dry_run ? { result: "accepted" as const, effect: { count: 3 } } : { result: "accepted" as const };
      }),
      checkStatus: vi.fn(async () => ({ result: "unknown" as const })),
    };
    const spec: OpsActionParam[] = [{ name: "ids", label: "ID", kind: "list", required: true }];
    render(<OpsActionBar target={{ kind: "work_item", id: "update_request" }} handlers={h} params={() => ({ row: "r1" })}
      renderOutcome={(_, response) => response.effect ? <span data-slot="plan">계획 {String(response.effect.count)}</span> : null}
      actions={[{ action: "request.create", tier: 1, params: spec }, { action: "request.create", tier: 0, dry_run: true, params: spec }]} />);
    expect(screen.getAllByRole("button", { name: /갱신 요청 만들기/ })).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "갱신 요청 만들기" }));
    fireEvent.change(screen.getByLabelText(/ID/), { target: { value: "a\nb" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "미리보기(dry-run)" })); });
    expect(calls[0]).toMatchObject({ action: "request.create", dry_run: true, params: { row: "r1", ids: ["a", "b"] } });
    expect(screen.getByRole("alertdialog").querySelector('[data-slot="plan"]')?.textContent).toBe("계획 3");
    fireEvent.change(screen.getByLabelText(/ID/), { target: { value: "a" } });
    expect(screen.getByRole("alertdialog").querySelector('[data-slot="plan"]')).toBeNull();
    await act(async () => { fireEvent.click(dialogConfirm()); });
    expect(calls[1]).toMatchObject({ action: "request.create", params: { row: "r1", ids: ["a"] } });
    expect(calls[1]!.dry_run).toBeUndefined();
    expect(calls[1]!.actionId).not.toBe(calls[0]!.actionId);
  });

  it("결과 미상이면 운영자 확인 처리 대화가 버튼 옆에 보인다", async () => {
    const resolve = vi.fn(async () => ({ result: "accepted" as const }));
    const { handlers: base } = handlers();
    render(<OpsScreenAction allowed={{ action: "schedule.stop", tier: 0 }} target={{ kind: "schedule", id: "s" }} handlers={{ ...base, resolve }} />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "스케줄 끄기" })); });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "결과 확인" })); });
    fireEvent.click(screen.getByRole("button", { name: "결과 확인 처리" }));
    fireEvent.change(screen.getByLabelText("확인 결과"), { target: { value: "applied" } });
    fireEvent.change(screen.getByLabelText(/확인 근거/), { target: { value: "Dagster에서 중지 확인" } });
    await act(async () => { fireEvent.click(dialogConfirm()); });
    expect(resolve).toHaveBeenCalledWith(expect.any(String), { resolution: "applied", reason: "Dagster에서 중지 확인" });
  });
});
