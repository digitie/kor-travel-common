# 관리 UI 서버 세션

관리 UI(Next.js)의 서버 쪽 인증 경계를 `@kor-travel/ui`의 서버 전용 subpath 다섯 개로 제공한다. 각 앱의 비밀·계정·내부 API 주소·저장소는 앱이 소유하고, 이 모듈은 옵션으로 받는다. Next.js를 import하지 않으며 Web Crypto와 `fetch`만 써서 Node Route Handler와 Edge 미들웨어 모두에서 동작한다. 클라이언트 컴포넌트에서 import하지 않는다(브라우저에서 `createAdminSession`·`createBffHandler`를 부르면 예외).

| subpath | 책임 |
|---|---|
| `@kor-travel/ui/admin-session` | HMAC 서명 세션 쿠키 발급·검증·폐기, 쿠키 옵션, 폐기 저장소(메모리·내부 API·읽기 캐시) |
| `@kor-travel/ui/admin-login-limit` | 로그인 실패 제한 저장소 계약(메모리·내부 API), 버킷 해시, 시도 가드 |
| `@kor-travel/ui/admin-auth-audit` | 로그인·로그아웃 감사 기록(대기 상한·무예외), 내부 API 수집기 |
| `@kor-travel/ui/admin-request` | 신뢰 프록시 클라이언트 IP, Origin 정규화·CSRF 판정, HTTPS 판정, 본문 상한 |
| `@kor-travel/ui/admin-bff` | BFF 프록시 대상 검증, 요청·응답 헤더 허용 목록, 취소·시간 초과·리디렉션 처리 |

비밀번호 해시 검증은 기존 `@kor-travel/ui/admin-password`, 로그인 후 이동 경로 정리는 `@kor-travel/ui/navigation`의 `createLoginPathSanitizer`를 그대로 쓴다.

## 세션 쿠키

쿠키 값은 `base64url(payload).base64url(HMAC-SHA256)`이고 payload는 `aud`·`exp`·`fp`·`iat`·`sid`·`sub`·`v`다. Map·Geo·Weather·Concierge가 쓰던 형식과 같으므로 같은 비밀·`audience`·`version`을 주면 이관 전에 발급한 쿠키도 그대로 검증된다. `fp`는 User-Agent 앞 300자의 HMAC이다(`bindUserAgent: false`로 끈다).

검증 결과는 네 가지다. 보호 자원은 `valid`만 허용한다.

| 상태 | 뜻 | 권장 응답 |
|---|---|---|
| `valid` | 서명·audience·version·만료·UA·계정이 맞고 폐기되지 않음 | 통과 |
| `invalid` | 쿠키 없음·위조·만료·폐기 | 페이지는 `/login?next=` 리디렉션, API는 401 |
| `misconfigured` | 비밀이 없거나 32자 미만·예시 값 | 503 |
| `unavailable` | 폐기 저장소·비밀 공급자를 확인하지 못함 | 503 + `retry-after` (fail-closed) |

`verifyRequest`는 GET·HEAD가 아니면 폐기 저장소에 `fresh` 확인을 요구한다. 다른 replica의 로그아웃이 상태 변경 요청에 바로 반영된다. 읽기 요청은 `createCachedRevocationStore`의 TTL(기본 10초, 최대 60초)만큼 늦게 반영될 수 있다.

`revoke`는 이 앱이 서명한 유효 세션만 저장소에 기록한다. 위조 쿠키로 폐기 표를 키울 수 없으며, 결과와 무관하게 route는 쿠키를 지운다.

```ts
// lib/admin-session.ts (서버 전용)
import { createAdminSession, createCachedRevocationStore, createHttpRevocationStore } from "@kor-travel/ui/admin-session";

export const adminSession = createAdminSession({
  audience: "kor-travel-weather-admin-ui",
  cookieName: "ktw_admin_session",
  secret: () => process.env.WEATHER_UI_SESSION_SECRET,
  expectedSubject: () => process.env.WEATHER_UI_USER?.trim() || "admin",
  https: { trustForwardedHeaders: true, fallback: process.env.NODE_ENV === "production" },
  revocations: createCachedRevocationStore(
    createHttpRevocationStore({
      baseUrl: () => process.env.WEATHER_API_INTERNAL_URL,
      headers: () => ({ "x-admin-token": process.env.WEATHER_ADMIN_TOKEN ?? "" }),
    }),
  ),
});
```

폐기 저장소를 주지 않으면 `audience`별 프로세스 메모리 저장소를 쓴다. 번들러가 route·페이지·미들웨어 층마다 모듈을 따로 만들어도 `globalThis`의 같은 Map을 공유한다(Geo #513의 원인). 재시작이나 다른 replica에는 남지 않으므로 replica가 둘 이상이면 공유 저장소를 주입한다. 파일·DB 저장소는 `SessionRevocationStore` 계약(`isRevoked`·`revoke`·선택 `forget`)을 구현하면 된다. Concierge의 파일 nonce 저장소는 `secret`을 함수로 넘겨 `${비밀}:${nonce}`를 돌려주고 폐기 표식을 같은 계약으로 감싼다.

## 로그인

로그인 route는 다음 순서를 지킨다.

1. `isSameOriginRequest`로 Origin을 확인한다. 기본은 Origin이 없으면 거절이며 `Sec-Fetch-Site: cross-site`는 항상 거절한다.
2. 버킷 키를 정한다. `trustedClientIp(request, { trustedProxyHops })`는 XFF의 오른쪽에서 N번째 값만 쓴다. 신뢰할 IP가 없을 때 503으로 막을지(Weather·Transport), 공용 버킷 하나로 묶을지(Geo)는 앱이 정한다. 내부 API로 보낼 때는 `hashLoginBucket`으로 해시한다.
3. `readBoundedJsonObject`로 본문을 상한(예: 4096바이트) 안에서 읽는다.
4. `createLoginGuard({ stores }).attempt(bucket, verify)`로 확인 → 검증 → 실패 기록/성공 시 초기화를 한 번에 처리한다. 결과 `limited`는 429 + `retry-after`, `unavailable`은 503이다. 같은 버킷의 동시 시도는 기본 1개만 진행한다.
5. 기존 유효 쿠키가 있으면 `revoke`한 뒤 `issue`로 새 쿠키를 만들고 `cookieOptions(request)`로 설정한다.
6. 결과마다 `createAuthAuditRecorder`로 감사 기록을 남긴다. 기록은 예외를 던지지 않고 `timeoutMs`(기본 2초) 뒤에는 반환한다.

```ts
const guard = createLoginGuard({
  stores: [
    createMemoryLoginRateLimitStore({ key: "weather-admin" }),
    createHttpLoginRateLimitStore({ baseUrl: () => process.env.WEATHER_API_INTERNAL_URL, headers: internalHeaders }),
  ],
});
const result = await guard.attempt(await hashLoginBucket(`ip:${ip}`), () => verifyAdminLogin(body));
```

내부 API 저장소의 계약은 Weather를 따른다. `POST {prefix}/check|failure|success`에 `{bucket_hash}`(64자리 hex)를 보내고 `{allowed, retry_after}`·`{cleared: true}`를 받는다. 응답이 다르면 저장소 장애로 보고 로그인을 막는다. 실패 알림(`onUnavailable`)에는 동작·원인 분류·상태 코드·경과 시간만 넘긴다.

## 미들웨어

```ts
export async function middleware(request: NextRequest) {
  if (isStateChangingMethod(request.method) && !isSameOriginRequest(request, { publicOrigins })) {
    return new NextResponse("교차 사이트 요청이 차단되었습니다.", { status: 403 });
  }
  const session = await adminSession.verifyRequest(request);
  if (session.status === "valid") return NextResponse.next();
  if (session.status === "misconfigured" || session.status === "unavailable") {
    return new NextResponse(null, { status: 503, headers: { "retry-after": "5", "cache-control": "no-store" } });
  }
  // invalid: 페이지는 로그인으로, API는 401
}
```

로그아웃·재로그인 route가 다른 runtime에서 돌면 미들웨어에서 `adminSession.forget(cookie, request)`를 먼저 불러 이 프로세스의 읽기 캐시를 비운다(Weather 방식).

## BFF 프록시

```ts
// app/api/v1/[...path]/route.ts
const proxy = createBffHandler({
  internalBase: () => process.env.APP_API_INTERNAL_URL ?? "http://127.0.0.1:12701",
  allowPrefixes: ["/v1/"],
  authorize: async (request) => {
    const session = await adminSession.verifyRequest(request);
    if (session.status !== "valid") return bffProblem(session.status === "invalid" ? 401 : 503, "AUTH_REQUIRED", "로그인이 필요합니다.");
    return { headers: { "x-app-actor": session.subject, "x-app-admin-proxy-secret": process.env.APP_ADMIN_PROXY_SECRET } };
  },
  timeoutMs: 30_000,
});
export async function GET(request: Request, context: { params: Promise<{ path: string[] }> }) {
  return proxy(request, (await context.params).path);
}
```

- segment는 디코드 후 `/`·`\`·`.`·`..`·제어 문자를 거절하고 다시 인코딩한다. 내부 기준 주소의 경로는 버리고 origin만 쓴다.
- 요청 헤더는 `DEFAULT_BFF_REQUEST_HEADERS`(accept, accept-language, content-type, idempotency-key, if-match, if-none-match, user-agent)만 전달한다. 쿠키·`authorization`·전달 체인은 넘기지 않는다. 브라우저의 `x-request-id`는 버리고 새로 발급한다.
- 응답 헤더는 `DEFAULT_BFF_RESPONSE_HEADERS`만 돌려준다. `set-cookie`·`content-encoding`·`content-length`는 넘기지 않는다.
- 브라우저 취소는 내부 요청까지 전파되고 499가 된다. `timeoutMs`를 넘기면 504, 연결 실패는 502, 내부 리디렉션은 위치를 숨기고 502다. 오류 본문은 `application/problem+json`이다.
- 앱 고유 헤더(Map의 수동 생성 토큰, Geo의 역할 헤더, live ticket의 Origin 전달)는 `authorize`가 돌려주는 `headers`나 `requestHeaders` 옵션으로 더한다.

## 이관 노트

소비자 저장소는 각 앱의 이관 PR에서 바꾼다. 아래는 대체 대상 목록이다.

| 앱 | 대체할 로컬 코드 | 유지할 것 |
|---|---|---|
| Map | `src/lib/auth.ts`의 세션·Origin·실패 제한·IP, `auth-audit.ts`, `proxy.ts`의 대상·헤더·요청 설정 | 수동 생성 토큰 헤더(`appendManualFeatureCreateHeaders`), 환경 변수 이름, audience `kor-travel-map-admin` |
| Geo | `lib/auth.ts`, `request-ip.ts`, `auth-audit.ts`, `lib/proxy.ts`·`app/api/proxy/[...path]/route.ts`의 공통 부분 | 감사 행 기반 durable 제한(`checkDurableLoginRateLimit`)은 `LoginRateLimitStore`로 감싸 유지, live e2e 행위자·역할 헤더 |
| Weather | `lib/session.ts`(세션·durable 캐시·rate-limit 클라이언트), 로그인 route의 메모리 제한·본문 읽기·IP, 로그아웃 route의 폐기 흐름 | 개발용 `${user}:${password}` 비밀(`allowWeakSecret`은 개발에서만), Basic Auth 미허용 정책 |
| Transport | `lib/session.ts`, `lib/rate-limit.ts`, `lib/origin.ts`, `proxy.ts`의 쿠키 존재 확인 | 기존 쿠키 형식(`{user, exp}`)이 달라 첫 배포 때 한 번 재로그인이 필요하다. `fuel` 공개 모드 라우팅 |
| Concierge | `lib/auth.ts`의 세션·Origin·실패 제한, `auth-audit.ts`, `app/api/v1/[...path]/route.ts`, `proxy.ts`의 판정 | `auth-session-store.ts`(파일 nonce·폐기 표식)는 `secret` 함수와 `SessionRevocationStore` 구현으로 유지. 왼쪽 XFF를 쓰던 IP 선택은 오른쪽 N번째로 바뀐다 |

공통 확인 사항:

- 신뢰 프록시 설정은 `parseTrustedProxyHops(env)`로 읽는다. 기존 참·거짓 플래그(`true`·`1`)는 1단으로 해석된다.
- Map·Geo는 Origin이 없는 요청을 허용했다. 공용 기본값은 거절이므로 그대로 두려면 `allowMissingOrigin: true`를 명시한다.
- `x-forwarded-proto`·`x-forwarded-host`는 `trustForwardedHeaders: true`일 때만 쓴다. TLS 종단 프록시가 헤더를 넣지 않으면 `publicOrigins`에 https 공개 origin을 둔다.
- Python 쪽 로그인 제한·세션 폐기 저장 API의 공용 구현은 이 PR 범위 밖이다. 현재 계약의 정본은 Weather API다.
