// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// keyset cursor 페이지 이동(설계 §2.2, openapi S2·S3). 쪽 번호·offset은 두지 않는다 — "처음"과 "다음"만.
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
  className?: string;
};

export function CursorPager({ hasPrev, nextCursor, onFirst, onNext, pageSize = OPS_DEFAULT_PAGE_SIZE, onPageSize,
  pageSizes = DEFAULT_PAGE_SIZES, className }: CursorPagerProps) {
  const id = React.useId();
  const sizes = pageSizes.filter((size) => Number.isInteger(size) && size > 0 && size <= OPS_MAX_PAGE_SIZE);
  return (
    <nav aria-label="목록 쪽 이동" data-slot="ops-cursor-pager" className={cn("flex flex-wrap items-center gap-2", className)}>
      <Button variant="outline" size="sm" disabled={!hasPrev} onClick={onFirst}>처음</Button>
      <Button variant="outline" size="sm" disabled={!nextCursor} onClick={() => { if (nextCursor) onNext(nextCursor); }}>다음</Button>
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
