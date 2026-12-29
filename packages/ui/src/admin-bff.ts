// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-admin/frontend/src/lib/proxy.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-geo@fa8f1e7b kor-travel-geo-ui/lib/proxy.ts
// Derived-From: kor-travel-concierge@6944497 frontend/src/app/api/v1/[...path]/route.ts
// Modified: 2026-12-17 — 허용 경로·헤더·행위자 헤더를 옵션으로 받고 세션 확인·취소·시간 초과 처리를 한 handler로 묶는다.
// Modified: 2026-12-18 — 경로별 시간 상한·dispatch 설정, upstream 관측 hook, 대상 거절 상태 코드(Geo 2단계 gap).
// Modified: 2026-12-30 — 한 번 디코딩한 뒤 남은 %HH와 짝 없는 서로게이트를 대상 경로 오류로 처리한다.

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
  return new BffTargetError(400, "ADMIN_PROXY_TARGET_REJECTED", "프록시 대상 경로가 올바르지 않습니다.");
}

function parseInternalBase(internalBase: string): URL {
  let base: URL;
  try {
    base = new URL(internalBase);
  } catch {
    throw new BffTargetError(502, "ADMIN_PROXY_INTERNAL_BASE_INVALID", "내부 API 주소 설정이 올바르지 않습니다.");
  }
  if (!ALLOWED_BASE_PROTOCOLS.has(base.protocol) || base.username || base.password) {
    throw new BffTargetError(502, "ADMIN_PROXY_INTERNAL_BASE_INVALID", "내부 API 주소 설정이 올바르지 않습니다.");
  }
  return base;
}

/**
 * catch-all route의 segment로 내부 대상 URL을 만든다. 디코딩 후 segment에 `/`·`\`·`.`/`..`·제어 문자·%HH가 있으면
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
    try {
      const decoded = decodeURIComponent(segment);
      // 한 번 풀고도 %HH가 남으면 다음 디코딩에서 경로의 의미가 바뀔 수 있다.
      // eslint-disable-next-line no-control-regex
      if (!decoded || decoded === "." || decoded === ".." || /[/\\\u0000-\u001f\u007f]|%[0-9a-f]{2}/i.test(decoded)) {
        throw rejected();
      }
      return encodeURIComponent(decoded);
    } catch (error) {
      if (error instanceof URIError) throw rejected();
      throw error;
    }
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

/** 경로별 설정을 고를 때 받는 요청 정보. `pathname`은 검증을 마친 내부 경로(질의 제외)다. */
export type BffRoute = { method: string; pathname: string };

/** upstream 호출 한 번의 관측값. 질의·헤더·본문은 담지 않는다(비밀이 지표 label로 새지 않게). */
export type BffUpstreamEvent = BffRoute & {
  /**
   * upstream 응답 상태. 응답을 받지 못했으면 null. BFF가 응답을 거절했으면(`rejected`) 브라우저에 실제로 보낸
   * 상태(502)이고, upstream 원 상태는 `upstreamStatus`에 있다 — 거절한 3xx가 정상 응답으로 집계되지 않게.
   * 예외: 응답을 받은 뒤 전달 준비 중에 예외가 나면(정상 경로에서는 일어나지 않는다) 받은 upstream 상태를
   * `rejected` 없이 싣는다. 이때 브라우저에는 502·499·504가 간다.
   */
  status: number | null;
  /** `response`: 응답 헤더를 받음 · `timeout`: 시간 상한 · `aborted`: 브라우저 취소 · `unavailable`: 연결 실패. */
  outcome: "response" | "timeout" | "aborted" | "unavailable";
  /** 요청을 보낸 뒤 응답 헤더(또는 실패)까지 걸린 ms. */
  durationMs: number;
  /**
   * BFF가 받은 upstream 응답을 전달하지 않고 거절한 이유. `redirect`: 3xx·따라간 리디렉션·다른 origin 응답을
   * 502 `ADMIN_PROXY_UPSTREAM_REDIRECT`로 막았다. 거절하지 않았으면 없다.
   */
  rejected?: "redirect";
  /** `rejected`일 때 upstream이 실제로 돌려준 상태(예: 302). */
  upstreamStatus?: number;
};

/** setTimeout 상한(2^31−1 ms). 넘으면 런타임이 1ms로 바꿔 곧바로 504가 된다 — 경로 함수가 넘긴 값은 "상한 없음"으로 본다. */
const MAX_TIMER_MS = 2_147_483_647;

/**
 * `dispatchInit`이 더할 수 있는 요청 설정(허용 목록). 나머지(method·headers·body·signal·redirect·cache 등)는 버려
 * 안전 장치(헤더 허용 목록·리디렉션 거부·취소 연결)를 우회하지 못하게 한다.
 */
const DISPATCH_INIT_KEYS: ReadonlySet<string> = new Set(["dispatcher", "keepalive", "priority"]);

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
  /**
   * 내부 요청 시간 상한(응답 헤더까지). 넘으면 504. 기본 없음. 함수면 경로마다 고른다(예: 장시간 원천 작업
   * 경로만 길게). 함수가 undefined·0·음수·NaN·2^31−1 초과를 돌려주면 그 경로는 상한이 없다(같은 고정 값은 생성 때 던진다).
   */
  timeoutMs?: number | ((route: BffRoute) => number | undefined);
  /**
   * 경로별 추가 fetch 설정(예: 장시간 작업용 undici `dispatcher`). `dispatcher`·`keepalive`·`priority`만 쓰고 나머지
   * 키는 무시한다. dispatcher는 리디렉션을 따라가거나 다른 origin으로 중계하면 안 된다(행위자·내부 비밀 헤더가
   * 따라간다) — 이것은 앱의 책임이다. `redirected`·다른 origin 응답 URL을 502로 거절하는 검사는 최선 노력일 뿐이다
   * (dispatcher 수준 리디렉션은 fetch에 보이지 않고, 보이더라도 헤더는 이미 나간 뒤다).
   */
  dispatchInit?: (route: BffRoute) => Record<string, unknown> | undefined;
  /**
   * upstream 호출 관측(지표). 내부 API로 요청을 실제로 보낸 경우에만 한 번 부른다. 던진 예외·거부된 Promise는
   * 삼킨다 — 지표 실패가 응답을 바꾸지 않는다. `pathname`에는 경로 안의 ID가 그대로 있으니 지표 label로 쓰기 전에
   * 앱이 경로 틀(`/v1/jobs/:id`)로 접는다.
   */
  onUpstream?: (event: BffUpstreamEvent) => void | Promise<void>;
  /**
   * 허용하지 않은 대상 경로의 응답 상태. 기본 400(`ADMIN_PROXY_TARGET_REJECTED`). 권한 거부로 표현하려면 403,
   * 없는 경로처럼 보이려면 404. 대상 검사는 인가보다 먼저라 허용 목록 자체를 숨기지는 않는다. 내부 주소 설정
   * 오류(502)에는 쓰지 않는다.
   */
  targetRejectedStatus?: 400 | 403 | 404;
  /**
   * 내부 API의 3xx를 그대로 전달한다. 위치가 내부 origin의 경로일 때만 상대 경로로 바꿔 전달하고
   * 그 밖은 502다. 기본 거짓(모든 3xx는 502, 304는 항상 전달).
   */
  allowRedirects?: boolean;
  /**
   * 브라우저가 이 handler에 닿는 경로 접두(예: Map `app/api/proxy/[...path]`면 `/api/proxy`,
   * 내부 경로를 그대로 노출하는 Concierge `/api/v1/[...path]`면 `""`). 내부 `Location`이 허용 접두
   * 안의 경로일 때만 이 접두를 붙여 전달한다. 지정하지 않으면 `Location`을 전달하지 않는다.
   */
  publicPathPrefix?: string;
  fetch?: typeof fetch;
};

/**
 * 내부 응답의 `Location`을 브라우저에 줄 값으로 바꾼다. 상대 경로 또는 내부 origin의 절대 URL만
 * 받아 `경로?질의`로 돌려주고, 다른 origin·해석 불가 값은 버린다(null).
 */
export function bffLocation(value: string | null | undefined, internalOrigin: string): string | null {
  const raw = value?.trim();
  if (!raw) return null;
  try {
    const resolved = new URL(raw, internalOrigin);
    if (resolved.origin !== internalOrigin) return null;
    // `//host/...`는 브라우저가 프로토콜 상대 주소로 읽어 다른 origin으로 간다.
    if (!resolved.pathname.startsWith("/") || resolved.pathname.startsWith("//")) return null;
    return `${resolved.pathname}${resolved.search}`;
  } catch {
    return null;
  }
}

function sameOrigin(url: string, origin: string): boolean {
  try {
    return new URL(url).origin === origin;
  } catch {
    return false;
  }
}

/** 내부 경로를 브라우저 경로로 바꾼다. BFF로 다시 닿을 수 없는 경로면 null이다. */
function publicLocation(internalPath: string | null, options: BffHandlerOptions): string | null {
  if (internalPath === null || options.publicPathPrefix === undefined) return null;
  const pathname = internalPath.split("?")[0]!;
  const prefixes = options.allowPrefixes ?? ["/v1/"];
  const exact = options.allowExact ?? [];
  if (!exact.includes(pathname) && !prefixes.some((prefix) => pathname.startsWith(prefix))) return null;
  const mount = options.publicPathPrefix.replace(/\/+$/, "");
  // 설정 실수(`/\x` 등)가 브라우저에서 다른 origin 경로로 읽히지 않게 허용 문자만 받는다.
  if (mount && !/^(?:\/[A-Za-z0-9._~-]+)+$/.test(mount)) return null;
  return `${mount}${internalPath}`;
}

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
  if (typeof options.timeoutMs === "number" && !(Number.isFinite(options.timeoutMs) && options.timeoutMs > 0 && options.timeoutMs <= MAX_TIMER_MS)) {
    // 0·음수·NaN(설정 누락)을 조용히 "상한 없음"으로 바꾸지 않는다.
    throw new Error("createBffHandler: timeoutMs는 0보다 크고 2^31−1 이하인 ms여야 합니다.");
  }

  return async function handle(request: Request, segments: readonly string[]): Promise<Response> {
    let target: URL;
    try {
      const base = typeof options.internalBase === "function" ? options.internalBase() : options.internalBase;
      target = buildBffTarget(segments, new URL(request.url).search, base, options);
    } catch (error) {
      if (error instanceof BffTargetError) {
        const status = error.code === "ADMIN_PROXY_TARGET_REJECTED" ? (options.targetRejectedStatus ?? error.status) : error.status;
        return bffProblem(status, error.code, error.message);
      }
      throw error;
    }
    const route: BffRoute = { method: request.method.toUpperCase(), pathname: target.pathname };
    let authorization: BffAuthorization;
    try {
      authorization = await options.authorize(request);
    } catch {
      return bffProblem(503, "ADMIN_PROXY_AUTH_UNAVAILABLE", "인증 상태를 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.", { "retry-after": "1" });
    }
    if (authorization instanceof Response) return authorization;

    const set: Record<string, string | null | undefined> = { ...authorization.headers };
    if (requestIdHeader) set[requestIdHeader] = crypto.randomUUID();
    const headers = forwardBffRequestHeaders(request.headers, { allow: options.requestHeaders, set });

    // 경로별 설정을 먼저 고른다. 여기서 던지면 취소 연결·타이머를 만들기 전이라 남는 자원이 없다.
    const routeTimeout = typeof options.timeoutMs === "function" ? options.timeoutMs(route) : options.timeoutMs;
    const extra = options.dispatchInit?.(route);
    const controller = new AbortController();
    const onAbort = () => controller.abort();
    request.signal?.addEventListener("abort", onAbort, { once: true });
    // 인가를 기다리는 동안 이미 취소된 요청은 내부 API로 보내지 않는다.
    if (request.signal?.aborted) return new Response(null, { status: 499 });
    const init: BffRequestInit = buildBffRequestInit(request.method, headers, request.body, controller.signal);
    if (extra) {
      for (const key of Object.keys(extra)) {
        if (DISPATCH_INIT_KEYS.has(key)) (init as Record<string, unknown>)[key] = extra[key];
      }
    }
    let timedOut = false;
    const timer =
      routeTimeout !== undefined && Number.isFinite(routeTimeout) && routeTimeout > 0 && routeTimeout <= MAX_TIMER_MS
        ? setTimeout(() => {
            timedOut = true;
            controller.abort();
          }, routeTimeout)
        : undefined;
    const startedAt = performance.now();
    let observed = false;
    let upstreamStatus: number | null = null;
    const observe = (
      status: number | null,
      outcome: BffUpstreamEvent["outcome"],
      extra?: Pick<BffUpstreamEvent, "rejected" | "upstreamStatus">,
    ) => {
      observed = true;
      if (!options.onUpstream) return;
      try {
        const result: unknown = options.onUpstream({
          ...route,
          status,
          outcome,
          durationMs: performance.now() - startedAt,
          ...extra,
        });
        if (result && typeof (result as { then?: unknown }).then === "function") Promise.resolve(result).catch(() => undefined);
      } catch {
        // 지표 기록 실패는 응답에 영향을 주지 않는다.
      }
    };
    try {
      let upstream: Response;
      try {
        upstream = await (options.fetch ?? fetch)(target, init);
      } catch (error) {
        observe(null, request.signal?.aborted ? "aborted" : timedOut ? "timeout" : "unavailable");
        throw error;
      }
      upstreamStatus = upstream.status;
      // 관측은 전달 여부를 정한 뒤 한 번 한다 — 거절한 리디렉션이 정상 3xx로 집계되지 않게.
      const observeRedirectRejected = () =>
        observe(502, "response", { rejected: "redirect", upstreamStatus: upstream.status });
      if (upstream.redirected || (upstream.url && !sameOrigin(upstream.url, target.origin))) {
        // 주입한 fetch가 리디렉션을 따라갔거나 다른 origin 응답을 돌려줬다(최선 노력 검사). 본문·헤더를 전달하지 않는다.
        observeRedirectRejected();
        await upstream.body?.cancel().catch(() => undefined);
        return bffProblem(502, "ADMIN_PROXY_UPSTREAM_REDIRECT", "내부 API의 리디렉션은 전달하지 않습니다.");
      }
      const responseHeaders = filterBffResponseHeaders(upstream.headers, { allow: options.responseHeaders });
      const location = publicLocation(bffLocation(upstream.headers.get("location"), target.origin), options);
      // 허용 목록에 location을 넣어도 원본 값은 전달하지 않는다. 검증한 상대 경로만 둔다.
      responseHeaders.delete("location");
      if (location) responseHeaders.set("location", location);
      if (upstream.status >= 300 && upstream.status < 400 && upstream.status !== 304 && !(options.allowRedirects && location)) {
        // 허용하지 않았거나 내부 origin 밖을 가리키는 리디렉션은 위치를 노출하지 않는다.
        observeRedirectRejected();
        await upstream.body?.cancel().catch(() => undefined);
        return bffProblem(502, "ADMIN_PROXY_UPSTREAM_REDIRECT", "내부 API의 리디렉션은 전달하지 않습니다.");
      }
      observe(upstream.status, "response");
      if (upstream.status === 304) {
        // 조건부 요청의 정상 응답이다. 본문 없이 ETag·캐시 헤더만 전달한다.
        await upstream.body?.cancel().catch(() => undefined);
        return new Response(null, { status: 304, headers: responseHeaders });
      }
      return new Response(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders,
      });
    } catch {
      // 응답은 받았는데 전달 준비 중에 실패했으면 받은 upstream 상태로 한 번은 관측한다(이전과 같은 집계,
      // `status` JSDoc의 예외).
      if (upstreamStatus !== null && !observed) observe(upstreamStatus, "response");
      if (request.signal?.aborted) return new Response(null, { status: 499 });
      if (timedOut) return bffProblem(504, "ADMIN_PROXY_UPSTREAM_TIMEOUT", "내부 API 응답 시간이 초과됐습니다.");
      return bffProblem(502, "ADMIN_PROXY_UPSTREAM_UNAVAILABLE", "내부 API에 연결할 수 없습니다.");
    } finally {
      // 시간 상한은 응답 헤더까지다. 취소 연결은 본문 스트리밍 중에도 유지해 브라우저 취소가
      // 내부 연결을 닫게 한다(once 리스너라 요청과 함께 회수된다).
      if (timer !== undefined) clearTimeout(timer);
    }
  };
}

export type BffHandler = ReturnType<typeof createBffHandler>;
