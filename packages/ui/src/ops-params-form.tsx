// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 동작 매개변수 입력 칸(parity §3.1). 서버가 내려 준 명세(`OpsActionParam[]`)대로 그린다. 조건(`when`)이 맞지 않는
// 칸은 그리지 않고 보내지도 않는다. 확인 대화(`ConfirmAction`)와 정책 편집기(`PolicyEditor`)가 함께 쓴다.
"use client";

import * as React from "react";
import type { OpsActionParam } from "./ops-contract.gen.js";
import { describeCron } from "./dagster-model.js";
import { visibleOptions, visibleParams, buildActionParams, type OpsParamDraft } from "./ops-action-params.js";
import { Checkbox } from "./checkbox.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { Textarea } from "./textarea.js";
import { cn } from "./utils.js";

export type OpsParamsFieldsProps = {
  spec: readonly OpsActionParam[];
  draft: OpsParamDraft;
  onChange: (name: string, value: string | boolean) => void;
  /** 매개변수별 오류 문구. 주지 않으면 지금 초안으로 계산해 입력한 칸에만 보인다. */
  errors?: Readonly<Record<string, string>> | null;
  /** 읽기 전용 칸 이름(예: 이미 정해진 원천 종류). */
  readOnly?: ReadonlySet<string>;
  disabled?: boolean;
  /** 칸 오른쪽 보조 문구(예: 정책 편집기의 "변경됨"). */
  renderAside?: (param: OpsActionParam) => React.ReactNode;
  className?: string;
};

function hint(param: OpsActionParam): string | null {
  const parts: string[] = [];
  if (param.help) parts.push(param.help);
  if (param.kind === "list") {
    parts.push("한 줄에 하나(또는 쉼표로 구분).");
    if (param.max_items != null) parts.push(`최대 ${param.max_items}개.`);
  }
  if ((param.kind === "integer" || param.kind === "number") && (param.min != null || param.max != null)) {
    parts.push(param.min != null && param.max != null ? `${param.min}~${param.max}` : param.min != null ? `${param.min} 이상` : `${param.max} 이하`);
  }
  if (param.kind === "cron" && param.min_minute_step != null) {
    parts.push(`분은 한 값이나 */${param.min_minute_step} 이상 간격만 쓸 수 있습니다.`);
  }
  return parts.length ? parts.join(" ") : null;
}

export function OpsParamsFields({ spec, draft, onChange, errors, readOnly, disabled, renderAside, className }: OpsParamsFieldsProps) {
  const id = React.useId();
  const shown = visibleParams(spec, draft);
  const computed = React.useMemo(() => {
    const result = buildActionParams(spec, draft);
    return result.ok ? {} : result.errors;
  }, [spec, draft]);
  const values = React.useMemo(() => {
    const result: Record<string, unknown> = {};
    for (const param of spec) result[param.name] = draft[param.name];
    return result;
  }, [spec, draft]);
  return (
    <div data-slot="ops-params-fields" className={cn("grid gap-3", className)}>
      {shown.map((param) => {
        const fieldId = `${id}-${param.name}`;
        const raw = draft[param.name];
        const text = typeof raw === "string" ? raw : "";
        const touched = typeof raw === "string" ? text.length > 0 : false;
        const error = errors ? errors[param.name] : touched ? computed[param.name] : undefined;
        const help = hint(param);
        const describedBy = [help ? `${fieldId}-hint` : null, error ? `${fieldId}-error` : null].filter(Boolean).join(" ") || undefined;
        const locked = disabled || readOnly?.has(param.name);
        const label = (
          <Label htmlFor={fieldId}>
            {param.label}{param.required ? <span aria-hidden="true" className="text-destructive"> *</span> : null}
          </Label>
        );
        let control: React.ReactNode;
        if (param.kind === "boolean") {
          return (
            <div key={param.name} data-slot="ops-param" data-param={param.name} className="flex items-center gap-2">
              <Checkbox id={fieldId} checked={raw === true} disabled={locked} aria-describedby={describedBy}
                onCheckedChange={(checked) => onChange(param.name, checked === true)} />
              {label}
              {renderAside?.(param)}
              {help && <p id={`${fieldId}-hint`} className="text-xs text-muted-foreground">{help}</p>}
            </div>
          );
        }
        if (param.kind === "select") {
          const options = visibleOptions(param, values);
          control = (
            <NativeSelect id={fieldId} value={text} disabled={locked} aria-describedby={describedBy} aria-invalid={Boolean(error) || undefined}
              aria-required={param.required || undefined} onChange={(event) => onChange(param.name, event.target.value)}>
              <NativeSelectOption value="">선택하세요</NativeSelectOption>
              {options.map((option) => <NativeSelectOption key={option.value} value={option.value}>{option.label}</NativeSelectOption>)}
            </NativeSelect>
          );
        } else if (param.kind === "textarea" || param.kind === "list") {
          control = (
            <Textarea id={fieldId} value={text} disabled={locked} aria-describedby={describedBy} aria-invalid={Boolean(error) || undefined}
              aria-required={param.required || undefined} onChange={(event) => onChange(param.name, event.target.value)} />
          );
        } else {
          control = (
            <Input id={fieldId} value={text} disabled={locked} aria-describedby={describedBy} aria-invalid={Boolean(error) || undefined}
              aria-required={param.required || undefined} autoComplete="off" spellCheck={false}
              inputMode={param.kind === "integer" ? "numeric" : param.kind === "number" ? "decimal" : undefined}
              className={param.kind === "cron" ? "font-mono" : undefined}
              onChange={(event) => onChange(param.name, event.target.value)} />
          );
        }
        return (
          <div key={param.name} data-slot="ops-param" data-param={param.name} className="grid gap-1.5">
            <span className="flex flex-wrap items-center justify-between gap-2">{label}{renderAside?.(param)}</span>
            {control}
            {param.kind === "cron" && text.trim() && !error && (
              <p className="text-xs text-muted-foreground" data-slot="ops-param-cron">{describeCron(text.trim())}</p>
            )}
            {help && <p id={`${fieldId}-hint`} className="text-xs text-muted-foreground">{help}</p>}
            {error && <p id={`${fieldId}-error`} role="alert" className="text-xs text-destructive">{error}</p>}
          </div>
        );
      })}
    </div>
  );
}
