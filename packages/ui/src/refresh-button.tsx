// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/admin/shared/RefreshButton.tsx
// Modified: 2026-12-17 — 공용 Button의 loading 계약(포커스 유지·누름 차단)으로 진행 상태를 그리고 움직이지 않는 표시를 더했다.
"use client";

import { RefreshCwIcon } from "lucide-react";
import type * as React from "react";

import { Button } from "./button.js";
import { cn } from "./utils.js";

export type RefreshButtonProps = Omit<React.ComponentProps<"button">, "children" | "onClick" | "type" | "role"> & {
  onClick: () => void;
  /** 다시 읽는 중이면 참. Button `loading`과 같이 포커스를 유지한 채 누름을 막는다. */
  busy?: boolean;
  /** 아이콘만 보인다. 이때 `label`이 접근성 이름이 된다(호출부 `aria-label`이 우선). */
  iconOnly?: boolean;
  label?: string;
  /** 기본 `sm`(아이콘만이면 `icon-sm`). Geo 원본 기본값과 같다. */
  size?: "default" | "sm";
};

/**
 * 새로고침 버튼 표준. 루트 `data-slot`은 `refresh-button`이다(공용 Button의 `button`을 대신한다).
 * 진행 중에는 아이콘이 돈다. 진행 중에만 아이콘을 `data-slot="button-spinner"`로 감싸(평소는
 * `refresh-button-icon`, 스피너 선택자와 AI 검색 CSS에 잡히지 않게) tokens `base.css`의
 * 움직임 줄이기 예외(상태를 알리는 스피너는 유지, UX-G9.3)를 받는다. 정지 표시로 라벨(아이콘만이면
 * 아이콘)을 흐린다(UX-G9.2: 루트가 아니라 자식만). `data-busy`도 둔다.
 */
export function RefreshButton({
  onClick,
  busy = false,
  iconOnly = false,
  label = "새로고침",
  size = "sm",
  className,
  "aria-label": ariaLabel,
  ...props
}: RefreshButtonProps) {
  const iconSize = size === "sm" ? "icon-sm" : "icon";
  return (
    <Button
      {...props}
      type="button"
      variant="outline"
      size={iconOnly ? iconSize : size}
      loading={busy}
      aria-label={ariaLabel ?? (iconOnly ? label : undefined)}
      title={iconOnly ? (props.title ?? label) : props.title}
      data-slot="refresh-button"
      data-busy={busy || undefined}
      onClick={() => onClick()}
      className={cn(busy && "cursor-progress", className)}
    >
      <span aria-hidden="true" data-slot={busy ? "button-spinner" : "refresh-button-icon"} data-icon={iconOnly ? undefined : "inline-start"}
        className={cn("inline-flex", busy && iconOnly && "opacity-55")}>
        <RefreshCwIcon aria-hidden="true" className={cn(busy && "animate-spin")} />
      </span>
      {iconOnly ? null : (
        <span data-slot="refresh-button-label" className={cn(busy && "opacity-55")}>{label}</span>
      )}
    </Button>
  );
}
