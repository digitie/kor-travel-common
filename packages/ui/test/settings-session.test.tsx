// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, renderHook } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { parseAdminRoles } from "../src/admin-identity.js";
import { useAdminRoles } from "../src/admin-roles-notice.js";
import { useAdminSettingsSession } from "../src/settings.js";

function setup(roles: string[] = ["admin"]) {
  let expire = () => {};
  const refetch = vi.fn();
  const subscribe = (callback: () => void) => { expire = callback; return () => {}; };
  const initialProps = { actor: "admin" as string | null, loading: false, failed: false, roles: parseAdminRoles(roles), refetch, subscribe };
  const view = renderHook((props: typeof initialProps) => useAdminSettingsSession(props), { initialProps });
  return { ...view, initialProps, refetch, expire: () => act(() => expire()) };
}

it("계정 조회 상태와 역할을 설정 화면의 상태로 바꾼다", () => {
  const view = setup();
  expect(view.result.current).toMatchObject({ state: "ready", isAdmin: true });
  view.rerender({ ...view.initialProps, loading: true });
  expect(view.result.current).toMatchObject({ state: "loading", sessionKey: null, isAdmin: false });
  view.rerender({ ...view.initialProps, failed: true });
  expect(view.result.current.state).toBe("error");
  view.rerender({ ...view.initialProps, actor: " " });
  expect(view.result.current.state).toBe("denied");
  expect(setup(["viewer"]).result.current).toMatchObject({ state: "ready", isAdmin: false });
});

it("창에 돌아오면 다시 조회하고 이전 화면의 동작을 막는다", () => {
  const view = setup();
  const before = view.result.current;
  expect(before.isCurrent()).toBe(true);
  act(() => { window.dispatchEvent(new Event("focus")); });
  expect(view.refetch).toHaveBeenCalledOnce();
  expect(before.isCurrent()).toBe(false);
  expect(view.result.current.sessionKey).not.toBe(before.sessionKey);
});

it("로그아웃하면 다시 조회해도 열리지 않는다", () => {
  const view = setup();
  view.expire();
  expect(view.result.current).toMatchObject({ state: "denied", sessionKey: null, isAdmin: false });
  view.rerender({ ...view.initialProps, actor: "other" });
  expect(view.result.current.sessionKey).toBeNull();
});

it("useAdminRoles의 결과를 그대로 받고, 역할을 기다리는 동안은 불러오는 중으로 본다", () => {
  const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
  const base = setup().initialProps;
  type Me = { actor: string | null; body?: unknown; pending: boolean; loading?: boolean; failed?: boolean };
  const start: Me = { actor: "admin", pending: true };
  const view = renderHook(({ actor, body, pending, loading = false, failed = false }: Me) =>
    useAdminSettingsSession({ ...base, actor, loading, failed, roles: useAdminRoles(body, { pending }) }), { initialProps: start });
  const waiting = { state: "loading", sessionKey: null, isAdmin: false };
  expect(view.result.current).toMatchObject({ ...waiting, account: null });
  expect(view.result.current.isCurrent()).toBe(false);
  view.rerender({ actor: "admin", body: { roles: ["admin"] }, pending: false });
  expect(view.result.current).toMatchObject({ state: "ready", isAdmin: true, account: { username: "admin", isAdmin: true } });
  // 같은 계정을 다시 확인하는 동안은 화면을 남기고, 다른 계정이면 역할을 기다리는 동안에도 지운다.
  view.rerender(start);
  expect(view.result.current).toMatchObject({ ...waiting, account: { username: "admin" } });
  view.rerender({ actor: "ops-kim", pending: true });
  expect(view.result.current).toMatchObject({ ...waiting, account: null });
  // 실패와 로그아웃은 pending보다 먼저다. 끝나지 않는 불러오기로 남지 않는다.
  view.rerender({ actor: null, pending: true, failed: true });
  expect(view.result.current.state).toBe("error");
  view.rerender({ actor: null, pending: true });
  expect(view.result.current.state).toBe("denied");
  expect(warn).not.toHaveBeenCalled();
  warn.mockRestore();
});
