// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/admin/shared/RefreshButton.tsx
// Modified: 2026-12-17 — 진행 중에도 포커스를 유지하도록 disabled 대신 aria-disabled를 쓰고 공용 Button에 연결했다.
"use client";

import { RefreshCwIcon } from "lucide-react";
import type * as React from "react";

import { Button } from "./button.js";
import { cn } from "./utils.js";

export type RefreshButtonProps = Omit<React.ComponentProps<"button">, "children" | "onClick" | "type"> & {
  onClick: () => void;
  /** 다시 읽는 중이면 참. 누름을 무시하고 아이콘을 돌린다(움직임 줄이기 설정에서는 멈춘다). */
  busy?: boolean;
  /** 아이콘만 보인다. 이때 `label`이 접근성 이름이 된다. */
  iconOnly?: boolean;
  label?: string;
  size?: "default" | "sm";
};

/**
 * 새로고침 버튼 표준. 진행 중에는 `aria-busy`·`aria-disabled`로 알리고 누름을 무시한다.
 * `disabled`를 쓰면 키보드 포커스가 사라지므로 쓰지 않는다.
 */
export function RefreshButton({
  onClick,
  busy = false,
  iconOnly = false,
  label = "새로고침",
  size = "default",
  className,
  ...props
}: RefreshButtonProps) {
  const iconSize = size === "sm" ? "icon-sm" : "icon";
  return (
    <Button
      {...props}
      type="button"
      variant="outline"
      size={iconOnly ? iconSize : size}
      aria-label={iconOnly ? label : undefined}
      title={iconOnly ? label : props.title}
      aria-busy={busy || undefined}
      aria-disabled={busy || undefined}
      data-slot="refresh-button"
      data-busy={busy || undefined}
      onClick={() => {
        if (!busy) onClick();
      }}
      className={cn(busy && "cursor-progress", className)}
    >
      <RefreshCwIcon aria-hidden="true" data-icon={iconOnly ? undefined : "inline-start"}
        className={cn(busy && "animate-spin motion-reduce:animate-none")} />
      {iconOnly ? null : label}
    </Button>
  );
}
