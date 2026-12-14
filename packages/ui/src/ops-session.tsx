// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import * as React from "react";
import { restoreSheetHistory } from "./ops-sheet-history.js";

export type OpsSessionBoundaryProps = {
  /** 앱이 알고 있는 계정·역할의 변경 기준. 권한이 없으면 null. */
  scopeKey: string | null;
  /** 서버에서 권한을 새로 확인하고 계정·역할별 비교값을 반환한다. 거부는 null, 인증 정보는 전달하지 않는다. */
  verify: (signal: AbortSignal) => Promise<string | null>;
  /** 현재 탭과 다른 탭의 로그아웃·권한 무효화 알림을 연결하고 해제 함수를 반환한다. */
  subscribe?: (invalidate: () => void) => () => void;
  children: React.ReactNode;
};

type Snapshot = "pending" | "denied" | number;
const initial = (): Snapshot => "pending";

function createSessionStore(verify: OpsSessionBoundaryProps["verify"], subscribe: OpsSessionBoundaryProps["subscribe"]) {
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
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", visibility);
    if (snapshot !== "denied") void refresh();

    return () => {
      disposed = true;
      pending?.abort();
      snapshot = initial();
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("pageshow", show);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", visibility);
      unsubscribe?.();
    };
  }

  return { listen, read: () => snapshot };
}

function SessionContent({ verify, subscribe, children }: OpsSessionBoundaryProps) {
  const store = React.useMemo(() => createSessionStore(verify, subscribe), [verify, subscribe]);
  const state = React.useSyncExternalStore(store.listen, store.read, initial);
  React.useEffect(() => {
    if (state === "denied") restoreSheetHistory();
  }, [state]);
  if (state === "pending") return <p role="status">세션과 권한을 확인하고 있습니다.</p>;
  if (state === "denied") return <p role="alert">세션 또는 권한을 확인할 수 없습니다. 페이지를 새로고침해 주세요.</p>;
  return <React.Fragment key={state}>{children}</React.Fragment>;
}

/** 계정이나 역할이 바뀐 렌더에서 이전 자식을 재사용하지 않는다. */
export function OpsSessionBoundary(props: OpsSessionBoundaryProps) {
  if (!props.scopeKey?.trim()) return null;
  return <SessionContent key={props.scopeKey} {...props} />;
}
