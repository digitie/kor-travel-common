// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2023 shadcn; 2026 Youn-sok Choi (digitie)
// Origin: shadcn-ui/ui@dd41d19e2f80ff6891951f7ced74c2c9a650b065 apps/v4/registry/bases/radix/ui/native-select.tsx (MIT)
// Derived-From: shadcn/ui Radix Nova
// Modified: 2026-11-11 — 공통 패키지 경로·아이콘·표현 계약 연결; 2026-11-23 — focus를 UX-G9.1 outline 2px·offset 2px 하나로(ring·border 변화·outline-none 제거); 2026-12-25 — 저장하는 동안 막고, React가 붙기 전에 고른 값을 살린다
"use client";

import { ChevronDownIcon } from "lucide-react";
import {  } from "lucide-react";
// SPDX-License-Identifier: MIT
// Origin: https://ui.shadcn.com/r/styles/radix-nova/native-select.json
// Modified: 2026-11-11 — 패키지 내부 import 경로로 변경
import * as React from "react"
import { cn } from "./utils.js"
import { useTypedBeforeReady } from "./typed-before-ready.js"
import { blockEvent, blockKeys, pendingProps } from "./pending.js"


/** 창을 먼저 띄우는 휴대폰에서 골라도 앱에 알리지 않는다. React가 원래 값으로 되돌린다. */
function ignore() {}

type NativeSelectProps = Omit<React.ComponentProps<"select">, "size"> & {
  size?: "sm" | "default"
  /** 고른 값을 저장하는 동안 참. 바꿀 수 없고 초점은 남는다. `value`로 값을 정하는 칸에 쓴다. */
  loading?: boolean
}

function NativeSelect({
  className,
  size = "default",
  loading = false,
  ref,
  ...props
}: NativeSelectProps) {
  const field = React.useRef<HTMLSelectElement>(null)
  React.useImperativeHandle(ref, () => field.current as HTMLSelectElement, [])
  useTypedBeforeReady(field, props.value, loading ? undefined : props.onChange)
  return (
    <div
      className={cn(
        "group/native-select relative w-fit has-[select:disabled]:opacity-50",
        className
      )}
      data-slot="native-select-wrapper"
      data-size={size}
    >
      <select
        ref={field}
        data-slot="native-select"
        data-size={size}
        className="h-[max(--spacing(8),1.5em+--spacing(2.5))] pointer-coarse:min-h-11 w-full min-w-0 appearance-none rounded-lg border border-input bg-transparent py-1 pr-8 pl-2.5 text-sm transition-[color,background-color,border-color] select-none selection:bg-primary selection:text-primary-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus disabled:pointer-events-none disabled:cursor-not-allowed aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 data-[size=sm]:h-[max(--spacing(7),1.5em+--spacing(1.5))] data-[size=sm]:rounded-[min(var(--radius-md),10px)] data-[size=sm]:py-0.5 dark:bg-input/30 dark:hover:bg-input/50 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40 aria-busy:cursor-progress"
        {...props}
        {...pendingProps(loading)}
        {...(loading && { onMouseDownCapture: blockEvent, onKeyDownCapture: blockKeys, onChange: ignore })}
      />
      <ChevronDownIcon





        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-muted-foreground select-none"
        aria-hidden="true"
        data-slot="native-select-icon"
      />
    </div>
  )
}

function NativeSelectOption({
  className,
  ...props
}: React.ComponentProps<"option">) {
  return (
    <option
      data-slot="native-select-option"
      className={cn("bg-[Canvas] text-[CanvasText]", className)}
      {...props}
    />
  )
}

function NativeSelectOptGroup({
  className,
  ...props
}: React.ComponentProps<"optgroup">) {
  return (
    <optgroup
      data-slot="native-select-optgroup"
      className={cn("bg-[Canvas] text-[CanvasText]", className)}
      {...props}
    />
  )
}

export { NativeSelect, NativeSelectOptGroup, NativeSelectOption }
