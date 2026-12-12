// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// "JSON 보기"(설계 §2.2, UX-G8.3). React text로만 그린다(HTML 해석 없음, §10 로그 주입).
// 모달은 서버가 가린 값을 같은 규칙으로 한 번 더 가린 뒤 보이고, 복사도 가린 텍스트만 한다(이중 방어).
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./dialog.js";
import { redactValue } from "./ops-redaction.js";
import { cn } from "./utils.js";

/** 보기 좋은 JSON 텍스트. undefined·직렬화 불가 값은 null. */
export function toPrettyJson(value: unknown): string | null {
  if (value === undefined) return null;
  try {
    return JSON.stringify(value, null, 2) ?? null;
  } catch {
    return null;
  }
}

export function JsonViewer({ value, className }: { value: unknown; className?: string }) {
  const text = toPrettyJson(value);
  return (
    <pre data-slot="json-viewer" data-empty={text === null ? "" : undefined}
      className={cn("max-h-[60dvh] overflow-auto rounded-lg bg-muted p-3 font-mono text-xs whitespace-pre-wrap break-all", className)}>
      {text ?? "—"}
    </pre>
  );
}

type CopyState = "idle" | "copied" | "failed";

export function JsonModal({ value, title = "JSON 보기", description, open, onOpenChange }: {
  value: unknown;
  title?: string;
  description?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [copy, setCopy] = React.useState<CopyState>("idle");
  const redacted = React.useMemo(() => redactValue(value), [value]);
  const text = toPrettyJson(redacted);

  const handleCopy = async () => {
    if (text === null) return;
    try {
      if (!navigator.clipboard) throw new Error("clipboard 없음");
      await navigator.clipboard.writeText(text);
      setCopy("copied");
    } catch {
      setCopy("failed");
    }
  };

  return (
    <Dialog open={open} onOpenChange={(next) => { setCopy("idle"); onOpenChange(next); }}>
      <DialogContent size="lg" data-slot="json-modal">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description ?? "비밀·개인정보는 가린 값입니다."}</DialogDescription>
        </DialogHeader>
        <JsonViewer value={redacted} />
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" disabled={text === null} onClick={handleCopy}>JSON 복사</Button>
          <span role="status" aria-live="polite" data-slot="json-copy-status" className="text-xs text-muted-foreground">
            {copy === "copied" ? "복사됨" : copy === "failed" ? "복사하지 못했습니다. 직접 선택해 복사하세요." : ""}
          </span>
        </div>
      </DialogContent>
    </Dialog>
  );
}
