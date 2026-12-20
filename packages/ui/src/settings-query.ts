// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useLayoutEffect, useMemo, useRef } from "react";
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
