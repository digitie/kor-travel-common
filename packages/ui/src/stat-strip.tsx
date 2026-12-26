// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components/stat-strip.tsx (GPL-3.0-or-later)
// Derived-From: StatStrip
// Modified: 2026-12-14 — 숫자 형식·링크·도움말과 반응형 표시를 주입한다; 2026-12-25 — 여러 줄로 나뉠 때의 여백과 선
import * as React from "react";
import { cn as merge } from "./utils.js";
type StatusTone = "success" | "warning" | "destructive" | "info" | "neutral";
type StatStripItem = {
  /** React key(생략 시 label). */
  key?: string;
  /** 무엇의 수인가 — 짧은 명사(`활성 Feature`, `열린 이슈`). */
  label: string;
  /** 숫자면 ko-KR 천 단위로, null/undefined면 `—`. ReactNode(예: `1.2 GB`)도 허용. */
  value: React.ReactNode | number | null | undefined;
  /** 값 뒤 단위(`건`, `%`) — 값보다 작은 활자. **값이 없으면(`—`) 단위도 함께 사라진다.** */
  unit?: string;
  /** 값 아래 한 줄(변화량·마지막 갱신·상태 문구). StatusBadge를 넣어도 된다. */
  caption?: React.ReactNode;
  /** 라벨 앞 상태 dot의 톤(선택). 값 자체는 항상 잉크색. */
  tone?: StatusTone;
  /** 라벨을 링크로(해당 목록 페이지). */
  href?: string;
  /** 이 항목만 로딩 중 — 값 자리에 `—`. */
  loading?: boolean;
  /** 라벨 옆 도움말. */
  help?: React.ReactNode;
  /** e2e 훅. */
  testId?: string;
};

type StatStripProps = {
  items: StatStripItem[];
  /** 전체 로딩 — 모든 값이 `—`(가짜 0 금지, M36). */
  isLoading?: boolean;
  /** 값 크기: `lg`는 대시보드 stat(30px), `default`는 패널 요약(20px). */
  size?: "default" | "lg";
  /** 컨테이너 없는 영역에서만 hairline 프레임을 켠다. 켜지 않으면 바깥 여백이 없으므로 `Card`에는 `CardContent` 안에 넣는다. */
  framed?: boolean;
  ariaLabel?: string;
  /** 열의 수처럼 격자를 바꾸는 class. 선은 칸 사이의 가운데에 있으므로 `gap-x-*`는 바꾸지 않는다. */
  className?: string;
};

const TONE_DOT: Record<StatusTone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  destructive: "bg-destructive",
  info: "bg-info",
  neutral: "bg-text-tertiary",
};

const GRID = "grid grid-cols-[repeat(auto-fit,minmax(7rem,1fr))] gap-x-8 gap-y-4 [&>*]:border-border";
/** 칸 사이(2rem)의 가운데에 선을 긋는다. 색은 칸의 테두리 색을 물려받는다. */
const ITEM = "relative before:absolute before:inset-y-0 before:-left-[calc(1rem+1px)] before:border-l before:border-inherit";
/** 줄 맨 앞의 선은 이 요소 밖에 있어 잘라 감춘다. 초점 테두리가 잘리지 않게 0.5rem은 남긴다. */
const OPEN = "[clip-path:inset(-100vmax_-100vmax_-100vmax_-0.5rem)]";
/** 테두리가 있으면 줄 맨 앞의 선이 테두리에 겹치므로 안쪽만 보인다. */
const FRAMED = "overflow-clip px-4";
const FRAME = "rounded-panel border border-border bg-card py-4";

/**
 * 줄이 몇 개로 나뉘든 줄 맨 앞의 글이 같은 자리에서 시작하고, 선은 옆 칸이 있는 곳에만 보인다. `classes.grid`나
 * `classes.item`을 넘기면 여백과 선을 앱이 맡는다. 선의 색만 바꾸려면 `classes.divider`를 넘긴다.
 */
export function createStatStrip({
  Link,
  HelpTip,
  formatCount,
  dots = TONE_DOT,
  classes = {},
  cn = merge,
}: {
  Link: React.ComponentType<{ href: string; className: string; children: React.ReactNode }>;
  HelpTip: React.ComponentType<{ label: string; children: React.ReactNode }>;
  cn?: typeof merge;
  classes?: {
    grid?: string;
    /** 칸 사이 선의 색. 자식에게 준다(예: `[&>*]:border-border`). */
    divider?: string;
    frame?: string;
    link?: string;
    item?: string;
    title?: string;
    label?: string;
    value?: string;
    loading?: string;
    number?: string;
    unit?: string;
    caption?: string;
  };
  dots?: typeof TONE_DOT;
  formatCount: (n: number | null, options?: { loading: boolean }) => React.ReactNode;
}) {
  const ownLayout = classes.grid !== undefined || classes.item !== undefined;

  function renderValue(value: StatStripItem["value"], loading: boolean): React.ReactNode {
    if (loading) return formatCount(null, { loading: true });
    if (value === null || value === undefined) return formatCount(null);
    if (typeof value === "number") return formatCount(value);
    return value;
  }

  /**
   * 값이 실제로 있는가. 없으면(로딩 중이든, 응답이 null이든) **단위를 함께 감춘다** —
   * `— 개`/`— 건`은 "0개"만큼이나 없는 값을 있는 것처럼 읽히게 만든다(M36 가짜 값 금지).
   * 단위는 값의 일부지 라벨의 일부가 아니다.
   */
  function hasValue(value: StatStripItem["value"], loading: boolean): boolean {
    return !loading && value !== null && value !== undefined;
  }

  /**
   * 타이포그래피 stat strip(design.md §Macrostructure dashboard · M25/M37) — 아이콘 타일·카드 그리드
   * 없이 숫자 + 라벨을 hairline으로만 구분한다. KPI 표기의 유일한 idiom: 홈·ops 요약이 모두 이걸 쓴다.
   */
  function StatStrip({
    items,
    isLoading = false,
    size = "default",
    framed = false,
    ariaLabel,
    className,
  }: StatStripProps) {
    return (
      <dl
        aria-busy={isLoading || undefined}
        aria-label={ariaLabel}
        className={cn(
          ownLayout
            ? (classes.grid ?? "grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-y-4 [&>*:not(:first-child)]:border-l [&>*:not(:first-child)]:border-border")
            : [GRID, classes.divider, framed ? FRAMED : OPEN],
          framed && (classes.frame ?? (ownLayout ? `${FRAME} px-2` : FRAME)),
          className,
        )}
        data-slot="stat-strip"
      >
        {items.map((item) => {
          const loading = isLoading || item.loading === true;
          const labelNode = item.href ? (
            <Link
              className={
                classes.link ??
                "relative block truncate rounded-control underline-offset-4 pointer-coarse:-mt-3 pointer-coarse:-mb-4 pointer-coarse:min-w-11 pointer-coarse:pt-3 pointer-coarse:pb-4 hover:text-text-primary hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
              }
              href={item.href}
            >
              {item.label}
            </Link>
          ) : (
            item.label
          );
          return (
            <div
              className={classes.item ?? (ownLayout ? "flex min-w-0 flex-col gap-1 px-4 first:pl-0" : `${ITEM} flex min-w-0 flex-col gap-1`)}
              data-testid={item.testId}
              key={item.key ?? item.label}
            >
              <dt
                className={
                  classes.title ??
                  "flex items-center gap-1.5 text-xs font-medium text-text-secondary"
                }
              >
                {item.tone ? (
                  <span
                    aria-hidden="true"
                    className={cn("size-1.5 shrink-0 rounded-full", dots[item.tone])}
                  />
                ) : null}
                {/* 링크를 `relative`로 띄워야 넓힌 자리가 아래 숫자에 가리지 않는다. 링크가 스스로 줄인다. 바깥에서 줄이면 초점 테두리가 잘린다. */}
                <span className={classes.label ?? (item.href && classes.link === undefined ? "min-w-0" : "truncate")}>{labelNode}</span>
                {item.help ? <HelpTip label={item.label}>{item.help}</HelpTip> : null}
              </dt>
              <dd className="flex min-w-0 flex-col gap-1">
                <span
                  aria-busy={loading || undefined}
                  className={cn(
                    classes.value ??
                      "flex items-baseline gap-1 font-semibold tabular-nums text-text-primary",
                    size === "lg" ? "text-2xl" : "text-lg",
                    loading && (classes.loading ?? "text-text-tertiary"),
                  )}
                >
                  <span className={classes.number ?? "truncate"}>
                    {renderValue(item.value, loading)}
                  </span>
                  {item.unit && hasValue(item.value, loading) ? (
                    <span className={classes.unit ?? "text-xs font-medium text-text-secondary"}>
                      {item.unit}
                    </span>
                  ) : null}
                </span>
                {item.caption ? (
                  <span className={classes.caption ?? "text-2xs text-text-secondary"}>
                    {item.caption}
                  </span>
                ) : null}
              </dd>
            </div>
          );
        })}
      </dl>
    );
  }

  return StatStrip;
}
export type { StatStripItem, StatStripProps };
