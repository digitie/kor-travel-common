// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2023 shadcn; 2026 Youn-sok Choi (digitie)
// Origin: shadcn-ui/ui@dd41d19e2f80ff6891951f7ced74c2c9a650b065 apps/v4/registry/bases/radix/ui/popover.tsx (MIT)
// Derived-From: shadcn/ui Radix Nova
// Modified: 2026-11-11 — 공통 패키지 경로·아이콘·표현 계약 연결; 2026-12-25 — 트리거 없이 열거나 빈 자리를 눌러 닫아도 초점을 연 자리로 되돌리고, backDismiss로 뒤로 가기에 닫힌다
"use client";

import * as React from "react"
import { useBackDismissRoot } from "./back-dismiss-root.js"
import { useDialogFocusReturn } from "./dialog-focus-return.js"
import { cn } from "./utils.js"
import { Popover as PopoverPrimitive } from "radix-ui"

/** 풍선과 그 단추를 잇는 값. 앱이 `PopoverContent`에 `id`를 주면 Radix의 `aria-controls`로는 단추를 찾지 못한다. */
const PopoverKey = React.createContext<string | undefined>(undefined)

type PopoverRootProps = React.ComponentProps<typeof PopoverPrimitive.Root>

function BackDismissPopover({ enabled, ...props }: PopoverRootProps & { enabled: boolean }) {
  return <PopoverPrimitive.Root data-slot="popover" {...useBackDismissRoot(props, enabled)} />
}

/**
 * `backDismiss`를 켜면 뒤로 가기로 이 풍선만 닫는다. 기본은 끔이다. 휴대폰에서만 켜려면 `backDismiss={mobile}`처럼
 * true나 false를 늘 준다. 열린 채 바꿔도 된다.
 */
function Popover({
  backDismiss,
  ...props
}: PopoverRootProps & { backDismiss?: boolean }) {
  const key = React.useId()
  return (
    <PopoverKey.Provider value={key}>
      {backDismiss === undefined
        ? <PopoverPrimitive.Root data-slot="popover" {...props} />
        : <BackDismissPopover enabled={backDismiss} {...props} />}
    </PopoverKey.Provider>
  )
}

function PopoverTrigger({
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Trigger>) {
  return <PopoverPrimitive.Trigger data-slot="popover-trigger" data-popover={React.useContext(PopoverKey)} {...props} />
}

function PopoverContent({
  className,
  align = "center",
  sideOffset = 4,
  onOpenAutoFocus,
  onCloseAutoFocus,
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Content>) {
  const key = React.useContext(PopoverKey)
  // 다른 곳을 눌러 그곳이 초점을 받았으면 옮기지 않는다.
  const focus = useDialogFocusReturn({ trigger: () => key ? document.querySelector<HTMLElement>(`[data-popover="${CSS.escape(key)}"]`) : null, onOpenAutoFocus, onCloseAutoFocus })
  return (
    <PopoverPrimitive.Portal>
      <PopoverPrimitive.Content
        data-slot="popover-content"
        align={align}
        sideOffset={sideOffset}
        className={cn(
          "z-50 flex w-72 origin-(--radix-popover-content-transform-origin) flex-col gap-2.5 rounded-lg bg-popover p-2.5 text-sm text-popover-foreground shadow-md ring-1 ring-foreground/10 outline-hidden duration-100 data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95",
          className
        )}
        {...props}
        {...focus}
      />
    </PopoverPrimitive.Portal>
  )
}

function PopoverAnchor({
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Anchor>) {
  return <PopoverPrimitive.Anchor data-slot="popover-anchor" {...props} />
}

function PopoverHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="popover-header"
      className={cn("flex flex-col gap-0.5 text-sm", className)}
      {...props}
    />
  )
}

function PopoverTitle({ className, ...props }: React.ComponentProps<"h2">) {
  return (
    <div
      data-slot="popover-title"
      className={cn("font-medium", className)}
      {...props}
    />
  )
}

function PopoverDescription({
  className,
  ...props
}: React.ComponentProps<"p">) {
  return (
    <p
      data-slot="popover-description"
      className={cn("text-muted-foreground", className)}
      {...props}
    />
  )
}

export {
  Popover,
  PopoverAnchor,
  PopoverContent,
  PopoverDescription,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
}
