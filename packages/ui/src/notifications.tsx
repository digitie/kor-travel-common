// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@49547bc36a2c96dc034d8664dc54f65c3c661e25 packages/kor-travel-weather-admin/frontend/components/ui/sonner.tsx
// Modified: 2026-12-14 — 알림 렌더러와 테마·아이콘·기본값을 분리했다.
"use client";

import type { CSSProperties, ReactNode } from "react";
import { CircleCheckIcon, InfoIcon, TriangleAlertIcon, OctagonXIcon, Loader2Icon } from "lucide-react";

const TOAST_CLASS_NAMES = {
  toast:
    "text-xs! gap-2! shadow-elevated! focus-visible:shadow-elevated! focus-visible:outline-2! focus-visible:outline-offset-2 focus-visible:outline-focus!",
  title: "font-medium text-text-primary",
  description: "text-text-secondary!",
  content: "min-w-0",
  icon: "shrink-0",
  success: "[&_[data-icon]]:text-success",
  info: "[&_[data-icon]]:text-info",
  warning: "[&_[data-icon]]:text-warning",
  error: "[&_[data-icon]]:text-destructive",
  loading: "[&_[data-icon]]:text-text-secondary",
  actionButton:
    "rounded-control! bg-brand! font-medium text-brand-foreground! hover:bg-brand-hover! focus-visible:shadow-none! focus-visible:outline-2! focus-visible:outline-offset-2 focus-visible:outline-focus!",
  cancelButton:
    "rounded-control! bg-surface-subtle! font-medium text-text-primary! hover:bg-surface-muted! focus-visible:shadow-none! focus-visible:outline-2! focus-visible:outline-offset-2 focus-visible:outline-focus!",
  // 닫기 버튼은 조작 가능한 요소라 경계가 `border-input`(= `--control-line`)이다 — 장식용
  // `border-border`는 card 위에서 1.22:1로 WCAG 1.4.11(3:1) 미달이었다(design.md §Hairlines).
  closeButton:
    "border-input! bg-card! text-text-secondary! hover:border-input! hover:bg-surface-subtle! hover:text-text-primary! focus-visible:shadow-none! focus-visible:outline-2! focus-visible:outline-offset-2 focus-visible:outline-focus!",
}

const TOASTER_STYLE = {
  "--normal-bg": "var(--card)",
  "--normal-text": "var(--text-primary)",
  "--normal-border": "var(--border)",
  "--border-radius": "var(--radius-panel)",
} as CSSProperties


type Options = { classNames?: object };

/** Sonner에 의존하지 않고 사용하는 앱만 해당 렌더러에 값을 넘긴다. */
export function notificationProps<T extends Options>(toastOptions?: T) {
  return {
    className: "toaster group font-sans!",
    icons: {
      success: <CircleCheckIcon aria-hidden className="size-4" />,
      info: <InfoIcon aria-hidden className="size-4" />,
      warning: <TriangleAlertIcon aria-hidden className="size-4" />,
      error: <OctagonXIcon aria-hidden className="size-4" />,
      loading: <Loader2Icon aria-hidden className="size-4 animate-spin" />,
    } satisfies Record<string, ReactNode>,
    style: TOASTER_STYLE,
    toastOptions: {
      ...toastOptions,
      classNames: { ...TOAST_CLASS_NAMES, ...toastOptions?.classNames },
    },
  };
}
