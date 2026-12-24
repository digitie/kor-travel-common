// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-concierge@ca0d6e56d06e frontend/src/app/api/auth/login/route.ts (GPL-3.0-or-later)
// Modified: 2026-12-23 — 앱의 환경 변수와 Next.js 의존을 빼고 로그인, 로그아웃, 비밀번호 변경, 화면 진입 검사를 옵션으로 받는다.

/**
 * 서버 전용. 관리 화면의 로그인 흐름. 세션, 실패 제한, 기록, Origin 판정은 기존 `admin-*` 모듈을 쓰고 여기서는
 * 순서와 응답만 정한다. 쿠키와 저장된 비밀번호의 형식은 바꾸지 않는다.
 *
 * Next.js와 `node:` 모듈을 import하지 않는다. 표준 `Request`를 받아 `Response`를 돌려주므로 Route Handler에서
 * 그대로 내보내고, 화면 진입 검사는 미들웨어에서도 쓴다.
 */

import { auditContextFromRequest, auditUsername, type AuthAuditEvent, type AuthAuditReason, type AuthAuditRecorder } from "./admin-auth-audit.js";
import type { AdminLoginLimit, LoginVerificationResult } from "./admin-login-limit.js";
import { isAdminPasswordHash, verifyAdminPassword } from "./admin-password.js";
import {
  isSameOriginRequest,
  isStateChangingMethod,
  parseTrustedProxyHops,
  readBoundedJsonObject,
  type SameOriginOptions,
} from "./admin-request.js";
import { constantTimeEqual, type AdminSession, type SessionCookieOptions, type SessionVerification } from "./admin-session.js";

declare const process: { env: { NODE_ENV?: string } } | undefined;

const LOGIN_BODY_MAX_BYTES = 16_384;
const RETRY_AFTER_SECONDS = 5;
const PASSWORD_PATH = "/password";
/** 임시 비밀번호로 로그인한 계정도 쓰는 API. 공용 화면이 부르는 경로다. */
const PASSWORD_CHANGE_APIS = new Set(["/api/auth/password", "/api/auth/logout"]);

type SessionSource = AdminSession | (() => AdminSession);

/** 로그인과 로그아웃이 함께 쓰는 앱 설정. 함수는 요청마다 부른다. */
export type AdminAuthOptions = {
  session: SessionSource;
  /**
   * 로그인할 관리자 이름. 계정이 하나면 설정된 이름을 돌려준다. 여럿이면 입력한 이름의 계정을 찾아 그 이름을, 없으면
   * null을 돌려준다. 비어 있으면 로그인은 설정 오류다. 예외를 던지면 503이다.
   */
  username: (attempted: string) => string | null | undefined | Promise<string | null | undefined>;
  /** 공개 origin 등 Origin 판정 옵션. */
  origin: () => SameOriginOptions;
  /**
   * 신뢰하는 앞단 프록시의 단 수. 환경 변수 원문을 그대로 넘긴다(`parseTrustedProxyHops`가 읽는다). 옛 이름도 읽는
   * 앱은 `trustedProxyHopsSetting(새 값, 옛 값)`으로 고른다. 비었거나 읽을 수 없으면 0이고 전달 헤더를 믿지
   * 않는다. 관리 화면에 프록시로만 접속할 수 있을 때만 0보다 크게 둔다.
   */
  trustedProxyHops: () => string | undefined;
  /** `createAuthAuditRecorder`의 결과. */
  record: AuthAuditRecorder;
  /** 기록에 남길 요청 ID. 기본은 남기지 않는다. */
  requestId?: (request: Request) => string | null;
};

export type AdminLoginOptions = AdminAuthOptions & {
  limit: AdminLoginLimit;
  /** 계정이 여럿이다. `limit`이 `perAccount`로 만들어지지 않았으면 만들 때 예외를 던진다. */
  multipleAccounts?: boolean;
  /**
   * 비밀번호만 확인한다. 아이디가 달라도 부른다. 비밀번호 설정이 없으면 `PasswordMisconfiguredError`를, 저장소를 읽지
   * 못하면 다른 예외를 던진다. 둘 다 503이고 실패 횟수에 넣지 않는다. 틀린 비밀번호를 예외로 알리지 않는다.
   *
   * `username`은 위의 `username`이 돌려준 값이다. 계정이 없어 null이면 응답 시간으로 드러나지 않게 같은 비용의 해시를
   * 계산하고 false를 돌려준다.
   */
  verifyPassword: (password: string, username: string | null) => Promise<boolean>;
  /** `createLoginPathSanitizer`의 결과. */
  sanitizeNext: (next: string | null) => string;
  /** 비밀번호가 맞은 뒤, 세션을 주기 전에 부른다. 예외를 던지면 로그인은 503이다. */
  onLogin?: (subject: string) => void | Promise<void>;
  /** 임시 비밀번호를 바꾸는 화면. 기본 `/password`. */
  passwordPath?: string;
};

export type AdminLogoutOptions = AdminAuthOptions & {
  /** 기본 `json`(200 `{ok: true}`). `redirect`는 303으로 로그인 화면에 보낸다. */
  respond?: "json" | "redirect";
  /** 로그인 화면의 경로. 기본 `/login`. */
  loginPath?: string;
};

export type AdminPasswordHandlerOptions = Pick<AdminAuthOptions, "session" | "origin"> & {
  /** 이 세션(계정 이름)이 자기 비밀번호를 바꿀 수 있는가. */
  canChangePassword: (subject: string) => boolean | Promise<boolean>;
  /** `createPasswordRotation(...)` 또는 같은 계약의 저장소. 세션이 없으면 `subject`는 빈 글자다. */
  rotation: (subject: string) => { handle(request: Request, authenticated: boolean, sameOrigin: boolean): Promise<Response> };
};

export type AdminPageGateOptions = Pick<AdminAuthOptions, "session" | "origin"> & Pick<AdminLoginOptions, "sanitizeNext"> & {
  /** 로그인 화면의 경로. 기본 `/login`. */
  loginPath?: string;
  /** 임시 비밀번호를 바꾸는 화면. 기본 `/password`. */
  passwordPath?: string;
};

/** 비밀번호 해시의 머리말. 앞에 붙은 따옴표와 공백은 건너뛴다. */
const HASH_LIKE_RE = /^["'`\s]*(?:pbkdf2[_:$-]|\$(?:2[abxy]|argon2(?:id|i|d)|scrypt|[56])\$)/i;

/**
 * 비밀번호 설정이 없거나 읽을 수 없다. 돌려주는 값이 아니라 예외인 것은, 앱이 `if (await verify…)`로 써도 설정 오류가
 * 로그인 성공이 되지 않게 하려는 것이다.
 */
export class PasswordMisconfiguredError extends Error {
  constructor() {
    super("비밀번호 설정이 없거나 읽을 수 없습니다.");
    this.name = "PasswordMisconfiguredError";
  }
}

/**
 * 설정한 비밀번호와 맞는지 본다. 설정이 해시면 해시로, 아니면 원문 그대로 비교한다. 비었거나, 해시처럼 보이는데
 * 읽을 수 없으면(따옴표나 공백이 붙음, 잘림, 모르는 형식, 상한을 넘는 반복 횟수) `PasswordMisconfiguredError`를
 * 던진다. 원문의 따옴표와 공백은 비밀번호의 일부로 본다.
 */
export async function verifyConfiguredPassword(
  password: string,
  configured: string,
  maxIterations?: number,
): Promise<boolean> {
  if (!configured) throw new PasswordMisconfiguredError();
  if (isAdminPasswordHash(configured, maxIterations)) return verifyAdminPassword(password, configured, maxIterations);
  if (HASH_LIKE_RE.test(configured)) throw new PasswordMisconfiguredError();
  return password !== "" && constantTimeEqual(password, configured);
}

function sessionOf(source: SessionSource): AdminSession {
  return typeof source === "function" ? source() : source;
}

/** 로그인한 계정의 이름. 임시 비밀번호를 아직 바꾸지 않은 계정도 돌려준다. */
function signedIn(verified: SessionVerification): string | null {
  return verified.status === "valid" || verified.status === "password_change" ? verified.subject : null;
}

/**
 * 계정이 여럿인데 세션에 계정 상태를 보는 옵션이 없으면 이유를 남기고 거짓을 준다. 그대로 두면 멈춘 계정의 세션이 계속
 * 유효하다. 세션을 늦게 만드는 앱이 있어 요청 때 본다.
 */
export function sessionChecksAccounts(session: AdminSession): boolean {
  if (session.checksAccounts) return true;
  console.error("[admin-auth] 계정이 여럿인데 세션이 계정 상태를 확인하지 않습니다. createAdminSession에 ...accounts.session을 주세요.");
  return false;
}

function reply(status: number, body: Record<string, unknown>, headers: Record<string, string> = {}): Response {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...headers } });
}

const unavailable = () => reply(503, { error: "AUTH_UNAVAILABLE" }, { "retry-after": String(RETRY_AFTER_SECONDS) });

const UNAVAILABLE_PAGE = `<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>로그인 상태를 확인할 수 없습니다</title>
<style>
:root { color-scheme: light dark; }
body { margin: 0; min-height: 100vh; display: grid; place-items: center; font: 1rem/1.6 system-ui, sans-serif; }
main { box-sizing: border-box; max-width: 32rem; padding: 1.5rem; word-break: keep-all; }
h1 { margin: 0; font-size: 1.25rem; line-height: 1.4; }
a { display: inline-flex; align-items: center; min-height: 2.75rem; }
</style>
</head>
<body>
<main>
<h1>지금 로그인 상태를 확인할 수 없습니다.</h1>
<p>잠시 뒤 다시 열어 주세요.</p>
<a href="">다시 열기</a>
</main>
</body>
</html>
`;

/** 브라우저가 화면으로 열려는 요청인지. 화면 안의 조회(`fetch`, Next.js의 부분 요청)는 HTML을 요구하지 않는다. */
const opensPage = (request: Request) =>
  (request.method === "GET" || request.method === "HEAD") && /\btext\/html\b/i.test(request.headers.get("accept") ?? "");

/** 상태를 확인하지 못했을 때의 화면. 원인은 적지 않는다. 앱의 화면은 같은 이유로 열 수 없어 혼자 그려지는 문서다. */
function unavailablePage(request: Request): Response {
  return new Response(request.method === "HEAD" ? null : UNAVAILABLE_PAGE, {
    status: 503,
    headers: {
      "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "retry-after": String(RETRY_AFTER_SECONDS), vary: "accept",
      "x-content-type-options": "nosniff",
      "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    },
  });
}

function setCookie(response: Response, name: string, value: string, options: SessionCookieOptions): Response {
  const parts = [`${name}=${value}`, `Path=${options.path}`, `Max-Age=${options.maxAge}`];
  if (options.maxAge <= 0) parts.push("Expires=Thu, 01 Jan 1970 00:00:00 GMT");
  parts.push("HttpOnly", "SameSite=Strict");
  if (options.secure) parts.push("Secure");
  response.headers.append("set-cookie", parts.join("; "));
  return response;
}

function auditor(options: AdminAuthOptions, request: Request, eventType: AuthAuditEvent["eventType"]) {
  const context = {
    ...auditContextFromRequest(request, { trustedProxyHops: parseTrustedProxyHops(options.trustedProxyHops()) }),
    requestId: options.requestId?.(request) ?? null,
  };
  const record = (
    outcome: AuthAuditEvent["outcome"],
    reason: AuthAuditReason,
    extra: Pick<AuthAuditEvent, "attemptedUsername" | "nextPath"> = {},
  ) => options.record({ ...context, ...extra, eventType, outcome, reason });
  return { clientIp: context.clientIp ?? null, record };
}

/** `POST /api/auth/login`. 본문은 `{username, password, next?}`, 성공은 `{ok: true, next}`와 세션 쿠키다. */
export function createAdminLoginHandler(options: AdminLoginOptions) {
  if (options.multipleAccounts && !options.limit.perAccount) {
    throw new Error("계정이 여럿이면 createAdminLoginLimit에 perAccount: true를 줘야 합니다.");
  }
  return async function login(request: Request): Promise<Response> {
    const audit = auditor(options, request, "login");
    if (!isSameOriginRequest(request, options.origin())) {
      await audit.record("denied", "invalid_origin");
      return reply(403, { error: "INVALID_ORIGIN" });
    }
    const session = sessionOf(options.session);
    if (options.multipleAccounts && !sessionChecksAccounts(session)) {
      await audit.record("failed", "misconfigured");
      return reply(503, { error: "AUTH_MISCONFIGURED" });
    }
    const body = await readBoundedJsonObject(request, LOGIN_BODY_MAX_BYTES);
    if (!body.ok) {
      const tooLarge = body.reason === "too-large";
      await audit.record("denied", tooLarge ? "body_too_large" : "invalid_json");
      return tooLarge ? reply(413, { error: "PAYLOAD_TOO_LARGE" }) : reply(400, { error: "INVALID_JSON" });
    }
    const text = (key: string) => (typeof body.value[key] === "string" ? body.value[key] : "");
    const attempted = text("username").trim();
    let account: string | null = null;
    let validFrom: number | null = null;
    let nextPath = options.sanitizeNext(text("next") || null);
    const about: Pick<AuthAuditEvent, "attemptedUsername" | "nextPath"> = { attemptedUsername: null, nextPath };

    async function findAccount() {
      const found = await options.username(attempted);
      account = found === null ? null : found?.trim() ?? "";
      about.attemptedUsername = auditUsername(attempted, account);
    }

    // 계정은 실패 제한을 통과한 뒤에 찾는다. 막힌 요청은 저장소를 읽지 않는다.
    async function verify(): Promise<LoginVerificationResult> {
      await findAccount();
      // 쿠키 없이 물으면 비밀 설정만 확인한다.
      if (account === "" || (await session.verify(undefined)).status === "misconfigured") return "misconfigured";
      // 비밀번호를 확인하기 전에 읽는다. 세션을 주기 직전에 달라졌으면 그 사이에 비밀번호나 계정이 바뀐 것이다.
      validFrom = await session.validFrom(attempted);
      // 아이디가 틀려도 비밀번호를 계산한다. 바로 답하면 응답 시간으로 아이디가 드러난다.
      let matched: boolean;
      try {
        matched = await options.verifyPassword(text("password"), account);
      } catch (error) {
        // 묶음이 나뉘어 클래스가 둘이 되어도 알아보도록 이름으로 본다.
        if (error instanceof Error && error.name === "PasswordMisconfiguredError") return "misconfigured";
        throw error;
      }
      return account !== null && constantTimeEqual(attempted, account) && matched === true ? "ok" : "invalid";
    }

    let unavailableReason: AuthAuditReason = "rate_limit_unavailable";
    const attempt = await options.limit.attempt(audit.clientIp, () => verify().catch((error: unknown) => {
      unavailableReason = "password_state_unavailable";
      throw error;
    }), attempted);
    // 계정이 하나면 이름은 설정값이라, 비밀번호를 보기 전에 끝난 요청의 기록에도 남긴다.
    if (!options.multipleAccounts && about.attemptedUsername === null) await findAccount().catch(() => undefined);
    switch (attempt.outcome) {
      case "limited":
        await audit.record("denied", "rate_limited", about);
        return reply(429, { error: attempt.busy ? "BUSY" : "RATE_LIMITED" }, { "retry-after": String(attempt.retryAfterSeconds) });
      case "unavailable":
        await audit.record("failed", unavailableReason, about);
        return unavailable();
      case "misconfigured":
        await audit.record("failed", "misconfigured", about);
        return reply(503, { error: "AUTH_MISCONFIGURED" });
      case "invalid":
        await audit.record("denied", "invalid_credentials", about);
        return reply(401, { error: "INVALID_CREDENTIALS" });
      case "ok":
        break;
    }

    let token: string;
    try {
      await options.onLogin?.(attempted);
      token = await session.issue(attempted, request, { validFrom });
      if (options.multipleAccounts && (await session.verify(token, request)).status === "password_change") {
        nextPath = options.passwordPath ?? PASSWORD_PATH;
      }
      // 새 쿠키가 이전 쿠키를 덮어쓰므로 이전 세션을 폐기한다. 폐기하지 못하면 복사된 쿠키가 남으니 로그인도 멈춘다.
      if ((await session.revoke(session.readCookie(request), request)) === "unavailable") throw new Error("폐기 실패");
    } catch {
      await audit.record("failed", "session_state_unavailable", about);
      return unavailable();
    }
    await audit.record("succeeded", "authenticated", about);
    return setCookie(reply(200, { ok: true, next: nextPath }), session.cookieName, token, session.cookieOptions(request));
  };
}

/** `POST /api/auth/logout`. 이 앱이 발급한 세션이면 폐기하고 기록한다. 아니면 쿠키만 지운다. */
export function createAdminLogoutHandler(options: AdminLogoutOptions) {
  return async function logout(request: Request): Promise<Response> {
    const audit = auditor(options, request, "logout");
    if (!isSameOriginRequest(request, options.origin())) {
      await audit.record("denied", "invalid_origin");
      return reply(403, { error: "INVALID_ORIGIN" });
    }
    const session = sessionOf(options.session);
    const cookie = session.readCookie(request);
    const verified = await session.verify(cookie, request);
    const about = { attemptedUsername: signedIn(verified) };
    const revoked = await session.revoke(cookie, request);
    if (revoked === "unavailable") {
      // 폐기되지 않은 세션의 쿠키를 지우면 사용자가 다시 시도할 수 없다.
      await audit.record("failed", "session_state_unavailable", about);
      return unavailable();
    }
    if (revoked === "revoked") await audit.record("succeeded", "user_logout", about);
    // 앞단에서 TLS를 끝내므로 요청 URL로 절대 주소를 만들지 않는다.
    const response = options.respond === "redirect"
      ? new Response(null, { status: 303, headers: { location: options.loginPath ?? "/login", "cache-control": "no-store" } })
      : reply(200, { ok: true });
    return setCookie(response, session.cookieName, "", session.expiredCookieOptions(request));
  };
}

/**
 * `GET`·`POST /api/auth/password`. 세션과 `canChangePassword`를 확인한 뒤 비밀번호 저장소에 넘긴다. 바꾸면 지금 기기에는 새
 * 세션을 준다. 다른 기기의 세션은 `createAdminSession`의 `validFrom`을 준 앱에서 끝난다.
 */
export function createAdminPasswordHandler(options: AdminPasswordHandlerOptions) {
  let warned = false;
  return async function password(request: Request): Promise<Response> {
    const session = sessionOf(options.session);
    if (!session.endsOlderSessions && !warned && typeof process !== "undefined" && process.env.NODE_ENV === "development") {
      warned = true;
      console.warn("[admin-auth] 세션에 validFrom이 없어 비밀번호를 바꿔도 다른 기기의 로그인이 끝나지 않습니다. createAdminSession에 validFrom을 주세요.");
    }
    const cookie = session.readCookie(request);
    const verified = await session.verify(cookie, request, { fresh: true });
    const { status } = verified;
    if (status === "unavailable" || status === "misconfigured") return reply(503, { error: "UNAVAILABLE" });
    const subject = signedIn(verified) ?? "";
    const authenticated = subject !== "";
    if (authenticated && !(await options.canChangePassword(subject))) return reply(403, { error: "FORBIDDEN" });
    // 비밀번호 변경은 앱이 Origin 없는 요청을 허용해도 Origin을 요구한다.
    const sameOrigin = isSameOriginRequest(request, { ...options.origin(), allowMissingOrigin: false });
    const response = await options.rotation(subject).handle(request, authenticated, sameOrigin);
    if (request.method !== "POST" || !response.ok || !authenticated) return response;
    try {
      const token = await session.issue(subject, request);
      await session.revoke(cookie, request);
      return setCookie(response, session.cookieName, token, session.cookieOptions(request));
    } catch {
      // 비밀번호는 이미 바뀌었다. 새 세션을 주지 못하면 다시 로그인하면 된다.
      return response;
    }
  };
}

function redirect(request: Request, target: string): Response {
  const base = new URL(request.url);
  const wanted = new URL(target, base);
  // 앱의 `sanitizeNext`가 놓쳐도 다른 사이트로는 보내지 않는다.
  const location = wanted.origin === base.origin ? wanted : new URL("/", base);
  return new Response(null, { status: 307, headers: { location: location.toString(), "cache-control": "no-store" } });
}

/**
 * 화면 진입 검사. 통과면 null이고, 아니면 그대로 돌려줄 응답이다. 공개 경로는 부르기 전에 앱이 거른다. `/login`은
 * 유효한 세션이면 원래 가려던 화면으로 보내고, 아니면 통과시킨다. `/api/`는 화면 이동 대신 401로 답한다. 폐기 저장소를
 * 확인하지 못하면 503이며, 브라우저가 화면을 열 때는 안내 화면을, 그 밖에는 JSON을 준다. 임시 비밀번호로 로그인한 계정은 비밀번호 변경 화면과 API, 로그아웃만 통과시킨다.
 */
export function createAdminPageGate(options: AdminPageGateOptions) {
  return async function gate(request: Request): Promise<Response | null> {
    const url = new URL(request.url);
    const api = url.pathname.startsWith("/api/");
    const loginPath = options.loginPath ?? "/login";
    const loginPage = url.pathname === loginPath;
    if (isStateChangingMethod(request.method) && !isSameOriginRequest(request, options.origin())) {
      return reply(403, { error: "INVALID_ORIGIN" });
    }
    const session = sessionOf(options.session);
    // 쿠키가 없으면 폐기 저장소와 비밀을 확인할 것도 없다.
    const { status }: SessionVerification = session.readCookie(request) ? await session.verifyRequest(request) : { status: "invalid" };
    if (status === "unavailable") return !api && opensPage(request) ? unavailablePage(request) : unavailable();
    if (status === "password_change") {
      const passwordPath = options.passwordPath ?? PASSWORD_PATH;
      if (url.pathname === passwordPath || PASSWORD_CHANGE_APIS.has(url.pathname)) return null;
      return api ? reply(403, { error: "PASSWORD_CHANGE_REQUIRED" }) : redirect(request, passwordPath);
    }
    if (status === "valid" && !loginPage) return null;
    // react-doctor-disable-next-line react-doctor/clickjacking-redirect-risk -- `sanitizeNext`를 거치고 `redirect`가 같은 출처인지 다시 확인한다.
    if (status === "valid") return redirect(request, options.sanitizeNext(url.searchParams.get("next")));
    if (loginPage) return null;
    if (api) return status === "misconfigured" ? unavailable() : reply(401, { error: "AUTH_REQUIRED" });
    // 설정 오류는 다시 시도해도 풀리지 않는다. 로그인 화면으로 보내 그 화면의 안내를 보게 한다.
    return redirect(request, `${loginPath}?${new URLSearchParams({ next: `${url.pathname}${url.search}` })}`);
  };
}
