# 운영 콘솔 공용 코드 전환 검증

[전환 전 조사](ops-console-1.0-adoption.md)의 여섯 소비자와 [T-330](../../tasks/T-330-shared-defaults.md)을 기준으로 삼았다. 후보의 패키지 버전은 1.0.0이다. 이 기록만으로는 배포를 승인하지 않는다.

## 공용 모듈과 적용 경계

| 항목 | 전환 전 | 전환 후 | 앱에 남긴 부분 |
|---|---|---|---|
| 01 | 각 앱의 오류 패널·재시도 타이머 | UI error-recovery, app-error-panel | 오류 코드와 이동할 주소 |
| 02 | 각각의 입력·선택·텍스트 영역 | UI shared-fields | 색상, 스키마, 폼 필드 |
| 03 | API별 검증 예외 직렬화 | Python validation | 공개 가능한 필드 이름과 HTTP 계약 |
| 04 | 서비스마다 다른 상태 검사·오류 노출 | Python health, http_health, grpc_health | 실제 원천과 타임아웃 |
| 05 | 목록별 중복 페이지 계산 | UI pagination-bar, ops-cursor-pager | 페이지 번호와 커서 형식 |
| 06 | Weather와 Transport의 차트 초기화·해제 | UI chart-runtime | 차트가 있는 화면의 축과 계열 |
| 07 | 검색형 선택의 자체 키보드 처리 | UI filter-combobox | 선택지와 검색 원천 |
| 08 | 앱별 헤더·세션 비교 | Python auth, UI navigation, ops-session | 인증 주체와 허용 역할 |
| 09 | API 요청 계측 및 수집 중복 제어 | Python prometheus_http, prometheus_multiprocess | 기존 지표 이름과 수집 방식 |
| 10 | API별 OpenAPI 출력 스크립트 | Python openapi | 파일이 없는 앱은 실제 스키마를 검사 |
| 11 | 목록·조작·로그·실시간 재개와 실패 알림 | UI ops, Python ops와 Dagster 작업 정의 | 기존 원장, 요청 경로, 알림 발송 주체와 도메인 검증 |

로그는 저장 페이지 커서와 실시간 원장 위치를 구분한다. 실패 조작은 화면의 failure_signature를 전송 직전에만 번역한다. Geo와 Concierge는 failure_signature, Weather·Transport·Pinvi는 signature, Map은 failure를 쓴다. 역할을 회수하면 같은 주체라도 조작 결과·복구를 거부한다. 저장소를 읽으면서 만료 처리를 하기 전에 SQL의 허용 동작 범위를 확인한다.

## P1·P2 여덟 항목

| 우선순위 | 기능 | 공용 구현과 확인 경로 |
|---|---|---|
| P1 | 호출 응답, 공개 필드, 주소 가림과 페이지 이동 | ops-call-adapter의 createOpsCallAdapter를 여섯 앱이 사용한다. Pinvi의 별도 Map 요청 표에는 createOpsInboundReader를 연결했다. |
| P1 | 로그 구독·해제, 복구, 커서와 필터 | ops-live-client와 ops-live의 구독 세대, 원장 변경, 재개 위치를 검사했다. Map의 요청 ID 필터는 앱에서 지정한다. |
| P1 | 호출 표, JSON, 타임라인과 모바일 E2E | ops-browser-test의 expectInboundCall과 expectCallTimeline으로 본문, 공개 열, 링크 목적지, 타임라인 항목과 가로 넘침을 검사한다. |
| P1 | 제작본·해시·카탈로그·안내문 | prepare_frontend_release.py가 main 실행 출처와 해시를 확인한다. 검증한 Python 참조와 패키지 트리만 별도로 갱신할 수 있다. |
| P2 | 조회 생명주기 | ops-query와 커서 조회가 로딩·오류·다시 시도·취소·지난 응답 폐기를 처리한다. |
| P2 | 세션 변경 | ops-session의 권한 회수와 로그아웃 전파를 연결했다. 기존 상세·복사·필터·구독이 남지 않는지 확인한다. |
| P2 | 갱신 합산과 시각 | ops-live가 집중 이벤트의 마지막 수신 시각을 반영한다. Transport와 Concierge는 createOpsRefreshQueue로 진행 중인 갱신 다음에 한 번만 추가 조회한다. |
| P2 | 공유 vendor와 CI 참조 | update_frontend_artifacts.py가 웹·모바일·CI를 함께 검사한다. 여섯 앱의 격리 사본에 적용하고 재실행 시 변경이 없음을 확인했다. |

## 검증 기록

- Ubuntu-26.04 WSL의 ext4에서 Python 3.13과 격리한 PostgreSQL 18을 사용했다. 829374d의 Python 전체 시험 1,307건이 통과했다. Starlette의 시험 클라이언트 관련 경고 한 건이 남았다. T-322는 원장 쓰기가 실패한 경우 조작 완료와 로그 배치가 각각 롤백되는지, 실제 미들웨어에서 선택한 요청만 DB에 저장되는지 확인했다.
- T-320의 test_ops_measure_pg에서 동시 작성자 8개가 50회씩 기록했다. 원장 잠금 추정 보유 p99는 13.338ms, 추정 대기 p99는 42.151ms였다. WAL fsync 576회의 평균은 2.8222ms였다. 브리지 500건 일괄 처리의 하위 트랜잭션은 0건이다. 10만 행에서 tail 일괄 조회 0.199ms, 1,000건 재전송 조회 0.849ms를 기록했다. N150 실측과 운영 공유 웹서버의 GraphQL 부하 측정은 NOT_RUN으로 남긴다. 시험 부하를 운영에 전송하지 않았다.
- T-323·324·329는 c4bd944에서 UI 시험 637건과 추가 검사 235건, ESLint, React Doctor, 패키지 제작을 통과했다. 요청·호출·로그의 권한 회수, 이전 확인창 폐기, 계정 교체, 구독 거부와 같은 필터 재구독, 호출 결과와 의존성 사유의 표시를 포함한다.
- T-327·328은 c4bd944 패키지와 모의 API를 사용했다. Weather·Transport 각각 Chromium 너비 320·375·390·414·768·1024·1280·1440px, 높이 900px에서 메뉴 여덟 개, 앱별 확장, 이전 링크, 새로고침, 권한 제한, 인바운드·아웃바운드 호출 표와 JSON 상세를 확인했다. 열여섯 조합에서 모두 통과했다. 외부 연결을 막고 Google Fonts 요청은 로컬 글꼴로 대체했다.
- Python 3.12.13으로 작업 등록을 비교했다. 초기에는 6c4f890a28 기반의 개발 소스, 재검증에서는 a780dfb에서 만든 wheel을 사용했다. c4bd944와 Python 트리가 같다. 각 앱의 Dagster 패키지만 아래 기준 커밋과 수정본으로 바꾸고, 나머지 코드와 의존성은 같은 상태로 두었다. Map은 예약 오버라이드 없이 코드 기본값을 사용했다. 두 차례 모두 이름·태그·리소스·상위 노드와 예약 대상·시간대·기본 상태, 센서 이름은 동일했다. 실제 작업 실행과 외부 서비스 호출은 비교에서 제외했다.

| 앱 | 기준 | 작업 | 예약 | 센서 | 전후 동일한 SHA-256 |
|---|---|---:|---:|---:|---|
| Geo | a75deb2f54 | 12 | 3 | 1 | cda7b4a909922a1ca01cff0643ce17de6362597534876bbcba860263609aa375 |
| Weather | 7e6d4bd0a7 | 30 | 25 | 3 | 4a385c8bb1a676da27761c69a2c780e83071a37f6c2e965f34baafb6c0ef44c0 |
| Transport | 0e4fc56e14 | 19 | 17 | 5 | c4c3f985201c3fdd401bd27d69b04d78784cd3fd10c13c169da431f7adb01e35 |
| Map | d9ab353f22 | 58 | 54 | 13 | 1db4bb7a4f421846f06c70888ecc568da878044ffccf50b961f30e965bac8273 |
| Pinvi | eb832dfecc | 7 | 6 | 2 | ddc8e859a09805fe77230902a06a65f5b0cd1b1707bc619121ac8083f3355161 |
| Concierge | f3aacde114 | 5 | 0 | 3 | 17e858e63638994076ee3eff28cbd213314047428b48dfbb328c1cf0aa1a797d |

- #191의 Python 시험 1,308건이 통과했다. Geo의 고정 문구 회귀를 포함한 2,199건과 Concierge PostgreSQL 시험 94건이 통과했다. Manager는 공유 호스트 351건, 설치한 wheel 228건, 로컬 gRPC 10건을 통과했다. 새 wheel로 위 여섯 앱의 등록 해시를 다시 대조했다.
- #192의 UI 640건, 정책 235건, 도구 96건, 토큰 9건, 토스트 4건, 프런트 자동화 관련 Python 47건이 통과했다. Webpack과 Turbopack 제작을 확인했다. Geo·Weather·Transport의 브라우저 시험 61건에서 호출과 타임라인 경로를 확인했다.

- Map 3건, Concierge 2건과 Pinvi 5건의 모의 브라우저 시험을 통과했다. Pinvi의 보조 Map 표에서 390px 폭의 요청 링크가 화면을 벗어나 공용 스타일 범위를 적용하고 320·390·1440px에서 다시 확인했다. Concierge의 격리 시험용 JS와 타입도 동일한 제작본에 맞췄다.

- #193·194 통합 트리의 PostgreSQL 포함 Python 1,322건과 UI 663건, 정책 검사 235건이 통과했다. React Doctor에서 217개 파일을 검사해 지적이 없었다.
- Weather에서 인바운드 요청 ID 일부가 가려져 한 페이지 전체가 거부되는 현상을 재현했다. 외부 HTTP/2 경로의 정상 종료 실패는 브라우저 기본 설정과 HTTP/1.1을 나눠 확인했다. 운영 프록시 내부 설정은 확인하지 않았다.
- 로컬 HTTP/2 프록시에서 요청 스트림 종료 뒤 도착한 응답을 보류했다. 실제 Common 클라이언트와 서버, Chromium을 연결한 시험 3회에서 종료 요청 뒤 서버가 먼저 Close를 보내 44~46ms 안에 정상 종료했다. 이 시험에서는 DB 응답을 대체했다. 별도의 Weather PostgreSQL 시험 65건에서 인증, 구독, 종료, 재구독과 관측 행 가림을 확인했다.

## 독립 검토와 수정

UI·접근성 검토와 데이터·권한 검토를 분리했다. 공용 모듈과 소비자 변경을 단계별로 재검토했다.

| 변경 | 발견 및 조치 |
|---|---|
| #179–182 | 차트 수명과 복귀 경로, 오류 재시도·진단 정보 노출을 검사했다. Dagster 정의 상태가 이전 시험에서 남지 않도록 격리하고 여섯 앱의 등록 결과를 대조했다. |
| #183–185 | 실시간 조작 이력에도 감사 권한을 요구한다. 마지막 발송 예약 만료와 늦은 응답, 복구 ID 검색, 실행 로그와 시스템 로그 구분을 회귀 시험에 넣었다. |
| #186–188 | 지표 수집 대기가 길어지면 503을 반환한다. 확인창은 취소에 초점을 두고 유효한 로그인 복귀 쿼리를 보존한다. 소비자 검사에서 주석·문자열·다른 심벌을 거부한다. |
| #189 | 다른 소유자와 회수된 동작을 원장 조회에서 제외한다. 이전 구독의 거절 상태와 공개되지 않은 사유가 남는 문제를 수정했다. 두 검토자가 a780dfb의 공용 변경을 통과로 판정했다. |
| #190 | 첫 로그 직후 연속 수신분은 100ms 단위로 표시한다. 권한 축소 후 저장된 행·상세·복사 기능이 남는 문제를 재현하고 수정했다. 두 검토자가 c4bd944에서 지연 응답 차단까지 확인했다. |
| #193 | 표본 로그에서 ID가 누락되고 JSON을 교체해도 복사 성공 표시가 남았다. 구조화된 ID만 검증해 보존하고 복사 상태를 표시 값에 묶었다. |
| #194 | 종료 대기 중 늦은 하트비트가 재개 위치를 바꾸지 않도록 시험했다. 여섯 앱에서 기존 hello에 대한 별도 엄격 검증 경로가 없는지 확인했다. 검증기는 REST 원장과 커서를 구독 확인 및 하트비트와 대조한다. |
| #195 | Weather와 Concierge에서 서버가 종료를 시작한 뒤 최종 이벤트까지 약 2초가 걸렸다. 이미 종료 중인 연결에 1.5초 타이머가 중복 호출한 동작을 수정했다. 열린 연결과 상태 정보가 없는 어댑터의 정리는 유지했다. UI 시험 667건과 CI 10건을 통과했다. |
| 소비자 | Concierge의 실패한 로그아웃과 다른 탭의 로그아웃 처리를 구분한다. 프런트엔드 시험 509건이 통과했다. 캐시 폐기와 재로그인, 권한에 따른 메뉴 갱신을 시험했다. Pinvi는 24시간이 지난 미발송 예약을 처리한다. Map의 Dagster 작업 반환 타입과 세 앱의 수정 결과를 재검토했다. |

[Manager #714](https://github.com/digitie/kor-travel-docker-manager/pull/714)는 a1ae470의 공유 데몬·웹서버 후보와 호환되는지 점검했다. 의존성 잠금 71건을 유지한 상태에서 Manager 351건, Common 228건, 로컬 gRPC 10건이 통과했다. 운영 전환은 별도다. Map·Pinvi의 시스템 로그는 전용 로그 권한을 설정하고 Map을 먼저 전환한다.

## 소비자별 확인

[최종 후보의 소비자별 회귀 시험과 적용 범위](ops-console-1.0-checks.md)에 권한 회수, 표본·캐시 폐기, 기능별 예외와 패키지 대조 결과를 정리했다. 아래 표는 이관 단계의 기록이다.

여섯 관리자 앱 모두 깨끗한 설치에서 타입 검사와 린트, React Doctor를 실행했다. 이 표의 시험은 대상별로 선택한 회귀 사례이며 저장소 전체 CI와 구분한다.

| Draft | 검증한 동작과 전환 조건 |
|---|---|
| [Geo #694](https://github.com/digitie/kor-travel-geo/pull/694) | 시스템 로그 원장 재개, 실패 조작의 역할 변경과 복구, 요청 ID 연결. 격리한 PostGIS 시험 70건이 통과했다. 기존 통계 타일과 비보안 HTTP의 선택 복사는 유지한다. |
| [Weather #380](https://github.com/digitie/kor-travel-weather/pull/380) | 호출 상세, 실시간 구독 거부와 복귀, 실패함 대상과 동작 제한. KOR_TRAVEL_WEATHER_OPS_ACTION_GRANTS를 생략하면 기존 관리자 권한을 유지하고 빈 값으로 명시하면 조작을 거부한다. |
| [Transport #408](https://github.com/digitie/kor-travel-transport/pull/408) | 실패함 서명과 권한, 로그 재개, 원천 장애를 확인했다. TRANSPORT_OPS_ACTION_GRANTS와 지표 수집 허용 설정을 확인한다. |
| [Map #1668](https://github.com/digitie/kor-travel-map/pull/1668) | 예약·실행과 실패 조작, 자원·로그 권한을 검사했다. 시스템 로그 전용 자격을 먼저 설정한다. |
| [Pinvi #894](https://github.com/digitie/pinvi/pull/894) | 관리자 화면 시험 55건과 Chromium 모의 API 시험 7건을 통과했다. 장기 중단 뒤 발송하지 못한 행의 만료와 진행 중인 예약 보호를 확인했다. 모바일과 웹이 같은 파일을 참조한다. |
| [Concierge #331](https://github.com/digitie/kor-travel-concierge/pull/331) | 기본 역할은 거부다. KTC_OPS_USER_ROLES로 명시한 사용자만 허용한다. 로그아웃 실패 시 잠금과 재시도, 제한된 메뉴와 커서 누락 시 재요청을 확인했다. |

차트가 없는 화면에 차트를 추가하지 않았다. 검색형 선택은 선택지 검색이 있는 곳에서 사용한다. Pinvi와 Concierge는 별도 OpenAPI 내보내기 스크립트 없이 실행 중인 앱 스키마를 시험한다. 단일 프로세스에는 다중 프로세스용 수집기를 연결하지 않는다. 이력 저장소와 Telegram 전송 주체를 바꾸지 않았으며 실제 메시지는 보내지 않았다.

## 대표 연결 경로

아래 경로는 각 소비자 저장소 기준이다. 모듈을 여러 곳에서 쓰면 한 곳을 예시로 든다. 경로는 실제 회귀 시험 결과와 함께 확인한다.


### Geo

- `error-recovery` → `kor-travel-geo-ui/lib/error-recovery.ts`
- `shared-fields` → `kor-travel-geo-ui/components/admin/SettingsPanel.tsx`
- `validation` → `src/kortravelgeo/api/responses.py`
- `health` → `src/kortravelgeo/api/routers/healthz.py`
- `pagination-bar` → `kor-travel-geo-ui/components/admin/ConsistencyPanel.tsx`
- `auth` → `src/kortravelgeo/api/security.py`
- `prometheus_http` → `src/kortravelgeo/infra/metrics.py`
- `openapi` → `scripts/export_openapi.py`
- `dagster_jobs` → `kor-travel-geo-dagster/src/kortravelgeo_dagster/recovery.py`
- `ops.action_handler` → `src/kortravelgeo/api/ops_console.py`
- `ops.resource_router` → `src/kortravelgeo/api/ops_rest.py`
- `ops.failure_actions` → `src/kortravelgeo/api/ops_rest.py`
- `ops.live` → `src/kortravelgeo/api/ops_bridge.py`

### Weather

- `error-recovery` → `packages/kor-travel-weather-admin/frontend/lib/error-recovery.ts`
- `shared-fields` → `packages/kor-travel-weather-admin/frontend/components/ui/form-field-shared.ts`
- `validation` → `packages/kor-travel-weather-api/src/kortravelweather_api/app.py`
- `health` → `packages/kor-travel-weather-api/src/kortravelweather_api/app.py`
- `pagination-bar` → `packages/kor-travel-weather-admin/frontend/components/pagination-bar.tsx`
- `chart-runtime` → `packages/kor-travel-weather-admin/frontend/components/evilcharts/ui/echarts-chart.tsx`
- `filter-combobox` → `packages/kor-travel-weather-admin/frontend/components/multi-filter-combobox.tsx`
- `auth` → `packages/kor-travel-weather-api/src/kortravelweather_api/auth.py`
- `prometheus_http` → `src/kortravelweather/metrics.py`
- `openapi` → `packages/kor-travel-weather-api/scripts/export_openapi.py`
- `dagster_jobs` → `packages/kor-travel-weather-dagster/src/kortravelweather_dagster/definitions.py`
- `ops.action_handler` → `packages/kor-travel-weather-api/src/kortravelweather_api/ops_live.py`
- `ops.resource_router` → `packages/kor-travel-weather-api/src/kortravelweather_api/ops_live.py`
- `ops.failure_actions` → `packages/kor-travel-weather-api/src/kortravelweather_api/ops_access.py`
- `ops.live` → `packages/kor-travel-weather-api/src/kortravelweather_api/ops_live.py`

### Transport

- `error-recovery` → `packages/kor-travel-transport-admin/frontend/lib/error-recovery.ts`
- `shared-fields` → `packages/kor-travel-transport-admin/frontend/components/ui/form-field-shared.ts`
- `validation` → `backend/app/main.py`
- `health` → `backend/app/main.py`
- `pagination-bar` → `packages/kor-travel-transport-admin/frontend/components/pagination-bar.tsx`
- `chart-runtime` → `frontend/src/components/evilcharts/ui/echarts-chart.tsx`
- `filter-combobox` → `packages/kor-travel-transport-admin/frontend/components/filter-combobox.tsx`
- `auth` → `backend/app/service_exports.py`
- `prometheus_http` → `backend/app/core/http_metrics.py`
- `openapi` → `scripts/export_openapi.py`
- `dagster_jobs` → `backend/app/dagster/definitions.py`
- `ops.action_handler` → `backend/app/core/ops_live.py`
- `ops.resource_router` → `backend/app/core/ops_live.py`
- `ops.failure_actions` → `backend/app/core/ops_actions.py`
- `ops.live` → `backend/app/core/ops_live.py`

### Map

- `error-recovery` → `packages/kor-travel-map-admin/frontend/src/lib/error-recovery.ts`
- `shared-fields` → `packages/kor-travel-map-admin/frontend/src/components/ui/form-field-shared.ts`
- `validation` → `packages/kor-travel-map-api/src/kortravelmap/api/app.py`
- `health` → `packages/kor-travel-map-api/src/kortravelmap/api/routers/ops.py`
- `pagination-bar` → `packages/kor-travel-map-admin/frontend/src/components/pagination-bar.tsx`
- `filter-combobox` → `packages/kor-travel-map-admin/frontend/src/components/multi-filter-combobox.tsx`
- `auth` → `packages/kor-travel-map-api/src/kortravelmap/api/auth.py`
- `prometheus_http` → `packages/kor-travel-map-api/src/kortravelmap/api/prometheus.py`
- `openapi` → `packages/kor-travel-map-api/scripts/export_openapi.py`
- `dagster_jobs` → `packages/kor-travel-map-dagster/src/kortravelmap/dagster/sensors.py`
- `ops.action_handler` → `packages/kor-travel-map-api/src/kortravelmap/api/ops_actions.py`
- `ops.resource_router` → `packages/kor-travel-map-api/src/kortravelmap/api/routers/ops_live.py`
- `ops.failure_actions` → `packages/kor-travel-map-api/src/kortravelmap/api/ops_actions.py`
- `ops.live` → `packages/kor-travel-map-api/src/kortravelmap/api/ops_bridge.py`

### Pinvi

- `error-recovery` → `apps/web/app/global-error.tsx`
- `shared-fields` → `apps/web/components/forms/FormField.tsx`
- `validation` → `apps/api/app/core/errors.py`
- `health` → `apps/api/app/api/v1/healthz.py`
- `pagination-bar` → `apps/web/components/admin/pagination-bar.tsx`
- `auth` → `apps/api/app/middleware/geofence.py`
- `prometheus_http` → `apps/api/app/middleware/prometheus.py`
- `dagster_jobs` → `apps/etl/pinvi/etl/run_tags.py`
- `ops.action_handler` → `apps/api/app/api/v1/admin/ops.py`
- `ops.resource_router` → `apps/api/app/api/v1/admin/ops.py`
- `ops.failure_actions` → `apps/api/app/services/ops_failures.py`
- `ops.live` → `apps/api/app/api/v1/admin/ops.py`

### Concierge

- `error-recovery` → `frontend/src/lib/error-recovery.ts`
- `shared-fields` → `frontend/src/components/SettingsPanel.tsx`
- `validation` → `backend/main.py`
- `health` → `backend/main.py`
- `pagination-bar` → `frontend/src/components/OpsDagster.tsx`
- `auth` → `backend/ktc/core/security.py`
- `prometheus_http` → `backend/main.py`
- `dagster_jobs` → `backend/ktc/dagster/runtime.py`
- `ops.action_handler` → `backend/ktc/api/ops_access.py`
- `ops.resource_router` → `backend/ktc/api/ops.py`
- `ops.failure_actions` → `backend/ktc/api/ops_reads.py`
- `ops.live` → `backend/ktc/api/ops.py`
