// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { afterEach, describe, expect, it, vi } from "vitest";
import { createAdminLogoutController } from "../src/admin-logout";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("관리자 로그아웃 대기", () => {
  it("같은 탭의 두 인스턴스는 시작과 실패 후 해제를 서로 공유하지 않는다", () => {
    const first = createAdminLogoutController();
    const second = createAdminLogoutController();
    expect(first.begin()).toBe(true);
    expect(second.isPending()).toBe(false);
    expect(second.begin()).toBe(true);
    first.cancel();
    expect(first.isPending()).toBe(false);
    expect(second.begin()).toBe(false);
    expect(first.begin()).toBe(true);
  });

  it("시스템 시간 변경과 중복 클릭은 단조 시각 기준 15초의 만료 경계를 바꾸지 않는다", () => {
    const now = vi.spyOn(performance, "now").mockReturnValue(0);
    const logout = createAdminLogoutController();
    expect(logout.begin()).toBe(true);
    vi.spyOn(Date, "now").mockReturnValue(0);
    now.mockReturnValue(14_999.5);
    expect(logout.begin()).toBe(false);
    now.mockReturnValue(15_000);
    expect(logout.begin()).toBe(true);
    expect(logout.isPending()).toBe(true);
  });

  it.each([99, NaN, Infinity, -Infinity])("단조 시각이 100에서 %s로 바뀌면 이전 대기를 폐기한다", (value) => {
    const now = vi.spyOn(performance, "now").mockReturnValue(100);
    const logout = createAdminLogoutController();
    expect(logout.begin()).toBe(true);
    now.mockReturnValue(value);
    expect(logout.isPending()).toBe(false);
    now.mockReturnValue(101);
    expect(logout.isPending()).toBe(false);
    expect(logout.begin()).toBe(true);
  });

  it("시계 조회 실패는 로그아웃을 막지 않고 시계 복구 후 대기를 되살리지 않는다", () => {
    const logout = createAdminLogoutController();
    const now = vi.spyOn(performance, "now").mockReturnValue(100);
    expect(logout.begin()).toBe(true);
    now.mockImplementation(() => { throw new Error("시계 조회 실패"); });
    expect(logout.isPending()).toBe(false);
    expect(logout.begin()).toBe(true);
    now.mockReturnValue(101);
    expect(logout.isPending()).toBe(false);
    expect(logout.begin()).toBe(true);
    expect(logout.begin()).toBe(false);
  });

  it("서버에서 로그아웃을 시작하거나 대기하지 않는다", () => {
    vi.stubGlobal("window", undefined);
    const logout = createAdminLogoutController();
    expect(logout.begin()).toBe(false);
    expect(logout.isPending()).toBe(false);
  });
});
