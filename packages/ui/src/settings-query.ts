// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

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
  const query = useOpsQuery(["settings", allowed ? sessionKey : null, JSON.stringify(queryKey)], read, { enabled: allowed });
  const state: SettingsState = !allowed ? "denied" : query.failed ? "error" : query.loading ? "loading" : "ready";
  return { ...query, state };
}
