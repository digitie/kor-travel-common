# T-330 운영 콘솔 공용화 통합 검증 · Common #195

여섯 앱의 기존 기능에서 공용 코드 호출을 확인했다. **오프라인으로 실행한 권한 회수 관련 시험은 10건 모두 통과했다.** 나머지 항목은 소스·시험 경로·후보 파일을 대조했다. 아래에서 PR 검사와 운영 브라우저 결과를 구분했다.

대조 기준은 Common `ff120b4`, Geo `34ee07e`, Weather `e14dbcf`, Transport `06a19ad`, Map `97fc397`, Pinvi `858d05a`, Concierge `acfd040`, 공유 Dagster 호스트 Manager `f4674ae`다.

## 적용 범위와 예외

| T-330 | 소스에서 확인한 연결 |
|---|---|
| 01 오류 복구 · 02 필드 접근성 | 여섯 앱이 `error-recovery`와 `shared-fields`를 사용한다. Pinvi는 자체 오류 패널을 유지한다. |
| 03 공개 검증 오류 · 04 상태 진단 | 여섯 API가 `safe_validation_errors`와 공용 상태 검사 함수를 호출한다. 공개 문구와 응답 형식, 준비 상태 검사 대상은 앱별로 정한다. |
| 05 페이지 이동 | 여섯 앱이 목록별 커서·오프셋 방식에 맞춰 `pagination-bar`를 사용한다. |
| 06 차트 · 07 검색형 선택 | Weather·Transport는 차트 생명주기를, Transport·Map은 검색 선택의 키보드·포커스 처리를 공유한다. |
| 08 프록시·인증 · 09 HTTP 계측 | 여섯 앱이 `auth`와 `prometheus_http`를 사용한다. Weather·Pinvi는 다중 프로세스 수집을 적용하며 Transport는 수집 허용 설정이 필요하다. |
| 10 OpenAPI | Geo·Weather·Transport·Map은 공용 출력 도구를 사용한다. Pinvi·Concierge는 `app.openapi()`로 일부 스키마·경로를 검사하며 전체 고정본 비교는 적용하지 않는다. |
| 11 운영 콘솔 | 여섯 앱에 세션 경계, 권한별 조회·조작, 실행 이벤트, 로그 구독·재개, 호출 표·JSON·타임라인을 연결했다. 저장 페이지 커서와 실시간 원장 위치를 구분한다. Map은 자체 조작 검증을 유지한다. |

**Weather 07은 적용 제외다.** 전환 전 `git grep -l MultiFilterCombobox ab24dc72^ -- '*.ts' '*.tsx'` 결과는 `components/multi-filter-combobox.tsx` 정의 파일 하나였다. 대조 시점에도 화면 호출부가 없어 기존 미사용 기능으로 분류했다.

## 권한 회수와 화면 상태에 관한 시험 경로

다음은 각 저장소의 대표 시험 파일과 검사 내용이다. 화면에서 이전 정보가 사라지는지와 조회 캐시 자체가 비는지는 구분했다.

| 앱 | 서버 시험 | 화면 시험 |
|---|---|---|
| Geo | `test_ops_action_permissions.py:99` 재제출·조회·복구 | `ops-page-session.test.tsx:75` 다른 탭 로그아웃 후 표본·확인창 폐기 |
| Weather | `test_ops_action_access.py:73,332` 동일 키와 만료 처리 전 권한 검사 | `ops-console.spec.ts:498,814` 권한 수가 같아도 회수된 조작·상세·검색 폐기 |
| Transport | `test_ops_action_access.py:78,98` 회수·다른 사용자 차단 | `ops-navigation.test.tsx:196,224` 포커스 복귀·로그아웃 시 결과와 입력 폐기 |
| Map | `test_ops_actions.py:657,691` 허용 목록과 재제출·조회·복구 | `map-ops.test.tsx:89` 이전 캐시 폐기·403 재시도 차단, `live-hook.test.tsx:338` 재접속 중단 |
| Pinvi | `test_ops_action_access.py:86,163` 회수 후 재제출·만료 확정 차단 | `adminCommonShell.test.tsx:100` 역할 변경 시 검색 상태 폐기, `adminLogReader.test.ts:23` 404 시 표본 폐기 |
| Concierge | `test_ops_actions.py:237–290` 회수 후 복구 거부 | `OpsAccess.test.ts:151,162,291–305` 초안 제거·403 처리·운영 캐시 0건과 새 키 확인 |

여섯 앱의 브라우저 명세는 `expectInboundCall`과 `expectCallTimeline`으로 호출 상세와 연결을 검사한다. Map의 `e2e:list`는 명세 로드만 확인한다.

## 실행한 오프라인 시험

Common·Concierge 기존 시험과 별도 회귀 시험 `conc-revoke195.py`를 합해 **10건 통과**했다. 추가한 두 사례는 실제 Concierge 라우터와 Common 처리기를 사용하고 원장·Dagster 실행부는 모의 객체로 대체했다.

같은 사용자가 `run.reexecute`를 제출하고 동일 키로 재제출해 200을 받은 뒤 서버 역할만 변경했다. 두 경우 모두 다시 제출하면 403이었다. 실패 처리 권한만 남은 경우 조회·복구는 404였고, 조회자 역할만 남은 경우에는 모두 403이었다. 회수 뒤 원장 쓰기, Dagster 재실행, 외부 요청은 없었다. 추가 시험은 저장소 밖에서 실행했으며 정식 CI에는 포함되지 않았다.

## 후보 파일 대조

여섯 앱과 Manager의 프런트 패키지 23개 및 Manager의 Python wheel은 Common `ops-console-ui-1.0.0-catalog.md`의 SHA-256과 일치했다. 대조 당시 제작본 기록 10개 모두 `CANDIDATE_NOT_RELEASED`였다. 최종 발행·배포 여부는 이 검증 범위에서 제외했다.

## T-330 별도 공용화 확인표

Geo·Weather·Transport·Map·Pinvi·Concierge의 호출부와 시험 코드를 대조했다. 아래 표는 적용 범위와 회귀 시험의 검사 항목을 정리한다. 실제 운영에서 확인한 범위는 다음 절에 구분했다.

| 우선순위 | 항목 | 적용 범위와 확인 근거 |
|---|---|---|
| P1 | 호출 응답·페이지·공개 필드 | Geo·Map·Concierge는 `createOpsReaders`를 통해, Weather·Transport·Pinvi는 직접 `createOpsCallAdapter`를 사용한다. 공용 어댑터는 URL을 가리고 공개 열만 남긴다. `ops-call-adapter.test.ts`는 순환 커서·중복 행·잘못된 응답을 검사한다. Pinvi의 별도 Map 표는 `createOpsInboundReader`를 쓴다. |
| P1 | 로그 구독·복구·재개·필터 | 여섯 앱의 `OpsLogWorkspace`와 실시간 구독 경로에서 저장 페이지와 원장 재개 위치를 구분한다. `ops-live-client.test.ts`는 무응답 후 재개와 종료 중 늦은 하트비트의 영향을 검사한다. Map의 요청 ID 필터는 앱에서 지정한다. |
| P1 | 호출 표·JSON·타임라인 | 여섯 앱의 브라우저 명세에 390px과 데스크톱 폭이 모두 있다. `expectInboundCall`과 `expectCallTimeline`으로 공개 열, JSON 상세, 링크 목적지와 연결된 기록을 검사한다. |
| P1 | 제작본·무결성·안내 | `prepare_frontend_release.py`가 다운로드 출처와 해시를 확인하고 카탈로그·안내문을 준비한다. `test_prepare_frontend_release.py`는 실행 출처와 ZIP 일치, 안내문 재생성을 검사한다. 후보 파일 대조 결과는 위에 기록했다. |
| P2 | 조회 취소·재시도 | `ops-query.test.tsx`는 다시 시도하거나 조회 대상이 바뀔 때 기존 요청 취소와 이전 결과 제거를 검사한다. Map의 `resources-client.test.tsx`는 권한 회수 시 진행 중인 요청 취소를 다룬다. |
| P2 | 로그아웃·권한 변경 | 위 여섯 앱의 회귀 사례와 함께 `ops-session.test.tsx`에서 다른 탭의 로그아웃, 늦게 도착한 인증 응답 폐기, 역할 변경 후 재검증을 검사한다. |
| P2 | 실시간 재조회·갱신 시각 | `ops-live-hook.test.tsx`는 연속 이벤트를 묶을 때 마지막 수신 시각 반영과 세션 변경 시 예약 취소를 검사한다. Transport·Concierge는 `createOpsRefreshQueue`로 조회 중 들어온 갱신을 후속 조회 한 번으로 합친다. |
| P2 | 공유 패키지·별도 CI 참조 | Pinvi의 웹·모바일 공유 파일과 Transport의 두 사본을 대조했다. `test_update_frontend_artifacts.py`는 별도 Common 체크아웃 경로와 HEAD 검증문이 일치해야 참조를 바꾸고 여러 파일 갱신 실패 시 복원하는지 검사한다. |

## 운영에서 확인한 범위

- **Geo** — 로그 원장·커서와 구독, 타임라인, 모바일 화면, 로그아웃 후 이전 세션 거부를 확인했다. 연결은 코드 1000으로 종료됐고 중복 종료 호출과 종료 후 3.5초간 재연결은 없었다. 별도 점검에서 공개 응답의 `SameSite` 속성이 중복돼 Chromium이 앱의 `Strict` 대신 `Lax`로 저장했다. 프록시 정책 확인은 별도 과제다.
- **Weather** — 재검사에서 호출·로그 각각의 타임라인과 실시간 구독 응답·하트비트를 확인했다. 두 경우 모두 종료 요청 후 약 2초 만에 코드 1000으로 정상 종료됐고 클라이언트의 추가 종료 호출은 없었다.
- **Concierge** — 두 차례 재검사에서 세션, 실시간 구독과 정상 종료, Dagster·예약·실패·자원·로그 화면, 호출과 타임라인, 모바일 화면 및 로그아웃 점검이 통과했다.

## 소비자 병합과 검토

[weather #382](https://github.com/digitie/kor-travel-weather/pull/382) · [geo #696](https://github.com/digitie/kor-travel-geo/pull/696) · [concierge #334](https://github.com/digitie/kor-travel-concierge/pull/334) · [map #1668](https://github.com/digitie/kor-travel-map/pull/1668) · [transport #408](https://github.com/digitie/kor-travel-transport/pull/408) · [pinvi #897](https://github.com/digitie/pinvi/pull/897) · [manager #717](https://github.com/digitie/kor-travel-docker-manager/pull/717)

제품 변경과 배포 도구를 단계별로 두 명이 독립 검토했다. 첫 검토는 화면·세션·시험과 재시도 경계를, 두 번째 검토는 권한·배포·복구와 파일 무결성을 맡았다. 변경 후에는 지적된 경로를 다시 검토했다. Common #195 UI 시험 667건, CI 10건과 전체 범위 React Doctor 검사를 통과했다. [공식 제작 실행](https://github.com/digitie/kor-travel-common/actions/runs/49315139941)의 프런트 제작본을 로컬 제작본과 대조했다.

| 소비자 | 병합 커밋 | PR 성공 검사 수 |
|---|---|---:|
| Geo | `91971ba` | 8 |
| Weather | `e88ec2b` | 5 |
| Concierge | `3612277` | 4 |
| Transport | `8c3936c` | 11 |
| Map | `63504fa` | 10 |
| Pinvi | `5f12f00` | 23 |
| Manager | `342f65b` | 6 |

병합 커밋의 파일 트리와 검토한 PR의 트리가 일치했다. 성공 검사 수는 병합 후 다시 확인한 값이며 건너뛴 검사는 제외했다. Geo는 API·UI·코드 서버를 함께 교체했다. Weather와 Concierge는 UI만 교체했다. Concierge는 병합 커밋과 동일한 트리인 `acfd040`을 사용했다. 최초 실시간 화면 시험은 실패했고 이후 연속 2회 통과했다. 첫 실패 원인은 확정하지 못했다.

## Transport 전환과 권한 보완 시험

Transport `8c3936c`의 API·공개 웹·관리자 웹·코드 서버를 배포했다. DB 0067과 기존 자원 한도 및 Dagster 트리거 22개 복원을 확인했다. [운영 관리자 E2E](https://github.com/digitie/kor-travel-transport/actions/runs/49415384742)가 통과했다.

추가 브라우저 시험에서 로그인 뒤 화면 전환과 타임라인 검사가 간헐적으로 중단됐다. 진단을 추가한 두 번의 전체 시험에서 행의 요청 ID, 링크, 응답과 타임라인 화면이 일치했다. 로그 단독 시험 도구가 선택된 행의 자동 조회까지 차단해, 첫 행의 ID와 일치하는 조회만 허용하고 응답 ID도 검사했다. 도구의 격리 시험 70건과 운영 로그 시험을 통과했다. 전체·로그 경로 모두 외부 HTTP/2에서 구독 확인, 하트비트, 정상 종료 1000과 추가 종료 호출 0건을 확인했다.

Pinvi `5f12f00`의 실제 API 라우터와 격리한 인증·저장소를 사용한 추가 시험에서 관리자는 10개, 운영자는 9개 조작을 받았다. 동일 세션의 역할이 운영자로 바뀌면 강제 종료는 403, 해당 조작의 조회와 복구는 404였다. 일반 사용자와 CPO는 각각 다섯 경로가 404였고 로그아웃 후 이전 토큰은 401이었다. 이 추가 시험은 운영 계정을 사용하지 않았고 저장소 CI에는 포함하지 않았다.
## 공유 Dagster 호스트와 운영 일정

Odroid에 Manager `342f65b`와 공유 Dagster 이미지 `08c4cfb2131cd7ab`를 적용했다. 첫 설치 전 점검에서 진행 중인 수집을 감지해 중단했고 작업은 취소하지 않았다. Weather·Transport가 다음 실행을 예약하지 않도록 일시 정지하고 진행·대기 작업 0건을 확인한 뒤 전환했다. Geo를 포함한 57개 트리거와 설정을 대조했다. Weather의 원래 활성 27개와 Transport 22개를 복원하고 기존 비활성 및 기본값 사용 여부를 확인했다. 정지 중 지난 실행 시각의 보충은 확인하지 않았다.

공개 브라우저에서 로그인과 로그아웃 200, 이후 보호 API 401, 두 공유 역할과 상태 메시지 9건을 확인했다. 첫 브라우저 시험이 중단돼 쿠키를 추가 조사했다. 직접 응답은 Strict였고 공개 응답에는 Secure와 SameSite=Lax가 추가돼 Chromium이 Lax를 적용했다. 정확히 이 중복을 별도 결과로 분류했고 프록시 설정은 인계했다.

## Map과 Pinvi의 계약 검증

첫 전환 후 Map의 관리자 OpenAPI에서 HTTP 422 설명 네 곳이 Python 버전에 따라 달랐다. [Map #1669](https://github.com/digitie/kor-travel-map/pull/1669)의 검사 10건과 독립 검토 2건을 거친 병합본 `16d3683`을 적용했다. 승인된 두 번째 전환에서도 Pinvi `5f12f00` 이미지 세 개를 유지했다. 실제 Map 응답이 Pinvi M05 고정 계약과 일치했다. 양쪽 DB 식별값과 스키마 버전은 그대로였다. 표준 점검은 권한 동기화, 관리자 초기 설정 확인, 시험용 실행 취소를 포함했다.

각 전환 후 Map 67개 중 기존 활성 60개와 Pinvi 8개를 복원했다. 기존 비활성 상태도 대조했다. 이전부터 개별 CURRENT 표시에 Map은 absent, Pinvi는 drift가 남아 있었다. 전환 결과는 Manager가 확정한 두 앱의 묶음 기록, 실제 이미지 ID와 실행 결과로 확인했다. 개별 표시는 변경하지 않았다.

Map과 Pinvi 관리자 브라우저에서 개요·로그·실패·리소스·Dagster·스케줄·실행 상세와 서버 권한을 확인했다. Map의 첫 시험은 후속 요청에 브라우저 정보가 빠져 서버 대조 단계에서 중단됐다. 동일 세션의 User-Agent를 유지한 뒤 통과했다. Pinvi는 검사 도구에서 Next.js의 라우트 그룹 경로가 차단돼 첫 화면이 열리지 않았다. 해당 정적 파일 요청을 보완한 뒤 통과했다. 두 수정 모두 검사 도구에만 적용했다.

Pinvi 일반 계정은 권한과 리소스 조회 모두 404였다. 운영자 브라우저 시험은 NOT_RUN(제공된 제한 계정은 일반 사용자). 위 운영자 권한 시험은 격리 환경에서 수행했다. 계정과 권한은 변경하지 않았다.

## N150 Manager

파일 전송 직후 디스크 부하로 설치 준비가 중단됐다. 원본 파일과 해시를 다시 확인하고 준비를 마쳤다. 첫 배포도 설치 전에 중단됐다. 별도 사전 검사에서 디스크 사용률 93%만 기준을 넘었다. 사용하지 않는 시험용 의존성 캐시를 보존본과 재귀 비교해 동일한 9개를 정리했다. 사용률이 90%로 내려간 뒤 원래 검사가 실패·경고 없이 통과했다. 두 중단 시점 모두 기존 버전과 미설치 상태를 확인했다.

Manager `342f65b`와 공유 이미지 `08c4cfb2131cd7ab`를 적용하고 확정된 Map·Pinvi 실행을 다시 연결했다. 세 앱의 코드 서버와 기존 설정, 전체 트리거 78개를 대조했다. 별도 배포 검증과 외부 브라우저에서 UI·API와 공유 역할 두 개를 확인했다. 정적 파일 11개와 상태 메시지 14건을 받았다. 로그인과 로그아웃 200, 이후 보호 API 401을 확인했다. Odroid와 마찬가지로 공개 응답에 SameSite가 중복됐고 Chromium의 저장값은 Lax였다. 두 Manager와 Geo의 외부 프록시 변경은 별도 인계했다.

[Map 병합 후 CI](https://github.com/digitie/kor-travel-map/actions/runs/49424613905)도 PostGIS 통합 시험까지 통과했다. 네 패키지의 태그와 공개 파일은 이 PR을 병합한 뒤 [발행 절차](../../runbooks/release.md)에 따라 대조한다.
