// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, renderHook } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { parseAdminRoles } from "../src/admin-identity.js";
import { useAdminSettingsSession } from "../src/settings.js";

function setup(roles: string[] = ["admin"]) {
  let expire = () => {};
  const refetch = vi.fn();
  const subscribe = (callback: () => void) => { expire = callback; return () => {}; };
  const initialProps = { actor: "admin" as string | null, loading: false, failed: false, roles: parseAdminRoles({ roles }), refetch, subscribe };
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
