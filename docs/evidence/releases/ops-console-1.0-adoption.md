# 운영 콘솔 1.0 채택 근거와 여섯 프로젝트의 Dagster·로그 검토

2026-12-14에 보관한 소스에서 **Geo·Weather·Pinvi·Concierge의 main은 UI 0.2.25를, Map·Transport의 main은 0.2.22를 참조한다.** Map #1667과 Transport #407에서 0.2.25 전환을 확인했다. Common #177의 새 연결을 확인한 소비자는 Geo 한 곳이다. 나머지 다섯 곳은 기존 구현과 이관 조건만 정적으로 검토했다. 여섯 곳의 1.0 설치나 배포 완료를 뜻하지 않는다.

## 비교 기준

Common #176 병합 커밋 `f987622cbdab296d0bbc072c650440edfd55696b`의 파일을 `git show`로 읽었다. `packages/ui/package.json`의 버전은 0.2.25다. [0.2.25 카탈로그](ops-console-ui-0.2.25-catalog.md)가 기록한 패키지 제작 커밋은 `0689ffcd3b2c98af6c7743b85529bf5722be0407`이다. 아래 비교에는 #177 작업 중인 파일을 섞지 않았다.

| 0.2.25에서 확인한 동작 | Common 경로 |
| --- | --- |
| `DagsterCatalog`·`JobDetail`·`RunDetail`·`ScheduleBoard`·`FailureInbox`를 공개한다. 앱이 링크, 이벤트 한 쪽, 필터 변경 함수와 동작 처리기를 넘긴다. 서버가 허용한 동작과 처리기가 모두 있어야 버튼을 그린다. | `packages/ui/src/ops.ts`, `packages/ui/src/ops-run-detail.tsx`, `packages/ui/src/ops-screen-parts.tsx` |
| `OpsLogConsole`은 첫 쪽을 떠날 때 `data.first_cursor`를 보관한다. `createOpsLogAdapter`는 첫 커서 필수 여부, 다음 커서 반복, 중복 행 ID, 타임라인의 요청 ID와 요청 행의 `ref`를 검사한다. `actor`·`detail`은 앱이 명시한 경우에만 전달한다. | `packages/ui/src/ops-log-console.tsx` 196–199행, `packages/ui/src/ops-log-adapter.ts` 43–96행 |
| `LogExplorer`가 첫 목록의 원장 위치를 넘기면 앱이 `useOpsLive`로 구독한다. `OpsSessionBoundary`는 화면 복귀와 세션 변경 때 다시 확인한다. 저장 페이지 커서와 실시간 재개 위치는 용도가 다르다. | `packages/ui/src/ops-log-viewer.tsx`, `packages/ui/src/ops-live.ts`, `packages/ui/src/ops-session.tsx` |

## 소비자별 기준점

각 사본의 저장소 루트 기준으로 경로를 적었다. UI 버전은 해당 관리자 앱의 `package.json`에 적힌 파일 참조로 판정했다.

| 사본 | 커밋 SHA | 관리자 앱의 패키지 선언 | UI |
| --- | --- | --- | --- |
| `geo-main` | `b2b11fc5dbcbe68132a49379d58d7fd89f2f172d` | `kor-travel-geo-ui/package.json` | 0.2.25 |
| `weather-main` | `336dc4b13c6129f1814883513edbb434b07c63dd` | `packages/kor-travel-weather-admin/frontend/package.json` | 0.2.25 |
| `transport-main` | `1558f80e443d0b574909ea8ab6a675c3f9791f33` | `packages/kor-travel-transport-admin/frontend/package.json` | 0.2.22 |
| `transport-pr` #407 | `132210673c0aed5983daa6c3a68839f328d719c2` | `packages/kor-travel-transport-admin/frontend/package.json` | 0.2.25 |
| `map-main` | `6c922da6394e523ed662a34f0aa6332f4306314b` | `packages/kor-travel-map-admin/frontend/package.json` | 0.2.22 |
| `map-pr` #1667 | `cfaf8eb57e5e12e3cf186996feaf0f0f2c621172` | `packages/kor-travel-map-admin/frontend/package.json` | 0.2.25 |
| `pinvi-main` | `4abe566267001c6a2e5ff7c340ed32343f0e3113` | `apps/web/package.json` | 0.2.25 |
| `concierge-main` | `282f35d766d947de16acf2087698db34e2ffa655` | `frontend/package.json` | 0.2.25 |

PR 사본은 Map과 Transport 두 곳만 있다. Geo #694의 `ef8c3ec5d5f354b51818ed61da2303d615401018`은 적용 범위를 적은 기록이다. Concierge #305의 `5172406c2aea564fc9c66bb6c94e1f36c168a809`는 시험 러너의 의존성 재사용 변경이다. 두 PR의 제목만으로 화면 채택을 판정하지 않았다. Weather와 Pinvi의 PR 목록 파일은 비어 있었다.

## 각 사본에서 확인한 구현

각 절의 프런트 경로는 위 표의 관리자 앱 디렉터리를 기준으로 한다. 백엔드 경로는 저장소 루트 기준이다.

### Geo

- **Dagster** — `components/admin/ops/DagsterCatalogScreen.tsx`와 `components/admin/ops/RunDetailScreen.tsx`가 공용 화면을 쓴다. 실행 상세는 이벤트의 `step_key`, `errors_only`, 페이지 크기와 커서를 관리한다. Geo는 현재 쪽의 단계별 건수와 오류 수를 추가로 보여 준다.
- **로그** — `components/admin/ops/OpsLogsScreen.tsx`는 `GeoOpsSession` 안에서 `createOpsLogAdapter`와 `OpsLogConsole`을 사용하고 첫 커서를 요구한다. `src/kortravelgeo/api/ops_logs.py`는 앱별 SQL과 가림 함수를 `LogQueryEngine`에 넘긴다. 이 main의 저장 로그 화면과 아래 #177의 실시간 전환을 구분했다.

### Weather

- **Dagster** — `components/weather-ops-console.tsx`가 카탈로그, 작업·실행 상세, 스케줄, 실패 목록에 공용 화면을 쓴다. 실행 이벤트 조회는 단계와 오류 여부를 서버에 전달한다. `lib/ops-client.ts`는 처리 중인 409에 확정 결과가 없으면 예외를 던져 같은 동작 키를 유지한다.
- **로그** — `components/weather-log-panel.tsx`에서 기간 검색과 실시간 보기를 전환한다. `lib/ops-log-adapter.ts`는 첫 커서와 요청 ID를 직접 검사하고 HTTP 요약을 추정하지 않는다. `components/weather-ops-explorers.tsx`는 `log.tail` 구독 거절과 재동기화를 구분한다. `packages/kor-travel-weather-api/src/kortravelweather_api/ops_log_console.py`의 검색 구간 상한은 1,000건이다. 기간 조회의 커서를 실시간 구독에 쓰면 안 된다.

### Transport

- **Dagster** — 두 사본의 `components/ops-console-pipeline.tsx`가 카탈로그와 작업·실행 상세, 스케줄, 실패 목록을 연결한다. 실행 상세·정체 판정·이벤트를 각각 조회하고 수집 이벤트를 화면 행으로 변환한다. `lib/ops-console-client.ts`는 처리 중인 동작을 `unknown`으로 돌려준다.
- **로그** — `backend/app/core/ops_rest.py`는 기간별 `/logs/console`과 실시간 첫 목록용 `/logs`를 구분한다. `components/ops-console-explorers.tsx`에서 두 보기를 전환한다. #407의 `lib/ops-log-console.ts`는 main의 자체 검사에 공용 어댑터를 적용하고 첫 커서를 요구한다. 원천을 행 ID 앞에 붙이고 `LOG_SEARCH_TRUNCATED`를 `LOG_SEARCH_LIMIT`으로 변환한다. `components/ops-console.tsx`의 세션 확인과 `lib/ops-calls.ts`의 개별 호출 목록·상세 조회는 이관 때 보존할 조건이다.

### Map

- **Dagster** — 두 사본의 `src/components/common-dagster-panel.tsx`는 `/v1/ops/pipeline/dagster-summary`를 `DagsterSnapshot`으로 바꿔 별도 진입점의 `DagsterOperations`에 넘긴다. `src/app/ops/pipeline/events-panel.tsx`는 `DagsterLogControls`와 자체 `event_cursor`를 사용한다. 요약 API는 `packages/kor-travel-map-api/src/kortravelmap/api/routers/ops_pipeline.py`에 있다. 공용 `RunDetail`의 이벤트 페이지와 계약이 다르다.
- **로그** — `src/app/ops/logs/console.ts`는 시스템·감사·요청별 최신 100건을 브라우저에서 합친다. 실행 탭은 실행 ID가 있는 시스템 로그의 부분집합이다. 첫 커서 `0`은 이 표본의 시작 위치다. #1667의 같은 파일은 타임라인 요청 행의 저장 ID를 요청 ID로 바꾼다. `src/app/ops/logs/logs-client.tsx`에서 공용 어댑터를, `src/app/ops/logs/layout.tsx`에서 세션 경계를 추가했다. 실시간 목록과 수신 이벤트 양쪽의 요청 ID 필터를 유지해야 한다.

### Pinvi

- **Dagster** — `components/admin/DagsterConsole.tsx`는 카탈로그와 스케줄에 공용 화면을 사용한다. `app/(admin)/admin/etl/runs/[runId]/page.tsx`는 `RunDetail`에 상세와 동작 처리기를 넘긴다. `apps/api/app/api/v1/admin/ops.py`에 실행 이벤트 경로가 있지만 이 화면은 `events`를 넘기지 않는다.
- **로그** — `app/(admin)/admin/debug/logs/page.tsx`는 기간 검색, Pinvi 실시간 로그, Map 조회를 분리한다. `lib/admin-log-console.ts`는 원천별 최신 100건을 합치고 실행 탭을 시스템 로그에서 추린다. 연계 타임라인에서는 Map 요청 행의 `ref`만 바꾼다. `app/(admin)/admin/api-calls/page.tsx`의 대상·상태·오류 필터도 앱에 남는다.

### Concierge

- **Dagster** — `src/components/OpsDagster.tsx`는 카탈로그, 실행 상세와 단계·오류별 이벤트, 스케줄을 조회한다. `backend/ktc/api/ops_dagster.py`는 `allowed_actions=[]`를 준다. 중지·재시작은 수집 작업 화면으로 연결하므로 공용 동작 버튼의 채택 사례로 세지 않았다.
- **로그** — `src/components/OpsObservations.tsx`는 세션 경계와 공용 어댑터를 사용한다. 첫 커서를 요구하고 `actor`와 `detail`을 명시적으로 허용한다. 타임라인에 `local_only=true`를 보내며 `backend/ktc/api/ops_reads.py`는 200건으로 제한한다. `src/components/OpsLive.tsx`의 실패 구독만으로 로그 화면의 실시간 전환을 확인할 수 없다.

## Pinvi에서 진행 중인 동작이 차단으로 확정되는 차이

1. Pinvi `apps/api/app/api/v1/admin/ops.py` 674–680행은 같은 키를 처리 중일 때 HTTP 409에 `code=IDEMPOTENCY_IN_PROGRESS`와 `result=blocked`를 함께 보낸다. 키와 본문이 다른 경우도 409이지만 코드가 다르다.
2. `packages/api-client/src/client.ts`의 `fallbackApiError`는 문제 응답을 `ApiError.details`로 보존한다. `apps/web/lib/admin-ops.ts` 206–235행의 `actionResponse`는 `details.result`를 그대로 반환하고 코드는 `reason_code`에 담는다.
3. Common 0.2.25의 `packages/ui/src/ops-action-button.tsx` 51·75·184행에서 `blocked`는 확정 결과다. 버튼이 기존 의도와 키를 놓고 `unknown`에만 제공하는 결과 확인을 표시하지 않는다. 처리 중에 새 키로 다시 제출할 위험이 있다. 실제 중복 실행 여부는 확인하지 않았다.

Geo `kor-travel-geo-ui/lib/ops/api.ts` 156–158행과 Transport #407 `packages/kor-travel-transport-admin/frontend/lib/ops-console-client.ts` 54–58행은 진행 중 코드를 먼저 검사해 `unknown`으로 처리한다. Pinvi 이관 시에도 같은 키와 본문으로 재시도하고 기존 키로 상태를 조회할 수 있어야 한다. 실제 차단과 `IDEMPOTENCY_KEY_MISMATCH`까지 진행 중으로 바꾸지 않는지 함께 시험해야 한다.

## Common #177의 Geo 적용 범위

[운영 연결 수용 기준](../../tasks/T-324-ops-console-logs-calls-timeline-screens.md)에 따라 확인한 **Geo 후속 작업**이다. 위 표의 main이나 #694 수집 시점과 구분한다.

- Common `3b5cfb6fb7e42a5cbf512836b3a3fe627e4d9399`의 `packages/ui/src/ops-log-workspace.tsx`는 저장 검색과 시스템 로그 구독을 전환한다. 구독 거절은 오류로 표시하고 원장 교체 때는 첫 목록을 새로 읽는다. 이 부품은 0.2.25의 `packages/ui/src/ops.ts`에 없다.
- Geo `bd558ad35dc35cad87ed1a0698711fdcc19e3a98`의 `src/kortravelgeo/api/ops_rest.py`는 시스템 첫 목록 조회 전에 `live_cursor`와 `ledger_id`를 읽는다. 실패 목록과 상세에도 원장 ID를 싣는다. `src/kortravelgeo/api/log_redaction.py`와 `src/kortravelgeo/api/ops_console.py`에서 저장·실시간 로그에 같은 가림 규칙을 적용한다. 저장 첫 쪽 복귀에는 `first_cursor`를 쓴다.
- Geo 관리자 앱의 아래 다섯 파일은 검토 시점 작업본이다. 연결은 Geo #694에서 확인한다.

| Geo 관리자 앱 경로 | 연결 |
| --- | --- |
| `lib/ops/log-read.ts` | `createOpsReaders`에 인증된 조회와 세션 무효화 함수를 넘긴다. |
| `components/admin/ops/OpsLogsScreen.tsx` | `OpsLogWorkspace`에 티켓·폴링·링크를 연결하고 실행 ID가 있는 줄은 시스템 실시간 보기에서 제외한다. |
| `lib/ops/use-ops-live.ts` | 공용 `useOpsScreenLive`에 앱의 접속 정보를 주입한다. |
| `components/admin/ops/RunDetailScreen.tsx` | `useOpsRunEvents`에 실행 ID와 읽기 권한을 넘긴다. 공용 단계 선택기는 끄고 Geo의 단계별 건수와 오류 수를 유지한다. |
| `lib/ops/api.ts` | `createOpsActionAdapter`에 동작 제출과 결과 조회를 연결한다. |

#177 작업본의 `packages/ui/src/ops-action-adapter.ts`는 진행 중 코드를 일반 차단보다 먼저 판별한다. `packages/ui/src/ops-run-events.ts`는 실행과 권한이 바뀌면 페이지 위치를 초기화한다. 이 두 동작은 Geo에서 확인한 연결이며 Pinvi를 비롯한 다른 앱의 코드가 함께 바뀌지는 않는다.

## 검증 범위

소스 대조로 확인한 범위는 의존성 선언, 화면 연결, API의 요청·응답 처리다. **NOT_RUN(로컬 정적 검토만 수행)** — 여섯 앱의 1.0 패키지 설치, 브라우저 동작, 운영 구독과 배포 상태는 이 기록으로 판정하지 않는다. 외부 선행은 소비자별 고정 산출물 설치와 권한 변경·재접속·첫 쪽 복귀 시험이다. Pinvi는 진행 중 응답의 멱등 키 유지까지 확인해야 한다.

## 저장소마다 구현이 갈라진 지점

기준 커밋은 위 표와 같다. 공개 범위·데이터 원천·도메인 처리만 앱에 남기고 아래 공통 동작은 같은 계약으로 맞춘다.

| 앱 | 재현 경로와 점검 기준 |
| --- | --- |
| Geo | 실행 이벤트 403 뒤에도 단계별 건수와 예외 메시지가 남는지 확인한다. 이번 전환에서 권한 없는 이벤트 요청을 막고 저장·실시간 경계의 같은 로그 ID를 제거한다. |
| Weather | `components/weather-ops-explorers.tsx`의 원천 전환 중 시스템 외 구독, 검색어 변경 중 재개를 확인한다. `weather-ops-console.tsx`에서 거절을 재시도로 반복하지 않는다. |
| Transport | #407의 `components/ops-console-explorers.tsx`는 거절을 구분한다. 원장 교체 때 응답의 원천·검색 조건과 현재 필터가 같은지 확인한다. |
| Map | `src/components/common-dagster-panel.tsx`의 마지막 성공 결과는 접근 거절 때 폐기한다. `src/app/ops/logs/logs-client.tsx`의 잘못된 상태 필터가 전체 조회로 바뀌는 경로를 점검한다. |
| Pinvi | `apps/api/app/services/ops_console_read.py`가 받는 원천과 로그 페이지의 기본 탭을 대조한다. 서버가 거절하는 실행 원천과 발행하지 않는 실시간 채널을 노출하지 않는다. |
| Concierge | `backend/ktc/api/ops.py`의 구독 기능 선언을 실제 로그 발행, 저장 첫 목록 원장 위치, 화면 연결까지 대조한다. 고정 세션 비교값으로 계정 전환을 구별할 수 없다. |

## 운영 콘솔 밖의 독립 구현 조사

여섯 저장소의 Python과 TypeScript 소스에서 확인한 후속 검토 대상이다. 우선순위는 영향 범위와 오류 노출 위험으로 정했다. 단순 재수출은 제외했다. UI 파일은 위 관리자 앱 기준이며 Map과 Concierge는 그 아래 `src`에서 찾는다.

| 우선순위 | 기능과 근거 | 공통 처리 범위 | 앱별 차이 |
| --- | --- | --- | --- |
| P1 | 여섯 앱의 `lib/error-recovery.ts`, Pinvi `tests/errorRecoveryUnload.test.tsx` | 자동 재시도 횟수, 저장소 실패, 탭 이탈과 뒤로 가기 캐시 복귀 | 복귀 경로, 저장소 키 |
| P1 | Weather·Map·Transport의 `components/ui/form-field-input.tsx`, `form-field-shared.ts`, `form-select.tsx`, `form-textarea.tsx`는 각각 동일한 파일 | 기존 Field 위에 필수 표시, 도움말, 오류 설명 연결 | 검증 규칙과 문구 |
| P1 | Transport `backend/app/main.py` 648–667행, Pinvi `apps/api/app/core/errors.py` 53–63행, Weather API `app.py` 72–86행 | 검증 오류 반환 시 허용한 필드만 선택, 원래 입력과 예외 문맥 제외 | 오류 코드와 응답 구조 |
| P1 | Pinvi `apps/api/app/api/v1/healthz.py` 36–53행, Geo `src/kortravelgeo/api/routers/healthz.py`, Transport `backend/app/main.py` 937–947행 | 생존·준비 상태 분리, 검사 시간 제한, DB 예외 원문 제거 | 풀 여유, 예열, 초기 데이터 확인 |
| P2 | Weather·Transport `components/pagination-bar.tsx`, Map·Pinvi 변형 | 커서와 오프셋, 중복 클릭 방지, 포커스 유지 | 데이터 조회 |
| P2 | Weather·Transport `components/evilcharts/charts/echarts-line-chart.tsx`와 보조 UI | 크기 관찰과 정리, 범례, 선택 동작 | 시계열과 단위, 차트 사용 여부 |
| P2 | Map·Weather `components/multi-filter-combobox.tsx`, Transport `components/filter-combobox.tsx` | 검색·다중 선택, 키보드 이동과 포커스 | 옵션 공급자. Weather의 실제 사용 여부는 별도 확인 |
| P2 | Geo `api/security.py`, Map API `api/auth.py`, Concierge `backend/ktc/core/security.py` | 신뢰할 프록시의 네트워크 확인과 인증 비교 | 서비스 계정, 역할 정책 |
| P2 | Concierge `backend/ktc/telemetry.py`, Pinvi `apps/api/app/middleware/prometheus.py`, Map API `api/prometheus.py` | 라우트별 지표 값 종류 제한, 수집 요청과 DB 조회 분리, 마지막 성공 시간 | 사업별 지표와 수집 권한 |
| P2 | Geo·Transport `scripts/export_openapi.py`, Weather·Map API의 같은 경로 | 재현 가능한 내보내기와 차이 검사 | 앱 생성과 공개 범위별 가공 |

기존 Common의 `http_health.py`는 프로브 클라이언트다. `prometheus_multiprocess.py`는 프로세스별 수집을 지원한다. 서버의 준비 상태 판단과 HTTP 계측은 별도 작업이다. 이 표는 코드 조사 결과이며 각 앱에 위 열 가지 기능을 배포했다는 의미는 없다.
