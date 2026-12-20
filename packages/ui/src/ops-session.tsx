// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { restoreSheetHistory } from "./ops-sheet-history.js";

export type OpsSessionBoundaryProps = {
  /** 앱이 알고 있는 계정·역할의 변경 기준. 권한이 없으면 null. */
  scopeKey: string | null;
  /** 서버에서 권한을 새로 확인하고 계정·역할별 비교값을 반환한다. 거부는 null, 인증 정보는 전달하지 않는다. */
  verify: (signal: AbortSignal) => Promise<string | null>;
  /** 현재 탭과 다른 탭의 로그아웃·권한 무효화 알림을 연결하고 해제 함수를 반환한다. */
  subscribe?: (invalidate: () => void) => () => void;
  /** 민감한 설정은 포커스 복귀 시 재인증이 끝날 때까지 기존 폼과 조회 결과를 폐기한다. */
  clearOnFocus?: boolean;
  children: React.ReactNode;
};

type Snapshot = "pending" | "denied" | number;
const initial = (): Snapshot => "pending";

function createSessionStore(verify: OpsSessionBoundaryProps["verify"], subscribe: OpsSessionBoundaryProps["subscribe"], clearOnFocus: boolean) {
  let snapshot = initial();
  let generation = 0;

  function listen(notify: () => void) {
    let revision: string | undefined;
    let pending: AbortController | undefined;
    let away = false;
    let disposed = false;

    function clear(next: "pending" | "denied") {
      pending?.abort();
      pending = undefined;
      revision = undefined;
      // 브라우저 이벤트 안에서 즉시 무효화한다. 같은 계정이 바로 복귀해도 이전 자식은 재사용하지 않는다.
      snapshot = next;
      notify();
    }

    async function refresh() {
      if (disposed || away || document.visibilityState !== "visible") return;
      pending?.abort();
      const request = new AbortController();
      pending = request;
      let result: string | null;
      try {
        result = await verify(request.signal);
      } catch {
        result = null;
      }
      if (request.signal.aborted) return;
      pending = undefined;
      if (document.visibilityState !== "visible") return clear("pending");
      if (typeof result !== "string" || !result.trim()) return clear("denied");
      if (revision === result) return;
      revision = result;
      snapshot = ++generation;
      notify();
    }

    function focus() {
      if (clearOnFocus) clear("pending");
      void refresh();
    }

    function hide() {
      away = true;
      clear("pending");
    }
    function show(event: PageTransitionEvent) {
      if (!away && !event.persisted) return;
      away = false;
      clear("pending");
      void refresh();
    }
    function visibility() {
      if (document.visibilityState !== "visible") clear("pending");
      else void refresh();
    }

    let unsubscribe;
    try {
      unsubscribe = subscribe?.(() => {
        if (!disposed) clear("denied");
      });
    } catch {
      clear("denied");
      return () => { disposed = true; };
    }
    window.addEventListener("pagehide", hide);
    window.addEventListener("pageshow", show);
    window.addEventListener("focus", focus);
    document.addEventListener("visibilitychange", visibility);
    if (snapshot !== "denied") void refresh();

    return () => {
      disposed = true;
      pending?.abort();
      snapshot = initial();
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("pageshow", show);
      window.removeEventListener("focus", focus);
      document.removeEventListener("visibilitychange", visibility);
      unsubscribe?.();
    };
  }

  return { listen, read: () => snapshot };
}

function SessionContent({ verify, subscribe, clearOnFocus = false, children }: OpsSessionBoundaryProps) {
  // 구독 등록 자체가 실패한 경우도 새 저장소에서 검증과 무효화 구독을 함께 시작한다.
  const [attempt, retry] = React.useReducer(n => n + 1, 0);
  const store = React.useMemo(() => createSessionStore(verify, subscribe, clearOnFocus), [verify, subscribe, clearOnFocus, attempt]);
  const state = React.useSyncExternalStore(store.listen, store.read, initial);
  React.useEffect(() => {
    if (state === "denied") restoreSheetHistory();
  }, [state]);
  if (state === "pending") return <p role="status">세션과 권한을 확인하고 있습니다.</p>;
  if (state === "denied") return <div className="flex flex-wrap items-center gap-2">
    <p role="alert">세션 또는 권한을 확인할 수 없습니다.</p>
    <Button type="button" variant="outline" onClick={retry}>세션 다시 확인</Button>
  </div>;
  return <React.Fragment key={state}>{children}</React.Fragment>;
}

/** 계정이나 역할이 바뀐 렌더에서 이전 자식을 재사용하지 않는다. */
export function OpsSessionBoundary(props: OpsSessionBoundaryProps) {
  if (!props.scopeKey?.trim()) return null;
  return <SessionContent key={props.scopeKey} {...props} />;
}

/** 인증 값은 보내지 않는다. 권한 거절은 현재 탭만, 명시적 로그아웃은 다른 탭에도 알린다. */
export function createOpsSessionEvents(name: string) {
  if (!name.trim()) throw new Error("세션 알림 이름이 필요합니다.");
  const invalidate = () => {
    if (typeof window !== "undefined") window.dispatchEvent(new Event(name));
  };
  function logout() {
    invalidate();
    if (typeof window === "undefined") return;
    try {
      const now = String(Date.now());
      if (window.localStorage.getItem(name) === now) window.localStorage.removeItem(name);
      window.localStorage.setItem(name, now);
    } catch {
      // 저장소를 차단한 탭은 채널로만 통지한다.
      try {
        const channel = new BroadcastChannel(name);
        try { channel.postMessage(null); } finally { channel.close(); }
      } catch { /* 알림 실패가 로그아웃을 막지 않는다. */ }
    }
  }
  function subscribe(listener: () => void) {
    if (typeof window === "undefined") return () => undefined;
    const onStorage = (event: StorageEvent) => { if (event.key === name) listener(); };
    let channel: BroadcastChannel | undefined;
    try {
      channel = new BroadcastChannel(name);
      channel.onmessage = listener;
    } catch { /* 저장소 이벤트로 대체한다. */ }
    window.addEventListener(name, listener);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(name, listener);
      window.removeEventListener("storage", onStorage);
      channel?.close();
    };
  }
  return { invalidate, logout, subscribe };
}

/** 역할 순서는 무시한다. 표시 중인 권한과 서버가 방금 확인한 권한이 일치해야 한다. */
export function useOpsRoleSession(roles: readonly string[] | null, allowed: boolean, path = "/api/auth/session") {
  // 응답을 그대로 넘겨도 문자열 하나를 글자로 펼치거나 형식이 틀린 값으로 세션을 열지 않는다(AC-17).
  const valid = Array.isArray(roles) && roles.length > 0 && roles.every(role => typeof role === "string");
  const scopeKey = allowed && valid ? JSON.stringify([...roles].sort()) : null;
  const verify = React.useCallback(async (signal: AbortSignal) => {
    if (!scopeKey || !/^\/(?!\/)/.test(path) || path.includes("\\")) return null;
    const response = await fetch(path, {
      cache: "no-store", credentials: "same-origin", redirect: "error",
      signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    });
    if (!response.ok) return null;
    const body = await response.json() as { roles?: unknown; revision?: unknown };
    if (!Array.isArray(body.roles) || !body.roles.every(role => typeof role === "string") ||
      JSON.stringify([...body.roles].sort()) !== scopeKey) return null;
    return typeof body.revision === "string" && body.revision.trim() ? body.revision : null;
  }, [scopeKey, path]);
  return { scopeKey, verify };
}
