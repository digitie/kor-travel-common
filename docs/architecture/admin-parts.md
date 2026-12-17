# 관리 화면 부품·오류 안내·UI 지표

관리자 웹에서 반복되던 오류 안내, 작은 부품, Next UI 지표와 표시 포맷을 `@kor-travel/ui` 하위 경로로 제공한다(공용화 브리프 B13·B17·B19, 2026-12-17). 앱 도메인 사전(오류 코드·상태 라벨·화면 경로)은 앱이 주입한다. 원천과 라이선스는 [PROVENANCE](../../PROVENANCE.md) PV-150~159가 정본이다.

## 하위 경로

| 하위 경로 | 내보내는 것 | 실행 위치 | 마크업 훅 |
|---|---|---|---|
| `human-error` | `createErrorHumanizer`, `errorFactsFromBody`, `DEFAULT_STATUS_MESSAGES`, `HumanError` | 어디서나 | — |
| `inline-error` | `InlineError` | 클라이언트 | `inline-error`, `inline-error-request-id`, `inline-error-raw`, `role="alert"` |
| `refresh-button` | `RefreshButton` | 클라이언트 | `refresh-button`, `aria-busy`·`aria-disabled` |
| `wizard-steps` | `WizardSteps` | 어디서나 | `wizard-steps`, `wizard-step`(`data-state`: `complete`·`current`·`upcoming`), `aria-current="step"` |
| `issue-list` | `IssueList` | 어디서나 | `issue-list`(`data-tone`: `error`·`warn`), `issue-list-items`; 차단 `role="alert"`, 경고 `role="status"` |
| `typed-confirm-field` | `TypedConfirmField`, `typedConfirmMatches` | 클라이언트 | `typed-confirm-field`(`data-matched`), `-heading`, `-phrase`, `-status` |
| `admin-format` | `NULL_GLYPH`, `formatDateTime`, `formatCount`, `shortId` | 어디서나 | — |
| `admin-lists` | `withOccurrenceKeys`, `uniqueSorted` | 어디서나 | — |
| `admin-metrics` | `createAdminUiMetrics`, `CounterMetric`, `HistogramMetric`, `parseWebVitalBeacon`, `normalizeMetricRoute` | 서버 | — |
| `web-vitals-beacon` | `createWebVitalsBeacon` | 클라이언트 | — |

새 런타임 의존은 없다. `admin-metrics`는 표준 `Request`/`Response`만 쓰고 `next`를 import하지 않는다.

## 사용

### 오류 안내

`createErrorHumanizer({ read, codes })`는 앱 모듈에서 한 번 만든다. `read`는 앱의 예외(`ApiError` 등)를 `{status, code, serverMessage, raw, requestId}`로 바꾸고, 서버 응답이 아니면 null을 반환한다. 응답 본문 문자열만 있으면 `errorFactsFromBody(status, raw, requestId)`가 FastAPI `detail`, RFC 7807, `{code, message}` 모양을 읽는다. 문구 우선순위는 코드 사전 → 서버 메시지 → 상태 코드 문구다. 만들어진 함수는 던지지 않는다.

`InlineError`는 모달·폼 안에서 방금 누른 동작 옆에 실패를 보인다. 요청 ID는 바로 보이고 원문은 `<details>`에 접는다. 페이지 전체 런타임 오류는 `app-error-panel`·`error-recovery`, 사라지는 알림은 `@kor-travel/toast`를 계속 쓴다.

### 관리 부품

- `RefreshButton`은 진행 중 `disabled` 대신 `aria-disabled`를 써 키보드 포커스를 잃지 않는다. 진행 중 누름은 무시한다.
- `IssueList`는 항목이 없으면 그리지 않는다. 같은 문구가 반복돼도 모두 그린다.
- `TypedConfirmField`의 판정은 화면 보조다. 서버가 같은 문구를 다시 검사해야 한다(UX-G6.6). 공백·대소문자를 보정하지 않는다.

### UI 지표

```ts
// lib/metrics.ts (서버)
import { createAdminUiMetrics } from "@kor-travel/ui/admin-metrics";
const ROUTES = new Set(["/admin", "/admin/ops"]);
export const uiMetrics = createAdminUiMetrics({ prefix: "ktg_ui", webVitalRoute: (path) => (ROUTES.has(path) ? path : null) });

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

`webVitalRoute`가 null을 주는 경로는 `/other`로 묶는다. 지표마다 시계열 상한(기본 2000)을 넘으면 새 시계열을 버리고 `dropped`에 센다. `/api/metrics` 접근 제한은 앱 middleware가 맡는다.

### 표시 포맷

`formatDateTime`은 숫자를 **epoch 초**로 읽고 기본은 실행 환경 시간대다(원본 동작). KST 고정 표기와 epoch 밀리초는 `@kor-travel/ui/ops`의 `formatKst`·`formatRelativeKo`를 쓴다.

## 소비자 채택 메모

소비자 저장소는 이 PR에서 바꾸지 않는다. 다음 UI 릴리스를 채택하는 앱 PR에서 아래 로컬 파일을 지우거나 재수출로 바꾼다.

| 소비자 | 교체 대상(원천 기준 경로) | 비고 |
|---|---|---|
| Docker Manager | `frontend/src/lib/errors.ts`(→ `createErrorHumanizer` + 앱 `CODE_MESSAGES`), `frontend/src/components/InlineError.tsx` | 앱 오류 코드 사전과 `ApiError` 읽기는 앱에 남긴다. 상태 문구가 Manager 전용이면 `statuses`로 덮는다 |
| Geo UI | `components/admin/shared/{RefreshButton,WizardSteps,IssueList,TypedConfirmField}.tsx`, `lib/metrics.ts`, `app/api/metrics/**/route.ts`, `components/metrics/WebVitalsReporter.tsx` | `.wizard-steps`·`.wizard-list`·`.confirm-box` 클래스를 잡는 e2e는 `data-slot` 셀렉터로 바꾼다. 지표 이름은 `prefix: "ktg_ui"`로 그대로 유지된다. `recordProxyUpstream`·`recordRequest`는 같은 이름으로 제공된다 |
| Transport·Weather | `lib/format.ts`, `lib/occurrence-key.ts`, `lib/string-list.ts` | 두 앱의 사본은 바이트 동일했다 |
| Map·Concierge·PinVi | 선택. 같은 모양의 로컬 오류 표시나 새로고침 버튼이 있으면 이 부품으로 모은다 | |

Transport·Weather의 `lib/status-label.ts`, `lib/navigation.ts`, `components/status-badge.tsx`, `components/ui/data-table.tsx`, `components/ui/form-field-shared.ts`는 이미 `@kor-travel/ui`의 `ops`(관리자 상태 사전)·`navigation`(`createLoginPathSanitizer`)·`status-badge`(`createStatusBadges`)·`virtual-table`·`shared-fields`(`createFormFields`)를 재수출하거나 앱 `Badge`·`HelpTip`·`Input`을 주입하는 얇은 연결 파일이다. 남은 차이는 앱 클래스 어휘(`badge-variants`)이므로 이번에는 새 경로를 만들지 않는다.

## 검증

`packages/ui/test/{human-error,admin-parts,admin-format,admin-metrics}.test.*`가 문구 우선순위, 접근성 상태, 포맷 경계, 지표 경로 묶음·시계열 상한·beacon 크기 제한을 검사한다. 소비자 앱 빌드와 e2e는 채택 PR에서 실행한다.
