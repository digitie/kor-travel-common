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

export type FilterField =
  | { kind: "select"; name: string; label: string; options: readonly { value: string; label: string }[]; allLabel?: string }
  | { kind: "text"; name: string; label: string; placeholder?: string }
  | { kind: "toggle"; name: string; label: string };

export type FilterValues = Readonly<Record<string, string | boolean | undefined>>;

export type FilterBarProps = {
  fields: readonly FilterField[];
  values: FilterValues;
  onChange: (values: FilterValues) => void;
  /** 기본은 `onChange({})`. */
  onReset?: () => void;
  label?: string;
  className?: string;
};

export function FilterBar({ fields, values, onChange, onReset, label = "필터", className }: FilterBarProps) {
  const baseId = React.useId();
  const set = (name: string, value: string | boolean) => onChange({ ...values, [name]: value });
  return (
    <div role="group" aria-label={label} data-slot="ops-filter-bar" className={cn("flex flex-wrap items-end gap-3", className)}>
      {fields.map((field) => {
        const id = `${baseId}-${field.name}`;
        const value = values[field.name];
        if (field.kind === "toggle") {
          return (
            <div key={field.name} className="flex items-center gap-2" data-slot="ops-filter-field" data-name={field.name}>
              <Switch id={id} checked={value === true} onCheckedChange={(checked) => set(field.name, checked)} />
              <Label htmlFor={id}>{field.label}</Label>
            </div>
          );
        }
        return (
          <div key={field.name} className="grid gap-1" data-slot="ops-filter-field" data-name={field.name}>
            <Label htmlFor={id}>{field.label}</Label>
            {field.kind === "select" ? (
              <NativeSelect id={id} value={typeof value === "string" ? value : ""} onChange={(event) => set(field.name, event.target.value)}>
                <NativeSelectOption value="">{field.allLabel ?? "전체"}</NativeSelectOption>
                {field.options.map((option) => (
                  <NativeSelectOption key={option.value} value={option.value}>{option.label}</NativeSelectOption>
                ))}
              </NativeSelect>
            ) : (
              <Input id={id} type="search" value={typeof value === "string" ? value : ""} placeholder={field.placeholder}
                onChange={(event) => set(field.name, event.target.value)} />
            )}
          </div>
        );
      })}
      <Button variant="outline" size="sm" onClick={onReset ?? (() => onChange({}))}>초기화</Button>
    </div>
  );
}
