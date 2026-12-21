// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useEffectEvent, useLayoutEffect, useMemo, useRef, useState, type SyntheticEvent } from "react";
import { useOpsQuery } from "./ops-query.js";

export type SettingsState = "loading" | "error" | "denied" | "ready";

export function validSettingsSession(value: unknown): value is string | number {
  return typeof value === "string" ? value.trim().length > 0 : Number.isFinite(value);
}

export interface SettingsQueryOptions<T> {
  /** 계정·권한·로그인 세대를 구분하는 비밀이 아닌 값. 무효화된 경우 null. */
  sessionKey: string | number | null;
  queryKey: string | readonly (string | number | boolean | null)[];
  enabled?: boolean;
  read: (signal: AbortSignal) => Promise<T>;
}

/** 권한 판정과 응답 검증은 앱이 맡는다. 세션이 바뀌면 이전 결과와 진행 중인 조회를 폐기한다. */
export function useSettingsQuery<T>({ sessionKey, queryKey, enabled = true, read }: SettingsQueryOptions<T>) {
  const allowed = enabled === true && validSettingsSession(sessionKey);
  // JSON 직렬화에서 NaN·무한대가 null과 같은 요청으로 취급되지 않게 한다.
  const valid = typeof queryKey === "string" || queryKey.every(part => typeof part !== "number" || Number.isFinite(part));
  const identity = valid ? JSON.stringify(queryKey) : null;
  const generation = useMemo(() => ({
    key: ["settings", sessionKey, identity] as const,
    enabled: allowed && identity !== null,
  }), [sessionKey, identity, allowed]);
  const query = useOpsQuery(generation.key, read, generation);

  // 같은 키로 복귀해도 이전 저장 작업이 보관한 콜백은 새 조회를 시작할 수 없다.
  const active = useRef<typeof generation | null>(null);
  useLayoutEffect(() => {
    if (!generation.enabled) return;
    active.current = generation;
    return () => { active.current = null; };
  }, [generation]);
  const { retry, refresh } = query;
  const retryCurrent = useCallback(() => {
    if (active.current === generation) retry();
  }, [generation, retry]);
  const refreshCurrent = useCallback(() => {
    if (active.current === generation) refresh();
  }, [generation, refresh]);
  const failed = query.failed || (allowed && !valid);
  const state: SettingsState = !allowed ? "denied" : failed ? "error" : query.loading ? "loading" : "ready";
  return { ...query, failed, state, retry: retryCurrent, refresh: refreshCurrent };
}

export interface SettingsSessionGuardOptions {
  /** 조회 중·실패·거부는 null. 같은 계정도 재확인 완료 후에는 새 세대 키를 전달한다. */
  sessionKey: string | number | null;
  /** 앱의 로그아웃·세션 폐기 구독. 폐기 후에는 새 로그인 경계에서 다시 마운트한다. */
  subscribe: (expire: () => void) => () => void;
  /** 기존 콜백을 무효화한 뒤 호출한다. 조회와 실패 처리는 앱이 맡는다. */
  recheck: () => void;
}

/**
 * 설정의 지연 동작과 캡처 단계 제출을 보호한다. 권한 부여나 서버 검증을 대신하지 않는다.
 * 포커스 복귀와 뒤로 가기 캐시 복원 시 다음 렌더 전에 이전 세대를 폐기한다.
 */
export function useSettingsSessionGuard({ sessionKey, subscribe, recheck }: SettingsSessionGuardOptions) {
  const [expired, setExpired] = useState(false);
  const revoked = useRef(false);
  const generation = useMemo(() => validSettingsSession(sessionKey) ? { sessionKey } : null, [sessionKey]);
  const active = useRef<typeof generation>(null);
  useLayoutEffect(() => {
    if (!revoked.current) active.current = generation;
    return () => { active.current = null; };
  }, [generation]);

  const verify = useEffectEvent(() => {
    if (revoked.current) return;
    active.current = null;
    recheck();
  });
  useLayoutEffect(() => {
    const focus = () => verify();
    const restore = (event: PageTransitionEvent) => { if (event.persisted) verify(); };
    const unsubscribe = subscribe(() => {
      revoked.current = true;
      active.current = null;
      setExpired(true);
    });
    window.addEventListener("focus", focus);
    window.addEventListener("pageshow", restore);
    return () => {
      window.removeEventListener("focus", focus);
      window.removeEventListener("pageshow", restore);
      unsubscribe();
    };
  }, [subscribe]);

  const isCurrent = useCallback(() => generation !== null && active.current === generation, [generation]);
  function guardPasswordSubmit(event: SyntheticEvent) {
    if (isCurrent()) return;
    event.preventDefault();
    event.stopPropagation();
  }
  return { expired, isCurrent, guardPasswordSubmit };
}
