// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components/json-viewer.tsx (GPL-3.0-or-later)
// Derived-From: JsonViewer
// Modified: 2026-12-14 — 빈 값과 복사 가능 여부를 통합하고 앱의 표시 부품을 유지한다
import * as React from "react";
import { cn as merge } from "./utils.js";
type JsonViewerProps = {
  value: unknown;
  maxHeight?: "sm" | "md" | "lg";
  tone?: "default" | "destructive";
  /** true면 우상단에 복사 버튼. */
  copyable?: boolean;
  className?: string;
  "aria-label"?: string;
};

export function createJsonViewer({
  CopyButton,
  NULL_GLYPH,
  classes = {},
  cn = merge,
}: {
  CopyButton: React.ComponentType<{ value: string; label: string }>;
  NULL_GLYPH: string;
  cn?: typeof merge;
  classes?: { normal?: string; danger?: string; empty?: string };
}) {
  function stringify(value: unknown): string {
    if (value === null || value === undefined) return NULL_GLYPH;
    if (typeof value === "string") {
      try {
        return JSON.stringify(JSON.parse(value), null, 2);
      } catch {
        return value;
      }
    }
    try {
      return JSON.stringify(value, null, 2);
    } catch {
      return String(value);
    }
  }

  /**
   * JSON/raw payload 표시 표준 블록 — 그룹 안의 유일한 JSON 렌더러(M42).
   * Geist Mono 12px, `--surface-subtle` 위 hairline, 값 없음은 `—`.
   */
  function JsonViewer({
    value,
    maxHeight = "md",
    tone = "default",
    copyable = false,
    className,
    "aria-label": ariaLabel,
  }: JsonViewerProps) {
    const text = stringify(value);
    const isEmpty = text === NULL_GLYPH;
    return (
      <div className={cn("relative min-w-0", className)} data-slot="json-viewer">
        <pre
          aria-label={ariaLabel}
          className={cn(
            "overflow-auto rounded-control border p-3 font-mono text-2xs leading-relaxed break-all whitespace-pre-wrap slashed-zero",
            tone === "default" &&
              (classes.normal ?? "border-border bg-surface-subtle text-text-primary"),
            tone === "destructive" &&
              (classes.danger ?? "border-destructive bg-destructive-tint text-destructive"),
            isEmpty && (classes.empty ?? "text-text-tertiary"),
            copyable && !isEmpty && "pr-10",
            maxHeight === "sm" && "max-h-40",
            maxHeight === "md" && "max-h-72",
            maxHeight === "lg" && "max-h-[32rem]",
          )}
        >
          {text}
        </pre>
        {copyable && !isEmpty ? (
          <div className="absolute top-2 right-2">
            <CopyButton label="JSON" value={text} />
          </div>
        ) : null}
      </div>
    );
  }

  return JsonViewer;
}
export type { JsonViewerProps };
