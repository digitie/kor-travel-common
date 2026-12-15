// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useState } from "react";
import { DEFAULT_PAGE_SIZES, OPS_DEFAULT_PAGE_SIZE, OPS_MAX_PAGE_SIZE } from "./ops-cursor-pager.js";
import type { FailureInboxFilters } from "./ops-failure-inbox.js";

type PagingOptions = {
  initialPageSize?: number;
  /** 고정 크기 목록에서는 쪽 크기 선택기를 노출하지 않는다. */
  fixedPageSize?: boolean;
};

type Page = { filters: FailureInboxFilters; cursor: string | null; pageSize: number };

/**
 * 실패 목록의 필터와 쪽 이동만 관리한다. cursor는 조회에 쓰고 나머지는 FailureInbox에 전달한다.
 * 다음 커서는 서버가 준 값을 그대로 사용한다. 조회·권한·실시간 갱신은 소비자가 맡는다.
 */
export function useOpsFailurePaging({ initialPageSize = OPS_DEFAULT_PAGE_SIZE, fixedPageSize = false }: PagingOptions = {}) {
  const size = Number.isInteger(initialPageSize) && initialPageSize > 0 && initialPageSize <= OPS_MAX_PAGE_SIZE
    ? initialPageSize : OPS_DEFAULT_PAGE_SIZE;
  const [pageSizes] = useState(() => [...new Set([...DEFAULT_PAGE_SIZES, size])].sort((a, b) => a - b));
  const [page, setPage] = useState<Page>({ filters: {}, cursor: null, pageSize: size });
  function onPageSize(pageSize: number) {
    setPage(current => ({ ...current, pageSize, cursor: null }));
  }
  return {
    ...page,
    pageSizes,
    hasPrev: page.cursor !== null,
    onFirst: () => setPage(current => ({ ...current, cursor: null })),
    onNext: (cursor: string) => setPage(current => ({ ...current, cursor })),
    onFiltersChange: (filters: FailureInboxFilters) => setPage(current => ({ ...current, filters, cursor: null })),
    onPageSize: fixedPageSize ? undefined : onPageSize,
  };
}
