// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 서비스별 관리자 메뉴 색의 한 곳. 메뉴(rail·drawer)와 관리자 로그인이 함께 쓴다.
// 색 값은 @kor-travel/tokens의 `[data-kt-surface="rail"][data-kt-service]`에만 있다.

/**
 * rail·drawer의 브랜드 색 어두운 면(Concierge 방식). 앱은 `--kt-rail-*`로 값을 바꿀 수 있고, 지정하지 않으면
 * 각 앱의 `--kt-brand` 색상(hue)에서 밝기를 고정해 만든다. 안쪽 부품은 기존 `kt-` 토큰을 그대로 쓰도록
 * 이 영역에서만 표면·글자·테두리·포커스 토큰을 다시 정의하고 `data-kt-surface`로 shadcn alias도 다시 계산한다.
 * 계산 근거는 docs/architecture/shared-admin-settings.md와 docs/evidence/t223/rail-contrast.md.
 * Tailwind가 소비자 빌드에서 찾을 수 있도록 완전한 문자열 리터럴로 둔다.
 */
export const ADMIN_RAIL_TONE_CLASS = [
  "[--_kt-rail-bg:var(--kt-rail-bg,oklch(from_var(--kt-brand)_0.29_calc(c*0.6)_h))]",
  "[--_kt-rail-fg:var(--kt-rail-fg,oklch(from_var(--kt-brand)_0.97_0.015_h))]",
  "[--_kt-rail-muted:var(--kt-rail-muted,oklch(from_var(--kt-brand)_0.84_calc(c*0.4)_h))]",
  "[--_kt-rail-hover:var(--kt-rail-hover,oklch(from_var(--kt-brand)_0.36_calc(c*0.6)_h))]",
  "[--_kt-rail-press:var(--kt-rail-press,oklch(from_var(--kt-brand)_0.4_calc(c*0.6)_h))]",
  "[--_kt-rail-active-bg:var(--kt-rail-active-bg,oklch(from_var(--kt-brand)_0.95_0.035_h))]",
  "[--_kt-rail-active-fg:var(--kt-rail-active-fg,oklch(from_var(--kt-brand)_0.3_calc(c*0.7)_h))]",
  "[--_kt-rail-border:var(--kt-rail-border,oklch(from_var(--kt-brand)_0.38_calc(c*0.5)_h))]",
  "[--_kt-rail-focus:var(--kt-rail-focus,oklch(from_var(--kt-brand)_0.86_calc(c*0.6)_h))]",
  "[--_kt-rail-disabled:var(--kt-rail-disabled,oklch(from_var(--kt-brand)_0.66_calc(c*0.3)_h))]",
  "[--kt-surface-page:var(--_kt-rail-bg)] [--kt-surface-card:var(--_kt-rail-bg)] [--kt-surface-subtle:var(--_kt-rail-hover)] [--kt-surface-muted:var(--_kt-rail-press)]",
  "[--kt-text-primary:var(--_kt-rail-fg)] [--kt-text-strong:var(--_kt-rail-fg)] [--kt-text-secondary:var(--_kt-rail-muted)]",
  "[--kt-text-tertiary:var(--_kt-rail-muted)] [--kt-icon:var(--kt-rail-icon,var(--_kt-rail-muted))] [--kt-text-disabled:var(--_kt-rail-disabled)]",
  "[--kt-border:var(--_kt-rail-border)] [--kt-control-line:var(--_kt-rail-muted)] [--kt-focus:var(--_kt-rail-focus)] [--kt-brand-tint:var(--_kt-rail-active-bg)]",
  "[--kt-destructive:var(--kt-rail-destructive,oklch(0.82_0.11_25))] [--kt-destructive-tint:var(--kt-rail-destructive-tint,oklch(0.4_0.12_25))]",
  "[--_kt-rail-danger-fg:var(--kt-rail-destructive-foreground,var(--_kt-rail-bg))]",
  "[&_[data-slot=button][data-variant=destructive]]:bg-kt-destructive-tint",
  "[&_[data-slot=button][data-variant=destructive-solid]]:text-(color:--_kt-rail-danger-fg)",
  "[&_[data-slot=button][data-variant=destructive-solid]:hover:not(:active)]:bg-[var(--kt-rail-destructive-hover,var(--kt-destructive))]",
  "[&_[data-slot=button][data-variant=destructive-solid]:active]:bg-[var(--kt-rail-destructive-active,var(--kt-destructive))]",
  "[&_[data-slot=app-menu-icon]]:text-[color:var(--kt-rail-icon,currentColor)]",
  "[&_[aria-current=page]_[data-slot=app-menu-icon]]:text-inherit",
  "[&_[data-slot=app-menu-item]>:not([aria-current]):active]:bg-kt-surface-muted",
  "bg-kt-surface-card text-kt-text-primary",
  // 선택 항목은 밝은 알약(tint·solid 공통)으로 바꾸고 왼쪽 막대는 숨긴다.
  "[&_[data-slot=app-menu-link][aria-current=page]]:bg-(--_kt-rail-active-bg) [&_[data-slot=app-menu-link][aria-current=page]]:text-(--_kt-rail-active-fg) [&_[data-slot=app-menu-link][aria-current=page]]:before:hidden",
].join(" ");

/** 밝은 화면에 놓는 메뉴 색 단추. `adminRailSurface()`와 함께 쓴다. 투명 테두리는 강제 색상 모드에서 보인다. */
export const ADMIN_RAIL_BUTTON_CLASS =
  "border border-transparent bg-(--kt-rail-bg) text-(--kt-rail-fg) hover:bg-(--kt-rail-hover) active:bg-(--kt-rail-press)";

export type AdminRailService = "map" | "pinvi-admin" | "geo" | "weather" | "transport" | "forest" | "concierge" | "manager";

/** 메뉴 색을 쓰는 면에 붙이는 속성. 토큰이 이 두 속성으로 서비스 색을 고른다. */
export function adminRailSurface(service?: AdminRailService) {
  return { "data-kt-surface": "rail", "data-kt-service": service } as const;
}
