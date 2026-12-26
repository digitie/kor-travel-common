// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 데이터셋 화면 동등성(parity G8): 차원 열·다음 실행·이슈·작업 링크·내장 필터·선택, 상세 탭, 정책 편집기.
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { OpsDatasetDetail, OpsPolicyDocument } from "../src/ops-contract.gen";
import type { OpsDatasetItem } from "../src/ops-contract-pipeline";
import type { OpsActionHandlers, OpsScreenActionRequest } from "../src/ops-screen-parts";
import { DatasetFreshness, datasetDimensionColumns } from "../src/ops-dataset-freshness";
import { DatasetDetail } from "../src/ops-dataset-detail";
import { PolicyEditor, rebasePolicyDraft } from "../src/ops-policy-editor";

afterEach(() => {
  vi.restoreAllMocks();
});

const T = (hm: string) => `2026-12-12T${hm}:00+09:00`;

function handlers() {
  const calls: OpsScreenActionRequest[] = [];
  const run = vi.fn(async (request: OpsScreenActionRequest) => {
    calls.push(request);
    return { result: "accepted" as const };
  });
  const value: OpsActionHandlers = { run, checkStatus: vi.fn(async () => ({ result: "unknown" as const })) };
  return { handlers: value, calls };
}

const base: OpsDatasetItem = {
  dataset_key: "kma.vilage_fcst|nationwide", label: "단기예보", state: "fresh",
  flags: { quarantined: false, cooldown: false, quota_exhausted: false },
  policy: { revision: 3, expected_interval_ms: 3_600_000, sla_ms: 7_200_000 },
  actual: { last_success_at: T("09:00"), last_attempt_at: T("09:00"), observed_interval_p50_ms: 3_600_000 },
  consecutive_failures: 0, cooldown_until: null, quota: null, completeness: null,
  allowed_actions: [{ action: "dataset.refresh", tier: 1, disabled_reason: null }],
  dimensions: [{ key: "provider", label: "제공자", value: "kma" }, { key: "sync_scope", label: "범위", value: "nationwide" }],
  next_run_at: T("11:00"), schedule_names: ["kma_hourly"],
  issues: { open_count: 0, severity_counts: {} },
};
const failing: OpsDatasetItem = {
  ...base, dataset_key: "mois.license|seoul", label: "인허가", state: "stale", consecutive_failures: 3,
  policy: { ...base.policy, enabled: false, summary: "targeted 금지" },
  dimensions: [{ key: "provider", label: "제공자", value: "mois" }, { key: "operation", label: "작업", value: "full" }],
  next_run_at: null, schedule_names: [],
  issues: { open_count: 2, severity_counts: { high: 1, low: 1 } },
  active_work_item: { kind: "update_request", item_id: "0f3c9a1b-0000-4000-8000-000000000001", status: "running" },
};
const unknownItem: OpsDatasetItem = { ...base, dataset_key: "geo.areas", label: "행정구역", state: "unknown", dimensions: [] };

describe("데이터셋 신선도 — 차원·필터·선택", () => {
  it("차원 열은 처음 본 순서, 다음 실행·이슈·정책 꺼짐·진행 중 작업 링크", () => {
    expect(datasetDimensionColumns([base, failing]).map((c) => c.label)).toEqual(["제공자", "범위", "작업"]);
    const { container } = render(
      <DatasetFreshness items={[base, failing]} filters links={{ workItem: (r) => `/w/${r.kind}/${r.item_id}`, issues: (i) => `/issues?d=${i.dataset_key}` }} />,
    );
    const headers = [...container.querySelectorAll('[data-slot="dataset-freshness-table"] thead th')].map((n) => n.textContent);
    expect(headers).toEqual(expect.arrayContaining(["제공자", "범위", "작업", "다음 실행", "이슈"]));
    const rows = container.querySelectorAll('[data-slot="dataset-freshness-table"] tbody tr');
    expect(rows[0]!.querySelector('[data-dimension="sync_scope"]')?.textContent).toBe("nationwide");
    expect(rows[0]!.querySelector('[data-slot="dataset-freshness-next"]')?.getAttribute("title")).toBe("kma_hourly");
    expect(rows[1]!.textContent).toContain("스케줄 없음");
    expect(rows[1]!.querySelector('[data-slot="dataset-freshness-policy-off"]')?.textContent).toBe("정책 꺼짐");
    expect(rows[1]!.textContent).toContain("targeted 금지");
    const issue = rows[1]!.querySelector('[data-slot="dataset-freshness-issues"] a')!;
    expect(issue.getAttribute("href")).toBe("/issues?d=mois.license|seoul");
    expect(issue.querySelector("span")?.getAttribute("title")).toBe("high 1 · low 1");
    const work = within(rows[1] as HTMLElement).getByRole("link", { name: /update_request:0f3c9a1b/ });
    expect(work.getAttribute("href")).toBe("/w/update_request/0f3c9a1b-0000-4000-8000-000000000001");
    expect(rows[1]!.querySelector('[data-domain="work_item"]')?.textContent).toBe("진행 중");
  });

  it("차원은 상태 앞에 두고, 고른 차원만 상태 뒤로 옮긴다", () => {
    const headers = () => screen.getAllByRole("columnheader").map((cell) => cell.textContent).slice(0, 5);
    const { rerender } = render(<DatasetFreshness items={[base]} />);
    expect(headers()).toEqual(["데이터셋", "제공자", "범위", "상태", "주기(설정 / 실제)"]);
    rerender(<DatasetFreshness items={[base]} dimensionsAfterState={["provider", "없는 차원"]} />);
    expect(headers()).toEqual(["데이터셋", "범위", "상태", "제공자", "주기(설정 / 실제)"]);
  });

  it("검색·상태 필터와 요약 수", () => {
    const neverRun: OpsDatasetItem = { ...base, dataset_key: "new.one", label: "신규", state: "never_run", dimensions: [] };
    const { container } = render(<DatasetFreshness items={[base, failing, unknownItem, neverRun]} filters />);
    const summary = container.querySelector('[data-slot="dataset-freshness-summary"]')!;
    expect(summary.querySelector('[data-count="rows"]')?.textContent).toBe("행 4");
    expect(summary.querySelector('[data-count="never_run"]')?.textContent).toBe("미실행 1");
    expect(summary.querySelector('[data-count="failing"]')?.textContent).toBe("실패 1");
    expect(summary.querySelector('[data-count="stale"]')?.textContent).toBe("SLA 초과 1");
    expect(summary.querySelector('[data-count="issues"]')?.textContent).toBe("이슈 2");
    const bodyRows = () => container.querySelectorAll('[data-slot="dataset-freshness-table"] tbody tr[data-dataset-key]');
    fireEvent.change(screen.getByLabelText("검색"), { target: { value: "MOIS" } });
    expect([...bodyRows()].map((r) => r.getAttribute("data-dataset-key"))).toEqual(["mois.license|seoul"]);
    fireEvent.change(screen.getByLabelText("검색"), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText("상태"), { target: { value: "unknown" } });
    expect([...bodyRows()].map((r) => r.getAttribute("data-dataset-key"))).toEqual(["geo.areas"]);
    fireEvent.change(screen.getByLabelText("상태"), { target: { value: "never_run" } });
    expect([...bodyRows()].map((r) => r.getAttribute("data-dataset-key"))).toEqual(["new.one"]);
    fireEvent.change(screen.getByLabelText("상태"), { target: { value: "issues" } });
    expect([...bodyRows()].map((r) => r.getAttribute("data-dataset-key"))).toEqual(["mois.license|seoul"]);
    fireEvent.change(screen.getByLabelText("검색"), { target: { value: "없는이름" } });
    expect(screen.getByText("조건에 맞는 데이터셋이 없습니다.")).toBeTruthy();
  });

  it("필터 막대는 opt-in(기본 없음)이고 선택 행은 강조·스크롤, 클릭·Enter로 선택, 동작 칸 클릭은 선택하지 않는다", () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const onSelect = vi.fn();
    const { handlers: h } = handlers();
    const { container, rerender } = render(<DatasetFreshness items={[base, failing]} onSelect={onSelect} actions={h} />);
    expect(container.querySelector('[data-slot="dataset-freshness-filters"]')).toBeNull();
    fireEvent.click(within(container.querySelector('tr[data-dataset-key="mois.license|seoul"]') as HTMLElement).getByRole("button", { name: "지금 갱신" }));
    fireEvent.click(screen.getByRole("button", { name: "닫기" }));
    expect(onSelect).not.toHaveBeenCalled();
    const row = container.querySelector('tr[data-dataset-key="mois.license|seoul"]') as HTMLElement;
    fireEvent.click(row);
    expect(onSelect).toHaveBeenLastCalledWith(failing);
    fireEvent.keyDown(row, { key: "Enter" });
    expect(onSelect).toHaveBeenCalledTimes(2);
    rerender(<DatasetFreshness items={[base, failing]} onSelect={onSelect} selectedKey="mois.license|seoul" />);
    const selected = container.querySelector('tr[data-dataset-key="mois.license|seoul"]')!;
    expect(selected.hasAttribute("data-selected")).toBe(true);
    expect(selected.getAttribute("aria-current")).toBe("true");
    expect(container.querySelector('tr[data-dataset-key="kma.vilage_fcst|nationwide"]')!.hasAttribute("data-selected")).toBe(false);
    expect(scroll).toHaveBeenCalledWith({ block: "nearest" });
  });
});

const policyDoc: OpsPolicyDocument = {
  revision: "5",
  fields: [
    { name: "interval_seconds", label: "주기(초)", kind: "integer", required: true, min: 60, max: 86400 },
    { name: "targeted", label: "타깃 정책", kind: "select", options: [{ value: "allow", label: "허용" }, { value: "deny", label: "금지" }] },
    { name: "enabled", label: "활성", kind: "boolean" },
    { name: "note", label: "메모", kind: "text" },
    { name: "deny_reason", label: "금지 사유", kind: "text", when: { targeted: ["deny"] } },
  ],
  values: { interval_seconds: 3600, targeted: "allow", enabled: true, note: "기존 메모" },
  editable: true,
};
const policyAllowed = { action: "dataset.policy_update", tier: 1 as const, disabled_reason: null };
const target = { kind: "dataset", id: "kma.vilage_fcst|nationwide" };

describe("데이터셋 상세", () => {
  const detail: OpsDatasetDetail = {
    item: { ...failing, allowed_actions: [...base.allowed_actions, policyAllowed] },
    scopes: [{ key: "seoul", label: "서울", state: "stale", last_success_at: T("06:00"), last_failure_at: T("09:00"), consecutive_failures: 3, eligible_after: T("10:30"), cursor: { page: 4 } }],
    recent_work_items: [{ kind: "import_job", item_id: "1111aaaa-0000-4000-8000-000000000000", status: "failed", created_at: T("09:00"), error: { code: "UPSTREAM", message: "상위 429" } }],
    recent_events: [{ log_id: "e1", at: T("09:01"), level: "ERROR", step_key: null, event: "fetch.failed", message: "한도 초과" }],
    policy_document: policyDoc,
  };

  it("상태·이력 탭: 범위 표·cursor JSON·작업·이벤트, 정책 탭과 확장 탭을 제어 모드로 바꾼다", async () => {
    const onPanelChange = vi.fn();
    const { handlers: h } = handlers();
    const { container, rerender } = render(
      <DatasetDetail data={detail} actions={h} panel="history" onPanelChange={onPanelChange}
        extraPanels={[{ key: "preview", label: "미리보기", render: () => <p>fixture 결과</p> }]} />,
    );
    expect(container.querySelector('[data-slot="dataset-detail-dimensions"]')?.textContent).toContain("mois");
    const scopeRow = container.querySelector('[data-scope="seoul"]')!;
    expect(scopeRow.querySelector('[data-domain="freshness"]')?.textContent).toBe("SLA 초과");
    expect(scopeRow.textContent).toContain("3");
    fireEvent.click(within(scopeRow as HTMLElement).getByRole("button", { name: "서울 cursor JSON 보기" }));
    expect(await screen.findByRole("dialog")).toBeTruthy();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(container.querySelector('[data-slot="dataset-detail-work-items"]')?.textContent).toContain("상위 429");
    expect(container.querySelector('[data-slot="dataset-detail-events"] [data-domain="log_level"]')?.textContent).toBe("오류");
    expect(container.querySelector('[data-slot="dataset-detail-active"] [data-domain="work_item"]')?.textContent).toBe("진행 중");
    expect(screen.getByRole("button", { name: "지금 갱신" })).toBeTruthy();
    const policyTab = screen.getByRole("tab", { name: "갱신 정책" });
    fireEvent.mouseDown(policyTab, { button: 0 });
    fireEvent.click(policyTab);
    expect(onPanelChange).toHaveBeenCalledWith("policy");
    rerender(<DatasetDetail data={detail} actions={h} panel="preview" onPanelChange={onPanelChange}
      extraPanels={[{ key: "preview", label: "미리보기", render: () => <p>fixture 결과</p> }]} />);
    expect(screen.getByText("fixture 결과")).toBeTruthy();
    rerender(<DatasetDetail data={detail} actions={h} panel="policy" />);
    expect(container.querySelector('[data-slot="policy-editor"]')).toBeTruthy();
  });

  it("탭을 옮겨도 저장하지 않은 정책 초안이 남는다(정책 탭은 숨겨 둔 채 mount)", () => {
    const { handlers: h } = handlers();
    const { container, rerender } = render(<DatasetDetail data={detail} actions={h} panel="policy" />);
    fireEvent.change(screen.getByLabelText("주기(초)", { exact: false }), { target: { value: "1800" } });
    rerender(<DatasetDetail data={detail} actions={h} panel="history" />);
    const policyPanel = container.querySelector('[data-panel="policy"]') as HTMLElement;
    expect(policyPanel.hidden).toBe(true);
    rerender(<DatasetDetail data={detail} actions={h} panel="policy" />);
    expect((screen.getByLabelText("주기(초)", { exact: false }) as HTMLInputElement).value).toBe("1800");
  });

  it("정책 문서가 없으면 정책 탭이 없고, 모르는 panel은 상태·이력으로", () => {
    render(<DatasetDetail data={{ ...detail, policy_document: null }} panel="policy" />);
    expect(screen.queryByRole("tab", { name: "갱신 정책" })).toBeNull();
    expect(screen.getByRole("tab", { name: "상태·이력" }).getAttribute("aria-selected")).toBe("true");
  });

  it("데이터가 없으면 대체 화면", () => {
    render(<DatasetDetail data={null} error="불러오지 못했습니다." onRetry={() => {}} />);
    expect(screen.getByRole("alert").textContent).toContain("불러오지 못했습니다.");
  });
});

describe("정책 편집기", () => {
  const field = (label: string) => screen.getByLabelText(label, { exact: false }) as HTMLInputElement;

  it("rebase는 내가 바꾼 필드만 유지하고 겹친 필드 수를 센다", () => {
    const result = rebasePolicyDraft(
      { a: "1", b: "x", c: true }, { a: "2", b: "x", c: true }, { a: "9", b: "y", c: false },
    );
    expect(result).toEqual({ draft: { a: "2", b: "y", c: false }, kept: 1, overlap: 1 });
  });

  it("저장은 기준 revision과 값으로 보낸다. 바뀐 값이 없거나 입력 오류면 막는다", async () => {
    const { handlers: h, calls } = handlers();
    const onSaved = vi.fn();
    render(<PolicyEditor documentKey="kma" document={policyDoc} target={target} handlers={h} allowed={policyAllowed} onSaved={onSaved} />);
    expect(screen.getByText("기준 revision r5")).toBeTruthy();
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeDisabled();
    expect(document.querySelector('[data-slot="policy-editor-blocked"]')?.textContent).toBe("바뀐 값이 없습니다.");
    fireEvent.change(field("주기(초)"), { target: { value: "30" } });
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeDisabled();
    expect(document.querySelector('[data-slot="policy-editor-blocked"]')?.textContent).toBe("입력 오류를 고친 뒤 저장하세요.");
    fireEvent.change(field("주기(초)"), { target: { value: "1800" } });
    fireEvent.change(field("메모"), { target: { value: "" } });
    expect(document.querySelector('[data-slot="policy-editor-changed"]')).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "정책 저장" }));
    const dialog = await screen.findByRole("alertdialog");
    await act(async () => { fireEvent.click(within(dialog).getByRole("button", { name: "정책 저장" })); });
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({
      action: "dataset.policy_update", target,
      params: { expected_revision: "5", values: { interval_seconds: 1800, targeted: "allow", enabled: true, note: null } },
    });
    // 숨은(when 거짓) 필드는 보내지 않는다.
    expect(Object.keys((calls[0]!.params as { values: object }).values)).not.toContain("deny_reason");
    expect(onSaved).toHaveBeenCalled();
  });

  it("편집 중 서버 revision이 바뀌면 초안을 지키고 저장을 막는다 — rebase", () => {
    const { handlers: h } = handlers();
    const { rerender, container } = render(<PolicyEditor documentKey="kma" document={policyDoc} target={target} handlers={h} allowed={policyAllowed} />);
    fireEvent.change(field("주기(초)"), { target: { value: "1800" } });
    rerender(<PolicyEditor documentKey="kma" document={{ ...policyDoc, revision: "6", values: { interval_seconds: 7200, targeted: "deny", enabled: true } }}
      target={target} handlers={h} allowed={policyAllowed} />);
    expect(screen.getByRole("alert").textContent).toContain("서버 정책이 바뀌었습니다");
    expect(field("주기(초)").value).toBe("1800");
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeDisabled();
    expect(container.querySelector('[data-slot="policy-editor-revision"]')?.textContent).toContain("최신 서버 revision r6");
    fireEvent.click(screen.getByRole("button", { name: "내 변경만 유지하고 새 값 기준으로" }));
    expect(field("주기(초)").value).toBe("1800");
    expect((screen.getByLabelText("타깃 정책") as HTMLSelectElement).value).toBe("deny");
    expect(screen.getByRole("status").textContent).toContain("내 변경 1개를 유지했습니다. 그중 1개는 서버에서도 바뀐 필드");
    expect(screen.getByText("기준 revision r6")).toBeTruthy();
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeEnabled();
  });

  it("서버 값 다시 불러오기는 초안을 버리고, 깨끗한 초안은 서버 갱신을 조용히 따른다", () => {
    const { handlers: h } = handlers();
    const { rerender } = render(<PolicyEditor documentKey="kma" document={policyDoc} target={target} handlers={h} allowed={policyAllowed} />);
    rerender(<PolicyEditor documentKey="kma" document={{ ...policyDoc, revision: "6", values: { ...policyDoc.values, interval_seconds: 7200 } }} target={target} handlers={h} allowed={policyAllowed} />);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(field("주기(초)").value).toBe("7200");
    fireEvent.change(field("주기(초)"), { target: { value: "1800" } });
    rerender(<PolicyEditor documentKey="kma" document={{ ...policyDoc, revision: "7", values: { ...policyDoc.values, interval_seconds: 600 } }} target={target} handlers={h} allowed={policyAllowed} />);
    fireEvent.click(screen.getByRole("button", { name: "서버 값 다시 불러오기" }));
    expect(field("주기(초)").value).toBe("600");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("편집 불가·권한 없음·새 정책", () => {
    const { handlers: h } = handlers();
    const { rerender } = render(<PolicyEditor documentKey="kma" document={{ ...policyDoc, editable: false, disabled_reason: "REVISION_EXHAUSTED" }} target={target} handlers={h} allowed={policyAllowed} />);
    expect(document.querySelector('[data-slot="policy-editor-blocked"]')?.textContent).toBe("정책 revision이 소진되어 더 저장할 수 없습니다.");
    expect(field("주기(초)").disabled).toBe(true);
    rerender(<PolicyEditor documentKey="kma" document={{ ...policyDoc, revision: null }} target={target} handlers={h} allowed={null} />);
    expect(screen.getByText("새 정책")).toBeTruthy();
    fireEvent.change(field("주기(초)"), { target: { value: "900" } });
    expect(document.querySelector('[data-slot="policy-editor-blocked"]')?.textContent).toBe("정책을 저장할 권한이 없습니다.");
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeDisabled();
  });

  it("다른 데이터셋으로 바뀌면 초안을 옮기지 않는다(같은 revision이어도)", async () => {
    const { handlers: h, calls } = handlers();
    const docB: OpsPolicyDocument = { ...policyDoc, revision: "5", values: { interval_seconds: 900, targeted: "deny", enabled: false, note: "B" } };
    const { rerender } = render(<PolicyEditor documentKey="A" document={policyDoc} target={target} handlers={h} allowed={policyAllowed} />);
    fireEvent.change(field("주기(초)"), { target: { value: "1800" } });
    const targetB = { kind: "dataset", id: "B" };
    rerender(<PolicyEditor documentKey="B" document={docB} target={targetB} handlers={h} allowed={policyAllowed} />);
    expect(field("주기(초)").value).toBe("900");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeDisabled();
    fireEvent.change(field("메모"), { target: { value: "B2" } });
    fireEvent.click(screen.getByRole("button", { name: "정책 저장" }));
    const dialog = await screen.findByRole("alertdialog");
    await act(async () => { fireEvent.click(within(dialog).getByRole("button", { name: "정책 저장" })); });
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({ target: targetB, params: { values: { interval_seconds: 900, targeted: "deny", note: "B2" } } });
  });

  it("결과 미확정(unknown) 뒤에는 막힌 상태여도 결과 확인·다시 시도가 남는다", async () => {
    const run = vi.fn(async () => ({ result: "unknown" as const }));
    const h: OpsActionHandlers = { run, checkStatus: vi.fn(async () => ({ result: "unknown" as const })) };
    const { rerender } = render(<PolicyEditor documentKey="kma" document={policyDoc} target={target} handlers={h} allowed={policyAllowed} />);
    fireEvent.change(field("주기(초)"), { target: { value: "1800" } });
    fireEvent.click(screen.getByRole("button", { name: "정책 저장" }));
    const dialog = await screen.findByRole("alertdialog");
    await act(async () => { fireEvent.click(within(dialog).getByRole("button", { name: "정책 저장" })); });
    // 서버 revision이 바뀌어 충돌로 막혀도 미확정 의도의 조작은 그대로 보인다.
    rerender(<PolicyEditor documentKey="kma" document={{ ...policyDoc, revision: "6" }} target={target} handlers={h} allowed={policyAllowed} />);
    expect(screen.getByText("결과 미확정")).toBeTruthy();
    expect(screen.getByRole("button", { name: "결과 확인" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "다시 시도" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "정책 저장" })).toBeDisabled();
  });
});
