// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b kor-travel-geo-ui/lib/request-ip.ts (GPL-3.0-only)
// Derived-From: kor-travel-transport@2a85eb67 packages/kor-travel-transport-admin/frontend/lib/origin.ts
// Derived-From: kor-travel-weather@b54d0535 packages/kor-travel-weather-admin/frontend/app/api/auth/login/route.ts
// Modified: 2026-12-17 — 앱 환경 변수 이름을 빼고 옵션으로 받는다. 프록시 단 수·공개 origin·Origin 부재 허용을 호출자가 정한다.

/**
 * 서버 전용. 관리 UI의 Route Handler와 미들웨어가 요청에서 신뢰할 수 있는 값만 읽게 한다.
 * Next.js를 import하지 않으므로 `NextRequest`와 표준 `Request` 모두에 쓸 수 있다.
 */

export type HeaderReader = { get(name: string): string | null };
export type RequestHeadersLike = { headers: HeaderReader; url?: string };

const MAX_IP_LENGTH = 64;
const MAX_TRUSTED_HOPS = 16;

/**
 * 단 수 설정의 원문을 고른다. 새 이름의 값이 비었을 때만 옛 이름의 값을 쓴다. 새 이름이 `"0"`이면 0이다. 결과는
 * `parseTrustedProxyHops`나 `admin-auth`의 `trustedProxyHops`에 넘긴다.
 */
export function trustedProxyHopsSetting(current: string | undefined, legacy: string | undefined): string | undefined {
  return current?.trim() ? current : legacy;
}

/**
 * 신뢰하는 리버스 프록시 단 수를 해석한다. 빈 값·해석 불가 값은 0(헤더 불신)이다.
 * 기존 앱의 참·거짓 플래그(`true`·`on`·`yes`·`1`)는 1단으로 읽는다.
 */
export function parseTrustedProxyHops(raw: string | null | undefined): number {
  const value = (raw ?? "").trim().toLowerCase();
  if (!value) return 0;
  if (value === "true" || value === "on" || value === "yes") return 1;
  if (!/^[0-9]{1,2}$/.test(value)) return 0;
  const hops = Number(value);
  return hops <= MAX_TRUSTED_HOPS ? hops : 0;
}

const IPV4_RE = /^(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?:\.(?!$)|$)){4}$/;

/** 16비트 여덟 묶음. IPv6가 아니면 null이다. */
function ipv6Groups(value: string): number[] | null {
  if (!/^[0-9a-f:.]+$/i.test(value) || !value.includes(":")) return null;
  let host: string;
  try {
    host = new URL(`http://[${value}]/`).hostname.slice(1, -1);
  } catch {
    return null;
  }
  const [head, tail] = host.split("::").map((part) => part.split(":").filter(Boolean).map((group) => parseInt(group, 16)));
  return tail ? [...head!, ...Array<number>(8 - head!.length - tail.length).fill(0), ...tail] : head!;
}

/**
 * 주소를 한 가지 표기로 맞춘다. 포트, 대괄호, zone을 떼고 IPv4가 든 IPv6(`::ffff:`)는 IPv4로 바꾼다. 주소로 읽을 수
 * 없으면 null이다. Python의 `kortravelcommon.web.client_ip.parse_ip`와 같은 규칙이다.
 */
export function normalizeClientIp(raw: string | null | undefined): string | null {
  const value = raw?.trim();
  if (!value || value.length > MAX_IP_LENGTH) return null;
  const v4 = /^([0-9.]+)(?::[0-9]{1,5})?$/.exec(value);
  if (v4) return IPV4_RE.test(v4[1]!) ? v4[1]! : null;
  const inner = /^\[([^[\]]+)\](?::[0-9]{1,5})?$/.exec(value)?.[1] ?? value;
  const groups = ipv6Groups(inner.replace(/%[0-9A-Za-z._~-]+$/, ""));
  if (!groups) return null;
  if (groups.slice(0, 5).every((group) => group === 0) && groups[5] === 0xffff) {
    return groups.slice(6).flatMap((group) => [group >> 8, group & 0xff]).join(".");
  }
  return new URL(`http://[${groups.map((group) => group.toString(16)).join(":")}]/`).hostname.slice(1, -1);
}

/**
 * 한 접속자로 셀 묶음. IPv4는 주소 하나, IPv6는 한 회선이 받는 `/64`다. 주소로 읽을 수 없으면 null이다. 앱의
 * 저장소가 직접 묶음을 만들 때도 이 함수를 쓴다.
 */
export function clientIpBucket(raw: string | null | undefined): string | null {
  const ip = normalizeClientIp(raw);
  if (!ip?.includes(":")) return ip;
  return `${ipv6Groups(ip)!.slice(0, 4).map((group) => group.toString(16)).join(":")}::/64`;
}

export type TrustedClientIpOptions = {
  /** 앞단 리버스 프록시 수. 0이면 전달 헤더를 믿지 않고 null을 돌려준다. */
  trustedProxyHops: number;
  /**
   * XFF가 비었을 때만 읽는 단일 값 헤더(예: `x-real-ip`). XFF가 있으면 XFF가 우선이므로, 앞단
   * 프록시가 XFF도 덮어쓰거나 추가하는 구성에서만 지정한다(아니면 클라이언트가 보낸 XFF가 이긴다).
   */
  realIpHeader?: string;
};

/**
 * 위조할 수 없는 클라이언트 IP를 고른다. 각 프록시가 직전 peer를 XFF 끝에 덧붙인다고 보고
 * 오른쪽에서 N번째 값을 쓴다. 클라이언트가 왼쪽에 값을 끼워 넣어도 결과가 바뀌지 않는다.
 * 결과는 `normalizeClientIp`로 맞춘 표기이고, 신뢰할 값이 없거나 주소로 읽을 수 없으면 null이다.
 */
export function trustedClientIp(
  request: RequestHeadersLike,
  options: TrustedClientIpOptions,
): string | null {
  const hops = options.trustedProxyHops;
  if (!Number.isInteger(hops) || hops <= 0) return null;
  const chain = (request.headers.get("x-forwarded-for") ?? "")
    .split(",")
    .map((entry) => entry.trim())
    .filter((entry) => entry.length > 0);
  let candidate: string | undefined;
  if (chain.length > 0) {
    candidate = chain.length >= hops ? chain[chain.length - hops] : undefined;
  } else if (options.realIpHeader) {
    candidate = request.headers.get(options.realIpHeader)?.trim();
  }
  return normalizeClientIp(candidate);
}

/**
 * Origin 한 개를 `scheme://host[:port]`로 정규화한다. 경로·질의·자격 증명·비표준 호스트는 거절한다.
 */
export function normalizeOrigin(value: string | null | undefined): string | null {
  const raw = (value ?? "").trim();
  // URL 파서가 상위 경로나 비표준 IPv4 표기를 지우기 전에 형식부터 거른다.
  const match = /^https?:\/\/(\[[a-f0-9:.]+\]|[a-z0-9.-]+)(?::[0-9]{1,5})?\/?$/i.exec(raw);
  if (!match) return null;
  const host = match[1]!.toLowerCase();
  try {
    const parsed = new URL(raw);
    if (parsed.port === "0") return null;
    if (
      !host.startsWith("[") &&
      (parsed.hostname !== host ||
        host.length > 253 ||
        host.split(".").some((label) => !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)))
    ) {
      return null;
    }
    return parsed.origin;
  } catch {
    return null;
  }
}

/** 쉼표로 구분한 공개 origin 설정을 정규화한다. 잘못된 항목은 버린다. */
export function parseOriginList(raw: string | readonly string[] | null | undefined): string[] {
  const parts = typeof raw === "string" ? raw.split(",") : [...(raw ?? [])];
  const result = new Set<string>();
  for (const part of parts) {
    const origin = normalizeOrigin(part);
    if (origin) result.add(origin);
  }
  return [...result];
}

function firstHeaderValue(value: string | null | undefined): string | null {
  return value?.split(",")[0]?.trim() || null;
}

export type ForwardedHeaderOptions = {
  /** 앞단 프록시가 `x-forwarded-proto`·`x-forwarded-host`를 덮어쓸 때만 참으로 둔다. */
  trustForwardedHeaders?: boolean;
};

/** 요청이 도착한 origin. 프록시 헤더는 신뢰할 때만 쓴다. 알 수 없으면 null이다. */
export function requestOrigin(
  request: RequestHeadersLike,
  options: ForwardedHeaderOptions = {},
): string | null {
  let url: URL | null;
  try {
    url = request.url ? new URL(request.url) : null;
  } catch {
    url = null;
  }
  const trust = options.trustForwardedHeaders === true;
  const proto =
    (trust ? firstHeaderValue(request.headers.get("x-forwarded-proto")) : null) ??
    url?.protocol.replace(":", "") ??
    null;
  const host =
    (trust ? firstHeaderValue(request.headers.get("x-forwarded-host")) : null) ??
    firstHeaderValue(request.headers.get("host")) ??
    url?.host ??
    null;
  if (!proto || !host) return null;
  return normalizeOrigin(`${proto.toLowerCase()}://${host}`);
}

export type SameOriginOptions = ForwardedHeaderOptions & {
  /** 브라우저가 보낼 수 있는 공개 origin 목록(TLS 종단 프록시 뒤 https 도메인 등). */
  publicOrigins?: readonly string[];
  /** 요청 host로 재구성한 origin과 같으면 허용한다. 기본 참. */
  matchRequestOrigin?: boolean;
  /**
   * `Origin` 헤더가 없을 때 허용할지. 기본 거짓이다. 브라우저는 상태 변경 요청에 항상
   * Origin을 붙이므로 정상 흐름에는 영향이 없다.
   */
  allowMissingOrigin?: boolean;
};

/**
 * 상태를 바꾸는 요청의 CSRF 방어. 브라우저가 붙인 `Origin`을 공개 origin 목록 또는
 * 요청이 도착한 origin과 비교한다. `Sec-Fetch-Site: cross-site`는 항상 거절한다.
 */
export function isSameOriginRequest(
  request: RequestHeadersLike,
  options: SameOriginOptions = {},
): boolean {
  if (request.headers.get("sec-fetch-site")?.trim().toLowerCase() === "cross-site") return false;
  const header = request.headers.get("origin");
  if (header === null || header.trim() === "") return options.allowMissingOrigin === true;
  const origin = normalizeOrigin(header);
  if (!origin) return false;
  if (parseOriginList(options.publicOrigins ?? []).includes(origin)) return true;
  if (options.matchRequestOrigin === false) return false;
  return requestOrigin(request, options) === origin;
}

const STATE_CHANGING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/** CSRF 검사가 필요한 method인지. */
export function isStateChangingMethod(method: string): boolean {
  return STATE_CHANGING_METHODS.has(method.toUpperCase());
}

export type HttpsRequestOptions = ForwardedHeaderOptions & {
  /**
   * 참이면 항상 HTTPS로 본다(운영 권장: `process.env.NODE_ENV === "production"`, Weather·Map 원본과
   * 같다). 거짓이면 신뢰 전달 헤더·요청 URL로 판정한다.
   */
  forceSecure?: boolean;
};

/** 세션 쿠키에 `Secure`를 붙일지 판정한다. */
export function isHttpsRequest(
  request: RequestHeadersLike | null | undefined,
  options: HttpsRequestOptions = {},
): boolean {
  // 운영 강제값이 참이면 항상 Secure다. TLS 종단 프록시 뒤의 Next는 요청 URL을 http로
  // 재구성하므로 이 값이 URL·전달 헤더보다 우선해야 운영 쿠키에서 Secure가 빠지지 않는다.
  if (options.forceSecure === true) return true;
  if (request && options.trustForwardedHeaders === true) {
    const forwarded = firstHeaderValue(request.headers.get("x-forwarded-proto"));
    if (forwarded) return forwarded.toLowerCase() === "https";
  }
  if (request?.url) {
    try {
      return new URL(request.url).protocol === "https:";
    } catch {
      return false;
    }
  }
  return false;
}

export type BodyRequestLike = {
  headers: HeaderReader;
  body: ReadableStream<Uint8Array> | null;
};

/**
 * 본문을 최대 `maxBytes`까지만 읽는다. 선언 길이나 실제 바이트가 넘으면 읽기를 멈추고 null이다.
 */
export async function readBoundedText(
  request: BodyRequestLike,
  maxBytes: number,
): Promise<string | null> {
  const declared = request.headers.get("content-length");
  if (declared !== null && declared.trim() !== "") {
    const length = Number(declared);
    if (!Number.isFinite(length) || length < 0 || length > maxBytes) return null;
  }
  const reader = request.body?.getReader();
  if (!reader) return "";
  const decoder = new TextDecoder();
  let total = 0;
  let text = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return text + decoder.decode();
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel().catch(() => undefined);
        return null;
      }
      text += decoder.decode(value, { stream: true });
    }
  } catch {
    await reader.cancel().catch(() => undefined);
    return null;
  }
}

export type BoundedJsonResult =
  | { ok: true; value: Record<string, unknown> }
  | { ok: false; reason: "too-large" | "invalid" };

/** 크기 상한 안의 JSON 객체 본문만 받는다(로그인 요청 등). */
export async function readBoundedJsonObject(
  request: BodyRequestLike,
  maxBytes: number,
): Promise<BoundedJsonResult> {
  const raw = await readBoundedText(request, maxBytes);
  if (raw === null) return { ok: false, reason: "too-large" };
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { ok: false, reason: "invalid" };
    }
    return { ok: true, value: parsed as Record<string, unknown> };
  } catch {
    return { ok: false, reason: "invalid" };
  }
}
