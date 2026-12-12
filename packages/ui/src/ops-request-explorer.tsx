// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 요청 탐색기(설계 §3.2 API 호출·§9.1): 요청 ID를 받아 요청 타임라인으로 옮긴다. 형식은 openapi M4.1
// (Python `kortravelcommon.ops.request_id.is_valid_request_id`와 같은 식 — UUID v4/v7 하이픈 36자 또는 ULID 26자).
"use client";

import * as React from "react";
import { Button } from "./button.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { cn } from "./utils.js";

const REQUEST_ID = /^(?:[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[47][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}|[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{26})$/;

/** M4.1 요청 ID 형식인가(UUID v4/v7 또는 ULID). 앞뒤 공백은 허용하지 않는다 — 입력은 먼저 `trim()`한다. */
export function isValidRequestId(value: unknown): value is string {
  return typeof value === "string" && REQUEST_ID.test(value);
}

export type RequestExplorerProps = {
  /** 올바른 요청 ID로 타임라인을 연다(앱 라우터 이동). 값은 앞뒤 공백을 지운 것이다. */
  onOpen: (requestId: string) => void;
  defaultValue?: string;
  label?: string;
  className?: string;
};

const INVALID_MESSAGE = "UUID v4·v7 또는 ULID 형식의 요청 ID를 입력하세요.";

export function RequestExplorer({ onOpen, defaultValue = "", label = "요청 ID", className }: RequestExplorerProps) {
  const id = React.useId();
  const errorId = `${id}-error`;
  const [value, setValue] = React.useState(defaultValue);
  const [invalid, setInvalid] = React.useState(false);
  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const requestId = value.trim();
    if (!isValidRequestId(requestId)) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    onOpen(requestId);
  };
  return (
    <form role="search" aria-label="요청 탐색" data-slot="ops-request-explorer" noValidate onSubmit={submit}
      className={cn("flex flex-wrap items-end gap-2", className)}>
      <div className="grid min-w-72 flex-1 gap-1">
        <Label htmlFor={id}>{label}</Label>
        <Input id={id} value={value} autoComplete="off" spellCheck={false} inputMode="text" className="font-mono"
          placeholder="018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77" aria-invalid={invalid || undefined}
          aria-describedby={invalid ? errorId : undefined}
          onChange={(event) => { setValue(event.target.value); if (invalid) setInvalid(false); }} />
        {invalid && <p id={errorId} role="alert" data-slot="ops-request-explorer-error" className="text-xs text-destructive">{INVALID_MESSAGE}</p>}
      </div>
      <Button type="submit">타임라인 보기</Button>
    </form>
  );
}
