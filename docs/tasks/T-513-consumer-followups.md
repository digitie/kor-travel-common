# T-513 소비자 적용 후속과 차기 패치 검증

- 상태: DONE
- 우선순위: P1
- Gate: 고정 입력 회귀 시험, 소비자별 확인, 독립 리뷰 두 건, CI
- 선행: 없음

## 이어받은 작업

[기존 16건의 공용화](../standards/consumer-decision-guide.md) 중 공용 코드 7건과 판단 가이드 6건은 #283에 병합했다. #284 제작본은 UI·tokens·toast 1.7.2 및 Python 1.9.1이다. 개별 적용 세 건과 공용화 이후의 실제 연결을 소비자 PR에서 확인한다. 이미 배포된 패키지를 다시 릴리스 대상으로 세지 않는다.

- [T-509](T-509-prometheus-alerts-map-transport-concierge.md) 앱별 수집 경로와 규칙을 실제 중앙 수집 및 평가와 구분해 기록한다.
- [T-510](T-510-container-base-image-uniformity.md) #285 이후 앱별 빌드와 동작 증거를 확인한다. 베이스 권고와 강제 검사를 구분한다.
- [T-511](T-511-admin-rail-tone-identity-contrast.md) 관리 메뉴별 색상 및 명암 대비 근거를 대조한다.
- [T-512](T-512-admin-settings-unification.md) 설정·점검·파일 관리의 실제 진입점, 권한, 미설정 응답을 확인한다.

## 차기 패치 후보

- 7개 앱의 채택 선언과 설정 검사에서 워크플로 문법에 따라 검사가 중단되는 사례를 재현하고, 다른 검사와 파싱 실패 차단을 유지한다.
- Map #1695의 분리 설치된 Playwright 타입에서 모바일 로그 상세 검증 결과를 재사용하는 시험을 추가한다. 기존 헬퍼 API의 호출자 호환성을 지킨다.
- 관리 화면 중계 함수의 경로 검증을 앱과 같은 기준으로 정리한다. Map과 Geo가 쓰는 ID 형식을 먼저 확인한다.
- UI·tokens·toast 1.7.3과 Python Common 1.9.2의 패치 후보를 함께 검증한다. 외부 API 라이브러리는 범위에서 제외한다.

## 완료 기준

수정 전 실패와 수정 후 성공, 앱별 미연결 근거, 남은 운영 검증을 구분한다. 후보와 발행본을 구분하고 저장소별 배포 상태를 과장하지 않는다.

## 소비자 연결과 검사

| 저장소 | 이번 적용 PR | 점검 항목 |
|---|---|---|
| Geo | [#714](https://github.com/digitie/kor-travel-geo/pull/714) | 로그·세션 변경, 역할 오류 집계, API 경보 |
| Map | [#1695](https://github.com/digitie/kor-travel-map/pull/1695) | 관리자 권한 재확인, 지도 표식 탐색, DB 풀 누락 |
| Pinvi | [#928](https://github.com/digitie/pinvi/pull/928) | 한글 검색, 여행 지도, 알림 원장, API 계약 |
| Transport | [#434](https://github.com/digitie/kor-travel-transport/pull/434) | 공용 요청 계측, 수집 예산과 진단, 키보드 탐색 |
| Weather | [#400](https://github.com/digitie/kor-travel-weather/pull/400) | 회수 미점검과 정체 판정, 지도 탐색, 신선도 |
| Concierge | [#354](https://github.com/digitie/kor-travel-concierge/pull/354) | 관리자 전용 API 계약, 큐 정체와 관측 누락 |
| Docker Manager | [#738](https://github.com/digitie/kor-travel-docker-manager/pull/738) | 조건부 전환, 입력 오류 보호와 중앙 수집 설정 검사 |

### 검사 재현

소비자 루트에서 고정한 Common의 `tools/consumer_adoption.py`를 Python 3.11 이상으로 실행한다. `--base`는 비교할 Git 커밋, `--repo`와 `--app`은 소비자 이름과 주 웹 앱 경로다. `--lock 종류 경로 범위`를 선언 순서대로 반복한다. 매니페스트에서 범위를 자동으로 복사하면 의도하지 않은 검사 누락을 발견할 수 없다.

`--palette 경로 모드 본문색 보조색 배경색`에는 CSS 변수의 앞 두 하이픈을 제외한 이름을 적는다. 모드는 light, both, theme 중 하나다. 직접 선언한 색만 지원한다. 브라우저의 실제 배경, 반투명, 고대비나 포커스는 별도 검증한다. `--ux 경로`를 앱별로 반복한다. 이전 UX 위반은 보고하고 변경 중 새로 도입한 위반은 차단한다.

색 정의 파일에 새 색을 더하려면 그 파일을 `--token-file 경로`로 따로 선언한다. `--palette`로도 넘긴, `--ux` 폴더 안의 파일만 받는다. 선언한 파일에서는 raw 색 규칙(P4b)만 빠지고 다른 규칙은 그대로 검사한다. 화면 규칙이 함께 든 `globals.css`는 선언하지 말고 색을 전용 파일로 나눈다. 선언하지 않으면 결과가 전과 같다. `tools/policy.py`로 검사하는 앱은 `policy.toml`의 `[adoption]`에 `token-file = ["경로"]`로 적는다. 이름의 앞뒤에 공백이 있으면 거절한다.

받아 와서 고치지 않는 외부 코드 폴더는 `--external 경로`(`policy.toml`에서는 `external = ["경로"]`)로 선언한다. `--ux` 폴더 안의 하위 폴더만 받는다. 그 위반은 앱의 것과 따로 세고 막지 않는다. 앱이 고친 코드가 섞였으면 선언하지 않는다.

문서에서 접힌 일지의 상대 경로와 Next.js 경로 그룹을 확인한다. 가림 검사는 새로 생긴 민감한 값을 출력하지 않는다. 의존성의 Python report는 예외 승인이 아니다. 워크플로 전체 점검에는 별도 `tools/check_versions.py --manifest`를 사용한다.

이 명령은 웹의 직접 의존성 UI와 tokens를 선언·lock·해석된 설치 버전까지 확인한다. 모바일의 `--tokens-only apps/mobile`과 시험 전용 `--tools-only tests`는 워크플로에서 명시한 범위에만 적용한다. 이 명령을 사용하는 앱은 고정한 Common의 정확한 버전에 맞춘다. 전체 버전 정책의 권장 버전을 다른 저장소의 강제 하한으로 변경하지 않는다.

## #288 관리자 설정의 공용 배치

관리자 설정을 감사할 때 화면 전체, 구역별 구성과 세션 처리를 따로 확인한다. 입력이나 응답 형식이 달라도 공용 구역을 사용할 수 있다. Pinvi의 여러 관리 경로와 Manager의 설정 모달도 대상에 포함한다. 사용자 화면과 권한 정책은 유지한다. [구역 계약](../../packages/ui/README.md)을 참고한다. 이 변경은 UI 1.7.3과 Python 1.9.2 통합 릴리스에 포함한다.

## 모바일 설정 구역 이동 버튼의 터치 크기

Concierge #354의 320px·390px 회귀 시험에서 구역 이동 버튼 네 개의 높이가 40px로 측정됐다. 앱의 44px 하한을 공용 버튼의 유틸리티가 덮었다. 좁은 화면에서는 최소 44px, 데스크톱에서는 기존 높이를 유지한다. 줄바꿈과 초점 이동도 함께 검증한다. UI 1.7.3의 발행 파일과 태그는 유지한다. 소비자의 임시 하한은 공용 수정본 채택과 동시에 제거한다.

## #290 소비자 적용 근거

[적용 결과와 전후 화면](../evidence/common-286/README.md)에서 7개 소비자 PR의 병합, 배포, PC·모바일 화면 확인 결과를 따로 집계한다. Manager는 두 대상이 모두 통과해야 앱 검증을 완료한 것으로 본다. 합성 화면은 배치와 화면 상태를 설명하는 예시다. 운영 권한이나 수집 결과는 별도 검증이 필요하다.

[배포 파일 5개의 제작 기록](../evidence/releases/ops-console-ui-1.7.3-catalog.md)은 UI·토큰·토스트 1.7.3과 Python 1.9.2에 해당한다. #289의 좁은 화면 버튼 수정은 이 버전 발행 이후에 병합했다.

## 1.9.0 다음 패치에서 할 일

- [x] **막힌 이유 `POLICY_DISABLED`의 문구:** (2026-12-25 [T-532](T-532-ui-1-13-py-1-15.md)에서 `TARGETED_POLICY_DISABLED`와 함께 넣음) `ops-status.ts`의 `OPS_DISABLED_REASON_LABELS`에 "갱신 정책이 꺼져 있습니다. 데이터셋 정책을 확인하세요."를 더한다. Map의 데이터셋 화면과 일정 화면이 함께 쓴다. Map API는 `TARGETED_POLICY_DISABLED`도 보내며 이 코드도 표에 없다. 어느 정책을 가리키는지 Map에서 확인하고 문구를 함께 정한다.
- [x] **Dagster의 `SUSPENDED` 실행:** (2026-12-25 [T-532](T-532-ui-1-13-py-1-15.md)에서 공용 코드에 넣음. 조회 조건에는 넣지 않고 받아 온 뒤 가른다. 조회용은 `ACTIVE_RUN_STATUSES`, 가르기용은 `UNFINISHED_RUN_STATUSES`다. 앱의 자체 목록은 T-532의 채택 목록에 있다. 옛 host로 하는 시험은 아직 하지 않았다) Dagster 1.13.35는 외부 작업을 기다리며 멈춘 실행을 `SUSPENDED`로 두고 끝나지 않은 상태로 센다. Common의 상태 목록에는 이 값이 없어 그런 실행이 "실행 중" 목록에서 빠진다. `dagster.yaml`의 `suspended_runs.enabled`를 켜야 생기고 기본값은 꺼짐이라 급하지 않다. **이 설정을 켜기 전에 끝낸다.** 2026-12-23에 코드와 배포된 패키지를 읽어 확인했고 실제 실행으로 재현하지는 않았다.
  - **분류 목록:** `dagster_diagnostics.ACTIVE_RUN_STATUSES`, `dagster.ACTIVE_STATUSES`, `dagster_ops`의 재실행 중복 확인과 취소 가능 목록, `address_dagster`의 중복 실행 확인, `ops.models.RunStatus`와 여기서 만든 UI 계약, UI의 `ops-run-detail.tsx`, `ops-run-events.ts`, `ops-status.ts`, `dagster-model.ts`, `address-refresh.tsx`를 함께 본다. 중복 확인에서 빠지면 멈춘 실행이 있는데 같은 작업을 또 시작할 수 있다.
  - **그대로 둘 것:** `ops.resource_snapshot`의 `active` 수. Dagster도 `SUSPENDED`를 실행 자리를 차지하지 않는 상태로 센다. `dagster_run_completion`의 시간 초과 기준은 멈춘 실행에 맞는지 따로 정한다.
  - **조회 조건:** Dagster 1.13.24의 GraphQL `RunStatus`에는 `SUSPENDED`가 없다. 조건에 넣어 보내면 조회 전체가 거절된다. 분류 목록과 조회 조건을 나누고, 조회 조건에는 host가 이 값을 알 때만 넣는다. 두 버전의 host로 시험한다.
  - **앱:** Geo, Transport, forest는 `ACTIVE_RUN_STATUSES`를, Concierge의 일부는 `ACTIVE_STATUSES`를 가져다 쓴다. PinVi, Weather, Map과 Concierge의 운영 조회에는 자체 목록이 있어 따로 고친다. Manager는 `dagster_diagnostics.py`의 사본과 자체 목록을 둘 다 쓰므로 새 사본을 받고 자체 목록도 고친다. Manager의 할 일은 [`docs/tasks.md`](https://github.com/digitie/kor-travel-docker-manager/blob/main/docs/tasks.md)의 `T-DAGSTER-SUSPENDED-20261223`이다([#778](https://github.com/digitie/kor-travel-docker-manager/pull/778)). Geo처럼 모르는 상태를 `NOT_STARTED`로 바꾸는 곳은 멈춘 실행을 "대기"로 보인다.
- [x] **cryptography 51 이음 기준 지우기:** 앱이 다음 버전 PR에서 고정을 main의 커밋으로 옮기면 지운다. `bridge/py-1.11-crypto-51`은 forest, `bridge/py-1.11-crypto-51-ui-1.7.4`는 Transport와 Geo, `bridge/crypto-51-py-1.10`은 PinVi를 본다. 해당 앱의 main과 열린 PR에 그 커밋이 남아 있지 않은 것을 확인한 뒤 브랜치와 태그를 함께 지운다. 먼저 지우면 앱의 CI가 기준을 내려받지 못한다. 커밋은 [작업 기록](../journal.md)에 있다.
- 2026-12-30 [T-227](T-227-back-dismiss-detail-sheet.md)에서 아래 두 건의 반복 시험을 추가했다. 세 엔진에서 재현되지 않았으며 실제 브라우저 도구 막대와 복원 지연이 겹치는 상황은 남았다.
- [x] **쓰던 내용이 있는 창.** [세 엔진 시험](T-227-back-dismiss-detail-sheet.md)에서 확인 창 직후 30·180ms 뒤에도 입력을 보존하고 다시 확인한다.
- [x] **창을 닫은 직후의 뒤로 가기**. [T-227](T-227-back-dismiss-detail-sheet.md)에서 이동을 지연해 아래 창이 남는 실패를 재현하고 앱의 뒤로 가기를 기록 정리와 복원 뒤에 실행했다. 엔진이 전달하지 않은 물리 입력은 측정 범위 밖이다.
- [x] **서버 중계의 경로 검증**. 2026-12-30 Map UUID, Geo 콜론 구분 ID, 한글과 공백을 대조했다. 경로를 한 번 풀고도 다시 해석할 수 있는 `%HH`가 남거나 유니코드가 깨진 요청은 기존의 거절 응답으로 통일했다. 수정 전 6개 실패, 수정 후 관리자 중계 시험 45개 통과.
- [x] **Tailwind 설정 파일:** PinVi, Geo, Concierge의 CSS를 `@config`에서 `@theme`으로 옮기고 `tailwind.config`를 지웠다([T-421](T-421-pinvi-admin-tokens.md), [T-441](T-441-geo-theme-unify-tokens.md), [T-453](T-453-concierge-theme-tokens.md)에서 옮김). 옮기기 전과 후의 화면이 같아야 한다.

## 2026-12-30 추가 확인 (PR #377)

닫기 직후의 기록 이동은 Chromium 자동 시험에서 통과했으나 Firefox·WebKit에서 빠른 이동을 합치는 동작이 남아 있다. 이전 브랜치와 태그는 앱의 main과 열린 PR 참조를 함께 대조하기 전까지 유지한다.

## 2026-12-30 스타일 전환 대조

[Pinvi #1003](https://github.com/digitie/pinvi/pull/1003), [Geo #745](https://github.com/digitie/kor-travel-geo/pull/745), [Concierge #381](https://github.com/digitie/kor-travel-concierge/pull/381)에서 추적 CSS의 @config와 tailwind.config 파일은 각각 0개이고 세 앱의 globals.css에 @theme 선언이 있다. 세 PR의 빌드가 성공했다. 과거 이음 참조는 지우지 않았다.

## 2026-12-30 패치 후속 범위

저장하지 않은 입력과 닫기 직후의 앱 뒤로 가기 두 건은 공용 코드와 세 엔진 회귀 시험으로 반영했다. iPhone 실기기 검증은 사용자 지시로 제외했고 7일 관측은 별도 후속이다.

2026-12-30 임시 호환 참조를 정리했다. 8개 앱의 main과 당시 열린 PR 11개에서 세 커밋과 브랜치·태그 이름을 검사했다. 과거 기록과 배포 파일을 제외한 소스·설정에 참조가 없었다. 삭제 직전에 각 main SHA와 열린 PR 목록 및 SHA를 다시 대조했다. 사용자 승인 후 위 임시 브랜치 3개와 태그 3개를 한 번에 삭제하고 원격에서 사라졌음을 확인했다. 원본 커밋은 로컬에 보존했다. 정식 릴리스 태그에는 손대지 않았다.
