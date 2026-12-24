// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// keyset cursor 페이지 이동(설계 §2.2, openapi S2·S3). 쪽 번호·offset은 두지 않는다 — "처음"과 "다음"만.
// `mode="append"`는 다음 쪽을 지금 목록 뒤에 붙이는 "더 보기"다(앱이 행을 누적한다).
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { cn } from "./utils.js";

export const OPS_DEFAULT_PAGE_SIZE = 50;
export const OPS_MAX_PAGE_SIZE = 200;
export const DEFAULT_PAGE_SIZES = [20, 50, 100, 200] as const;

export type CursorPagerProps = {
  /** 첫 쪽이 아닌가(처음으로 돌아갈 수 있는가). */
  hasPrev: boolean;
  /** 서버 `meta.page.next_cursor`. null이면 마지막 쪽. */
  nextCursor: string | null | undefined;
  onFirst: () => void;
  onNext: (cursor: string) => void;
  pageSize?: number;
  onPageSize?: (size: number) => void;
  /** 고를 수 있는 쪽 크기. 200을 넘는 값은 버린다. */
  pageSizes?: readonly number[];
  /**
   * `pages`(기본): "처음"·"다음"으로 쪽을 바꾼다. `append`: "더 보기"가 `onNext`를 부르고 앱은 받은 행을
   * 지금 목록 뒤에 붙인다. "처음"은 `hasPrev`일 때만 "처음부터"로 보인다(누적 목록을 비우고 다시 읽기).
   */
  mode?: "pages" | "append";
  /** 다음 쪽을 읽는 중. 버튼을 잠가 같은 cursor를 두 번 보내지 않는다. */
  loading?: boolean;
  /** 지금 화면에 있는 행 수. `total`과 함께 "N / 전체 M건"으로 보인다. */
  loadedCount?: number | null;
  /** 서버가 아는 전체 행 수. 모르면(null·undefined) 전체를 쓰지 않는다 — 추정값을 확정처럼 보이지 않는다. */
  total?: number | null;
  className?: string;
};

function countText(loadedCount: number | null | undefined, total: number | null | undefined): string | null {
  const valid = (value: number | null | undefined): value is number => typeof value === "number" && Number.isFinite(value) && value >= 0;
  const loaded = valid(loadedCount) ? Math.trunc(loadedCount).toLocaleString("ko-KR") : null;
  const all = valid(total) ? Math.trunc(total).toLocaleString("ko-KR") : null;
  if (loaded !== null && all !== null) return `${loaded} / 전체 ${all}건`;
  if (all !== null) return `전체 ${all}건`;
  if (loaded !== null) return `${loaded}건 표시`;
  return null;
}

/** append 모드: "더 보기"에 초점이 있던 채로 마지막 쪽이 오면 버튼이 사라진다. 초점을 끝 문구로 옮겨 잃지 않게 한다. */
function useAppendEndFocus(mode: CursorPagerProps["mode"], nextCursor: string | null | undefined) {
  const ended = mode === "append" && !nextCursor;
  const moreFocused = React.useRef(false);
  const endRef = React.useRef<HTMLSpanElement>(null);
  React.useLayoutEffect(() => {
    if (ended && moreFocused.current) {
      moreFocused.current = false;
      endRef.current?.focus();
    }
  }, [ended]);
  const moreProps = {
    onFocus: () => { moreFocused.current = true; },
    onBlur: (event: React.FocusEvent<HTMLButtonElement>) => { if (event.currentTarget.isConnected) moreFocused.current = false; },
  };
  return { endRef, moreProps };
}

type PagesButton = "first" | "next";

/**
 * pages 모드: 누른 "다음"(마지막 쪽)·"처음"(첫 쪽)이 끝에 닿아 native `disabled`가 되면 초점이 body로 빠진다.
 * 초점이 있는 버튼은 끝에 닿아도 `aria-disabled`로만 잠가 초점을 그 자리에 둔다(읽는 중 잠금과 같은 방식) —
 * 반대 동작 버튼으로 옮기면 Enter를 이어 누르는 사용자가 엉뚱한 쪽으로 간다. 초점이 떠나면 native
 * `disabled`로 돌아가 Tab 순서에서 빠진다. 누름은 `onFirst`·`onNext` 쪽에서 막는다.
 */
function usePagesEndLock(mode: CursorPagerProps["mode"], hasPrev: boolean, nextCursor: string | null | undefined,
  loading: boolean) {
  const pages = mode !== "append";
  const [focused, setFocused] = React.useState<PagesButton | null>(null);
  const props = (which: PagesButton, ended: boolean) => {
    const held = pages && ended && focused === which;
    const soft = loading || held;
    return {
      disabled: ended && !held,
      "aria-disabled": soft || undefined,
      className: soft ? "cursor-not-allowed opacity-50" : undefined,
      onFocus: () => setFocused(which),
      onBlur: () => {
        // 창·탭을 떠나는 blur는 무시한다 — 돌아왔을 때 브라우저가 이 버튼으로 초점을 되돌릴 수 있게.
        if (typeof document !== "undefined" && !document.hasFocus()) return;
        setFocused((current) => (current === which ? null : current));
      },
    };
  };
  return { firstProps: props("first", !hasPrev), nextProps: props("next", !nextCursor) };
}

export function CursorPager({ hasPrev, nextCursor, onFirst, onNext, pageSize = OPS_DEFAULT_PAGE_SIZE, onPageSize,
  pageSizes = DEFAULT_PAGE_SIZES, mode = "pages", loading = false, loadedCount, total, className }: CursorPagerProps) {
  const id = React.useId();
  const sizes = pageSizes.filter((size) => Number.isInteger(size) && size > 0 && size <= OPS_MAX_PAGE_SIZE);
  const count = countText(loadedCount, total);
  const next = () => { if (nextCursor && !loading) onNext(nextCursor); };
  const first = () => { if (!loading && hasPrev) onFirst(); };
  // 읽는 중에는 `disabled` 대신 `aria-disabled`로 잠근다 — 누른 버튼이 disabled가 되면 초점이 body로 빠진다.
  const busy = loading ? { "aria-disabled": true, className: "cursor-not-allowed opacity-50" } : {};
  const { endRef, moreProps } = useAppendEndFocus(mode, nextCursor);
  const { firstProps, nextProps } = usePagesEndLock(mode, hasPrev, nextCursor, loading);
  return (
    <nav aria-label="목록 쪽 이동" data-slot="ops-cursor-pager" data-mode={mode} aria-busy={loading || undefined}
      className={cn("flex flex-wrap items-center gap-2 max-md:[&_:is(button,select)]:min-h-11", className)}>
      {mode === "append" ? (
        <>
          {nextCursor
            ? <Button variant="outline" size="sm" {...busy} onClick={next} data-slot="ops-cursor-pager-more" {...moreProps}>
              {loading ? "불러오는 중…" : "더 보기"}</Button>
            : <span ref={endRef} tabIndex={-1} className="text-xs text-muted-foreground" data-slot="ops-cursor-pager-end">마지막까지 불러왔습니다</span>}
          {hasPrev && <Button variant="ghost" size="sm" {...busy} onClick={first}>처음부터</Button>}
        </>
      ) : (
        <>
          <Button variant="outline" size="sm" {...firstProps} onClick={first}>처음</Button>
          <Button variant="outline" size="sm" {...nextProps} onClick={next}>다음</Button>
        </>
      )}
      {mode === "append"
        ? <span className="text-xs text-muted-foreground tabular-nums" data-slot="ops-cursor-pager-count" aria-live="polite">{count}</span>
        : count !== null && <span className="text-xs text-muted-foreground tabular-nums" data-slot="ops-cursor-pager-count">{count}</span>}
      {onPageSize && sizes.length > 0 && (
        <span className="ml-auto flex items-center gap-2">
          <Label htmlFor={id}>쪽 크기</Label>
          <NativeSelect id={id} size="sm" value={String(pageSize)} onChange={(event) => onPageSize(Number(event.target.value))}>
            {sizes.map((size) => <NativeSelectOption key={size} value={String(size)}>{size}</NativeSelectOption>)}
          </NativeSelect>
        </span>
      )}
    </nav>
  );
}
