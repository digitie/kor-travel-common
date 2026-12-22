// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AdminPasswordSettings, ApiCheckList, PasswordRotationForm, SettingsWorkspace, mcpExpiresAt, mcpTokenStatus } from "../src/settings.js";

it("계정이 바뀌면 진행 중인 점검을 취소하고 이전 응답을 버린다", async () => {
  let resolve!: (value: unknown) => void;
  const run = vi.fn((_id: string, _signal: AbortSignal) => new Promise(done => { resolve = done; }));
  const props = { checks: [{ id: "db", label: "저장소" }], run };
  const view = render(<ApiCheckList {...props} sessionKey="one" />);
  fireEvent.click(screen.getByRole("button"));
  view.rerender(<ApiCheckList {...props} sessionKey="two" />);
  expect(run.mock.calls[0]?.[1].aborted).toBe(true);
  await act(async () => resolve({ id: "db", status: "ok", elapsed_ms: 15 }));
  expect(screen.getByRole("status")).toHaveTextContent("점검 전");
});

it("다른 대상 응답과 오류 원문은 표시하지 않는다", async () => {
  const run = vi.fn().mockResolvedValueOnce({ id: "other", status: "ok", elapsed_ms: 2, extra: "private" })
    .mockRejectedValueOnce(new Error("private")).mockResolvedValueOnce({ id: "db", status: "ok", elapsed_ms: 2.3 });
  render(<ApiCheckList sessionKey={1} checks={[{ id: "db", label: "저장소" }]} run={run} />);
  for (const label of ["점검 실패", "점검 실패", "정상 · 2 ms"]) {
    fireEvent.click(screen.getByRole("button"));
    expect(await screen.findByText(label)).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("private");
  }
});

it("비밀번호 확인 후 버전을 함께 전송하고 실패 응답과 입력값을 남기지 않는다", async () => {
  const rotate = vi.fn().mockRejectedValueOnce(new Error("sensitive")).mockResolvedValueOnce({ version: 2 });
  render(<PasswordRotationForm sessionKey="one" version={1} rotate={rotate} />);
  const fill = (repeat: string) => {
    for (const [name, value] of [["현재 비밀번호", "first"], ["새 비밀번호", "second-example"], ["새 비밀번호 확인", repeat]] as const) {
      fireEvent.change(screen.getByLabelText(name), { target: { value } });
    }
    fireEvent.click(screen.getByRole("button"));
  };
  fill("bad");
  expect(rotate).not.toHaveBeenCalled();
  fill("second-example");
  expect(await screen.findByText(/변경을 확인/)).toBeInTheDocument();
  expect(screen.getByLabelText("현재 비밀번호")).toHaveValue("");
  expect(document.body.textContent).not.toContain("sensitive");
  fill("second-example");
  expect(await screen.findByRole("status")).toHaveTextContent("변경했습니다");
  expect(Object.values(rotate.mock.calls.at(-1)![0])).toEqual(["first", "second-example", 1]);
});

it("설정 구역은 공용 순서와 고유 확장을 유지한다", () => {
  render(<SettingsWorkspace sections={{ audit: "기록", storage: "파일" }}>확장</SettingsWorkspace>);
  expect(screen.getAllByRole("region").map(n => n.textContent)).toEqual(["파일", "기록"]);
  expect(screen.getByText("확장")).toBeTruthy();
});

it("만료 경계·폐기 우선과 잘못된 날짜를 구분한다", () => {
  expect(mcpExpiresAt("never")).toBeNull();
  expect(mcpExpiresAt("7", 0)).toBe("1970-01-08T00:00:00.000Z");
  expect(mcpTokenStatus({ revoked_at: null, expires_at: mcpExpiresAt("7", 0) }, 604800000)).toBe("expired");
  expect(mcpTokenStatus({ revoked_at: null, expires_at: "bad" })).toBe("expired");
  expect(mcpTokenStatus({ revoked_at: "revoked", expires_at: null })).toBe("revoked");
});

it("MCP 목록과 실시간 안내에 발급 원문과 추가 속성을 복사하지 않는다", async () => {
  const { mcpListEntry, IssuedMcpToken } = await import("../src/settings.js");
  const issued = crypto.randomUUID();
  const mask = "…1234";
  const row = { token_id: "1", token: issued, name: "일정", masked_token: mask, extra: "private",
    expires_at: null, last_used_at: null, revoked_at: null, created_at: "2026-10-01", scopes: ["read"] };
  expect(mcpListEntry(row)).not.toHaveProperty("token");
  expect(mcpListEntry(row)).not.toHaveProperty("extra");
  const close = vi.fn();
  render(<IssuedMcpToken value={row.token} onDismiss={close} />);
  expect(screen.getByRole("status")).not.toHaveTextContent(row.token);
  expect(screen.getByLabelText("발급된 MCP 토큰")).toHaveValue(row.token);
  fireEvent.click(screen.getByRole("button", { name: "닫기" }));
  expect(close).toHaveBeenCalledOnce();
});

it("다른 탭에서 변경하면 입력을 비우고 최신 버전으로 다시 제출한다", async () => {
  const request = vi.fn()
    .mockResolvedValueOnce(Response.json({ version: 1 }))
    .mockResolvedValueOnce(new Response(null, { status: 409 }))
    .mockResolvedValueOnce(Response.json({ version: 2 }))
    .mockResolvedValueOnce(Response.json({ version: 3 }));
  vi.stubGlobal("fetch", request);
  try {
    render(<AdminPasswordSettings sessionKey="two-tabs" />);
    for (let i = 0; i < 2; i++) {
      const current = await screen.findByLabelText("현재 비밀번호");
      expect(current).toHaveValue("");
      fireEvent.change(current, { target: { value: "first" } });
      for (const name of ["새 비밀번호", "새 비밀번호 확인"]) {
        fireEvent.change(screen.getByLabelText(name), { target: { value: "second-example" } });
      }
      await act(async () => { fireEvent.click(screen.getByRole("button")); });
    }
    expect(await screen.findByRole("status")).toHaveTextContent("변경했습니다");
    expect(JSON.parse(request.mock.calls[3]![1].body).expected_version).toBe(2);
  } finally {
    vi.unstubAllGlobals();
  }
});

it("구역 이동 버튼은 48rem 미만에서 최소 44px를 확보하고 줄바꿈을 허용한다", () => {
  render(<SettingsWorkspace sections={{ general: "일반", providers: "연동", credentials: "키", audit: "기록" }} />);
  expect(screen.getByRole("navigation", { name: "설정 구역 이동" })).toHaveClass("flex-wrap");
  const buttons = screen.getAllByRole("button");
  expect(buttons).toHaveLength(4);
  for (const button of buttons) {
    expect(button).toHaveClass("h-auto", "min-h-10", "max-md:min-h-[44px]", "max-w-full", "whitespace-normal", "break-keep");
  }
});

it("허용한 설정만 표준 순서로 이동하고 제출이나 URL 변경을 일으키지 않는다", () => {
  const submit = vi.fn();
  const before = window.location.href;
  const { rerender } = render(<form onSubmit={submit}>
    <SettingsWorkspace sections={{ checks: "점검", credentials: false, audit: "로그인", storage: "이미지" }} />
  </form>);
  expect(screen.getByRole("navigation", { name: "설정 구역 이동" })).toBeInTheDocument();
  const buttons = screen.getAllByRole("button");
  expect(buttons.map(node => node.textContent)).toEqual(["파일 관리", "로그인·관리자 감사", "연결 검사"]);
  const target = screen.getByRole("region", { name: "연결 검사" });
  expect(buttons[2]).toHaveAttribute("aria-controls", target.id);
  fireEvent.click(buttons[2]!);
  expect(target).toHaveFocus();
  expect(submit).not.toHaveBeenCalled();
  expect(window.location.href).toBe(before);
  rerender(<SettingsWorkspace sections={{ audit: "기록", checks: null }} />);
  expect(screen.queryByRole("navigation")).toBeNull();
  expect(screen.queryByText("점검")).toBeNull();
});

it("설정 창이 두 개일 때 자기 창 안으로만 초점을 이동한다", () => {
  const sections = { credentials: "변경", checks: "점검" };
  render(<><SettingsWorkspace sections={sections} /><SettingsWorkspace sections={sections} /></>);
  const lists = screen.getAllByRole("region", { name: "연결 검사" });
  expect(lists[0]!.id).not.toBe(lists[1]!.id);
  fireEvent.click(screen.getAllByRole("button", { name: "연결 검사" })[1]!);
  expect(lists[1]).toHaveFocus();
});

it.each(["menu", "section"])("설정 %s 제거 때 남은 구역으로만 초점을 복구한다", mode => {
  const view = (show: boolean) => <SettingsWorkspace sections={{
    general: <input aria-label="제목" />, checks: show && "점검",
  }} />;
  const { rerender } = render(view(true));
  const jump = screen.getByRole("button", { name: "연결 검사" });
  jump.focus();
  if (mode === "section") fireEvent.click(jump);
  rerender(view(false));
  expect(screen.getByRole("region", { name: "일반 설정" })).toHaveFocus();
});

it("구역을 숨길 때 바깥 초점을 가로채지 않는다", () => {
  const view = (show: boolean) => <>
    <input aria-label="다른 화면" />
    <SettingsWorkspace sections={{ general: "일반", checks: show && "점검" }} />
  </>;
  const { rerender } = render(view(true));
  fireEvent.click(screen.getByRole("button", { name: "연결 검사" }));
  screen.getByRole("textbox").focus();
  rerender(view(false));
  expect(screen.getByRole("textbox")).toHaveFocus();
});

it("감사 재조회 버튼만 사라지면 같은 감사 구역에 머문다", () => {
  const view = (failed: boolean) => <SettingsWorkspace sections={{
    general: "일반", audit: failed ? <button type="button">다시 시도</button> : "조회 완료",
  }} />;
  const { rerender } = render(view(true));
  const audit = screen.getByRole("region", { name: "로그인·관리자 감사" });
  screen.getByRole("button", { name: "다시 시도" }).focus();
  rerender(view(false));
  expect(audit).toHaveFocus();
  expect(audit).toHaveTextContent("조회 완료");
});

it("꺼진 기능은 오류가 아닌 안내로, 읽기 전용과 고장은 다시 확인할 수 있게 보인다", async () => {
  const request = vi.fn();
  vi.stubGlobal("fetch", request);
  try {
    request.mockResolvedValueOnce(Response.json({ state: "unconfigured" }));
    const { rerender } = render(<AdminPasswordSettings sessionKey="off" />);
    expect(await screen.findByText("이 앱에서는 비밀번호 변경이 꺼져 있습니다. 전에 켰다면 저장소 설정을 확인해 주세요.")).toHaveAttribute("role", "status");
    expect(screen.queryByRole("button")).toBeNull();
    request.mockResolvedValueOnce(Response.json({ version: 3, state: "read_only" }));
    rerender(<AdminPasswordSettings sessionKey="read-only" />);
    expect(await screen.findByText(/읽기 전용/)).toBeInTheDocument();
    expect(screen.queryByLabelText("현재 비밀번호")).toBeNull();
    request.mockResolvedValueOnce(Response.json({ error: "UNAVAILABLE" }, { status: 503 }));
    fireEvent.click(screen.getByRole("button", { name: "다시 확인" }));
    expect(await screen.findByText(/비밀번호 변경을 사용할 수 없습니다/)).toBeInTheDocument();
    request.mockResolvedValueOnce(Response.json({ version: 3 }));
    fireEvent.click(screen.getByRole("button", { name: "다시 확인" }));
    expect(await screen.findByLabelText("현재 비밀번호")).toBeInTheDocument();
  } finally {
    vi.unstubAllGlobals();
  }
});

it("화면을 연 뒤 저장소가 읽기 전용이 되면 제출할 때 이유를 다시 읽는다", async () => {
  vi.stubGlobal("fetch", vi.fn()
    .mockResolvedValueOnce(Response.json({ version: 1 }))
    .mockResolvedValueOnce(Response.json({ error: "READ_ONLY" }, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ version: 1, state: "read_only" })));
  try {
    render(<AdminPasswordSettings sessionKey="changed" />);
    fireEvent.change(await screen.findByLabelText("현재 비밀번호"), { target: { value: "first" } });
    for (const name of ["새 비밀번호", "새 비밀번호 확인"]) {
      fireEvent.change(screen.getByLabelText(name), { target: { value: "second-example" } });
    }
    fireEvent.click(screen.getByRole("button"));
    expect(await screen.findByText(/읽기 전용/)).toBeInTheDocument();
  } finally {
    vi.unstubAllGlobals();
  }
});
