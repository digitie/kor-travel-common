// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2023 shadcn; 2026 Youn-sok Choi (digitie)
// Origin: shadcn-ui/ui@dd41d19e2f80ff6891951f7ced74c2c9a650b065 apps/v4/registry/bases/radix/ui/badge.tsx (MIT)
// Derived-From: shadcn/ui Radix Nova
// Modified: 2026-11-11 — 서버 호출 가능한 순수 CVA 정의로 분리; 2026-11-23 — focus를 UX-G9.1 outline 2px·offset 2px 하나로(ring·border 변화·outline-none 제거); 2026-12-18 — 상태 variant(success·warning·info·neutral·destructive-tint, 불투명 tint)와 size(sm·md) 추가; 2026-12-26 — 글자만 키워도 잘리지 않는 높이

import { cva } from "class-variance-authority";

export const badgeVariants = cva(
  "group/badge inline-flex w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-4xl border border-transparent font-medium whitespace-nowrap transition-[color,background-color,border-color] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground [a]:hover:bg-primary/80",
        secondary:
          "bg-secondary text-secondary-foreground [a]:hover:bg-secondary/80",
        destructive:
          "bg-destructive/10 text-destructive dark:bg-destructive/20 [a]:hover:bg-destructive/20",
        outline:
          "border-border text-foreground [a]:hover:bg-muted [a]:hover:text-muted-foreground",
        ghost:
          "hover:bg-muted hover:text-muted-foreground dark:hover:bg-muted/50",
        link: "text-primary underline-offset-4 hover:underline",
        // 상태 배지. 배경은 불투명 tint 토큰이라 지도·이미지 위에서도 대비가 바뀌지 않는다.
        success: "bg-kt-success-tint text-kt-success [a]:hover:border-kt-success",
        warning: "bg-kt-warning-tint text-kt-warning [a]:hover:border-kt-warning",
        info: "bg-kt-info-tint text-kt-info [a]:hover:border-kt-info",
        neutral: "bg-muted text-muted-foreground [a]:hover:bg-muted/80",
        /** `destructive`의 불투명 tint판(반투명 배경을 쓸 수 없는 겹침 표면). */
        "destructive-tint": "bg-kt-destructive-tint text-destructive [a]:hover:border-destructive",
      },
      size: {
        /** 기본. 기존 `Badge`와 같은 20px 높이. */
        sm: "h-[max(--spacing(5),1.5em-1px)] px-2 py-0.5 text-xs",
        /** 표 행·목록 밀도용 24px 높이(관리 화면 상태 열). */
        md: "h-[max(--spacing(6),1.5em-1px)] px-2 text-xs leading-none tabular-nums",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "sm",
    },
  }
)
