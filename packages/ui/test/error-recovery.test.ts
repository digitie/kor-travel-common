// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { StrictMode } from "react";
import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  PAGE_UNLOAD_RESET_MS,
  createErrorRecovery,
  errorRecoveryMessage,
  installPageUnloadTracking,
  isLikelyRecoverableNextRuntimeError,
  isPageUnloading,
  shouldAutoReloadForError,
  useErrorRecovery,
} from "../src/error-recovery";

const interrupted = new TypeError("NetworkError when attempting to fetch resource.");
const options = { storagePrefix: "demo.reload" };

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  window.dispatchEvent(new Event("pageshow"));
  window.sessionStorage.clear();
});

describe("오류 복구 정책", () => {
  it("이름·메시지·digest·스택에서 런타임 오류를 구분한다", () => {
    const error = { name: "Error", message: "중단", digest: "abc", stack: "Server Component" };
    expect(errorRecoveryMessage(error)).toBe("Error\n중단\nabc\nServer Component");
    expect(isLikelyRecoverableNextRuntimeError(error)).toBe(true);
    expect(isLikelyRecoverableNextRuntimeError(new Error("일반 오류"))).toBe(false);
    expect(isLikelyRecoverableNextRuntimeError(new Error("Loading CSS chunk 3 failed"))).toBe(true);
  });

  it("경로별로 한 번만 자동 복구하고 다시 시도할 때 현재 경로만 해제한다", () => {
    const policy = createErrorRecovery(options);
    expect(policy.claimErrorReloadAttempt("/one")).toBe(true);
    expect(sessionStorage.getItem("demo.reload:/one")).toBe("1");
    expect(policy.claimErrorReloadAttempt("/two")).toBe(true);
    policy.clearErrorReloadAttempt("/one");
    expect(policy.claimErrorReloadAttempt("/one")).toBe(true);
    expect(policy.claimErrorReloadAttempt("/two")).toBe(false);
  });

  it("시간 제한을 지정한 앱에서만 제한 시각부터 다시 시도한다", () => {
    vi.useFakeTimers();
    const policy = createErrorRecovery({ ...options, guardWindowMs: 10_000 });
    expect(policy.claimErrorReloadAttempt("/")).toBe(true);
    vi.advanceTimersByTime(9_999);
    expect(policy.claimErrorReloadAttempt("/")).toBe(false);
    vi.advanceTimersByTime(1);
    expect(policy.claimErrorReloadAttempt("/")).toBe(true);
  });

  it.each(["getItem", "setItem", "removeItem"] as const)("저장소 %s 예외를 오류 경계로 전파하지 않는다", method => {
    const policy = createErrorRecovery(options);
    const storage = { getItem: vi.fn(() => null), setItem: vi.fn(), removeItem: vi.fn() };
    storage[method].mockImplementation(() => { throw new Error("저장소 차단"); });
    if (method !== "removeItem") expect(policy.claimErrorReloadAttempt("/", storage)).toBe(false);
    expect(() => policy.clearErrorReloadAttempt("/", storage)).not.toThrow();
  });

  it("취소된 이동은 시간 만료, 실제 이탈은 pageshow에서만 해제한다", () => {
    vi.useFakeTimers();
    const target = new EventTarget();
    const uninstall = installPageUnloadTracking(target);
    try {
      target.dispatchEvent(new Event("beforeunload"));
      expect(shouldAutoReloadForError(interrupted)).toBe(false);
      vi.advanceTimersByTime(PAGE_UNLOAD_RESET_MS);
      expect(shouldAutoReloadForError(interrupted)).toBe(true);
      target.dispatchEvent(new Event("beforeunload"));
      target.dispatchEvent(new Event("pagehide"));
      vi.advanceTimersByTime(PAGE_UNLOAD_RESET_MS);
      expect(isPageUnloading()).toBe(true);
      target.dispatchEvent(new Event("pageshow"));
      expect(isPageUnloading()).toBe(false);
    } finally {
      uninstall();
    }
  });
});

function browser() {
  const location = { pathname: "/test", reload: vi.fn(), assign: vi.fn() };
  const history = { length: 1, back: vi.fn() };
  const target = Object.assign(new EventTarget(), { location, history, sessionStorage: window.sessionStorage });
  vi.stubGlobal("window", target);
  return target;
}

it("이탈 중에는 시도권을 소모하지 않고, 복귀 후 StrictMode에서도 한 번만 복구한다", () => {
  const target = browser();
  const policy = createErrorRecovery({ ...options, fallbackPath: "/debug/geocode" });
  target.dispatchEvent(new Event("beforeunload"));
  const first = renderHook(() => useErrorRecovery(interrupted, undefined, policy));
  expect(target.location.reload).not.toHaveBeenCalled();
  expect(target.sessionStorage.length).toBe(0);
  first.unmount();
  target.dispatchEvent(new Event("pageshow"));
  const { result } = renderHook(() => useErrorRecovery(interrupted, undefined, policy), { wrapper: StrictMode });
  expect(target.location.reload).toHaveBeenCalledTimes(1);
  act(() => result.current.retry());
  expect(target.location.reload).toHaveBeenCalledTimes(2);
  expect(target.sessionStorage.length).toBe(0);
  result.current.goBack();
  expect(target.location.assign).toHaveBeenCalledWith("/debug/geocode");
  target.history.length = 2;
  result.current.goBack();
  expect(target.history.back).toHaveBeenCalledTimes(1);
});

it("sessionStorage 자체가 차단되면 자동 복구는 건너뛰고 수동 reset은 실행한다", () => {
  const target = browser();
  Object.defineProperty(target, "sessionStorage", { get() { throw new Error("차단"); } });
  const reset = vi.fn();
  const policy = createErrorRecovery(options);
  const { result } = renderHook(() => useErrorRecovery(interrupted, reset, policy));
  expect(target.location.reload).not.toHaveBeenCalled();
  act(() => result.current.retry());
  expect(reset).toHaveBeenCalledTimes(1);
});

it("일반 화면 오류에는 시도 기록을 남기지 않고 reset을 제공한다", () => {
  const target = browser();
  const reset = vi.fn();
  const policy = createErrorRecovery(options);
  const error = new Error("화면 오류");
  const { result } = renderHook(() => useErrorRecovery(error, reset, policy));
  expect(result.current.recoverable).toBe(false);
  expect(target.sessionStorage.length).toBe(0);
  expect(target.location.reload).not.toHaveBeenCalled();
  act(() => result.current.retry());
  expect(reset).toHaveBeenCalledTimes(1);
});

it("잘못된 재시도 간격이 무한 새로고침을 허용하지 않는다", () => {
  const policy = createErrorRecovery({ ...options, guardWindowMs: 0 });
  expect(policy.claimErrorReloadAttempt("/")).toBe(false);
});
