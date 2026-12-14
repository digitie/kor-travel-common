// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 로그·호출·타임라인 화면이 함께 쓰는 부품(설계 §2.2·§4.2): 교차 링크, 원천 상태 띠, JSON 보기 버튼,
// keyset cursor 목록 상태 hook. 데이터 조회 함수와 링크 주소는 앱이 주입한다 — 여기서는 그리기와 지역 상태만 갖는다.
// 순수 함수(`isSafeOpsHref`·`isPartialSources` 등)는 서버에서도 쓰도록 ops-explorer-model.ts에 둔다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { JsonModal } from "./ops-json.js";
import { OpsStatusBadge } from "./ops-badges.js";
import type { OpsSourceStatus } from "./ops-contract.gen.js";
import { OPS_DEFAULT_PAGE_SIZE, OPS_MAX_PAGE_SIZE } from "./ops-cursor-pager.js";
import { isPartialSources, isSafeOpsHref } from "./ops-explorer-model.js";
import { sourceReasonLabel } from "./ops-status.js";
import { KstTime } from "./ops-time.js";
import { cn } from "./utils.js";

/** 안정 키(`request_id`·`run_id`·`call_id`…) → 앱 경로. 링크가 없는 키면 undefined. */
export type OpsHrefBuilder = (id: string) => string | null | undefined;

/** 교차 링크 주소 묶음(설계 §2.2 교차 링크). 앱 라우터 경로를 만든다. */
export type OpsExplorerLinks = {
  requestHref?: OpsHrefBuilder;
  runHref?: OpsHrefBuilder;
  callHref?: OpsHrefBuilder;
};

/**
 * 식별자 하나. 주소 builder가 안전한 주소(`isSafeOpsHref`)를 주면 링크, 아니면 고정폭 텍스트(`title`에 전체 값).
 * 값이 없으면 `—`. `label`(보이는 글자)을 주면 링크일 때만 그리고 — 링크가 아니면 눌리지 않는 글자를 남기지 않는다 —
 * 접근 이름은 `ariaLabel`(보이는 글자를 포함해야 한다)로 준다.
 */
export function OpsRefLink({ id, href, label, ariaLabel, className }: {
  id: string | null | undefined;
  href?: OpsHrefBuilder;
  label?: React.ReactNode;
  ariaLabel?: string;
  className?: string;
}) {
  if (!id) return label ? null : <span data-slot="ops-ref" data-empty="" className={cn("text-muted-foreground", className)}>—</span>;
  const target = href?.(id);
  const classes = cn("inline-block max-w-[16ch] truncate align-bottom font-mono text-xs", className);
  if (isSafeOpsHref(target)) {
    return (
      <a data-slot="ops-ref" href={target} title={id} aria-label={ariaLabel}
        className={cn(classes, "text-primary underline-offset-4 hover:underline")}>{label ?? id}</a>
    );
  }
  if (label) return null;
  return <span data-slot="ops-ref" title={id} className={classes}>{id}</span>;
}

/**
 * 응답 `meta.sources`의 원천별 상태 띠. `ok`가 아닌 원천이 있으면 불완전 결과 안내를 함께 보인다.
 * 원천이 없으면 아무것도 그리지 않는다. 의존 서비스와 같은 사유 문구를 쓴다.
 */
export function OpsSourcesStrip({ sources, label = "원천 상태", partialMessage, now, className }: {
  sources: readonly OpsSourceStatus[] | null | undefined;
  label?: string;
  partialMessage?: string;
  now?: number | Date;
  className?: string;
}) {
  if (!sources?.length) return null;
  const partial = isPartialSources(sources);
  return (
    <section aria-label={label} data-slot="ops-sources-strip" data-partial={partial || undefined}
      className={cn("grid gap-2 text-xs", className)}>
      <ul className="flex flex-wrap gap-x-4 gap-y-1">
        {sources.map((source) => (
          <li key={source.name} data-slot="ops-source" data-name={source.name} data-status={source.status}
            className="inline-flex items-center gap-1.5">
            <span className="font-medium">{source.name}</span>
            <OpsStatusBadge domain="source" value={source.status} />
            <KstTime value={source.checked_at} relative now={now} className="text-muted-foreground" />
            {source.reason && <span className="font-mono text-muted-foreground">{sourceReasonLabel(source.reason)}</span>}
          </li>
        ))}
      </ul>
      {partial && (
        <p role="note" data-slot="ops-sources-partial" className="text-kt-warning">
          {partialMessage ?? "일부 원천을 확인하지 못했습니다. 아래 결과는 불완전할 수 있습니다."}
        </p>
      )}
    </section>
  );
}

/** 행의 "JSON 보기" 버튼과 모달. 값은 `JsonModal`이 한 번 더 가린다(§10 이중 방어). `title`은 "JSON"을 포함한다. */
export function OpsJsonButton({ value, title = "JSON 보기", label = "JSON", className }: {
  value: unknown;
  title?: string;
  label?: string;
  className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const trigger = React.useRef<HTMLButtonElement>(null);
  return (
    <>
      <Button ref={trigger} type="button" variant="ghost" size="xs" data-slot="ops-json-button" className={className}
        aria-label={title} onClick={() => setOpen(true)}>
        {label}
      </Button>
      {open && <JsonModal returnFocus={trigger} value={value} title={title} open={open} onOpenChange={setOpen} />}
    </>
  );
}

/** 앱이 주입하는 keyset 쪽 응답(`data.items` + `meta.page.next_cursor` + `meta.sources` + 원장 위치). */
export type OpsPage<T> = {
  items: readonly T[];
  nextCursor: string | null | undefined;
  sources?: readonly OpsSourceStatus[] | null;
  /** 응답 `meta.live_cursor` — 이 스냅샷을 읽은 원장 high-water(§5.6). 실시간 구독 `since`로 쓴다. */
  liveCursor?: string | null;
  /** 응답 `meta.ledger_id` — `live_cursor`와 짝. */
  ledgerId?: string | null;
};

/** 쪽 요청. `cursor`가 null이면 첫 쪽. */
export type OpsPageRequest = { cursor: string | null; pageSize: number };

export type OpsListStatus = "loading" | "ready" | "error";

export type OpsPageRequestInfo<F> = { generation: number; cursor: string | null; filters: F | null };

export type OpsCursorListState<T, F = unknown> = {
  status: OpsListStatus;
  /** 지금 필터·쪽의 행. 필터나 쪽이 바뀌어 새로 읽는 중이면 빈 목록(이전 필터의 행을 보이지 않는다). */
  items: readonly T[];
  sources: readonly OpsSourceStatus[] | null;
  cursor: string | null;
  /** `ready`일 때만 값이 있다(읽는 중·오류에 옛 cursor로 넘어가지 않게). */
  nextCursor: string | null;
  liveCursor: string | null;
  ledgerId: string | null;
  pageSize: number;
  /** 요청을 새로 시작할 때마다 1씩 는다(커밋된 렌더 기준). */
  generation: number;
  /**
   * 지금 진행 중인(또는 마지막) 요청을 렌더와 무관하게 바로 읽는다. 실시간 이벤트처럼 렌더 사이에 오는 입력이
   * "어느 스냅샷 기준인가"를 판정할 때 쓴다(커밋된 `generation`·`status`는 한 렌더 늦을 수 있다).
   */
  currentRequest: () => OpsPageRequestInfo<F>;
  goFirst: () => void;
  goNext: (cursor: string) => void;
  setPageSize: (size: number) => void;
  /** 지금 쪽을 다시 읽는다(오류 뒤 다시 시도·실시간 상한 초과 뒤 새로 읽기). */
  reload: () => void;
};

function clampPageSize(size: number | undefined): number {
  if (size === undefined || !Number.isInteger(size) || size < 1) return OPS_DEFAULT_PAGE_SIZE;
  return Math.min(size, OPS_MAX_PAGE_SIZE);
}

type ListResult<T> = { status: OpsListStatus; viewKey: string; page: OpsPage<T> | null; generation: number };

/**
 * keyset cursor 목록 상태. `filterKey`(필터를 직렬화한 값)가 바뀌면 첫 쪽으로 돌아가고 저장한 cursor를 버린다
 * (A→B→A에서도 옛 cursor가 되살아나지 않는다). 이전 요청은 `AbortSignal`로 끊고 늦게 온 응답은 버린다.
 * `refreshKey`가 바뀌면 지금 쪽을 다시 읽는다(실시간 reset·무효화). `fetchPage`는 최신 함수를 부르지만
 * 함수가 바뀐 것만으로는 다시 읽지 않는다 — 조회 대상이 바뀌면 `refreshKey`도 바꾼다.
 */
export type OpsPageLoaded<T> = { page: OpsPage<T>; cursor: string | null; generation: number };

export function useOpsCursorList<T, F>(fetchPage: (request: OpsPageRequest & { filters: F }, signal: AbortSignal) => Promise<OpsPage<T>>,
  filters: F, options: {
    filterKey: string;
    pageSize?: number;
    refreshKey?: unknown;
    enabled?: boolean;
    /** 응답을 받아 상태에 넣기 직전에 부른다(같은 generation의 실시간 줄 정리·원장 위치 전달). */
    onLoaded?: (loaded: OpsPageLoaded<T>) => void;
  }): OpsCursorListState<T, F> {
  const { filterKey, refreshKey, enabled = true } = options;
  const [cursorState, setCursorState] = React.useState<{ key: string; cursor: string | null }>({ key: filterKey, cursor: null });
  const [pageSize, setPageSizeState] = React.useState(() => clampPageSize(options.pageSize));
  const [propPageSize, setPropPageSize] = React.useState(options.pageSize);
  const [attempt, setAttempt] = React.useState(0);
  const [result, setResult] = React.useState<ListResult<T>>({ status: "loading", viewKey: "", page: null, generation: 0 });

  // 렌더 중 상태 맞춤(React 권장 패턴): 필터가 바뀌면 저장한 cursor를 버리고, pageSize prop이 바뀌면 따른다.
  if (cursorState.key !== filterKey) setCursorState({ key: filterKey, cursor: null });
  if (propPageSize !== options.pageSize) {
    setPropPageSize(options.pageSize);
    setPageSizeState(clampPageSize(options.pageSize));
  }
  const cursor = cursorState.key === filterKey ? cursorState.cursor : null;
  const viewKey = JSON.stringify([filterKey, cursor, pageSize]);
  const load = React.useEffectEvent((signal: AbortSignal) => fetchPage({ cursor, pageSize, filters }, signal));
  const loaded = React.useEffectEvent((value: OpsPageLoaded<T>) => options.onLoaded?.(value));
  const currentRequest = React.useEffectEvent(() => ({ cursor, filters }));
  const generationRef = React.useRef(0);
  const requestRef = React.useRef<OpsPageRequestInfo<F>>({ generation: 0, cursor: null, filters: null });

  React.useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    generationRef.current += 1;
    const generation = generationRef.current;
    const { cursor: requested, filters: requestedFilters } = currentRequest();
    requestRef.current = { generation, cursor: requested, filters: requestedFilters };
    setResult((prev) => ({
      status: "loading",
      viewKey,
      // 같은 필터·쪽을 다시 읽는 동안에는 보이던 행을 유지하고, 다른 필터·쪽이면 비운다.
      page: prev.viewKey === viewKey ? prev.page : null,
      generation,
    }));
    load(controller.signal).then(
      (page) => {
        if (controller.signal.aborted) return;
        loaded({ page, cursor: requested, generation });
        setResult((prev) => ({ ...prev, status: "ready", viewKey, page }));
      },
      () => { if (!controller.signal.aborted) setResult((prev) => ({ ...prev, status: "error", viewKey })); },
    );
    return () => controller.abort();
  }, [enabled, viewKey, attempt, refreshKey]);

  const current = result.viewKey === viewKey;
  const page = current ? result.page : null;
  const status: OpsListStatus = current ? result.status : "loading";
  return {
    status,
    items: page?.items ?? [],
    sources: page?.sources ?? null,
    cursor,
    nextCursor: status === "ready" ? (page?.nextCursor ?? null) : null,
    liveCursor: status === "ready" ? (page?.liveCursor ?? null) : null,
    ledgerId: status === "ready" ? (page?.ledgerId ?? null) : null,
    pageSize,
    generation: result.generation,
    currentRequest: () => requestRef.current,
    goFirst: () => setCursorState({ key: filterKey, cursor: null }),
    goNext: (next) => setCursorState({ key: filterKey, cursor: next }),
    setPageSize: (size) => { setPageSizeState(clampPageSize(size)); setCursorState({ key: filterKey, cursor: null }); },
    reload: () => setAttempt((n) => n + 1),
  };
}

/** 목록 오류 안내. `onRetry`가 있으면 다시 시도 버튼. 원문 오류는 보이지 않는다(URL·비밀이 섞일 수 있다). */
export function OpsListError({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" data-slot="ops-list-error" className="flex flex-wrap items-center gap-2 rounded-lg border border-destructive/40 p-3 text-sm">
      <span className="text-destructive">{message}</span>
      {onRetry && <Button type="button" variant="outline" size="sm" onClick={onRetry}>다시 시도</Button>}
    </div>
  );
}
