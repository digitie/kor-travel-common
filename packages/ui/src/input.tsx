// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2023 shadcn; 2026 Youn-sok Choi (digitie)
// Origin: shadcn-ui/ui@dd41d19e2f80ff6891951f7ced74c2c9a650b065 apps/v4/registry/bases/radix/ui/input.tsx (MIT)
// Derived-From: shadcn/ui Radix Nova
// Modified: 2026-11-11 — 공통 패키지 경로·아이콘·표현 계약 연결; 2026-11-23 — focus를 UX-G9.1 outline 2px·offset 2px 하나로(ring·border 변화·outline-none 제거); 2026-12-25 — React가 붙기 전에 적은 글자를 살린다; 2026-12-30 — 관리자 입력 크기 추가
"use client";

import * as React from "react"
import { useTypedBeforeReady } from "./typed-before-ready.js"
import { cn } from "./utils.js"

function Input({ className, type, ref, ...props }: React.ComponentProps<"input">) {
  const field = React.useRef<HTMLInputElement>(null)
  React.useImperativeHandle(ref, () => field.current as HTMLInputElement, [])
  useTypedBeforeReady(field, type === "checkbox" || type === "radio" ? props.checked : props.value, props.onChange)
  return (
    <input
      ref={field}
      type={type}
      data-slot="input"
      className={cn(
        "h-[max(--spacing(8),1.5em+--spacing(2))] pointer-coarse:min-h-11 w-full min-w-0 rounded-lg border border-input bg-transparent px-2.5 py-1 text-base transition-[color,background-color,border-color] file:inline-flex file:h-6 file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus disabled:pointer-events-none disabled:cursor-not-allowed disabled:bg-input/50 disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 md:text-sm dark:bg-input/30 dark:disabled:bg-input/80 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40",
        className
      )}
      {...props}
    />
  )
}

export type AdminInputProps = Omit<React.ComponentProps<typeof Input>, "size"> & {
  size?: "default" | "sm"
}

/** 관리자 크기만 선택한다. 글자가 커지면 한 줄과 상하 여백·테두리가 들어가도록 높이를 늘린다. */
export function AdminInput({ size = "default", className, ...props }: AdminInputProps) {
  return (
    <Input
      data-size={size}
      className={cn(
        size === "sm"
          ? "h-[max(var(--kt-control-h-sm),1.5em+--spacing(2)+2px)] text-xs md:text-xs"
          : "h-[max(var(--kt-control-h),1.5em+--spacing(2)+2px)] text-sm",
        className
      )}
      {...props}
    />
  )
}

export { Input }
