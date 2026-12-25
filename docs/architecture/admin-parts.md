# 관리 화면 부품·오류 안내·UI 지표

관리자 웹에서 반복되던 오류 안내, 작은 부품, Next UI 지표와 표시 포맷을 `@kor-travel/ui` 하위 경로로 제공한다(2026-12-17). 앱 도메인 사전(오류 코드·상태 라벨·화면 경로)은 앱이 주입한다. 원천과 라이선스는 [PROVENANCE](../../PROVENANCE.md) PV-210~219가 정본이다.

## 승격 근거

AGENTS.md §6-7(소비자 한 곳만으로 승격 금지)에 대해, 이번 승격의 권한은 저장소 소유자의 2026-12-17 지시("공용화 안된 것 모두 공용화하고 제안한 것도 모두 반영")다. 하위 경로별 근거는 다음과 같다. 두 번째 소비자가 없는 것은 **소유자 지시에 따른 승격**으로 표시한다.

| 하위 경로 | 원천 | 같은 모양의 다른 소비자(origin/main 경로) |
|---|---|---|
| `admin-format`, `admin-lists` | Map `src/lib/{format,occurrence-key,string-list}.ts` | Weather·Transport `frontend/lib/` 같은 이름 파일(바이트 동일 사본) |
| `typed-confirm-field` | Geo `components/admin/shared/TypedConfirmField.tsx` | PinVi `apps/web/app/(admin)/admin/{reset,retention,seed}/page.tsx`, Map `src/app/admin/manual-provider-dedup/manual-provider-dedup-client.tsx`, common `ops-confirm`(tier 3 확인 문구 — 같은 판정 `typedConfirmMatches`를 공유) |
| `refresh-button` | Geo `components/admin/shared/RefreshButton.tsx` | Map `src/app/admin/backups/backups-client.tsx`, Concierge `frontend/src/components/JobsDashboard.tsx`, Transport `components/operations-home.tsx`, Weather `app/page.tsx`의 `RefreshCw` 새로고침 버튼 |
| `human-error`, `inline-error` | Manager `frontend/src/lib/errors.ts`·`components/InlineError.tsx` | 소유자 지시에 따른 승격(같은 계층을 가진 다른 앱 없음) |
| `wizard-steps`, `issue-list` | Geo `components/admin/shared/` | 소유자 지시에 따른 승격 |
| `admin-metrics`, `web-vitals-beacon` | Geo `lib/metrics.ts`·`components/metrics/WebVitalsReporter.tsx` | 소유자 지시에 따른 승격(다른 앱은 Web Vitals를 수집하지 않는다) |
| `admin-roles-issue-report`, `admin-roles-issues`, `admin-metrics`의 `createAdminRolesIssueMetrics` | Geo `lib/admin-roles-issue-report.ts`·`lib/admin-roles-issue-metrics.ts`, PinVi `apps/web/lib/admin-roles-issue-report.ts` | Geo·PinVi가 같은 설계로 복제(#707·#919). 설계·위협 모델은 [T-225](../tasks/T-225-ui-admin-roles-issue-reporter.md) |

## 하위 경로

| 하위 경로 | 내보내는 것 | 실행 위치 | 마크업 훅 |
|---|---|---|---|
| `human-error` | `createErrorHumanizer`, `errorFactsFromBody`, `DEFAULT_STATUS_MESSAGES`, `DEFAULT_FALLBACK_HINT`, `DEFAULT_NETWORK_HINT`, `HumanError` | 어디서나 | — |
| `request-id` | `readRequestId`, `withRequestId`, `splitRequestId`, `publicRequestId` | 어디서나 | — |
| `request-id-note` | `RequestIdNote`, `ErrorText` | 클라이언트 | `request-id-note`, `error-text` |
| `pending` | `pendingProps`, `pendingFormProps`, `useSingleRun` | 클라이언트 | `aria-busy`, `aria-disabled` |
| `inline-error` | `InlineError` | 어디서나 | `inline-error`, `inline-error-request-id`, `inline-error-raw`, `role="alert"` |
| `refresh-button` | `RefreshButton` | 클라이언트 | 루트 `refresh-button`(공용 Button의 `button` 슬롯을 대신함), `refresh-button-label`, `data-busy`, `data-size` |
| `wizard-steps` | `WizardSteps` | 어디서나 | `wizard-steps`(`role="list"`), `wizard-step`(`data-state`: `complete`·`current`·`upcoming`), `wizard-step-index`, `aria-current="step"` |
| `issue-list` | `IssueList` | 어디서나 | `issue-list`(`data-tone`: `error`·`warn`), `issue-list-items`; 차단 `role="alert"`, 경고 `role="status"` |
| `typed-confirm-field` | `TypedConfirmField`, `typedConfirmMatches` | 클라이언트 | `typed-confirm-field`(`data-matched`), `-heading`, `-phrase`, `-status` |
| `admin-format` | `NULL_GLYPH`, `DEFAULT_TIME_ZONE`, `formatDateTime`, `formatCount`, `shortId` | 어디서나 | — |
| `admin-lists` | `withOccurrenceKeys`, `uniqueSorted` | 어디서나 | — |
| `admin-metrics` | `createAdminUiMetrics`, `CounterMetric`, `HistogramMetric`, `parseWebVitalBeacon`, `normalizeMetricRoute`, `WEB_VITAL_MAX_VALUE`, `createAdminRolesIssueMetrics`, `parseAdminRolesIssueReport` | 서버 | — |
| `web-vitals-beacon` | `createWebVitalsBeacon` | 클라이언트 | — |
| `admin-roles-issue-report` | `createAdminRolesIssueReporter` | 클라이언트 | — |
| `admin-roles-issues` | `ADMIN_ROLES_ISSUES`, `AdminRolesIssue`, `isAdminRolesIssue`(말단 — React·아이콘 없음) | 어디서나 | — |

새 런타임 의존은 없다. `admin-metrics`는 표준 `Request`/`Response`만 쓰고 `next`를 import하지 않는다.

## 사용

### 오류 안내

`createErrorHumanizer({ read, codes })`는 앱 모듈에서 한 번 만든다. `read`는 앱의 예외(`ApiError` 등)를 `{status, code, serverMessage, raw, requestId}`로 바꾸고, 서버 응답이 아니면 null을 반환한다. 응답 본문 문자열만 있으면 `errorFactsFromBody(status, raw, requestId)`가 FastAPI `detail`, RFC 7807, `{code, message}` 모양을 읽는다. 문구 우선순위는 코드 사전 → 서버 메시지 → 상태 코드 문구다. 서버 메시지를 쓸 때 안내는 상태 코드 문구에서 빌리되 401·403은 서버 문장과 어긋날 수 있어 `fallbackHint`를 쓴다. 만들어진 함수는 `read`가 형식을 어겨도 던지지 않는다.

`InlineError`는 모달·폼 안에서 방금 누른 동작 옆에 실패를 보인다. 요청 번호는 복사 단추와 함께 바로 보이고 원문은 `<details>`에 접는다. 페이지 전체 런타임 오류는 `app-error-panel`·`error-recovery`, 사라지는 알림은 `@kor-travel/toast`를 계속 쓴다.

### 관리 부품

- `RefreshButton`은 공용 Button의 `loading` 계약을 쓴다. 진행 중에는 `aria-busy`·`aria-disabled`로 알리고 포커스를 유지한 채 누름을 막는다. 아이콘을 `data-slot="button-spinner"`로 감싸 tokens `base.css`의 움직임 줄이기 예외를 받으므로 그 설정에서도 계속 돈다(UX-G9.3). 정지 표시로 라벨(아이콘만이면 아이콘)을 흐린다(UX-G9.2). 기본 크기는 Geo와 같은 `sm`(아이콘만이면 `icon-sm`)이고, 호출부 `aria-label`을 지킨다.
- `IssueList`는 항목이 없으면 그리지 않는다. 같은 문구가 반복돼도 모두 그린다.
- `TypedConfirmField`의 판정은 화면 보조다. 서버가 같은 문구를 다시 검사해야 한다(UX-G6.6). 공백·대소문자를 보정하지 않는다. `inputProps`(`data-testid`·`name`)와 `ref`를 입력 요소에 넘긴다.
- `WizardSteps`는 완료 단계 끝에 숨김 문구 "(완료)"를 붙이고 번호 원은 `aria-hidden`이다. 따라서 `li`의 텍스트는 원본과 다르다(아래 채택 메모).

### UI 지표

```ts
// lib/metrics.ts (서버)
import { createAdminUiMetrics } from "@kor-travel/ui/admin-metrics";
const ROUTES = new Set(["/admin", "/admin/ops"]);
export const uiMetrics = createAdminUiMetrics({
  prefix: "ktg_ui",
  webVitalRoute: (path) => (ROUTES.has(path) ? path : null),
});

// app/api/metrics/route.ts
export const GET = () => uiMetrics.metricsResponse();
// app/api/metrics/web-vitals/route.ts
export const POST = (request: Request) => uiMetrics.handleWebVitalBeacon(request);

// components/web-vitals-reporter.tsx ("use client")
import { useReportWebVitals } from "next/web-vitals";
import { createWebVitalsBeacon } from "@kor-travel/ui/web-vitals-beacon";
const report = createWebVitalsBeacon(); // 모듈 최상위에서 한 번
export function WebVitalsReporter() { useReportWebVitals(report); return null; }
```

- `/api/metrics`와 `/api/metrics/web-vitals`는 앱의 세션 middleware 뒤에 둔다. 이 모듈은 인증하지 않는다. 비로그인 화면(`/login`)은 beacon이 보내지 않는다.
- `webVitalRoute`가 null을 주거나 던지는 경로는 `/other`로 묶는다. 값은 `WEB_VITAL_MAX_VALUE`(CLS 100, 나머지 600,000ms)를 넘으면 버린다. beacon 본문은 4KiB까지만 읽는다(선언 길이가 크면 읽지 않는다).
- 경로 정규화는 UUID·ULID·숫자·33자 이상 토큰 조각을 `:id`로 접는다. 앱 고유 ID 꼴은 `backendRoute` 옵션으로 접는다.
- 지표마다 시계열 상한(기본 2000)을 넘으면 새 시계열을 버리고 `<prefix>_metrics_series_dropped_total{metric}`으로 내보낸다.

### 표시 포맷

`formatDateTime`은 ISO 문자열과 **epoch 초**를 받는다. 밀리초로 보이는 큰 숫자(1e11 이상)·알 수 없는 시간대는 `—`다. 기본 시간대는 `Asia/Seoul`이다(원본은 실행 환경 시간대였다. 서버 렌더와 브라우저 렌더가 같은 문자열을 내도록 고정했다). `formatCount`는 `@kor-travel/ui/ops`의 `formatCount`와 같이 무한대도 `—`이고, 읽는 중(`loading`) 옵션만 더 있다. `YYYY-MM-DD HH:mm:ss` 고정 표기와 epoch 밀리초는 `@kor-travel/ui/ops`의 `formatKst`·`formatRelativeKo`를 쓴다. `uniqueSorted`는 ko-KR 로캘로 정렬한다.

## 소비자 채택 메모

소비자 저장소는 이 PR에서 바꾸지 않는다. 다음 UI 릴리스를 채택하는 앱 PR에서 아래 로컬 파일을 지우거나 재수출로 바꾼다.

| 소비자 | 교체 대상(원천 기준 경로) | 채택 시 확인할 것 |
|---|---|---|
| Docker Manager | `frontend/src/lib/errors.ts`(→ `createErrorHumanizer` + 앱 `CODE_MESSAGES`), `frontend/src/components/InlineError.tsx` | 앱 오류 코드 사전과 `ApiError` 읽기는 앱에 남긴다. 공용 상태 문구는 특정 앱을 가정하지 않으므로 Manager 문구(403·500·503 제목, "관리도구가 서버에 연결하지 못했을 수 있습니다…" 연결 실패 안내)를 유지하려면 `statuses`·`networkHint`·`fallbackHint`로 넘긴다. `AdminSettingsPanel.test.tsx`가 연결 실패 문구를 단언한다. 401·403에서 서버 메시지가 있으면 안내가 `fallbackHint`로 바뀐다 |
| Geo UI | `components/admin/shared/{RefreshButton,WizardSteps,IssueList,TypedConfirmField}.tsx`, `lib/metrics.ts`, `app/api/metrics/route.ts`, `app/api/metrics/web-vitals/route.ts`, `components/metrics/WebVitalsReporter.tsx`, `tests/unit/metrics.test.ts`, `tests/unit/metrics-route.test.ts` | `.wizard-steps`·`.wizard-list`·`.confirm-box` 클래스와 `li` 전체 텍스트(`toHaveText`)를 잡는 e2e는 `data-slot`·`data-state`와 부분 문구로 바꾼다. `prefix: "ktg_ui"`면 지표 이름이 유지된다. 원본 `recordUiRequest`는 `recordRequest`로 이름이 바뀐다. 원본 `backendRouteForMetrics`의 `/v1/ops/timeline/:id` 접기는 ULID 정규화가 대신하며, 다른 앱 고유 꼴은 `backendRoute`로 넘긴다. Web Vitals 허용 목록에는 원본 정적 경로와 동적 경로(`/admin/consistency/:id`, `/admin/ops/dagster/jobs/:jobKey`, `/admin/ops/dagster/runs/:runId`)를 `webVitalRoute`에서 직접 접는다 — job key는 `:id`로 접히지 않으므로 처리하지 않으면 `/other`로 간다 |
| Map·Transport·Weather | `src/lib/format.ts`(Map)·`lib/format.ts`, `occurrence-key.ts`, `string-list.ts` | 세 앱 사본은 바이트 동일했다. `formatDateTime` 기본 시간대가 Asia/Seoul로 고정되고 밀리초로 보이는 숫자가 `—`가 된다. `uniqueSorted` 정렬 로캘이 ko-KR로 고정된다 |
| Map·PinVi·Concierge·Transport·Weather | 선택. `RefreshCw` 새로고침 버튼과 확인 문구 입력은 위 근거 표의 경로에서 `RefreshButton`·`TypedConfirmField`로 모을 수 있다 | |

Transport·Weather의 `lib/status-label.ts`, `lib/navigation.ts`, `components/status-badge.tsx`, `components/ui/data-table.tsx`, `components/ui/form-field-shared.ts`는 이미 `@kor-travel/ui`의 `ops`(관리자 상태 사전)·`navigation`(`createLoginPathSanitizer`)·`status-badge`(`createStatusBadges`)·`virtual-table`·`shared-fields`(`createFormFields`)를 재수출하거나 앱 `Badge`·`HelpTip`·`Input`을 주입하는 얇은 연결 파일이다. 남은 차이는 앱 클래스 어휘(`badge-variants`)이므로 이번에는 새 경로를 만들지 않는다.

### 역할 형식 오류 보고

`useAdminRoles`의 `onIssue`를 운영 지표로 보낸다([AC-17](../standards/admin-console.md), 설계는 [T-225](../tasks/T-225-ui-admin-roles-issue-reporter.md)).

```ts
// lib/metrics.ts (서버) — Origin·세션 규칙은 앱이 정한다(필수 옵션)
import { createAdminRolesIssueMetrics } from "@kor-travel/ui/admin-metrics";
import { isSameOriginRequest } from "@kor-travel/ui/admin-request";
export const rolesIssues = createAdminRolesIssueMetrics({
  prefix: "ktg_ui",
  isAllowedOrigin: (request) => isSameOriginRequest(request, { publicOrigins, trustForwardedHeaders: true }),
  getSessionKey: (request) => adminSessionKeyHashOrNull(request), // 관리 가능 세션이 아니면 null → 401
  recordRequest: uiMetrics.recordRequest,
});
// app/api/metrics/admin-roles-issues/route.ts
export const POST = (request: Request) => rolesIssues.handleReport(request);
// app/api/metrics/route.ts — 기존 본문 뒤에 붙인다
// new Response(uiMetrics.render() + rolesIssues.render(), …)

// 셸(layout) 한 곳 (클라이언트)
import { createAdminRolesIssueReporter } from "@kor-travel/ui/admin-roles-issue-report";
const onIssue = createAdminRolesIssueReporter({ endpoint: "/api/metrics/admin-roles-issues" }); // 모듈 최상위
const roles = useAdminRoles(me.data?.data, { pending: !me.isSuccess, onIssue }); // 2xx일 때만
```

- 처리기는 같은 origin BFF 전용이고 CORS 헤더를 더하지 않는다. 검사 순서는 Origin(403) → 세션 키(401) → 본문 512바이트(400) → 형식(400) → 모르는 값 항목만 dropped → (세션, 종류) 1시간 중복 제거 → 창 상한(세션 5·프로세스 30, 넘으면 204 + dropped) → 센다. 키는 호출자가 **이미 해시한 값**이어야 한다(`node:crypto`를 쓰지 않아 Edge에서도 돈다).
- 같은 `prefix`로 여러 번 만들어도 카운터·상한 표는 `globalThis`에서 한 벌이다(route 번들 중복). Origin·세션 규칙은 호출마다 적용된다.
- 다른 origin의 FastAPI로 보내는 앱(PinVi)은 `kortravelcommon.web.admin_roles_issues`를 쓴다([웹 계층 가이드 §4](../runbooks/web-layer-adoption.md#4-관리-셸-역할-형식-오류-보고)).

## 검증

`packages/ui/test/{human-error,admin-parts,admin-format,admin-metrics,admin-roles-issue-metrics,admin-roles-issue-report,admin-roles-issues}.test.*`가 문구 우선순위, 접근성 상태, 포맷 경계, 지표 경로 묶음·시계열 상한·beacon 크기 제한을 검사한다. `ops-confirm`은 `typedConfirmMatches`를 함께 쓰며 기존 시험이 그대로 통과해야 한다. 소비자 앱 빌드와 e2e는 채택 PR에서 실행한다.
