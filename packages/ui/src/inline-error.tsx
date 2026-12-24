// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-docker-manager@917126a6adb019257562a85b41c2a00d0be30e06 frontend/src/components/InlineError.tsx (GPL-3.0-or-later)
// Modified: 2026-12-17 — 공용 Alert와 접힘 영역(details)으로 그리고 문구·제목 단계를 주입받는다.
import type * as React from "react";

import { Alert, AlertDescription, AlertTitle } from "./alert.js";
import type { HumanError } from "./human-error.js";
import { cn } from "./utils.js";

export type InlineErrorProps = Omit<React.ComponentProps<"div">, "children" | "title"> & {
  error: HumanError;
  /** 원문 접힘 영역의 열기 문구. */
  detailsLabel?: string;
  requestIdLabel?: string;
};

/**
 * 실패를 방금 누른 동작 옆에 보인다(모달·폼 안). 제목·안내와 요청 ID는 바로 보이고, 원문은
 * 접힌 영역에 남긴다. 토스트처럼 사라지지 않으므로 운영자가 원문을 복사할 수 있다.
 */
export function InlineError({
  error,
  detailsLabel = "자세히",
  requestIdLabel = "요청 ID",
  className,
  ...props
}: InlineErrorProps) {
  return (
    <Alert variant="destructive" className={cn("gap-1", className)} {...props} data-slot="inline-error">
      <AlertTitle>{error.title}</AlertTitle>
      <AlertDescription>
        <p>{error.hint}</p>
        {error.requestId ? (
          <p data-slot="inline-error-request-id" className="font-mono text-kt-2xs break-all">
            {requestIdLabel}: {error.requestId}
          </p>
        ) : null}
        {error.raw ? (
          <details data-slot="inline-error-raw" className="mt-1">
            <summary className="inline-flex min-h-kt-control-sm max-md:min-h-11 pointer-coarse:min-h-11 cursor-pointer items-center rounded-kt-control px-1 text-kt-xs font-medium underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus">
              {detailsLabel}
            </summary>
            <pre className="mt-1 max-h-48 overflow-auto rounded-kt-control border border-kt-border bg-kt-surface-subtle p-2 font-mono text-kt-2xs break-all whitespace-pre-wrap text-kt-text-primary">
              {error.raw}
            </pre>
          </details>
        ) : null}
      </AlertDescription>
    </Alert>
  );
}
