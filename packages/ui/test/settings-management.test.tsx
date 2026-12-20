// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ApiCheckList, PasswordRotationForm, SettingsWorkspace, mcpExpiresAt, mcpTokenStatus } from "../src/settings.js";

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
  expect(rotate).toHaveBeenCalledWith({ current_password: "first", new_password: "second-example", expected_version: 1 });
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
  const row = { token_id: "1", token: "secret-issued-example", name: "일정", masked_token: "…1234", extra: "private",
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
