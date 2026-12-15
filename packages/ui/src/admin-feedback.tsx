// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@ab6a2b21010b8e443e5d5e6f12f1fc9f7fc83204 packages/kor-travel-weather-admin/frontend/components/ui/button.tsx (GPL-3.0-or-later)
// Derived-From: 같은 디렉터리의 button-variants.ts, alert.tsx (PV-117)
// Modified: 2026-12-15 — 공통 버튼에 활성화 차단을 맡기고 관리자 표시와 알림 정책을 통합했다.
import { Loader2Icon } from "lucide-react";
import type { ComponentProps } from "react";

import { Alert } from "./alert.js";
import { Button } from "./button.js";
import { buttonVariants } from "./button-variants.js";
import { cn } from "./utils.js";

export { AlertAction, AlertDescription, AlertTitle } from "./alert.js";

// 서버 페이지에서도 링크 클래스를 계산하므로 이 모듈에는 클라이언트 경계를 두지 않는다.
// 설명을 가리키는 포인터와 포커스 윤곽은 유지하고 라벨만 흐리게 한다.
export const buttonInteractionClasses = "disabled:opacity-100 disabled:pointer-events-auto";

export function adminButtonVariants(options: Parameters<typeof buttonVariants>[0] = {}) {
  const { class: extra, className, ...variants } = options ?? {};
  return cn(buttonVariants(variants), buttonInteractionClasses, extra, className);
}

export type AdminButtonProps = ComponentProps<typeof Button>;

export function AdminButton({
  children, className, disabled, disabledReason, loading = false, title, asChild,
  "aria-disabled": ariaDisabled, "aria-busy": ariaBusy, ...props
}: AdminButtonProps) {
  return (
    <Button
      {...props}
      asChild={asChild}
      disabled={disabled}
      loading={loading}
      aria-disabled={loading || ariaDisabled}
      aria-busy={loading || ariaBusy}
      title={disabled && !loading ? disabledReason ?? title : title}
      className={cn(buttonInteractionClasses, "text-center", loading && "relative", className)}
    >
      {asChild ? children : (
        <>
          <span
            data-slot="button-label"
            className={cn(
              "inline-flex min-w-0 items-center justify-center gap-[inherit]",
              loading ? "opacity-0" : "group-disabled/button:opacity-55 group-aria-disabled/button:opacity-55",
            )}
          >
            {children}
          </span>
          {loading && (
            <span aria-hidden="true" data-slot="button-spinner"
              className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <Loader2Icon className="animate-spin motion-reduce:animate-none" />
            </span>
          )}
        </>
      )}
    </Button>
  );
}

export function AdminAlert({
  variant, role, "aria-live": live, ...props
}: ComponentProps<typeof Alert>) {
  const announcement = role ?? (variant === "destructive" ? "alert" : "status");
  return (
    <Alert
      data-variant={variant ?? "default"}
      variant={variant}
      role={announcement}
      aria-live={live ?? (announcement === "alert" ? "assertive" : "polite")}
      {...props}
    />
  );
}

export function AlertActions({ className, ...props }: ComponentProps<"div">) {
  return (
    <div data-slot="alert-actions" className={cn("mt-3 flex flex-wrap items-center gap-2", className)} {...props} />
  );
}
