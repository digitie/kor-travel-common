// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useEffectEvent, useLayoutEffect, useMemo, useRef, useState, type SyntheticEvent } from "react";
import { hasAdminRole } from "./admin-identity.js";
import type { AdminRolesState } from "./admin-roles-notice.js";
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

export interface AdminSettingsSessionOptions {
  /** 세션의 계정 이름. 없으면 권한 없음이다. */
  actor: string | null | undefined;
  /**
   * `parseAdminRoles`나 `useAdminRoles`의 결과를 그대로 준다. 역할이 아직 `pending`이면 `loading`으로 본다. 읽기 전용
   * 화면이 잠깐 보였다가 바뀌지 않는다. 계정(`actor`)도 없으면 권한 없음이다.
   */
  roles: AdminRolesState;
  /** 계정 조회가 진행 중인가. 다시 받는 동안도 참이어야 한다. */
  loading: boolean;
  /** 계정 조회가 실패했는가. 역할 조회의 실패도 `failed`에 넣는다. 넣지 않으면 계속 기다린다. */
  failed: boolean;
  /** 계정을 다시 조회한다. 부르면 `loading`이 바로 참이 되어야 한다. */
  refetch: () => unknown;
  /** 앱의 로그아웃·세션 폐기 구독. 렌더마다 바뀌지 않는 함수를 준다. */
  subscribe: SettingsSessionGuardOptions["subscribe"];
}

/** 지금 로그인한 계정. 창에 돌아와 다시 확인하는 동안에도 그대로 있고, 다른 계정이 되거나 로그아웃하면 바뀐다. */
export type AdminSettingsAccount = { username: string; isAdmin: boolean };

function sessionStatus({ actor, roles, loading, failed }: Pick<AdminSettingsSessionOptions, "actor" | "roles" | "loading" | "failed">): SettingsState {
  if (failed) return "error";
  if (loading) return "loading";
  if (!actor?.trim()) return "denied";
  return roles.status === "pending" ? "loading" : "ready";
}

function nextAccount(held: AdminSettingsAccount | null, state: SettingsState, actor: string | null | undefined, isAdmin: boolean) {
  if (state === "denied") return null;
  if (!actor?.trim()) return held;
  if (state === "ready") return held?.username === actor && held.isAdmin === isAdmin ? held : { username: actor, isAdmin };
  // 새 계정의 역할을 기다리는 동안 이전 계정의 화면(임시 비밀번호 창 등)을 남기지 않는다.
  return held?.username === actor ? held : null;
}

/** 설정 화면의 세션 상태. 계정이나 역할이 바뀌거나 창에 돌아오면 새 `sessionKey`를 준다. `account`는 돌아와도 유지된다. */
export function useAdminSettingsSession({ actor, roles, loading, failed, refetch, subscribe }: AdminSettingsSessionOptions) {
  const [revision, setRevision] = useState(0);
  const status = sessionStatus({ actor, roles, loading, failed });
  const readyKey = status === "ready" ? JSON.stringify([actor, roles.status, roles.roles, revision]) : null;
  const { expired, isCurrent, guardPasswordSubmit } = useSettingsSessionGuard({
    sessionKey: readyKey,
    subscribe,
    recheck: () => {
      void refetch();
      setRevision(value => value + 1);
    },
  });
  const sessionKey = expired ? null : readyKey;
  const state: SettingsState = expired ? "denied" : status;
  const isAdmin = sessionKey !== null && hasAdminRole(roles, "admin");
  const [held, setHeld] = useState<AdminSettingsAccount | null>(null);
  const account = nextAccount(held, state, actor, isAdmin);
  if (account !== held) setHeld(account);
  return {
    sessionKey, state, retry: refetch, account, isAdmin,
    isCurrent, guardPasswordSubmit,
  };
}
