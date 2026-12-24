// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components/copy-button.tsx (GPL-3.0-or-later)
// Derived-From: CopyButton
// Modified: 2026-12-14 — 복사 상태와 타이머를 공유하고 실패 시 안내를 앱에 위임한다
"use client";

import * as React from "react";
import { CheckIcon, CopyIcon } from "lucide-react";

import { cn } from "./utils.js";

type CopyButtonProps = {
  value: string;
  /** 접근성 이름·안내 문구에 쓰는 값 이름(예: "feature ID"). */
  label?: string;
  className?: string;
};

type CopyResult = "copied" | "unsupported" | "error";
export function useClipboardCopy(
  value: string,
  {
    duration = 1200,
    failureDuration = 0,
    requireSecure = true,
    onFailure,
  }: {
    duration?: number;
    failureDuration?: number;
    requireSecure?: boolean;
    onFailure?: (reason: "unsupported" | "error") => void;
  } = {},
) {
  const [state, setState] = React.useState<CopyResult | "idle">("idle");
  const resetTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const request = React.useRef(0);
  React.useEffect(
    () => () => {
      request.current++;
      if (resetTimer.current !== null) clearTimeout(resetTimer.current);
    },
    [],
  );
  async function copy() {
    const id = ++request.current;
    let result: CopyResult;
    try {
      if ((requireSecure && !window.isSecureContext) || !navigator.clipboard?.writeText)
        result = "unsupported";
      else {
        await navigator.clipboard.writeText(value);
        result = "copied";
      }
    } catch {
      result = "error";
    }
    if (id !== request.current) return;
    if (result !== "copied") {
      onFailure?.(result);
      if (!failureDuration) return;
    }
    setState(result);
    if (resetTimer.current !== null) clearTimeout(resetTimer.current);
    resetTimer.current = setTimeout(
      () => {
        resetTimer.current = null;
        setState("idle");
      },
      result === "copied" ? duration : failureDuration,
    );
  }
  return { state, copy, copied: state === "copied" };
}
export function createCopyButton(feedback: {
  info: (message: string) => void;
  error: (message: string) => void;
}) {
  return function CopyButton({ value, label = "값", className }: CopyButtonProps) {
    const { copied, copy } = useClipboardCopy(value, {
      onFailure(reason) {
        if (reason === "unsupported")
          feedback.info("자동 복사를 사용할 수 없습니다. 값을 직접 선택해 복사하세요.");
        else feedback.error("클립보드 복사에 실패했습니다. 값을 직접 선택해 복사하세요.");
      },
    });
    return (
      <button
        aria-label={`${label} 복사`}
        className={cn(
          "relative inline-flex size-6 shrink-0 items-center justify-center rounded-control text-text-secondary transition-[color,background-color] duration-fast ease-out",
          "before:absolute before:-inset-2 pointer-coarse:before:-inset-2.5",
          "hover:bg-surface-subtle hover:text-text-primary active:bg-surface-muted",
          "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus",
          "disabled:pointer-events-none disabled:text-text-disabled",
          "data-[state=copied]:text-success",
          className,
        )}
        data-state={copied ? "copied" : undefined}
        title={`${label} 복사`}
        type="button"
        onClick={() => void copy()}
      >
        {copied ? (
          <CheckIcon aria-hidden className="size-3.5" />
        ) : (
          <CopyIcon aria-hidden className="size-3.5" />
        )}
        <span aria-live="polite" className="sr-only">
          {copied ? "복사됨" : ""}
        </span>
      </button>
    );
  };
}
export type { CopyButtonProps };
