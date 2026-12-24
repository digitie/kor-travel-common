// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import * as React from "react";
import type { OpsRunDetail, OpsRunEvent } from "./ops-contract.js";
import type { RunEventLog } from "./ops-run-detail.js";
import type { OpsGet } from "./ops-readers.js";
import { OPS_MAX_PAGE_SIZE } from "./ops-cursor-pager.js";
import { isOpsAccessDenied } from "./ops-live-client.js";
import { useOpsQuery } from "./ops-query.js";

type Events = { items: OpsRunEvent[] };
type Options = {
  get: OpsGet;
  runId: string;
  status?: string;
  allowed: boolean;
  scopeKey?: string;
  errorText?: (error: unknown) => string | null;
  stepFilter?: boolean;
  /** 1~200 정수. 생략하거나 범위를 벗어나면 기존 기본값 200을 사용한다. */
  initialPageSize?: number;
};

function validPageSize(size: number) {
  return Number.isInteger(size) && size >= 1 && size <= OPS_MAX_PAGE_SIZE;
}

/** 권한·실행 단위로 커서를 격리하고 진행 중인 실행의 첫 쪽만 주기적으로 갱신한다. */
export function useOpsRunEvents<T extends Events = Events>({
  get, runId, status, allowed, scopeKey, errorText, stepFilter = true, initialPageSize = OPS_MAX_PAGE_SIZE,
}: Options) {
  const initial = validPageSize(initialPageSize) ? initialPageSize : OPS_MAX_PAGE_SIZE;
  const identity = JSON.stringify([runId, scopeKey, allowed, initial]);
  const first = { identity, cursor: null as string | null, pageSize: initial, stepKey: null as string | null, errorsOnly: false };
  const [state, set] = React.useState(first);
  if (state.identity !== identity) set(first);
  const { cursor, pageSize, stepKey, errorsOnly } = state;
  const result = useOpsQuery([identity, cursor, pageSize, stepKey, errorsOnly], async signal => {
    const page = await get<T>("/dagster/runs/" + encodeURIComponent(runId) + "/events", {
      cursor, page_size: pageSize, step_key: stepKey, errors_only: errorsOnly || null,
    }, signal);
    const next = page.meta.page?.next_cursor;
    if (!Array.isArray(page.data.items) || page.data.items.length > pageSize ||
      (next != null && (!next || next === cursor))) throw new Error("실행 이벤트 응답을 확인하세요.");
    return page;
  }, { enabled: allowed && !!runId });
  const visible = allowed && !!runId && !isOpsAccessDenied(result.error);
  const { refresh: enqueue, loading } = result;
  const refresh = React.useCallback(() => { if (visible) enqueue(); }, [visible, enqueue]);
  const active = status && ["QUEUED", "STARTING", "STARTED", "SUSPENDED", "CANCELING"].includes(status);
  React.useEffect(() => {
    if (cursor || !visible || !active || loading) return;
    const timer = setInterval(refresh, 15_000);
    return () => clearInterval(timer);
  }, [cursor, visible, active, refresh, loading]);
  const data = visible ? result.data?.data : undefined;
  const selectStep = (value: string | null) => set({ ...state, cursor: null, stepKey: value });
  const events: RunEventLog | undefined = visible ? {
    items: data?.items ?? [],
    nextCursor: result.data?.meta.page?.next_cursor,
    hasPrev: cursor !== null,
    onFirst: () => set({ ...state, cursor: null }),
    onNext: value => set({ ...state, cursor: value }),
    errorsOnly,
    onErrorsOnlyChange: value => set({ ...state, cursor: null, errorsOnly: value }),
    pageSize,
    onPageSize: size => {
      if (validPageSize(size)) set({ ...state, cursor: null, pageSize: size });
    },
    stepKey, onStepKeyChange: stepFilter ? selectStep : undefined,
    loading, onRetry: refresh,
    error: result.failed ? errorText?.(result.error) ?? "실행 이벤트를 읽지 못했습니다." : null,
  } : undefined;
  return { events, data, stepKey, selectStep, refresh, denied: isOpsAccessDenied(result.error) };
}

/** 실행 개요에 포함된 예외 메시지도 실행 이벤트와 같은 로그 권한을 적용한다. */
export function projectOpsRunDetail<T extends OpsRunDetail>(detail: T | undefined, allowed: boolean): T | undefined {
  if (allowed || !detail?.failure) return detail;
  const chain = detail.failure.chain.map(item => item.level === "exception" ? { ...item, message: null } : item);
  return { ...detail, failure: { ...detail.failure, chain } };
}
