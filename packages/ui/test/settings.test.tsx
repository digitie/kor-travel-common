// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  AuthEventTable, PublicApiKeyPanel, SecretSettingsForm, SecretStatusBadge, SettingsSection,
  secretStatusSchema, secretStatusState,
  type PublicApiKeyRow,
} from "../src/settings.js";

function deferred<T = void>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((ok, fail) => { resolve = ok; reject = fail; });
  return { promise, resolve, reject };
}

describe("SettingsSection", () => {
  it("저장 막대 없이 제목과 본문만 그린다", () => {
    const { container } = render(<SettingsSection title="AI 엔진" description="모델 선택">본문</SettingsSection>);
    expect(screen.getByRole("heading", { name: "AI 엔진", level: 2 })).toBeVisible();
    expect(container.querySelector('[data-slot="settings-section"]')).not.toBeNull();
    expect(container.querySelector('[data-slot="settings-save-bar"]')).toBeNull();
  });

  it("저장 버튼과 성공·오류 안내를 status·alert로 알린다", async () => {
    const onSave = vi.fn();
    const { rerender } = render(<SettingsSection title="엔진" save={{ onSave, notice: { tone: "success", message: "저장했습니다." } }}>본문</SettingsSection>);
    await userEvent.click(screen.getByRole("button", { name: "저장" }));
    expect(onSave).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("저장했습니다.");
    rerender(<SettingsSection title="엔진" save={{ onSave, label: "적용", pending: true, notice: { tone: "error", message: "실패" } }}>본문</SettingsSection>);
    expect(screen.getByRole("alert")).toHaveTextContent("실패");
    const button = screen.getByRole("button", { name: "적용" });
    expect(button).toHaveAttribute("aria-busy", "true");
    await userEvent.click(button);
    expect(onSave).toHaveBeenCalledTimes(1);
  });
});

describe("SecretStatusBadge", () => {
  it("설정 여부와 끝자리 힌트만 표시한다", () => {
    const { rerender } = render(<SecretStatusBadge status={{ configured: true, hint: "6789" }} />);
    expect(screen.getByText("설정됨").closest('[data-slot="secret-status-badge"]')).toHaveAttribute("data-state", "configured");
    expect(screen.getByText("····6789")).toBeVisible();
    rerender(<SecretStatusBadge status={{ configured: true, hint: "sk-live-raw-secret-6789" }} />);
    expect(screen.getByText("····6789")).toBeVisible();
    expect(screen.queryByText(/raw-secret/)).toBeNull();
    rerender(<SecretStatusBadge status={{ configured: false, hint: "leak" }} />);
    expect(screen.getByText("미설정")).toBeVisible();
    expect(screen.queryByText(/leak/)).toBeNull();
  });
});

describe("SecretStatus 읽기 실패", () => {
  it("error가 없는 이전 응답과 새 응답을 모두 검사한다", () => {
    expect(secretStatusSchema.parse({ configured: true, hint: "6789" })).toEqual({ configured: true, hint: "6789" });
    expect(secretStatusSchema.parse({ configured: false, hint: null })).toEqual({ configured: false, hint: null });
    expect(secretStatusSchema.parse({ configured: true, hint: null, error: "SECRET_DECRYPT_FAILED" }).error).toBe("SECRET_DECRYPT_FAILED");
    expect(secretStatusSchema.parse({ configured: true, error: null }).error).toBeNull();
    expect(secretStatusSchema.safeParse({ configured: true, error: "OTHER" }).success).toBe(false);
  });

  it("배지는 읽을 수 없음을 오류 상태로 보인다", () => {
    const { rerender } = render(<SecretStatusBadge status={{ configured: true, hint: "6789", error: "SECRET_KEY_MISSING" }} />);
    expect(screen.getByText("읽을 수 없음").closest('[data-slot="secret-status-badge"]')).toHaveAttribute("data-state", "error");
    expect(screen.getByText("····6789")).toBeVisible();
    // 알 수 없는 오류 문자열도 정상으로 보지 않는다.
    const unknown = { configured: true, error: "LATER_CODE" } as unknown as Parameters<typeof secretStatusState>[0];
    expect(secretStatusState(unknown)).toBe("error");
    rerender(<SecretStatusBadge status={unknown} />);
    expect(screen.getByText("읽을 수 없음")).toBeVisible();
  });

  it("읽을 수 없는 값은 입력을 막고 이유를 안내하며 저장에 넣지 않는다", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn(async () => {});
    render(<SecretSettingsForm title="Provider 키" onSave={onSave} fields={[
      { key: "openai", label: "OpenAI", status: { configured: true, hint: "abcd", error: "SECRET_DECRYPT_FAILED" } },
      { key: "kakao", label: "Kakao", status: { configured: true, error: "SECRET_KEY_MISSING" } },
      { key: "naver", label: "Naver", status: { configured: false } },
    ]} />);
    const openai = screen.getByLabelText("OpenAI");
    expect(openai).toBeDisabled();
    expect(openai).toHaveAttribute("readonly");
    expect(openai).toHaveAccessibleDescription(/현재 암호화 key로 복호화할 수 없습니다/);
    expect(screen.getByLabelText("Kakao")).toHaveAccessibleDescription(/암호화 key가 설정되지 않아/);
    expect(openai.closest('[data-slot="secret-field"]')).toHaveAttribute("data-state", "error");
    await user.type(screen.getByLabelText("Naver"), "nv{Enter}");
    expect(onSave).toHaveBeenCalledWith({ naver: "nv" });
  });

  it("읽기 전용 목록에도 이유를 보인다", () => {
    render(<SecretSettingsForm title="Provider 키" onSave={vi.fn()} canEdit={false} fields={[
      { key: "openai", label: "OpenAI", status: { configured: true, error: "SECRET_DECRYPT_FAILED" } },
    ]} />);
    expect(screen.getByText("OpenAI").closest('[data-slot="secret-field"]')).toHaveAttribute("data-state", "error");
    expect(screen.getByText(/현재 암호화 key로 복호화할 수 없습니다/)).toBeVisible();
  });
});

describe("SecretSettingsForm", () => {
  const fields = [
    { key: "openai", label: "OpenAI", status: { configured: true, hint: "abcd" }, description: "검색 엔진 키" },
    { key: "kakao", label: "Kakao", status: { configured: false } },
  ];

  it("비어 있지 않은 입력만 저장하고 성공 뒤 입력을 비운다", async () => {
    const user = userEvent.setup();
    const pending = deferred();
    const onSave = vi.fn(() => pending.promise);
    render(<SecretSettingsForm title="Provider 키" fields={fields} onSave={onSave} />);
    const save = screen.getByRole("button", { name: "저장" });
    expect(save).toBeDisabled();
    const openai = screen.getByLabelText("OpenAI");
    expect(openai).toHaveAttribute("type", "password");
    expect(openai).toHaveAttribute("autocomplete", "new-password");
    expect(openai).toHaveValue("");
    expect(openai).toHaveAccessibleDescription(/설정됨/);
    await user.type(screen.getByLabelText("Kakao"), "   ");
    expect(save).toBeDisabled();
    await user.type(openai, " sk-new ");
    await user.click(save);
    await user.click(save);
    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave).toHaveBeenCalledWith({ openai: "sk-new" });
    expect(openai).toBeDisabled();
    pending.resolve();
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("저장했습니다."));
    expect(openai).toHaveValue("");
    expect(screen.getByLabelText("Kakao")).toHaveValue("");
  });

  it("실패하면 입력을 유지하고 원문 오류를 노출하지 않는다", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn(() => Promise.reject(new Error("secret sk-new rejected")));
    render(<SecretSettingsForm title="Provider 키" fields={fields} onSave={onSave} />);
    await user.type(screen.getByLabelText("Kakao"), "kk");
    await user.click(screen.getByRole("button", { name: "저장" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("저장하지 못했습니다.");
    expect(screen.queryByText(/rejected/)).toBeNull();
    expect(screen.getByLabelText("Kakao")).toHaveValue("kk");
  });

  it("편집 권한이 없으면 입력 없이 상태만 보여 준다", () => {
    render(<SecretSettingsForm title="Provider 키" fields={fields} onSave={vi.fn()} canEdit={false}
      readOnlyNotice="환경 변수로 관리합니다." />);
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(document.querySelector('input[type="password"]')).toBeNull();
    expect(screen.queryByRole("button", { name: "저장" })).toBeNull();
    expect(screen.getByText("환경 변수로 관리합니다.")).toBeVisible();
    expect(screen.getByText("OpenAI").closest('[data-slot="secret-field"]')).toHaveAttribute("data-state", "configured");
  });

  it("Enter로 제출한다", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn(async () => {});
    render(<SecretSettingsForm title="Provider 키" fields={fields} onSave={onSave} />);
    await user.type(screen.getByLabelText("Kakao"), "kk{Enter}");
    expect(onSave).toHaveBeenCalledWith({ kakao: "kk" });
  });
});

describe("AuthEventTable", () => {
  it("불러오는 중·오류·빈 상태를 구분한다", async () => {
    const retry = vi.fn();
    const { container, rerender } = render(<AuthEventTable loading />);
    expect(screen.getByRole("status")).toHaveTextContent("불러오는 중");
    rerender(<AuthEventTable error onRetry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("로그인 기록을 불러오지 못했습니다.");
    await userEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    expect(retry).toHaveBeenCalled();
    rerender(<AuthEventTable rows={[]} error="" />);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(container.querySelector('[data-slot="auth-event-table"]')).toHaveAttribute("data-state", "empty");
    expect(screen.getByText("로그인 기록이 없습니다.")).toBeVisible();
  });

  it("좁은 구역용 항목명은 같은 표의 행에 두고 접근 가능한 열 이름을 중복하지 않는다", () => {
    const username = "사용자LongName".repeat(20);
    const client = "Browser".repeat(30);
    const { container } = render(<AuthEventTable rows={[
      { id: "1", at: "2026-12-17T00:00:00Z", type: "login", outcome: "success", username, client },
    ]} />);
    const table = screen.getByRole("table");
    expect(container.querySelector('[data-slot="auth-event-table"]')).toHaveClass("@container/audit");
    expect(table).toHaveClass("@max-[36rem]/audit:block");
    const headers = within(table).getAllByRole("columnheader");
    expect(headers).toHaveLength(6);
    expect(headers.every(header => header.getAttribute("scope") === "col")).toBe(true);
    expect(table.querySelectorAll('[data-slot="auth-event-row"]')).toHaveLength(1);
    const cells = within(table).getAllByRole("cell");
    expect(cells).toHaveLength(6);
    for (const [i, cell] of cells.entries()) {
      const label = cell.querySelector(':scope > [aria-hidden="true"]');
      expect(label).toHaveClass("hidden", "@max-[36rem]/audit:block");
      expect(label?.textContent).toBe(headers[i]?.textContent);
    }
    expect(cells[3]).toHaveAccessibleName(username);
    expect(cells[5]).toHaveAccessibleName(client);
  });

  it("행을 KST 시각과 한국어 라벨로 표시한다", () => {
    render(<AuthEventTable rows={[
      { id: "1", at: "2026-12-17T00:00:00Z", type: "login", outcome: "failure", username: "ops", reason: "잘못된 비밀번호", client: "client-a · curl" },
      { id: "2", at: "잘못된 값", type: "logout", outcome: "success" },
    ]} />);
    const table = screen.getByRole("table", { name: "로그인 기록" });
    const rows = within(table).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("2026-12-17 09:00:00");
    expect(rows[1]).toHaveTextContent("로그인");
    expect(rows[1]).toHaveTextContent("실패");
    expect(rows[2]).toHaveTextContent("로그아웃");
    expect(rows[2]).toHaveTextContent("성공");
    expect(rows[2]).toHaveTextContent("—");
  });
});

describe("PublicApiKeyPanel", () => {
  const keys: PublicApiKeyRow[] = [
    { id: "k1", label: "운영", keyHint: "a1b2c3", state: "active", createdAt: "2026-12-01T00:00:00+09:00", scope: "read" },
    { id: "k2", label: null, keyHint: "zzzzzz", state: "revoked", createdAt: "2026-11-01T00:00:00+09:00", revokedAt: "2026-11-02T00:00:00+09:00" },
  ];

  it("좁은 키 목록은 같은 표의 열 이름과 작업을 각 행에 한 번씩 표시한다", () => {
    const { rerender } = render(<PublicApiKeyPanel keys={keys} onCreate={vi.fn()} onRevoke={vi.fn()} />);
    const table = screen.getByRole("table", { name: "공개 API 키 목록" });
    expect(table.closest(".\\@container\\/audit")).not.toBeNull();
    expect(table).toHaveClass("@max-[36rem]/audit:block");
    const header = within(table).getAllByRole("columnheader").map(item => item.textContent);
    expect(header).toEqual(["라벨", "힌트", "권한 범위", "상태", "생성", "폐기", "작업"]);
    for (const row of within(table).getAllByRole("row").slice(1)) {
      const cells = within(row).getAllByRole("cell");
      expect(cells.map(cell => cell.querySelector("span[aria-hidden=true]")?.textContent)).toEqual(header);
    }
    expect(within(table).getAllByRole("button", { name: /키 폐기$/ })).toHaveLength(1);
    rerender(<PublicApiKeyPanel keys={[keys[1]!]} canEdit={false} onCreate={vi.fn()} onRevoke={vi.fn()} />);
    expect(within(table).queryByRole("columnheader", { name: "권한 범위" })).toBeNull();
    expect(within(table).queryByRole("button")).toBeNull();
  });

  it("기본 생성 문구는 랜덤 생성이고 발급 키를 한 번만 보여 준다", async () => {
    const user = userEvent.setup();
    const pending = deferred<{ key: string }>();
    const onCreate = vi.fn(() => pending.promise);
    render(<PublicApiKeyPanel keys={keys} onCreate={onCreate} onRevoke={vi.fn()} />);
    const label = screen.getByLabelText("라벨");
    expect(label).toHaveAttribute("maxLength", "80");
    expect(label).toHaveAttribute("placeholder", "예: 운영 연동");
    await user.type(label, "  연동  ");
    await user.click(screen.getByRole("button", { name: "랜덤 생성" }));
    await user.click(screen.getByRole("button", { name: "랜덤 생성" }));
    expect(onCreate).toHaveBeenCalledTimes(1);
    expect(onCreate).toHaveBeenCalledWith({ label: "연동" });
    pending.resolve({ key: "NEWKEY1234567890" });
    expect(await screen.findByText("NEWKEY1234567890")).toBeVisible();
    expect(screen.getByText("NEWKEY1234567890").closest('[role="status"]')).toBeNull();
    expect(label).toHaveValue("");
    expect(screen.getByRole("button", { name: "키 복사" })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "닫기" }));
    expect(screen.queryByText("NEWKEY1234567890")).toBeNull();
    expect(screen.getByText("이름 없음")).toBeVisible();
    expect(screen.getByText("…a1b2c3")).toBeVisible();
  });

  it("권한 범위를 선택지 안에서만 보내고 생성 문구를 바꿀 수 있다", async () => {
    const user = userEvent.setup();
    const onCreate = vi.fn(async () => ({ key: "K" }));
    render(<PublicApiKeyPanel keys={[]} onCreate={onCreate} onRevoke={vi.fn()} createLabel="키 발급" labelPlaceholder="예: production-service"
      scopeOptions={[{ value: "read", label: "조회" }, { value: "admin", label: "관리" }]} defaultScope="missing" />);
    expect(screen.getByText("발급한 공개 API 키가 없습니다.")).toBeVisible();
    expect(screen.getByPlaceholderText("예: production-service")).toBeVisible();
    await user.selectOptions(screen.getByLabelText("권한 범위"), "admin");
    await user.click(screen.getByRole("button", { name: "키 발급" }));
    expect(onCreate).toHaveBeenCalledWith({ label: "", scope: "admin" });
  });

  it("폐기는 확인창을 거치고 실패를 안내한다", async () => {
    const user = userEvent.setup();
    const onRevoke = vi.fn(() => Promise.reject(new Error("raw server text")));
    render(<PublicApiKeyPanel keys={keys} onCreate={vi.fn()} onRevoke={onRevoke} />);
    expect(screen.getAllByRole("button", { name: /키 폐기$/ })).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "운영 키 폐기" }));
    const dialog = await screen.findByRole("alertdialog", { name: "'운영' 키를 폐기할까요?" });
    await user.click(within(dialog).getByRole("button", { name: "취소" }));
    expect(onRevoke).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "운영 키 폐기" }));
    await user.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "폐기" }));
    expect(onRevoke).toHaveBeenCalledWith("k1");
    expect(await screen.findByRole("alert")).toHaveTextContent("폐기하지 못했습니다");
    expect(screen.queryByText(/raw server text/)).toBeNull();
  });

  it("폐기에 성공하면 결과 안내로 포커스를 옮긴다", async () => {
    const user = userEvent.setup();
    const onRevoke = vi.fn(async () => {});
    render(<PublicApiKeyPanel keys={keys} onCreate={vi.fn()} onRevoke={onRevoke} />);
    await user.click(screen.getByRole("button", { name: "운영 키 폐기" }));
    await user.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "폐기" }));
    await waitFor(() => expect(screen.getByText("공개 API 키를 폐기했습니다.")).toHaveFocus());
    expect(screen.getByText("공개 API 키를 폐기했습니다.")).toHaveAttribute("role", "status");
  });

  it("발급 응답에 키가 없으면 오류로 처리하고 권한이 없으면 버튼을 막는다", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<PublicApiKeyPanel keys={keys} onCreate={vi.fn(async () => ({ key: "" }))} onRevoke={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "랜덤 생성" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("만들지 못했습니다");
    rerender(<PublicApiKeyPanel keys={keys} onCreate={vi.fn()} onRevoke={vi.fn()} canEdit={false} />);
    expect(screen.getByRole("button", { name: "랜덤 생성" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: /키 폐기$/ })).toBeNull();
  });
});
