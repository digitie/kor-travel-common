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
const pyStripRegex = new RegExp(`^[${PY_WHITESPACE}]+|[${PY_WHITESPACE}]+$`, "gu");

/** Python `str.strip()`과 같은 공백 집합으로 앞뒤를 자른다(사유 길이 판정을 서버와 맞춘다). */
export function pyStrip(text: string): string {
  return text.replace(pyStripRegex, "");
}

// Python `re.IGNORECASE`는 `i`를 `ı`(U+0131)·`İ`(U+0130)와 같게 본다. JavaScript `iu`의 simple case
// folding은 둘을 묶지 않으므로 i 문자와 i를 담는 문자 집합에 두 문자를 더한다(ſ·K는 양쪽이 이미 같다).
const DOTTED_I = "\\u0130\\u0131";

function pythonCompatibleSource(pattern: string, ignoreCase: boolean): string {
  let out = "";
  let classBody: string | null = null;
  for (let i = 0; i < pattern.length; i += 1) {
    const ch = pattern[i] ?? "";
    let token = ch;
    if (ch === "\\") {
      const next = pattern[i + 1] ?? "";
      token = next === "s" ? (classBody !== null ? PY_WHITESPACE : `[${PY_WHITESPACE}]`) : ch + next;
      i += 1;
    } else if (ch === "[" && classBody === null) {
      classBody = "";
      continue;
    } else if (ch === "]" && classBody !== null) {
      const body = classBody;
      const negate = body.startsWith("^") ? "^" : "";
      const items = body.slice(negate.length);
      const probe = new RegExp(`[${items}]`, "u");
      const coversI = ignoreCase && (probe.test("i") || probe.test("I"));
      // 끝의 `-`가 범위로 바뀌지 않게 앞에 넣는다.
      out += `[${negate}${coversI ? DOTTED_I : ""}${items}]`;
      classBody = null;
      continue;
    } else if (ignoreCase && classBody === null && (ch === "i" || ch === "I")) {
      token = `[iI${DOTTED_I}]`;
    }
    if (classBody !== null) classBody += token;
    else out += token;
  }
  return out;
}

function compile(pattern: string, flags: string): RegExp {
  for (const flag of flags) {
    if (flag !== "i") throw new Error(`지원하지 않는 정규식 flag: ${flag}`);
  }
  return new RegExp(pythonCompatibleSource(pattern, flags.includes("i")), `gu${flags}`);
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

type CompiledPattern = { regex: RegExp; replace: string; groups: number; requires: readonly string[]; fold: boolean };

const substrings = rules.key_substrings;
const exactKeys = new Set(rules.key_exact);
const allowKeys = new Set(rules.contract_allow_keys);
const queryExact = new Set(rules.query_param_exact);
const opaqueMin = rules.query_value_min_opaque_length;
const opaqueValue = /^[A-Za-z0-9+/=_%.-]+$/u;
const urlRegex = compile(rules.url_pattern, "");
const valuePatterns: CompiledPattern[] = rules.value_patterns.map((p) => {
  const regex = compile(p.pattern, p.flags);
  return { regex, replace: p.replace ?? rules.replacement, groups: groupCount(regex), requires: p.requires ?? [], fold: p.flags.includes("i") };
});
const piiPatterns: CompiledPattern[] = rules.pii_patterns.map((p) => {
  const regex = compile(p.pattern, p.flags);
  return { regex, replace: rules.pii_replacement, groups: 0, requires: p.requires ?? [], fold: p.flags.includes("i") };
});

/** 싼 사전 검사(Python `_Pattern.applies`와 같다): `requires` 문자열이 없으면 정규식을 돌리지 않는다. */
function applies(p: CompiledPattern, text: string): boolean {
  if (p.requires.length === 0) return true;
  const hay = p.fold ? text.toLowerCase() : text;
  return p.requires.some((r) => hay.includes(r));
}
const templateGroup = /\{([0-9])\}/g;

/** 키 이름이 비밀을 담는 이름인가(소문자·`-`·`_` 제거 뒤 부분 문자열/정확 일치, 계약 허용 키 제외). */
export function isSensitiveKey(key: string): boolean {
  const norm = normalizeKey(key);
  if (allowKeys.has(norm)) return false;
  return exactKeys.has(norm) || substrings.some((s) => norm.includes(s));
}

function isSensitiveParam(name: string, value: string): boolean {
  const norm = normalizeKey(unquotePlus(name));
  // 계약 허용 키는 JSON 키에만 적용한다(`Signature=` 같은 query 서명은 가린다).
  if (queryExact.has(norm) || exactKeys.has(norm) || substrings.some((s) => norm.includes(s))) return true;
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
  let out = text.includes("://") ? text.replace(urlRegex, (match) => redactUrl(match)) : text;
  for (const pattern of valuePatterns) {
    if (!applies(pattern, out)) continue;
    const { regex, replace, groups } = pattern;
    out = out.replace(regex, (...args: unknown[]) => replace.replace(templateGroup, (_, digit: string) => {
      const index = Number(digit);
      const group = index <= groups ? args[index] : undefined;
      return typeof group === "string" ? group : "";
    }));
  }
  for (const pattern of piiPatterns) {
    if (applies(pattern, out)) out = out.replace(pattern.regex, () => rules.pii_replacement);
  }
  return out;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return false;
  const proto = Object.getPrototypeOf(value) as unknown;
  return proto === Object.prototype || proto === null;
}

/** JSON 왕복(`toJSON` 반영). 순환·BigInt 등으로 직렬화할 수 없으면 `ok: false`. */
export function toJsonValue(value: unknown): { ok: true; value: unknown } | { ok: false } {
  try {
    const text = JSON.stringify(value);
    return text === undefined ? { ok: true, value: undefined } : { ok: true, value: JSON.parse(text) as unknown };
  } catch {
    return { ok: false };
  }
}

/**
 * JSON 호환 값을 재귀로 가린다. 비밀 키의 값(null 제외)은 통째로 치환한다.
 * 일반 객체가 아닌 값(클래스 인스턴스·다른 realm 객체 등)은 JSON.stringify가 출력하는 모양으로
 * 먼저 바꾼 뒤 가린다. 바꿀 수 없으면 통째로 치환한다(fail closed).
 */
export function redactValue(value: unknown): unknown {
  if (typeof value === "string") return redactText(value);
  if (value !== null && typeof value === "object" && !Array.isArray(value) && !isPlainObject(value)) {
    const json = toJsonValue(value);
    return json.ok ? redactValue(json.value) : rules.replacement;
  }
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
