// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2023 shadcn; 2026 Youn-sok Choi (digitie)
// Origin: shadcn-ui/ui@dd41d19e2f80ff6891951f7ced74c2c9a650b065 apps/v4/registry/bases/radix/ui/button.tsx (MIT)
// Derived-From: shadcn/ui Radix Nova
// Modified: 2026-11-11 — 서버 호출 가능한 순수 CVA 정의로 분리; 2026-11-19 — focus를 UX-G9.1 outline 2px·offset 2px로(반투명 ring·outline-none 제거); 2026-12-04 — outline·ghost에 aria-pressed 눌림 스타일(primary 2px 테두리·accent 배경·글자, hover, forced-colors)

import { cva } from "class-variance-authority";

/**
 * outline·ghost 토글(aria-pressed="true")의 켜짐 표시. 색만으로 구분하지 않도록 inset 1px를 더해
 * 테두리가 2px로 보인다(layout 변화 없음). hover는 지도 종류 필터처럼 brand-hover로 바뀐다.
 * forced-colors에서는 시스템 Highlight로 칠하고(그대로 두면 켜짐 배경이 사라진다) 포커스 outline은 CanvasText다.
 * aria-pressed="mixed"는 꾸미지 않는다.
 */
const pressed = [
  "aria-pressed:border-primary aria-pressed:bg-accent aria-pressed:text-accent-foreground aria-pressed:shadow-[inset_0_0_0_1px_var(--primary)]",
  "aria-pressed:hover:border-kt-brand-hover aria-pressed:hover:text-kt-brand-hover aria-pressed:hover:shadow-[inset_0_0_0_1px_var(--kt-brand-hover)]",
  "dark:aria-pressed:border-primary dark:aria-pressed:bg-accent dark:aria-pressed:hover:border-kt-brand-hover",
  "forced-colors:aria-pressed:forced-color-adjust-none forced-colors:aria-pressed:border-[color:Highlight]! forced-colors:aria-pressed:bg-[color:Highlight]! forced-colors:aria-pressed:text-[color:HighlightText]! forced-colors:aria-pressed:shadow-none!",
  // forced-color-adjust: none은 포커스 outline 색도 고정하므로(--kt-focus는 검은 Canvas에서 3:1 미만) 시스템 색으로 되돌린다.
  "forced-colors:aria-pressed:focus-visible:outline-[color:CanvasText]!",
].join(" ");

/** 손가락으로 누르는 화면은 폭과 크기 변형에 상관없이 44px 이상이다. 마우스 화면의 촘촘한 높이는 그대로다. */
const touch = "pointer-coarse:min-h-11 pointer-coarse:min-w-11";

export const buttonVariants = cva(
  touch + " group/button inline-flex shrink-0 items-center justify-center rounded-lg border border-transparent bg-clip-padding text-sm font-medium whitespace-nowrap transition-[color,background-color,border-color,opacity,translate] select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus active:not-aria-[haspopup]:translate-y-px disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/80",
        outline:
          "border-border bg-background hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground dark:border-input dark:bg-input/30 dark:hover:bg-input/50 " + pressed,
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-[color-mix(in_oklch,var(--secondary),var(--foreground)_5%)] aria-expanded:bg-secondary aria-expanded:text-secondary-foreground",
        ghost:
          "hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground dark:hover:bg-muted/50 " + pressed,
        destructive:
          "bg-destructive/10 text-destructive hover:bg-destructive/20 dark:bg-destructive/20 dark:hover:bg-destructive/30",
        "destructive-solid": "bg-destructive text-white hover:bg-destructive/90",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default:
          "h-[max(--spacing(8),1.5em+--spacing(1))] gap-1.5 px-2.5 has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2",
        xs: "h-[max(--spacing(6),1.5em+--spacing(1))] gap-1 rounded-[min(var(--radius-md),10px)] px-2 text-xs in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3",
        sm: "h-[max(--spacing(7),1.5em+--spacing(1))] gap-1 rounded-[min(var(--radius-md),12px)] px-2.5 text-[0.8rem] in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3.5",
        lg: "h-[max(--spacing(9),1.5em+--spacing(1))] gap-1.5 px-2.5 has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2",
        icon: "size-8",
        "icon-xs":
          "size-6 rounded-[min(var(--radius-md),10px)] in-data-[slot=button-group]:rounded-lg [&_svg:not([class*='size-'])]:size-3",
        "icon-sm":
          "size-7 rounded-[min(var(--radius-md),12px)] in-data-[slot=button-group]:rounded-lg",
        "icon-lg": "size-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)
