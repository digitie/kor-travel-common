// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@bd558ad35dc35cad87ed1a0698711fdcc19e3a98 kor-travel-geo-ui/lib/error-recovery.ts
// Modified: 2026-12-14 — 앱별 저장소 키와 재시도 간격, 페이지 이탈·복귀 처리를 통합했다.
"use client";

import { useEffect } from "react";
import { sanitizeLocalPath } from "./navigation.js";

type RuntimeError = Error & { digest?: string };
type ReloadStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;
type UnloadTarget = Pick<EventTarget, "addEventListener" | "removeEventListener">;

const patterns = [
  "chunkloaderror",
  "loading chunk",
  "loading css chunk",
  "failed to fetch dynamically imported module",
  "importing a module script failed",
  "error loading dynamically imported module",
  "_rsc",
  "server component",
  "rsc payload",
  "networkerror when attempting to fetch resource",
  "load failed",
];

export function errorRecoveryMessage(error: RuntimeError): string {
  return [error.name, error.message, error.digest, error.stack].filter(Boolean).join("\n");
}

function matchesRuntimeError(details: string): boolean {
  const message = details.toLowerCase();
  return patterns.some(pattern => message.includes(pattern));
}

export function isLikelyRecoverableNextRuntimeError(error: RuntimeError): boolean {
  return matchesRuntimeError(errorRecoveryMessage(error));
}

export const PAGE_UNLOAD_RESET_MS = 10_000;
let unloading = false;
let tracking: { target: UnloadTarget; dispose: () => void } | undefined;

export function isPageUnloading(): boolean {
  return unloading;
}

/** 문서 이동 중 취소된 fetch가 새로고침으로 사용자 이동을 가로채지 않도록 한다. */
export function installPageUnloadTracking(
  target: UnloadTarget | null = typeof window === "undefined" ? null : window,
): () => void {
  if (!target || tracking?.target === target) return () => {};
  tracking?.dispose();
  let timer: ReturnType<typeof setTimeout> | undefined;
  function hide() {
    clearTimeout(timer);
    unloading = true;
  }
  function show() {
    clearTimeout(timer);
    unloading = false;
  }
  function leave() {
    hide();
    // 다운로드 등으로 이탈이 취소되면 복구를 다시 허용한다. 실제 pagehide는 이 타이머를 취소한다.
    timer = setTimeout(show, PAGE_UNLOAD_RESET_MS);
  }
  function dispose() {
    if (tracking?.dispose !== dispose) return;
    target?.removeEventListener("beforeunload", leave);
    target?.removeEventListener("pagehide", hide);
    target?.removeEventListener("pageshow", show);
    show();
    tracking = undefined;
  }
  target.addEventListener("beforeunload", leave);
  target.addEventListener("pagehide", hide);
  target.addEventListener("pageshow", show);
  tracking = { target, dispose };
  return dispose;
}

export function shouldAutoReloadForError(error: RuntimeError): boolean {
  return !isPageUnloading() && isLikelyRecoverableNextRuntimeError(error);
}

function session(): ReloadStorage | null {
  try {
    return typeof window === "undefined" ? null : window.sessionStorage;
  } catch {
    return null;
  }
}

export type ErrorRecoveryOptions = {
  storagePrefix: string;
  /** 생략하면 수동 재시도 전까지 같은 탭·경로에서 한 번만 자동 복구한다. */
  guardWindowMs?: number;
  /** 이전 문서가 없을 때 열 앱 내부 경로. */
  fallbackPath?: string;
};

/** 오류가 발생하기 전부터 이동을 추적하도록 앱의 복구 모듈에서 한 번 생성한다. */
export function createErrorRecovery({ storagePrefix, guardWindowMs, fallbackPath }: ErrorRecoveryOptions) {
  installPageUnloadTracking();
  const errorReloadStorageKey = (pathname: string) => `${storagePrefix}:${pathname}`;

  function claimErrorReloadAttempt(pathname: string, storage: ReloadStorage | null = session()): boolean {
    if (!storage) return false;
    const key = errorReloadStorageKey(pathname);
    try {
      const previous = storage.getItem(key);
      if (guardWindowMs === undefined) {
        if (previous === "1") return false;
        storage.setItem(key, "1");
      } else {
        if (!Number.isFinite(guardWindowMs) || guardWindowMs <= 0) return false;
        const now = Date.now();
        const last = Number(previous);
        if (previous !== null && Number.isFinite(last) && now - last < guardWindowMs) return false;
        storage.setItem(key, String(now));
      }
      return true;
    } catch {
      // 시도 기록을 확인하거나 남길 수 없으면 무한 새로고침을 피한다.
      return false;
    }
  }

  function clearErrorReloadAttempt(pathname: string, storage: ReloadStorage | null = session()): void {
    try {
      storage?.removeItem(errorReloadStorageKey(pathname));
    } catch {
      // 저장소가 차단된 탭에서도 수동 재시도는 허용한다.
    }
  }

  function goBack() {
    if (typeof window === "undefined") return;
    if (window.history.length > 1) window.history.back();
    else window.location.assign(sanitizeLocalPath(fallbackPath));
  }

  return { errorReloadStorageKey, claimErrorReloadAttempt, clearErrorReloadAttempt, goBack };
}

function tryAutoReload(policy: ReturnType<typeof createErrorRecovery>) {
  if (typeof window === "undefined" || isPageUnloading()) return;
  if (policy.claimErrorReloadAttempt(window.location.pathname)) window.location.reload();
}

export function useErrorRecovery(
  error: RuntimeError,
  reset: (() => void) | undefined,
  policy: ReturnType<typeof createErrorRecovery>,
) {
  const details = errorRecoveryMessage(error);
  const recoverable = matchesRuntimeError(details);
  useEffect(() => {
    if (recoverable) tryAutoReload(policy);
  }, [error, recoverable, policy]);

  function retry() {
    if (typeof window !== "undefined") policy.clearErrorReloadAttempt(window.location.pathname);
    if (reset) reset();
    else if (typeof window !== "undefined") window.location.reload();
  }

  return { recoverable, details, retry, goBack: policy.goBack };
}
