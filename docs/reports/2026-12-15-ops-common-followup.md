# 운영 콘솔 공용화 후속 조사

2026년 12월 15일 [T-330](../tasks/T-330-shared-defaults.md) 완료 시점의 여섯 앱과 Manager를 대조했다. 기존 공용 기능 위에 남아 있는 중복과 계약 차이를 조사한다. 이번 변경은 조사 문서만 다룬다. 패키지나 앱의 권한 정책은 바꾸지 않는다.

## 운영 검증에서 확인한 차이

Map 관리자로 로그 목록을 조회하면 200이고 실시간 주제에 `log.tail`이 있다. 같은 세션에서 `capabilities` 목록에는 `logs`가 없다. Weather와 Transport의 운영 화면 검사는 `logs` 항목을 요구한다. 세 앱 모두 로그를 볼 수 있지만 클라이언트에서 같은 조건을 적용하면 Map의 메뉴를 잘못 숨길 수 있다.

첫 후보는 화면·조회 권한, 실시간 주제, 허용 조작을 별도로 계산하는 공용 응답 생성기와 소비자 계약 시험이다. 저장 로그 열람, 실시간 구독, 운영 조작을 각각 판정한다. 앱이 가진 권한 이상의 기능을 열지 않는다.

**근거** Common `packages/py/kor-travel-common/src/kortravelcommon/ops/models.py:178`은 응답 형식을 제공한다. 허용 목록을 계산하는 코드는 각 앱에 있다. 아래 백엔드 경로표를 기준으로 Geo `ops_console.py:688–712`, Weather `ops_live.py:192`, Transport `ops_live.py:323–336`, Map `routers/ops_live.py:244–256`, Concierge `api/ops.py`의 `capabilities`, Pinvi `apps/api/app/api/v1/admin/ops.py:176–192`를 대조했다. Map의 메뉴 목록은 `packages/kor-travel-map-admin/frontend/src/lib/admin-nav.ts:38`에 따로 있다.

**검증 제안** 앱이 제공하는 화면과 로그인 주체의 실제 범위를 교차 검증한다. 저장 로그만 조회 가능한 계정, 실시간 구독 비활성화, 로그 미허용 계정, 조작을 허용하지 않는 서비스 인증, 관리자 계정을 구분한다. 각 경우 메뉴·응답·조회 결과가 맞는지 확인한다. 서버의 실제 접근 검사는 계속 유지한다. 실시간 주제만 보고 로그나 조작 권한을 추론하면 안 된다.

## 제안 순서

기존 [Dagster 운영 화면](../tasks/T-216-dagster-operations.md), [실행 복구](../tasks/T-319-dagster-recovery.md), [관리 화면 사전 주입](../tasks/T-220-admin-kit-injected.md)과 겹치는 부분은 해당 작업에서 범위를 먼저 대조한다. 조사 결과는 13개 후보이며 새로 구현할 기능 수를 뜻하지 않는다.

| 순서 | 함께 검토할 후보 | 이유 |
|---|---|---|
| 1 | 권한별 기능 응답, 실행 출처와 ID 확인, 배포 전 실행 소유자 확인 | 권한과 배포 판단 차이를 줄인다. 공용 판정과 앱별 권한 부여를 구분한다. |
| 2 | 이벤트 페이지 진행, 실패 조작 입력 변환, 보존 정리 순서 | 로그가 빠지거나 같은 요청이 다르게 처리되는 경우를 함께 시험한다. |
| 3 | 관리자 상태 사전, 차트 옵션, 로그아웃 대기 | 실제로 중복된 표시 정책과 동작부터 공유한다. 앱별 색상과 데이터 형식은 보존한다. |
| 4 | 관리자 셸과 주소 갱신 브라우저 시험, 이미지 입력 검증, 운영 원장 SQL 출력 | 적용 전후를 같은 시험과 출력물로 비교할 수 있다. |

기준은 Common `4f5bd22`다. 여섯 앱과 Manager의 기본 브랜치를 다시 확인했다. Map `16d3683`은 아래 기준에서 422 응답 문구와 계약 시험만 바뀌었고 Concierge `3612277`은 앱 코드 차이가 없다. 아래 항목별 시험은 구현 시 사용할 제안이다. 실제 운영에서 확인한 Map 사례와 구분한다.

## 백엔드 후보 7건

| 약칭 · 커밋 | 각 저장소의 기준 경로 |
|---|---|
| Geo `91971ba` | `src/kortravelgeo/api/` |
| Weather `e88ec2b` | `packages/kor-travel-weather-api/src/kortravelweather_api/` |
| Transport `8c3936c` | `backend/app/core/` |
| Map `63504fa` | `packages/kor-travel-map-api/src/kortravelmap/api/` |
| Pinvi `5f12f00` | `apps/api/app/services/` |
| Concierge `acfd040` | `backend/ktc/` |
| Manager `342f65b` | `backend/src/kor_travel_docker_manager/services/` |

`scripts/`는 각 저장소 루트 기준이다. Pinvi는 계약 대조에만 사용하고 이식 원천과 라이선스는 Common `PROVENANCE.md`에 따라 기록한다.

### 1. Dagster 실행 조회의 소유 범위 판정

Geo `ops_rest.py:1236,1251`, Weather `ops_dagster.py:55`·`ops_graphql.py:202`, Transport `ops_dagster.py:193,232`, Map `ops_dagster.py:539,592`, Pinvi `ops_dagster.py:344`·`ops_console_pipeline.py:783`, Concierge `api/ops_dagster.py:170,187`.

Common의 실행 제어와 별개로 조회 응답마다 출처를 다시 판정한다. Geo 상세는 위치만 비교하고 Pinvi 상세는 요청 ID와 반환 runId를 직접 대조하지 않는다. 위치·저장소·기대 runId의 일치 판정만 공유한다. Geo 목록 쿼리에는 저장소 필드 추가가 먼저다. 앱별 권한 검사와 404·장애 응답 구분은 유지한다.

**최소 시험** 같은 위치의 다른 저장소, 다른 runId, 출처 누락 시 상세와 이벤트가 노출되지 않고 정상 실행만 조회된다.

### 2. 배포 전 활성 실행의 소유자 판정

Transport `scripts/dagster-transport-quiesce.py:196`와 Manager `service_release_core_candidate.py:487`는 출처와 `dagster/code_location` 태그 비교, 1,000건 상한 처리가 같다. Manager의 Geo·Weather·Pinvi 후보도 같은 검사를 호출한다. Common `dagster_active.py`는 예약 시 단일 작업을 검사한다.

전체 조회의 완전성과 배포 차단 여부만 공유한다. 잠금·워커 확인·중지·복원은 운영 도구에 둔다. Map `scripts/n150/dagster-freeze.py:120,387,463`은 저장소 태그로 먼저 거르고 `MANAGED`도 포함하므로 동일한 관측 범위로 간주하면 안 된다.

**최소 시험** 출처와 태그가 모두 없거나 서로 충돌하는 경우, 중복 태그, 대상 실행, 상한 도달은 차단하고 타 위치가 명확한 실행은 제외한다.

### 3. Dagster 이벤트 페이지의 진행 검사와 필터

Geo `ops_rest.py:1327`, Weather `ops_rest.py:539`, Transport `ops_rest.py:672`, Pinvi `ops_console_pipeline.py:951`, Concierge `api/ops_dagster.py:343`.

Common의 서명 커서와 브리지 수집 외에 REST에서 단계·등급 필터, 밀리초 변환, 다음 위치를 반복 처리한다. Transport는 `hasMore`인데 커서가 없거나 같으면 실패한다. 이 검사를 우선 공유한다. Pinvi의 빈 쪽 최대 5회 탐색·실패 이벤트 판정, 앱별 가림·행 키·집계 기준은 보존한다.

**최소 시험** 빈 필터 결과 뒤 다음 쪽 일치, 누락·반복 커서, 필터 변경 후 커서 재사용, 같은 시각의 서로 다른 두 행을 검증한다.

### 4. 이미지 빌드 입력 검증

Weather `scripts/build-images.py:182–364`와 Transport `scripts/build-images.py:106–300`에서 Git 아카이브와 blob 대조, 파일·실행 비트 검증, Dockerfile별 ignore 규칙과 COPY 입력 해시 계산이 중복된다.

표준 라이브러리만 쓰는 검증 도구로 분리한다. 지원하지 않는 COPY 문법은 계속 거부하고 빌더 선택·취소·이미지 증빙 형식은 앱에 둔다.

**최소 시험** 두 저장소의 기존 입력 해시 일치, 심볼릭 링크·실행 비트 변경 거부, ignore 예외와 COPY 대상 전부 제외를 확인한다.

### 5. 실패 조작의 검증용 요청 변환

Weather `ops_actions.py:132`, Transport `ops_actions.py:129`, Pinvi `ops_console_actions.py:153`은 Common `validate_failure_action` 호출 전에 `signature`를 `failure_signature`로 바꾸고 확인 메모의 명시적 null을 처리한다. 검증용 사본만 공유하고 원장 지문·권한·오류 코드·음소거 기본값은 유지한다.

**최소 시험** 메모 누락과 null 모두 검증하되 원본을 변경하지 않는다. 추가 파라미터와 잘못된 대상은 거부한다.

### 6. 보존 삭제의 실행 순서와 실패 격리

Transport `ops_console.py:765,788`와 Concierge `core/ops_console.py:446,477`은 Common 삭제 함수 위에서 첫 주기 대기, 원장 우선 처리, 표별 실패 격리를 반복한다. 조정 루프만 공유한다. 완료 조작 삭제의 배치 횟수와 앱별 보존 기간은 주입한다.

**최소 시험** 첫 주기 전 종료 시 삭제 0건, 한 표 실패 후 다음 표 처리, 진행 중 조작 보존을 확인한다.

### 7. 운영 원장 SQL 고정본 출력

Geo `scripts/gen_ops_console_sql.py:57`와 Weather `scripts/gen_ops_console_sql.py:59`의 문자열 검증·렌더링·`--check`가 같다. Common SQL 생성 함수 위의 출력 단계만 합친다. 스키마·역할·머리말과 기존 마이그레이션은 앱 소유로 둔다.

**최소 시험** 양쪽 고정본 바이트와 역순 제거 순서가 같아야 한다. 파일 누락·변경 시 `--check`는 쓰기 없이 실패해야 한다.

## 프런트엔드 후보 5건

경로는 Weather·Transport·Map의 `packages/kor-travel-{weather,transport,map}-admin/frontend` 기준이다. Map 구현은 `src` 아래에 있다. Geo는 `kor-travel-geo-ui`, Pinvi는 `apps/web`, Manager는 `frontend`, Concierge·Common은 저장소 루트 기준이다.

### 1. 관리자 상태 사전 — Weather·Transport·Map·Pinvi

- `lib/status-label.ts:52–344`의 한글 라벨·색상 의미 표가 세 앱에서 같다. Pinvi `lib/admin/status-label.ts:64–356`도 따옴표와 공백을 제외하면 같다. 네 앱 모두 `status-badge.tsx`에서 이 정책을 사용한다.
- Common `status-badge.tsx`는 표시 함수를 주입받고 `ops-status.ts`는 운영 도메인별 사전을 제공한다. 중복된 관리자 기본표와 키 정규화만 한 곳에 두고 앱별 예외를 허용한다. 로컬 HTTP 판정은 문자열도 읽고 600 이상도 오류로 처리해 공용 숫자 판정과 다르다.
- **시험** Map `src/lib/status-label.test.ts`와 Pinvi `tests/adminStatusLabel.test.ts`의 키·라벨·톤 일관성에 네 앱의 미등록 값, 빈 값, HTTP 경곗값을 추가해 전후 출력을 비교한다.

### 2. 선 차트 옵션 구성 — Weather·Transport

- 두 관리자 앱의 `components/evilcharts/charts/echarts-line-chart.tsx`는 1,528행 중 366·376행의 주석만 다르다. `weather-temperature-chart.tsx:11`과 `fuel-price-chart.tsx:103`에서 렌더링한다. Transport 별도 웹의 `frontend/src/components/evilcharts/parking-line-canvas.tsx:51`도 변형본을 사용한다.
- Common `chart-runtime.tsx`는 이미 그리기·선택·이벤트 해제를 담당한다. 남은 축·툴팁·브러시·계열 구성 함수(631–952행부터)를 우선 분리한다. ECharts 의존성은 선택적으로 유지하고 앱별 색상·포맷터와 별도 웹의 옵션 차이, 원본 라이선스를 먼저 대조한다.
- **시험** 같은 폴더의 `echarts-line-chart.test.ts`와 `.test.tsx`를 기준으로 SSR, 연속 선택, 렌더러 교체, 빈 데이터·브러시 범위와 툴팁 이스케이프를 비교한다.

### 3. 주소 갱신 브라우저 시나리오 — Weather·Transport

- `e2e/address-refresh.spec.ts`는 Weather 180행 기준 Transport에서 8행 추가·4행 삭제다. `e2e/fixtures/native-delay-proxy.mjs`는 동일하다. `address-refresh-native-retry.spec.ts`도 응답 지연 후 중복 예약 방지를 검사한다.
- 공용 `ops-browser-test.ts`의 호출·로그 검사와 별개로 상태 응답 순서와 재시도 검사를 공유할 수 있다. 로그인·경로·서버 준비는 앱에 두고 로컬 전용 실행 조건을 유지한다. 모의 실행과 격리된 실제 실행의 범위를 섞지 않는다.
- **시험** 두 앱에서 늦은 성공이 실패를 덮지 않는지, 동일 요청이 한 번만 예약되는지, CSRF 차단과 시간대별 날짜 표시가 유지되는지 확인한다. 명세 로드·건너뜀은 실행 성공에서 제외한다.

### 4. 관리자 셸의 Playwright 단언 — 여섯 앱과 Manager

Common `packages/ui/smoke/admin-shell-browser.spec.ts`에도 셸 시험이 있다. 소비자가 가져다 쓸 수 있는 `ops-browser-test.ts`에는 셸 단언이 없다. 다음 명세에서 반복하는 헤더·좌측 메뉴 표시, 가로 넘침, 좁은 화면의 메뉴 닫기와 포커스 복귀만 개별 함수로 분리할 만하다.

| 앱 | 대표 명세 |
|---|---|
| Geo · Weather | `tests/e2e/navigation.spec.ts:149–193` · `e2e/admin-shell-ui.spec.ts:11–48` |
| Transport · Map | `e2e/admin-mobile-navigation.spec.ts:29–72` · `e2e/admin-shell.spec.ts:56–142` |
| Pinvi · Concierge | `e2e/admin-common-shell.e2e.ts:145–192` · `tests/e2e/common-ui.spec.ts:281–316` |
| Manager | `e2e/admin-shell.spec.ts:17–73`, `e2e/common-ui.spec.ts:12–35` |

**시험** 기존 모바일·데스크톱 프로젝트에서 각 앱이 제공하는 동작만 검사한다. 권한별 메뉴와 이동 경로, Manager의 저장값 호환·표 마지막 열 접근성은 앱별 단언으로 남긴다.

### 5. 로그아웃 대기 시간 제어 — Weather·Map

`lib/admin-auth-events.ts:4–41`의 15초 중복 시작 방지와 단조 시계 예외 처리가 같다. `components/admin-shell.tsx`의 Weather 154행·Map 289행에서 호출한다. Common `createOpsSessionEvents`는 탭 간 알림을 이미 제공한다. 대기 상태만 앱별 인스턴스로 분리하고 Map `src/api/client.ts:700`의 401 이동 억제는 유지한다. **시험** 양쪽 `lib/admin-auth-events.test.ts`에서 중복 클릭, 실패 후 해제, 시간 역행·만료와 탭 간 알림을 구분해 확인한다.

**후순위** Transport `components/page-header.tsx:42`와 Map `src/components/feature-price-panel.tsx:228`이 같은 `withOccurrenceKeys`를 쓴다. 짧은 표시 전용 함수라 새 공개 API의 이득이 작다. Weather는 정의만 확인됐다. 과거 검토 자료의 `operating-ui-probe.mjs`와 이미 공용화한 호출·타임라인 단언은 후보에서 제외했다.
