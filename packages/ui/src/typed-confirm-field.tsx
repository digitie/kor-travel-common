// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/admin/shared/TypedConfirmField.tsx
// Modified: 2026-12-17 — 공용 Input과 토큰으로 그리고 앱 CSS 클래스 대신 data-slot을 둔다. 문구는 주입할 수 있다.
"use client";

import { CheckCircle2Icon } from "lucide-react";
import type * as React from "react";

import { Input } from "./input.js";
import { describedBy, useFieldIds } from "./shared-fields.js";
import { cn } from "./utils.js";

/** 입력이 확인 문구와 정확히 같은가. 공백·대소문자를 보정하지 않는다(서버 계약과 같은 비교). */
export function typedConfirmMatches(value: string, phrase: string): boolean {
  return phrase.length > 0 && value === phrase;
}

export type TypedConfirmFieldProps = {
  /** 요구하는 정확한 확인 문구(서버 계약 값 그대로). */
  phrase: string;
  value: string;
  onChange: (value: string) => void;
  /** 입력의 접근성 이름. 소비 앱 e2e가 잡는 문자열을 그대로 넘긴다. */
  label: string;
  heading?: React.ReactNode;
  description?: React.ReactNode;
  /** 화면에 처음부터 경고로 알릴 때만 `alert`를 준다. */
  role?: "alert";
  id?: string;
  className?: string;
  disabled?: boolean;
  messages?: { instruction?: string; matched?: string; mismatched?: string };
};

/**
 * 위험 작업의 입력 확인 필드. 요구 문구를 `<code>`로 보이고 정확히 같아야 통과한다.
 * 붙여넣기 마찰은 의도한 것이라 복사 버튼을 두지 않는다. 판정은 화면 보조일 뿐이며
 * 서버가 같은 문구를 다시 검사해야 한다(UX-G6.6).
 */
export function TypedConfirmField({
  phrase, value, onChange, label, heading = "확인 문구", description, role, id, className, disabled,
  messages = {},
}: TypedConfirmFieldProps) {
  const { fieldId, hintId } = useFieldIds(id);
  const statusId = `${fieldId}-status`;
  const matches = typedConfirmMatches(value, phrase);
  const {
    instruction = "아래 문구를 정확히 입력하세요:",
    matched = "확인 문구가 일치합니다.",
    mismatched = "확인 문구가 일치해야 합니다.",
  } = messages;
  return (
    <div data-slot="typed-confirm-field" data-matched={matches || undefined} role={role}
      className={cn("grid gap-1.5 rounded-kt-panel border border-kt-border bg-kt-surface-subtle p-3", className)}>
      <p data-slot="typed-confirm-field-heading" className="m-0 text-kt-sm font-semibold text-kt-text-primary">{heading}</p>
      {description ? <p className="m-0 text-kt-xs text-kt-text-secondary">{description}</p> : null}
      <p id={hintId} className="m-0 text-kt-xs text-kt-text-primary">
        {instruction} <code data-slot="typed-confirm-field-phrase" className="rounded-kt-control bg-kt-surface-card px-1 font-mono select-all">{phrase}</code>
      </p>
      <Input
        id={fieldId}
        aria-label={label}
        aria-describedby={describedBy(hintId, statusId)}
        aria-invalid={value.length > 0 && !matches ? true : undefined}
        autoComplete="off"
        autoCapitalize="off"
        autoCorrect="off"
        spellCheck={false}
        disabled={disabled}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <p id={statusId} data-slot="typed-confirm-field-status" className="m-0 flex items-center gap-1 text-kt-xs" aria-live="polite">
        {matches ? (
          <span className="inline-flex items-center gap-1 font-semibold text-kt-success">
            <CheckCircle2Icon className="size-3.5" aria-hidden="true" /> {matched}
          </span>
        ) : (
          <span className="text-kt-text-secondary">{mismatched}</span>
        )}
      </p>
    </div>
  );
}
