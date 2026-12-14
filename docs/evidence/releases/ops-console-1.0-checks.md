# T-330 운영 콘솔 공용화 통합 검증 · Common #195

여섯 앱의 기존 기능에서 공용 코드 호출을 확인했다. **오프라인으로 실행한 권한 회수 관련 시험은 10건 모두 통과했다.** 나머지 항목은 소스·시험 경로·후보 파일을 대조했다. CI와 운영 환경 결과는 별도 보고 범위다.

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
