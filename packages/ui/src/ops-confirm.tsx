// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 동작 확인 단계(설계 §4.9 tier, UX-G6.1). 단계는 서버가 내려 준 값만 쓴다.
//   0 = 확인 없이 바로 실행 · 1 = 확인 대화 · 2 = 사유 입력(공백 제외 5자 이상)
//   3 = 사유(tier 2와 같은 조건) + 정확 문구 입력(`confirm_phrase`, 복사 버튼·자동 채움 도우미 없음, 일치 여부 aria-live)
// UI 확인은 편의일 뿐이고 서버가 같은 조건을 다시 판정한다(UX-G6.6).
"use client";

import * as React from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "./alert-dialog.js";
import { Button } from "./button.js";
import { typedConfirmMatches } from "./confirm-phrase.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { Textarea } from "./textarea.js";
import { pyStrip } from "./ops-redaction.js";

export const OPS_REASON_MIN_LENGTH = 5;

/** 서버(Python `len(reason.strip())`)와 같은 판정: Python 공백 집합으로 자른 뒤 code point 수. */
export function isReasonValid(reason: string): boolean {
  return [...pyStrip(reason)].length >= OPS_REASON_MIN_LENGTH;
}

export type OpsTier = 0 | 1 | 2 | 3;
export type ConfirmPayload = { reason: string | null; confirm_text: string | null };

export type ConfirmActionProps = {
  tier: OpsTier;
  /** tier 3에서 정확히 입력해야 하는 문구(서버 `confirm_phrase`). */
  confirmPhrase?: string | null;
  /** 버튼과 대화 제목에 쓰는 동작 이름. */
  label: string;
  /** 영향 범위 안내(UX-G6.2). */
  description?: React.ReactNode;
  disabled?: boolean;
  pending?: boolean;
  onConfirm: (payload: ConfirmPayload) => void;
  triggerProps?: Omit<React.ComponentProps<typeof Button>, "children" | "onClick" | "disabled">;
};

/** 사유 입력(tier 2). */
function ReasonField({ id, value, valid, onChange }: { id: string; value: string; valid: boolean; onChange: (value: string) => void }) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>사유(감사 기록, {OPS_REASON_MIN_LENGTH}자 이상)</Label>
      <Textarea id={id} value={value} onChange={(event) => onChange(event.target.value)}
        aria-describedby={`${id}-hint`} aria-invalid={value.length > 0 && !valid} />
      <p id={`${id}-hint`} className="text-xs text-muted-foreground">비밀번호·키·개인정보는 적지 마세요. 저장 전에 가립니다.</p>
    </div>
  );
}

/** 정확 문구 입력(tier 3). 문구는 텍스트로만 보이고 복사 버튼을 두지 않는다. */
function PhraseField({ id, phrase, value, onChange }: { id: string; phrase: string; value: string; onChange: (value: string) => void }) {
  const match = value.length === 0 ? "" : typedConfirmMatches(value, phrase) ? "문구가 일치합니다." : "문구가 일치하지 않습니다.";
  return (
    <div className="grid gap-1.5">
      {phrase ? (
        <p className="text-sm" id={`${id}-hint`}>
          확인하려면 <strong data-slot="ops-confirm-phrase" className="font-mono select-text">{phrase}</strong>을(를) 그대로 입력하세요.
        </p>
      ) : (
        <p className="text-sm text-destructive" id={`${id}-hint`}>확인 문구가 없어 실행할 수 없습니다.</p>
      )}
      <Label htmlFor={id}>확인 문구</Label>
      <Input id={id} value={value} onChange={(event) => onChange(event.target.value)} autoComplete="off" spellCheck={false}
        aria-describedby={`${id}-hint ${id}-match`} disabled={!phrase} />
      <p id={`${id}-match`} aria-live="polite" className="text-xs text-muted-foreground">{match}</p>
    </div>
  );
}

function ConfirmDialog({ tier, confirmPhrase, label, description, disabled, pending, onConfirm, triggerProps }: ConfirmActionProps & { tier: 1 | 2 | 3 }) {
  const [reason, setReason] = React.useState("");
  const [typed, setTyped] = React.useState("");
  const id = React.useId();
  const phrase = confirmPhrase ?? "";
  const needsReason = tier >= 2;
  const reasonOk = !needsReason || isReasonValid(reason);
  const phraseOk = tier !== 3 || typedConfirmMatches(typed, phrase);
  const danger = tier === 3;

  const handleOpenChange = (open: boolean) => {
    if (open) return;
    setReason("");
    setTyped("");
  };
  const handleConfirm = () => onConfirm({ reason: needsReason ? pyStrip(reason) : null, confirm_text: danger ? typed : null });

  return (
    <AlertDialog onOpenChange={handleOpenChange}>
      <AlertDialogTrigger asChild>
        <Button variant={danger ? "destructive" : "outline"} size="sm" {...triggerProps} disabled={disabled} loading={pending}>
          {label}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent data-slot="ops-confirm" data-tier={tier}>
        <AlertDialogHeader>
          <AlertDialogTitle>{label}</AlertDialogTitle>
          <AlertDialogDescription>{description ?? "이 동작을 실행할까요?"}</AlertDialogDescription>
        </AlertDialogHeader>
        {needsReason && <ReasonField id={`${id}-reason`} value={reason} valid={reasonOk} onChange={setReason} />}
        {danger && <PhraseField id={`${id}-phrase`} phrase={phrase} value={typed} onChange={setTyped} />}
        <AlertDialogFooter>
          <AlertDialogCancel>닫기</AlertDialogCancel>
          <AlertDialogAction variant={danger ? "destructive" : "default"} disabled={!(reasonOk && phraseOk)} onClick={handleConfirm}>
            {label}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

export function ConfirmAction(props: ConfirmActionProps) {
  const { tier, label, disabled, pending, onConfirm, triggerProps } = props;
  if (tier !== 0) return <ConfirmDialog {...props} tier={tier} />;
  return (
    <Button variant="outline" size="sm" {...triggerProps} disabled={disabled} loading={pending}
      onClick={() => onConfirm({ reason: null, confirm_text: null })}>{label}</Button>
  );
}
