// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// identity 응답의 역할이 없거나 틀려도 셸이 깨지지 않고 최소 권한으로 남는다(AC-17).
import { render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  AdminIdentity,
  adminIdentityRoles,
  hasAdminRole,
  parseAdminIdentity,
  parseAdminRoles,
  readAdminIdentityResponse,
  reportAdminRolesIssue,
  resetAdminRolesWarningsForTest,
} from "../src/admin-identity.js";
import { AdminRolesNotice, useAdminRoles } from "../src/admin-roles-notice.js";
import { OpsNavigation, opsMenuGroups } from "../src/ops-navigation.js";
import { useOpsRoleSession } from "../src/ops-session.js";

let warn: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  resetAdminRolesWarningsForTest();
  warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
});
afterEach(() => warn.mockRestore());

const writable = (value: unknown) => hasAdminRole(parseAdminRoles(value), "admin");
const operable = (value: unknown) => hasAdminRole(parseAdminRoles(value), "operator");
const viewable = (value: unknown) => hasAdminRole(parseAdminRoles(value), "viewer");

describe("parseAdminRoles", () => {
  it.each([
    ["roles 없음", undefined, "missing"],
    ["roles=null", null, "missing"],
    ["문자열", "admin", "not-array"],
    ["객체", { admin: true }, "not-array"],
    ["숫자", 1, "not-array"],
    ["문자열 아닌 값 섞임", ["admin", 1], "invalid-entry"],
    ["객체 항목", [{ key: "admin" }], "invalid-entry"],
    ["모르는 역할만", ["superuser", "root"], "unknown-role"],
    ["대소문자 다름", ["Admin"], "unknown-role"],
    ["공백", [" admin"], "unknown-role"],
    ["프로토타입 이름", ["__proto__", "constructor", "toString"], "unknown-role"],
    ["너무 긴 목록", Array.from({ length: 65 }, () => "admin"), "too-many"],
  ])("%s → 빈 집합·malformed, 관리자로 보지 않는다", (_name, value, issue) => {
    const parsed = parseAdminRoles(value);
    expect(parsed).toMatchObject({ roles: [], status: "malformed", issues: [issue] });
    expect(writable(value)).toBe(false);
    expect(operable(value)).toBe(false);
    expect(viewable(value)).toBe(false);
  });

  it("일부만 아는 목록은 아는 역할만 주고 모르는 값은 버린다(partial)", () => {
    const parsed = parseAdminRoles(["operator", "superuser", "ADMIN"]);
    expect(parsed).toEqual({ roles: ["operator"], status: "partial", issues: ["unknown-role"], dropped: 2 });
    expect(hasAdminRole(parsed, "operator")).toBe(true);
    expect(hasAdminRole(parsed, "viewer")).toBe(true);
    expect(hasAdminRole(parsed, "admin")).toBe(false);
  });

  it("정상 목록·빈 목록은 ok이고 앱 역할은 appRoles에 있을 때만 받는다", () => {
    expect(parseAdminRoles(["admin", "viewer", "admin"])).toEqual({ roles: ["viewer", "admin"], status: "ok", issues: [], dropped: 0 });
    expect(parseAdminRoles([])).toEqual({ roles: [], status: "ok", issues: [], dropped: 0 });
    expect(parseAdminRoles(["cpo"]).status).toBe("malformed");
    const app = parseAdminRoles(["cpo", "viewer"], { appRoles: ["cpo"] });
    expect(app).toEqual({ roles: ["viewer", "cpo"], status: "ok", issues: [], dropped: 0 });
    expect(hasAdminRole(app, "cpo")).toBe(true);
    expect(hasAdminRole(app, "operator")).toBe(false);
  });

  it("appRoles 형식 오류는 개발자 오류로 던진다", () => {
    expect(() => parseAdminRoles([], { appRoles: ["admin"] })).toThrow(/기준 역할이 아닌/);
    expect(() => parseAdminRoles([], { appRoles: ["Bad-Role"] })).toThrow(/기준 역할이 아닌/);
  });

  it("parseAdminIdentity는 객체가 아닌 본문을 missing으로 본다", () => {
    expect(parseAdminIdentity(null).issues).toEqual(["missing"]);
    expect(parseAdminIdentity("admin").issues).toEqual(["missing"]);
    expect(parseAdminIdentity([{ roles: ["admin"] }]).issues).toEqual(["missing"]);
    expect(parseAdminIdentity({ actor: "x" }).issues).toEqual(["missing"]);
    expect(parseAdminIdentity({ roles: ["admin"] }).roles).toEqual(["admin"]);
  });
});

describe("hasAdminRole", () => {
  it("기준 위계와 implies를 Python has_role과 같이 본다", () => {
    expect(hasAdminRole(["admin"], "viewer")).toBe(true);
    expect(hasAdminRole(["viewer"], "operator")).toBe(false);
    expect(hasAdminRole(["source_file_manager"], "operator", { implies: { source_file_manager: "operator" } })).toBe(true);
    expect(hasAdminRole(["source_file_manager"], "admin", { implies: { source_file_manager: "operator" } })).toBe(false);
    // 기준 역할을 implies로 다시 대응시켜 올리지 못한다.
    expect(hasAdminRole(["viewer"], "admin", { implies: { viewer: "admin" } as never })).toBe(false);
  });

  it("배열이 아닌 값은 권한 없음이고 required 형식 오류는 던진다", () => {
    expect(hasAdminRole(undefined, "viewer")).toBe(false);
    expect(hasAdminRole("admin" as never, "admin")).toBe(false);
    expect(hasAdminRole({ admin: true } as never, "admin")).toBe(false);
    expect(() => hasAdminRole(["admin"], "Admin")).toThrow(/형식/);
  });
});

describe("adminIdentityRoles·AdminIdentity", () => {
  it("배열이 아니거나 문자열이 아닌 역할도 던지지 않는다", () => {
    expect(adminIdentityRoles(undefined)).toEqual([]);
    expect(adminIdentityRoles(null)).toEqual([]);
    expect(adminIdentityRoles("admin" as never)).toEqual([]);
    expect(adminIdentityRoles([1, null, "operator"] as never)).toEqual([{ key: "operator", label: "운영자" }]);
    // 프로토타입 키를 라벨로 읽지 않는다(예전에는 함수 라벨로 AdminIdentity가 깨졌다).
    expect(adminIdentityRoles(["constructor"])).toEqual([{ key: "constructor", label: "constructor" }]);
    expect(adminIdentityRoles(parseAdminRoles(["admin", "x"]))).toEqual([{ key: "admin", label: "관리자" }]);
  });

  it("roles가 배열이 아니어도 셸 rail이 그려지고 malformed면 권한 확인 불가로 표시한다", () => {
    const { rerender } = render(<AdminIdentity name="운영" roles={undefined as never} />);
    expect(screen.getByText("권한 없음")).toBeTruthy();
    rerender(<AdminIdentity name="운영" roles={[{ key: "admin", label: 3 }] as never} />);
    expect(screen.getByText("권한 없음")).toBeTruthy();
    rerender(<AdminIdentity name="운영" roles={[]} rolesStatus="malformed" />);
    expect(screen.getByText("권한 확인 불가")).toBeTruthy();
  });
});

describe("readAdminIdentityResponse", () => {
  const response = (status: number, body: string) => new Response(body, { status, headers: { "content-type": "application/json" } });

  it("401·403은 기존 처리로 보내고 형식 오류와 섞지 않는다", async () => {
    expect(await readAdminIdentityResponse(response(401, "{}"))).toEqual({ kind: "unauthenticated" });
    expect(await readAdminIdentityResponse(response(403, '{"roles":["admin"]}'))).toEqual({ kind: "forbidden" });
    expect(await readAdminIdentityResponse(response(500, "x"))).toEqual({ kind: "error", status: 500 });
  });

  it("2xx의 roles 없음·JSON 아님은 identity + malformed다", async () => {
    const missing = await readAdminIdentityResponse(response(200, '{"actor":"a"}'));
    expect(missing).toMatchObject({ kind: "identity", body: { actor: "a" }, roles: { status: "malformed", issues: ["missing"] } });
    const html = await readAdminIdentityResponse(response(200, "<html>"));
    expect(html).toMatchObject({ kind: "identity", roles: { status: "malformed", roles: [] } });
    const ok = await readAdminIdentityResponse(response(200, '{"roles":["operator"]}'));
    expect(ok).toMatchObject({ kind: "identity", roles: { status: "ok", roles: ["operator"] } });
  });
});

describe("관측", () => {
  it("console.warn은 조합마다 한 번, 응답 내용은 남기지 않고 훅 예외는 삼킨다", () => {
    const onIssue = vi.fn(() => { throw new Error("metric down"); });
    const parsed = parseAdminRoles(["secret-token-value"]);
    reportAdminRolesIssue(parsed, onIssue);
    reportAdminRolesIssue(parsed, onIssue);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(String(warn.mock.calls[0]?.[0])).not.toContain("secret-token-value");
    expect(onIssue).toHaveBeenCalledTimes(2);
    expect(onIssue).toHaveBeenCalledWith({ status: "malformed", issues: ["unknown-role"], dropped: 1 });
    reportAdminRolesIssue(parseAdminRoles(["admin"]), onIssue);
    expect(onIssue).toHaveBeenCalledTimes(2);
  });

  it("useAdminRoles는 로딩 중 pending이고 응답이 바뀔 때만 알린다", () => {
    const onIssue = vi.fn();
    const { result, rerender } = renderHook(({ body }: { body: unknown }) => useAdminRoles(body, { onIssue, appRoles: ["cpo"] }),
      { initialProps: { body: undefined as unknown } });
    expect(result.current.status).toBe("pending");
    expect(onIssue).not.toHaveBeenCalled();
    const bad = { actor: "a" };
    rerender({ body: bad });
    rerender({ body: bad });
    expect(result.current).toMatchObject({ status: "malformed", roles: [] });
    expect(onIssue).toHaveBeenCalledTimes(1);
    rerender({ body: { roles: ["cpo", "admin"] } });
    expect(result.current).toMatchObject({ status: "ok", roles: ["admin", "cpo"] });
    expect(onIssue).toHaveBeenCalledTimes(1);
  });
});

describe("AdminRolesNotice", () => {
  it("malformed일 때만 role=alert 안내와 키보드로 누르는 다시 시도를 보인다", async () => {
    const onRetry = vi.fn();
    const { rerender } = render(<AdminRolesNotice status="ok" onRetry={onRetry} />);
    expect(screen.queryByRole("alert")).toBeNull();
    rerender(<AdminRolesNotice status="pending" onRetry={onRetry} />);
    expect(screen.queryByRole("alert")).toBeNull();
    rerender(<AdminRolesNotice status="malformed" onRetry={onRetry} />);
    expect(screen.getByRole("alert").textContent).toContain("권한 정보를 받지 못했습니다. 다시 로그인하거나 관리자에게 문의하세요");
    const user = userEvent.setup();
    await user.tab();
    const button = screen.getByRole("button", { name: "다시 시도" });
    expect(document.activeElement).toBe(button);
    await user.keyboard("{Enter}");
    expect(onRetry).toHaveBeenCalledTimes(1);
    rerender(<AdminRolesNotice status="malformed" onRetry={onRetry} retrying />);
    // 다시 받는 동안 잠그되 초점은 버튼에 남는다.
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "다시 시도" }));
    await user.keyboard("{Enter}");
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe("ops 제공 기능 목록", () => {
  it("capabilities가 배열이 아니어도 메뉴·내비가 깨지지 않고 아무 화면도 열지 않는다", () => {
    const routes = { overview: "/ops", calls: "/ops/calls" };
    expect(opsMenuGroups({ capabilities: undefined as never, routes })).toEqual([]);
    expect(opsMenuGroups({ capabilities: "overview" as never, routes })).toEqual([]);
    expect(opsMenuGroups({ capabilities: [1, "calls"] as never, routes }).flatMap(group => group.items.map(item => item.id)))
      .toEqual(["ops-calls"]);
    const { container } = render(<OpsNavigation capabilities={null as never} active="overview" hrefFor={view => `/${view}`} />);
    expect(container.innerHTML).toBe("");
  });

  it("useOpsRoleSession은 배열이 아닌 역할로 세션을 열지 않는다", () => {
    expect(renderHook(() => useOpsRoleSession("admin" as never, true)).result.current.scopeKey).toBeNull();
    expect(renderHook(() => useOpsRoleSession([1] as never, true)).result.current.scopeKey).toBeNull();
    expect(renderHook(() => useOpsRoleSession(["viewer"], true)).result.current.scopeKey).toBe('["viewer"]');
  });
});
