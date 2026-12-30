// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2023 shadcn; 2026 Youn-sok Choi (digitie)
// Origin: shadcn-ui/ui@dd41d19e2f80ff6891951f7ced74c2c9a650b065 apps/v4/registry/bases/radix/ui/dialog.tsx (MIT)
// Derived-From: shadcn/ui Radix Nova
// Modified: 2026-11-11 — 공통 경로·아이콘 연결; 2026-11-12 — viewport 스크롤·반응형 폭·overlay 전달·표현 opt-in; 2026-11-23 — 닫기 버튼 자리만큼 제목 오른쪽 여백·긴 제목 줄바꿈; 2026-11-24 — grid 칸을 minmax(0,1fr)로 묶어 넓은 자식이 모달을 넓히지 않게; 2026-12-22 — 뒤로 가기 닫기 opt-in; 2026-12-30 — 첫 배경 클릭 보완
"use client";

import { XIcon } from "lucide-react";
// SPDX-License-Identifier: MIT
// Origin: https://ui.shadcn.com/r/styles/radix-nova/dialog.json
// Modified: 2026-11-11 — 패키지 내부 import 경로로 변경

import * as React from "react"
import { cn } from "./utils.js"
import { useCoveredEscape } from "./dialog-escape.js"
import { Dialog as DialogPrimitive } from "radix-ui"

import { useBackDismissRoot } from "./back-dismiss-root.js"
import { Button } from "./button.js"

const dialogSizeClasses = {
  sm: "max-w-xs",
  md: "max-w-sm",
  lg: "max-w-3xl",
  xl: "max-w-5xl",
  "2xl": "max-w-7xl",
  full: "max-w-none",
} as const

// 닫기 버튼(top-2 right-2, 28px)이 차지하는 오른쪽 36px에서 본문 여백 16px을 뺀 20px + 간격 8px을
// 제목이 비워 둔다. DialogContent가 버튼을 그릴 때만 켜지고, 제목 자신의 클래스라 소비자 `pr-*`가 이긴다.
const DialogCloseSpaceContext = React.createContext(false)

type DialogRootProps = React.ComponentProps<typeof DialogPrimitive.Root>

const BackDismissChange = React.createContext<DialogRootProps["onOpenChange"]>(undefined)

function BackDismissDialog(props: DialogRootProps) {
  const root = useBackDismissRoot(props)
  return <BackDismissChange value={root.onOpenChange}><DialogPrimitive.Root data-slot="dialog" {...root} /></BackDismissChange>
}

/** `backDismiss`를 켜면 뒤로 가기로 이 창만 닫는다. 기본은 끔이고 마운트한 뒤 바꾸지 않는다. */
function Dialog({
  backDismiss = false,
  ...props
}: DialogRootProps & { backDismiss?: boolean }) {
  return backDismiss ? <BackDismissDialog {...props} /> : (
    <BackDismissChange value={undefined}><DialogPrimitive.Root data-slot="dialog" {...props} /></BackDismissChange>
  )
}

function DialogTrigger({
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Trigger>) {
  return <DialogPrimitive.Trigger data-slot="dialog-trigger" {...props} />
}

function DialogPortal({
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Portal>) {
  return <DialogPrimitive.Portal data-slot="dialog-portal" {...props} />
}

function DialogClose({
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Close>) {
  return <DialogPrimitive.Close data-slot="dialog-close" {...props} />
}

function DialogOverlay({
  className,
  unstyled = false,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Overlay> & { unstyled?: boolean }) {
  return (
    <DialogPrimitive.Overlay
      data-slot="dialog-overlay"
      className={cn(
        !unstyled && "fixed inset-0 isolate z-50 bg-black/10 duration-100 supports-backdrop-filter:backdrop-blur-xs data-open:animate-in data-open:fade-in-0 data-closed:animate-out data-closed:fade-out-0",
        className
      )}
      {...props}
    />
  )
}

// Radix 1.2.1은 여는 입력으로 곧바로 닫히지 않게 다음 차례부터 pointerdown을 듣는다.
// 그 전에 새 배경 자체에서 시작하고 끝난 클릭만 보완한다. 취소·우클릭·내용에서 시작한 드래그는 제외한다.
function OpeningOverlay({ onPointerDown, onPointerCancel, onClick, ...props }: React.ComponentProps<typeof DialogOverlay>) {
  const change = React.useContext(BackDismissChange)
  const opening = React.useRef(true)
  const pressed = React.useRef(false)
  React.useEffect(() => {
    const timer = setTimeout(() => { opening.current = false }, 0)
    return () => clearTimeout(timer)
  }, [])
  return <DialogOverlay {...props}
    onPointerDown={event => {
      onPointerDown?.(event)
      pressed.current = opening.current && event.target === event.currentTarget &&
        event.button === 0 && !event.ctrlKey && !event.defaultPrevented
    }}
    onPointerCancel={event => { pressed.current = false; onPointerCancel?.(event) }}
    onClick={event => {
      const dismiss = pressed.current
      pressed.current = false
      onClick?.(event)
      if (dismiss && event.target === event.currentTarget && !event.defaultPrevented &&
          event.currentTarget.dataset.state === "open") change?.(false)
    }}
  />
}

// grid 칸을 minmax(0,1fr)로 묶는다. 암시적 auto 칸은 자식의 min-content(넓은 표·고정 폭 입력)만큼
// 커져 좁은 화면에서 모달 폭을 넘는다. 묶으면 자식은 모달 폭에 맞고, 넓은 표는 Table 컨테이너
// (overflow-x-auto)가 자체 가로 스크롤을 맡는다. 같은 variant의 소비자 grid-cols-*가 대체한다.
function DialogContent({
  className,
  overlayProps,
  unstyled = false,
  children,
  showCloseButton = true,
  size = "md",
  ref,
  onEscapeKeyDown,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Content> & {
  overlayProps?: React.ComponentProps<typeof DialogPrimitive.Overlay> & { "data-testid"?: string }
  unstyled?: boolean
  size?: "sm" | "md" | "lg" | "xl" | "2xl" | "full"
  showCloseButton?: boolean
}) {
  const escape = useCoveredEscape(ref, onEscapeKeyDown)
  const change = React.useContext(BackDismissChange)
  // 바깥 입력을 앱이 직접 판정하면 Radix의 취소 가능한 이벤트에 맡긴다.
  const Overlay = change && !props.onPointerDownOutside && !props.onInteractOutside ? OpeningOverlay : DialogOverlay
  return (
    <DialogPortal>
      <Overlay {...overlayProps} unstyled={unstyled} />
      <DialogPrimitive.Content
        data-slot="dialog-content"
        className={cn(
          !unstyled && "fixed top-1/2 left-1/2 z-50 grid grid-cols-[minmax(0,1fr)] max-h-[calc(100dvh-2rem)] overflow-y-auto overscroll-contain w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 gap-4 rounded-xl bg-popover p-4 text-sm text-popover-foreground ring-1 ring-foreground/10 duration-100 outline-none data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95",
          !unstyled && dialogSizeClasses[size],
          className
        )}
        {...props}
        {...escape}
      >
        <DialogCloseSpaceContext.Provider value={!unstyled && showCloseButton}>
          {children}
        </DialogCloseSpaceContext.Provider>
        {showCloseButton && (
          <DialogPrimitive.Close data-slot="dialog-close" asChild>
            <Button
              variant="ghost"
              className="absolute top-2 right-2"
              size="icon-sm"
            >
              <XIcon





              />
              <span className="sr-only">닫기</span>
            </Button>
          </DialogPrimitive.Close>
        )}
      </DialogPrimitive.Content>
    </DialogPortal>
  )
}

function DialogHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="dialog-header"
      className={cn("flex flex-col gap-2", className)}
      {...props}
    />
  )
}

function DialogFooter({
  className,
  showCloseButton = false,
  children,
  ...props
}: React.ComponentProps<"div"> & {
  size?: "sm" | "md" | "lg" | "xl" | "2xl" | "full"
  showCloseButton?: boolean
}) {
  return (
    <div
      data-slot="dialog-footer"
      className={cn(
        "-mx-4 -mb-4 flex flex-col-reverse gap-2 rounded-b-xl border-t border-border bg-muted/50 p-4 sm:flex-row sm:justify-end",
        className
      )}
      {...props}
    >
      {children}
      {showCloseButton && (
        <DialogPrimitive.Close asChild>
          <Button variant="outline">닫기</Button>
        </DialogPrimitive.Close>
      )}
    </div>
  )
}

function DialogTitle({
  className,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Title>) {
  const reserveCloseSpace = React.useContext(DialogCloseSpaceContext)
  return (
    <DialogPrimitive.Title
      data-slot="dialog-title"
      className={cn(
        "cn-font-heading text-base leading-none font-medium break-keep wrap-anywhere",
        reserveCloseSpace && "pr-7",
        className
      )}
      {...props}
    />
  )
}

function DialogDescription({
  className,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Description>) {
  return (
    <DialogPrimitive.Description
      data-slot="dialog-description"
      className={cn(
        "text-sm break-keep wrap-anywhere text-muted-foreground *:[a]:underline *:[a]:underline-offset-3 *:[a]:hover:text-foreground",
        className
      )}
      {...props}
    />
  )
}

export {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogOverlay,
  DialogPortal,
  DialogTitle,
  DialogTrigger,
}
