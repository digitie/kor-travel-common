// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 콘솔 가림(redaction) — 클라이언트 이중 방어(설계 §10). 규칙 정본은 Python 패키지의
// redaction.json 하나이고 여기서는 생성 상수(ops-redaction.gen.ts)만 읽는다. 동작은 Python 참조
// 구현(kortravelcommon.ops.redaction)과 같아야 하며 공용 벡터 시험으로 묶는다.
import { OPS_REDACTION_RULES as rules } from "./ops-redaction.gen.js";

export { OPS_REDACTION_RULES } from "./ops-redaction.gen.js";

// Python `re`의 str `\s`(= str.isspace)와 같은 문자 집합. JavaScript `\s`는 \x1c-\x1f·\x85를
// 빼고 BOM(U+FEFF)을 더하므로 규칙 정규식의 `\s`를 이 집합으로 바꿔 두 구현의 판정을 맞춘다.
const PY_WHITESPACE = "\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";

function pythonCompatibleSource(pattern: string): string {
  let out = "";
  let inClass = false;
  for (let i = 0; i < pattern.length; i += 1) {
    const ch = pattern[i];
    if (ch === "\\") {
      const next = pattern[i + 1] ?? "";
      out += next === "s" ? (inClass ? PY_WHITESPACE : `[${PY_WHITESPACE}]`) : ch + next;
      i += 1;
      continue;
    }
    if (ch === "[" && !inClass) inClass = true;
    else if (ch === "]" && inClass) inClass = false;
    out += ch;
  }
  return out;
}

function compile(pattern: string, flags: string): RegExp {
  for (const flag of flags) {
    if (flag !== "i") throw new Error(`지원하지 않는 정규식 flag: ${flag}`);
  }
  return new RegExp(pythonCompatibleSource(pattern), `gu${flags}`);
}

function groupCount(regex: RegExp): number {
  return (new RegExp(`${regex.source}|`, "u").exec("")?.length ?? 1) - 1;
}

function normalizeKey(key: string): string {
  return key.toLowerCase().replaceAll("-", "").replaceAll("_", "");
}

// Python `urllib.parse.unquote_plus`: `+` → 공백, 연속한 `%XX`를 UTF-8(오류는 U+FFFD)로 푼다.
// 잘못된 `%` 표기는 그대로 둔다(decodeURIComponent처럼 예외를 내지 않는다).
const percentRun = /(?:%[0-9A-Fa-f]{2})+/g;
const utf8 = new TextDecoder("utf-8");
function unquotePlus(text: string): string {
  return text.replaceAll("+", " ").replace(percentRun, (run) =>
    utf8.decode(Uint8Array.from(run.slice(1).split("%"), (hex) => Number.parseInt(hex, 16))));
}

function partition(text: string, sep: string): [string, string, string] {
  const index = text.indexOf(sep);
  return index < 0 ? [text, "", ""] : [text.slice(0, index), sep, text.slice(index + sep.length)];
}

type CompiledPattern = { regex: RegExp; replace: string; groups: number };

const substrings = rules.key_substrings;
const exactKeys = new Set(rules.key_exact);
const allowKeys = new Set(rules.contract_allow_keys);
const queryExact = new Set(rules.query_param_exact);
const opaqueMin = rules.query_value_min_opaque_length;
const opaqueValue = /^[A-Za-z0-9+/=_%.-]+$/u;
const urlRegex = compile(rules.url_pattern, "");
const valuePatterns: CompiledPattern[] = rules.value_patterns.map((p) => {
  const regex = compile(p.pattern, p.flags);
  return { regex, replace: p.replace ?? rules.replacement, groups: groupCount(regex) };
});
const piiPatterns: RegExp[] = rules.pii_patterns.map((p) => compile(p.pattern, p.flags));
const templateGroup = /\{([0-9])\}/g;

/** 키 이름이 비밀을 담는 이름인가(소문자·`-`·`_` 제거 뒤 부분 문자열/정확 일치, 계약 허용 키 제외). */
export function isSensitiveKey(key: string): boolean {
  const norm = normalizeKey(key);
  if (allowKeys.has(norm)) return false;
  return exactKeys.has(norm) || substrings.some((s) => norm.includes(s));
}

function isSensitiveParam(name: string, value: string): boolean {
  const norm = normalizeKey(unquotePlus(name));
  if (queryExact.has(norm) || isSensitiveKey(norm)) return true;
  return value.length >= opaqueMin && opaqueValue.test(value);
}

function redactPairs(part: string): string {
  return part.split("&").map((pair) => {
    const [name, sep, value] = partition(pair, "=");
    return sep && isSensitiveParam(name, value) ? `${name}=${rules.replacement}` : pair;
  }).join("&");
}

/** URL query·fragment의 비밀 매개변수 값을 가린다(userinfo는 `redactText`가 처리). */
export function redactUrl(url: string): string {
  const [base, qsep, rest] = partition(url, "?");
  if (qsep) {
    const [query, fsep, fragment] = partition(rest, "#");
    let result = `${base}?${redactPairs(query)}`;
    if (fsep) result += `#${fragment.includes("=") ? redactPairs(fragment) : fragment}`;
    return result;
  }
  const [head, fsep, fragment] = partition(url, "#");
  if (fsep && fragment.includes("=")) return `${head}#${redactPairs(fragment)}`;
  return url;
}

/** 자유 텍스트: URL query → 값 패턴 → 개인정보 순서로 가린다. */
export function redactText(text: string): string {
  let out = text.replace(urlRegex, (match) => redactUrl(match));
  for (const { regex, replace, groups } of valuePatterns) {
    out = out.replace(regex, (...args: unknown[]) => replace.replace(templateGroup, (_, digit: string) => {
      const index = Number(digit);
      const group = index <= groups ? args[index] : undefined;
      return typeof group === "string" ? group : "";
    }));
  }
  for (const regex of piiPatterns) out = out.replace(regex, () => rules.pii_replacement);
  return out;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return false;
  const proto = Object.getPrototypeOf(value) as unknown;
  return proto === Object.prototype || proto === null;
}

/** JSON 호환 값을 재귀로 가린다. 비밀 키의 값(null 제외)은 통째로 치환한다. */
export function redactValue(value: unknown): unknown {
  if (typeof value === "string") return redactText(value);
  if (Array.isArray(value)) return value.map((item) => redactValue(item));
  if (isPlainObject(value)) {
    const out: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value)) {
      out[key] = item !== null && item !== undefined && isSensitiveKey(key) ? rules.replacement : redactValue(item);
    }
    return out;
  }
  return value;
}
