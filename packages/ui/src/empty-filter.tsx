// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components (GPL-3.0-or-later)
// Derived-From: empty-state.tsx, filter-bar.tsx
// Modified: 2026-12-14 — 빈 상태와 필터의 색상·명시적 라벨 연결 방식을 선택할 수 있게 했다
import * as React from "react";
import { cn as merge } from "./utils.js";
type EmptyStateProps = {
  /** 선택 — 제목 앞 16px 인라인 글리프(아이콘 타일 아님). */
  icon?: React.ReactNode;
  /** 무엇이 비었나 — 한 문장(`열린 이슈가 없습니다`). */
  title: string;
  /** 왜 / 다음 행동 안내 — 한 문장(`필터를 전체로 바꿔 보세요`). */
  description?: React.ReactNode;
  /** 다음 행동 하나(버튼/링크). */
  action?: React.ReactNode;
  /** 컨테이너가 없는 영역(빈 inspector rail 등)에서만 hairline 프레임을 켠다 — Card 안에서는 끈다(card-in-card 금지). */
  framed?: boolean;
  /** 밀도 — 테이블 안(sm)에서는 세로 여백을 줄인다. */
  size?: "default" | "sm";
  className?: string;
};

/**
 * 빈 상태 표준(design.md §Copy): 좌측 정렬, 한 문장 + 행동 하나. dashed border·가운데 정렬·
 * 아이콘-위-제목 타일을 쓰지 않는다(M17). DataTable은 `emptyState` prop으로 같은 컴포넌트를
 * table frame 안에 렌더한다.
 */
export function createEmptyFilter({
  cn = merge,
  classes = {},
  separateLabel = false,
}: {
  cn?: typeof merge;
  classes?: {
    frame?: string;
    title?: string;
    icon?: string;
    description?: string;
    caption?: string;
    hint?: string;
  };
  separateLabel?: boolean;
}) {
  function EmptyState({
    icon,
    title,
    description,
    action,
    framed = false,
    size = "default",
    className,
  }: EmptyStateProps) {
    return (
      <div
        className={cn(
          "flex flex-col items-start gap-1 text-left",
          size === "default" ? "py-6" : "py-4",
          framed && (classes.frame ?? "rounded-panel border border-border px-4"),
          className,
        )}
        data-slot="empty-state"
      >
        <div
          className={
            classes.title ?? "flex items-center gap-2 text-sm font-medium text-text-primary"
          }
        >
          {icon ? (
            <span
              aria-hidden="true"
              className={classes.icon ?? "shrink-0 text-text-tertiary [&_svg]:size-4"}
            >
              {icon}
            </span>
          ) : null}
          <span>{title}</span>
        </div>
        {description ? (
          <p className={classes.description ?? "max-w-prose text-xs text-text-secondary"}>
            {description}
          </p>
        ) : null}
        {action ? <div className="mt-2 flex flex-wrap items-center gap-2">{action}</div> : null}
      </div>
    );
  }

  function FilterBar({ className, ...props }: React.ComponentProps<"div">) {
    return (
      <div
        className={cn("flex flex-wrap items-end gap-x-3 gap-y-2", className)}
        data-slot="filter-bar"
        {...props}
      />
    );
  }

  /**
   * 라벨 + 컨트롤 결합. 라벨은 12px/500 secondary. `htmlFor`를 주면 label이 컨트롤을 가리키고,
   * 생략하면 label이 컨트롤을 감싼다(native input/select에 적합).
   * `hint`는 컨트롤 아래 한 줄(형식 안내·disabled 사유 — 색만으로 알리지 않는다).
   */
  function FilterField({
    label,
    htmlFor,
    hint,
    className,
    children,
  }: {
    label: string;
    htmlFor?: string;
    /** 컨트롤 아래 한 줄 보조 문구(형식/사유). */
    hint?: React.ReactNode;
    className?: string;
    children: React.ReactNode;
  }) {
    if (separateLabel && htmlFor) {
      return (
        <div className={cn("flex min-w-0 flex-col gap-1", className)} data-slot="filter-field">
          <label
            className={classes.caption ?? "text-2xs leading-none font-medium text-text-secondary"}
            htmlFor={htmlFor}
          >
            {label}
          </label>
          {children}
          {hint ? (
            <span className={classes.hint ?? "text-2xs text-text-tertiary"}>{hint}</span>
          ) : null}
        </div>
      );
    }
    return (
      <label
        className={cn("flex min-w-0 flex-col gap-1", className)}
        data-slot="filter-field"
        htmlFor={htmlFor}
      >
        <span
          className={classes.caption ?? "text-2xs leading-none font-medium text-text-secondary"}
        >
          {label}
        </span>
        {children}
        {hint ? (
          <span className={classes.hint ?? "text-2xs text-text-tertiary"}>{hint}</span>
        ) : null}
      </label>
    );
  }

  /** 툴바 우측 액션 묶음(적용/초기화 등) — FilterBar 안에서 컨트롤과 baseline을 맞춘다. */
  function FilterActions({ className, ...props }: React.ComponentProps<"div">) {
    return (
      <div
        className={cn("flex flex-wrap items-center gap-2 self-end", className)}
        data-slot="filter-actions"
        {...props}
      />
    );
  }

  return { EmptyState, FilterBar, FilterField, FilterActions };
}
export type { EmptyStateProps };
export const { EmptyState, FilterBar, FilterField, FilterActions } = createEmptyFilter({});

export function createEmptyMessage(base: string, cn = merge) {
  return function EmptyMessage({ children, className }: { children: React.ReactNode; className?: string }) {
    return <p className={cn(base, className)}>{children}</p>;
  };
}
