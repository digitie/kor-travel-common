# T-225 관리 셸 역할 형식 오류 보고기 공용화 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P2
- Gate: 패키지 빌드·단위 시험·2인 적대적 리뷰(설계 2회 완료, 구현 리뷰 별도), 릴리스 뒤 소비자(geo·PinVi) 교체 PR 빌드
- 선행: 없음
- 외부 선행: common 릴리스(UI 1.7.0·Python 1.9.0 후보, 별도 단계) 뒤 소비 앱 교체 PR(geo·PinVi 필수 — 각 소비자 저장소)

> 2026-12-18 설계 리뷰 2회를 거쳐 구현 범위를 확정했다. 구현은 draft PR #268이다. 이 task는 **common 게이트**(이 저장소 시험)와 **릴리스 뒤 소비자 게이트**를 나눠 닫는다(§수용 기준). common 릴리스 전에는 DONE으로 옮기지 않는다.

## 목표

공용 `useAdminRoles`(`@kor-travel/ui/admin-roles-notice`, [AC-17](../standards/admin-console.md))의 `onIssue`를 운영 지표로 보내는
"역할 형식 오류 보고기"가 두 앱에 같은 설계로 복제됐다. common으로 올리고 두 복제본을 지운다.

- kor-travel-geo [#707](https://github.com/digitie/kor-travel-geo/pull/707)·#708(`origin/main`): `kor-travel-geo-ui/lib/admin-roles-issue-report.ts`(브라우저),
  `app/api/metrics/admin-roles-issues/route.ts` + `lib/admin-roles-issue-metrics.ts`(Next route·카운터·상한), 지표 `ktg_ui_admin_roles_issues_total{issue}`.
- PinVi [#919](https://github.com/digitie/pinvi/pull/919)(**아직 main에 없다** — 브랜치 `claude/followups-after-915`): `apps/web/lib/admin-roles-issue-report.ts`(브라우저, 다른 origin API로),
  `apps/api/app/api/v1/admin_roles_issues.py` + `apps/api/app/core/admin_roles_issue_metrics.py`(FastAPI·prometheus_client·상한),
  지표 `pinvi_web_admin_roles_issues_total{issue}`.

두 복제본이 공유하는 **전선 계약**(바꾸지 않는다): 라벨은 `issue` 하나, 값은 `AdminRolesIssue` 닫힌 5값(`missing`·`not-array`·`invalid-entry`·
`unknown-role`·`too-many`)을 0부터 노출 + 라벨 없는 dropped counter · 응답 본문·역할 값·사용자·토큰·URL은 보내지도 남기지도 않음 ·
로그인 세션 필수 · Origin 필수(없거나 다르면 403) · 본문 512B · 세션(사용자)당 5/60s · 프로세스 30/60s(넘치면 204 + dropped) ·
브라우저는 문서(페이지 적재)당 같은 묶음 1회 · beacon 우선, fetch 대체 · 요청 실패(identity 응답이 2xx가 아님)·서버가 역할 설정을
거절한 경우는 세지 않음 · `onIssue`는 셸(layout) 한 곳에서만 · 경보 `increase(<prefix>_admin_roles_issues_total[1h]) > 0`(`for:` 없음, warning).
설계 리뷰는 이 계약이 건전하다고 판정했고, 처음 스케치의 **조합 방식**(보안을 호출자에게 맡김·Python 모듈 한 덩어리)만 고쳤다.

## 고정 결정(설계 리뷰 반영)

### 조각과 이름

| 조각 | 위치 | 이름 | 실행 위치 |
|---|---|---|---|
| 닫힌 어휘(단일 정본, 말단 모듈) | `@kor-travel/ui/admin-roles-issues` | `ADMIN_ROLES_ISSUES`(`as const` 배열), `AdminRolesIssue`, `isAdminRolesIssue` | 어디서나(React·lucide import 없음) |
| 브라우저 보고기 | `@kor-travel/ui/admin-roles-issue-report` | `createAdminRolesIssueReporter({ endpoint })` → `(event: AdminRolesIssueEvent) => void` | 클라이언트 |
| Next route 처리기 팩토리 | `@kor-travel/ui/admin-metrics`(기존 subpath에 추가) | `createAdminRolesIssueMetrics({ prefix, isAllowedOrigin, getSessionKey, … })` → `{ handleReport(request), metrics }` | 서버(Edge 안전: `node:crypto` 없음) |
| Python 어휘 | `kortravelcommon.admin_roles` | `ADMIN_ROLES_ISSUES` 튜플 | 어디서나 |
| Python 핵심(Prometheus 없음, extra `web`) | `kortravelcommon.web.admin_roles_issues` | `make_admin_roles_issue_router(...)`, `parse_admin_roles_issue_report`, `AdminRolesIssueLimiter`, `MAX_REPORT_BYTES` | 서버 |
| Python 카운터 도우미(extra `prometheus`) | `kortravelcommon.web.admin_roles_issues_metrics` | `admin_roles_issue_counters(prefix, registry=None)` → `.report(issues)`·`.dropped(count)` | 서버 |

- `@kor-travel/ui/admin-identity`의 기존 `reportAdminRolesIssue(parsed, onIssue)`와 이름이 겹치지 않도록 보고기 이름은 `createAdminRolesIssueReporter`다. `admin-identity`의 `AdminRolesIssue` 타입은 말단 모듈에서 다시 내보내(타입 그대로) 기존 import가 깨지지 않는다.
- `createRateLimitedLog`(geo `lib/rate-limited-log.ts`)는 **올리지 않는다** — geo 한 곳뿐이라 두 소비자 규칙(AGENTS.md §6-7)에 못 미친다(F6 참고).
- 경보 규칙은 공용화하지 않는다: 앱마다 정본 파일(weather `deploy/prometheus/alerts.yml`, PinVi `infra/prometheus/alerts.yml`, geo `deploy/prometheus/alerts.yml`) + Manager `config/prometheus/rules/<app>.yml` 사본(ADR-70). 규칙 조각은 [웹 계층 채택 가이드](../runbooks/web-layer-adoption.md)에 둔다.

### 닫힌 어휘 단일 정본과 버전 skew 규칙

- 정본은 **말단 모듈 두 개**(TS `admin-roles-issues.ts`, Python `admin_roles.ADMIN_ROLES_ISSUES`)이며 **양쪽 시험이 서로의 원문을 읽어 같음을 고정한다**(TS 시험이 Python 파일을, Python 시험이 TS 파일을 읽는다 — `tests/ops/test_ops_primitives.py`가 UI 스키마를 읽는 것과 같은 방식). 5개 문자열에 생성기·JSON 정본까지 두는 것은 과하다(생성 정본이 필요해지면 `ops-contract.schema.json`·`gen-ops-contract.mjs` 방식으로 올린다).
- 목록을 늘릴 때: ① 두 말단 모듈과 두 시험이 같이 바뀐다 ② **서버(수신) 쪽을 먼저 배포**한다. 수신기는 목록 밖이지만 **형식이 맞는**(`^[a-z][a-z0-9-]{0,31}$`) 문자열을 보고 전체를 400으로 거절하지 않고 **그 항목만 버린다**(라벨 없는 dropped counter에 항목당 1). 아는 항목은 센다. 그래서 새 보고기(UI)가 낡은 서버에 닿아도 알려진 항목은 세어지고 알려진 값이 하나도 없으면 204다(보고기는 응답을 읽지 않는다).
- 형식이 틀린 항목(문자열이 아님·형식 밖)·항목 수 0 또는 16 초과·본문 512B 초과·JSON 아님은 전체 400이다(적대적 입력은 거절한다).
- 이 결정으로 geo·PinVi 현 구현의 "알려진 목록 밖이면 400"과 **서버 응답 코드가 달라진다**(알 수 없는 형식의 값 → 204). 지표 이름·라벨·경보 식은 같다.

### 검사 순서(고정)와 응답

| 순서 | 검사 | 실패 | 세는가 |
|---|---|---|---|
| 1 | Origin이 허용 목록(Next: 같은 origin 규칙, Python: 정규화된 허용 목록)인가 | 403 | 세지도 dropped도 아니다 |
| 2 | 세션 주체(Next: `getSessionKey`, Python: `subject_guard`)가 서버가 아는 관리 가능 주체인가 | 401(Python은 guard가 던지는 오류) | 세지도 dropped도 아니다 |
| 3 | 본문이 512B 이하인가(선언 길이와 실제 바이트 모두) | 400 | 아니다 |
| 4 | JSON 객체이고 `issues`가 형식에 맞는 문자열 1~16개인가(다른 키는 무시) | 400 | 아니다 |
| 5 | 알려진 값과 모르는 값을 가른다. 모르는 값은 dropped(항목당 1) | — | dropped |
| 6 | 중복 제거: 같은 (주체, 종류)가 최근 1시간(`dedupWindowMs`)에 이미 세어졌으면 그 종류는 조용히 건너뛴다 | — | 아니다(의도된 억제) |
| 7 | 창 상한: 창(60s)당 주체 5건·프로세스(worker) 30건·주체 수 256. 넘으면 보고 전체를 dropped(1)로 센다 | 204 | dropped |
| 8 | 남은 알려진 종류를 센다 | 204 | issue |

- 응답은 항상 `cache-control: no-store`, 본문 없음. 수용 204·거절 403·401·400. 이 라우트는 **응답을 읽는 클라이언트가 없다**(보고기는 응답을 읽지 않는다).
- 두 구현의 순서가 같아야 한다: Origin이 인증·DB 조회보다 먼저다(Python은 Origin 검사를 route 처리기 앞에 둔다 — 세션·DB 의존이 허용 안 된 Origin에서 실행되지 않음을 시험한다).

### Next(TS)와 FastAPI(Python)의 차이

| 항목 | Next 처리기 팩토리 | FastAPI 라우터 |
|---|---|---|
| 배치 | 같은 origin BFF만(브라우저 → 같은 origin UI 서버) | 다른 origin API(PinVi) 또는 같은 origin |
| Origin 규칙 | `isAllowedOrigin(request)` **필수** 옵션 — 보통 `@kor-travel/ui/admin-request`의 `isSameOriginRequest(request, { publicOrigins, trustForwardedHeaders })`(Origin 없음 거절은 기본값 `allowMissingOrigin: false`, `Sec-Fetch-Site: cross-site`도 거절). geo가 코드에 박아 둔 `trustForwardedHeaders: true`·`KTG_UI_PUBLIC_ORIGINS`는 앱이 이 옵션에서 정한다 | `allowed_origins()` **필수** — 허용 목록만. 요청 Origin과 허용 항목을 **양쪽 모두** `kortravelcommon.origins.normalize_origin`으로 정규화해 비교한다. `null`·`*`·정규화 안 되는 항목은 버린다. **`Sec-Fetch-Site` 거절 없음**(PinVi web → API는 정상 cross-origin이다). Origin 헤더가 둘 이상이면 거절 |
| 세션 | `getSessionKey(request): string \| null`(필수). 서버가 아는 관리 가능 세션일 때만 불투명 키를 돌려주고 아니면 `null` → 401. 키는 호출자가 **이미 해시**해 넘긴다(`node:crypto` 미사용 — Edge 안전) | `subject_guard`(필수 FastAPI 의존) — 서버가 아는 **관리 가능 주체**의 불투명 문자열을 돌려주고 아니면 401·403을 던진다. 클라이언트에 보이는 역할 형식이 아니라 **서버 권한 정보**를 본다 |
| 본문 | `readBoundedText`(선언 길이와 실제 바이트 모두 상한) | 원문 stream을 512B까지만 읽는다. **Pydantic 본문 모델을 쓰지 않는다**(422가 입력을 되돌려 준다) |
| 오류 봉투 | 본문 없는 상태 코드뿐 | 주입 `render_error(status, code, message)` — 기본은 `web.problems` problem+json, PinVi는 자기 `build_error` 모양을 넣는다 |
| 시계 | 단조 시계(`performance.now`) | 단조 시계(`time.monotonic`) |
| 상한 | 프로세스(Node 인스턴스)마다 따로 | worker마다 따로(`30 × worker 수`), asyncio 한 이벤트 루프 안에서 `await` 없이 갱신하고 `threading.Lock`으로도 보호 |
| 요청 지표 기록 | 옵션 `recordRequest`(예: `uiMetrics.recordRequest`)로 자기 요청을 기록한다 | 앱의 기존 HTTP 계측 미들웨어 |
| 중복 번들 | 상태(카운터·상한 표)를 `globalThis[Symbol.for(...)]`에 prefix별로 고정해 route 번들이 나뉘어도 한 벌이다 | 카운터 도우미가 (registry, prefix)별 get-or-create |
| CORS | **추가하지 않는다** | 앱의 CORS 설정 그대로(beacon·`text/plain` fetch는 단순 요청이라 사전 요청 없음) |

### 브라우저 보고기

- `createAdminRolesIssueReporter({ endpoint })` — `endpoint`는 `/`로 시작하는 경로(`//` 제외) 또는 `http(s)` URL만(그 밖은 생성 때 던진다. 자격 증명·fragment 포함 URL 거절).
- `credentials`는 호출자가 아니라 `new URL(endpoint, location.href).origin !== location.origin`으로 정한다 — 같은 origin이면 `same-origin`, 아니면 `include`. `sendBeacon`은 항상 쿠키를 보낸다.
- 본문 형식: 같은 origin → `application/json`, 다른 origin → `text/plain;charset=UTF-8`(CORS 사전 요청 없음 — 서버는 content-type과 무관하게 JSON으로 읽고 Origin으로 위조를 막는다). beacon이 없거나 거절·예외면 같은 본문을 `fetch({ keepalive: true, credentials })`로 보낸다. 응답은 읽지 않는다. 앱의 API client(401 → 로그인 이동)를 거치지 않는다.
- **문서당 같은 묶음 1회**: 상태는 모듈 변수가 아니라 `globalThis[Symbol.for("@kor-travel/ui/admin-roles-issue-report")]`의 (절대 endpoint → 이미 보낸 묶음) 표다(StrictMode·HMR·번들 중복에도 한 벌). 한 보고기를 여러 번 불러도, 같은 endpoint의 보고기를 여러 개 만들어도 같은 묶음은 한 번만 나간다. 보냈다고 표시한 뒤에는 실패해도 **다시 보내지 않는다**(거절된 401·403·400은 재시도하지 않는다).
- 알려진 값만 보낸다(`isAdminRolesIssue`로 거르고 중복 제거·정렬). 알려진 값이 없으면 아무것도 하지 않는다. 본문은 `{"issues":[...]}` 뿐이다.
- `useAdminRoles`의 API는 바꾸지 않는다. "2xx 응답일 때만 세기"는 **문서 규칙**이다: `useAdminRoles(me.data?.data, { pending: !me.isSuccess, onIssue })`처럼 성공 응답 본문만 넘기면 실패 응답은 `pending`이라 `onIssue`가 불리지 않는다(PinVi `query.isSuccess` 게이트와 geo `sessionRoles !== null` 게이트를 한 규칙으로 문서화).

### Python 모듈 분할

- **핵심**(`web/admin_roles_issues.py`)은 `prometheus_client`를 import하지 않는다. extra `web`(fastapi)만 필요하다(`web/__init__`의 "하위 모듈은 서로 독립" 규칙). 라우터는 콜백 둘을 받는다: `on_report(issues: tuple[str, ...])`(세어야 할 알려진 종류)와 `on_dropped(count: int)`.
- **카운터 도우미**(`web/admin_roles_issues_metrics.py`, extra `prometheus`)가 `{prefix}_admin_roles_issues_total{issue}`(닫힌 5값을 0으로 먼저 만든다)와 `{prefix}_admin_roles_issue_reports_dropped_total`을 만든다. 생성은 (registry, prefix)별 **멱등 get-or-create**이며 prefix는 `^[a-z][a-z0-9_]*$`로 검증한다. multiprocess에서는 master가 fork 전에 한 번 만들어 0 값을 먼저 쓴다(기존 `prometheus_multiprocess` 규약).
- `make_admin_roles_issue_router(*, path, operation_id, subject_guard, allowed_origins, on_report, on_dropped=None, render_error=None, tags=None, limiter=None)` — `path`(PinVi는 `/auth/me/roles-issues`)와 `operation_id`는 필수 인자로 고정해 OpenAPI 계약이 흔들리지 않게 한다.
- 상한기는 `web.rate_limit`의 비동기 고정 창 저장소를 쓰지 않고 **새로 둔다**: 주체 수·중복 표를 **메모리 상한**으로 묶어야 하고(그 저장소는 상한 없는 bucket 표), 중복 제거(1시간) 표가 어차피 필요하며, 호출이 `await` 없는 동기 함수라 이벤트 루프 안에서 원자적이다. `web.problems`(problem+json)와 `origins.normalize_origin`은 재사용한다.
- 로그: 요청에서 온 값(Origin·User-Agent·본문)은 **어떤 로그에도 남기지 않는다**(시험이 hostile 입력으로 caplog를 확인). 콜백 실패는 값 없는 경고 한 줄만 남기고 204를 유지한다.

## 위협 모델

| # | 위협 | 완화 | 잔여 |
|---|---|---|---|
| T1 | 가입이 열린 앱(PinVi)의 일반 사용자가 임의 Origin 헤더로 경보를 울린다 | 필수 `subject_guard`가 서버 권한 정보로 "관리 가능 주체"만 통과시킨다. (주체, 종류) 1시간 중복 제거로 한 계정이 지표를 계속 올리지 못한다 | 관리 가능 계정이 탈취되면 계정당 종류별 1시간 1회는 올릴 수 있다. 지표는 **인증된 직원 세션이 증명한 값**이지 서버가 검증한 사실이 아니다 |
| T2 | 다른 사이트의 페이지가 로그인한 브라우저로 보고를 보낸다(CSRF) | Origin 필수·허용 목록(Next는 `Sec-Fetch-Site`도). `<form enctype="text/plain">` 위조는 Origin이 달라 403이다(시험) | 허용 목록 안의 origin에 XSS가 있으면 막을 수 없다(앱 책임) |
| T3 | 비브라우저 클라이언트가 Origin을 직접 써서 부풀린다 | 주체별 5/60s·프로세스 30/60s·중복 제거. 넘치면 204 + dropped(공격자가 알 수 없다) | worker 수만큼 상한이 곱해진다(`30 × worker`). Next는 재시작하면 0부터다(`increase()`가 감당) |
| T4 | 큰 본문·느린 본문·거짓 `Content-Length` | 선언·실제 바이트 모두 512B 상한, 스트림에서 상한까지만 읽는다 | — |
| T5 | 입력 반사·로그 주입 | 응답에 입력을 되돌리지 않는다(본문 없음·Pydantic 422 없음). 라벨은 닫힌 5값만, 입력은 로그에 안 남는다 | — |
| T6 | 지표 기수 폭증 | 라벨 `issue` 5값 + dropped 1개로 시계열이 닫혀 있다(`maxSeries = 5`) | — |
| T7 | 보고 거절을 아무도 못 본다(401·403이 조용히 쌓임) | **알림 규칙은 앱 몫** — 운영 문서에 해당 라우트의 `status_code` 401/403 시계열 경보와, 소비자 e2e가 실제로 보고를 한 번 보내 지표가 오르는지 확인하는 항목을 둔다. 보고기는 거절을 재시도하지 않는다 | 소비자가 규칙을 안 만들면 거절이 조용하다 |
| T8 | 서버·UI 목록이 어긋나 한쪽이 새 값을 보낸다 | 서버 먼저 배포 + 모르는 형식 맞는 값은 그 항목만 dropped(위 skew 규칙). 양쪽 목록 일치 시험 | dropped가 오르면 목록 어긋남 신호다(경보 규칙 권고에 포함) |

경보 `increase(<prefix>_admin_roles_issues_total[1h]) > 0`은 `for:` 없이도 중복 제거 덕에 한 번 울리면 같은 계정이 연타해도 같은 시리즈 한 번 증가다. 소음이 크면 **앱 규칙에서** `for:`를 둔다(공용 규칙 파일은 없다).

## 구현 범위

1. 말단 어휘 모듈 + `admin-identity`의 타입 재수출 + Python `ADMIN_ROLES_ISSUES`와 양방향 일치 시험.
2. 브라우저 보고기와 Next 처리기 팩토리(위 계약), Next smoke(`packages/ui/smoke/next-app`에서 POST → scrape).
3. Python 핵심·카운터 도우미·상한기.
4. 문서: [consumers §18](../architecture/consumers.md#18-역할-형식-오류-보고기-채택ui-170python-190-후보), [AC-17](../standards/admin-console.md) 포인터, [웹 계층 채택 가이드](../runbooks/web-layer-adoption.md) 보고 절, [관리 부품](../architecture/admin-parts.md), `web/__init__` 모듈 표, `package.json` exports, `PROVENANCE.md`·NOTICE류, CHANGELOG.
5. 시험 행렬: vitest — 닫힌 집합·여분 키 무시·512 대 513 바이트(거짓 `Content-Length` 포함)·중복 접기·상한 → 204 + dropped·빈 세션 401·Origin 오류/없음 403·창 경계·시계 역행·모르는 형식 맞는 값 skew·globalThis 고정·보고기(beacon 예외 → fetch 대체·문서당 1회·한 보고기 반복 호출·credentials 판정·endpoint 제약); pytest — 같은 행렬 + Origin 정규화(`null`·`*`·경로 포함·대소문자·기본 포트)·`text/plain` 폼 위조·guard 미호출(403)·caplog hostile 입력·멱등 레지스트리·multiprocess 0 초기화·prefix 검증.

## 범위 밖

앱 저장소 변경(각 교체 PR — 소비자 저장소를 이 저장소에서 수정하지 않는다), Map·transport·concierge의 AC-17 채택(그 앱 task), 공유 저장소 기반 전역 상한, 경보 규칙 공용 파일, `createRateLimitedLog`, `useAdminRoles` API 변경, package 버전·카탈로그 파일(릴리스는 별도 단계).

### 소비 앱 현황(2026-12-18 조사, 각 저장소 `origin/main`, 코드 읽기만)

| 앱 | AC-17·`onIssue` | 지표 경로 | Origin·세션 | 이 task에서 |
|---|---|---|---|---|
| geo | 채택·연결 | UI 서버 `/api/metrics`(`ktg_ui_`) | BFF 같은 origin, `requestHasSameOrigin(requireOrigin)` | **교체 필수**(Next 팩토리 + 보고기) |
| PinVi | 채택·#919로 연결 | API `/metrics`(`pinvi_web_`), web 경로 없음 | 다른 origin API, `pinvi_cors_allowed_origins` | **교체 필수**(Python + 보고기). #919가 main에 없으면 PinVi는 사본을 거치지 않고 common을 직접 채택한다 |
| weather | 채택·미연결 | UI 경로 없음, API `ktw_` | BFF → API | **사용자 목록에서 뺀다** — BFF가 API 카운터로 넘기는 신뢰 채널(BFF가 주체를 증명하는 방식)을 정하기 전에는 Origin 규칙만으로 신뢰할 수 없다 |
| Manager | 채택·미연결 | backend `/metrics`(`ktdm_`) | 다른 origin backend, `require_frontend_origin` | **사용자 목록에서 뺀다** — 같은 이유(관리 가능 주체 guard가 없다). 결정: Manager의 `require_frontend_origin`은 **이 task에서 공용 Origin 검사와 합치지 않는다**(그 함수의 다른 라우트 용도가 남는다). Manager가 채택할 때는 자기 프론트 origin 설정을 `allowed_origins`로 넘기고 guard를 따로 설계한다 |
| Map·transport·concierge | 미채택 | 없음 | BFF | 대상 아님(AC-17 채택이 먼저) |

## 예상 변경 파일

`packages/ui/src/{admin-roles-issues,admin-roles-issue-report,admin-metrics,admin-identity}.ts(x)`, `packages/ui/test/admin-roles-issue-*.test.ts`, `packages/ui/smoke/next-app/**`·`packages/ui/smoke/playwright.radix.config.ts`, `packages/ui/package.json`(subpath), `packages/py/kor-travel-common/src/kortravelcommon/{admin_roles.py,web/admin_roles_issues.py,web/admin_roles_issues_metrics.py,web/__init__.py}`, `packages/py/kor-travel-common/tests/{test_admin_roles_issues*.py,web/}`, 문서 위 4번, `PROVENANCE.md`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `packages/ui/{NOTICE,THIRD_PARTY_NOTICES.md}`, `CHANGELOG.md`.

## 수용 기준

### common 게이트(이 저장소에서 닫는다)

- 위 시험 행렬이 vitest·pytest에서 통과하고, 어휘 일치 시험이 두 언어 원문을 서로 읽는다.
- 처리기 팩토리와 라우터가 **검사 순서**(위 표)를 지킨다: Origin 오류에서 세션·DB 의존이 실행되지 않고, 세션이 없으면 세지도 dropped도 하지 않는다.
- Next smoke(격리 설치 tarball)에서 보고 POST 뒤 scrape에 `<prefix>_admin_roles_issues_total{issue="…"}` 증가가 보인다(CI `docs` workflow의 UI 검증 단계).
- 패키지 빌드·`check`·`lint`·`doctor`·Python `ruff`·전체 `pytest`·문서 검사·SPDX·비밀 검사·2인 적대적 리뷰를 통과한다.
- package 버전·카탈로그는 올리지 않는다(릴리스는 별도 단계).

### 릴리스 뒤 소비자 게이트(이 PR로는 닫히지 않는다)

순서: ① common PR 병합 → ② common 릴리스(UI 1.7.0·Python 1.9.0 후보, 추가만 있는 minor) → ③ geo·PinVi 교체 PR(지표 이름·라벨·경보 식을 바꾸지 않고 CI 통과) → ④ 이 task를 DONE으로 옮긴다. ③ 전에는 DONE이 아니다. PinVi #919가 main에 없으면 PinVi는 ②의 공용 조각을 직접 채택한다(②를 PinVi 사본이 기다리지 않는다).

## 검증 명령

`npm run build`·`npm run check`·`npm run lint`·`npm test`(루트), `npm run doctor`, WSL의 `packages/py/kor-travel-common`에서 `uv run --no-sync ruff check src tests`·`uv run --no-sync pytest -q`, `python -B -X utf8 tools/check_spdx.py`·`tools/validate_document_links.py`·`tools/validate_plan.py`·`tools/scan_secrets.py --all`.

## Evidence

구현 PR #268(2026-12-18, WSL Node 26.13.1·npm 12.0.1·uv Python 3.13 비공개 환경):

- UI: `npm run check:toolchain`·`check:policy`·`lint`·`check`·`build`·`check:examples`·`npm test`(tokens·ui·toast·toolchain)·`npm run doctor` 통과. 새 시험 `admin-roles-issues`(어휘 4)·`admin-roles-issue-report`(12)·`admin-roles-issue-metrics`(21) 통과.
- Python: `ruff check src tests` 통과, `tests/web`·`tests/ops`·새 시험(라우터 시험·카운터·어휘·multiprocess 부분 프로세스) 713 통과(151 skip은 기존 PostgreSQL 필요 시험).
- Next smoke(격리 설치 tarball, 로컬): 서버 처리기 번들 → POST 403(다른 Origin·Origin 없음)·401(세션 없음)·204·400 → scrape 증가, 브라우저 beacon 보고 1회. webpack 빌드(`build:webpack`)는 로컬 NOT_RUN이고 CI `docs` job(webpack·Turbopack 빌드와 smoke 포함)이 통과했다. PR #268 CI 10개 job 전부 통과(병합 main 반영 후 head `fc07764`).
- 문서·도구: `check_spdx`(오류 0)·`validate_document_links`·`validate_plan`·`scan_secrets --all`·`check_prod_redaction --all`.
- 소비자 교체 PR 빌드와 e2e는 `NOT_RUN(common 릴리스 전 — 소비자 저장소)`. 구현 리뷰 2인은 별도 단계.

## 잔여 위험·메모

- **지표의 의미**: 인증된 직원 세션이 증명한 보고 수이며 서버가 검증한 사실이 아니다. 경보는 "조사해 볼 신호"다.
- **상한은 프로세스·worker마다**다. 다중 worker는 `30 × worker 수`, Next는 재시작 때 0이다. 전역 상한은 범위 밖이다.
- **거절은 조용하다**: 보고가 401·403·400이면 보고기는 모른다. 소비자는 라우트 `status_code` 401/403 경보와, 로그인 뒤 보고를 실제로 한 번 보내 지표가 오르는지 보는 e2e를 둔다.
- dropped counter는 상한 초과·모르는 항목·중복 표 가득 참을 함께 센다. 오르면 상한을 보거나 어휘 어긋남을 의심한다.
- 중복 제거는 지표 뜻을 "문서 수"에서 "(주체, 종류)의 시간당 첫 관측 수"로 바꾼다. 이름·라벨·경보 식은 같다.
- 같은 prefix로 처리기를 여러 번 만들면 카운터·상한 표는 공유하고 **옵션(Origin·세션 규칙)은 호출마다 새로 적용**한다(보안 옵션이 낡은 번들에 고정되지 않게).
- consumers §13의 백업 `stateLabels` 문구 변경은 이 task와 무관해 **분리했다**(별도 문서 PR로 처리).

## 설계 리뷰 기록(2026-12-18)

전문 영역이 다른 적대적 리뷰어 2인이 같은 manifest(원 스케치·geo #707/#708·PinVi #919 코드·common 기존 모듈)로 독립 검토했다(상대 결과 비공개). 두 쪽 모두 판정은 **설계 변경 필요**: 전선 계약은 건전하고 두 복제본과 일치하지만 스케치의 조합이 안전하지 않거나 미정이었다. 아래 finding은 두 리뷰의 합집합이며 각각 이 문서·구현에 반영했다(id는 구현 PR의 추적용).

| id | 요지 | 처리 |
|---|---|---|
| G1 | PinVi의 일반 가입자가 세션 + Origin 위조(curl)로 경보를 울릴 수 있다 | 채택 — `subject_guard` 필수·서버 권한 정보 기준, (주체, 종류) 1시간 중복 제거, 잔여 위험(지표는 직원 세션이 증명)과 dropped 설명 기록, `for:`는 앱 규칙 |
| G2 | Next 팩토리가 보안을 호출자에게 맡긴다(세션 없는 `""` 버킷·Origin 검사 외부) | 채택 — `isAllowedOrigin`·`getSessionKey` 필수, 키가 `null`이면 401로 세지도 dropped도 않음, 팩토리가 자기 요청을 기록(`recordRequest`), geo의 하드코딩 옵션은 앱 옵션으로. common 옵션 이름은 `allowMissingOrigin`(geo의 `requireOrigin`은 래퍼). TS 팩토리는 같은 origin BFF 전용 |
| G2b | Python Origin 규칙이 Next와 다르다(허용 목록만, `Sec-Fetch-Site` 없음) | 채택 — 양쪽 정규화, `null`·`*` 거절, 라우터 앞에서 Origin 검사(세션·DB 전), 두 비교 시험 |
| G3 | 닫힌 어휘가 두 곳에서 갈라질 수 있다 | 채택 — 말단 모듈 + 양방향 원문 일치 시험, 알 수 없는 형식 맞는 값은 항목만 버리는 skew 규칙, 목록 확장 절차 문서화. 생성 JSON 정본은 5개 문자열에는 과해 보류(필요해지면 ops-contract 방식) |
| G3b | `node:crypto`가 Edge에서 깨질 수 있다 | 채택 — 호출자가 이미 해시한 키를 넘긴다 |
| G4 | 보고기 이름 충돌·credentials·문서당 1회가 StrictMode/HMR에서 깨짐·endpoint 제약 | 채택 — `createAdminRolesIssueReporter`, URL로 credentials 판정, `globalThis` 상태, endpoint 제약, 거절 재시도 금지 + 운영 메모, `useAdminRoles` API 불변(2xx 게이트는 문서) |
| G5 | Python 모듈이 `[web]` 규약을 깨고(prometheus를 끌어옴) 카운터 생성이 비멱등 | 채택 — 핵심/카운터 분할, 멱등 get-or-create, prefix 검증, 0 초기화, `render_error` 주입, path·operation_id 고정, 원문 stream·Pydantic 없음, 로그 비반사 시험, 새 상한기의 근거 기록 |
| G6 | 범위: `createRateLimitedLog` 단일 소비자·weather/Manager의 신뢰 채널 미정·worker별 상한·시계 | 채택 — 제외, 사용자 목록에서 뺌, Manager Origin 의존은 합치지 않기로 결정, 상한 곱 기록, 단조 시계 |
| G7 | task가 READY인 채로 순환 gate(소비자 교체가 common 릴리스를 전제)이고 §13 항목이 섞여 있다 | 채택 — 상태 IN_PROGRESS, 수용 기준을 common 게이트와 릴리스 뒤 소비자 게이트로 분리, PinVi #919 미병합 시 직접 채택, §13 항목 분리 |
| G8 | 번들이 나뉘면 카운터가 둘로 갈린다 + smoke 필요 | 채택 — `globalThis` 고정, `packages/ui/smoke/next-app` POST → scrape |

미해결 P0/P1 finding 없음(위는 모두 설계에 반영). 구현 PR은 별도로 구현 리뷰 2인을 받는다.

## Rollback

공용 조각 추가는 additive다(새 subpath·새 모듈·새 상수). PR revert로 되돌린다. 소비자 교체 PR을 되돌리면 각 앱의 이전 복제본으로 돌아간다.

## 2026-12-30 검증 범위

Geo와 Pinvi에 각각 4가지 출처 요청을 주입했다. 잘못된 출처는 세션 조회 없이 403, 정상 출처에 세션이 없으면 401이었다. 실제 지표 운영 확인을 분리한다.

## 2026-12-30 통합 검증

Geo와 Pinvi에서 격리한 실제 서버의 지표를 브라우저 요청과 대조했다. 정상 입력과 동일한 오류 두 번을 차례로 보내고 0 → 1 → 1을 확인했다. Pinvi의 관리자 프록시 설정이 잘못됐을 때 503, 설정이 정상이지만 관리 경로를 거치지 않았을 때 404, 인증된 관리 경로에서 잘못된 출처일 때 403을 유지했다. 로그인 경계 통합 시험 21건과 관련 시험 77건을 통과했다.

## 종료 (2026-12-30)

[geo #745](https://github.com/digitie/kor-travel-geo/pull/745)의 `ad55b107664ebfddfb8ab6110ecd213403d6ed2b`와 [pinvi #1003](https://github.com/digitie/pinvi/pull/1003)의 `f4253b9c481df222e29784aa4d6c778c7eb47c6d`에 반영했다. 공용 패키지와 소비자 CI를 확인했다. 실제 처리기를 격리 실행한 브라우저 시험에서 정상 출처와 권한을 갖춘 요청의 첫 오류를 세고 중복을 제외했다. 운영 서버에 오류를 유발하는 검사는 하지 않았다.
