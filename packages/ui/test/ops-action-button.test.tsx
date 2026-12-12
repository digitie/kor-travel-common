// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ActionButton, newActionId, type OpsActionRunRequest, type OpsActionRunResponse } from "../src/ops-action-button";
import { OpsStatusProvider } from "../src/ops-badges";
import { createOpsStatusRegistry } from "../src/ops-status";

afterEach(() => vi.restoreAllMocks());

function mockUuids() {
  let n = 0;
  return vi.spyOn(globalThis.crypto, "randomUUID").mockImplementation(() => {
    n += 1;
    return `00000000-0000-4000-8000-00000000000${n}` as `${string}-${string}-${string}-${string}-${string}`;
  });
}

describe("동작 버튼", () => {
  it("비활성 이유가 있으면 보이되 비활성이고 이유를 aria-describedby로 잇는다", () => {
    const run = vi.fn();
    render(<ActionButton allowed={{ action: "run.reexecute", tier: 1, disabled_reason: "RUN_NOT_FINISHED" }} label="재실행" run={run} checkStatus={vi.fn()} />);
    const button = screen.getByRole("button", { name: "재실행" });
    expect(button).toBeDisabled();
    const describedBy = button.getAttribute("aria-describedby")!;
    expect(document.getElementById(describedBy)?.textContent).toBe("실행이 아직 끝나지 않았습니다.");
    fireEvent.click(button);
    expect(run).not.toHaveBeenCalled();
  });

  it("네트워크 오류·unknown 뒤 재시도는 같은 actionId·같은 본문, 확정 결과 뒤에만 새 id", async () => {
    mockUuids();
    const calls: OpsActionRunRequest[] = [];
    const responses: Array<OpsActionRunResponse | Error> = [new Error("network"), { result: "unknown", httpStatus: 202 }, { result: "accepted", httpStatus: 202 }];
    const run = vi.fn(async (request: OpsActionRunRequest) => {
      calls.push(request);
      const next = responses.shift()!;
      if (next instanceof Error) throw next;
      return next;
    });
    const checkStatus = vi.fn(async () => ({ result: "unknown" as const }));
    render(<ActionButton allowed={{ action: "failure.ack", tier: 0 }} label="확인 표시" run={run} checkStatus={checkStatus} />);

    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 표시" })); });
    expect(screen.getByRole("status").textContent).toContain("요청을 보내지 못했습니다");
    expect(screen.getByRole("button", { name: "확인 표시" })).toBeDisabled();

    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "다시 시도" })); });
    expect(screen.getByRole("status").textContent).toContain("결과 확인 필요");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "결과 확인" })); });
    expect(checkStatus).toHaveBeenCalledWith(calls[0]!.actionId);

    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "다시 시도" })); });
    expect(screen.getByRole("status").textContent).toContain("접수됨");
    expect(screen.queryByRole("button", { name: "다시 시도" })).toBeNull();
    expect(calls.map((c) => c.actionId)).toEqual([calls[0]!.actionId, calls[0]!.actionId, calls[0]!.actionId]);
    expect(calls[1]).toEqual(calls[0]);

    // 스냅샷 토큰이 없으면 반영 대기 잠금을 쓰지 않는다(예전 동작).
    expect(screen.getByRole("button", { name: "확인 표시" })).toBeEnabled();
    responses.push({ result: "unchanged", httpStatus: 200 });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 표시" })); });
    expect(calls).toHaveLength(4);
    expect(calls[3]!.actionId).not.toBe(calls[0]!.actionId);
    expect(screen.getByRole("status").textContent).toContain("변경 없음");
  });

  it("결과 확인이 확정 결과를 돌려주면 주 버튼이 다시 켜지고 다음 의도는 새 id다", async () => {
    mockUuids();
    const ids: string[] = [];
    const run = vi.fn(async (request: OpsActionRunRequest) => {
      ids.push(request.actionId);
      return { result: ids.length === 1 ? ("unknown" as const) : ("accepted" as const) };
    });
    const checkStatus = vi.fn(async () => ({ result: "accepted" as const }));
    render(<ActionButton allowed={{ action: "failure.ack", tier: 0 }} label="확인 표시" run={run} checkStatus={checkStatus} />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 표시" })); });
    expect(screen.getByRole("button", { name: "확인 표시" })).toBeDisabled();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "결과 확인" })); });
    expect(checkStatus).toHaveBeenCalledWith(ids[0]);
    expect(screen.getByRole("button", { name: "확인 표시" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "다시 시도" })).toBeNull();
    expect(screen.queryByRole("button", { name: "결과 확인" })).toBeNull();
    expect(screen.getByRole("status").textContent).toContain("접수됨");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "확인 표시" })); });
    expect(ids).toHaveLength(2);
    expect(ids[1]).not.toBe(ids[0]);
  });

  it("accepted 뒤 반영 대기는 스냅샷 토큰이 바뀌면 풀린다 — 같은 객체가 그대로 와도(react-query 구조 공유)", async () => {
    mockUuids();
    const run = vi.fn(async () => ({ result: "accepted" as const }));
    // 서버가 같은 동작을 다시 내려 주고 react-query가 deep-equal 항목을 같은 참조로 유지하는 경우.
    const allowed = { action: "run.reexecute", tier: 0 as const };
    const { rerender } = render(<ActionButton allowed={allowed} label="재실행" run={run} checkStatus={vi.fn()} snapshotVersion="v1" />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "재실행" })); });
    expect(screen.getByRole("button", { name: "재실행" })).toBeDisabled();
    expect(screen.getByRole("status").textContent).toContain("반영 대기");
    rerender(<ActionButton allowed={allowed} label="재실행" run={run} checkStatus={vi.fn()} snapshotVersion="v1" />);
    expect(screen.getByRole("button", { name: "재실행" })).toBeDisabled();
    rerender(<ActionButton allowed={allowed} label="재실행" run={run} checkStatus={vi.fn()} snapshotVersion="v2" />);
    expect(screen.getByRole("button", { name: "재실행" })).toBeEnabled();
    // 앞 스냅샷의 성공 결과(accepted) 문구는 지운다.
    expect(screen.queryByRole("status")).toBeNull();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "재실행" })); });
    expect(run).toHaveBeenCalledTimes(2);
  });

  it("토큰이 바뀌어도 막힘·거부 결과와 이유는 다음 시도까지 남는다", async () => {
    mockUuids();
    const responses = [{ result: "rejected" as const, httpStatus: 422, reason_code: "REASON_REQUIRED" }, { result: "blocked" as const, httpStatus: 409, reason_code: "COOLDOWN" }];
    const run = vi.fn(async () => responses.shift()!);
    const allowed = { action: "dataset.refresh", tier: 0 as const };
    const { rerender } = render(<ActionButton allowed={allowed} label="지금 갱신" run={run} checkStatus={vi.fn()} snapshotVersion="v1" />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "지금 갱신" })); });
    expect(screen.getByRole("status").textContent).toContain("거부됨");
    // onResult에서 재조회 → 새 토큰. 거부 이유가 바로 사라지면 안 된다.
    rerender(<ActionButton allowed={allowed} label="지금 갱신" run={run} checkStatus={vi.fn()} snapshotVersion="v2" />);
    expect(screen.getByRole("status").textContent).toContain("사유를 5자 이상 입력해야 합니다.");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "지금 갱신" })); });
    rerender(<ActionButton allowed={allowed} label="지금 갱신" run={run} checkStatus={vi.fn()} snapshotVersion="v3" />);
    expect(screen.getByRole("status").textContent).toContain("막힘");
    expect(screen.getByRole("status").textContent).toContain("대기 시간이 끝나지 않았습니다.");
  });

  it("같은 토큰이어도 서버 동작 항목 내용이 바뀌면 잠금이 풀린다", async () => {
    mockUuids();
    const run = vi.fn(async () => ({ result: "accepted" as const }));
    const { rerender } = render(<ActionButton allowed={{ action: "failure.mute", tier: 0 }} label="음소거" run={run} checkStatus={vi.fn()} snapshotVersion="v1" />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "음소거" })); });
    rerender(<ActionButton allowed={{ action: "failure.mute", tier: 0 }} label="음소거" run={run} checkStatus={vi.fn()} snapshotVersion="v1" />);
    expect(screen.getByRole("button", { name: "음소거" })).toBeDisabled();
    rerender(<ActionButton allowed={{ action: "failure.mute", tier: 1 }} label="음소거" run={run} checkStatus={vi.fn()} snapshotVersion="v1" />);
    expect(screen.getByRole("button", { name: "음소거" })).toBeEnabled();
  });

  it("dry-run 결과는 효과 없음 문구이고 반영 대기로 막지 않는다", async () => {
    mockUuids();
    const run = vi.fn(async () => ({ result: "accepted" as const, effect: { rows: 3 } }));
    render(<ActionButton allowed={{ action: "dataset.refresh", tier: 0 }} label="미리보기" run={run} checkStatus={vi.fn()} dryRun />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "미리보기" })); });
    expect(screen.getByRole("status").textContent).toBe("미리보기 완료 — 효과 없음");
    expect(screen.getByRole("button", { name: "미리보기" })).toBeEnabled();
  });

  it("randomUUID가 없는 비보안 컨텍스트에서도 UUID v4를 만든다", () => {
    const original = globalThis.crypto.randomUUID;
    Object.defineProperty(globalThis.crypto, "randomUUID", { value: undefined, configurable: true });
    try {
      expect(newActionId()).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    } finally {
      Object.defineProperty(globalThis.crypto, "randomUUID", { value: original, configurable: true });
    }
  });

  it("tier 2 사유를 요청에 싣고 막힘 이유 코드를 문구로 보인다", async () => {
    mockUuids();
    const run = vi.fn(async () => ({ result: "blocked" as const, httpStatus: 409, reason_code: "COOLDOWN" }));
    render(<ActionButton allowed={{ action: "run.cancel", tier: 2 }} label="실행 취소" run={run} checkStatus={vi.fn()} dryRun={false} />);
    fireEvent.click(screen.getByRole("button", { name: "실행 취소" }));
    fireEvent.change(screen.getByLabelText(/사유/), { target: { value: "상위 장애로 중단" } });
    await act(async () => {
      fireEvent.click(screen.getByRole("alertdialog").querySelector('button[data-slot="alert-dialog-action"]')!);
    });
    expect(run).toHaveBeenCalledWith({ action: "run.cancel", actionId: "00000000-0000-4000-8000-000000000001", reason: "상위 장애로 중단", dry_run: false });
    const status = screen.getByRole("status");
    expect(status.textContent).toContain("막힘");
    expect(status.textContent).toContain("대기 시간이 끝나지 않았습니다.");
    expect(status.querySelector('[data-slot="ops-action-result"]')).toHaveAttribute("data-tone", "warning");
  });

  it("결과 라벨은 앱 확장 레지스트리를 따른다", async () => {
    const registry = createOpsStatusRegistry({ action_result: { accepted: { label: "접수됨", tone: "info" } } });
    render(<OpsStatusProvider registry={registry}>
      <ActionButton allowed={{ action: "failure.unmute", tier: 0 }} label="음소거 해제" run={async () => ({ result: "accepted" })} checkStatus={vi.fn()} />
    </OpsStatusProvider>);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "음소거 해제" })); });
    expect(screen.getByRole("status").querySelector('[data-slot="ops-action-result"]')).toHaveAttribute("data-tone", "info");
  });
});
