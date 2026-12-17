// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 목록 필터 줄(제어형). 값은 호출자가 소유하고 URL·query key로 옮기는 일도 호출자가 한다.
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { Switch } from "./switch.js";
import { cn } from "./utils.js";

/**
 * 공통 필드 옵션. `id`는 입력 요소의 DOM id(앱의 바깥 label·e2e 선택자가 쓰는 고정 id)이고, 주지 않으면
 * 컴포넌트가 만든 고유 id를 쓴다. `testId`는 입력 요소의 `data-testid`다.
 */
type FilterFieldCommon = { name: string; label: string; id?: string; testId?: string };

export type FilterField =
  | (FilterFieldCommon & { kind: "select"; options: readonly { value: string; label: string }[]; allLabel?: string })
  | (FilterFieldCommon & { kind: "text"; placeholder?: string })
  | (FilterFieldCommon & { kind: "toggle" });

export type FilterValues = Readonly<Record<string, string | boolean | undefined>>;

export type FilterBarProps = {
  fields: readonly FilterField[];
  values: FilterValues;
  onChange: (values: FilterValues) => void;
  /** 기본은 `onChange({})`. */
  onReset?: () => void;
  label?: string;
  /** 초기화 버튼을 숨긴다(필드가 하나뿐이거나 화면이 따로 초기화를 둘 때). 기본 거짓. */
  hideReset?: boolean;
  /** 초기화 버튼의 `data-testid`. */
  resetTestId?: string;
  className?: string;
};

export function FilterBar({ fields, values, onChange, onReset, label = "필터", hideReset = false, resetTestId, className }: FilterBarProps) {
  const baseId = React.useId();
  const set = (name: string, value: string | boolean) => onChange({ ...values, [name]: value });
  return (
    <div role="group" aria-label={label} data-slot="ops-filter-bar" className={cn("flex flex-wrap items-end gap-3", className)}>
      {fields.map((field) => {
        const id = field.id || `${baseId}-${field.name}`;
        const value = values[field.name];
        if (field.kind === "toggle") {
          return (
            <div key={field.name} className="flex items-center gap-2" data-slot="ops-filter-field" data-name={field.name}>
              <Switch id={id} data-testid={field.testId} checked={value === true} onCheckedChange={(checked) => set(field.name, checked)} />
              <Label htmlFor={id}>{field.label}</Label>
            </div>
          );
        }
        return (
          <div key={field.name} className="grid gap-1" data-slot="ops-filter-field" data-name={field.name}>
            <Label htmlFor={id}>{field.label}</Label>
            {field.kind === "select" ? (
              <NativeSelect id={id} data-testid={field.testId} value={typeof value === "string" ? value : ""} onChange={(event) => set(field.name, event.target.value)}>
                <NativeSelectOption value="">{field.allLabel ?? "전체"}</NativeSelectOption>
                {field.options.map((option) => (
                  <NativeSelectOption key={option.value} value={option.value}>{option.label}</NativeSelectOption>
                ))}
              </NativeSelect>
            ) : (
              <Input id={id} data-testid={field.testId} type="search" value={typeof value === "string" ? value : ""} placeholder={field.placeholder}
                onChange={(event) => set(field.name, event.target.value)} />
            )}
          </div>
        );
      })}
      {!hideReset && (
        <Button variant="outline" size="sm" data-testid={resetTestId} onClick={onReset ?? (() => onChange({}))}>초기화</Button>
      )}
    </div>
  );
}
