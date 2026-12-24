# 관리 UI 서버 세션

관리 UI(Next.js)의 서버 쪽 인증 경계를 `@kor-travel/ui`의 서버 전용 subpath로 제공한다. 확정 task: [T-224](../tasks/T-224-ui-admin-server-session.md). [ADR-015](../adr/015-common-shared-systems-scope.md) §3에 따라 비밀·계정·내부 API 주소·폐기 저장소·실패 제한 저장소는 앱이 고르고 소유하며, 이 모듈은 순수 함수·타입·어댑터만 제공한다(기본 저장소·기본 경로를 내장하지 않는다). Next.js를 import하지 않고 Web Crypto와 `fetch`만 쓰도록 설계했다. 단위 시험은 Node 환경에서만 돌았고 Edge 런타임 실행은 소비자 채택 때 확인한다(`NOT_RUN(Edge 런타임 미검증)`). 클라이언트 컴포넌트에서 import하지 않는다(브라우저에서 `createAdminSession`·`createBffHandler`를 부르면 예외).

| subpath | 책임 |
|---|---|
| `@kor-travel/ui/admin-auth` | 로그인, 로그아웃, 비밀번호 변경, 화면 진입 검사. 아래 모듈을 정한 순서로 부른다 |
| `@kor-travel/ui/admin-accounts` | 관리자 계정 여러 개의 저장, 권한, 계정 관리 API(Node 전용). [관리자 계정 여러 개](admin-accounts.md) |
| `@kor-travel/ui/admin-session` | HMAC 서명 세션 쿠키 발급·검증·폐기, 쿠키 옵션, 폐기 저장소 계약과 어댑터(메모리·내부 API·읽기 캐시) |
| `@kor-travel/ui/admin-login-limit` | 로그인 실패 제한 저장소 계약과 어댑터(메모리·내부 API), 버킷 해시, 시도 가드 |
| `@kor-travel/ui/admin-auth-audit` | 로그인·로그아웃 감사 기록(대기 상한·무예외), 내부 API 수집기 |
| `@kor-travel/ui/admin-request` | 신뢰 프록시 클라이언트 IP, Origin 정규화·CSRF 판정, HTTPS 판정, 본문 상한 |
| `@kor-travel/ui/admin-bff` | BFF 프록시 대상 검증, 요청·응답 헤더 허용 목록, 취소·시간 초과·304·Location 처리 |

비밀번호 해시를 만들고 검증하는 일은 `@kor-travel/ui/admin-password`, 화면에서 바꾸는 비밀번호는 `@kor-travel/ui/admin-password-rotation`, 로그인 후 이동 경로 정리는 `@kor-travel/ui/navigation`의 `createLoginPathSanitizer`를 그대로 쓴다.

## 세션 쿠키

쿠키 값은 `base64url(payload).base64url(HMAC-SHA256)`이고 payload는 `aud`·`exp`·`fp`·`iat`·`sid`·`sub`·`v`다. Geo가 처음 정하고 Map·Weather·Concierge가 따른 형식과 같으므로, 같은 비밀·`audience`·`version`을 주면 이관 전에 발급한 쿠키도 그대로 검증된다(Transport는 형식이 달라 첫 배포 때 다시 로그인한다). `fp`는 User-Agent 앞 300자의 HMAC이다(`bindUserAgent: false`로 끈다). 원본 앱은 모두 subject를 현재 계정과 대조했으므로 이관 때 `expectedSubject`를 반드시 준다.

검증 결과는 네 가지다. 보호 자원은 `valid`만 허용한다.

| 상태 | 뜻 | 권장 응답 |
|---|---|---|
| `valid` | 서명·audience·version·만료·UA·계정이 맞고 폐기되지 않음 | 통과 |
| `invalid` | 쿠키 없음·위조·만료·폐기 | 페이지는 `/login?next=` 리디렉션, API는 401 |
| `misconfigured` | 비밀이 없거나 32자 미만·예시 값 | 503 |
| `unavailable` | 폐기 저장소·비밀 공급자를 확인하지 못함 | 503 + `retry-after` (fail-closed) |

`verifyRequest`는 GET·HEAD가 아니면 폐기 저장소에 `fresh` 확인을 요구한다. 다른 replica의 로그아웃이 상태 변경 요청에 바로 반영된다. 읽기 요청은 `createCachedRevocationStore`의 TTL(기본 10초, 최대 60초)만큼 늦게 반영될 수 있다. 캐시에 `key`(권장: audience)를 주지 않으면 같은 프로세스의 번들 층(route·페이지)끼리도 캐시가 따로여서 같은 지연이 생긴다.

`revoke` 결과는 셋이다. `revoked`·`ignored`(이 앱이 서명하지 않은 값 — 폐기 표에 쓰지 않는다)면 쿠키를 지운다. `unavailable`이면 폐기가 기록되지 않아 복사된 쿠키가 계속 유효하므로, 쿠키를 지우지 말고 503을 돌려 사용자가 다시 시도하게 한다(Weather 원본과 같다). 재로그인 때 이전 쿠키를 폐기하는 단계도 같다.

```ts
// lib/admin-session.ts (서버 전용)
import { createAdminSession, createCachedRevocationStore, createHttpRevocationStore } from "@kor-travel/ui/admin-session";

const env = (name: string) => process.env[name] ?? "";

export const adminSession = createAdminSession({
  audience: "kor-travel-weather-admin-ui",
  cookieName: "ktw_admin_session",
  secret: () => process.env.WEATHER_UI_SESSION_SECRET,
  expectedSubject: () => process.env.WEATHER_UI_USER?.trim() || "admin",
  https: { trustForwardedHeaders: true, forceSecure: process.env.NODE_ENV === "production" },
  revocations: createCachedRevocationStore(
    createHttpRevocationStore({
      baseUrl: () => process.env.WEATHER_API_INTERNAL_URL,
      checkPath: "/v1/admin/session-revocations/check",
      revokePath: "/v1/admin/session-revocations/revoke",
      headers: () => ({ "x-admin-token": env("WEATHER_ADMIN_TOKEN") }),
    }),
    { key: "kor-travel-weather-admin-ui" },
  ),
});
```

`revocations`는 필수다. 단일 replica 앱은 `createMemoryRevocationStore({ key: audience })`를 명시적으로 고른다. 이 저장소는 번들러가 route·페이지·Node 미들웨어 층마다 모듈을 따로 만들어도 `globalThis`의 같은 Map을 공유한다(Geo #513의 원인). Edge 미들웨어는 별도 isolate라 이 Map을 보지 못하고, 재시작이나 다른 replica에도 남지 않는다. replica가 둘 이상이거나 Edge 미들웨어에서 폐기를 판정해야 하면 공유 저장소를 준다. 파일·DB 저장소는 `SessionRevocationStore` 계약(`isRevoked`·`revoke`·선택 `forget`)을 구현하면 된다.

## 로그인

앱은 설정 파일 하나와 몇 줄짜리 route만 둔다. 순서와 응답은 `admin-auth`가 정한다. 규칙은 [관리자 표준 §4](../standards/admin-console.md#4-로그인)에 있다.

```ts
// lib/admin-auth.ts (서버 전용)
import type { AdminAuthOptions } from "@kor-travel/ui/admin-auth";
import { createAuthAuditRecorder, createHttpAuthAuditSink } from "@kor-travel/ui/admin-auth-audit";
import { parseOriginList, trustedProxyHopsSetting } from "@kor-travel/ui/admin-request";
import { createLoginPathSanitizer } from "@kor-travel/ui/navigation";

export const adminUsername = () => process.env.APP_UI_USER?.trim() || "admin";
export const sanitizeNext = createLoginPathSanitizer();

export const adminAuth: AdminAuthOptions = {
  session: adminSession,
  username: adminUsername,
  origin: () => ({ publicOrigins: parseOriginList(process.env.APP_UI_PUBLIC_ORIGINS) }),
  // 새 이름이 비었을 때만 옛 이름을 읽는다. 새 이름이 "0"이면 0이다.
  trustedProxyHops: () => trustedProxyHopsSetting(process.env.APP_UI_TRUSTED_PROXY_HOPS, process.env.APP_UI_TRUST_PROXY),
  record: createAuthAuditRecorder({
    send: createHttpAuthAuditSink({
      url: () => new URL("/v1/admin/auth-events", process.env.APP_API_INTERNAL_URL),
      headers: internalHeaders,
    }),
    onFailure: (event, cause) => console.warn(`[auth-audit] ${event.eventType}/${event.outcome}: ${cause}`),
  }),
};
```

```ts
// app/api/auth/login/route.ts
export const POST = createAdminLoginHandler({
  ...adminAuth,
  sanitizeNext,
  limit: createAdminLoginLimit({ key: SESSION_AUDIENCE }),
  verifyPassword: async (password) => {
    if (!passwordConfigured()) throw new PasswordMisconfiguredError();
    return adminPasswordRotation().verify(password);
  },
});

// app/api/auth/logout/route.ts
export const POST = createAdminLogoutHandler(adminAuth);

// app/api/auth/password/route.ts
export const runtime = "nodejs";
const handle = createAdminPasswordHandler({ ...adminAuth, canChangePassword: () => true, rotation: adminPasswordRotation });
export { handle as GET, handle as POST };
```

로그인은 Origin → 본문 → 실패 제한 → 비밀번호 → 이전 세션 폐기 → 기록 → 쿠키 순서다.

| 응답 | 뜻 |
|---|---|
| 200 `{ok: true, next}` | 로그인. `next`는 `sanitizeNext`를 거친 앱 안 경로다 |
| 400 `INVALID_JSON`, 413 `PAYLOAD_TOO_LARGE` | 읽을 수 없는 본문. 실패 횟수에 넣지 않는다 |
| 401 `INVALID_CREDENTIALS` | 아이디나 비밀번호가 틀림. 어느 쪽인지 알리지 않는다 |
| 403 `INVALID_ORIGIN` | 다른 출처의 요청 |
| 429 `RATE_LIMITED` | 실패 제한. `Retry-After`에 남은 초가 있다 |
| 429 `BUSY` | 앞선 로그인의 확인이 끝나기를 기다렸지만 차례가 오지 않음. 실패로 세지 않는다. 시간은 `createLoginGuard`의 `waitMs`, 기다릴 수 있는 수는 `maxWaitingPerBucket`이다 |
| 503 `AUTH_MISCONFIGURED` | 아이디, 비밀번호, 세션 비밀의 설정이 없거나 읽을 수 없음 |
| 503 `AUTH_UNAVAILABLE` | 제한, 비밀번호, 세션 저장소를 확인하지 못함. 로그인하는 동안 비밀번호가 바뀐 때도 같다. 실패 횟수에 넣지 않는다 |

앱마다 다르게 정하는 값:

- **계정:** 계정이 하나면 `username`이 설정된 이름을 돌려준다. 여럿이면 입력한 이름을 받아 계정을 찾고 없으면 null을 돌려준다. `verifyPassword`, `canChangePassword`, `rotation`, `validFrom`도 계정 이름을 받는다. 여러 계정은 [`admin-accounts`](admin-accounts.md#10-공용-코드)가 이 값들을 준다.
- **비밀번호:** `verifyPassword`는 비밀번호만 본다. 아이디 비교는 공용 코드가 한다. 설정값이 해시나 원문이면 `verifyConfiguredPassword`를 쓴다. 설정이 없거나 해시처럼 보이는데 읽을 수 없는 값은 `PasswordMisconfiguredError` 예외다. 값으로 돌려주면 `if (await …)`에서 참으로 읽혀 로그인이 통과할 수 있기 때문이다. 원문의 따옴표와 공백은 비밀번호의 일부다. 해시 설정의 앞뒤 공백을 지우던 앱은 넘기기 전에 그대로 지운다. 저장소를 읽지 못하면 예외를 던진다.
- **실패 제한:** `createAdminLoginLimit`은 접속 주소를 알면 주소마다, 모르면 모두 함께 센다. 계정이 여럿이면 `perAccount: true`를 준다. 횟수와 창은 기본값을 쓴다. 계정은 제한을 통과한 뒤에 찾는다. 주소의 표기와 IPv6의 묶음은 `clientIpBucket`이 정한다. 저장된 주소를 직접 세는 앱도 이 함수로 묶는다. `shared: "reject"`면 주소를 모를 때 로그인을 거절한다. 내부 API나 감사 기록으로도 세는 앱은 `stores`로 저장소를 더한다. 저장소는 넘겨받은 횟수와 창으로 판정한다. 내부 API에는 `hashBuckets: true`로 버킷을 해시해 보낸다.
- **기록 형식:** 수집 API가 `AuthEventRecord` 모양이면 `createHttpAuthAuditSink`에 `format: "record"`를 준다. 모르는 키를 거부하는 수집 DTO는 `requestIdIn: "header"` 또는 `"omit"`을 쓴다.
- **로그아웃:** 폼을 바로 보내는 화면이면 `respond: "redirect"`로 `/login`에 보낸다. 기본은 JSON이다.
- **요청 ID:** 앞단 프록시가 `x-request-id`를 덮어쓸 때만 `requestId`로 넘긴다.

`createAuthAuditRecorder`는 실패와 거절 기록을 접속자와 사유마다 1분 단위로 제한하고, 모두 합친 상한을 따로 둔다. 남기지 않은 것이 있으면 1분이 끝날 때 `records_dropped.<건수>` 한 줄을 남긴다. 화면에 보일 이름은 `@kor-travel/ui/settings`의 `authAuditReasonLabel`이 정하고 `AuthEventTable`이 쓴다. 앱은 코드를 그대로 넘긴다. **기록을 세어 로그인을 제한하는 앱(Geo)은 `failureLimit: false`로 끈다.**

비밀번호를 바꾸면 다른 기기의 세션도 끝내려면 `createAdminSession`에 바꾼 때를 준다. 바꾼 그 초에 받은 세션과, 옛 비밀번호로 로그인하던 도중의 세션도 끝난다. 이를 위해 `changedAt()`은 바꾼 때의 **다음 초**를 주고, 새 세션의 발급 시각은 그 값에 맞춘다. 지금 기기에는 `createAdminPasswordHandler`가 새 세션을 준다. 저장된 비밀번호와 쿠키의 형식은 바뀌지 않는다.

```ts
validFrom: () => adminPasswordRotation().changedAt(),
```

서버 시계가 앞섰을 때 비밀번호를 바꾸고 시계가 제자리로 돌아오면, 그 시각이 될 때까지 로그인이 503으로 끝난다. 서버 로그에 이유가 남지 않으므로 시계를 먼저 확인한다. 기다리거나 비밀번호 저장소의 재설정 명령으로 푼다.

`admin-password-rotation`은 Node에서만 돌아간다. Edge 미들웨어에서 세션을 검증하는 앱은 미들웨어용 세션에는 이 옵션을 빼고, Node에서 도는 화면과 API의 세션에 넣는다.

내부 API 어댑터의 응답 계약은 Weather를 따른다. `POST {pathPrefix}/check|failure|success`에 `{bucket_hash}`(64자리 hex)를 보내고 `{allowed, retry_after}`·`{cleared: true}`를 받는다. 응답이 다르면 저장소 장애로 보고 로그인을 막는다. 실패 알림(`onUnavailable`)에는 동작·원인 분류·상태 코드·경과 시간만 넘긴다. 메모리 저장소는 버킷 4096개를 넘으면 가장 먼저 풀리는 버킷부터 버린다.

## 화면 진입 검사

```ts
// proxy.ts 또는 middleware.ts
const gate = createAdminPageGate({ ...adminAuth, sanitizeNext });

export async function proxy(request: NextRequest) {
  if (isPublicPath(request.nextUrl.pathname)) return NextResponse.next();
  return (await gate(request)) ?? NextResponse.next();
}
```

`gate`는 통과면 null이고 아니면 돌려줄 응답이다. 쿠키의 유무가 아니라 세션을 검증한다.

- 다른 출처의 상태 변경 요청은 403이다.
- 세션이 없으면 화면은 `/login?next=`로 보내고 `/api/`는 401이다.
- 로그인한 사람이 `/login`을 열면 가려던 화면으로 보낸다.
- 폐기 저장소를 확인하지 못하면 503이다. 브라우저가 화면을 열 때(`Accept`에 `text/html`)는 잠시 뒤 다시 열라는 화면을, `/api/`와 화면 안의 조회에는 `{error: "AUTH_UNAVAILABLE"}`을 준다. 앱이 이 화면을 따로 만들 필요는 없다. 세션 비밀의 설정 오류는 화면이면 `/login`으로 보내 안내를 보게 하고, `/api/`는 503이다.

`/login`은 공개 경로에 넣지 않고 `gate`에 넘긴다. 공개 경로는 앱이 거른다. `admin-auth`는 `node:` 모듈을 쓰지 않는다. Edge 미들웨어를 쓰는 앱은 `adminAuth`가 있는 파일에서 `admin-password-rotation`을 import하지 않는다.

로그아웃·재로그인 route가 다른 runtime에서 돌면 미들웨어에서 `adminSession.forget(cookie, request)`를 먼저 불러 이 프로세스의 읽기 캐시를 비운다(Weather 방식).

## 설정 화면 세션

설정 화면의 세션 훅은 `@kor-travel/ui/settings`의 `useAdminSettingsSession`이 맡는다. 앱은 계정 조회의 상태(`actor`, `roles`, `loading`, `failed`, `refetch`)와 로그아웃 구독만 넘긴다. 계정이나 역할이 바뀌거나 창에 돌아오면 새 `sessionKey`를 주고 이전 화면의 동작을 막는다. `roles`에는 `useAdminRoles(body, { pending })`의 결과를 그대로 준다. 역할이 `pending`이면 `state`는 `loading`이고, 계정이 없으면 `denied`, 조회가 실패했으면 `error`다.

## BFF 프록시

```ts
// app/api/v1/[...path]/route.ts
const env = (name: string) => process.env[name] ?? "";
const proxy = createBffHandler({
  internalBase: () => process.env.APP_API_INTERNAL_URL ?? "http://127.0.0.1:12701",
  allowPrefixes: ["/v1/"],
  authorize: async (request) => {
    const session = await adminSession.verifyRequest(request);
    if (session.status !== "valid") return bffProblem(session.status === "invalid" ? 401 : 503, "AUTH_REQUIRED", "로그인이 필요합니다.");
    return { headers: { "x-app-actor": session.subject, "x-app-admin-proxy-secret": env("APP_ADMIN_PROXY_SECRET") } };
  },
  timeoutMs: 30_000,
});
export async function GET(request: Request, context: { params: Promise<{ path: string[] }> }) {
  return proxy(request, (await context.params).path);
}
```

- segment는 디코드 후 `/`·`\`·`.`·`..`·제어 문자를 거절하고 다시 인코딩한다. 내부 기준 주소의 경로는 버리고 origin만 쓴다. 내부 경로 접두가 따로 있으면(Concierge `/api/v1/`) route에서 segment 앞에 붙이고 `allowPrefixes`를 맞춘다.
- 요청 헤더는 `DEFAULT_BFF_REQUEST_HEADERS`(accept, accept-language, content-type, idempotency-key, if-match, if-none-match, user-agent)만 전달한다. 쿠키·`authorization`·전달 체인은 넘기지 않는다. 브라우저의 `x-request-id`는 버리고 새로 발급한다.
- 응답 헤더는 `DEFAULT_BFF_RESPONSE_HEADERS`만 돌려준다. `set-cookie`·`content-encoding`·`content-length`는 넘기지 않는다. `Location`은 `publicPathPrefix`(브라우저가 이 handler에 닿는 접두, 예: Map `/api/proxy`, 내부 경로를 그대로 쓰는 Concierge는 `""`)를 지정했을 때만 전달한다. 내부 origin의 허용 접두 안 경로만 그 접두를 붙여 바꾸고, 다른 origin·`//` 경로·허용 밖 경로는 버린다(201·202 생성 응답).
- 304는 본문 없이 ETag·캐시 헤더와 함께 그대로 전달한다. 그 밖의 3xx는 기본 502이고, `allowRedirects: true`와 `publicPathPrefix`를 함께 주면 위 규칙으로 바꾼 리디렉션만 전달한다. 내부 요청은 `redirect: "manual"`이라 서버가 리디렉션을 따라가지 않는다(FastAPI 끝 슬래시 307 포함).
- 브라우저 취소는 내부 요청까지 전파되고 499가 된다. `timeoutMs`(응답 헤더까지)를 넘기면 504, 연결 실패는 502다. 오류 본문은 `application/problem+json`이다.
- 경로별 설정(Geo 2단계 gap): `timeoutMs`에 함수(`({method, pathname}) => ms | undefined`)를 주면 장시간 원천 작업 경로만 상한을 길게(또는 없앨) 수 있다. `dispatchInit`은 같은 경로 정보로 추가 fetch 설정을 더하는데 `dispatcher`·`keepalive`·`priority`만 쓰고 나머지 키는 버린다. dispatcher는 리디렉션을 따라가거나 다른 origin으로 중계하면 안 된다(행위자·내부 비밀 헤더가 따라간다) — 이것은 앱 책임이다. 따라간 리디렉션(`redirected`)이나 내부 대상과 origin이 다른 응답 URL을 502 `ADMIN_PROXY_UPSTREAM_REDIRECT`로 거절하는 검사는 최선 노력일 뿐이다(dispatcher 수준 리디렉션은 fetch에 보이지 않고 헤더는 이미 나간 뒤다). `pathname`은 검증을 마친 내부 경로이고 질의는 담지 않는다. 고정 `timeoutMs`가 0·음수·NaN이면 `createBffHandler`가 바로 던진다(설정 누락을 "상한 없음"으로 바꾸지 않는다).
- upstream 관측: `onUpstream({method, pathname, status, outcome, durationMs})`는 내부 API로 실제 보낸 요청마다 한 번 불린다(`outcome`: `response`·`timeout`·`aborted`·`unavailable`). 대상 거절·인가 실패처럼 보내지 않은 요청은 부르지 않는다. `pathname`에 경로 안 ID가 그대로 있으니 지표 label 정규화(`/v1/jobs/:id`)는 앱이 한다. hook 예외·거부된 Promise는 삼켜 응답을 바꾸지 않는다. 응답은 받았지만 BFF가 리디렉션으로 보고 502 `ADMIN_PROXY_UPSTREAM_REDIRECT`로 거절했으면(3xx·따라간 리디렉션·다른 origin 응답) `rejected: "redirect"`가 붙고 `status`는 보낸 502, upstream 원 상태는 `upstreamStatus`다 — 거절한 3xx가 정상 응답으로 집계되지 않는다(UI 1.6.1). 타입은 호환되지만 `status`의 뜻이 바뀌었다 — `status`로 5xx를 세는 지표는 `rejected`가 있는 관측을 upstream 실패와 따로 센다. 예외로, 응답을 받은 뒤 전달 준비 중에 예외가 나면(정상 경로에서는 일어나지 않는다) 받은 upstream 상태를 `rejected` 없이 싣는다.
- 허용 밖 대상 경로는 기본 400 `ADMIN_PROXY_TARGET_REJECTED`다. `targetRejectedStatus: 403`(Geo 기존 의미) 또는 `404`로 바꿀 수 있다. 대상 검사는 인가보다 먼저라 404여도 허용 목록 자체를 숨기지는 않는다. 내부 주소 설정 오류 502는 그대로다.
- 앱 고유 헤더(Map의 수동 생성 토큰, Geo의 역할 헤더, live ticket의 Origin 전달)는 `authorize`가 돌려주는 `headers`나 `requestHeaders` 옵션으로 더한다.

## 공용 로그인으로 옮기기

앱은 `admin-auth`가 있는 UI 버전을 적용하는 PR에서 함께 바꾼다.

1. 로그인, 로그아웃, 비밀번호 변경 route를 위의 모양으로 바꾸고 앱의 실패 제한, 감사 전송, 아이디 비교 코드를 지운다.
2. 미들웨어의 세션 판정을 `createAdminPageGate`로 바꾼다. 앱 고유의 공개 경로와 전달 헤더는 남긴다.
3. 설정 화면의 세션 훅을 `useAdminSettingsSession`으로 바꾼다.
4. 해시를 만드는 앱의 함수를 `hashAdminPassword`로 바꾼다.
5. 프록시 단 수 설정을 [T-517의 이름](../tasks/T-517-admin-port-access.md#범위)으로 바꾼다. 이 PR에서 값은 바꾸지 않는다.
6. 세션에 `validFrom`을 준다([보기](#로그인)). **주지 않으면 비밀번호를 바꿔도 다른 기기의 로그인이 끝나지 않는다.** 오류가 나지 않으므로, 기기 두 대로 로그인해 한쪽에서 비밀번호를 바꾸면 다른 쪽이 끊기는 것을 확인한다. 빠지면 개발 서버에서 비밀번호 화면을 열 때 콘솔에 경고가 나온다. 일부러 쓰지 않으면 `validFrom: () => null`로 적는다. 기록을 세어 제한하는 앱은 `failureLimit: false`를 준다.

쿠키 이름, `audience`, `version`, 세션 비밀, `bindUserAgent`는 지금 값을 그대로 쓴다. 하나라도 바꾸면 모든 사용자가 다시 로그인해야 한다. 채택 PR에서는 이전 버전으로 만든 쿠키와 저장된 비밀번호로 로그인이 유지되는지 확인한다.

응답 본문이 `{error: 코드}`로 바뀐다. 공용 로그인 화면은 상태 코드만 보므로 고칠 것이 없다. 앱 시험이 옛 문구를 보면 함께 고친다. 로그인 기록의 새 사유(`misconfigured`, `session_state_unavailable`, `rate_limit_unavailable`, `password_state_unavailable`, `invalid_origin`, `invalid_json`, `body_too_large`, `records_dropped.<건수>`)에 화면 표시 이름을 더한다. 저장된 옛 사유의 이름은 지우지 않는다.

PinVi는 관리자 계정을 일반 사용자와 나누면서 이 로그인을 쓴다. Manager는 세션을 DB에 두므로 서버 코드를 옮기지 않고 [관리자 표준 §4](../standards/admin-console.md#4-로그인)의 규칙만 맞춘다.

## 서버 세션 모듈의 이관 노트

소비자 저장소는 각 앱의 이관 PR에서 바꾼다. 아래는 2026-12-17 기준 커밋(Map `b4489a1d7`, Geo `fa8f1e7b`, Weather `b54d0535`, Transport `2a85eb67`, Concierge `6944497`)의 대체 대상이다.

| 앱 | 대체할 로컬 코드 | 유지·설정할 것 |
|---|---|---|
| Map | `src/lib/auth.ts`의 세션·Origin·실패 제한·IP, `auth-audit.ts`, `proxy.ts`의 대상·헤더·요청 설정 | audience `kor-travel-map-admin`, `expectedSubject`, `allowMissingOrigin: true`(기존 동작 유지 시), 수동 생성 토큰 헤더, `publicPathPrefix: "/api/proxy"`(생성 응답 Location). 기존 proxy는 fetch가 3xx를 서버에서 따라갔지만 공용 handler는 기본 502이므로, 3xx를 내는 경로가 있으면 `allowRedirects: true`로 브라우저에 넘기거나 API 경로를 고친다 |
| Geo | `lib/auth.ts`, `request-ip.ts`, `auth-audit.ts`, `lib/proxy.ts`·`app/api/proxy/[...path]/route.ts`의 공통 부분 | audience `kor-travel-geo-ui`, `expectedSubject`, `allowMissingOrigin: true`, 감사 행 기반 durable 제한(`checkDurableLoginRateLimit`)은 `LoginRateLimitStore`로 감싸 유지, live e2e 행위자·역할 헤더, `/v2/` 접두 |
| Weather | `lib/session.ts`(세션·durable 캐시·rate-limit 클라이언트), 로그인 route의 메모리 제한·본문 읽기·IP, 로그아웃 route의 폐기 흐름 | audience `kor-travel-weather-admin-ui`, 기존 경로를 어댑터 옵션으로 명시, `forceSecure`(운영), 개발용 `${user}:${password}` 비밀(`allowWeakSecret`은 개발에서만), Basic Auth 미허용 정책 |
| Transport | `lib/session.ts`, `lib/rate-limit.ts`, `lib/origin.ts`, `proxy.ts`의 쿠키 존재 확인 | 기존 쿠키 형식(`{user, exp}`)이 달라 첫 배포 때 한 번 재로그인이 필요하다. `fuel` 공개 모드 라우팅 |
| Concierge | `lib/auth.ts`의 세션·Origin·실패 제한, `auth-audit.ts`, `app/api/v1/[...path]/route.ts`, `proxy.ts`의 판정 | audience `kor-travel-concierge-ui`, `version: 2`, `secret` 함수는 `KTC_UI_SESSION_SECRET` 자체를 `isStrongSessionSecret`로 확인한 뒤 `${비밀}:${nonce}`를 돌려준다(합친 값만 보면 미설정을 잡지 못한다). `auth-session-store.ts`의 폐기 표식은 `SessionRevocationStore`로 감싼다. 내부 경로 `/api/v1/` 접두(`allowPrefixes: ["/api/v1/"]`, route가 segment 앞에 `api`·`v1`을 붙이고 `publicPathPrefix: ""`). 왼쪽 XFF를 쓰던 IP 선택은 오른쪽 N번째로 바뀐다 |

공통 확인 사항:

- 신뢰 프록시 설정은 `parseTrustedProxyHops(env)`로 읽는다. 기존 참·거짓 플래그(`true`·`1`)는 1단으로 해석된다.
- Map·Geo는 Origin이 없는 요청을 허용했다. 공용 기본값은 거절이므로 그대로 두려면 `allowMissingOrigin: true`를 명시한다.
- `x-forwarded-proto`·`x-forwarded-host`는 `trustForwardedHeaders: true`일 때만 쓴다. TLS 종단 프록시가 헤더를 넣지 않으면 `publicOrigins`에 https 공개 origin을 두고, 쿠키는 `forceSecure`로 `Secure`를 강제한다.
- Python 쪽 로그인 제한·세션 폐기 저장 API의 공용 구현은 이 범위 밖이다. 현재 계약의 정본은 Weather API다.
