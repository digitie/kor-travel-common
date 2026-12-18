// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 콘솔 가림(redaction) — 클라이언트 이중 방어(설계 §10). 규칙 정본은 Python 패키지의
// redaction.json 하나이고 여기서는 생성 상수(ops-redaction.gen.ts)만 읽는다. 동작은 Python 참조
// 구현(kortravelcommon.ops.redaction)과 같아야 하며 공용 벡터 시험으로 묶는다.
import { isValidRequestId } from "./ops-explorer-model.js";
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

type CompiledPattern = { regex: RegExp; replace: string; groups: number; requires: readonly string[]; fold: boolean; skipInfra?: boolean; preUrl?: boolean; postText?: boolean };

const substrings = rules.key_substrings;
const exactKeys = new Set(rules.key_exact);
const allowKeys = new Set(rules.contract_allow_keys);
const queryExact = new Set(rules.query_param_exact);
const opaqueMin = rules.query_value_min_opaque_length;
const opaqueValue = /^[A-Za-z0-9+/=_%.-]+$/u;
const urlRegex = compile(rules.url_pattern, "");
const relativeUrlRegex = compile(rules.relative_url_pattern, "");
const compiledValuePatterns: CompiledPattern[] = rules.value_patterns.map((p) => {
  const regex = compile(p.pattern, p.flags);
  return { regex, replace: p.replace ?? rules.replacement, groups: groupCount(regex), requires: p.requires ?? [], fold: p.flags.includes("i"), preUrl: p.pre_url === true, postText: p.post_text === true };
});
const valuePatterns = compiledValuePatterns.filter((p) => !p.postText);
// `post_text` 패턴은 URL·조각으로 나눠 가린 뒤 합친 전체 텍스트에 한 번 더 건다(Python `_post`).
const postPatterns = compiledValuePatterns.filter((p) => p.postText);
const piiPatterns: CompiledPattern[] = rules.pii_patterns.map((p) => {
  const regex = compile(p.pattern, p.flags);
  return { regex, replace: rules.pii_replacement, groups: 0, requires: p.requires ?? [], fold: p.flags.includes("i"), skipInfra: p.skip_infra_ipv4 === true };
});

/** 점 4개 10진 IPv4 → 32비트 정수(Python `_ipv4_int`와 같다). */
function ipv4Int(text: string): number | null {
  const parts = text.split(".");
  if (parts.length !== 4) return null;
  let value = 0;
  for (const part of parts) {
    // 앞자리 0은 8진 해석이 갈려 받지 않는다(Python과 같다).
    if (!/^[0-9]{1,3}$/u.test(part) || Number(part) > 255 || (part.length > 1 && part.startsWith("0"))) return null;
    value = value * 256 + Number(part);
  }
  return value;
}

const infraCidrs: ReadonlyArray<readonly [number, number]> = rules.infra_ipv4_cidrs.map((cidr) => {
  const [base, , bits] = partition(cidr, "/");
  const net = ipv4Int(base);
  const width = Number(bits);
  if (net === null || !/^[0-9]+$/u.test(bits) || width < 0 || width > 32) throw new Error(`잘못된 CIDR: ${cidr}`);
  const size = 2 ** (32 - width);
  return [Math.floor(net / size) * size, size] as const;
});

/** 사설·loopback·link-local·CGNAT IPv4인가(기반 시설 주소 — 개인정보 아님). */
export function isInfraIpv4(text: string): boolean {
  const value = ipv4Int(text);
  return value !== null && infraCidrs.some(([net, size]) => value >= net && value < net + size);
}

/** 싼 사전 검사(Python `_Pattern.applies`와 같다): `requires` 문자열이 없으면 정규식을 돌리지 않는다. */
function applies(p: CompiledPattern, text: string): boolean {
  if (p.requires.length === 0) return true;
  const hay = p.fold ? text.toLowerCase() : text;
  return p.requires.some((r) => hay.includes(r));
}
const templateGroup = /\{([0-9]{1,2})\}/g; // 치환 틀의 그룹 번호(0~99, Python과 같다)

/** 키 이름이 비밀을 담는 이름인가(소문자·`-`·`_` 제거 뒤 부분 문자열/정확 일치, 계약 허용 키 제외). */
export function isSensitiveKey(key: string): boolean {
  const norm = normalizeKey(key);
  if (allowKeys.has(norm)) return false;
  return exactKeys.has(norm) || substrings.some((s) => norm.includes(s));
}

function isSensitiveParam(name: string, value: string, opaque: boolean): boolean {
  let decoded = unquotePlus(name).toLowerCase();
  if (decoded.startsWith("amp;")) decoded = decoded.slice(4); // HTML escape된 구분자(`&amp;code=`)
  // 영숫자만 남긴다(`key%20`·`key%00`·`key[]`·`X-Amz-Credential`, Python `_NON_ALNUM`).
  const norm = decoded.replace(/[^a-z0-9]/gu, "");
  // 계약 허용 키는 JSON 키에만 적용한다(`Signature=` 같은 query 서명은 가린다).
  if (queryExact.has(norm) || exactKeys.has(norm) || substrings.some((s) => norm.includes(s))) return true;
  return opaque && value.length >= opaqueMin && opaqueValue.test(value);
}

/** 매개변수 값 안의 중첩 query를 다시 읽는 깊이 상한(Python `_MAX_NESTED_QUERY`). 넘으면 값을 통째로 가린다. */
const maxNestedQuery = 8;

/**
 * `&`로 나눈 매개변수의 비밀 값을 가린다. `opaque=false`면 이름 규칙만 쓴다(Python `_redact_pairs`).
 * 비밀이 아닌 매개변수의 값 안도 다시 본다: 중첩 query와 `;` 구분 매개변수. 이미 가린 값은 그대로 둔다.
 */
function redactPairs(part: string, opaque = true, depth = 0): string {
  return part.split("&").map((pair) => {
    const [name, sep, value] = partition(pair, "=");
    if (!sep || value === rules.replacement) return pair;
    if (isSensitiveParam(name, value, opaque)) return `${name}=${rules.replacement}`;
    if (value.includes("?")) {
      return depth >= maxNestedQuery ? `${name}=${rules.replacement}` : `${name}=${redactQuery(value, opaque, depth + 1)}`;
    }
    if (value.includes(";")) return `${name}=${redactSemicolonPairs(value, opaque)}`;
    return pair;
  }).join("&");
}

function redactSemicolonPairs(value: string, opaque: boolean): string {
  return value.split(";").map((item, index) => {
    const [name, sep, sub] = partition(item, "=");
    return index && sep && sub !== rules.replacement && isSensitiveParam(name, sub, opaque)
      ? `${name}=${rules.replacement}` : item;
  }).join(";");
}

const hostRun = /^(?:\[[0-9A-Fa-f:.]*(?:%[A-Za-z0-9._~%-]+)?\]|[A-Za-z0-9._~%-]*)/u;
const infraIpv6 = /^(?:::1$|f[cd][0-9a-f]{2}:|fe[89ab][0-9a-f]:)/u;
const portOnly = /^[0-9]{0,5}$/u;
const b64Token = /^[A-Za-z0-9+/_-]+=+$/u;
const portRun = /^:[0-9]{1,5}/u;
const schemeRe = /^[A-Za-z][A-Za-z0-9+.-]{0,31}$/u;
const numericHost = /^(?:0[xX][0-9A-Fa-f]+|[0-9]+)(?:\.(?:0[xX][0-9A-Fa-f]+|[0-9]+)){0,3}$/u;

/** host 하나 — 기반 시설 IP·일반 host 이름은 그대로, 나머지는 파싱 가능한 자리표시자로(Python과 같다). */
function redactHost(host: string): string {
  // 끝의 `.`(문장 마침표·FQDN 점)은 떼고 판정한 뒤 다시 붙인다.
  const core = host.replace(/\.+$/u, "");
  if (core !== host) return core ? redactHost(core) + host.slice(core.length) : host;
  if (host.startsWith("[") && host.endsWith("]")) {
    const inner = partition(host.slice(1, -1).toLowerCase(), "%")[0]; // zone id는 판정에서 뺀다
    if (inner.startsWith("::ffff:") && ipv4Int(inner.slice(7)) !== null) {
      return isInfraIpv4(inner.slice(7)) ? host : rules.url_host_placeholder;
    }
    if (infraIpv6.test(inner)) return host; // loopback·link-local·ULA(infraIpv6)
    return inner ? rules.url_host_placeholder : host;
  }
  if (ipv4Int(host) !== null) return isInfraIpv4(host) ? host : rules.url_host_placeholder;
  if (host && numericHost.test(host)) return rules.url_host_placeholder;
  if (host && redactPlain(host) !== host) return rules.url_host_placeholder;
  return host;
}

/** `@` 앞이 userinfo인가(Python `_is_userinfo`와 같다). */
function isUserinfo(text: string): boolean {
  const cuts = [text.indexOf("?"), text.indexOf("#"), text.indexOf("=")].filter((i) => i >= 0);
  if (cuts.length === 0 || b64Token.test(text)) return true; // base64 패딩 토큰(`dGVzdA==@`)
  const cut = Math.min(...cuts);
  const colon = text.slice(0, cut).indexOf(":");
  if (colon < 0) return false;
  // 포트 숫자뿐인 `:` 뒤 + `=`가 있으면 query, 아니면 숫자로 시작하는 비밀번호로 본다.
  return !(portOnly.test(text.slice(colon + 1, cut)) && text[cut] === "?" && text.slice(cut).includes("="));
}

/** URL 하나를 파싱 가능한 모양으로 가린다(Python `redact_url`과 같다). */
export function redactUrl(url: string): string {
  const [scheme, sep, rest0] = partition(url, "://");
  if (!sep) return redactPlain(redactQuery(url));
  if (!schemeRe.test(scheme)) return redactText(url); // URL 하나가 아니라 자유 텍스트를 받았다
  let rest = rest0;
  const slash = rest.indexOf("/");
  const segment = slash < 0 ? rest : rest.slice(0, slash);
  const at = segment.lastIndexOf("@");
  let prefix = "";
  if (at >= 0) {
    if (isUserinfo(segment.slice(0, at))) {
      prefix = `${rules.url_userinfo_placeholder}@`;
      rest = rest.slice(at + 1);
    }
  }
  const host = hostRun.exec(rest)?.[0] ?? "";
  rest = rest.slice(host.length);
  const port = portRun.exec(rest)?.[0] ?? "";
  rest = rest.slice(port.length);
  return `${scheme}://${prefix}${redactHost(host)}${port}${redactPlain(redactQuery(rest))}`;
}

function redactQuery(url: string, opaque = true, depth = 0): string {
  const [base, qsep, rest] = partition(url, "?");
  if (qsep) {
    const [query, fsep, fragment] = partition(rest, "#");
    let result = `${base}?${redactPairs(query, opaque, depth)}`;
    if (fsep) result += `#${fragment.includes("=") ? redactPairs(fragment, opaque, depth) : fragment}`;
    return result;
  }
  const [head, fsep, fragment] = partition(url, "#");
  if (fsep && fragment.includes("=")) return `${head}#${redactPairs(fragment, opaque, depth)}`;
  return url;
}

/** 자유 텍스트: URL은 `redactUrl`(구조 유지)로, 그 밖은 값 패턴 → 개인정보 순서로. */
export function redactText(input: string): string {
  let out = redactTextParts(input);
  for (const pattern of postPatterns) {
    if (applies(pattern, out)) out = substitute(pattern, out);
  }
  return out;
}

function redactTextParts(input: string): string {
  if (!input.includes("://")) return redactSegment(input);
  let text = input;
  for (const pattern of valuePatterns) {
    // 값이 URL인 할당(`token=https://…`)은 URL을 나누기 전에 가린다(Python과 같다).
    if (pattern.preUrl && applies(pattern, text)) text = substituteOutsideUrls(pattern, text);
  }
  let out = "";
  let last = 0;
  for (const match of text.matchAll(urlRegex)) {
    const start = match.index ?? 0;
    out += redactSegment(text.slice(last, start)) + redactUrl(match[0]);
    last = start + match[0].length;
  }
  return out + redactSegment(text.slice(last));
}

function substitute(pattern: CompiledPattern, text: string): string {
  const { regex, replace, groups } = pattern;
  return text.replace(regex, (...args: unknown[]) => replace.replace(templateGroup, (_, digit: string) => {
    const index = Number(digit);
    const group = index <= groups ? args[index] : undefined;
    return typeof group === "string" ? group : "";
  }));
}

/** URL 밖에서 시작하는 일치만 바꾼다(Python `_sub_outside_urls`와 같다). */
function substituteOutsideUrls(pattern: CompiledPattern, text: string): string {
  const spans = [...text.matchAll(urlRegex)].map((m) => [m.index, m.index + m[0].length] as const);
  const { regex, replace, groups } = pattern;
  return text.replace(regex, (...args: unknown[]) => {
    const matched = args[0] as string;
    const offset = args[groups + 1] as number; // replace 콜백: (일치, 그룹 1..n, offset, 원문)
    if (spans.some(([start, end]) => start <= offset && offset < end)) return matched;
    return replace.replace(templateGroup, (_, digit: string) => {
      const index = Number(digit);
      const group = index <= groups ? args[index] : undefined;
      return typeof group === "string" ? group : "";
    });
  });
}

/** scheme 없는 경로+query 한 덩어리(Python `_relative_query`). */
function relativeQuery(found: string): string {
  const [head, , tail] = partition(found, "?");
  // `what?/v1/x?key=…` — 첫 `?` 앞은 경로가 아니고 뒤에 경로+query가 붙었다.
  if (!head.includes("/") && tail.includes("?") && partition(tail, "?")[0].includes("/")) {
    return `${head}?${redactQuery(tail)}`;
  }
  // 경로 없는 맨 query(`?key=…`·`a?key=…`)는 문장 속 `?`일 수 있어 이름 규칙만 쓴다.
  return head.includes("/") ? redactQuery(found) : redactQuery(found, false);
}

/** URL 밖 텍스트: scheme 없는 경로+query·맨 query의 매개변수를 먼저 가린다(Python `_redact_segment`). */
function redactSegment(input: string): string {
  const text = input.includes("?") ? input.replace(relativeUrlRegex, relativeQuery) : input;
  return redactPlain(text);
}

function redactSecrets(text: string): string {
  let out = text;
  for (const pattern of valuePatterns) {
    if (applies(pattern, out)) out = substitute(pattern, out);
  }
  return out;
}

/**
 * URL 밖·인코딩된 구분자 뒤의 매개변수(`a b&key=…`·`&amp;code=…`·JSON `\u0026key=…`, Python `_LOOSE_PARAM`).
 * 이메일 가림은 로컬 부분을 최대 64자까지 본다 — 더 긴 로컬 부분은 앞부분이 남는다(Python 모듈 설명과 같다).
 */
const looseParam = compile(String.raw`(&(?:amp;)?|\\u0026)([^=&\s"'<>#?;]{1,64})=([^&#\s"'<>]*)`, "");

/** URL 밖 맨 `&code=`의 1~10자리 숫자 값(행정구역 코드)인가(Python `_is_region_code`). */
function isRegionCode(name: string, value: string): boolean {
  let decoded = unquotePlus(name).toLowerCase();
  if (decoded.startsWith("amp;")) decoded = decoded.slice(4);
  return decoded.replace(/[^a-z0-9]/gu, "") === "code" && /^[0-9]{1,10}$/u.test(value);
}

function redactPlain(text: string): string {
  const loose = text.includes("&") || text.includes("\\u0026")
    ? text.replace(looseParam, (whole: string, lead: string, name: string, value: string) => {
      if (value === rules.replacement || !isSensitiveParam(name, value, false)) return whole;
      // URL 밖 맨 `&code=`의 숫자 값은 행정 코드로 남긴다. OAuth 코드·`key`·`sig`는 언제나 가린다.
      if (lead === "&" && isRegionCode(name, value)) return whole;
      return `${lead}${name}=${rules.replacement}`;
    })
    : text;
  let out = redactSecrets(loose);
  for (const pattern of piiPatterns) {
    if (!applies(pattern, out)) continue;
    out = out.replace(pattern.regex, (m: string) => (pattern.skipInfra && isInfraIpv4(m) ? m : rules.pii_replacement));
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
  return isPlainObject(value) ? redactObject(value) : value;
}

/** 관측 행의 요청 ID도 비밀 키·값 규칙을 먼저 적용하고 형식이 맞을 때만 개인정보 판정을 건너뛴다. */
export function redactRequestId(value: string): string {
  if (isSensitiveKey("request_id")) return rules.replacement;
  if (!isValidRequestId(value)) return redactText(value);
  return redactSecrets(value) === value ? value : rules.replacement;
}

function redactObject(value: Record<string, unknown>, requestId?: string) {
  const out = Object.create(null) as Record<string, unknown>;
  for (const [key, item] of Object.entries(value)) {
    if (item !== null && item !== undefined && isSensitiveKey(key)) out[key] = rules.replacement;
    else if (key === "request_id" && requestId !== undefined && item === requestId) {
      out[key] = redactRequestId(requestId);
    } else out[key] = redactValue(item);
  }
  return out;
}

/** 로그·호출 행의 최상위 요청 ID는 형식이 맞으면 값 패턴의 부분 치환에서 제외한다(기본 전화번호 규칙은 UUID에 맞지 않는다). 중첩 값은 일반 가림을 거친다. */
export function redactObservation(row: { request_id?: string | null }): ReturnType<typeof toJsonValue> {
  const json = toJsonValue(row);
  if (!json.ok) return json;
  const id = isPlainObject(row) ? Object.getOwnPropertyDescriptor(row, "request_id")?.value : undefined;
  const value = isPlainObject(json.value)
    ? redactObject(json.value, typeof id === "string" ? id : undefined)
    : redactValue(json.value);
  return { ok: true, value };
}
