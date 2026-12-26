// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AddressRefreshPanel } from "../src/address-refresh.js";
import { AdminLogoutButton } from "../src/admin-shell.js";
import { BackupHistoryTable, RestoreSwapDialog } from "../src/backup-restore.js";
import { RestoreRejectedError, type RestorePlan } from "../src/backup-restore-model.js";
import { DagsterOperations } from "../src/dagster-operations.js";
import { OpsListError } from "../src/ops-explorer-parts.js";
import { CallExplorer } from "../src/ops-call-tables.js";
import { LogExplorer } from "../src/ops-log-viewer.js";
import { RequestTimeline } from "../src/ops-request-timeline.js";
import { responseRequestId, thrownMessage, thrownRequestId, withRequestId } from "../src/request-id.js";
import { AdminAccountsSection, AdminFirstPasswordPage } from "../src/settings-accounts.js";
import { ApiCheckList } from "../src/settings-management.js";
import { AuthEventTable, PublicApiKeyPanel, SecretSettingsForm, SettingsBoundary } from "../src/settings.js";
import { VirtualTable } from "../src/virtual-table.js";

const ID = "0199c7a2-4b1e-7d53-9c0a-6f2e8b5d1a44";
const TEXT = "시험용으로 실패했습니다.";
const ERROR = withRequestId(TEXT, ID);
const failed = (body: unknown = { request_id: ID }, status = 500) => Response.json(body, { status });
const noop = () => {};

beforeEach(() => vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

/** 오류 안내 안에서 번호를 단추로 복사할 수 있고, 문구 끝에 괄호로 남지 않는다. */
async function expectNote(text = TEXT) {
  const copy = await screen.findByRole("button", { name: "요청 번호 복사" });
  const alert = copy.closest<HTMLElement>("[role=alert]")!;
  expect(alert).toHaveTextContent(text);
  expect(within(alert).getByText(ID)).toBeInTheDocument();
  expect(document.body).not.toHaveTextContent("(요청 번호");
}

const columns = [{ id: "name", header: "이름", cell: () => "" }];
const shown: [string, ReactElement][] = [
  ["설정 구역", <SettingsBoundary sessionKey="s" state="error" errorMessage={ERROR} />],
  ["로그인 기록", <AuthEventTable error={ERROR} />],
  ["공개 API 키 목록", <PublicApiKeyPanel keys={[]} onCreate={vi.fn()} onRevoke={vi.fn()} error={ERROR} />],
  ["로그아웃", <AdminLogoutButton onLogout={noop} error={ERROR} />],
  ["운영 목록", <OpsListError message={ERROR} />],
  ["요청 타임라인", <RequestTimeline data={null} isError error={ERROR} />],
  ["표", <VirtualTable data={[]} columns={columns} isError error={new Error(ERROR)} />],
  ["Dagster 화면", <DagsterOperations snapshot={null} error={ERROR} onRefresh={noop} runUrl={String} scheduleUrl={String} />],
  ["백업 이력", <BackupHistoryTable items={[]} error={ERROR} />],
];
it.each(shown)("%s의 오류에서 요청 번호를 복사한다", async (_name, view) => {
  render(view);
  await expectNote();
});

it("앱이 그린 오류 화면은 그대로 둔다", () => {
  render(<><AuthEventTable error={<b>직접 그린 오류</b>} /><BackupHistoryTable items={[]} error={<i>백업 오류</i>} /></>);
  expect(screen.getByText("직접 그린 오류").tagName).toBe("B");
  expect(screen.getByText("백업 오류").tagName).toBe("I");
});

it("비밀값 저장이 실패하면 앱이 정한 문구와 번호를 보인다", async () => {
  render(<SecretSettingsForm title="키" onSave={async () => { throw new Error("원문"); }} errorMessage={() => ERROR}
    fields={[{ key: "a", label: "A 키", status: { configured: false, hint: null } }]} />);
  fireEvent.change(screen.getByLabelText("A 키"), { target: { value: "example-only" } });
  fireEvent.click(screen.getByRole("button", { name: "저장" }));
  await expectNote();
});

it("로그아웃과 목록이 던진 오류에서는 번호만 보이고 원문은 감춘다", async () => {
  const raw = Object.assign(new Error("원문 오류"), { requestId: ID });
  render(<AdminLogoutButton onLogout={async () => { throw raw; }} />);
  fireEvent.click(screen.getByRole("button", { name: "로그아웃" }));
  await expectNote("로그아웃하지 못했습니다.");
  expect(screen.getByRole("button", { name: "로그아웃" })).toHaveAccessibleDescription("로그아웃하지 못했습니다. 다시 시도해 주세요.");
  cleanup();
  render(<CallExplorer fetchOutbound={async () => { throw raw; }} />);
  await expectNote("아웃바운드 집계를 불러오지 못했습니다.");
  cleanup();
  render(<LogExplorer fetchPage={async () => { throw raw; }} />);
  await expectNote("로그를 불러오지 못했습니다.");
  expect(document.body).not.toHaveTextContent("원문 오류");
});

it("연결 검사는 번호를 붙인 문구만 보이고 원문은 감춘다", async () => {
  const run = vi.fn<() => Promise<unknown>>().mockRejectedValueOnce(new Error(ERROR)).mockResolvedValueOnce({ id: "a", status: "?" })
    .mockRejectedValueOnce(new Error("원문 오류"));
  render(<ApiCheckList sessionKey="s" checks={[{ id: "a", label: "예시" }]} run={run} />);
  const check = () => fireEvent.click(screen.getByRole("button", { name: "예시 점검" }));
  check();
  await expectNote();
  for (const count of [2, 3]) {
    check();
    await waitFor(() => { expect(run).toHaveBeenCalledTimes(count); expect(screen.getByRole("status")).toHaveTextContent("점검 실패"); });
    expect(screen.queryByRole("alert")).toBeNull();
  }
  run.mockRejectedValueOnce(new Error("https://x.test/?token=abc 실패 (요청 번호 r1)"));
  check();
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("token=[REDACTED] 실패"));
});

const PLAN: RestorePlan = {
  run_id: "r", backup_id: "b", database: "d", staging: "s", previous: "p", confirm_phrase: "RESTORE", plan_digest: "t", findings: [],
  steps: [], notes: [], can_run: true, current_oid: 1, dump_sha256: "a",
};
it("복원 창은 계획 조회 실패와 거절의 문구를 번호와 함께 보인다", async () => {
  const loadPlan = vi.fn<() => Promise<RestorePlan>>().mockRejectedValueOnce(new Error(ERROR)).mockRejectedValueOnce(new TypeError("Failed to fetch")).mockResolvedValue(PLAN);
  render(<RestoreSwapDialog open onOpenChange={noop} loadPlan={loadPlan} loadRun={vi.fn()}
    execute={async () => { throw new RestoreRejectedError("PLAN_CHANGED", ERROR); }} />);
  await expectNote();
  expect(screen.getByRole("alert")).toHaveTextContent("계획을 불러오지 못했습니다.");
  const retry = () => fireEvent.click(screen.getByRole("button", { name: "계획 다시 조회" }));
  retry();
  await waitFor(() => expect(screen.getByRole("alert").textContent).toBe("계획을 불러오지 못했습니다."));
  retry();
  fireEvent.change(await screen.findByLabelText(/사유/), { target: { value: "장애 복구 요청" } });
  fireEvent.change(screen.getByLabelText("확인 문구"), { target: { value: "RESTORE" } });
  fireEvent.click(screen.getByRole("button", { name: "복원 교체 실행" }));
  await expectNote();
  expect(screen.getByRole("alert")).toHaveTextContent("실행 요청이 거부되었습니다(PLAN_CHANGED).");
});

it("주소 갱신은 조회와 예약의 응답에서 번호를 읽는다", async () => {
  const summary = { total: 1, due: 0, failed: 0, configured: true, auto_enabled: true, in_progress: false, manual_cycle: false, refresh_months: 6, last_resolved_at: null, items: [] };
  vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValueOnce(failed()).mockResolvedValueOnce(Response.json(summary))
    .mockResolvedValueOnce(new Response("<html>", { status: 502, headers: { "x-request-id": ID } })));
  render(<AddressRefreshPanel runHref={String} />);
  await expectNote("주소 갱신 상태를 읽지 못했습니다.");
  fireEvent.click(screen.getByRole("button", { name: "상태 새로고침" }));
  const launch = screen.getByRole("button", { name: "전체 주소 수동 갱신" });
  await waitFor(() => expect(launch).toBeEnabled());
  expect(screen.queryByRole("alert")).toBeNull();
  fireEvent.click(launch);
  await expectNote("예약 결과를 확인하지 못했습니다.");
});

it("계정 화면은 까닭을 모르는 실패에만 번호를 보인다", async () => {
  const session = { sessionKey: "one", account: { username: "admin", isAdmin: true } };
  const accounts = { state: "ready", roles: ["admin", "operator"], events: [], accounts: [{
    username: "kim", roles: ["operator"], state: "active", temporary_expires_at: null, last_login_at: null, failures_24h: 0, self: false, first: false }] };
  let list = () => failed();
  let post = () => failed({ error: "INTERNAL", request_id: ID });
  vi.stubGlobal("fetch", async (path: string, init: RequestInit = {}) =>
    path === "/api/auth/password" ? Response.json({ version: 1 }) : init.method === "POST" ? post() : list());
  render(<AdminAccountsSection session={session} />);
  await expectNote("계정 목록을 불러오지 못했습니다.");
  list = () => Response.json(accounts);
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  fireEvent.click(await screen.findByRole("button", { name: "계정 추가" }));
  const dialog = within(screen.getByRole("dialog"));
  const submit = () => {
    fireEvent.change(dialog.getByLabelText(/^아이디/), { target: { value: "lee" } });
    fireEvent.change(dialog.getByLabelText(/내 비밀번호/), { target: { value: "example-only" } });
    fireEvent.click(dialog.getByRole("button", { name: "계정 추가" }));
  };
  submit();
  await expectNote("바꾸지 못했습니다.");
  post = () => failed({ error: "USERNAME_TAKEN", request_id: ID }, 409);
  submit();
  expect(await dialog.findByText(/이미 있는 아이디입니다/)).toBeInTheDocument();
  expect(dialog.queryByText(ID)).toBeNull();
});

it("첫 비밀번호 화면의 로그아웃도 번호를 보인다", async () => {
  vi.stubGlobal("fetch", async (path: string) => path === "/api/auth/logout" ? failed() : Response.json({ version: 1 }));
  render(<AdminFirstPasswordPage />);
  fireEvent.click(screen.getByRole("button", { name: "로그아웃" }));
  await expectNote("로그아웃하지 못했습니다.");
});

it("던진 오류에서 보일 것만 고른다", async () => {
  expect(thrownRequestId(new Error(ERROR))).toBe(ID);
  expect(thrownRequestId({ requestId: ID })).toBe(ID);
  for (const error of [null, "글", new Error("번호 없음"), { requestId: "a b" }]) expect(thrownRequestId(error)).toBeNull();
  expect(thrownMessage(new Error(ERROR))).toBe(ERROR);
  // 번호를 문구에 붙이지 않은 오류는 원문일 수 있다.
  for (const error of [Object.assign(new Error("원문"), { requestId: ID }), new Error("원문"), "글", null]) expect(thrownMessage(error)).toBeNull();
  expect(await responseRequestId(failed())).toBe(ID);
  expect(await responseRequestId(new Response("<html>", { headers: { "x-request-id": ID } }))).toBe(ID);
});
