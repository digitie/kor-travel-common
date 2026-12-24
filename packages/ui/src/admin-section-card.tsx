// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@db8d46616f68b1ab316173057ad1555f0006d8ed packages/kor-travel-map-admin/frontend/src/components/section-card.tsx (GPL-3.0-or-later)
// Derived-From: SectionCard
// Modified: 2026-12-16 — 제목 단계와 영역 이름을 지원하고 카드 너비에 따라 동작 버튼을 배치한다.
import type { ReactNode } from "react";
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "./card.js";
import { cn } from "./utils.js";

export type AdminSectionCardProps = {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  footer?: ReactNode;
  size?: "default" | "sm";
  headingLevel?: 1 | 2 | 3 | 4 | 5 | 6;
  /** 독립적으로 탐색할 영역에만 이름을 지정한다. */
  ariaLabel?: string;
  className?: string;
  titleClassName?: string;
  descriptionClassName?: string;
  contentClassName?: string;
  children: ReactNode;
};

/** 관리 화면의 섹션 제목과 본문을 한 카드에 배치한다. */
export function AdminSectionCard({
  title, description, actions, footer, size = "sm", headingLevel = 2, ariaLabel,
  className, titleClassName, descriptionClassName, contentClassName, children,
}: AdminSectionCardProps) {
  const label = ariaLabel?.trim() || undefined;
  return (
    <Card size={size} className={cn("@container/section min-w-0", className)}
      role={label ? "region" : undefined} aria-label={label}>
      <CardHeader className={cn(
        "min-w-0 grid-cols-1 gap-x-3 gap-y-1 border-b border-kt-border has-data-[slot=card-action]:grid-cols-1",
        "@[22.5rem]/section:has-data-[slot=card-action]:grid-cols-[minmax(0,1fr)_fit-content(45%)]",
        !description && "items-center",
      )}>
        <CardTitle role="heading" aria-level={headingLevel} className={cn(
          "text-[length:var(--text-kt-md)] group-data-[size=sm]/card:text-[length:var(--text-kt-md)]",
          "min-w-0 text-balance leading-snug font-semibold tracking-tight break-keep wrap-anywhere",
          titleClassName,
        )}>
          {title}
        </CardTitle>
        {description ? (
          <CardDescription className={cn(
            "min-w-0 text-pretty text-[length:var(--text-kt-xs)] leading-relaxed break-keep wrap-anywhere",
            descriptionClassName,
          )}>
            {description}
          </CardDescription>
        ) : null}
        {actions ? (
          <CardAction className={cn(
            "col-start-1 row-span-1 row-start-auto mt-1.5 flex min-w-0 max-w-full flex-col items-start justify-self-stretch gap-2",
            "@[22.5rem]/section:flex-row @[22.5rem]/section:flex-wrap @[22.5rem]/section:items-center",
            "@[22.5rem]/section:col-start-2 @[22.5rem]/section:row-start-1 @[22.5rem]/section:mt-0 @[22.5rem]/section:justify-end @[22.5rem]/section:self-center",
            description && "@[22.5rem]/section:row-span-2",
            "[&>.flex]:flex-wrap @max-[22.5rem]/section:[&>.flex]:flex-col @max-[22.5rem]/section:[&>.flex]:items-start",
            "*:max-w-full [&_:is(button,a)]:min-h-fit max-md:[&_:is(button,a)]:h-auto max-md:[&_:is(button,a)]:min-h-11 pointer-coarse:[&_:is(button,a)]:h-auto pointer-coarse:[&_:is(button,a)]:min-h-11 [&_:is(button,a)]:max-w-full [&_:is(button,a)]:wrap-anywhere [&_:is(button,a)]:whitespace-normal",
            "[&_:is(button,a):focus-visible]:outline-2 [&_:is(button,a):focus-visible]:outline-offset-2 [&_:is(button,a):focus-visible]:outline-kt-focus",
          )}>
            {actions}
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className={cn("min-w-0 space-y-4", contentClassName)}>{children}</CardContent>
      {footer ? <CardFooter className="border-kt-border">{footer}</CardFooter> : null}
    </Card>
  );
}
