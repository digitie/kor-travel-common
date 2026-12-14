// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@9911f3a670854cbab08d71cc58947b42dc7a4759 packages/kor-travel-map-admin/frontend/src/components/pagination-bar.tsx (GPL-3.0-or-later)
// Derived-From: OffsetPager, CursorPager, PagerShell, PagerButton
// Modified: 2026-12-14 — 이동·로딩 처리를 통합하고 버튼, 표시 형식과 비활성 사유 정책을 앱에서 주입한다.
"use client";

import type { ComponentType, ReactNode } from "react";

type BarProps = {
  ariaPrefix?: string;
  navAriaPrefix?: string;
  placement?: "top" | "bottom";
  isFetching?: boolean;
  framed?: boolean;
  className?: string;
};

export type OffsetPagerProps = BarProps & {
  page: number;
  totalPages: number | null;
  totalCount?: number | null;
  currentCount?: number | null;
  hasPreviousPage?: boolean;
  hasNextPage?: boolean;
  onPageChange: (page: number) => void;
};

export type CursorPagerProps = BarProps & {
  hasNext: boolean;
  isFirst?: boolean;
  onFirst: () => void;
  onNext: () => void;
  previous?: { available: boolean; onActivate: () => void };
  summary?: ReactNode;
};

type PaginationOptions = {
  Button: ComponentType<{
    "aria-label": string;
    type: "button";
    size: "sm";
    variant: "outline";
    disabled: boolean;
    loading: boolean;
    disabledReason?: string;
    focusableWhenDisabled?: boolean;
    onClick: () => void;
    children: ReactNode;
  }>;
  cn: (...classes: (string | false | undefined)[]) => string;
  formatCount: (value: number | null) => string;
  nullGlyph: string;
  focusableWhenDisabled?: boolean;
  frameClassName?: string;
  summaryClassName?: string;
};

const labels = {
  first: ["첫 페이지", "첫 페이지", "첫 페이지입니다"],
  previous: ["이전", "이전 페이지", "첫 페이지입니다"],
  next: ["다음", "다음 페이지", "마지막 페이지입니다"],
  last: ["마지막 페이지", "마지막 페이지", "마지막 페이지입니다"],
} as const;

type Move = {
  name: keyof typeof labels;
  available: boolean;
  activate: () => void;
  reason?: string;
};

/** 앱 모듈에서 한 번만 연결한다. 조회와 커서 이력은 호출자가 관리한다. */
export function createPaginationBar({
  Button, cn, formatCount, nullGlyph, focusableWhenDisabled = false,
  frameClassName = "rounded-panel border border-border bg-card px-3 py-2",
  summaryClassName = "text-xs text-text-secondary tabular-nums",
}: PaginationOptions) {
  function Bar({
    ariaPrefix, navAriaPrefix, placement, isFetching = false, framed = false,
    className, summary, moves,
  }: BarProps & { summary?: ReactNode; moves: Move[] }) {
    const prefix = navAriaPrefix ?? ariaPrefix;
    return (
      <nav
        aria-busy={isFetching || undefined}
        aria-label={[prefix, "pagination", placement].filter(Boolean).join(" ")}
        className={cn(
          "flex flex-col gap-2 py-1 sm:flex-row sm:items-center sm:justify-between",
          framed && frameClassName,
          className,
        )}
        data-slot="pager"
      >
        {summary ? <span className={summaryClassName}>{summary}</span> : null}
        <div className="flex flex-wrap items-center gap-1">
          {moves.map(({ name, available, activate, reason }) => {
            const [text, label, boundary] = labels[name];
            // 조회 중에는 포커스를 유지하고, 경계에 있는 버튼에는 로딩 표시를 하지 않는다.
            return (
              <Button
                key={name}
                aria-label={ariaPrefix ? ariaPrefix + " " + label : label}
                disabled={!available}
                {...(focusableWhenDisabled && { focusableWhenDisabled, disabledReason: reason ?? boundary })}
                loading={isFetching && available}
                size="sm"
                type="button"
                variant="outline"
                onClick={() => {
                  if (available && !isFetching) activate();
                }}
              >
                {text}
              </Button>
            );
          })}
        </div>
      </nav>
    );
  }

  function OffsetPager({
    page, totalPages, totalCount, currentCount, onPageChange,
    hasPreviousPage, hasNextPage,
    ...bar
  }: OffsetPagerProps) {
    const hasPrev = hasPreviousPage ?? page > 1;
    const hasNext = hasNextPage ?? (totalPages !== null && page < totalPages);
    return (
      <Bar
        {...bar}
        summary={
          <>
            페이지 {page} / {totalPages ?? nullGlyph}
            {totalCount !== undefined ? <> · 총 {formatCount(totalCount)}건</> : null}
            {currentCount != null ? <> · 현재 {formatCount(currentCount)}건</> : null}
          </>
        }
        moves={[
          { name: "first", available: hasPrev, activate: () => onPageChange(1) },
          { name: "previous", available: hasPrev, activate: () => onPageChange(page - 1) },
          { name: "next", available: hasNext, activate: () => onPageChange(page + 1) },
          {
            name: "last",
            available: totalPages !== null && hasNext,
            reason: hasNext ? "전체 페이지 수를 알 수 없어 마지막 페이지로 갈 수 없습니다" : undefined,
            activate: () => { if (totalPages !== null) onPageChange(totalPages); },
          },
        ]}
      />
    );
  }

  function CursorPager({ hasNext, isFirst = false, onFirst, onNext, previous, ...bar }: CursorPagerProps) {
    const moves: Move[] = [{ name: "first", available: !isFirst, activate: onFirst }];
    if (previous) moves.push({ name: "previous", available: previous.available, activate: previous.onActivate });
    moves.push({ name: "next", available: hasNext, activate: onNext });
    return <Bar {...bar} moves={moves} />;
  }

  return { CursorPager, OffsetPager };
}
