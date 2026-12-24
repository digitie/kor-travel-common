// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { parseAdminRoles } from "../src/admin-identity.js";
import { useAdminSettingsSession } from "../src/settings.js";
import { AdminAccountsSection, AdminFirstPasswordPage } from "../src/settings-accounts.js";

const SESSION = { sessionKey: "one", account: { username: "admin", isAdmin: true } };
const ROLES = parseAdminRoles(["admin"]);
const MINE = "my-password";
const TEMPORARY = "example-only-0000";
const account = (username: string, extra = {}) => ({
  username, roles: ["operator"], state: "active", temporary_expires_at: null, last_login_at: 1_766_000_000, failures_24h: 0, self: false, first: false, ...extra,
});
const accounts = [
  account("admin", { roles: ["admin", "operator"], self: true }), account("ops-kim", { failures_24h: 3 }),
  account("ops-lee", { state: "password_change", temporary_expires_at: 1, last_login_at: null }), account("ops-park", { state: "disabled" }),
];
let list: Record<string, unknown>;
let answer: { status: number; body: unknown };
const posts: Record<string, unknown>[] = [];
const fetcher = vi.fn(async (path: string, init: RequestInit = {}) => {
  if (path === "/api/auth/password") return Response.json(init.method === "POST" ? { version: 2 } : { version: 1 });
  if (init.method !== "POST") return Response.json(list);
  posts.push(JSON.parse(String(init.body)));
  return Response.json(answer.body, { status: answer.status });
});
beforeEach(() => {
  list = { state: "ready", roles: ["admin", "operator"], accounts, events: [
    { id: 3, at: 1_766_000_200, actor: "admin", target: "admin", action: "set_roles", roles_before: ["admin"], roles_after: ["admin", "operator"] },
    { id: 2, at: 1_766_000_100, actor: "admin", target: "kim", action: "create", roles_before: [], roles_after: ["operator"] },
    { id: 1, at: 1_766_000_000, actor: "admin", target: "ops-park", action: "disable", roles_before: null, roles_after: null },
  ] };
  answer = { status: 200, body: { ok: true } };
  posts.length = 0;
  fetcher.mockClear();
  vi.stubGlobal("fetch", fetcher);
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
});
afterEach(() => vi.unstubAllGlobals());

const manage = async (name: string) => fireEvent.click(await screen.findByRole("button", { name: `${name} 관리` }));
const confirm = (button: string, typed = MINE) => {
  const dialog = within(screen.getByRole("dialog"));
  fireEvent.change(dialog.getByLabelText(/내 비밀번호/), { target: { value: typed } });
  fireEvent.click(dialog.getByRole("button", { name: button }));
};

it("계정의 상태와 실패 수, 최근 변경을 보인다", async () => {
  render(<AdminAccountsSection session={SESSION} />);
  const rows = within(await screen.findByRole("list", { name: "관리자 계정 목록" })).getAllByRole("listitem");
  expect(rows.map(row => row.textContent)).toEqual([
    expect.stringMatching(/admin나관리자, 운영자사용 중/), expect.stringMatching(/ops-kim운영자사용 중.*3회/),
    expect.stringMatching(/ops-lee.*임시 비밀번호 만료로그인한 적 없음/), expect.stringMatching(/ops-park.*사용 중지/),
  ]);
  expect(screen.getByText("admin이 ops-park 계정을 사용 중지")).toBeInTheDocument();
  expect(screen.getByText("admin이 kim 계정을 추가 (운영자)")).toBeInTheDocument();
  expect(screen.getByText("admin이 admin의 권한을 변경 (관리자 → 관리자, 운영자)")).toBeInTheDocument();
  expect(screen.getAllByText(/^2025년 12월 18일 04:33$/)).not.toHaveLength(0);
  expect(await screen.findByText("내 비밀번호")).toBeInTheDocument();
});

it("계정을 추가하고 임시 비밀번호를 한 번만 보인다", async () => {
  answer.body = { ok: true, temporary: TEMPORARY, synced: false };
  render(<AdminAccountsSection session={SESSION} />);
  fireEvent.click(await screen.findByRole("button", { name: "계정 추가" }));
  fireEvent.change(screen.getByLabelText(/아이디/), { target: { value: "ops-choi" } });
  confirm("계정 추가");
  expect(await screen.findByLabelText("임시 비밀번호")).toHaveValue(TEMPORARY);
  expect(posts).toEqual([{ action: "create", username: "ops-choi", roles: ["operator"], current_password: MINE }]);
  fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
  expect(screen.getByLabelText("임시 비밀번호")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "전달했습니다" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(document.body.innerHTML).not.toContain(TEMPORARY);
  expect(screen.getByText(/앱에 알리지 못했습니다/)).toBeInTheDocument();
});

it("사용 중지는 내 비밀번호로 확인하고, 틀리면 창을 닫지 않고 비밀번호를 비운다", async () => {
  answer = { status: 403, body: { error: "INVALID_CREDENTIALS" } };
  render(<AdminAccountsSection session={SESSION} />);
  await manage("ops-kim");
  fireEvent.click(screen.getByRole("button", { name: "사용 중지" }));
  confirm("사용 중지", "wrong");
  expect(await screen.findByRole("alert")).toHaveTextContent("내 비밀번호가 맞지 않습니다.");
  expect(within(screen.getByRole("dialog")).getByLabelText(/내 비밀번호/)).toHaveValue("");
  expect(screen.queryByText(/이전 버전으로 되돌렸을 때/)).toBeNull();
  answer = { status: 200, body: { ok: true } };
  confirm("사용 중지");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(posts.at(-1)).toEqual({ action: "disable", username: "ops-kim", current_password: MINE });
});

it("권한을 바꿔야 저장할 수 있고, 내 계정은 끄거나 관리자 권한을 뺄 수 없다", async () => {
  render(<AdminAccountsSection session={SESSION} />);
  await manage("admin");
  expect(screen.getByRole("checkbox", { name: "관리자" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "사용 중지" })).toBeNull();
  expect(screen.queryByRole("button", { name: "초기화" })).toBeNull();
  fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await manage("ops-kim");
  expect(screen.getByRole("button", { name: "권한 저장" })).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox", { name: "관리자" }));
  fireEvent.click(screen.getByRole("button", { name: "권한 저장" }));
  confirm("권한 저장");
  await waitFor(() => expect(posts).toEqual([{ action: "set_roles", username: "ops-kim", roles: ["admin", "operator"], current_password: MINE }]));
});

it("첫 계정을 끄기 전에 이전 버전으로 되돌릴 때의 영향을 알린다", async () => {
  list = { ...list, accounts: [account("admin", { first: true }), account("ops-kim", { self: true })] };
  render(<AdminAccountsSection session={SESSION} />);
  await manage("admin");
  fireEvent.click(screen.getByRole("button", { name: "사용 중지" }));
  expect(screen.getByText(/이전 버전으로 되돌렸을 때/)).toBeInTheDocument();
});

it("끈 계정은 다시 켜기만 할 수 있다", async () => {
  answer.body = { ok: true, temporary: TEMPORARY };
  render(<AdminAccountsSection session={SESSION} />);
  await manage("ops-park");
  expect(screen.queryByRole("checkbox")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "켜기" }));
  confirm("다시 켜기");
  expect(await screen.findByLabelText("임시 비밀번호")).toHaveValue(TEMPORARY);
});

/** 앱처럼 실제 훅에 연결한다. 창에 돌아올 때마다 `sessionKey`가 바뀐다. */
function Connected({ actor = "admin" }: { actor?: string | null }) {
  const session = useAdminSettingsSession({ actor, roles: ROLES, loading: false, failed: false, refetch: () => {}, subscribe });
  return <><output>{session.sessionKey}</output><AdminAccountsSection session={session} /></>;
}
const subscribe = () => () => {};
const comeBack = () => {
  const before = document.querySelector("output")!.textContent;
  act(() => { window.dispatchEvent(new Event("focus")); });
  expect(document.querySelector("output")!.textContent).not.toBe(before);
};

it("다른 창에 다녀와도 입력한 내용과 임시 비밀번호가 남고, 다른 계정이 되면 지운다", async () => {
  answer.body = { ok: true, temporary: TEMPORARY };
  const view = render(<Connected />);
  fireEvent.click(await screen.findByRole("button", { name: "계정 추가" }));
  fireEvent.change(screen.getByLabelText(/아이디/), { target: { value: "ops-choi" } });
  comeBack();
  expect(screen.getByLabelText(/아이디/)).toHaveValue("ops-choi");
  confirm("계정 추가");
  expect(await screen.findByLabelText("임시 비밀번호")).toHaveValue(TEMPORARY);
  comeBack();
  expect(screen.getByLabelText("임시 비밀번호")).toHaveValue(TEMPORARY);
  view.rerender(<Connected actor="ops-kim" />);
  expect(document.body.innerHTML).not.toContain(TEMPORARY);
});

it("추가한 뒤 목록을 읽지 못해도 임시 비밀번호를 보이고, 응답이 끊기면 목록을 다시 읽는다", async () => {
  answer.body = { ok: true, temporary: TEMPORARY };
  render(<AdminAccountsSection session={SESSION} />);
  fireEvent.click(await screen.findByRole("button", { name: "계정 추가" }));
  fireEvent.change(screen.getByLabelText(/아이디/), { target: { value: "ops-choi" } });
  const ready = list;
  list = {};
  confirm("계정 추가");
  expect(await screen.findByLabelText("임시 비밀번호")).toHaveValue(TEMPORARY);
  expect(await screen.findByText("계정 목록을 불러오지 못했습니다.")).toBeInTheDocument();
  expect(screen.getByLabelText("임시 비밀번호")).toHaveValue(TEMPORARY);
  fireEvent.click(screen.getByRole("button", { name: "전달했습니다" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  list = ready;
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  await waitFor(() => expect(screen.queryByText("계정 목록을 불러오지 못했습니다.")).toBeNull());

  await manage("ops-kim");
  fireEvent.click(screen.getByRole("button", { name: "사용 중지" }));
  list = { ...ready, accounts: accounts.slice(0, 1) };
  fetcher.mockImplementationOnce(async () => { throw new TypeError("끊김"); });
  confirm("사용 중지");
  await waitFor(() => expect(screen.queryByRole("button", { name: "ops-kim 관리", hidden: true })).toBeNull());
  expect(screen.getByRole("dialog")).toBeInTheDocument();
});

it("창을 닫으면 처음 누른 버튼으로 초점이 돌아간다", async () => {
  render(<AdminAccountsSection session={SESSION} />);
  const open = async (name: string) => {
    const button = await screen.findByRole("button", { name });
    button.focus();
    fireEvent.click(button);
    return button;
  };
  const escape = async (button: HTMLElement) => {
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    await waitFor(() => expect(button).toHaveFocus());
  };
  await escape(await open("계정 추가"));
  await escape(await open("ops-kim 관리"));
  const button = await open("ops-kim 관리");
  fireEvent.click(screen.getByRole("button", { name: "사용 중지" }));
  await waitFor(() => expect(screen.getByRole("dialog")).toContainElement(document.activeElement as HTMLElement));
  await escape(button);
});

it("화면과 서버의 권한 목록이 다르면 추가와 권한 저장을 막는다", async () => {
  list = { ...list, roles: ["admin", "operator", "cpo"] };
  render(<AdminAccountsSection session={SESSION} />);
  expect(await screen.findByText(/권한 목록이 달라/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "계정 추가" })).toBeDisabled();
  await manage("ops-kim");
  fireEvent.click(screen.getByRole("checkbox", { name: "관리자" }));
  expect(screen.getByRole("button", { name: "권한 저장" })).toBeDisabled();
});

it("admin이 아니면 아무것도 부르지 않는다", () => {
  render(<AdminAccountsSection session={{ sessionKey: "one", account: { username: "kim", isAdmin: false } }} />);
  expect(fetcher).not.toHaveBeenCalled();
});

it("바꿀 수 없는 저장소에서는 이유를 보이고 버튼을 숨긴다", async () => {
  list = { ...list, state: "unconfigured", accounts: accounts.slice(0, 1), events: [] };
  render(<AdminAccountsSection session={SESSION} />);
  expect(await screen.findByText(/계정을 추가할 수 없습니다/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /관리|계정 추가/ })).toBeNull();
});

it("임시 비밀번호로 로그인하면 새 비밀번호를 정한 뒤 앱으로 간다", async () => {
  const replace = vi.fn();
  vi.stubGlobal("location", { ...window.location, replace });
  render(<AdminFirstPasswordPage homePath="/admin" />);
  for (const [label, value] of [["임시 비밀번호", TEMPORARY], ["새 비밀번호", "a-new-password"], ["새 비밀번호 확인", "a-new-password"]] as const) {
    fireEvent.change(await screen.findByLabelText(label), { target: { value } });
  }
  fireEvent.click(screen.getByRole("button", { name: "비밀번호 변경" }));
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/admin"));
  fireEvent.click(screen.getByRole("button", { name: "로그아웃" }));
  await waitFor(() => expect(fetcher).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({ method: "POST" })));
});

it("첫 비밀번호 화면은 넘긴 때만 로그인과 같은 메뉴 자리와 단추 색을 쓴다", async () => {
  const { container, rerender } = render(<AdminFirstPasswordPage />);
  expect(await screen.findByRole("button", { name: "비밀번호 변경" })).toBeVisible();
  expect(container.querySelector('[data-kt-surface="rail"]')).toBeNull();
  rerender(<AdminFirstPasswordPage brand="서비스" railService="forest" surfaceClassName="example-surface" />);
  expect(container.querySelector("main")).toHaveClass("example-surface");
  expect(container.querySelector("main")).toHaveClass("bg-kt-surface-page");
  const toned = Array.from(container.querySelectorAll('[data-kt-surface="rail"]'));
  expect(toned).toEqual([screen.getByText("서비스").parentElement, screen.getByRole("button", { name: "비밀번호 변경" })]);
  for (const element of toned) expect(element).toHaveAttribute("data-kt-service", "forest");
  expect(toned[1]).toHaveClass("bg-(--kt-rail-bg)");
  expect(toned[1]!.className).not.toMatch(/(^| )(hover:|active:)?bg-(kt-brand|primary)/);
});

it("이 구역이 여는 창마다 앱이 준 class를 더한다", async () => {
  answer.body = { ok: true, temporary: TEMPORARY };
  render(<AdminAccountsSection session={SESSION} dialogClassName="app-dialog sm:max-w-lg" />);
  const opened = () => {
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveClass("app-dialog", "sm:max-w-lg");
    expect(dialog).not.toHaveClass("sm:max-w-md");
  };
  await manage("ops-kim");
  opened();
  fireEvent.click(screen.getByRole("button", { name: "사용 중지" }));
  opened();
  fireEvent.click(screen.getByRole("button", { name: "취소" }));
  fireEvent.click(screen.getByRole("button", { name: "계정 추가" }));
  opened();
  fireEvent.change(screen.getByLabelText(/아이디/), { target: { value: "ops-choi" } });
  confirm("계정 추가");
  await screen.findByLabelText("임시 비밀번호");
  opened();
});
