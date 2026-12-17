// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-admin/frontend/src/lib/proxy.ts (GPL-3.0-or-later)
// Origin: kor-travel-geo@fa8f1e7b kor-travel-geo-ui/lib/proxy.ts (GPL-3.0-only)
// Origin: kor-travel-concierge@6944497 frontend/src/app/api/v1/[...path]/route.ts (GPL-3.0-or-later)
// Derived-From: buildProxyTarget, forwardedProxyHeaders, filteredResponseHeaders, buildProxyRequestInit, proxy
// Modified: 2026-12-17 — 허용 경로·헤더·행위자 헤더를 옵션으로 받고 세션 확인·취소·시간 초과 처리를 한 handler로 묶는다.

/**
 * 서버 전용. 관리 UI의 BFF(브라우저 → same-origin Route Handler → 내부 API) 프록시.
 *
 * - 대상 경로는 segment 단위로 다시 인코딩하고 허용한 접두로만 보낸다(경로 탈출·다른 origin 차단).
 * - 요청 헤더는 허용 목록만 전달하고 행위자·내부 비밀 헤더는 서버가 새로 붙인다.
 * - 응답 헤더도 허용 목록만 돌려준다. `content-encoding`·`content-length`는 런타임이 다시 정한다.
 * - 브라우저 취소는 내부 요청까지 전파하고 499로 흡수한다.
 */

export type BffTargetErrorCode = "ADMIN_PROXY_INTERNAL_BASE_INVALID" | "ADMIN_PROXY_TARGET_REJECTED";

export class BffTargetError extends Error {
  constructor(
    public readonly status: 400 | 502,
    public readonly code: BffTargetErrorCode,
    message: string,
  ) {
    super(message);
    this.name = "BffTargetError";
  }
}

export type BffTargetOptions = {
  /** 허용 경로 접두. 기본 `["/v1/"]`. */
  allowPrefixes?: readonly string[];
  /** 접두 외에 정확히 허용할 경로(예: `/health`). */
  allowExact?: readonly string[];
};

const ALLOWED_BASE_PROTOCOLS = new Set(["http:", "https:"]);

function rejected(): BffTargetError {
  return new BffTargetError(400, "ADMIN_PROXY_TARGET_REJECTED", "proxy target path is invalid");
}

function parseInternalBase(internalBase: string): URL {
  let base: URL;
  try {
    base = new URL(internalBase);
  } catch {
    throw new BffTargetError(502, "ADMIN_PROXY_INTERNAL_BASE_INVALID", "proxy internal base is invalid");
  }
  if (!ALLOWED_BASE_PROTOCOLS.has(base.protocol) || base.username || base.password) {
    throw new BffTargetError(502, "ADMIN_PROXY_INTERNAL_BASE_INVALID", "proxy internal base is invalid");
  }
  return base;
}

/**
 * catch-all route의 segment로 내부 대상 URL을 만든다. segment에 `/`·`\`·`.`/`..`·제어 문자가 있으면
 * 거절한다. 내부 기준 주소의 경로 접두는 쓰지 않고 origin만 쓴다.
 */
export function buildBffTarget(
  segments: readonly string[],
  search: string,
  internalBase: string,
  options: BffTargetOptions = {},
): URL {
  const base = parseInternalBase(internalBase);
  const encoded = segments.map((segment) => {
    let decoded: string;
    try {
      decoded = decodeURIComponent(segment);
    } catch {
      throw rejected();
    }
    // eslint-disable-next-line no-control-regex
    if (!decoded || decoded === "." || decoded === ".." || /[/\\\u0000-\u001f\u007f]/.test(decoded)) {
      throw rejected();
    }
    return encodeURIComponent(decoded);
  });
  let target: URL;
  try {
    target = new URL(`/${encoded.join("/")}`, base.origin);
  } catch {
    throw rejected();
  }
  target.search = search.startsWith("?") || search === "" ? search : `?${search}`;
  if (target.origin !== base.origin) throw rejected();
  const prefixes = options.allowPrefixes ?? ["/v1/"];
  const exact = options.allowExact ?? [];
  if (exact.includes(target.pathname) || prefixes.some((prefix) => target.pathname.startsWith(prefix))) {
    return target;
  }
  throw rejected();
}

/** 기본 전달 요청 헤더. 쿠키·인증·전달 체인·요청 ID는 넘기지 않는다. */
export const DEFAULT_BFF_REQUEST_HEADERS: readonly string[] = [
  "accept",
  "accept-language",
  "content-type",
  "idempotency-key",
  "if-match",
  "if-none-match",
  "user-agent",
];

/** 기본 전달 응답 헤더. */
export const DEFAULT_BFF_RESPONSE_HEADERS: readonly string[] = [
  "cache-control",
  "content-disposition",
  "content-type",
  "etag",
  "idempotency-replayed",
  "last-modified",
  "retry-after",
  "x-request-id",
];

/**
 * 허용 목록의 요청 헤더만 복사하고 `set`의 값을 덮어쓴다. `set`에서 값이 비면 그 헤더를 넣지 않는다.
 */
export function forwardBffRequestHeaders(
  source: Headers,
  options: { allow?: readonly string[]; set?: Record<string, string | null | undefined> } = {},
): Headers {
  const allow = new Set((options.allow ?? DEFAULT_BFF_REQUEST_HEADERS).map((name) => name.toLowerCase()));
  const headers = new Headers();
  source.forEach((value, key) => {
    if (allow.has(key.toLowerCase())) headers.set(key, value);
  });
  for (const [key, value] of Object.entries(options.set ?? {})) {
    if (value === null || value === undefined || value === "") headers.delete(key);
    else headers.set(key, value);
  }
  return headers;
}

/** 허용 목록의 응답 헤더만 복사한다. */
export function filterBffResponseHeaders(
  upstream: Headers,
  options: { allow?: readonly string[] } = {},
): Headers {
  const allow = new Set((options.allow ?? DEFAULT_BFF_RESPONSE_HEADERS).map((name) => name.toLowerCase()));
  const headers = new Headers();
  upstream.forEach((value, key) => {
    if (allow.has(key.toLowerCase())) headers.set(key, value);
  });
  return headers;
}

export type BffRequestInit = RequestInit & { duplex?: "half" };

/** 스트리밍 본문과 취소 신호를 포함한 내부 요청 설정. 리디렉션은 따라가지 않는다. */
export function buildBffRequestInit(
  method: string,
  headers: Headers,
  body: ReadableStream<Uint8Array> | null,
  signal?: AbortSignal,
): BffRequestInit {
  const init: BffRequestInit = { method, headers, cache: "no-store", redirect: "manual", signal };
  const upper = method.toUpperCase();
  if (upper !== "GET" && upper !== "HEAD" && body !== null) {
    init.body = body;
    init.duplex = "half";
  }
  return init;
}

/** BFF 오류 응답(RFC 9457 problem+json). */
export function bffProblem(status: number, code: string, detail: string, headers?: Record<string, string>): Response {
  return new Response(JSON.stringify({ type: "about:blank", title: code, status, detail, code }), {
    status,
    headers: { "content-type": "application/problem+json", "cache-control": "no-store", ...headers },
  });
}

/** 인가 결과. `headers`는 내부 요청에 붙일 행위자·내부 비밀 헤더다. */
export type BffAuthorization = { headers?: Record<string, string | null | undefined> } | Response;

export type BffHandlerOptions = BffTargetOptions & {
  /** 내부 API 기준 주소. 함수면 요청마다 읽는다. */
  internalBase: string | (() => string);
  /** 세션을 확인하고 내부 요청 헤더를 돌려준다. `Response`를 돌려주면 그대로 응답한다. */
  authorize: (request: Request) => Promise<BffAuthorization> | BffAuthorization;
  requestHeaders?: readonly string[];
  responseHeaders?: readonly string[];
  /** 브라우저 값을 버리고 새로 발급할 요청 ID 헤더. 빈 문자열이면 붙이지 않는다. 기본 `x-request-id`. */
  requestIdHeader?: string;
  /** 내부 요청 시간 상한. 넘으면 504. 기본 없음. */
  timeoutMs?: number;
  fetch?: typeof fetch;
};

/**
 * catch-all Route Handler 하나로 쓰는 BFF 프록시를 만든다.
 *
 * ```ts
 * const proxy = createBffHandler({ internalBase, authorize });
 * export async function GET(request: Request, context: { params: Promise<{ path: string[] }> }) {
 *   return proxy(request, (await context.params).path);
 * }
 * ```
 */
export function createBffHandler(options: BffHandlerOptions) {
  if (typeof window !== "undefined" && typeof document !== "undefined") {
    throw new Error("createBffHandler는 서버 전용입니다.");
  }
  const requestIdHeader = options.requestIdHeader ?? "x-request-id";

  return async function handle(request: Request, segments: readonly string[]): Promise<Response> {
    let target: URL;
    try {
      const base = typeof options.internalBase === "function" ? options.internalBase() : options.internalBase;
      target = buildBffTarget(segments, new URL(request.url).search, base, options);
    } catch (error) {
      if (error instanceof BffTargetError) return bffProblem(error.status, error.code, error.message);
      throw error;
    }
    let authorization: BffAuthorization;
    try {
      authorization = await options.authorize(request);
    } catch {
      return bffProblem(503, "ADMIN_PROXY_AUTH_UNAVAILABLE", "authorization is unavailable", { "retry-after": "1" });
    }
    if (authorization instanceof Response) return authorization;

    const set: Record<string, string | null | undefined> = { ...authorization.headers };
    if (requestIdHeader) set[requestIdHeader] = crypto.randomUUID();
    const headers = forwardBffRequestHeaders(request.headers, { allow: options.requestHeaders, set });

    const controller = new AbortController();
    const onAbort = () => controller.abort();
    request.signal?.addEventListener("abort", onAbort, { once: true });
    // 인가를 기다리는 동안 이미 취소된 요청은 내부 API로 보내지 않는다.
    if (request.signal?.aborted) return new Response(null, { status: 499 });
    let timedOut = false;
    const timer =
      options.timeoutMs !== undefined
        ? setTimeout(() => {
            timedOut = true;
            controller.abort();
          }, options.timeoutMs)
        : undefined;
    try {
      const upstream = await (options.fetch ?? fetch)(
        target,
        buildBffRequestInit(request.method, headers, request.body, controller.signal),
      );
      const responseHeaders = filterBffResponseHeaders(upstream.headers, { allow: options.responseHeaders });
      if (upstream.status >= 300 && upstream.status < 400) {
        // 내부 API의 리디렉션 위치를 브라우저에 노출하지 않는다.
        await upstream.body?.cancel().catch(() => undefined);
        return bffProblem(502, "ADMIN_PROXY_UPSTREAM_REDIRECT", "upstream redirect is not allowed");
      }
      return new Response(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders,
      });
    } catch {
      if (request.signal?.aborted) return new Response(null, { status: 499 });
      if (timedOut) return bffProblem(504, "ADMIN_PROXY_UPSTREAM_TIMEOUT", "upstream timed out");
      return bffProblem(502, "ADMIN_PROXY_UPSTREAM_UNAVAILABLE", "upstream is unavailable");
    } finally {
      // 시간 상한은 응답 헤더까지다. 취소 연결은 본문 스트리밍 중에도 유지해 브라우저 취소가
      // 내부 연결을 닫게 한다(once 리스너라 요청과 함께 회수된다).
      if (timer !== undefined) clearTimeout(timer);
    }
  };
}

export type BffHandler = ReturnType<typeof createBffHandler>;
