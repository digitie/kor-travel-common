# kor-travel-common OpenAPI·REST 규약

이 문서는 [규칙 문서 색인](README.md)에 속한 FastAPI 백엔드 여덟 개의 REST/OpenAPI 규약의 정본이다. 마지막 갱신: 2026-12-25.

규칙 ID `M1~M10`(MUST)·`S1~S13`(SHOULD)·`N1~N8`(MUST NOT)은 조사 문서 [openapi 횡단 비교](../survey/cross/openapi.md) §3의 번호를 잇는다. `M3.1`처럼 점 번호는 공용 문서가 보탠 것이다. 예외는 [openapi-exceptions.yaml](openapi-exceptions.yaml)에만 등록한다. "근거" 열의 `oa` 절은 2026-09 조사의 기록이며 지금 앱의 상태가 아니다.

## 1. 목표와 기준

- 앱끼리 서로의 OpenAPI 산출물을 받아 쓴다. 오류 본문, 페이지 나누기, 요청 ID가 앱마다 다르면 그 비용을 받는 쪽이 낸다. 그래서 새로 만드는 표면부터 같게 한다.
- 기존 계약을 깨지 않는다. 새 표면은 MUST, 기존 표면은 SHOULD와 예외 등록으로 나눈다(§3). 예외에는 반드시 `review` 날짜가 있고, `sunset: null`은 "무기한"이지 "검토 면제"가 아니다.
- 오류 본문, health 응답, 지표 이름은 각 앱의 계약이다. 공용 모듈로 통일하지 않는다([ADR-020](../adr/020-python-ui-scope-after-resurvey.md)). 이 문서는 새로 만들 때 고를 모양을 정한다.
- 계정, 세션 저장소, 역할별 권한은 이 규약의 범위 밖이다([ADR-015](../adr/015-common-shared-systems-scope.md)).

## 2. 문서 사용법

| 변경 대상 | 상세 정본 |
|---|---|
| 규칙의 적용 강도(즉시/신규/기존)와 예외 등록 | 이 문서 §3·§6 |
| 예외 항목의 실제 값 | [openapi-exceptions.yaml](openapi-exceptions.yaml) |
| Python 구현(export 명령줄·요청 ID·probe) | [backend-stack](backend-stack.md) |
| 산출물과 생성 타입의 비교 | 앱의 CI. 공용 workflow는 만들지 않는다([ci-deploy](ci-deploy.md) §3.4) |
| `openapi-typescript` 버전 값 | [versions](versions.md)·`versions.json` |
| 소비 저장소 매니페스트의 `openapi.exceptions` 항목 | [consumer adoption](../runbooks/consumer-adoption.md) |
| 결정 이유 | [ADR-009](../adr/009-openapi-rest-conventions.md)([ADR 색인](../adr/README.md)) |
| 앱별 처음 상태(2026-09) | [openapi 횡단 비교](../survey/cross/openapi.md) §2·§4 |

용어: **표면**(surface) = 한 앱이 한 principal에게 노출하는 경로 집합(예: map `admin`/`user`/`service` profile, geo `/v1`·`/v2`). **신규 표면** = 새 앱, 새 버전 prefix, 새 라우터 모듈. **기존 표면** = 이미 배포해 다른 앱이나 화면이 쓰는 경로.

## 3. 적용 계층

| 계층 | 규칙 | 적용 | 근거 |
|---|---|---|---|
| 1. 즉시 MUST | M2·M4·M9·M10·N6·N7 | 모든 표면. 응답 본문을 바꾸지 않는 additive 변경이므로 예외는 task 완료 시점까지의 기한부(`sunset` 필수)만 허용 | D-14; `oa` §3.1 M2·M4·M9, §3.3 N6·N7 |
| 2. 신규 MUST · 기존 SHOULD + 예외 | M1·M3·M5·M6·M7·M8·N1~N5·N8 | 신규 표면은 MUST. 기존 표면은 SHOULD이며 미준수 항목을 `openapi-exceptions.yaml`에 등록(`sunset` null 허용, `review` 필수) | D-14; `oa` §4 앱별 난이도 |
| 3. SHOULD | S1~S13 | 신규 표면과 개편 시 적용. 미준수는 예외 등록 없이도 허용하되 소비자 매니페스트에 "미채택"으로 보고 | D-14; `oa` §3.2 |

계층 2에서 "기존 표면 SHOULD"는 검사에서 report만 내고 fail하지 않는다. fail 승격은 `versions.json`의 `consumers.<repo>.enforce`가 소유하는 3단 강제 수준을 따른다.

## 4. 규칙

### 4.1 MUST

| ID | 규칙 | 근거 |
|---|---|---|
| M1 | OpenAPI 산출물을 저장소에 커밋하고 `export --check`를 CI 필수 검사로 둔다. 직렬화는 결정적이어야 한다: `sort_keys=True`, `indent=2`, `ensure_ascii=False`, 파일 끝 개행 1개. 저장 위치는 앱(또는 API 패키지) 루트 `openapi.json`, profile이 있으면 `openapi.<profile>.json` | `oa` §2.11 |
| M2 | `servers`를 산출물에 넣지 않는다(`servers=[]` 또는 export 후 제거) | `oa` §2.1 |
| M3 | 에러 본문은 RFC 7807 `application/problem+json`이며 확장 멤버 `code`(UPPER_SNAKE), `request_id`, `errors[]{field,message}`를 필수로 둔다. 모든 4xx/5xx와 `default`를 `ProblemDetail`로 선언하고 자동 `HTTPValidationError`는 제거한다 | `oa` §2.5 |
| M3.1 | 검증 오류 상태 코드는 **422** 기본이다. 다르게 쓰는 앱은 예외로 등록한다 | `oa` Q2 |
| M3.2 | `type`은 `about:blank`(기본) 또는 앱이 소유하는 안정 URI다. URI를 쓰면 코드별로 값이 변하지 않아야 하고 앱 문서에서 해석 가능해야 한다 | `oa` §2.5 |
| M3.3 | `errors[]` 항목은 `field`(경로 문자열, 예 `body.lat`)와 `message`만 필수이며 pydantic `loc`/`msg`/`type`은 그 둘로 정규화한다. `input`/`ctx`/`url`은 싣지 않는다(N4) | — |
| M4 | 모든 응답에 `X-Request-ID` 헤더를 싣는다. 수신 값은 M4.1 형식 검증을 통과했을 때만 재사용하고 아니면 서버가 발급한다. 에러 본문 `request_id`와 같은 값이며 로그에 바인딩한다 | `oa` §2.5 |
| M4.1 | 형식: UUID v4/v7(하이픈 포함 36자) 또는 ULID(Crockford base32 26자). 128자 이하의 인쇄 가능 ASCII만 허용하고 공백·제어 문자가 있으면 무효로 본다. 서버 발급 기본은 UUID v4(v7 허용). 수신 값을 믿을지는 앱이 `trust_incoming`으로 정하고, 공용 미들웨어의 기본은 믿지 않는 것(`False`)이다. 응답 헤더 표기는 `X-Request-ID`이고 수신은 대소문자를 구분하지 않는다. CORS는 이 헤더를 expose한다 | D-14, `oa` Q9 |
| M5 | 비버저닝 운영 경로는 `/health`(외부 의존 없는 liveness), `/readyz`(의존성 점검, 저하 시 503), `/version`으로 고정한다. `/metrics`는 `include_in_schema=False` + production 토큰 필수. 나머지 업무 경로는 `/v1/...` 아래 둔다. 응답 본문은 앱의 계약이다([ADR-020](../adr/020-python-ui-scope-after-resurvey.md) #2). §4.4의 모양은 새로 만들 때의 예시다. 다른 경로를 쓰는 앱은 예외로 등록한다 | `oa` §2.10, `be` §2.5 |
| M5.1 | 버전 prefix는 신규 앱·신규 표면에서 `/v1`이다. 다른 접두를 쓰는 기존 경로는 예외로 등록한다. BFF 뒤에 있는 앱은 외부 경로가 프론트 route handler에서 정해지므로 `sunset: null`을 허용한다 | `oa` §2.2 |
| M6 | 좌표 필드명은 `lon`/`lat`, 배열·GeoJSON은 lon-first, CRS는 EPSG:4326, bbox는 `min_lon,min_lat,max_lon,max_lat` 4개 float 파라미터 | `oa` §2.7 |
| M7 | 시각은 ISO 8601 offset 포함(tz-aware). 입력은 pydantic `AwareDatetime`으로 받고 offset 없는 값은 거부한다. 앱이 문서로 "offset이 없으면 KST로 읽음"을 택할 수 있으나 기본은 거부다. 저장 tz는 앱 소유 | `oa` §2.7 |
| M8 | 인증은 `components.securitySchemes`에 선언하고 operation별 `security`를 채운다(`APIKeyHeader(scheme_name=...)` + `Security`). 쿠키 세션도 `apiKey in=cookie`로 선언한다. 공용 의존성(`service_token_dependency`, `public_api_key_dependency`)은 헤더와 query를 스스로 선언한다 | `oa` §2.4 |
| M8.1 | 앱 고유 헤더 이름은 `X-<AppId>-<Purpose>` 형식이다. `<Purpose>` 어휘: `Api-Key`, `Service-Token`, `Actor`, `Roles`, `Admin-Proxy-Secret`, `Ops-Token`, `Ops-Scope`. `<AppId>`는 풀네임(`Kor-Travel-Map`)이든 약어(`KTG`·`KTC`)든 앱이 소유하되 앱당 하나만 쓴다(D-22). 공통 헤더 `X-Request-ID`·`Idempotency-Key`·`If-Match`·`Retry-After`·`ETag`는 접두를 붙이지 않는다. 어휘 밖 Purpose는 예외 등록 | `oa` §2.4 |
| M9 | export 산출물은 운영이 실제로 제공하는 표면이다. 환경 플래그에 따라 등장하는 route는 export 시 production 자세로 계산하거나 테스트로 차단한다 | `oa` §3.1 |
| M10 | 다른 저장소가 sha256으로 고정해 쓰는 OpenAPI 산출물을 바꾸면, 받는 쪽의 고정값을 고치는 PR을 함께 준비한다. 준비 없이 병합하지 않는다. 고정하는 방법은 두 앱이 정한다 | `oa` §2.11 |

### 4.2 SHOULD

| ID | 규칙 | 근거 |
|---|---|---|
| S1 | 성공 응답은 `{data, meta}` envelope. `meta = {request_id, duration_ms, page?}`, `data`는 payload만(목록은 `{items:[...]}`). 운영 표면 `{ops}`는 additive 확장 `generated_at`·`live_cursor`(원장 seq 10진 문자열)·`sources[]`(`{name, status: ok·stale·unavailable, checked_at, reason?}`)를 더한다 — 정본 모델은 `kortravelcommon.ops.models.OpsMeta`([운영 콘솔 설계](../architecture/ops-console.md) §4.2) | `oa` §3.2 |
| S2 | 목록은 cursor 페이지네이션: 요청 `page_size`+opaque `cursor`, 응답 `meta.page{page_size, next_cursor(null=끝), total?}`, `total`은 `include_total=true` opt-in. 관리자 표의 페이지 점프에는 `limit`+`offset` 변형(`meta.page{limit,offset,returned,total}`)을 허용한다. `has_more`는 additive 옵션으로만 | `oa` §2.6 |
| S3 | cursor는 opaque + 버전 + query fingerprint + HMAC 서명. 위조·재사용은 요청 처리 전 4xx이며 common 기본은 422(`CURSOR_TAMPERED`) | `oa` §2.6 |
| S4 | 정렬은 `sort`(enum) + `order`(`asc\|desc`), 다중값은 단수 반복 파라미터, 자유 검색 `q`, lifecycle `status`, 범위 `min_*/max_*`, 시각 `*_from/*_to` | — |
| S5 | 낙관적 동시성은 strong ETag `"<revision>"` + `If-Match`(누락 428, 불일치 412, 형식 오류 422). 조건부 GET은 `If-None-Match`/304. CORS는 `ETag`, `Retry-After`, `X-Request-ID`를 expose | `oa` §2.8 |
| S6 | 재시도 가능한 비멱등 POST는 UUID `Idempotency-Key`, 재생 시 `Idempotency-Replayed: true`, 본문 불일치 409 | — |
| S7 | 429는 `Retry-After` 필수 | `oa` §2.9 |
| S7.1 | 오류 코드 이름은 앱이 소유한다. 새로 정할 때 권하는 이름: 400 `BAD_REQUEST`, 401 `UNAUTHORIZED`, 403 `FORBIDDEN`, 404 `NOT_FOUND`, 409 `CONFLICT`, 412 `PRECONDITION_FAILED`, 422 `VALIDATION_ERROR`, 428 `PRECONDITION_REQUIRED`, 429 `TOO_MANY_REQUESTS`, 500 `INTERNAL_ERROR`, 503 `SERVICE_UNAVAILABLE` | `oa` §2.5 |
| S8 | operationId는 `generate_unique_id_function`으로 `{tag}_{함수명}`(태그 없으면 함수명)으로 안정화한다 | `oa` §2.3 |
| S9 | 태그는 kebab-case 라우터 단위, 최상위 `openapi_tags`로 설명 제공 | — |
| S10 | 프런트 타입은 `openapi-typescript`(버전은 `versions.json`)로 생성한다. 스크립트 이름은 `gen:types`와 `gen:types:check`, 출력 경로는 `src/api/types.ts`나 `types/api.gen.ts` 하나로 하고 앱의 CI가 `gen:types:check`를 돌린다 | `oa` §2.11 |
| S10.1 | 화면이 Zod 스키마를 따로 두면 OpenAPI 산출물과 같은지 시험한다. 이때 `openapi-typescript`는 강제하지 않는다 | `oa` Q5 |
| S11 | CORS는 브라우저 노출 표면에만 적용하고 service/operator/metrics 표면은 CORS를 광고하지 않는다 | — |
| S12 | production에서 `docs_url`/`redoc_url`을 끄고 `/openapi.json`은 유지한다 | — |
| S13 | 여러 principal이 있으면 profile별 export(admin/user/service)와 미참조 schema 가지치기, user profile의 raw 필드 금지 목록을 둔다 | — |

### 4.3 MUST NOT

| ID | 규칙 | 근거 |
|---|---|---|
| N1 | 와이어와 다른 에러 스키마를 스펙에 남기지 않는다(자동 422 `HTTPValidationError`가 스펙에 있는데 실제는 problem+json인 상태) | `oa` §2.5 |
| N2 | 신규 표면에서 API 키를 query string으로 받지 않는다. VWorld 호환 `?key=`는 문서화된 legacy 예외로만. 브라우저 지도처럼 헤더를 붙일 수 없는 곳은 허용한 사이트를 적은 공개 읽기 키만 예외다([채택 안내](../runbooks/api-callers.md#주소에-붙이는-키)) | 주소는 접근 로그와 Referer에 남는다 |
| N3 | 신규 표면에서 FastAPI 기본 `{detail}` 에러 본문을 쓰지 않는다 | `oa` §2.5 |
| N4 | pydantic 검증 오류의 `input`/`ctx`/`url`을 응답에 그대로 싣지 않는다 | `oa` N4 |
| N5 | 신규 표면에서 `x`/`y`, `lng`, `latitude`/`longitude` 혼용을 만들지 않는다 | `oa` §2.7 |
| N6 | 환경 플래그에 따라 있다 없다 하는 route를 커밋 산출물에 넣지 않는다 | `oa` §3.3 |
| N7 | 커밋 산출물에 호스트별 `servers`를 넣지 않는다 | `oa` §2.1 |
| N8 | liveness `/health`에서 DB 등 외부 의존성을 호출하지 않는다(readiness로 분리) | `oa` §2.10 |

### 4.4 본문·헤더 예시

규칙의 형태를 고정하기 위한 예시다(값은 임의). 예시에 필드를 더하는 것은 additive이고, 예시에 있는 필드를 빼는 것은 계약 변경이다.

에러(M3·M3.1·M3.3·M4·S7.1):

```json
{
  "type": "about:blank",
  "title": "Unprocessable Entity",
  "status": 422,
  "detail": "요청 본문 검증에 실패했습니다.",
  "code": "VALIDATION_ERROR",
  "request_id": "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77",
  "errors": [
    { "field": "body.lat", "message": "위도는 -90과 90 사이여야 합니다." }
  ]
}
```

성공 envelope(S1·S2):

```json
{
  "data": { "items": [ { "id": "f_01", "lon": 126.978, "lat": 37.566 } ] },
  "meta": {
    "request_id": "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77",
    "duration_ms": 12,
    "page": { "page_size": 50, "next_cursor": null }
  }
}
```

운영 경로(M5; 위에서부터 `/health`·`/readyz`(503)·`/version`):

```json
{ "status": "ok", "service": "kor-travel-map-api" }
{ "status": "degraded", "ready": false, "components": [ { "name": "db", "status": "timeout", "latency_ms": 1500 } ] }
{ "service": "kor-travel-map-api", "version": "0.2.0", "commit": "c494e227" }
```

`X-Request-ID` 흐름(M4·M4.1; BFF 체인의 발급자 결정, `oa` Q9):

| 위치 | 동작 |
|---|---|
| 브라우저 → Next BFF | 브라우저가 보낸 값은 M4.1 검증을 통과할 때만 전달하고, 아니면 BFF가 발급한다 |
| BFF → 백엔드 | `X-Request-ID`를 전달한다. 백엔드는 다시 검증한 뒤 echo한다(앱이 그 BFF를 믿도록 `trust_incoming`을 정했을 때) |
| `trust_incoming=False`인 앱(기본) | 수신 값을 버리고 서버가 발급한다. 응답 헤더로 새 값을 돌려주므로 BFF 로그는 두 값을 함께 남긴다 |
| 백엔드 ↔ 타 서비스 | 호출 측이 자기 요청 ID를 전달하고 응답의 `X-Request-ID`를 로그에 바인딩한다 |
| 응답 | `X-Request-ID` 헤더, 에러 본문 `request_id`, `meta.request_id`(S1)가 모두 같은 값이다 |

## 5. 앱별 적용 상태

앱마다 다른 점은 [openapi-exceptions.yaml](openapi-exceptions.yaml)이 정본이고, 여기에 다시 적지 않는다. 처음 비교는 [조사](../survey/cross/openapi.md) §4에 있다. 등록한 예외가 지금도 맞는지는 `review` 날짜에 다시 본다([T-506](../tasks/T-506-quarterly-drift-audit.md)).

### 5.1 신규 표면 체크리스트

새 앱·새 prefix·새 라우터를 만들 때 설계 단계에서 확인한다. 항목마다 규칙 ID를 적어 리뷰 evidence로 남긴다.

1. 경로는 `/v1/...` 아래이고 `/health`·`/readyz`·`/version`·`/metrics`만 비버저닝인가(M5·M5.1).
2. 에러 핸들러가 problem+json + `code`/`request_id`/`errors[]`를 내고 스펙에서 `HTTPValidationError`가 제거됐는가(M3·N1).
3. `X-Request-ID` 미들웨어가 등록됐고 로그 필터에 바인딩되는가(M4).
4. 인증 헤더 이름이 `X-<AppId>-<Purpose>`이고 `securitySchemes`에 선언됐는가(M8·M8.1). query string 키는 없는가(N2).
5. 좌표는 `lon`/`lat`·bbox 4 float·EPSG:4326, 시각은 `AwareDatetime`인가(M6·M7·N5).
6. export 명령이 있고 앱의 CI에 `--check`가 있는가(M1). 환경 플래그 route는 production 자세로 계산되는가(M9·N6).
7. 목록은 `page_size`+`cursor`(또는 offset 변형)이고 `meta.page` 형식인가(S2). 정렬·필터 파라미터 이름이 S4인가.
8. 프론트가 `gen:types:check`를 CI에 두는가(S10).
9. 타 저장소가 이 표면을 sha256 pin으로 소비하는가 — 그렇다면 M10 동반 PR 규칙을 PR 본문에 적는다.

## 6. 예외 레지스트리

정본은 [openapi-exceptions.yaml](openapi-exceptions.yaml) 하나다. 표를 따로 만들지 않는다.

### 6.1 항목 형식

```yaml
- app: geo                       # 앱의 짧은 이름. 이미 쓰는 이름을 그대로 쓴다
  rule: M3                       # 이 문서의 ID(M/S/N, 점 번호 포함) 또는 backend-stack.md의 BE-n
  surface: "/v1/*"               # 경로 접두, profile 이름, 또는 "*"(앱 전체)
  reason: "…"                    # 근거와, 닫을 일이 있으면 그 할 일 번호
  sunset: null                   # ISO 날짜 또는 null(무기한). 계층 1 규칙은 null 금지
  review: 2026-12-31             # ISO 날짜. 등록일 + 6개월 이내, 분기 감사(T-506) 주기에 맞춤
  owner: kor-travel-geo          # 예외를 닫을 저장소
```

### 6.2 등록·검토 규칙

1. 예외 한 항목은 앱 하나·규칙 하나·표면 하나다. 같은 앱의 여러 규칙은 항목을 나눈다.
2. `sunset`이나 `review`를 늦추려면 까닭을 적은 common PR로 한다. 날짜를 보는 도구는 아직 없어 분기 감사에서 사람이 본다.
3. `review`가 지난 항목은 분기 감사(T-506)에서 재판정한다. 재판정 결과는 유지(새 `review`)·축소(`surface` 좁힘)·삭제 중 하나다.
4. 소비 저장소 매니페스트 `kor-travel-common.lock.json`의 `openapi.exceptions`는 이 레지스트리에서 자기 앱 항목의 `rule`·`surface` 목록을 그대로 복사한다(D-19). 매니페스트에만 있고 레지스트리에 없는 예외는 무효다.
5. 계층 3(S1~S13) 미채택은 예외가 아니라 "미채택"이며 등록하지 않는다. 단 변경이 타 저장소를 깨뜨리는 경우는 계층 3이라도 등록해 M10과 같은 동반 PR 규칙을 적용한다.

### 6.3 소비자 매니페스트 발췌

소비 저장소 `kor-travel-common.lock.json`(D-19)의 `openapi` 항목은 레지스트리의 자기 앱 항목을 `rule`·`surface`로만 복사한다(사유·기한은 레지스트리가 정본).

```json
{
  "openapi": {
    "exceptions": [
      { "rule": "M3", "surface": "/v1/*" },
      { "rule": "M5", "surface": "/v1/healthz, /v1/readyz" }
    ]
  }
}
```

## 7. 검증 gate

| gate | 명령·도구 | 실행 위치 | 실패 조건 |
|---|---|---|---|
| export drift | 앱의 export 명령에 `--check`. 명령줄은 `kortravelcommon.openapi.openapi_cli`로 만들 수 있다 | 앱 CI | 커밋한 JSON과 다름 |
| production 표면 | 환경 플래그 route가 산출물에 없는지 보는 시험 | 앱 시험 | export 산출물에 플래그 route 포함 |
| typegen drift | `npm run gen:types:check` | 앱 CI | 생성 타입이 커밋본과 다름 |
| Zod 일치 | OpenAPI와 Zod가 같은지 보는 시험(S10.1) | 앱 CI | 필드나 타입이 다름 |
| 예외 레지스트리 | `sunset`·`review` 날짜와 형식 | common PR 리뷰, 분기 감사 | 형식 오류, `sunset` 경과, 계층 1 규칙에 `sunset: null` |
| 교차 pin | 받는 쪽 앱의 고정값 시험 | 산출물을 바꾸는 PR 리뷰 | M10 위반 |
| 규약 리뷰 | 2인 독립 리뷰([agent workflow](../runbooks/agent-workflow.md)) | common PR | 이 문서와 yaml은 면제하지 않는다 |

도구가 통과했다는 사실은 계약 호환을 증명하지 않는다. 계약 변경은 소비자 빌드·e2e evidence를 요구한다(D-25 NOT_RUN 규칙).

## 8. 열린 결정

- 지표 경로의 인증은 Bearer를 권한다. 다른 방식을 쓰는 앱은 예외로 등록한다.
- 지금 앱의 오류 본문을 이 규약으로 옮기는 일은 계획에 없다. 앱이 계약을 바꿀 때 함께 정한다.

## 9. 근거

- 결정: [ADR-009](../adr/009-openapi-rest-conventions.md), [ADR-015](../adr/015-common-shared-systems-scope.md), [ADR-020](../adr/020-python-ui-scope-after-resurvey.md), [설계 브리프](../plan/design-brief.md) D-14·D-15·D-19·D-22·D-25.
- 처음 비교(2026-09): [openapi 횡단 비교](../survey/cross/openapi.md), [backend 횡단 비교](../survey/cross/backend.md) §2.5·§2.10·§2.18.
