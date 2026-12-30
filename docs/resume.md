## 2026-12-30 — CI 병렬화 병합

[검증 기준과 측정 결과](tasks/T-518-ci-speed-and-uniformity.md)를 대조했다. 전체 저장소의 소요 시간 목표는 아직 충족하지 않는다. 서비스별 배포는 [적용 기록](evidence/releases/common-1181-adoption.md)에서 추적한다.

## 2026-12-30 — 관리자와 네 소비 앱의 교체

[#384의 적용 기록](evidence/releases/common-1181-adoption.md)에서 21건의 채택을 추적한다. 두 Manager의 관리 화면, n150 공용 Dagster, Concierge·Forest·Map·PinVi를 교체했다. [T-227](tasks/T-227-back-dismiss-detail-sheet.md)의 세 엔진 시험과 PinVi 채택을 확인했다. Odroid 공용 호스트와 Geo·Weather·Transport의 운영 확인, CI 시간 비교와 최종 발행이 남았다.

## 2026-12-30 — UI 1.18.1과 Python 1.19.1 후보 고정

[#382](https://github.com/digitie/kor-travel-common/pull/382) 병합본의 [화면 패키지](evidence/releases/ops-console-ui-1.18.1-catalog.md)와 [Python 패키지](evidence/releases/py-1.19.1.md)를 별도 빌드와 대조했다. 앱마다 이번 정책 고정 커밋과 제작 커밋을 구분한다.

## 2026-12-30 — UX 추가 행 검사와 채택 확인

[T-533](tasks/T-533-next-ui-py.md)의 W1~W6을 8개 앱에 대조한다. 글자 크기, 코드 입력, 대체 초점, 안전 영역과 버튼 대기 상태의 실제 위반과 오탐을 구분한다.

## 2026-12-30 — UI 1.18.1과 Python 1.19.1 후보 고정

[#378](https://github.com/digitie/kor-travel-common/pull/378) 병합본의 [화면 패키지](evidence/releases/ops-console-ui-1.18.1-catalog.md)와 [Python 패키지](evidence/releases/py-1.19.1.md)를 별도 빌드와 대조했다. 앱마다 이번 정책 고정 커밋과 제작 커밋을 구분한다.

## 2026-12-30 — 8개 앱 병합과 Common UI 1.18.0, Python 1.19.0 발행

[앱별 커밋과 시험 결과](evidence/releases/common-118-consumers.md)를 확인했다. 패키지 제작 커밋은 `87faca4454f0f3561c6d56c869acbaf27477e60c`, 정책과 카탈로그는 `27b878aba72911037e67d093e4f17a7f1b2ff7be`다. [Forest 검사 승격](reviews/adversarial/2026-12-30-forest-gate.md)은 후속 채택부터 적용한다.

다음에는 Forest의 새 정책 채택 로그에서 Python 잠금의 fail 모드를 확인하고, [남은 작업](tasks.md)의 운영 전환과 실기기 확인을 별도로 기록한다.

## 2026-12-30 — UI 1.18.0과 Python 1.19.0 후보 고정

[#372](https://github.com/digitie/kor-travel-common/pull/372) 병합본의 [화면 패키지](evidence/releases/ops-console-ui-1.18.0-catalog.md)와 [Python 패키지](evidence/releases/py-1.19.0.md)를 별도 빌드와 대조했다. 앱마다 이번 정책 고정 커밋과 제작 커밋을 구분한다. [통합 지도](integration-map.md)에 12월 30일 전환과 [기존 명령](standards/frontend-libraries.md)을 안내했다. Geo와 Concierge에 발행 예정일을 알렸다.

## 2026-12-30 — 공용화 후속 통합

[#372](https://github.com/digitie/kor-travel-common/pull/372)는 이전 후보와 외부 키 변경 전파, [수집 정체 경보](evidence/stall-alert-range.md), [지도 브라우저 시험](evidence/map-marker-browser.md)을 통합한다. 화면 패키지 1.18.0과 Python 1.19.0이 발행 후보다. 앱별 적용과 정식 발행은 [T-536](tasks/T-536-shared-contracts.md)에서 확인한다.

## 2026-12-30 — 공개 장소 정보와 화면·운영 검사

[Common #371](https://github.com/digitie/kor-travel-common/pull/371)은 UI·tokens·toast 1.17.0과 Python 1.18.0의 소스 후보다. [적용 범위](tasks/T-536-shared-contracts.md)와 [검토 결과](reviews/adversarial/2026-12-30-common-371.md)를 따른다. main 제작본의 해시를 대조하고 별도 카탈로그 변경을 병합하기 전에는 앱의 최종 배포 파일로 사용하지 않는다.

Ubuntu-26.04 WSL2, Node 26.15.1, npm 12.2.3, Python 3.14에서 검사했다. [재평가](plan/deferred-items-reevaluation.md)는 추적 파일을 대조했다. 이전 설치본의 우회 횟수, 실제 기기 및 새 운영 배포는 NOT_RUN이다. 배포 전에는 Manager와 Transport의 센서 정지·복귀 절차를 함께 검증한다.

## 2026-12-30 — 작업 원장 재검증 (#372)

회수 커서 호환과 중앙 경보를 확인했다. Forest 등록 뒤 다른 일곱 앱의 등록 전후 비교는 미확인이다. UI 1.16 별도 배포는 1.17 후보로 통합했다. [소비 앱 검증 기록](evidence/releases/common-117-consumers.md)에 시험과 미확인 범위를 구분했다. 열린 작업과 완료 작업의 합계는 자동으로 대조한다.

## 2026-12-26 — UI 1.16.0 후보 카탈로그

[#366](https://github.com/digitie/kor-travel-common/pull/366)의 병합 커밋에서 CI가 만든 세 패키지를 독립 빌드와 비교했다. [제작 기록](evidence/releases/ops-console-ui-1.16.0-catalog.md)에 입력과 검증 결과를 남겼다. 앱은 카탈로그 병합 커밋에 정책을 고정하고 Python 1.17.0을 유지한다. 정식 발행은 앱 검증과 배포 뒤에 한다.

## 2026-12-26 — UI 1.16.0 검증

[#366](https://github.com/digitie/kor-travel-common/pull/366)에서 동작 이력의 초점 복귀와 요청자별 진행 상태, 지도 요약의 키보드 이동을 고쳤다. [시험 결과와 남은 확인](tasks/T-535-next-ui.md#evidence)을 기록했다. [A와 B가 수정본 `a1201ded`를 승인했다](reviews/adversarial/2026-12-26-ui-1160-366-02.md). 병합 전 최종 CI를 확인한다. 아직 발행하지 않았다.

## 2026-12-26 — UI 1.15.1과 Python 1.17.0 정식 발행

여덟 앱의 배포와 [채택 기록](https://github.com/digitie/kor-travel-common/pull/368)을 확인하고 [화면 패키지 세 개](evidence/releases/ops-console-ui-1.15.1-catalog.md#발행)와 [Python](evidence/releases/py-1.17.0.md#발행)을 발행했다. 공개 파일 다섯 개를 다시 받아 제작본과 바이트 단위로 비교했고 각 태그가 제작 커밋을 가리키는지 확인했다. 다음 화면 작업은 [#366](https://github.com/digitie/kor-travel-common/pull/366)에서 이어간다.

## 2026-12-26 — UI 1.15.1과 Python 1.17.0 채택 시험

여덟 앱의 채택 PR이 모두 병합됐다. [검사 결과](evidence/releases/ops-console-ui-1.15.1-catalog.md#발행-전-시험)를 기록했다. 정식 발행은 배포 확인 뒤에 진행한다.

## 2026-12-26 — Codex 인계

배포를 1순위로 이어받는다. 순서와 남은 일은 [인계 문서](runbooks/codex-handoff-2026-12-26.md)에 있다.

## 2026-12-26 — UI·tokens·toast 1.15.1과 Python 1.17.0 후보

[#360](https://github.com/digitie/kor-travel-common/pull/360)과 [#363](https://github.com/digitie/kor-travel-common/pull/363)으로 만들었다([T-534](tasks/T-534-next-ui-py.md)). [UI 1.15.1](evidence/releases/ops-console-ui-1.15.1-catalog.md)과 [Python 1.17.0](evidence/releases/py-1.17.0.md) 후보의 제작본을 확인했다. 1.15.0은 발행하지 않는다. 다음은 여덟 앱의 채택 PR에서 시험하는 것이다. 태그와 Release는 없다. 그다음 버전 UI·tokens·toast 1.16.0은 [T-535](tasks/T-535-next-ui.md)에서 만들고 있다.

## 2026-12-26 — UI·tokens·toast 1.14.0과 Python 1.16.0 발행

여덟 앱의 시험과 운영 배포를 마치고 제작 커밋 `5c0c9b51655e`에 태그 네 개를 달아 Release를 만들었다. 공개한 파일을 다시 받아 대조한 결과는 [UI](evidence/releases/ops-console-ui-1.14.0-catalog.md#발행)와 [Python](evidence/releases/py-1.16.0.md#발행) 제작 기록에 있다. 다음은 [T-533](tasks/T-533-next-ui-py.md)에 남은 배포 뒤 측정이고, 그 뒤 [T-534](tasks/T-534-next-ui-py.md)로 다음 버전을 만든다.

## 2026-12-25 — UI·tokens·toast 1.14.0과 Python 1.16.0 후보

[#351](https://github.com/digitie/kor-travel-common/pull/351)과 [#353](https://github.com/digitie/kor-travel-common/pull/353)으로 만들었다([T-533](tasks/T-533-next-ui-py.md)). [UI 1.14.0](evidence/releases/ops-console-ui-1.14.0-catalog.md)과 [Python 1.16.0](evidence/releases/py-1.16.0.md) 후보의 제작본을 확인했다. 다음은 여덟 앱의 채택 PR에서 시험하는 것이다. 태그와 Release는 없다.

## 2026-12-25 — UI·tokens·toast 1.13.1과 Python 1.15.0 발행

여덟 앱의 시험과 운영 배포를 마치고 Release를 만들었다. 공개한 파일을 다시 받아 대조한 결과는 [UI](evidence/releases/ops-console-ui-1.13.1-catalog.md#발행)와 [Python](evidence/releases/py-1.15.0.md#발행) 제작 기록에 있다.

## 2026-12-25 — OpenAPI 예외와 앱별 위반 수

[대조 결과](reports/2026-12-25-openapi-exceptions-and-gates.md)를 적었다. forest부터 한 단계씩 승격한다([T-502](tasks/T-502-gate-promotion-enforce-fail.md)). 앱별 할 일은 [T-506](tasks/T-506-quarterly-drift-audit.md)에 있다.

## 2026-12-25 — UI 1.13.0과 Python 1.15.0 준비

[#341](https://github.com/digitie/kor-travel-common/pull/341)에서 만들었다([T-532](tasks/T-532-ui-1-13-py-1-15.md)). 서버와 화면 항목을 구현하고 버전을 올렸다. 열린 할 일을 대조해 99개를 닫았다([원장](tasks.md)). 전체 시험과 독립 리뷰를 마치고 병합해 [후보 카탈로그](evidence/releases/ops-console-ui-1.13.0-catalog.md)를 만들었다. 다음은 앱의 채택 PR에서 시험하는 것이다. 첫 채택은 transport #480이다. 태그와 Release는 없다. 시트 밀기를 고친 UI 1.13.1의 [후보 카탈로그](evidence/releases/ops-console-ui-1.13.1-catalog.md)도 만들었다. Python은 1.15.0 그대로다.

## 2026-12-25 — UI·tokens·toast 1.12.1과 Python 1.14.1 발행 준비

여덟 앱의 시험과 운영 배포가 끝났다. 제작 커밋 `2580ed42f08d`에 태그 네 개를 달아 Release를 만들었다. 공개한 파일을 다시 받아 대조한 결과는 [UI](evidence/releases/ops-console-ui-1.12.1-catalog.md)와 [Python](evidence/releases/py-1.14.1.md) 제작 기록에 있다. 이어서 [#341](https://github.com/digitie/kor-travel-common/pull/341)로 UI 1.13.0과 Python 1.15.0을 만들었다.

## 2026-12-25 — UI·tokens·toast 1.12.1과 Python 1.14.1

1.12.0과 1.14.0 후보는 발행하지 않는다. 겹침 계산의 속도와 터치 화면의 높이, 숫자 요약의 배치를 [#339](https://github.com/digitie/kor-travel-common/pull/339)로 고치고([T-531](tasks/T-531-ui-1-12-py-1-14.md)) [후보 카탈로그](evidence/releases/ops-console-ui-1.12.1-catalog.md)를 만들었다. 다음은 앱의 채택 PR에서 시험하는 것이다. 태그와 Release는 없다.

## 2026-12-25 — UI·tokens·toast 1.12.0과 Python 1.14.0 후보

로그인 색, 메뉴, 수집과 운영 화면의 고칠 점을 [#337](https://github.com/digitie/kor-travel-common/pull/337)로 병합하고([T-531](tasks/T-531-ui-1-12-py-1-14.md)) [후보 카탈로그](evidence/releases/ops-console-ui-1.12.0-catalog.md)를 만들었다. 다음은 앱의 채택 PR에서 시험하는 것이다. 태그와 Release는 없다.

## 2026-12-24 — UI·tokens·toast 1.11.1과 Python 1.13.1 발행 준비

앱 시험이 끝났다. 다음은 제작 커밋 `153f356090cc`에 태그 네 개를 달아 Release를 만드는 것이다. 공개한 파일을 다시 받아 대조한 결과는 [UI](evidence/releases/ops-console-ui-1.11.1-catalog.md)와 [Python](evidence/releases/py-1.13.1.md) 제작 기록에 적는다. 그 뒤 [#336](https://github.com/digitie/kor-travel-common/pull/336)을 병합해 UI 1.12.0 후보를 만든다.

## 2026-12-24 — UI·tokens·toast 1.11.1과 Python 1.13.1 구현

1.11.0과 1.13.0 후보를 앱에 넣어 보며 찾은 고칠 점을 [#332](https://github.com/digitie/kor-travel-common/pull/332)에 모았다([T-526](tasks/T-526-ui-1-11-py-1-13.md)). 앞의 두 후보는 발행하지 않는다. [후보 카탈로그](evidence/releases/ops-console-ui-1.11.1-catalog.md)도 만들었다. 다음은 앱이 핀을 바꾼 최종 head에서 전체 시험을 한 번 돌리는 것이다. 태그와 Release는 없다.

## 2026-12-24 — UI·tokens·toast 1.11.0과 Python 1.13.0 구현

겹침 빈도([T-527](tasks/T-527-overlap-forecast.md))와 감지기로 도는 수집([T-528](tasks/T-528-sensor-collections.md)), 앱 채택에서 나온 고칠 점을 [T-526](tasks/T-526-ui-1-11-py-1-13.md)으로 묶어 구현했다. 독립 리뷰 두 건을 마치고 #329로 병합했다. [후보 카탈로그](evidence/releases/ops-console-ui-1.11.0-catalog.md)도 만들었다. 다음은 앱의 채택 PR에서 시험하는 것이다. common을 고칠 일이 나오면 새 커밋에서 묶음과 카탈로그를 다시 만든다. 태그와 Release는 없다.

## 2026-12-24 — UI·tokens·toast 1.10.0과 Python 1.12.0 발행 기록

[UI·tokens·toast 1.10.0](evidence/releases/ops-console-ui-1.10.0-catalog.md)과 [Python 1.12.0](evidence/releases/py-1.12.0.md)을 발행하고 공개한 파일까지 대조했다. 다음은 앱의 채택 PR을 병합하고 앱마다 배포하는 것이다. 운영 서버에서는 아직 확인하지 않았다(NOT_RUN).

## 2026-12-23 — 우리 API를 부르는 키의 확인 공용화

공용 코드와 화면을 만들었다([T-524](tasks/T-524-service-tokens.md)). 수집 화면 PR과 같은 버전에 들어간다. 다음은 [채택 안내](runbooks/api-callers.md)의 앱별 표대로 앱 PR을 만드는 것이다. 외부에 실제로 여는 일은 소유자가 따로 정한다.

## 2026-12-23 — UI·tokens·toast 1.10.0과 Python 1.12.0 후보

버전을 올렸고 태그와 Release는 아직 없다. 여러 관리자 계정([T-523](tasks/T-523-admin-accounts.md))까지 이 버전에 들어간다. 앱은 main의 후보 커밋으로 시험하고 PinVi 관리자 로그인에 먼저 적용한다. 발행은 그 뒤에 한다. 앱이 할 일은 [CHANGELOG](../CHANGELOG.md)의 맨 앞에 있다. 기능은 앱마다 따로 채택할 수 있다.

## 2026-12-23 — 관리 화면 로그인 공용화

공용 로그인 코드와 규칙을 만들었다([T-224](tasks/T-224-ui-admin-server-session.md), [관리자 표준 §4](standards/admin-console.md#4-로그인)). 다음은 앱마다 새 UI 버전을 적용하는 PR에서 로컬 로그인 코드를 지우는 것이다. 접속자 주소 설정의 이름은 [T-517](tasks/T-517-admin-port-access.md)에 있다. PinVi는 관리자 계정을 일반 사용자와 나누면서 함께 옮긴다.

## 2026-12-23 — 정기 수집 간격과 시각 조사

[보고서](reports/2026-12-23-collection-schedule.md)와 [T-521](tasks/T-521-collection-schedule-spread.md)에 앱 7개의 정기 작업 시각과 추천안을 정리했고, 소유자가 모두 승인했다. 다음은 적용이다. transport 네 개는 운영에 먼저 넣고 코드는 다음 common 릴리스 때 맞춘다. Map은 1월 4일에 시작하는 인허가 적재가 끝난 뒤 1월 18일 전에 배포한다. 적용 7일 뒤 다시 잰다.

## 2026-12-23 — 외부 API 키 암호화 저장의 공용화

[T-520](tasks/T-520-provider-key-store.md)의 공용 모듈과 화면을 만들었다. 이 변경은 수집 주기 설정(T-522)의 PR에 합쳐 리뷰와 시험을 한 번에 받는다. 앱에서 먼저 시험하고 발행한 뒤 forest부터 [채택 안내](runbooks/provider-keys-adoption.md)대로 옮긴다.

## 2026-12-23 — UI·tokens·toast 1.9.0과 Python 1.11.0 발행

[UI 1.9.0](evidence/releases/ops-console-ui-1.9.0-catalog.md#발행)과 [Python 1.11.0](evidence/releases/py-1.11.0.md#발행)의 태그와 Release를 만들고 다시 받은 파일 다섯 개를 대조했다. forest 시험 PR은 병합한 카탈로그 기준으로 CI가 모두 통과해 닫았다. 다음은 앱별 채택 PR이다. 정책 기준은 `f3b9e53da14be41145b34eaf7c8bf2f93b0ea8e1`이며, 앱의 code server보다 공용 Dagster host를 먼저 올린다.

## 2026-12-23 — UI·tokens·toast 1.9.0과 Python 1.11.0 제작본 확인

[UI 1.9.0](evidence/releases/ops-console-ui-1.9.0-catalog.md)과 [Python 1.11.0](evidence/releases/py-1.11.0.md)의 카탈로그와 Python 핀을 갱신했다. 다음은 forest 시험 PR에서 공용 정책 검사가 통과하는지 확인하는 것이고, 그 뒤 제작 커밋에 태그와 Release를 만든다. 앱은 공용 Dagster host를 1.13.35로 올린 뒤 하나씩 적용한다.

## 2026-12-23 — UI·tokens·toast 1.8.1 발행

[1.8.1을 발행하고 다시 받아 대조했다](evidence/releases/ops-console-ui-1.8.1-catalog.md#발행). 1.8.0은 건너뛰었다. 다음은 PinVi와 forest의 병합, Weather·Geo·Map·Concierge·Transport·Manager의 적용이다.

## 2026-12-23 — UI·tokens·toast 1.8.1 제작본 확인

[1.8.1 제작 기록](evidence/releases/ops-console-ui-1.8.1-catalog.md)에 파일 세 개를 별도 빌드와 대조한 결과를 남기고 카탈로그를 갱신했다. 다음은 PinVi에서의 시험이며, 통과하면 제작 커밋에 태그와 Release를 만든다. 다른 앱은 이 카탈로그로 1.8.1을 적용한다.

## 2026-12-22 — 공용 의존성 기준 최신화와 Python 3.12 통일

npm과 Python 기준을 최신으로 올리고 Python을 3.12로 맞췄다(UI·tokens·toast 1.9.0, Python 1.11.0 후보). 남긴 항목은 [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md)에 있다. 다음은 독립 리뷰와 병합, 배포 파일 제작과 카탈로그 갱신, 공유 Dagster host 1.13.35, 그다음 앱마다 PR 하나로 반영하는 일이다.

## 2026-12-22 — UI·tokens·toast 1.8.1 준비

루트가 없는 앱에서 뒤로 가기가 창을 닫지 못하던 결함을 고치고([T-227](tasks/T-227-back-dismiss-detail-sheet.md)) forest 관리 메뉴를 숲 초록으로 바꿨다([T-515](tasks/T-515-forest-consumer.md)). 다음은 독립 리뷰 두 건, 병합, 배포 파일 제작과 카탈로그 갱신이다. 1.8.0은 PinVi와 forest만 쓰고 Weather·Geo·Map·Concierge·Transport·Manager는 1.8.1부터 올린다. 1.8.1 태그와 Release는 PinVi 시험이 통과한 뒤 만든다.

## 2026-12-22 — 앱의 정책 검사 묶음과 필수 검사 gate

공용 부분을 만들었다. common PR은 `gate`로 모았다. 다음은 앱에 [gate](runbooks/ci-gate.md)를 하나씩 넣는 것이다. policy는 Python 1.11.0 발행 뒤 의존성 기준을 맞추는 PR에서 켠다.

## 2026-12-22 — 프로젝트별 CI 시간과 구성 조사

[보고서](reports/2026-12-22-ci-survey.md)와 [T-518](tasks/T-518-ci-speed-and-uniformity.md)에 측정값과 개선 순서를 정리했다. Python 3.12 통일은 끝났다. 다음은 정책 검사를 job 하나로 묶는 재사용 workflow를 만드는 것이다. 필수 검사는 `gate` 하나로 정했다([ADR-027](adr/027-single-gate-required-check.md)).

## 2026-12-22 — UI·tokens·toast 1.8.0 제작본 확인

[1.8.0 제작 기록](evidence/releases/ops-console-ui-1.8.0-catalog.md)에 파일 세 개를 별도 빌드와 대조한 결과를 남기고 카탈로그를 갱신했다. 다음은 PinVi 적용 PR에서의 시험이며, 통과하면 제작 커밋에 태그와 Release를 만든다.

## 2026-12-22 — UI·tokens·toast 1.7.4 발행과 1.8.0 준비

1.7.4를 [발행하고 다시 받아 대조했다](evidence/releases/ops-console-ui-1.7.4-catalog.md#발행). 버전 표기를 1.8.0으로 올리고 1.x의 파괴 변경 규칙을 [ADR-026](adr/026-breaking-changes-ship-as-minor-in-1x.md)으로 정했다. 1.8.0은 아직 발행하지 않았다. 다음은 병합본으로 배포 파일 제작·대조와 카탈로그 갱신, PinVi 적용 PR에서의 시험, 태그와 Release다.

## 2026-12-22 — UI·토큰·토스트 1.7.4 제작본 확인

[1.7.4 제작 기록](evidence/releases/ops-console-ui-1.7.4-catalog.md)에 파일 세 개를 독립 빌드와 대조한 결과를 남기고 카탈로그를 갱신했다. 다음은 카탈로그 병합, 발행 후 원격 검증, 앱별 Next.js 16.5.3 적용이다. `mcp >=2` 차단 해제는 [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md)의 다음 기준 갱신에서 처리한다.

## 2026-12-22 — Next.js 16.5.3 보안 기준

Next.js 공지의 취약점 8건이 16.5.2에서 고쳐져 기준을 16.5.3으로 올렸다. 정기 Dependabot PR을 끄는 결정과 다음에 볼 버전은 [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md)에 기록했다. 다음은 병합본으로 UI·tokens·toast 1.7.4 배포 파일을 제작·대조하고 카탈로그를 갱신한 뒤, 앱마다 PR 하나로 반영하는 일이다.

## 2026-12-22 — #295 뒤로 가기, 지도 상세 틀, forest 등록

[T-227](tasks/T-227-back-dismiss-detail-sheet.md)의 훅과 상세 틀, [T-515](tasks/T-515-forest-consumer.md)의 등록을 구현했다. 패키지 버전은 1.7.4 그대로이며 발행하지 않았다. 다음은 독립 리뷰와 UI·tokens·toast 1.8.0 발행, 그다음 PinVi 채택과 forest의 이름 전환이다. forest 관리 메뉴 색은 소유자 확인을 기다린다.

## 2026-12-22 — Feature 배포 검증

[T-514](tasks/T-514-feature-contract.md)의 [운영 결과와 제한 사항](evidence/feature-110/README.md)을 기록했다. 공용 계약 적용과 운영 검증을 마쳤다. 후속 수집 변경은 Map #1709의 명단 권한 문제와 재개 범위를 먼저 확인한다. 양조장은 재개 요청 전까지 수동 실행과 자동 등록을 중지한다. 문서 상태는 `python3 -B -X utf8 tools/validate_plan.py`로 확인한다.

## 2026-12-21 — Feature 소비자 변경 기록

[T-514](tasks/T-514-feature-contract.md)의 [소비자 변경과 합성 화면 14쌍](evidence/feature-110/README.md)을 정리했다. Python 1.10.0 게시 파일 대조를 마쳤다. 다음에는 소비자 병합본의 로컬 시험과 배포 후 결과를 분리해 기록한다.

## 2026-12-21 — Python 1.10.0 정책 고정

[T-514](tasks/T-514-feature-contract.md)의 [제작 기록](evidence/releases/py-1.10.0.md)에 따라 버전 정책의 Python 소스와 트리를 갱신했다. 다음에는 공개 파일과 소비자 고정 커밋을 대조한다.

## 2026-12-21 — #291 Feature와 분류

[T-514](tasks/T-514-feature-contract.md)의 Python 1.10.0 후보를 적용해 기존 Map 응답과 소비자를 비교한다. Map에서 데이터 경로를 제거하기 전에 Weather·Transport 직접 응답과 Pinvi의 저장된 장소를 검증한다.

## 2026-12-21 — #290 소비자 적용 확인

[T-513](tasks/T-513-consumer-followups.md)의 7개 앱 병합 결과와 [화면 비교 및 검증 현황](evidence/common-286/README.md)을 연결했다. 다음에는 #289를 포함한 UI 수정본을 Concierge에 적용할 때 임시 하한 제거와 320px·390px 버튼 높이를 함께 확인한다.

## 2026-12-21 — #289 설정 구역 이동 버튼 높이

[T-513](tasks/T-513-consumer-followups.md)의 좁은 화면 버튼 하한을 SettingsWorkspace에 반영했다. 기존 1.7.3과 1.9.2 발행본은 유지한다. 다음 수정본을 Concierge에 적용할 때 앱의 임시 하한을 함께 제거하고 320px와 390px에서 네 버튼 모두 44px 이상인지 설정 화면 회귀 시험으로 확인한다.

## 2026-12-21 — #287 제작본 확인

[1.7.3과 1.9.2 제작 기록](evidence/releases/ops-console-ui-1.7.3-catalog.md)에 소스와 배포 파일 다섯 개를 대조한 결과를 남겼다. 다음은 카탈로그 병합, 발행 후 원격 검증, 적용 안내 게시다.

## 2026-12-21 — #286 소비자 적용 후속

[진행 원장](tasks/T-513-consumer-followups.md)에 7개 앱의 연결 근거와 검증 항목을 기록한다. UI·tokens·toast 1.7.3과 Python 1.9.2는 후보 단계다. #284 카탈로그의 1.7.2와 1.9.1은 발행을 마쳤다. 다음 단계는 독립 검토, 소비자 시험, 병합된 소스와 배포 파일 대조다.

## 2026-12-21 — #284 제작본 확인

[1.7.2와 1.9.1 제작 기록](evidence/releases/ops-console-ui-1.7.2-catalog.md)에 소스와 배포 파일 다섯 개를 대조한 결과를 남겼다. 다음은 카탈로그 병합, 발행 후 원격 검증, 적용 안내 게시다.

## 2026-12-21 — #283 수집·관측·접근성 공용화

수집 건수 감소, 연속 페이지 반복, 연결 풀 관측, Geo 버전 비교를 Common Python 1.9.1 후보에 추가했다. [UI 사용법](../packages/ui/README.md)에는 조합 검색, 시점 선택과 지도 표식 건너뛰기를, [판단 가이드](standards/consumer-decision-guide.md)에는 여섯 가지 정책의 시험 조건을 기록했다. 이전 검색어가 반복되면 입력을 덮어쓰던 문제는 초기화 키와 입력을 분리해 고쳤다. 다음은 CI와 재검토, 병합본 기준 제작 파일·카탈로그 대조, 릴리스와 소비 앱 반영이다.

## 2026-12-21 — #282 최종 관리자 설정 UI 1.7.1

[창 복귀 세션 재검토](reviews/adversarial/2026-12-21-settings-281.md)와 [제작본 대조](evidence/releases/ops-console-ui-1.7.1-final.md)를 마쳤다. 다음은 카탈로그 CI와 병합, 세 패키지 발행, 다운로드 대조 후 프로젝트 적용이다. Python은 그대로 둔다.

## 2026-12-21 — #281 관리자 설정 UI 1.7.1

[두 검토자의 재검토](reviews/adversarial/2026-12-21-settings-280-post-fix-02.md)와 [제작본 대조](evidence/releases/ops-console-ui-1.7.1-catalog.md)를 마쳤다. 소비자 재검토에서 창 복귀 중 이전 설정이 남는 문제를 발견해 민감한 화면에서 재인증 전에 기존 폼을 폐기한다. #280 제작본은 발행하지 않는다. #281 병합 후 새 제작본으로 카탈로그를 고정한다. Python은 그대로 둔다.

## 2026-12-20 — #279 제작본 대조와 카탈로그 고정

#272의 병합 커밋 `bb84a156bec1303ebc87a3ed6e4f478e58dcb6bb`과 Python 패키지 트리, UI·토큰·토스트 1.7.0과 Python 1.9.0 [다섯 파일](evidence/releases/ops-console-ui-1.7.0-catalog.md)을 대조했다. [설치본 재검토](reviews/adversarial/2026-12-20-integration-272-post-fix-07.md)에서 복원 후속을 확인했다. 다음은 카탈로그 검토와 CI, 병합, 네 태그와 자산 발행, 재다운로드 대조와 소비자 적용 안내다.

## 2026-12-20 — #272 지도·관리 설정·공간 자료와 백업 후속 통합

T-226·511·512는 [7개 채택 PR](plan/admin-adoption-272.md)에서 병행 검증한다. SDK의 지도 장애 수명 주기, 서비스별 메뉴 대비, 인증·점검·토큰 설정과 공간 파일 입출력을 통합했다. 복원 후 쓰기 재개 실패와 공개된 DB의 자동 되돌림을 차단했다. Common과 Manager의 격리 PostgreSQL 시험 및 소비자 회귀 결과를 별도로 기록한다. 남은 단계는 후보 사본 대조, 재리뷰와 CI, main 제작본 카탈로그와 Python 트리 고정, 네 패키지 발행 및 소비자별 검증이다.

## 2026-12-18 — UI·토큰·토스트 1.7.0 · Python 1.9.0 버전 올림

#265·#267·#266·#270·#268·#269를 담아 패키지 버전을 올리고 CHANGELOG Unreleased 블록들을 1.7.0·1.9.0 한 절로 옮긴다. 백업 엔진 저장 형식이 v2·directory 한 가지로 바뀌어 patch가 아니라 minor다. tokens·toast는 같은 의존성 정책 파일을 담으므로 함께 올린다. 다음 한 작업은 이 PR 병합 커밋의 main 제작본으로 카탈로그·Python 핀을 고정하는 PR, 그다음 네 태그와 Release 발행이다.

## 2026-12-18 — T-225 역할 형식 오류 보고기 공용화(PR #268, UI 1.7.0 · Python 1.9.0 후보)

설계 리뷰 2회를 반영해 [T-225](tasks/T-225-ui-admin-roles-issue-reporter.md) 설계를 확정하고 구현한다(브라우저 보고기·Next 처리기·Python 라우터·카운터 도우미). 다음 한 작업은 구현 리뷰 2인과 PR 병합, 그다음 릴리스(버전 올림은 별도 단계)와 geo·PinVi 교체 PR이다. [채택](architecture/consumers.md#18-역할-형식-오류-보고기-채택ui-170python-190-후보)

## 2026-12-18 — 백업 엔진 v2 단일 형식(Python 1.9.0 · UI 1.7.0 후보, v1 호환 없음)

소유자 결정으로 v1 호환·opt-in 롤아웃을 버리고 manifest v2·directory를 유일한 형식이자 기본값으로 정리하는 PR(`claude/backup-v2-only`)을 낸다. custom 한 파일은 `dump_format="custom"` 명시 선택으로만 남는다(Manager `docker exec` 어댑터가 출력 hook을 줄 때까지). 다음 한 작업은 2인 리뷰·CI 통과 뒤 병합, 그다음 릴리스 PR(버전 올림)이다. 차단 조건은 없다. PostgreSQL 18 왕복 시험은 CI `db-backup-postgres`에서만 돌고 로컬에서는 NOT_RUN이다.

## 2026-12-18 — UI 1.6.1 · Python 1.8.1 제작본 고정

#263(`ca529b5`)의 [제작 기록](evidence/releases/ops-console-ui-1.6.1-catalog.md)과 카탈로그·Python 핀을 고정한다. 다음 한 작업은 이 PR 병합 뒤 네 태그와 Release 발행, 그다음 소비자 채택 PR이다.

## 2026-12-18 — UI·토큰·토스트 1.6.1 · Python 1.8.1 버전 올림

#256·#261·#260을 담아(#259는 #262로 되돌려 제외) 패키지 버전을 올리고 CHANGELOG Unreleased를 1.6.1·1.8.1 절로 옮긴다. tokens·toast는 같은 의존성 정책 파일을 담으므로 함께 올린다. 다음 한 작업은 이 PR 병합 커밋의 main 제작본으로 카탈로그·Python 핀을 고정하는 PR, 그다음 네 태그와 Release 발행이다.

## 2026-12-18 — UI 1.6.0 · Python 1.8.0 제작본 고정

#257(`06e972e`)의 [제작 기록](evidence/releases/ops-console-ui-1.6.0-catalog.md)과 카탈로그·Python 핀을 고정한다. 다음 한 작업은 이 PR 병합 뒤 네 태그와 Release 발행, 그다음 #256·메뉴 확장 라벨 PR을 담은 UI 1.6.1 · Python 1.8.1이다.

## 2026-12-18 — UI·토큰·토스트 1.6.0 · Python 1.8.0 버전 올림

#251·#252·#253·#254·#255를 모아 패키지 버전을 올리고 CHANGELOG를 1.6.0·1.8.0 절로 옮긴다. tokens·toast는 같은 의존성 정책 파일을 담으므로 함께 올린다. 지도 라이브러리 정책 핀도 `vworld-map-*` 1.1.0으로 올린다. 다음 한 작업은 이 PR 병합 커밋의 main 제작본으로 카탈로그·Python 핀을 고정하는 PR, 그다음 네 태그와 Release 발행이다. 이어서 #256을 담은 UI 1.6.1 · Python 1.8.1을 같은 절차로 낸다.

## 2026-12-18 — 공용화 2차 후속 gap(Python·도구, #253)

앱 2단계 이관에서 나온 Python·도구 gap(가림 보강, 공유 advisory lock, cursor 종류별 상한, SQLSTATE 표 단일화, 고아 run 단일 닫기, Telegram `api_base`·DB 없는 발송, `secret_scrub`, 도구 selftest·원장 템플릿)을 1.8.0에 넣는다. UI 몫은 별도 PR. 다음 한 작업은 두 PR 병합 뒤 1.8.0 발행과 소비자 재고정이다. [결정: 고아 run](architecture/dagster-orphan-runs.md) · [소비자 할 일](architecture/consumers.md#9-공용화-2차-후속-채택python-180-2026-12-18)

## 2026-12-18 — UI 1.5.0 · Python 1.7.0 제작본 고정

#248(`ddee232`)의 [제작 기록](evidence/releases/ops-console-ui-1.5.0-catalog.md)과 카탈로그·Python 핀을 고정한다. 다음 한 작업은 이 PR 병합 뒤 네 태그와 Release 발행, 그다음 일곱 소비자 채택 PR이다.

## 2026-12-17 — [T-223](tasks/T-223-shared-settings-sections.md) 진행

소유자 결정에 따라 관리 화면 설정 구역(공개 API 키·로그인 기록·비밀값), 브랜드 rail·계정·권한 표시, 메뉴 순서, 기준 역할을 UI 1.5.0·Python 1.7.0에 추가한다. 다음 한 작업은 2인 리뷰·병합 뒤 발행과 카탈로그 고정이며, 소비자 채택은 각 저장소 PR이다. [설계](architecture/shared-admin-settings.md)

## 2026-12-15 — [T-330](tasks/T-330-shared-defaults.md) 완료

[발행 절차](runbooks/release.md)에 따라 #178의 최종 검토와 CI, 병합을 확인한 뒤 네 패키지를 발행한다. 공개 파일을 다시 받아 해시와 바이트를 확인한 뒤 #178에 적용 방법을 안내한다. 외부 프록시의 중복 쿠키 속성은 별도 인계했다. [검증 기록](evidence/releases/ops-console-1.0-checks.md)

## 2026-12-14 — 공용 코드 연결 전 라이선스 정렬

[Pinvi #895](https://github.com/digitie/pinvi/pull/895) 병합본 `7a602c338a413d186b86e4389e6ae0fdfdddb514`에서 [T-020](tasks/T-020-pinvi-license-l6.md)의 결정을 확인했다. [T-420](tasks/T-420-pinvi-license-l6.md)에 실행 결과를, [T-021](tasks/T-021-ktc-ktdm-license-l8.md)에 Concierge #332와 Docker Manager #715의 병합본과 CI 결과를 남겼다. 세 저장소는 GPL-3.0-or-later를 기본으로 적용하며 기존 허가와 외부 자료의 조건을 보존한다.

## 2026-12-14 — 운영 콘솔 1.0.0 전환 검증

[검증 기록](evidence/releases/ops-console-1.0-verification.md)에 PostgreSQL 18 측정값과 여섯 앱의 Dagster 등록 결과, UI와 세션 검토 결과를 남겼다. T-320·322–329의 공용 기능 검증을 마쳤다. T-330, 패키지 출처 대조와 배포 승인은 별도 확인한다. 공유 데몬·웹서버는 Manager에서 별도로 전환한다.

## 2026-12-13 — 운영 콘솔 자원 조회 발행

[Python dev13](evidence/releases/py-0.1.0.dev13.md)과 [UI 0.2.15](evidence/releases/ops-console-ui-0.2.15-catalog.md)를 고정했다. dev12 사용자는 DB 변경 없이 갱신할 수 있다.

## 2026-12-13 — Python 0.1.0.dev12 발행

[릴리스 기록](evidence/releases/py-0.1.0.dev12.md)에 병합 커밋과 자산 검증을 남겼다. 배포 소스는 `60630ba77514cca51330f52975485543ae51abc1`의 Python 트리를 가리킨다. dev11 사용자는 DB 변경 없이 갱신할 수 있다.

## 2026-12-13 — Python 0.1.0.dev11 발행

[릴리스 기록](evidence/releases/py-0.1.0.dev11.md)에 병합 커밋과 자산 검증을 남겼다. 배포 소스는 `7094ab8473282b5bb6443fde0a57171f3cb87ccc`의 Python 트리를 가리킨다. 소비자는 마이그레이션 뒤 실패 관측을 켜고 서명 이벤트를 재조회 신호로 사용한다.

## 2026-12-13 — py 0.1.0.dev10 발행·ui 0.2.12 catalog 동결

`py-v0.1.0.dev10`(f874eaf, PR129 — 운영 콘솔 후속)을 pre-release로 발행했다. 같은 소스로 ui 0.2.12·tokens 0.1.13·toast 0.1.12 catalog를 동결했다([py 기록](evidence/releases/py-0.1.0.dev10.md), [UI 기록](evidence/releases/ops-console-ui-0.2.12-catalog.md)). 다음 한 작업은 Map·PinVi·Concierge의 운영 콘솔 P1 채택 PR이다(dev10 핀, 배포 전 `store_patch_sql`). common의 남은 후보는 matrix 세션 ID 가림과 `what?/…` 꼴 상대 URL이며, [인계 가이드 §3.2](runbooks/ops-console-codex-handoff.md)에 있다.

## 2026-12-12 — py 0.1.0.dev9 발행·ui 0.2.11 catalog 동결

`py-v0.1.0.dev9`(16f3c42, PR123 — PR120·PR122 포함)를 pre-release로 발행하고, 같은 소스로 ui 0.2.11·tokens 0.1.12·toast 0.1.11 catalog를 동결했다([py 기록](evidence/releases/py-0.1.0.dev9.md), [UI 기록](evidence/releases/ops-console-ui-0.2.11-catalog.md)). 다음 한 작업은 후속 PR이다: 정상 취소 `run.cancel`, #122 잔여, 상대 URL 가림, purge 가드, ActionStore 재조회 확정, 실패 서명 상세, RunEventLog step 필터, heading level, polling 전용 모드, TS 임시 타입의 py 모델화. 목록과 진행 상태는 [인계 가이드 §3.2](runbooks/ops-console-codex-handoff.md)에 있다.

## 2026-12-12 — T-320a 종료

ui 0.2.10·tokens 0.1.11·toast 0.1.10 발행 산출물(PR119)과 첫 소비자 guard 통과(Concierge #301)를 확인해 [T-320a](tasks/T-320a-ui-0.2.10-release-artifacts.md)를 닫았다. 다음 한 작업은 소비자 저장소의 guard ref 상향 PR 병합 확인이다(Common 변경 없음).

## 2026-12-12 — 운영 콘솔 화면: 로그·API 호출·요청 타임라인(T-324, 진행 중)

[T-324](tasks/T-324-ops-console-logs-calls-timeline-screens.md): `LogExplorer`·`CallExplorer`·`DependencyHealthList`·`RequestExplorer`·`RequestTimeline`과 계약 모델(추가만)을 PR #120으로 구현했다(2인 적대 리뷰 최종 두 PASS). 다음 한 작업은 병합 뒤 후속 F-1(레지스트리 `call`·임박·사유 코드 표, 앱 채택 P1 첫 PR 전)이다. 발행은 T-320a 이후 다음 ui 버전에 묶는다.

## 2026-12-12 — py 0.1.0.dev8 발행·ui 0.2.10 catalog 동결

`py-v0.1.0.dev8`(060ee84, PR116 — 운영 콘솔 P0b)을 pre-release로 발행하고 같은 소스로 ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog를 동결했다([py 기록](evidence/releases/py-0.1.0.dev8.md), [UI 기록](evidence/releases/ops-console-ui-0.2.10-catalog.md)). 다음 한 작업은 Map·PinVi 운영 콘솔 P1 채택(각 저장소, 설계 §13.1)이다.

## 2026-12-12 — 운영 콘솔 P0b(T-322, 진행 중)

PR #114(T-320) 병합(630d94c) 뒤 P0에서 빠진 동작 멱등 저장소(`ActionStore`)·로그/요청 로그/호출 로그 표·`OpsLogHandler`·`RequestLogMiddleware`·`RequestIdMiddleware`를 PR #116으로 구현 중이다(PostgreSQL 18). py 0.1.0.dev7이 P0b 병합 전에 발행돼 P0b는 py 0.1.0.dev8로 올렸다. 다음 한 작업은 병합 뒤 py-v0.1.0.dev8 발행과 ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog 동결이다.

## 2026-12-12 — py 0.1.0.dev7 발행

`py-v0.1.0.dev7`(088fa94, PR115 — PR114 포함)을 pre-release로 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev7.md)과 `versions.json` ref·packageTree를 고정한다. 다음 한 작업은 이 기록 PR 병합 뒤 H1 B PR 7개의 핀을 088fa94로, policy ref를 이 PR 병합 커밋으로 바꾸는 것이다. ui 0.2.10 발행은 별도다.

## 2026-12-12 — py 0.1.0.dev7 준비(heartbeat 재시작 고리 수정)

`check_heartbeat`가 앞 컨테이너 실행이 남긴 파일로 새 writer를 죽이지 않게 하고 버전을 0.1.0.dev7로 올렸다. 다음 한 작업은 병합 뒤 `py-v0.1.0.dev7` 발행 기록 PR과, H1 소비자 7개 B PR의 핀을 dev7 병합 커밋으로 바꾸는 것이다.

## 2026-12-12 — 운영 콘솔 P0 공용 프리미티브(T-320, py 0.1.0.dev7·ui 0.2.10, 진행 중)

[T-320](tasks/T-320-ops-console-p0-primitives.md): py extra `ops`(원장 DDL·emit·tailer·WS `{ops}/live`·ticket·polling 대체·Dagster 브리지·가림·서명·동작 계약·calllog·cursor·purge)와 ui `@kor-travel/ui/ops`(상태 레지스트리·배지·`KstTime`·`FilterBar`·`CursorPager`·`JsonModal`·`ConfirmAction`·`ActionButton`·`useOpsLive`)를 PR #114로 구현 중이다. 실제 PostgreSQL 18(지원 대상은 PG18만 — 운영 공용 instance) 통합 시험과 실측을 CI job `ops-postgres`가 돌린다. 다음 한 작업은 2인 적대 리뷰 반영·병합 뒤 Map·PinVi P1 채택 task를 여는 것이다. n150 실측·공용 Dagster webserver GraphQL 비용은 `NOT_RUN`(외부 장비)이다.

## 2026-12-12 — py 0.1.0.dev6 발행

`py-v0.1.0.dev6`(cda3c1a7, PR111 — heartbeat 파일 healthcheck)를 pre-release로 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev6.md)과 `versions.json` ref·packageTree를 고정한다. 다음 한 작업은 이 기록 PR 병합 뒤 일곱 소비자 H1 B PR의 핀을 cda3c1a로, policy ref를 이 PR 병합 커밋으로 바꿔 병합·배포하는 것이다.

## 2026-12-12 — 공용 운영 콘솔·WS 실시간 채널 설계 확정

다섯 앱(geo·map·transport·weather·pinvi)이 함께 쓸 운영 콘솔의 [설계](architecture/ops-console.md)와 [ADR-022](adr/022-ops-live-websocket-protocol-and-fanout.md)(WS 프로토콜·앱 DB 이벤트 원장·프로세스별 tail fan-out·Dagster leader 브리지)·[ADR-023](adr/023-ops-telemetry-commonization-reopens-adr-020.md)(요청 ID·로그 레코드·호출 로그 공통화, ADR-020 #7 재개방)을 accepted로 확정했다(소유자 2026-12-12, 적대 리뷰 승인). 구현은 하지 않았다. 소유자가 §15 질문을 판정했다(Q1 API origin 직접 연결, Q3 Prometheus, Q4 공용 Telegram bot·그룹, 나머지 설계대로). Q7(A안)·Q9(Valkey 미사용)도 판정됐다. 다음 한 작업은 P0 공용 프리미티브 구현 task(§13)를 여는 것이다. Manager 외부 선행: n150 node-exporter, odroid → n150 Prometheus 경로, 공용 운영 Telegram bot, 모니터 DB 역할.

## 2026-12-12 — heartbeat 파일 healthcheck(py 0.1.0.dev6, 진행 중)

`kortravelcommon.heartbeat`(프로세스 안 serving 경로 점검 → 파일 갱신, Docker는 `find -mmin`으로 신선도만)를 더하고 버전을 0.1.0.dev6으로 올렸다. 다음 한 작업은 병합 뒤 `py-v0.1.0.dev6` 발행 기록 PR과, Transport code server·Manager(Geo·Weather code server) 채택 PR의 핀을 병합 커밋으로 바꾸는 것이다.

## 2026-12-12 — py 0.1.0.dev5 발행

`py-v0.1.0.dev5`(8216eeb4, PR109 — Dagster run 런타임 공용화)를 pre-release로 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev5.md)과 `versions.json` ref·packageTree를 고정한다. 다음 한 작업은 이 기록 PR 병합 뒤 Weather #347·Transport #371·Geo #663의 핀을 8216eeb로, policy ref를 이 PR 병합 커밋으로 바꿔 병합·배포하는 것이다.

## 2026-12-12 — Dagster run 런타임 공용화(py 0.1.0.dev5, 진행 중)

Weather·Transport가 각자 둔 executor 도구(`dagster_runtime`), op 안 재시도 대기(`dagster_retry`), code server 판정(`process_role`), Prometheus multiprocess 압축·단일 비행(`prometheus_multiprocess`, 새 extra `prometheus`), 앱 소스 bytecode(`build_bytecode --source`)를 공용으로 옮긴다. 다음 한 작업은 병합 뒤 `py-v0.1.0.dev5` 발행 기록 PR과, Weather·Transport·Geo 채택 PR의 핀을 병합 커밋으로 바꾸는 것이다.

## 2026-12-04 — py 0.1.0.dev4 발행

`py-v0.1.0.dev4`(ebae0766, PR107 — 주소 갱신 sensor `has_work` count 전환)를 pre-release로 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev4.md)과 `versions.json` ref·packageTree를 고정한다. 다음 한 작업은 이 기록 PR 병합 뒤 Transport·Weather 핀 PR의 policy ref를 병합 커밋으로 바꿔 병합·배포하고, 운영 `pg_stat_statements`로 효과(transport 회당 약 8.5천 블록)를 확인하는 것이다. 후속 후보: 잔여 확인 `page(cursor, 1, …)`의 같은 nested loop 형태(refresh run 전용, 평균 약 1초).

## 2026-12-04 — 주소 갱신 sensor `has_work` count 전환(py 0.1.0.dev4, 진행 중)

Transport PR #345 후속 제안 4의 common 몫. `DatabaseAddressSource.has_work`·`pending_failures`가 LIMIT 1 nested loop 대신 count(hash join)로 원천을 비교한다(transport 회당 48,302 → 8,520 블록, 0.9~2.1초 → 0.17~0.35초). 다음 한 작업은 병합 뒤 Transport·Weather가 병합 커밋으로 common 핀을 올리는 것이다(코드·migration 변경 없음). py 0.1.0.dev4 tag·발행 기록은 그 뒤 문서 PR에서 남긴다.

## 2026-12-04 — ui 0.2.9(칩 해제 터치 영역·토글 눌림 표시) catalog 동결

#102(칩 해제 버튼 coarse 터치 영역 44px)와 #104(issue #103, `Button` outline·ghost `aria-pressed` 눌림 표시)가 병합됐다(R=6aacddb4c5622a87a7c6be0761166491e2358084). ui 0.2.9·tokens 0.1.10·toast 0.1.9 main pack을 [catalog](evidence/releases/pressed-toggle-ui-0.2.9-catalog.md)로 `frontend-artifacts.json`에 동결한다. 다음 한 작업은 이 catalog main commit을 `common-ref`로 올리며 vendored tgz를 바꾸는 소비자 이관 PR이다(Transport·Map admin·PinVi·concierge·weather). Transport의 로컬 칩 해제 덮어쓰기와 앱의 토글 눌림 덧대기는 그때 지우고, Map admin은 "다음 이벤트 페이지"를 "다음 로그 페이지"로 맞추며, PinVi admin은 accent 재정의의 눌림 글자 대비(3.14:1)를 4.5:1 이상으로 고친다.

## 2026-11-29 — py 0.1.0.dev3 발행·기록 완료

`py-v0.1.0.dev3`(aefdc8695aecc09fd73c97c083b00e6379681c07)를 pre-release로 발행했고 [릴리스 기록](evidence/releases/py-0.1.0.dev3.md)과 CHANGELOG 절을 남겼다. Map #1572·PinVi #817이 채택했다. 남은 일은 Manager가 공용 Dagster 호스트 이미지의 vendored wheel을 dev2에서 올리는 것이다(외부 선행, dev3는 daemon 동작 차이가 없어 급하지 않다). 다음 `packages/py` 변경 PR은 버전을 `0.1.0.dev4`로 올린다.

## 2026-11-28 — Dagster 운영 실행 제어 계약

관리자가 공용 인스턴스의 자기 저장소 실행을 즉시 취소하거나 실패한 전체 실행을 재실행할 때 쓰는 Python 계약을 추가했다. 실행 위치와 저장소를 확인하고, 원본에 고정한 제출 키로 중복을 막는다.

## 2026-11-24 — Dialog·AlertDialog 넓은 본문 가로 넘침(ui 0.2.7) 완료

PR88로 병합됐다(R=f159ef3ca2883fae6dd33f0d0d46dc2bf98032e1). ui 0.2.7·tokens 0.1.8·toast 0.1.7 main pack을 [catalog](evidence/releases/dialog-overflow-ui-0.2.7-catalog.md)로 `frontend-artifacts.json`에 동결한다. 다음 한 작업은 R4 작업 뒤 소비자(concierge·PinVi Admin·Map admin 등)가 이 catalog main commit을 `common-ref`로 올리며 vendored tgz를 바꾸는 이관 PR이다(0.2.6 이관과 함께 해도 된다).

## 2026-11-23 — 선택 칸 터치 영역·아코디언 포커스·Dialog 긴 제목(ui 0.2.6) 완료

PR83으로 병합됐다(R=05d7f91a4151a69d72b8bf1dc0007291c6ab2a61). ui 0.2.6·tokens 0.1.7·toast 0.1.6 main pack을 [catalog](evidence/releases/touch-focus-ui-0.2.6-catalog.md)로 `frontend-artifacts.json`에 동결한다. 다음 한 작업은 R4 작업 뒤 소비자(concierge·Map admin 등)가 이 catalog main commit을 `common-ref`로 올리며 vendored tgz를 바꾸고 선택 열 터치 영역·아코디언 overflow·Dialog 제목 여백 로컬 보정을 지우는 이관 PR이다.

## 2026-11-23 — 입력·선택 컨트롤 포커스 정합(ui 0.2.5) 완료

PR81로 병합됐다(R=fe141143cc8ba75e8fd0b6134e1c9e518e294fa2). ui 0.2.5·tokens 0.1.6·toast 0.1.5 main pack을 [catalog](evidence/releases/field-focus-ui-0.2.5-catalog.md)로 `frontend-artifacts.json`에 동결한다. 다음 한 작업은 소비자가 이 catalog main commit을 `common-ref`로 올리며 vendored tgz를 바꾸는 이관 PR이다(첫 소비자 concierge).

## 2026-11-21 — TabsTrigger 포커스 정합(ui 0.2.4) 완료

PR79로 병합됐다(R=9691080c73d582f581c0c40fd5c300a70c34d326). ui 0.2.4·tokens 0.1.5·toast 0.1.4 main pack을 [catalog](evidence/releases/tabs-focus-ui-0.2.4-catalog.md)로 `frontend-artifacts.json`에 동결한다. 다음 한 작업은 소비자가 이 catalog main commit을 `common-ref`로 올리며 vendored tgz를 바꾸고 로컬 tabs focus 덮어쓰기(예: Map admin tabs wrapper)를 지우는 이관 PR이다.

## 2026-11-19 — 관리자 셸(T-222) 완료, ui 0.2.3 catalog

[T-222](tasks/T-222-admin-shell.md)는 PR70으로 병합됐다(R=0e2a3f5aa16323df0d009360802661c9bc496dc6). ui 0.2.3·tokens 0.1.4·toast 0.1.3 main pack을 [catalog](evidence/releases/admin-shell-ui-0.2.3-catalog.md)로 `frontend-artifacts.json`에 동결한다. 다음 한 작업은 이 catalog PR 병합 뒤 소비자(Map·PinVi admin·concierge·Manager·weather·transport·geo)가 그 main commit을 `common-ref`로 올리며 vendored tgz를 바꾸고 `AdminShell`로 셸을 교체하는 이관 PR이다(FS-7.8 전역 button 규칙 정리 포함).

## 2026-11-18 — VirtualTable canonical main pack catalog 후보

PR68은 검토 f571767과 같은 tree의 R=706aaa7821588dfca72f660c9161f56be2d0445f로 병합됐고 main CI 3종이 모두 SUCCESS다. [실제 main artifact·npm 설치 evidence](evidence/releases/virtual-table-ui-0.2.2-catalog.md)로 UI0.2.2/tokens0.1.3/toast0.1.2의 catalog entry와 [원본 두 리뷰 종료 archive](reviews/adversarial/2026-11-18-common-virtual-table-overflow.md)를 준비했다. 다음 한 작업은 부모의 catalog PR exact-head CI 확인·merge P 및 P main pack과 R의 동일 bytes 대조다. 소비자 채택·운영 수용은 별도이며 미실행이다.

## 2026-11-18 — 닫힌 task metadata와 CI 계획 검사 복원

- ae2124e의 docs·Ubuntu/Windows tools가 같은 세 계획 metadata 오류에서 중단됐다. 이전에 문서화된 T-416 채택·T-419 대상 없음 종료를 그대로 보존하고 상세 제목을 완료 원장과 맞췄다.
- T-419의 현행 종료 선행은 실행을 불필요하게 만든 T-417이다. T-025는 미완료 상태로 유지하며 T-419 재vendor를 실행했다고 기록하지 않는다. 종전 실행 계획의 T-025 선행과 현재 종료 조건의 차이를 본문에 명시했다.
- 기존 validator 그대로 상세 task 145건 오류 3→0, 문서 링크 896개/로컬 대상 3620개 오류 0·diff 공백 검사 PASS. 제품·생성 policy·기존 공개 tarball bytes·검사 조건은 이 후속에서 변경하지 않았다.

## 2026-11-18 — VirtualTable patch의 정확 축·내장 정책 버전 동기화

- 05eba117 CI가 기존 Toast metadata 정확 축 단언에서 UI 0.2.2 != 정본 0.2.1로 실패했다. 같은 시험으로 RED를 재현하고 guard·시험 조건을 유지한 채 정본 축과 생성 사본을 맞췄다.
- UI 0.2.2·tokens 0.1.3·toast 0.1.2, UI의 정확 tokens peer와 관련 lock을 동기화한다. 내장 policy bytes가 바뀌는 tokens/toast도 patch를 올려 같은 버전의 다른 bytes 발행을 피한다. runtime/CSS는 그대로이며 T-025 설계·소비자는 변경하지 않는다.
- 기존 metadata·policy·native CSS guard 238 PASS/skip 0과 신규 pack 엔트리 대조를 확인했다. [실패 원인·동기화 evidence](evidence/virtual-table-grid-overflow.md). canonical main artifact·독립 리뷰·부모 채택은 별도 gate다.

## 2026-11-18 — VirtualTable grid 축소 회귀 수정 후보(UI 0.2.2)

- 공통 루트의 min-width:auto가 내부 scroll container까지 intrinsic 폭으로 확장하는 실제 모바일 결함을 `min-w-0` 한 줄로 수정하고 UI만 0.2.2로 준비한다.
- 실제 DOM 임시 스타일 red→green→원복과 Chromium fixture의 수정 전 모바일 2 FAIL/desktop 2 PASS→수정 후 4 PASS를 구분했다. 같은 그룹에서 폼·가상화·sticky header를 확인했다.
- 정규 UI build/pack·고지와 tokens 0.1.2의 기존 bytes 동일성을 확인했다. [재현·pack evidence](evidence/virtual-table-grid-overflow.md).
- PR/CI·독립 리뷰·canonical merge artifact·부모 소비자 채택 전 후보다. Geo 전용 CSS·소비자·배포는 변경하지 않았다. 캐시 도구·의존성을 재사용했으며 CodeGraph 미노출은 rg·빌드·브라우저로 대체했다.

## 2026-11-18 — T-417 DONE(map 새 guard)

map이 새 guard로 옮겼다(map PR #1511, 병합 `7dc2af78915e7617ecbff3c748551f6442aecbff`, `common-ref` `0dec9543c8c8730ce7b05837f2fbe6c31d4ede65`). T-416·T-419도 닫았다. 이제 일곱 소비자 모두 ADR-019 판 guard를 호출한다 — 남은 map 몫은 T-415·T-418·T-480b.

## 2026-11-18 — T-029 DONE(공통 Node 축 26.13.1)

T-029 DONE(PR #65). 병합 커밋 `0dec9543c8c8730ce7b05837f2fbe6c31d4ede65`. 옛 판 호출자 여섯은 모두 T-024 채택 커밋 `e18d189`로 옮겼다(pinvi #778·weather #250·transport #209·docker-manager #612·geo #640·concierge #271 병합). 다음 한 작업: Map의 [T-417](tasks/T-417-map-guard-ref-toolchain.md)(T-416 Map PR 뒤 이 커밋으로 guard 이전). 다른 소비자는 ref를 올릴 때 같은 PR에서 Node를 26.13.1로 옮긴다([integration map](integration-map.md)).

## 2026-11-17 — 소유자 결정 반영(ADR-019·ADR-020 accepted, T-416 Node 26.13.1)

[ADR-019](adr/019-frontend-policy-guard-model.md)(guard가 정책과 Node/npm 축을 호출자의 `common-ref`에서 읽는다)와 [ADR-020](adr/020-python-ui-scope-after-resurvey.md)(§1.5 15행 권고대로)이 accepted다. T-023은 DONE. T-416은 채택이고 값은 Node 26.13.1(최신 LTS 줄 최신 patch)·npm 12.0.1이며 Map ADR-124 PR이 핀을 담는다. 공통 축 상향은 [T-029](tasks/T-029-node-axis-to-latest-lts.md)(소유자 확인과 옛 판 호출자 전부의 이전 뒤)다.

T-024 DONE(PR #63). 채택 커밋 `e18d1892dcc3915a5e6e57ccad550a852b793780`. 다음 한 작업: 소비자 호출 SHA 갱신 — [T-424](tasks/T-424-pinvi-guard-ref.md)·[T-467](tasks/T-467-weather-guard-ref.md)·[T-436](tasks/T-436-transport-guard-ref.md)·[T-474](tasks/T-474-ktdm-guard-ref.md) READY(각 저장소), geo·concierge는 각 저장소에 요청. 모두 옮긴 뒤 [T-029](tasks/T-029-node-axis-to-latest-lts.md).

## 2026-11-17 — 공통화 재조사·계획 초안(리뷰 2회 반영)

소유자 요청으로 pinvi·map·weather·transport·docker-manager를 고정 커밋에서 다시 조사하고 [공통화 재조사·계획](plan/commonization-plan-2026-11-17.md)과 task 33개를 추가했다(T-022~T-027, T-219~T-221, T-313·T-314, T-415~T-419, T-424, T-434~T-437, T-465~T-468, T-474, T-480b·T-481a·T-482a·T-482b·T-484a·T-486a·T-486b). 문서 초안이며 코드·패키지·정책 정본은 바꾸지 않았다. 적대 리뷰 2회와 확인 pass의 finding을 반영했고 PR은 열었으나 병합 전이다.

다음 한 작업은 선행이 없는 묶음 A에서 고른다: [T-022](tasks/T-022-ledger-reality-reconcile.md)(원장 재분류와 ADR-020 초안), [T-023](tasks/T-023-frontend-guard-release-model-adr.md)(guard 모델 ADR-019), [T-026](tasks/T-026-python-version-rule.md)(Python 버전 규칙). 소유자 결정을 기다리는 것은 [T-416](tasks/T-416-map-exact-node-npm-pin-decision.md), ADR-019·ADR-020의 채택이다. T-218의 진행 상태와 아래 기록은 그대로다. 이 항목은 소비자 실행·운영 수용을 뜻하지 않는다.

## 2026-11-13 — 선택형 차트·애니메이션 정책 후보

Common52의 alias guard는 실제2a34에 병합됐다. Weather·Transport가 추가로 함께 소비하는 차트·애니메이션 패키지를 중앙 선택형 정확 버전 정책과 생성 규약에 포함한다. web/mobile 필수 목록과 C11 bytes·lock·공개 UI API·CSS는 유지한다. 범위와 수용 기준은 [T-218](tasks/T-218-radix-library-unification.md#선택형-공통-차트애니메이션-후속-수용-기준)을 따른다.

검증·원2 독립 리뷰·정확 CI와 소비자 버전/참조 전파는 진행 중이며 이미지·운영 수용으로 합산하지 않는다. CI 순서 감사는 마지막 별도 단계다. 이하 이전 후보와 실패 기록은 당시 사실로 보존한다.

## 2026-11-13 — Radix alias identity 후보2

bb7e의 literal 수정과 정확 CI4개/15job SUCCESS, B의 P2 BLOCK·Aquinas의 P2 CONDITIONAL은 당시 원문대로 보존한다. 별칭 요청 이름·npm 선언 대상·현재 workspace lock 실제 identity에 기존 Radix/native 금지와 registry exact 버전을 연결했다. 실제 tools CLI alias 경계15 FAIL/4 PASS→19 PASS, 버전5 FAIL/2 PASS→7 PASS 및 전체 정책193 PASS다. 실제 Manager048 source/lock/모든 file vendor/canonical의 정상 앱·common UI vendor alias·무관 alias는 전후0, Radix/scoped alias와 합성 버전 drift는0→1이다.

독립 B/Aquinas의 source2 재검토·새 exact CI·최종 non-Map codepin 전파는 미완이다. versions/lock/정책/C11·runtime/CSS와 기존 앱/Map은 바꾸지 않았다. 아래 phase1·bb7e 이력은 그대로 유지한다.

추가 정상 constructor alias의 prototype 오인을 별도 RED로 확인해 정책 자체 키만 대조하도록 제한했다. 초기193 PASS 원문을 유지하며 최종 전체194 PASS/skip0·38.243초와 같은 최종 코드의 실제 Manager12회 대조를 별도로 고정한다.

## 2026-11-13 — 통합 Radix import guard 후보

통합 radix-ui의 앱 직접 import 우회를 실제 중앙 CLI에서 재현하고 root/하위 경로를 기존 AST 검사에 추가했다. 같은 25개 회귀는 수정 전18 FAIL/7 PASS, 후25 PASS이며 전체 정책159 PASS다. web 공통 wrapper·내부 전이 Radix와 native tokens 경로는 유지한다. tools와 UI/tokens의 생성 checker source만 동기화하고 버전·lock·봉인된 C11은 바꾸지 않았다.

이 후보는 구현자의 검증이며 독립 리뷰·정확 CI·소비자 전파는 미완이다. reusable guard는 common-ref의 tools 코드를 실행하므로 이전36 고정 호출과 기존 C11 내장 checker는 자동 수정되지 않는다. parent가 별도 최종 일관성 단계에서 non-Map 호출 ref를 갱신하고 검증해야 한다. 앱·Map·운영·CI 순서 분석은 이번 변경 범위 밖이다. 아래 기록은 당시 상태로 보존한다.

## 2026-11-13 — 공식 shell token 후보5 검증 중

8a2c의 81개/CI 성공과 원 A4/B4의 미해결 BLOCK·CONDITIONAL을 보존한다. 공식 shell-quote의 실행 파일/data token과 whole RUN 연산자 검사를 적용하고 잠긴 두 parser fixture를 동결한다. 정본 runtime·독립 재검토·새 정확 CI 전 merge·도구 ref 소비자 출판은 대기한다. CI 순서 최적화·공개 C11 재pack·운영 적용은 범위 밖이다.

# 현재 작업 재개

## 2026-11-13 — 정확 Node/npm 도구 후보

후보3은 e1d0의 62/CI 성공 및 A2/B2 BLOCK을 보존하고, 공식 INI 전역 boolean·shell 경계·physical 기본 registry를 조치한다. 새 정확 source/lock/module fixture와 정본 runtime·독립 재검토는 이전 결과와 구분한다.

[ADR-018](adr/018-exact-node-npm-build-toolchain.md)의 private anchor/runtime 검사와
Node 내장 runner와 잠긴 공식 INI·shell parser dependency·reusable 선택 입력을 구현한다. Common private ini·shell-quote 두 도구 dependency 추가 외 기존 lock 항목과 소비자 graph·C11/공개 패키지는 보존한다.
로컬 freeze commit은 검토 입력이며 publish·merge는 독립2리뷰·정확 CI gate 완료까지 보류한다. 설치·전체 build는 저용량 환경에서 실행하지 않는다.
현재 사실 출판/운영 수용 기록과 미실행 native/EAS/store는 아래 이력대로 보존한다.
CI 순서 정비는 마지막 별도 작업이다. c4cc의 원 CI47과 A의 P2 네 건·확정 공격7 RED를 보존하고, 유효 force/strict와 미지원 Docker·selector 거부의 후보2를 별도 검토한다.

## 2026-11-12 — Transport Geo형 메뉴·지도 운영 수용 후 최종 문서 출판

현재 실제 수용 앱은 Manager·Concierge·Pinvi·Weather·Geo·Transport 6개다. Transport 최신 PR186의 mergef30/image0ac은 공식 SDK508 관리자 단독 교체와 첫 정상 세션9개를 통과했다. PC 왼쪽256px 세로 메뉴·모바일 왼쪽296px 드로어, 실제 PNG decode2+2·zoom7→8·9폭/11행·Pretendard·로그아웃 후 보호401을 확인했다. [최종 정산](reviews/adversarial/2026-11-12-consumer-sdk-final.md#최종-운영-수용-6개-정산)과 [배포 영수증](reviews/adversarial/evidence/2026-11-12-frontend-deployment-receipt.json)이 현재 근거이며 이전184/185 실패는 원문 그대로 보존한다.

다음 작업은 이 사실 delta의 동일 원 A/B 독립 검토·정확 CI·Common PR50 마감, 이어 Geo의 단일 MD 최종 PR 마감이다. 이후 Transport 남은 PR·빌드 체계를 Map 수준으로 정리하고 전체 프로젝트 빌드·CI·테스트를 일관화한다. CI 실행 순서 최적화는 가장 마지막에 한다. T-218은 IN_PROGRESS다. 시작 파일은 [최종 정산](reviews/adversarial/2026-11-12-consumer-sdk-final.md)이며 문서 검증4종을 실행한다. 원2리뷰·정확 CI가 미완료면 출판하지 않는다.

Map 추가 소스·빌드·이미지·배포는 사용자/Claude 별도 범위다. native 실기기/EAS/스토어는 NOT_RUN이다. C11 UI0.2.0/tokens0.1.1과 기존 산출물은 재발행하지 않는다. toolchain 차이와 실제 ARM 영수증 필드 차이는 후속 일관화에서 조치한다.

이하 이전47a 시점 재개 스냅샷:

## 2026-11-12 — 소비자 7개 주 이관 머지·운영 6개 수용

공통·원본 라이브러리 5개와 앱 7개의 주 이관 PR을 모두 머지했고 fetched main의 전체 tree를 최종 검토 입력과 대조했다. [소비자·SDK 검토 기록](reviews/adversarial/2026-11-12-consumer-sdk-final.md)에 원문·불변 입력·SHA256을 보존한다. 이전 BLOCK과 미실행 상태는 당시 기록으로 유지한다.

현재 실제 배포와 정상 계정 수용까지 확인한 앱은 Manager·Concierge·Pinvi·Weather·Geo·Transport 6개다. Concierge는 merged f2db의 새 이미지와 공통263개 파일, 실제 로그인·표·폼·모바일·Pretendard·VWorld34응답200·로그아웃·보호 API401을 확인했다. Pinvi 공식 paired rebuild는 merged dd3b를 committed했고 DB·보존 Map pin·실제 이미지297개 파일을 확인했다. 실제 로그인200·VirtualTable·모바일375/1280·Pretendard·VWorld15응답200·로그아웃204·보호/이전쿠키 API401과 cleanup도 통과했다.

Geo ARM64 이미지 빌드는 exit0으로 끝났다. Weather는 공식 SDK590 경로의 새 이미지·current·기존 환경 보존과 실제 로그인·표·모바일·Pretendard·타일40개200·로그아웃 수용을 마쳤다. Geo도 공식 dry-run/confirm/current/verify0·새 image82c7·공통263개 파일과 실제 로그인/표37행/검색/모바일/폰트/주소 검색/지도9응답200/logout/보호401을 확인했다. Transport는 공개936/image3262의 단계별13개 수용에 이어 최종 관리자47a/image3f207의 공식 SDK508 단독 교체와 단일 정상 세션9개 수용을 완료했다. 실제 PNG36개·bitmap decode2+2·zoom7→8, 7개 폭/9행·메뉴·실제 Pretendard·로그아웃303→보호401을 확인했다. 원본37개 운영·13개 QA와 이전6b75 실패는 [배포 정산](reviews/adversarial/evidence/2026-11-12-frontend-deployment-receipt.json)에 별도 연결한다. Manager UI candidate589와 Mounts 순서 오탐590은 두 독립 SOURCE PASS·정확 CI 후 머지했다. source 검토·SDK 설치·실제 앱 수용을 구분한다. 다음은 이 사실 delta의 원 A/B bounded facts3 검토·정확 CI·PR50 출판이며 toolchain·build ecosystem·CI_LAST 후속은 별도다. T-218은 IN_PROGRESS를 유지한다. 모바일 Expo SDK58 네 패치와 필수 Expo Doctor는 [필수 라이브러리](standards/frontend-libraries.md)에 추가했고 C11 산출물 bytes는 유지한다.

Map의 추가 빌드·배포는 최신 사용자 지시로 Claude의 별도 작업에 맡긴다. 이미 머지한 Map1496은 보존하고 이 작업에서는 Map 소스·이미지·current·pin을 더 바꾸지 않는다.

이하 시점별 스냅샷:

## 2026-11-12 — Common49와 FocusScope2 원본 머지·최종 독립 증거

- Common exact2d4579b의 원 A/B COMMON7은 모두 PASS·신규0이며 Doctor finding은 각 원 리뷰어가 FIXED를 확인했다. 정확 frontend/docs/packages/selftest/Python workflow가 모두 성공했다. 실제 C11 packed browser65·두 builder 및 UI/tokens 전체 SRI 일치를 확인했다.
- Common PR49 mergee8ed3ae, Scope PR1 merge408bb40을 fetch해 reviewed source/delivery와 각각 전체 tree 동일을 검증했다. UI0.2.0/tokens0.1.1은 이제 출시 산출물이므로 같은 버전의 다른 bytes 재발행을 금지한다.
- Scope source1752/delivery01e의 원 A/B input2도 모두 PASS·신규0이다. source38·Storybook17, actual packed17, 원 A actual browser20 및 원 B CJS/ESM38 각각의 범위를 구분한다. Build·집중 regression·SSR·Chromatic 모두 SUCCESS다.
- 원문·불변 입력을 byte 동일하게 보존하고 각각 SHA256 receipt를 추가했다. 이전 Common6 Doctor BLOCK/CONDITIONAL·Scope1 fieldset CONDITIONAL은 역사 그대로 유지한다. Geo43/Concierge50/Mapf55의 원 A source finding도 후속 직접 검증으로 FIXED다.
- 앱별 C11 최종 브라우저·CI·새 Manager 공식 candidate SDK 원 A/B 검토·각 앱 PR 머지·merged SHA 이미지와 실제 화면 수용은 계속 진행 중이다. 운영 신규 배포는 아직0건이다.

이하 당시 스냅샷과 이전 이력:

2026-11-12: [T-218](tasks/T-218-radix-library-unification.md)을 계속 진행한다. C10/2d의 일반 정책175·UI101·tokens9·도구400(399 PASS/1 SKIP)과 packed browser 증거를 보존했다. 원 A/B가 required Doctor의 반복 includes3경고를 지적해5715e94의 사전 Set/Map으로 수정했다. 같은80파일3 warning/exit1→0/exit0, prepare41/실제3lock 경로 PASS이며 원 A/B bounded closure와 새 exact CI는 후속이다.

원 Scope1/f97의 plain9 실제 packed browser는 원 A/B가 확인했지만 A-SCOPE-P2-01 disabled-fieldset 잔여를 정식 연기하지 않고 fix.2로 수정했다. 새 preferred source1752a53·고유1.3.1+kortravel.fix.2·33,511bytes·SHA2561ca0487·SRIv3Xwe를 동결한다. MIT/src/provenance/전체 dist hash와 Node22 실제 NPM 버전/ESM/CJS를 확인했고 원본38 PASS다. fix1과C10은 보존하며2차 source/packed browser·두 리뷰·fork CI와 실제 앱 수용은 별도 gate다. C11은 producera354813에서 새 engine2와 UI/tokens policy 버전만 갱신하여 한 번 pack했다. 정책175/UI101/tokens9/Doctor80파일0/도구400(399 PASS·1 SKIP), scanner1380발견0·정확예외32/4, 문서831/링크3152오류0을 확인했다. UI/tokens 자체 실행/CSS·checker는 C10과 같지만 외부 엔진은 변경되므로 최종 새 modal 검증이 필요하다.

원 소비자1 A/B BLOCK은 그대로 보존했다. Geo43c4a7f Button 위임은5회귀3 FAIL→5 PASS·전체294, Concierge50e707b checkbox identity는2 FAIL→2 PASS·Chromium4·전체396, Mapb102/f55는 stale CI/문서 보관과 Button 전달을 수정했다. 각 원 리뷰어 재확인·최종 C11 실제파일/guard/build/browser/CI가 필요하다. Managerb86e6aa의 UI-only 후보 적용은 배포 선행이며 두 독립 source검토·full backend CI 후 공식 경로로 설치/배포한다.

지도32·serde1·Lightning1은 두 독립 리뷰/CI 후 mergeae1e209/21d1c7/f24bb66·reviewed tree 동일을 확인했다. Scope fork와common49·앱은 미머지, 운영 신규 배포0건이다. 출시된 같은 버전 재발행은 금지하며 미출시 UI0.2.0/tokens0.1.1의 최종 merge 뒤 artifacts를 동결한다.

이하 이전 작업 이력:

## 2026-10-27 — Common47 병합·소비자 후보 UI32 수용

Common47 최종44d7 CI8 SUCCESS·J/W 독립 두 리뷰와 main aa232ad의 전체 tree 동일성을 확인했다.
Transport6913의 정규 dev.9 채택·실제 Next 후보 UI32 PASS는 [수용 정산](reports/2026-10-27-common47-consumer-ui-closure.md)에 기록했다.
최종 runtime은 같은 성공 빌드의 복제 재실행이며 새 빌드가 아니다. 공개 TLS·Transport 배포·운영 CPU/RSS는 미수용이다.
T-217은 외부 선행 때문에 IN_PROGRESS를 유지하며 다음은 소비자 공개 검증·배포 gate 정산이다. 아래 기록은 당시 상태다.

## 2026-10-26 — 로그인 후보 CI 정렬

원 f0b60bb CI 4실패를 보존하고 시험 식별자/예시 표기와 smoke dev.9 참조만 정렬했다.
제품·pack b738은 그대로이며 새 CI와 독립 delta리뷰를 기다린다. [T-217](tasks/T-217-login-hydration-readiness.md)의 공개 UI 수용은 별도다.

## 2026-10-26 — 로그인 hydration 경계 제품 후보

[T-217](tasks/T-217-login-hydration-readiness.md)의 dev.9는 초기 native disabled와 준비 후 기존 제출 계약을 유지한다.
원 2FAIL을 보존하고 최종 UI79/tokens7·타입/빌드·정규 tarball 설치/SSR을 확인했다.
다음은 독립 두 리뷰·CI와 별도 Transport 채택이다. 실제 공개 UI와 운영 변경은 없다.

## 2026-10-26 — 로그인 폼 hydration 준비 경계 착수

[T-217](tasks/T-217-login-hydration-readiness.md)의 SSR·초기 hydration 중 기본 제출 차단을 별도 후보로 준비한다.
실제 차단 경로 POST /login 관측과 상세 hydration 원인은 구분한다. 구현·pack·소비자 채택·독립 리뷰/CI는 미완이다.

## 2026-10-25 — 남은 높이 지도 작업면 후보

C-MAP-01의 additive UI dev.8을 구현했다. [계약](standards/map-controls.md)과 [검증 기록](reports/2026-10-25-map-workspace.md)을 따른다.
후보80b97f2의 CI와 James 독립 리뷰는 통과했고 Popper가 재현한 빈 boolean 슬롯의 불필요한 공간 예약을 수정했다.
제품a74ac80의 WSL UI76개·타입과 fresh Docker UI76·tokens7·타입/빌드가 통과했고 정규 pack71d9f6ce…를 소비자에 인계했다.
다음은 최종 CI·두 독립 재리뷰와 소비자 고정이며 운영 변경은 하지 않는다.

## 2026-10-24 — 공용 지도 작업면 후보

Map Feature 작업면을 common으로 추출하고 Map/Transport/Weather 소비자에 연결한다. 종류 아이콘·30px 필터·지도/목록 탭·건수+좌표/줌·상세 오버레이를 공유한다. [계약과 검증](standards/map-controls.md). UI54·Weather 소비자 반응형2 PASS, 소비자 정확 커밋/CI/최종 리뷰는 진행 중이다. 다음은 소비자 채택 후보 고정과 남은 검증이며 운영 빌드·배포는 사용자 지정 다른 에이전트가 수행한다.

설치 산출물 CI의 옛dev.6 참조를dev.7로 갱신했다. WSL tarball 설치와 Next webpack/Turbopack 빌드 PASS이며
소비자 고정 tarball은 동일하다. Transport 순수 UI는 PR127로 main34f8fab에 반영했고 Map live UI 검증은 진행 중이다.

## 2026-10-23 — workspace 갱신 CPU 후보

공유 daemon의60초 metadata 갱신에서 JSON/serdes·job snapshot 지문 비용을 관찰했다.
[가이드 §20](runbooks/dagster-adoption.md#20-daemon-workspace-metadata-갱신-주기)의 명시적
180초 opt-in 후보는 원240초 실패 유예·CLI·pool·신호 처리를 유지한다. 원SDK 경계와
기존 pool 집중49 PASS/Ruff PASS는 작성자 검증이며 전체·wheel·독립2리뷰·CI는 진행한다.
소비자 배포/CPU·RAM 저감·작업 신선도 수용은 아직 NOT_RUN, 전역T-319 미완이다.

## 2026-10-18 — Common38과 native webserver 통합 후보

이 후보는 PR38의 061008f와 main f914873(Common41 제품89291f3)을 일반 merge한다.
daemon-pool/정식 daemon CLI/SQLAlchemy plugin과 native webserver/정식 alias를 한 wheel에
보존한다. workflow는 두 선택 extra를 함께 검증하고 기존 daemon profile의 SDK .24,
SQLAlchemy2.0.54를 유지한다. 기존 외부64 package entry는 같고 webserver18개만 추가됐다.
원92d pool 소스와 main webserver·주소 소스는 각각 byteexact다.
최종 wholewheel·독립2리뷰·CI·소비자 통합은 이 후보의 정확 HEAD별로 정산한다.
운영 수용·Daemon OFF·Track1·2 우선 및 그 후 collector CPU/RSS 순서는 바꾸지 않는다.
아래 기록은 각 시점의 이력이며 main 기반41 wheel의 daemon 부재 설명도 당시 상태다.
검증: Python3.12.13 locked 전체599 PASS(156.00초), compile·Ruff PASS,
문서777개/2991targets·plan109 오류0. wholewheel63,151B/SHA1abf0547…,
Python16개/RECORD23행/두 CLI·plugin 등록과 core lazy import를 별도 설치에서 확인했다.
작성자는 독립 리뷰어가 아니며 최종2리뷰·CI·소비자/운영 수용은 별도다.

## 2026-10-18 — native 제출 timeout 정책 보존

제품89291f3은 native Pool.recreate로 creator/options/connect listener를 계승한다.
운영 조합 .24/.29.24/SQLAlchemy2.0.54 및 .25에서 SQLite51/전용PG58, locked565 PASS,
[가이드](runbooks/dagster-idempotent-launch.md)에 원a68 timeout1FAIL·후속 wheel을 보존했다.
다음은 root의 독립2리뷰/최종CI·소비자 수용과 미머지 Common38 wholewheel 통합이다.
이 main 기반 wheel에는 daemon pool이 아직 없으므로 기존 daemon wheel을 대체하지 않는다.
운영·provider·worker·Daemon은 NOT_RUN이며 아래는 시점별 기록이다.

## 2026-10-18 — PostgreSQL 제출 연결 fencing

두 번째 P1(lock session 유실 뒤 stale enqueue)을 제품a68d049에서 native run-storage
동일 물리 connection adapter로 보강했다. 두SDK SQLite48/ownedPG53, locked562 PASS와
새 wheel14source/21RECORD·정식 console alias를 작성자가 확인했다.
[가이드](runbooks/dagster-idempotent-launch.md)에 원 실패와 먼저 남을 수 있는 native
eventlog 시도/권위 run상태를 구분했다. 다음은 post-fix 독립2리뷰·최종CI·소비자 수용이다.
운영·실provider·worker·Daemon 실행은 없으며 기존 OFF 정책을 유지한다.

## 2026-10-18 — native 제출 경합 보강

초기23e의 독립 P1(run 한 개여도 stale submit이 STARTED를 QUEUED로 덮음)을 수용해
제품2704830에서 fresh status/submit을 run별 OS/session lock으로 직렬화했다.
SQLite .24/.25 각44, 전용 ownedPG 각45+추가3, locked 전체558 PASS와 새 wheel 설치·14source/20RECORD 검증을 작성자가 확인했다.
[가이드](runbooks/dagster-idempotent-launch.md)에 원 실패·명시 busy 재시도·지원 제한을 남긴다.
다음은 post-fix 두 독립 리뷰와 최종 CI/소비자 gate다. 운영·provider·Daemon은 미실행이다.

## 2026-10-18 — native 멱등 제출 후보

[Common41 가이드](runbooks/dagster-idempotent-launch.md)의 opt-in schema/같은 프로세스 CLI와
native 영속 run ID를 구현했다. .24/.25 각41 집중 PASS, locked553 PASS는 작성자 범위다.
UNKNOWN 원문은 보존한다. 다음은 최종 전체·CI와 작성자를 제외한 두 독립 FULL 리뷰,
소비자 pin/BFF/UI 연결이다. 운영·provider·daemon은 실행하지 않았고 OFF 정책은 유지한다.
아래 기록은 각 시점의 이력이다.

## 2026-10-18 — Common38의 최신 main 정합 후보

PR38 원92d5cf1에 main27cd146을 별도 branch에서 일반 merge했다.
daemon-pool과 reverse-address extra를 합치고 workflow에서 둘을 설치한다.
기존92d의 의존 version/artifact와 daemon pool/CLI 소스, main의 주소 모듈·테스트는
바이트 그대로 보존했다. lock은 기존92d package64개에 main의 고정 VWorld package1개만
추가했다. 격리된 locked 환경에서 관련72 PASS·Ruff·문서 링크·plan을 확인했다.
새 통합 후보의 두 독립 리뷰·CI·원격 PR38 반영/병합은 아직 후속이다.
기존 운영 수용·daemon OFF·Track1·2 선행과 수집기 최적화 순서를 변경하지 않는다.

## 2026-10-18 — 주소 갱신 summary 후속

제품522525a의 두 독립 FULL SOURCE PASS·OPEN0와 CI8 SUCCESS를
[최종 원문·정산](reviews/adversarial/2026-10-18-address-summary-closure.md)에 보존했다.
전체514·새 wheel28·도구334/3SKIP 범위를 구분한다. 소비자 새 pin·CI/UI와 운영은 별도다.
아래 구현 당시 대기 문장은 당시 이력이다.

Transport86 r2의 현재 원천 제외 후에도 최근 정상 확인 시각이 남는 P2를 공통 엔진에서 보정한다.
현재 source와 좌표가 같은 결과만 MAX에 포함하고 과거 행·동일 좌표 마지막 정상일은 보존한다.
작성자 반례 5 FAIL→주소 엔진 28 PASS. 전체 검증·CI·두 독립 리뷰 및 Weather/Transport pin 갱신이
다음 단계다. 운영 적용과 수집기 CPU/RSS 개선 완료로 해석하지 않는다.
사용자 순서에 따라 Track1·2 전체 완료 뒤 수집기 최적화를 진행하며 Daemon OFF는 유지한다.

## 2026-10-16 — Common36 native 격리 복구 실제 완주

[새 native 실제 종결](reviews/adversarial/2026-10-16-common36-native-live-closure.md)은 원 SDK1.13.24/Common5d2에서
bootstrap 직렬 초기화→fault1→공식 부모 실패→child1SUCCESS→control2 STARTED를 유지한 센서별2tick→release/SUCCESS2→정상stop을 검증했다.
원 ARM 부분 증거와 native 초기화 실패/cleanup은 보존하며 과거 결과를 바꾸지 않는다.
이번15 gate PASS는 WSL native amd64 논리 통합 범위다. 소비자 운영/live UI·CPU/RSS·병합과 전역T319는 별도다.
아래는 각 시점의 이력이다.

## 2026-10-16 — Common36 실제 격리 lab 부분 증거

[역사 부분 검증](reviews/adversarial/2026-10-16-common36-historical-partial-closure.md)에
r2 fault1→공식 부모 FAILURE→child1SUCCESS와 사후 센서별2tick/추가child0를 보존했다.
control들은 그 tick 전에 이미 SUCCESS여서 원 동시 보호 LIVE gate는 HOLD다.
r2 controller 실패·r3 timeout/backgroundOOM·별도 cleanup을 성공으로 덮지 않는다.
제품5d2/소스 A·C PASS는 그대로이며 native amd64 계획은 조사만 했다.
다음은 남은 동시 보호 검증 계획 검토·Weather 실제 live UI34/소비자 gate다.
전역 T-319 IN_PROGRESS·PR36 draft/미병합을 유지한다. 아래는 각 시점의 이력이다.

## 2026-10-16 — Common35 기준선 문서 통합

## Common36 소스 리뷰 종결 (2026-10-16)

PID1 leader clock 고정5d2/제품a34cbd8의 두 독립 A/C FULL4 SOURCE_PASS·OPEN0와 후보CI8SUCCESS를 [통합 판정](reviews/adversarial/2026-10-16-pid1-leader-clock-closure.md)에 보존했다. 실제 Common36 lab 재드릴·소비자 이미지/활성화·운영 효과/병합과 전역T319는 후속이다. closure는 제품/규범 변경0이다.

Common34 최종4ad615e 위로 Common35를 다시 올려 두 리뷰 원문·통합 보고서와
활성화 전제 §15를 함께 보존했다. 제품/테스트/의존성 packages tree는 검토03396709와
동일하다. 초기 closure58d2426의 CI8SUCCESS는 그 SHA의 이력이며 새 HEAD CI는 별도다.
PR35는 Common34 feature를 base로 하는 draft를 유지한다. Common34 병합 뒤 최종 main
대상/정확 source pin·소비자 전이/실제 복구·live gate를 따로 정산한다. 운영 변경0이다.

## 2026-10-16 — Common35 다중 job 재시도 소스 리뷰 종결

고정03396709의 두 독립 subagent FULL9 PASS/OPEN0와 CI8SUCCESS를
[통합 보고서](reviews/adversarial/2026-10-16-multi-job-retry-closure.md)에 보존했다.
이번 원문/기록 종결은 제품을 바꾸지 않는다. 다음 작업은 최종 문서 HEAD CI 확인과
PR35 병합 판단이며, 소비자 pin·센서 전이·실제 복구/성능/live는 외부 선행이다.
T-319 전역 상태는 IN_PROGRESS다. 아래 문단은 각 작성 시점의 이력이다.

## 2026-10-16 — Common34 독립 리뷰·문서 정산 완료

제품 d1aa와 문서7f915의 A/C 독립 최종 PASS·열린 P0/P1/P2 0을
[최종 판정](reviews/adversarial/2026-10-16-native-incarnation-closure.md)에 보존했다.
A의 외부 launcher P1과 C의 활성화 전제 P2는 FIXED다. C의 철회된 PASS 초안·정정
BLOCK·후속 FIXED 원문은 모두 바이트 그대로 남겼고 초안을 최종 승인으로 세지 않는다.
이번 closure는 제품/§15 규범 변경0이다. 새 closure HEAD CI 확인과 소비자 운영 gate는
별도이며 전역 T-319 IN_PROGRESS·기본 STOPPED를 유지한다.

## 2026-10-16 — Common34 활성화 전제 문서 보완

C의 정정 리뷰 C-P2-01을 수용해 [가이드 §15](runbooks/dagster-adoption.md#15-컨테이너-재시작-뒤-native-실행-정산)에
singleton/exclusive origin·overlap 미지원·serial 교체의 구 init/worker/cgroup 소멸 증거를
활성화 전제로 명시했다. 제품·기본 STOPPED·핀·이미지는 d1aa와 같다.
새 immutable 문서 delta의 C-P2 재검토와 A 독립 재검토·최종 CI가 후속이며,
C 최초 PASS 초안을 최종 승인으로 세지 않는다. 소비자 운영 검증은 별도다.

## 2026-10-16 — 다중 job 인프라 재시도 후보

기존 단일 retry factory와 같은 엄격 판정을 공유하는 다중 factory를 추가했다.
최대100개 초기 failure page·tick budget/cursor를 공유하고 요청은 한 tick 최대1개다.
[가이드](runbooks/dagster-multi-job-retry.md)를 따른다. Python443/관련78·별도1.13.24 관련161,
core-only3.11 wheel/설치 source를 확인했다. 두 독립 리뷰·CI·소비자 pin/센서 전이·
실제 복구/CPU/RSS/live는 후속이며 중앙 native 설정과 Common34 정산 소스는 유지했다.

## 2026-10-16 — proxy 환경 우회 P2 후속 수정

독립 리뷰의 실제 loopback CONNECT/정상 오인 반례를 반영해 새 gRPC 채널에서 proxy를
명시 비활성화했다. 전체338PASS/새60PASS·별도1.13.24 60PASS와 새 wheel 설치/
proxy 격리 회귀를 확인했다. 원문·초기 manifest는 보존하고 post-fix 두 리뷰·CI·
소비자/운영 채택은 아직 후속이다. 기존 legacy API의 동작은 그대로다.

## 2026-10-16 — health 조회와 복구 분리 후보

Common31 phase와 Common32 strict HTTP를 보존한 feature 통합점에서 새 gRPC live/ready
API·quiet CLI를 추가했다. 기존 API는 유지하고 새 두 RPC는 하나의 논리4초를 공유한다.
health는 DB/run/프로세스 변경을 하지 않는다. 소비자 Manager override의 reaper/kill
제거·복구 경계 이관과 실제 적용은 별도 작업이다.
[가이드 §14](runbooks/dagster-adoption.md#14-생존정의-준비-조회와-복구-동작-분리)를 따른다.
로컬 wheel/합성 CLI 수치는 운영 절감 효과가 아니다. 두 독립 리뷰·CI·소비자 채택은 후속이다.

## 2026-10-16 — HTTP 상태 줄 부정 응답 보강

초기 후보의 두 독립 리뷰가 상태 코드 뒤 SP 누락을 건강한 응답으로 오인하는 P2를 재현했다.
split 결과3요소를 요구하고 빈 이유 문구의 정상 응답은 유지했다.
전체 Python208PASS(신규48포함)·ruff·새 core-only wheel 설치/동일source·실제CLI3조건을 확인했다.
고정 post-fix의 두 독립 재검토와 CI·소비자 채택/실측은 후속이며 이전 결과를 덮지 않는다.
[계약](runbooks/http-health-probe.md)을 따른다.

## 2026-10-16 — 경량 HTTP 생존 점검 후보

[T-319](tasks/T-319-dagster-recovery.md)의 core-only HTTP 점검 함수·CLI와
[적용 가이드](runbooks/http-health-probe.md)를 추가했다. Python204PASS(신규44포함),
core-only wheel 정상 설치·실제 loopback CLI200/503·ruff·문서 링크/plan·도구336PASS/1SKIP를 확인했다.
두 독립 리뷰·소비자 exact pin/이미지·운영 healthy/CPU/UI는 후속이다.
이 후보의 기준 main은8d04353이며 별도 고정 phase 예약 PR을 포함했다고 주장하지 않는다.
소비자는 예약 개선을 보존하는 통합 commit을 다시 고정하고 관련 회귀를 수행해야 한다.

## 2026-10-15 — 고정 phase 예약 분산 독립 리뷰 완료

고정 `41b672c`의 독립 FULL 2인 PASS / OPEN 0과 CI 8개 SUCCESS를 확인했다.
[원문·판정](reviews/adversarial/2026-10-15-scheduling-phase.md)을 후속 문서로 보존한다.
제품 Python 바이트와 Weather 소비자 pin은 그대로다. 소비자 운영 gate를 이 소스 리뷰로
대체하지 않으며 실제 배포·첫 tick·수집량·freshness·CPU/RSS·복구·live는 후속이다.
archive commit의 문서 gate와 최종 CI 확인 후, 소비자 운영 결과와 함께 병합을 판단한다.

## 2026-10-15 — 고정 phase 예약 분산 후보

T-319에 Dagster import 없는 `staggered_cron`과 적용 가이드 §13을 추가했다.
같은 일일 예약 횟수·간격·자정/월경계·DST 한계·coalescing 보존을 실제 SDK 달력으로
검증했고 Python 전체230PASS·core-only wheel 검증을 마쳤다. 두 독립 리뷰·CI·
소비자 pin/실제 수집량·freshness·운영 RSS/CPU 검증은 후속이며 아직 병합하지 않는다.
[검토 범위](reviews/adversarial/evidence/2026-10-15-scheduling-phase-manifest.md)를 따른다.

## 2026-10-06 — Map·PinVi 공통 Dagster 구현·재구축·live·머지 완료

[Common #28](https://github.com/digitie/kor-travel-common/pull/28) → [Map #1303](https://github.com/digitie/kor-travel-map/pull/1303) → [PinVi #576](https://github.com/digitie/pinvi/pull/576) 순서로 병합했다. Common·Map은 merge commit, PinVi는 main ruleset의 squash-only·linear history 정책에 따라 squash로 병합했다. PinVi 재구축 원본0058369와 검증 HEAD92d0f40는 remote tags codex/pinvi-map-runtime-20261006·codex/pinvi-map-reviewed-20261006 및 유지한 feature branch에 원본 이력을 보존했다. 저장소 설정은 변경하지 않았다. 최종 문서 포함 HEAD의 필수 CI, Common·Map main ancestry와 PinVi 보존 참조, 병합 tree 일치를 확인했다. 실제 paired 재구축, 두 독립 FULL 제품 리뷰·가이드 리뷰·최종 문서 리뷰, Chromium/Firefox×Map/PinVi live UI4건·8캡처, ACL40·D1 11건·D2 normal/attempt0·소유 fixture 정리·잔존0 검증을 완료했다.

머지 후 운영 API/UI/Dagster 여섯 이미지의 healthy 상태·설치 코드·배포 source·committed transaction이 기존 성공 증거와 같음을 실제 read-only 재확인했다. 최종 제품 Common a960bdb/Map1a3c467/PinVi0058369에 문서만 추가됐으며 재구축·장애 주입을 머지 HEAD에서 새로 실행한 것으로 집계하지 않는다. 격리 Map native raise/crash/stall·동시 정상 run·수동 복구는 관련 설치 코드/버전 불변 범위에 한정한다. 공유 운영 worker 장애 주입·운영 RSS 감소율은 미실측이다.

T-319/T-216의 외부 소비자 확대·운영 RSS 등 전역 잔여는 IN_PROGRESS로 유지한다. Common PNG는 UTF-8-only 검사 계약에 따라 고정 Map commit·Common Git history에 원본을 보존하며 검사 정책을 완화하지 않았다.

[머지 후 실제 상태 증거](reviews/adversarial/evidence/map-health-2026-10-05/final-postmerge-runtime-attestation.json), [가이드·실패·리뷰·수용 이력](reviews/adversarial/2026-10-05-map-health-closure.md). 아래 문단은 각 작성 시점의 이력이며 이 절이 최신 상태다.

## 2026-10-06 — Map·PinVi 공통 Dagster 실제 재구축·live 수용 완료

Common a960bdb, Map 1a3c467, PinVi 0058369의 제품113파일 두 독립 FULL 리뷰와 가이드 리뷰를 통과했다. 공용 Python은 bounded HTTP·경량 child health·실행 복구 정책을 제공하며 앱의 operation/lease/claim·비멱등 쓰기 계약을 유지한다. 요청별 응답4MiB/10초와 정리50ms, DB pool/step 제한·100개 batch를 적용했다. Map tick 조회의 오래된 batch history 정렬 지연은 상태 조건을 명시하여 native indexed LIMIT 경로로 줄였고 실제 summary/UI 복구를 확인했다.

운영 paired 재구축과 설치 source·관련 Common bytes·실제 이미지 identity·여섯 서비스 healthy를 검증했다. Chromium/Firefox×Map/PinVi 실제 UI4건과 캡처8개를 직접 확인했다. ACL40·D1 11건·D2 정상 수용/validator·소유 fixture purge1/7·잔존0/ACTIVE없음/BLOCKED없음까지 통과했다. Common의 ESM export를 읽기 위한 type=module은 별도 테스트 이미지 package.json에만 추가하고 실제 마지막 layer/semantic delta를 증명했다. 앞선 모든 실패·초기 BLOCK와 수정 후 PASS 원문은 보존한다.

격리 native Dagster에서 실제 raise·worker crash·stall/timeout 뒤 수동 재시도와 동시 정상 job을 확인했다. 최종 Map 운영 Dagster 이미지의 관련 설치 코드와 버전이 이전 격리 이미지와 같은지, 실제 최종 이미지 ID가 배포 기록과 맞는지 독립 검증했다. 이 결과는 해당 불변 코드 범위에 한정해 이어받는다. 공유 운영 DB의 worker 장애 주입이나 운영 RSS 감소율 실측으로 설명하지 않는다. 유한 응답·batch·동시성 구조와 합성 메모리 측정은 운영 RSS와 구분한다. 기존 인간 dirty checkout·외부 transport/HAProxy 후속은 보존한다.

다음 한 작업은 문서 포함 exact HEAD CI 통과 후 Common #28 → Map #1303 → PinVi #576 순서로 merge commit 병합하는 것이다. 제품 Git pin의 ancestry를 보존한다. 이 절이 현재 상태이며 아래의 진행 중/NOT_RUN 문단은 이전 시점의 이력이다.

[실제 검증·리뷰 원문과 실패 이력](reviews/adversarial/2026-10-05-map-health-closure.md), [공통 적용 가이드](runbooks/dagster-adoption.md).

## 2026-10-05 — metadata map의 serdes marker 차단 (진행 중)

99d8 고정 후보 재리뷰에서 library versions와 pointer dictionary의 typed marker가 경량 검증을 우회하는 P2를 확인했다. 다섯 reserved serdes marker를 거부하되 정상 Map default 이름 __repository__는 허용한다. 실제 isolated CLI 정상 default repository와 두 공격 응답, 모든 marker 회귀를 포함한 health65 PASS를 확인했다. 이전99 전체146 PASS는 이전 소스 증거이며 새 후보의 두 독립 FULL 리뷰·CI·운영 재구축/live가 남았다. [가이드 §10](runbooks/dagster-adoption.md#10-code-server-자식-로딩을-확인하는-경량-건강-점검)에 지원 경계를 보완했다.

## 2026-10-05 — 경량 health의 표준 metadata profile 보강 (진행 중)

독립 리뷰에서 e0b5e31 후보의 null/미등록 code pointer와 executable/entry point 잘못된 타입이 실제 Dagster 역직렬화에서는 거부되지만 경량 CLI에서는 정상 처리되는 P2를 확인했다. 기존 PASS/BLOCK 판정은 그대로 보존한다. module/file/package pointer와 nullable metadata 타입을 검증하고, stateful/custom typed metadata·알려지지 않은 필드는 실패로 판정한다. 지원 profile과 확장 방법은 [가이드 §10](runbooks/dagster-adoption.md#10-code-server-자식-로딩을-확인하는-경량-건강-점검)에 명시했다. schema 변경 후 전체 Python139 PASS, 실제 isolated CLI 7건을 포함한 health51 PASS를 각각 확인했으며 합산하지 않는다. 새 고정 후보의 두 독립 리뷰·CI·운영 재구축/live가 남았다.

## 2026-10-05 — Map code-server의 빈 reply 오인 방지 (진행 중)

T-319의 공용 `dagster_health`는 proxy SERVING 뒤 실제 `ListRepositoriesResponse` protobuf/JSON을 검증한다. Map 최신 main의 substring 점검이 빈/잘못된 reply를 정상으로 판정한 독립 적대 리뷰 반례를 반영했다. 전체 Dagster import 없이 설치된 생성 protobuf를 사용하며 각 RPC 4초·수신 4MiB·channel 정리와 fail-closed를 적용한다. [가이드 §10](runbooks/dagster-adoption.md#10-code-server-자식-로딩을-확인하는-경량-건강-점검)에 소비자 채택·재시작 정책 경계를 기록했다. 새 고정 후보 2인 리뷰·CI·실제 paired 재구축/live는 진행 중이다.

## 현재 상태와 다음 한 작업

## 2026-10-05 — Map·PinVi HTTP 최종 독립 리뷰

고정1f8e339의 두 독립 FULL 리뷰 PASS와 모든 finding FIXED, Python95/HTTP26·strict 타입·wheel·문서 도구 검증을 [최종 판정](reviews/adversarial/2026-10-05-map-http-closure.md)에 보존했다. 소비자 실제 재구축/live 및 공통 PR28 exact CI gate는 후속이다.

## 2026-10-05 Map·PinVi HTTP 후보

[T-319](tasks/T-319-dagster-recovery.md)의 HTTP 응답 cap·deadline·별도 정리 예산과 dev 의존을 보강했다. 신규 26개 HTTP 회귀가 통과했다. 두 독립 사전 리뷰 원문은 보존하고 고정 후보 전체 post-fix 리뷰·CI는 진행 중이다. 소비자 재구축·live는 해당 저장소 검증이며 현재 완료로 표시하지 않는다.


현재 상태의 정본이다. 정책은 [AGENTS](../AGENTS.md), 문서 선택은 [문서 지도](README.md), 상세 상태·선행은 [task 원장](tasks.md)을 따른다. 마지막 갱신: 2026-10-05, Codex.

## 현재 상태

2026-10-04 사용자 요청: [T-319](tasks/T-319-dagster-recovery.md) Python 실행 복구와 [T-216](tasks/T-216-dagster-operations.md) 공용 Dagster UI 코드·2인 리뷰·live UI·회귀·코드 후보 CI가 완료되었다. [최종 리뷰](reviews/adversarial/2026-10-04-dagster-recovery.md), common PR #24와 weather PR #72에 증거를 보존했다. 다른 소비자 확산과 운영 배포는 미실행이다.

사용자 요청 T-215 공용 로그인·메뉴·6개 실제 프로젝트 테마 예시를 구현했다. 최신 React/Next의 WSL 빌드·단위·tarball 설치·브라우저 검증, 두 독립 post-fix 리뷰와 후보 CI가 통과했다. [최종 리뷰](reviews/adversarial/2026-09-29-t215-wsl-post-fix.md)와 [PR #23](https://github.com/digitie/kor-travel-common/pull/23)이 evidence다. 기존 T-301 작업 checkout과 PR #22는 보존했다.

## 다음 한 작업

common #24·weather #72는 main에 머지되었다. transport 채택을 위한 Python `430a9e9`와 UI `0.1.0-dev.2`의 두 독립 리뷰·CI·격리 소비자 live UI가 통과했다. [common PR #25](https://github.com/digitie/kor-travel-common/pull/25)와 [최종 코드 판정](reviews/adversarial/2026-10-04-transport-adoption-closure.md)에 증거를 보존했다. transport PR #67은 머지 완료했다. 운영 shared coordinator 전환·worker kill·RSS 측정은 NOT_RUN이다. T-301 원본 변경은 보존한다.

## 시작 파일과 검증

[T-215](tasks/T-215-shared-login-menu.md), [예시 실행 안내](../packages/ui/examples/README.md), [최종 리뷰](reviews/adversarial/2026-09-29-t215-wsl-post-fix.md)를 확인한다. 일반 명령은 [개발 환경](dev-environment.md#6-검증-명령-사다리), branch·리뷰·merge는 [agent workflow](runbooks/agent-workflow.md)를 따른다.

## 유지할 제한과 외부 선행

- common 저장소만 수정한다. npm/PyPI에 게시하지 않는다. 공용 라이브러리는 GPL-3.0-or-later이며 기존 외부 원문의 출처·고지는 보존한다.
- 실제 소비자 build/e2e·MDX compile/render·baseline 등록은 해당 이관 task 소유다. Airport dark 예제는 예상 FAIL이며 T-431 외부 gate를 유지한다.
- T-020·T-021은 common의 GPL 결정·요청 문서 완료다. 외부 LICENSE 반영·소비자 채택을 완료로 세지 않는다. T-420·T-430·T-443과 pinvi mobile 예외 등 외부 상태는 각 상세 task에서 확인한다.
- 소비자 저장소·registry·외부 CI를 실행하지 않은 검증은 `NOT_RUN`으로 남긴다. 과거 조사 수치와 후보 값을 현재 정상값으로 사용하지 않는다.

## 인계 자료

[통합 계획](plan/integration-plan.md) · [architecture](architecture/README.md) · [standards](standards/README.md) · [ADR](adr/README.md). 역사·survey 전체를 시작할 때 통독하지 않는다.

## 2026-10-05 geo 대시보드 후속

[T-216](tasks/T-216-dagster-operations.md)의 `dev.3` 후보: 목록/상세·tick·검색·50행 pagination. 기존 작업 branch를 보존한다. [최종 판정](reviews/adversarial/2026-10-05-geo-common.md)에 두 코드 PASS·69 Python/48 UI·소비자 live와 실패 수정 원문을 보존했다. common PR26·Geo PR570의 문서 포함 최종 checks가 통과한 뒤 순서대로 merge한다. 운영 배포·RSS 측정·다른 소비자 확산은 후속이며 완료로 세지 않는다.

## 2026-10-05 PinVi 채택 후속

Common dev.6의 두 독립 post-fix PASS, UI50·tarball smoke와 PinVi 실제 N150 live 4PASS를 [최종 판정](reviews/adversarial/2026-10-05-pinvi-common.md)에 보존했다. [Common #27](https://github.com/digitie/kor-travel-common/pull/27)과 [PinVi #575](https://github.com/digitie/pinvi/pull/575)에 최종 CI/머지 게이트를 결박했다. 이후 운영 검증은 별도 배포 요청에서 진행한다. Common #26/Geo #570은 merge 완료. 운영 shared daemon/worker kill/RSS는 NOT_RUN이다. 기존 T-301 원본 변경은 보존한다.
