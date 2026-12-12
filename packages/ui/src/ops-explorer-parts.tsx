// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 로그·호출·타임라인 화면이 함께 쓰는 부품(설계 §2.2·§4.2): 교차 링크, 원천 상태 띠, JSON 보기 버튼,
// keyset cursor 목록 상태 hook. 데이터 조회 함수와 링크 주소는 앱이 주입한다 — 여기서는 그리기와 지역 상태만 갖는다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { JsonModal } from "./ops-json.js";
import { OpsStatusBadge } from "./ops-badges.js";
import type { SourceStatus } from "./ops-contract.gen.js";
import { OPS_DEFAULT_PAGE_SIZE, OPS_MAX_PAGE_SIZE } from "./ops-cursor-pager.js";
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

// 앱이 만든 주소라도 `javascript:`·`data:` 같은 scheme은 링크로 쓰지 않는다(상대 경로·http(s)만).
const SAFE_HREF = /^(?:\/(?!\/)|\.{1,2}\/|\?|#|https?:\/\/)/i;

/** 링크로 쓸 수 있는 주소인가. 상대 경로(`/`·`./`·`?`·`#`)와 http(s)만 허용한다. */
export function isSafeOpsHref(href: string | null | undefined): href is string {
  return typeof href === "string" && SAFE_HREF.test(href);
}

/** 식별자 하나. 주소 builder가 안전한 주소를 주면 링크, 아니면 고정폭 텍스트. 값이 없으면 `—`. */
export function OpsRefLink({ id, href, label, className }: {
  id: string | null | undefined;
  href?: OpsHrefBuilder;
  /** 보이는 글자(기본은 식별자). 접근 이름에는 식별자 전체가 들어간다. */
  label?: React.ReactNode;
  className?: string;
}) {
  if (!id) return <span data-slot="ops-ref" data-empty="" className={cn("text-muted-foreground", className)}>—</span>;
  const target = href?.(id);
  const body = label ?? id;
  const classes = cn("inline-block max-w-[16ch] truncate align-bottom font-mono text-xs", className);
  if (isSafeOpsHref(target)) {
    return <a data-slot="ops-ref" href={target} title={id} className={cn(classes, "text-primary underline-offset-4 hover:underline")}>{body}</a>;
  }
  return <span data-slot="ops-ref" title={id} className={classes}>{body}</span>;
}

/** 원천 하나라도 `ok`가 아니면 결과가 불완전하다(§2.1-3). */
export function isPartialSources(sources: readonly SourceStatus[] | null | undefined): boolean {
  return Boolean(sources?.some((source) => source.status !== "ok"));
}

/**
 * 응답 `meta.sources`의 원천별 상태 띠. `ok`가 아닌 원천이 있으면 불완전 결과 안내를 함께 보인다.
 * 원천이 없으면 아무것도 그리지 않는다. `reason`은 분류 코드(UPPER_SNAKE)라 그대로 보인다.
 */
export function OpsSourcesStrip({ sources, label = "원천 상태", partialMessage, now, className }: {
  sources: readonly SourceStatus[] | null | undefined;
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
            {source.reason && <span className="font-mono text-muted-foreground">사유 {source.reason}</span>}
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

/** 행의 "JSON 보기" 버튼과 모달. 값은 `JsonModal`이 한 번 더 가린다(§10 이중 방어). */
export function OpsJsonButton({ value, title, label = "JSON", className }: {
  value: unknown;
  title?: string;
  label?: string;
  className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  return (
    <>
      <Button type="button" variant="ghost" size="xs" data-slot="ops-json-button" className={className}
        aria-label={title ?? "JSON 보기"} onClick={() => setOpen(true)}>
        {label}
      </Button>
      {open && <JsonModal value={value} title={title} open={open} onOpenChange={setOpen} />}
    </>
  );
}

/** 앱이 주입하는 keyset 쪽 응답(`data.items` + `meta.page.next_cursor` + `meta.sources`). */
export type OpsPage<T> = {
  items: readonly T[];
  nextCursor: string | null | undefined;
  sources?: readonly SourceStatus[] | null;
};

/** 쪽 요청. `cursor`가 null이면 첫 쪽. */
export type OpsPageRequest = { cursor: string | null; pageSize: number };

export type OpsListStatus = "loading" | "ready" | "error";

export type OpsCursorListState<T> = {
  status: OpsListStatus;
  items: readonly T[];
  sources: readonly SourceStatus[] | null;
  cursor: string | null;
  nextCursor: string | null;
  pageSize: number;
  goFirst: () => void;
  goNext: (cursor: string) => void;
  setPageSize: (size: number) => void;
  retry: () => void;
};

function clampPageSize(size: number): number {
  if (!Number.isInteger(size) || size < 1) return OPS_DEFAULT_PAGE_SIZE;
  return Math.min(size, OPS_MAX_PAGE_SIZE);
}

/**
 * keyset cursor 목록 상태. `filterKey`(필터를 직렬화한 값)가 바뀌면 첫 쪽으로 돌아간다. 이전 요청은
 * `AbortSignal`로 끊고 늦게 온 응답은 버린다. `refreshKey`가 바뀌면 지금 쪽을 다시 읽는다(실시간 reset·무효화).
 */
export function useOpsCursorList<T, F>(fetchPage: (request: OpsPageRequest & { filters: F }, signal: AbortSignal) => Promise<OpsPage<T>>,
  filters: F, options: { filterKey: string; pageSize?: number; refreshKey?: unknown; enabled?: boolean }): OpsCursorListState<T> {
  const { filterKey, refreshKey, enabled = true } = options;
  const [cursorState, setCursorState] = React.useState<{ key: string; cursor: string | null }>({ key: filterKey, cursor: null });
  const [pageSize, setPageSizeState] = React.useState(() => clampPageSize(options.pageSize ?? OPS_DEFAULT_PAGE_SIZE));
  const [attempt, setAttempt] = React.useState(0);
  const [result, setResult] = React.useState<{ status: OpsListStatus; page: OpsPage<T> | null }>({ status: "loading", page: null });
  const cursor = cursorState.key === filterKey ? cursorState.cursor : null;
  const load = React.useEffectEvent((signal: AbortSignal) => fetchPage({ cursor, pageSize, filters }, signal));

  React.useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    setResult((prev) => ({ status: "loading", page: prev.page }));
    load(controller.signal).then(
      (page) => { if (!controller.signal.aborted) setResult({ status: "ready", page }); },
      () => { if (!controller.signal.aborted) setResult((prev) => ({ status: "error", page: prev.page })); },
    );
    return () => controller.abort();
  }, [enabled, filterKey, cursor, pageSize, attempt, refreshKey]);

  const page = result.page;
  return {
    status: result.status,
    items: page?.items ?? [],
    sources: page?.sources ?? null,
    cursor,
    nextCursor: page?.nextCursor ?? null,
    pageSize,
    goFirst: () => setCursorState({ key: filterKey, cursor: null }),
    goNext: (next) => setCursorState({ key: filterKey, cursor: next }),
    setPageSize: (size) => { setPageSizeState(clampPageSize(size)); setCursorState({ key: filterKey, cursor: null }); },
    retry: () => setAttempt((n) => n + 1),
  };
}

/** 목록 오류 안내 + 다시 시도. 원문 오류는 보이지 않는다(URL·비밀이 섞일 수 있다). */
export function OpsListError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" data-slot="ops-list-error" className="flex flex-wrap items-center gap-2 rounded-lg border border-destructive/40 p-3 text-sm">
      <span className="text-destructive">{message}</span>
      <Button type="button" variant="outline" size="sm" onClick={onRetry}>다시 시도</Button>
    </div>
  );
}
