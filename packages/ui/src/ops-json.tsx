// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// "JSON 보기"(설계 §2.2, UX-G8.3). React text로만 그린다(HTML 해석 없음, §10 로그 주입).
// 보기·모달 모두 서버가 가린 값을 같은 규칙으로 한 번 더 가린 뒤 보이고, 복사도 가린 텍스트만 한다
// (이중 방어). 값은 먼저 JSON으로 왕복해 JSON.stringify가 실제로 출력하는 모양을 가린다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./dialog.js";
import type { OpsCallRecord, OpsInboundRequestRecord, OpsLogRecord } from "./ops-contract.gen.js";
import { redactObservation, redactValue, toJsonValue } from "./ops-redaction.js";
import { cn } from "./utils.js";

export type RedactedJson = { kind: "text"; text: string } | { kind: "empty" } | { kind: "error" };

/** 값 → 가린 뒤 보기 좋은 JSON 텍스트. undefined는 `empty`, 직렬화할 수 없으면 `error`. */
export function toRedactedJson(value: unknown): RedactedJson {
  const json = toJsonValue(value);
  if (!json.ok) return { kind: "error" };
  if (json.value === undefined) return { kind: "empty" };
  return { kind: "text", text: JSON.stringify(redactValue(json.value), null, 2) };
}

const JSON_ERROR_TEXT = "JSON으로 표시할 수 없는 값입니다.";

function JsonText({ json, className }: { json: RedactedJson; className?: string }) {
  return (
    <pre data-slot="json-viewer" data-state={json.kind}
      className={cn("max-h-[60dvh] overflow-auto rounded-lg bg-muted p-3 font-mono text-xs whitespace-pre-wrap break-all",
        json.kind === "error" && "text-destructive", className)}>
      {json.kind === "text" ? json.text : json.kind === "error" ? JSON_ERROR_TEXT : "—"}
    </pre>
  );
}

export function JsonViewer({ value, className }: { value: unknown; className?: string }) {
  const json = React.useMemo(() => toRedactedJson(value), [value]);
  return <JsonText json={json} className={className} />;
}

type CopyState = "idle" | "copied" | "failed";

type JsonModalProps = {
  returnFocus?: React.RefObject<HTMLButtonElement | null>;
  value: unknown;
  title?: string;
  description?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

export function JsonModal(props: JsonModalProps) {
  return <Modal {...props} observation={false} />;
}

function Modal({ value, title = "JSON 보기", description, open, onOpenChange, returnFocus, observation }:
  JsonModalProps & { observation: boolean }) {
  const [copy, setCopy] = React.useState<CopyState>("idle");
  const json = React.useMemo((): RedactedJson => {
    if (!observation) return toRedactedJson(value);
    const row = redactObservation(value as Observation);
    return row.ok ? { kind: "text", text: JSON.stringify(row.value, null, 2) } : { kind: "error" };
  }, [value, observation]);
  const text = json.kind === "text" ? json.text : null;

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
      <DialogContent size="lg" data-slot="json-modal" onCloseAutoFocus={event => {
        if (!returnFocus?.current?.isConnected) return;
        event.preventDefault();
        returnFocus.current.focus({ preventScroll: true });
      }}>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description ?? "비밀·개인정보는 가린 값입니다."}</DialogDescription>
        </DialogHeader>
        <JsonText json={json} />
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

/** 행의 "JSON 보기" 버튼과 모달. 값은 `JsonModal`이 한 번 더 가린다(§10 이중 방어). `title`은 "JSON"을 포함한다. */
type JsonButtonProps = {
  value: unknown;
  title?: string;
  label?: string;
  className?: string;
};

type Observation = OpsCallRecord | OpsInboundRequestRecord | OpsLogRecord;

export function OpsJsonButton(props: JsonButtonProps) {
  return <JsonButton {...props} observation={false} />;
}

export function OpsRecordJsonButton(props: JsonButtonProps & { value: Observation }) {
  return <JsonButton {...props} observation />;
}

function JsonButton({ value, title = "JSON 보기", label = "JSON", className, observation }:
  JsonButtonProps & { observation: boolean }) {
  const [open, setOpen] = React.useState(false);
  const trigger = React.useRef<HTMLButtonElement>(null);
  return (
    <>
      <Button ref={trigger} type="button" variant="ghost" size="xs" data-slot="ops-json-button" className={className}
        aria-label={title} onClick={() => setOpen(true)}>
        {label}
      </Button>
      {open && <Modal observation={observation} returnFocus={trigger} value={value} title={title} open={open} onOpenChange={setOpen} />}
    </>
  );
}
