// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AdminLoginPage, LoginForm } from "../src/login-form.js";

it("관리자 화면은 단일 폼을 렌더링하고 앱 색상과 입력 계약을 보존한다", () => {
  render(<AdminLoginPage brand="서비스" surfaceClassName="theme" />);
  expect(screen.getByRole("main", { name: "관리자 로그인" })).toHaveClass("theme");
  expect(screen.getByRole("form", { name: "로그인" })).toBeVisible();
  expect(screen.getByText("서비스 · 내부 전용 콘솔")).toBeVisible();
  expect(screen.queryByRole("combobox")).toBeNull();
});

it.each(["map", "pinvi-admin", "geo", "weather", "transport", "forest", "concierge", "manager"] as const)(
  "%s 로그인은 메뉴 자리와 단추에만 메뉴와 같은 색을 쓰고 이름을 한 번 보인다", async service => {
    const authenticate = vi.fn(async () => ({ ok: false, reason: "invalid" } as const));
    const { container } = render(<AdminLoginPage brand="서비스" footer={null} railService={service}
      defaultUsername="admin" authenticate={authenticate} />);
    const toned = Array.from(container.querySelectorAll('[data-kt-surface="rail"]'));
    expect(toned.map(element => element.getAttribute("data-slot"))).toEqual(["admin-login-rail", "login-submit"]);
    for (const element of toned) expect(element).toHaveAttribute("data-kt-service", service);
    expect(toned[0]).toHaveClass("bg-kt-surface-card", "lg:w-64");
    expect(toned[0]).toHaveTextContent("서비스");
    expect(screen.getAllByText("서비스")).toHaveLength(1);
    expect(toned[1]).not.toHaveClass("bg-kt-brand");
    // 입력과 오류는 메뉴 색 밖에 둔다.
    expect(screen.getByLabelText("비밀번호").closest('[data-kt-surface="rail"]')).toBeNull();
    send();
    await waitFor(() => expect(screen.getByLabelText("비밀번호")).toHaveFocus());
    expect(screen.getByRole("alert").closest('[data-kt-surface="rail"]')).toBeNull();
    expect(authenticate).toHaveBeenCalledOnce();
  });

it("서비스를 지정하지 않으면 메뉴 색을 쓰지 않고 이름을 폼 안에 둔다", () => {
  const { container } = render(<AdminLoginPage brand="서비스" />);
  expect(container.querySelector('[data-kt-surface="rail"]')).toBeNull();
  expect(screen.getByRole("form").querySelector('[data-slot="login-brand"]')).toHaveTextContent("서비스");
  expect(screen.getByRole("button", { name: "로그인" })).toHaveClass("bg-kt-brand");
});

it("외부 검증의 첫 잘못된 필드에만 오류와 포커스를 전달한다", async () => {
  const props = { brand: "서비스", onSubmit: vi.fn(), landmark: "section" as const };
  const { rerender } = render(<LoginForm {...props} />);
  expect(screen.queryByRole("main")).toBeNull();
  const username = screen.getByLabelText("아이디");
  const secretInput = screen.getByLabelText("비밀번호");
  rerender(<LoginForm {...props} invalidField="password" error="입력을 확인하세요." />);
  await waitFor(() => expect(secretInput).toHaveFocus());
  expect(secretInput).toHaveAttribute("aria-invalid", "true");
  expect(username).not.toHaveAttribute("aria-invalid");
  expect(username).not.toHaveAttribute("aria-describedby");
  expect(secretInput).toHaveAccessibleDescription("입력을 확인하세요.");
  rerender(<LoginForm {...props} />);
  expect(secretInput).not.toHaveAttribute("aria-invalid");
});

it("공백 입력을 거절하고 편집하면 오류 표시를 지운다", async () => {
  const submit = vi.fn();
  render(<AdminLoginPage brand="서비스" defaultUsername="  " authenticate={submit} />);
  const field = screen.getByLabelText("아이디");
  fireEvent.submit(screen.getByRole("form"));
  await waitFor(() => expect(field).toHaveAttribute("aria-invalid", "true"));
  expect(submit).not.toHaveBeenCalled();
  fireEvent.change(field, { target: { value: "user" } });
  expect(field).not.toHaveAttribute("aria-invalid");
});

afterEach(() => vi.unstubAllGlobals());

const sampleValue = " sample ";
function send() {
  fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: sampleValue } });
  fireEvent.submit(screen.getByRole("form"));
}

it("앞선 확인을 기다리다 돌아온 응답은 여러 번 틀린 것과 다르게 알린다", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ error: "BUSY" }, { status: 429 })));
  render(<AdminLoginPage brand="서비스" defaultUsername="admin" onAuthenticated={vi.fn()} />);
  send();
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("다른 로그인을 확인하고 있습니다"));
});

it.each([
  [401, "비밀번호"], [403, "허용되지"], [429, "시도가 너무"], [503, "서비스"], [500, "로그인하지 못했습니다"],
] as const)("HTTP %s를 구분하고 서버 원문과 비밀번호는 남기지 않는다", async (status, label) => {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ detail: "private" }, { status })));
  const move = vi.fn();
  render(<AdminLoginPage brand="서비스" defaultUsername="admin" onAuthenticated={move} />);
  send();
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(label));
  expect(document.body.textContent).not.toContain("private");
  expect(screen.getByLabelText("비밀번호")).toHaveValue("");
  expect(move).not.toHaveBeenCalled();
});

it.each([
  ["//outside.invalid", "/"], ["/login?next=/login", "/"], ["/jobs?q=1", "/jobs?q=1"],
] as const)("BFF 요청과 검증된 복귀 경로 %s", async (next, expected) => {
  const request = vi.fn(async () => Response.json({ next }));
  vi.stubGlobal("fetch", request);
  const move = vi.fn();
  render(<AdminLoginPage brand="서비스" defaultUsername=" admin " nextPath="//outside.invalid"
    onAuthenticated={move} />);
  send();
  await waitFor(() => expect(move).toHaveBeenCalledExactlyOnceWith(expected));
  expect(request).toHaveBeenCalledWith("/api/auth/login", expect.objectContaining({
    method: "POST", redirect: "error",
    body: JSON.stringify({ username: "admin", ["password"]: sampleValue, next: "/" }),
  }));
});

it.each([{}, null, { ok: false, next: "/" }, { next: 123 }])("잘못된 성공 응답을 거부한다", async data => {
  const move = vi.fn();
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(data)));
  render(<AdminLoginPage brand="서비스" defaultUsername="admin" onAuthenticated={move} />);
  send();
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("로그인하지 못했습니다"));
  expect(move).not.toHaveBeenCalled();
});

it("어댑터 검증 오류는 지정한 입력란에만 표시한다", async () => {
  render(<AdminLoginPage brand="서비스" defaultUsername="admin" landmark="section"
    authenticate={async () => ({ ok: false, field: "username", message: "이메일을 확인하세요." })} />);
  expect(screen.getByRole("region")).toBeVisible();
  send();
  await waitFor(() => expect(screen.getByLabelText("아이디")).toHaveFocus());
  expect(screen.getByLabelText("아이디")).toHaveAttribute("aria-invalid", "true");
  expect(screen.getByLabelText("비밀번호")).not.toHaveAttribute("aria-invalid");
  expect(screen.getByLabelText("비밀번호")).not.toHaveAttribute("aria-describedby");
});

it("신호 결합 API 없이도 요청을 보내고 시간 초과 시 비밀번호를 지운다", async () => {
  vi.stubGlobal("AbortSignal", {});
  const request = vi.fn((_url: string, init: RequestInit) => new Promise<Response>((_, reject) => {
    init.signal?.addEventListener("abort", () => reject(new Error("timeout")));
  }));
  vi.stubGlobal("fetch", request);
  render(<AdminLoginPage brand="서비스" defaultUsername="admin" timeoutMs={10} />);
  send();
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("로그인하지 못했습니다"));
  expect(request).toHaveBeenCalledTimes(1);
  expect(request.mock.calls[0]?.[1].signal?.aborted).toBe(true);
  expect(screen.getByLabelText("비밀번호")).toHaveValue("");
});

it("언마운트 뒤 늦게 도착한 어댑터 인증 결과는 이동시키지 않는다", async () => {
  const move = vi.fn();
  let finish!: () => void;
  const auth = vi.fn(async () => {
    await new Promise<void>(resolve => { finish = resolve; });
    return { ok: true } as const;
  });
  const { unmount } = render(<AdminLoginPage brand="서비스" authenticate={auth}
    defaultUsername="admin" onAuthenticated={move} />);
  send();
  await waitFor(() => expect(auth).toHaveBeenCalledOnce());
  unmount();
  finish();
  await auth.mock.results[0]?.value;
  expect(move).not.toHaveBeenCalled();
});
