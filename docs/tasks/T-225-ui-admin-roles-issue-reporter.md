# T-225 관리 셸 역할 형식 오류 보고기 공용화([향후])

- 상태: READY
- 우선순위: P2
- Gate: 패키지 빌드·단위 시험·2인 적대적 리뷰, 소비자(geo·PinVi) 교체 PR 빌드
- 선행: 없음
- 외부 선행: 소비 앱 교체 PR(geo·PinVi 필수, weather·Manager 권장 — 각 소비자 저장소)

> 이 문서는 **할 일 기록**이다. 2026-12-18 현재 common에는 구현하지 않았다. 착수는 소유자 지시 뒤.

## 목표

공용 `useAdminRoles`(`@kor-travel/ui/admin-roles-notice`, [AC-17](../standards/admin-console.md))의 `onIssue`를 운영 지표로 보내는
"역할 형식 오류 보고기"가 두 앱에 같은 설계로 복제됐다. common으로 올리고 두 복제본을 지운다.

- kor-travel-geo [#707](https://github.com/digitie/kor-travel-geo/pull/707)(`f70a91bd`): `kor-travel-geo-ui/lib/admin-roles-issue-report.ts`(브라우저),
  `app/api/metrics/admin-roles-issues/route.ts` + `lib/admin-roles-issue-metrics.ts`(Next route·카운터·상한),
  `lib/rate-limited-log.ts`(경고 줄 상한 — 같은 PR의 감사 로그용), 지표 `ktg_ui_admin_roles_issues_total{issue}`.
- PinVi [#919](https://github.com/digitie/pinvi/pull/919): `apps/web/lib/admin-roles-issue-report.ts`(브라우저, 다른 origin API로),
  `apps/api/app/api/v1/admin_roles_issues.py` + `apps/api/app/core/admin_roles_issue_metrics.py`(FastAPI·prometheus_client·상한),
  지표 `pinvi_web_admin_roles_issues_total{issue}`.

두 복제본이 공유하는 계약(바꾸지 않는다): 라벨은 `issue` 하나, 값은 `AdminRolesIssue` 닫힌 5값(`missing`·`not-array`·`invalid-entry`·
`unknown-role`·`too-many`)을 0부터 노출 + 라벨 없는 dropped counter · 응답 본문·역할 값·사용자·토큰·URL은 보내지도 남기지도 않음 ·
로그인 세션 필수 · Origin 필수(없거나 다르면 403) · 본문 512B · 세션(사용자)당 5/60s · 프로세스 30/60s(넘치면 204 + dropped) ·
브라우저는 문서(페이지 적재)당 같은 묶음 1회 · beacon 우선, fetch 대체 · 요청 실패(identity 응답이 2xx가 아님)·서버가 역할 설정을
거절한 경우는 세지 않음 · `onIssue`는 셸(layout) 한 곳에서만 · 경보 `increase(<prefix>_admin_roles_issues_total[1h]) > 0`(`for:` 없음, warning).

## 앱별 적용 조사(2026-12-18, 각 저장소 `origin/main`, 코드 읽기만)

| 앱 | ① AC-17 채택 · `onIssue` | ② 지표 노출 경로(접두어) | ③ 세션·Origin 검사 | ④ 경보 규칙 위치 | ⑤ 작업량 · 막는 점 | ⑥ 권고 |
|---|---|---|---|---|---|---|
| geo | 채택 · 연결(`lib/admin-runtime.tsx` → `lib/admin-roles-issue-report.ts`) | UI 서버 `/api/metrics`(`ktg_ui_`, `@kor-travel/ui/admin-metrics`) — 중앙 job `kor-travel-geo-ui` | BFF(같은 origin), `lib/auth.ts` `requestHasSameOrigin(…, {requireOrigin:true})` | 정본 `deploy/prometheus/alerts.yml`(`GeoUiAdminRolesIssue`, 브랜치 `feat/ui-admin-roles-alert`), Manager 사본 아직 없음 | S(공용으로 교체만) | 적용(기준 구현) |
| PinVi | 채택(`apps/web/lib/admin-identity.ts`) · #919로 layout 한 곳 연결 | web에 경로 없음 → API `/metrics`(job `pinvi-api`, `pinvi_web_` 지표) | 브라우저가 다른 origin API를 직접 호출(cookie `samesite=lax` + CORS), `pinvi_cors_allowed_origins` 대조 | 정본 `infra/prometheus/alerts.yml`(`PinviWebAdminRolesIssue`, #919), Manager 사본 필요 | S(공용으로 교체만) | 적용 |
| weather | 채택(`packages/kor-travel-weather-admin/frontend/lib/admin-identity.ts`, `components/admin-shell.tsx`) · 미연결 | UI 경로 없음, API `ktw_`(`src/kortravelweather/metrics.py`) — job `kor-travel-weather-api` | BFF(`app/api/weather/[...path]`·`app/api/ops/[...path]`), `lib/origin.ts` `isAllowedOrigin` | 정본 `deploy/prometheus/alerts.yml`, Manager 사본 `config/prometheus/rules/kor-travel-weather.yml` | S~M · UI 지표 경로를 새로 낼지, BFF route가 API 카운터로 넘길지 결정 | 적용(경보 체계가 이미 있다) |
| Manager | 채택(`frontend/src/components/DashboardClient.tsx`·`layout/AppShell.tsx`) · 미연결 | backend `/metrics`(`ktdm_`, `services/metrics_collector.py`), frontend 경로 없음 | 브라우저가 다른 origin backend 직접 호출(`NEXT_PUBLIC_BACKEND_URL`, `credentials:'include'`), backend `require_frontend_origin`(`api/auth.py`) | `config/prometheus/rules/*.yml`(규칙 보관자) | S~M · FastAPI 쪽 + 기존 Origin dependency 재사용 | 적용 |
| Map | 미채택(`admin-shell.tsx`가 `adminIdentityRoles`만, 역할은 BFF env `lib/admin-roles.ts`) | API `/metrics`(`kor_travel_map_`, metrics token 필요), admin UI 경로 없음, 중앙 job 없음 | BFF(`app/api/proxy/[...path]`), `src/lib/auth.ts` `requestHasSameOrigin` | 없음 | L · AC-17 채택이 먼저, 수집 대상 등록 필요 | 보류(AC-17 채택 뒤) |
| transport | 미채택(자체 `lib/admin-roles.ts`·`components/admin-identity-query.ts`, `Array.isArray`만) | backend `transport_http_*`, UI 경로 없음, 중앙 job 없음 | BFF(`app/api/admin/*`·`app/api/ops/*`), `lib/origin.ts` `isAllowedOrigin` | 없음 | L · AC-17 채택이 먼저 | 보류 |
| concierge | 미채택(자체 `frontend/src/lib/admin-identity.ts`가 모르는 역할을 조용히 버림 — 형식 오류가 드러나지 않음) | backend `/metrics`(`ktc_`, `backend/ktc/telemetry.py`), 중앙 job 없음 | BFF(`app/api/v1/[...path]`, `src/proxy.ts`), `src/lib/auth.ts` `requestHasSameOrigin` | 없음 | L · AC-17 채택이 먼저 | 보류 |

조사 출처: 각 저장소 `git show origin/main:<path>` / `git grep`. 실행하지 않았다(NOT_RUN(코드 읽기 조사)).

## 설계 함의 — 공용 API를 세 조각으로 자른다

앱 구조가 둘로 갈린다: (가) UI 서버가 같은 origin BFF이고 자기 Prometheus 경로를 가진 앱(geo), (나) 브라우저가 다른 origin
API를 cookie로 직접 부르고 지표는 Python API에 있는 앱(PinVi·Manager). weather는 BFF지만 지표가 API에만 있어 (나)의 Python
조각을 BFF 프록시 뒤에 두는 편이 싸다. 그래서 한 덩어리가 아니라 세 조각이다.

1. **브라우저 보고기** `@kor-travel/ui/admin-roles-issue-report`(client):
   `createAdminRolesIssueReporter({ endpoint, credentials }): (event: AdminRolesIssueEvent) => void`.
   - 문서당 같은 묶음 1회(모듈 상태가 아니라 생성된 reporter 안 상태 — 시험이 reset 함수를 따로 export하지 않게).
   - `endpoint`는 절대 URL도 받는다(PinVi·Manager). 같은 origin이면 beacon `application/json`, 다른 origin이면 beacon 본문을
     `text/plain`(CORS 사전 요청 없이 cookie와 나간다 — 서버는 content-type과 무관하게 JSON을 읽고 Origin으로 위조를 막는다).
     beacon이 없거나 거절·예외면 `fetch({ keepalive: true, credentials })`. 앱의 API client(401 → 로그인 이동)를 거치지 않는다.
   - identity 응답이 2xx가 아닐 때 세지 않는 규칙은 hook 쪽 보조로 둔다: `useAdminRoles`에 "실패 응답이면 `onIssue`를 부르지 않는다"
     옵션(예: `onIssue`를 `status === 'success'`일 때만 연결하는 helper)을 같이 낸다 — PinVi `useAdminIdentity`의 `query.isSuccess`
     게이트와 geo의 `sessionRoles !== null` 게이트를 한 규칙으로.
   - 사용: geo, PinVi, weather, Manager(이후 Map·transport·concierge).
2. **Next route handler 팩토리** `@kor-travel/ui/admin-metrics`(server 전용)에 추가:
   `createAdminRolesIssueMetrics({ prefix, windowMs?, maxReportsPerWindow?, maxReportsPerSessionPerWindow?, maxSessionsPerWindow?, now? })`
   → `{ handleReport(request, sessionKey), metrics }`, 그리고 `renderPrometheusText`로 기존 `/api/metrics`에 붙인다. Origin 필수 검사는
   `@kor-travel/ui/admin-request` `isSameOriginRequest({ requireOrigin: true })`를 쓰도록 route 예시를 문서화한다(세션 gate는 앱의
   `proxy.ts`/T-224 `admin-session`). 사용: geo(현 구현 교체), UI `/api/metrics`를 새로 낼 앱.
   경고 줄 상한 `createRateLimitedLog`(geo `lib/rate-limited-log.ts`)는 이 기능과 별개지만 같은 PR에서 서버 전용 helper로 함께 올릴
   후보다(감사·경고 로그를 쓰는 다른 BFF도 쓴다 — 소비자 2곳 이상인지 착수 때 다시 센다).
3. **Python/FastAPI** `kortravelcommon.web.admin_roles_issues`(가칭, `[web]` extra):
   `make_admin_roles_issue_router(*, path, current_subject: Depends, allowed_origins: Callable[[], Iterable[str]], prefix: str, registry=None) -> APIRouter`
   + `AdminRolesIssueLimiter`(worker 메모리 고정 창 — 다중 worker면 worker마다 상한, 공유 저장소 쓰지 않음) + 카운터 두 개
   (`{prefix}_admin_roles_issues_total{issue}` 다섯 child 0부터, `{prefix}_admin_roles_issue_reports_dropped_total`, multiprocess 호환).
   Origin 필수 검사는 `kortravelcommon.origins.normalize_origin` 기반 dependency를 새로 낸다(Manager `require_frontend_origin`과 합칠 수
   있는지 착수 때 본다). 본문은 스트림에서 512B까지만 읽는다. 사용: PinVi(교체), Manager, weather(BFF 프록시 뒤).
4. 닫힌 issue 목록은 TS `AdminRolesIssue`와 Python 상수가 둘로 갈라지지 않게 한 곳(예: `contracts/admin-roles-issues.json` 또는 Python
   상수를 생성)에서 낸다 — 지금은 두 앱 시험이 각자 고정한다.
5. 경보 규칙은 공용화하지 않는다: 앱마다 정본 파일(weather 형식 `deploy/prometheus/alerts.yml`, PinVi는 `infra/prometheus/alerts.yml`) +
   Manager `config/prometheus/rules/<app>.yml` 사본(ADR-70). 다만 규칙 조각·promtool 시험 템플릿을 runbook에 둔다.

## 구현 범위

위 1~3 조각, 단위 시험(라벨 집합 밖 거절·본문 필드 무시·512B·Origin 없음/다름 403·상한 204+dropped·문서당 1회·beacon 예외 → fetch),
[consumers](../architecture/consumers.md)에 채택 절(앱별 교체 할 일), CHANGELOG.

**교체 필수**: geo와 PinVi의 현재 복제본 두 벌을 공용 조각으로 바꾸고 지운다(지표 이름·라벨·경보 식은 그대로 — 대시보드·경보가 끊기지
않게 `prefix`만 앱 값으로).

## 함께 처리할 문서 할 일 — consumers §13 백업 상태 표기 권고

[consumers §13](../architecture/consumers.md#13-백업-이력-표로-앱-목록-대체ui-161-후보) PinVi 행(과 같은 취지의 Geo 행 "영어 그대로 보이려면")의
`stateLabels` 권고를 **"데이터·필터 value·testid는 영어 엔진 값, 화면은 `stateLabels`로 UI 언어(한국어) 표시 — 앱이 정한 표 하나를 필터
option과 `BackupHistoryTable`이 함께 쓴다"**로 바꾼다. 근거: PinVi 소유자 결정 2026-12-18(PinVi #919 `PINVI_BACKUP_STATE_LABELS`).
지금은 할 일로만 기록하고 문구는 바꾸지 않았다.

## 범위 밖

앱 저장소 변경(각 교체 PR), Map·transport·concierge의 AC-17 채택(그 앱 task), 공유 저장소 기반 전역 상한, 경보 규칙 공용 파일.

## 예상 변경 파일

`packages/ui/src/admin-roles-issue-report.ts`, `packages/ui/src/admin-metrics.ts`, `packages/ui/test/admin-roles-issue-*.test.ts`,
`packages/ui/package.json`(subpath), `python/src/kortravelcommon/web/admin_roles_issues.py`, `python/tests/test_admin_roles_issues.py`,
`docs/architecture/consumers.md`, `PROVENANCE.md`(geo 유래 표기), `CHANGELOG.md`.

## 수용 기준

- 세 조각이 위 계약을 그대로 지킨다(시험으로 고정). geo·PinVi 교체 PR이 지표 이름·라벨·경보 식을 바꾸지 않고 CI를 통과한다.
- consumers §13 문구가 위 결정대로 바뀐다.

## 검증 명령

`npm test --workspace @kor-travel/ui`, `uv run pytest python/tests/test_admin_roles_issues.py`, `python3 -B -X utf8 tools/validate_plan.py`.

## Evidence

NOT_RUN(할 일 기록만 — 구현 전).

## Rollback

공용 조각 추가는 additive다. 소비자 교체 PR을 되돌리면 각 앱의 이전 복제본으로 돌아간다.
