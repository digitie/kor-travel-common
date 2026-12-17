// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 동작 매개변수 명세(`OpsActionParam`, parity §3.1)의 순수 함수 — Python `ops.action_params`와 같은 규칙.
// 화면은 입력 문자열(`OpsParamDraft`)을 쥐고, 보낼 때 `buildActionParams`로 형식이 맞는 `params`를 만든다.
// UI 검사는 편의이고 서버가 같은 명세로 다시 검사한다(UX-G6.6).
import type { OpsActionParam, OpsActionParamOption } from "./ops-contract.gen.js";

/** 입력 초안: 매개변수 이름 → 입력 칸 값(boolean은 참·거짓, 나머지는 문자열). */
export type OpsParamDraft = Readonly<Record<string, string | boolean>>;

export type OpsParamsResult =
  | { ok: true; params: Record<string, unknown> }
  | { ok: false; errors: Readonly<Record<string, string>> };

const CRON_RANGES: readonly (readonly [number, number])[] = [[0, 59], [0, 23], [1, 31], [1, 12], [0, 7]];
const CRON_TERM = /^(\*|\d{1,2}(?:-\d{1,2})?)(?:\/(\d{1,2}))?$/;

/** 5필드 cron(분 시 일 월 요일). `minMinuteStep`이 있으면 분은 단일 값이나 `*\/N`(N ≥ 값)만. */
export function validateCron(expr: string, minMinuteStep?: number | null, maxLength = 120): boolean {
  if (expr.length > maxLength) return false;
  const fields = expr.trim().split(/\s+/);
  if (fields.length !== 5 || fields[0] === "") return false;
  for (let index = 0; index < 5; index += 1) {
    const field = fields[index] as string;
    const [low, high] = CRON_RANGES[index] as readonly [number, number];
    for (const term of field.split(",")) {
      const match = CRON_TERM.exec(term);
      if (!match) return false;
      const base = match[1] as string;
      const step = match[2];
      if (step !== undefined && !(Number(step) >= 1 && Number(step) <= high)) return false;
      if (base !== "*") {
        const parts = base.split("-").map(Number);
        if (parts.some((p) => p < low || p > high)) return false;
        if (parts.length === 2 && (parts[0] as number) > (parts[1] as number)) return false;
      }
    }
    if (index === 0 && minMinuteStep != null) {
      const single = /^\d{1,2}$/.test(field);
      const spaced = /^\*\/(\d{1,2})$/.exec(field);
      if (!single && !(spaced && Number(spaced[1]) >= minMinuteStep)) return false;
    }
  }
  return true;
}

/** 길이는 Python `len()`과 같은 code point 수로 센다(UTF-16 단위가 아니다). */
function codePoints(text: string): number {
  return [...text].length;
}

function asText(value: unknown): string | null {
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "string") return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return null;
}

function conditionHolds(when: Readonly<Record<string, readonly string[]>> | null | undefined, values: Readonly<Record<string, unknown>>): boolean {
  if (!when) return true;
  return Object.entries(when).every(([name, allowed]) => {
    const text = asText(values[name]);
    return text !== null && allowed.includes(text);
  });
}

/** 매개변수가 지금 값에서 보이는가(`when`). 값은 보낼 형식(`params`) 또는 초안 어느 쪽이든 된다. */
export function paramVisible(param: OpsActionParam, values: Readonly<Record<string, unknown>>): boolean {
  return conditionHolds(param.when, values);
}

/** select의 지금 보이는 선택지(`option.when`). */
export function visibleOptions(param: OpsActionParam, values: Readonly<Record<string, unknown>>): OpsActionParamOption[] {
  return (param.options ?? []).filter((option) => conditionHolds(option.when, values));
}

/** list 입력 문자열 → 항목(줄바꿈·쉼표로 나누고 앞뒤 공백 제거, 빈 항목 제외). */
export function splitList(text: string): string[] {
  return text.split(/[\n,]/).map((item) => item.trim()).filter((item) => item.length > 0);
}

/** 명세 기본값으로 초안을 만든다(`initial`이 있으면 그 값이 먼저). */
export function initialParamDraft(spec: readonly OpsActionParam[], initial?: Readonly<Record<string, unknown>> | null): Record<string, string | boolean> {
  const draft: Record<string, string | boolean> = {};
  for (const param of spec) {
    const value = initial && Object.hasOwn(initial, param.name) ? initial[param.name] : param.default;
    if (param.kind === "boolean") draft[param.name] = value === true;
    else if (Array.isArray(value)) draft[param.name] = value.join("\n");
    else draft[param.name] = value == null ? "" : String(value);
  }
  return draft;
}

const MESSAGES = {
  required: "필수 입력입니다.",
  integer: "정수를 입력하세요.",
  number: "숫자를 입력하세요.",
  option: "목록에서 고르세요.",
  cron: "cron 형식이 올바르지 않습니다(분 시 일 월 요일).",
  duplicate: "같은 항목이 두 번 있습니다.",
} as const;

function rangeMessage(param: OpsActionParam): string {
  if (param.min != null && param.max != null) return `${param.min}~${param.max} 사이여야 합니다.`;
  if (param.min != null) return `${param.min} 이상이어야 합니다.`;
  return `${param.max} 이하여야 합니다.`;
}

/** 초안 하나 → 보낼 값(또는 오류 문구). 빈 값은 `undefined`(키를 보내지 않는다). */
function convert(param: OpsActionParam, raw: string | boolean | undefined, values: Readonly<Record<string, unknown>>): { value?: unknown; error?: string } {
  if (param.kind === "boolean") return { value: raw === true };
  const text = typeof raw === "string" ? raw : "";
  const trimmed = text.trim();
  if (param.kind === "list") {
    const items = splitList(text);
    if (!items.length) return param.required ? { error: MESSAGES.required } : {};
    if (new Set(items).size !== items.length) return { error: MESSAGES.duplicate };
    if (param.max_items != null && items.length > param.max_items) return { error: `최대 ${param.max_items}개까지 입력할 수 있습니다.` };
    if (param.max_length != null && items.some((item) => codePoints(item) > param.max_length!)) return { error: `항목은 ${param.max_length}자 이하여야 합니다.` };
    return { value: items };
  }
  if (!trimmed) return param.required ? { error: MESSAGES.required } : {};
  if (param.kind === "integer" || param.kind === "number") {
    const numeric = Number(trimmed);
    const decimal = param.kind === "integer" ? /^[+-]?[0-9]+$/ : /^[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?$/;
    if (!Number.isFinite(numeric) || !decimal.test(trimmed)) {
      return { error: param.kind === "integer" ? MESSAGES.integer : MESSAGES.number };
    }
    if ((param.min != null && numeric < param.min) || (param.max != null && numeric > param.max)) return { error: rangeMessage(param) };
    return { value: numeric };
  }
  if (param.kind === "select") {
    return visibleOptions(param, values).some((option) => option.value === trimmed) ? { value: trimmed } : { error: MESSAGES.option };
  }
  const value = param.kind === "cron" ? trimmed : text;
  if (param.max_length != null && codePoints(value) > param.max_length) return { error: `${param.max_length}자 이하여야 합니다.` };
  if (param.kind === "cron" && !validateCron(value, param.min_minute_step, param.max_length ?? 120)) return { error: MESSAGES.cron };
  return { value };
}

/**
 * 초안 → 보낼 `params`. 보이는 매개변수만 순서대로 변환하고(앞 값이 뒤의 `when`·선택지를 정한다), 숨은 매개변수는
 * 보내지 않는다. 오류가 하나라도 있으면 매개변수별 문구를 돌려준다.
 */
export function buildActionParams(spec: readonly OpsActionParam[], draft: OpsParamDraft): OpsParamsResult {
  const params: Record<string, unknown> = {};
  const errors: Record<string, string> = {};
  for (const param of spec) {
    if (!paramVisible(param, params)) continue;
    const { value, error } = convert(param, draft[param.name], params);
    if (error) errors[param.name] = error;
    else if (value !== undefined) params[param.name] = value;
  }
  return Object.keys(errors).length ? { ok: false, errors } : { ok: true, params };
}

/**
 * 지금 보이는 매개변수까지의 보낼 형식 값(앞에서부터 변환, 오류 칸은 빠진다). 선택지·조건 판정은 이 값으로 한다 —
 * 초안 문자열(" 1", 숨은 칸의 낡은 값)로 판정하면 보이는 선택지와 보낼 때의 검사가 어긋난다.
 */
export function paramValues(spec: readonly OpsActionParam[], draft: OpsParamDraft): Record<string, unknown> {
  const values: Record<string, unknown> = {};
  for (const param of spec) {
    if (!paramVisible(param, values)) continue;
    const { value } = convert(param, draft[param.name], values);
    if (value !== undefined) values[param.name] = value;
  }
  return values;
}

/** 앞 선택이 바뀌어 더 보이지 않는 select 선택값을 비운다(연쇄 선택에서 낡은 값이 남지 않게). */
export function pruneParamDraft(spec: readonly OpsActionParam[], draft: OpsParamDraft): OpsParamDraft {
  let next: Record<string, string | boolean> | null = null;
  const values: Record<string, unknown> = {};
  for (const param of spec) {
    if (!paramVisible(param, values)) continue;
    const current = (next ?? draft)[param.name];
    if (param.kind === "select" && typeof current === "string" && current.trim()
      && !visibleOptions(param, values).some((option) => option.value === current.trim())) {
      next = { ...(next ?? draft), [param.name]: "" };
    }
    const { value } = convert(param, (next ?? draft)[param.name], values);
    if (value !== undefined) values[param.name] = value;
  }
  return next ?? draft;
}

/** 지금 보이는 매개변수(보낼 형식 값 기준 — `buildActionParams`와 같은 순서 규칙). */
export function visibleParams(spec: readonly OpsActionParam[], draft: OpsParamDraft): OpsActionParam[] {
  const shown: OpsActionParam[] = [];
  const values: Record<string, unknown> = {};
  for (const param of spec) {
    if (!paramVisible(param, values)) continue;
    shown.push(param);
    const { value } = convert(param, draft[param.name], values);
    if (value !== undefined) values[param.name] = value;
  }
  return shown;
}
