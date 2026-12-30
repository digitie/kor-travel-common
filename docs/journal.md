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

Ubuntu-26.04 WSL2 ext4, Python 3.14.4, Node 26.15.1에서 `python3 -B -X utf8 -m unittest discover -s tests -p 'test_check_versions.py'` 129건과 `npm run test:toolchain` 118건이 통과했다. [8개 앱 검사 방법과 두 묶음 원본](reviews/adversarial/2026-12-30-version-audit.md)을 기록했다. `python3 -B tools/check_versions.py <경로> --repo kor-travel-forest --mode fail --no-step-summary`로 잠금 3개를 확인했다. NOT_RUN 항목은 Forest의 새 정책 채택 이후 원격 CI, Renovate 설치 권한 확인, 보류한 새 패치 조합 및 strict mypy 전환, 운영 전환과 실기기 확인이다.

[분기 감사와 실행 명령](reports/drift-audit-2026-Q4.md) 및 [소비자 8개 기준 커밋](survey/README.md)을 확인했다. Python 3.14.4, Node 26.15.1, npm 12.2.3에서 `python3 -B tools/collect_manifests.py --input templates/manifests --check`와 소비자 시험 11건을 통과했다. Map 토큰을 제외한 설치 이력 확인은 NOT_RUN이다.

## 2026-12-30 — UI 1.18.0과 Python 1.19.0 후보 고정

[#372](https://github.com/digitie/kor-travel-common/pull/372) 병합본의 [화면 패키지](evidence/releases/ops-console-ui-1.18.0-catalog.md)와 [Python 패키지](evidence/releases/py-1.19.0.md)를 별도 빌드와 대조했다. 앱마다 이번 정책 고정 커밋과 제작 커밋을 구분한다. [통합 지도](integration-map.md)에 12월 30일 전환과 [기존 명령](standards/frontend-libraries.md)을 안내했다. Geo와 Concierge에 발행 예정일을 알렸다.

## 2026-12-30 — 공개 장소 정보와 화면·운영 검사

[Common #371](https://github.com/digitie/kor-travel-common/pull/371)은 UI·tokens·toast 1.17.0과 Python 1.18.0의 소스 후보다. [적용 범위](tasks/T-536-shared-contracts.md)와 [검토 결과](reviews/adversarial/2026-12-30-common-371.md)를 따른다. main 제작본의 해시를 대조하고 별도 카탈로그 변경을 병합하기 전에는 앱의 최종 배포 파일로 사용하지 않는다.

Ubuntu-26.04 WSL2, Node 26.15.1, npm 12.2.3, Python 3.14에서 검사했다. [재평가](plan/deferred-items-reevaluation.md)는 추적 파일을 대조했다. 이전 설치본의 우회 횟수, 실제 기기 및 새 운영 배포는 NOT_RUN이다. 배포 전에는 Manager와 Transport의 센서 정지·복귀 절차를 함께 검증한다.

## 2026-12-30 — 작업 원장 재검증 (#372)

회수 커서 호환과 중앙 경보를 확인했다. Forest 등록 뒤 다른 일곱 앱의 등록 전후 비교는 미확인이다. UI 1.16 별도 배포는 1.17 후보로 통합했다. [소비 앱 검증 기록](evidence/releases/common-117-consumers.md)에 시험과 미확인 범위를 구분했다. 열린 작업과 완료 작업의 합계는 자동으로 대조한다.

## 2026-12-26 — UI 1.16.0 후보 카탈로그

[#366](https://github.com/digitie/kor-travel-common/pull/366)의 병합 커밋에서 CI가 만든 세 패키지를 독립 빌드와 비교했다. [제작 기록](evidence/releases/ops-console-ui-1.16.0-catalog.md)에 입력과 검증 결과를 남겼다. 앱은 카탈로그 병합 커밋에 정책을 고정하고 Python 1.17.0을 유지한다. 정식 발행은 앱 검증과 배포 뒤에 한다.

## 2026-12-26 — UI·tokens·toast 1.16.0

글자만 키웠을 때 잘리거나 겹치는 입력 부품, 배지, 로그 목록, 지도 단추를 고치고, 상세 시트의 초점과 낮은 화면, 오류 안내의 줄 맞춤을 정리한다([T-535](tasks/T-535-next-ui.md)). 동작 이력의 진행 상태를 요청자와 동작 ID로 구분하고, 긴 지도 요약은 키보드로도 읽을 수 있게 했다. Python은 1.17.0 그대로다.

## 2026-12-26 — UI 1.15.1과 Python 1.17.0 정식 발행

여덟 앱의 배포와 [채택 기록](https://github.com/digitie/kor-travel-common/pull/368)을 확인하고 [화면 패키지 세 개](evidence/releases/ops-console-ui-1.15.1-catalog.md#발행)와 [Python](evidence/releases/py-1.17.0.md#발행)을 발행했다. 공개 파일 다섯 개를 다시 받아 제작본과 바이트 단위로 비교했고 각 태그가 제작 커밋을 가리키는지 확인했다. 다음 화면 작업은 [#366](https://github.com/digitie/kor-travel-common/pull/366)에서 이어간다.

## 2026-12-26 — UI 1.15.1과 Python 1.17.0 채택 시험

여덟 앱의 채택 PR이 모두 병합됐다. [검사 결과](evidence/releases/ops-console-ui-1.15.1-catalog.md#발행-전-시험)를 기록했다. 정식 발행은 배포 확인 뒤에 진행한다.

## 2026-12-26 — UI·tokens·toast 1.15.1 후보 카탈로그

[UI 1.15.1](evidence/releases/ops-console-ui-1.15.1-catalog.md) 후보의 제작본을 확인하고 카탈로그를 갱신했다. 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. Python은 새로 만들지 않고 1.17.0을 그대로 쓴다. 태그와 Release는 만들지 않았다.

## 2026-12-26 — UI·tokens·toast 1.15.1

1.15.0의 상세 머리글을 글자를 키운 좁은 화면에 맞게 고치고, 로그 화면의 실패 안내에 요청 번호를 더한다([T-534](tasks/T-534-next-ui-py.md#1151)). 1.15.0은 정식으로 발행하지 않는다. Python은 1.17.0 그대로다.

## 2026-12-26 — UI·tokens·toast 1.15.0과 Python 1.17.0 후보 카탈로그

[UI 1.15.0](evidence/releases/ops-console-ui-1.15.0-catalog.md)과 [Python 1.17.0](evidence/releases/py-1.17.0.md) 후보의 제작본을 확인하고 카탈로그를 갱신했다. UI는 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 태그와 Release는 만들지 않았다.

## 2026-12-26 — UI·tokens·toast 1.15.0과 Python 1.17.0

[#360](https://github.com/digitie/kor-travel-common/pull/360)로 구현하고 버전을 올린다([T-534](tasks/T-534-next-ui-py.md)). 오류 안내마다 요청 번호를 복사할 수 있고, 지도와 표의 단추가 휴대폰에서 가려지지 않는다. 수집 화면의 OpenAPI에 빠진 상태 코드를 더했다.

## 2026-12-26 — forest의 의존성 검사를 warn으로

내용이 다른 커밋의 CI 실행 두 개에서 막을 것이 0인 것을 확인하고 한 단계 올렸다([T-502](tasks/T-502-gate-promotion-enforce-fail.md#승격-기록)). 단계를 올리고 되돌리는 [절차](runbooks/gate-promotion.md)를 적었다. 채택 검사의 로그에 지금 단계(`mode=`)가 나온다.

## 2026-12-26 — UI·tokens·toast 1.14.0과 Python 1.16.0 발행

태그 네 개와 Release를 만들고, 공개한 파일을 다시 받아 [UI](evidence/releases/ops-console-ui-1.14.0-catalog.md#발행)와 [Python](evidence/releases/py-1.16.0.md#발행) 제작 기록과 대조했다. 모두 같다.

## 2026-12-26 — UI·tokens·toast 1.14.0과 Python 1.16.0 발행 준비

여덟 앱이 고정한 커밋과 묶음의 해시를 후보와 대조하고 [제작 기록](evidence/releases/ops-console-ui-1.14.0-catalog.md#발행-전-시험)에 적었다.

## 2026-12-25 — 배포할 때 일정과 감지기를 멈추고 되살리는 도구

transport, forest, weather, Map의 절차를 견줘 `tools/dagster_quiesce.py`를 만들었다([순서](runbooks/dagster-quiesce.md), [T-533](tasks/T-533-next-ui-py.md)). 일회용 Dagster 1.13.35에서 돌던 확인이 멈춤을 덮어쓰는 일과, `reset`이 놓친 시각을 바로 실행하는 일을 확인했다. 앱에는 아직 들이지 않았다.

## 2026-12-25 — UI·tokens·toast 1.14.0과 Python 1.16.0 후보 카탈로그

[UI 1.14.0](evidence/releases/ops-console-ui-1.14.0-catalog.md)과 [Python 1.16.0](evidence/releases/py-1.16.0.md) 후보의 제작본을 확인하고 카탈로그를 갱신했다. UI는 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 태그와 Release는 만들지 않았다. 앞 버전인 UI 1.13.1과 Python 1.15.0은 발행했고, 공개한 파일을 다시 받아 대조했다.

## 2026-12-25 — UI·tokens·toast 1.14.0과 Python 1.16.0

[#351](https://github.com/digitie/kor-travel-common/pull/351)로 구현하고 버전을 올린다([T-533](tasks/T-533-next-ui-py.md)). 수집 목록과 주기 바꾸기 창이 겹침 계산을 기다리지 않고, 마커 색의 정본을 두었다. 화면과 Python은 한 번에 올린다.

## 2026-12-25 — UI·tokens·toast 1.13.1과 Python 1.15.0 발행 준비

여덟 앱의 시험 결과를 [제작 기록](evidence/releases/ops-console-ui-1.13.1-catalog.md#발행-전-시험)에 적었다.

## 2026-12-25 — OpenAPI 예외 대조와 앱별 위반 수

기한이 연말이던 OpenAPI 예외 47건을 앱의 main과 대조해 17건을 지우고 30건의 이유와 기한을 고쳤다. 등록되지 않은 차이 14건을 더했다. 버전 예외 3건은 모두 풀려 지웠다([T-506](tasks/T-506-quarterly-drift-audit.md)). `check_versions`와 `ux_lint`의 오탐을 고치고 앱별 위반 수를 다시 셌다([T-502](tasks/T-502-gate-promotion-enforce-fail.md)). 결과는 [보고서](reports/2026-12-25-openapi-exceptions-and-gates.md)에 있다.

## 2026-12-25 — 규칙 문서를 지금 코드에 맞춤

[T-027](tasks/T-027-standards-after-reclassification.md)을 끝냈다. 화면, 반응형, OpenAPI, CI 규칙에서 초안 표시와 만들지 않은 도구, 앱별 옛 상태를 지웠다([#346](https://github.com/digitie/kor-travel-common/pull/346)).

## 2026-12-25 — UI·tokens·toast 1.13.1 후보 카탈로그

[UI 1.13.1](evidence/releases/ops-console-ui-1.13.1-catalog.md) 후보의 제작본을 확인하고 카탈로그를 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. Python 핀은 1.15.0 그대로다. 태그와 Release는 만들지 않았다.

## 2026-12-25 — UI·tokens·toast 1.13.1

1.13.0의 시트 밀기와 낮은 화면의 지도 출처를 고친다([T-532](tasks/T-532-ui-1-13-py-1-15.md#1131)). 1.13.0은 정식으로 발행하지 않는다. Python은 1.15.0 그대로다.

## 2026-12-25 — 앱의 색 정의 파일에 새 색을 더하는 길

채택 검사가 색 정의 파일을 따로 알지 못해, 앱이 그 파일에 새 색을 더해도 막았다. `--token-file`로 선언한 파일만 풀어 준다. `--palette`로 넘긴 파일을 모두 풀지 않은 까닭은 화면 규칙이 함께 든 `globals.css`를 넘기는 앱이 있기 때문이다. 패키지는 바뀌지 않는다.

## 2026-12-25 — UI·tokens·toast 1.13.0과 Python 1.15.0 후보 카탈로그

[UI 1.13.0](evidence/releases/ops-console-ui-1.13.0-catalog.md)과 [Python 1.15.0](evidence/releases/py-1.15.0.md) 후보의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 태그와 Release는 만들지 않았다.

## 2026-12-25 — UI 1.13.0과 Python 1.15.0

1.12.1과 1.14.1을 앱에 넣으며 찾은 것과 공개 지도 화면의 공용 틀을 한 버전으로 묶었다([T-532](tasks/T-532-ui-1-13-py-1-15.md)). 앱의 API 안에서 도는 수집은 보기만 한다. 첫 채택은 전기차 충전기 화면이 이 틀을 쓰는 transport #480이다.

## 2026-12-25 — 열린 할 일 대조

열린 할 일 141개를 공용 코드와 여덟 앱의 main에 대조해 99개를 닫았다. 대부분은 0.x 후보로 나눠 내고 채택하던 처음 계획이고, 1.x를 바로 발행하고 채택하면서 필요가 없어졌다. 수용 기준을 확인해 끝낸 것과 다른 방법으로 대신한 것을 제목에서 나눈다([규칙](tasks-rule.md)). 남은 42개는 [원장](tasks.md)에 있고 다음 버전에서 할 것은 [T-532](tasks/T-532-ui-1-13-py-1-15.md)에 모았다.

## 2026-12-25 — UI·tokens·toast 1.12.1과 Python 1.14.1 발행 준비

여덟 앱의 시험 결과를 [제작 기록](evidence/releases/ops-console-ui-1.12.1-catalog.md#발행-전-시험)에 적었다. 앞 버전 1.11.1과 1.13.1의 발행 결과도 각 제작 기록에 적었다.

## 2026-12-25 — UI·tokens·toast 1.12.1과 Python 1.14.1 후보 카탈로그

[UI 1.12.1](evidence/releases/ops-console-ui-1.12.1-catalog.md)과 [Python 1.14.1](evidence/releases/py-1.14.1.md) 후보의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 태그와 Release는 만들지 않았다.

## 2026-12-25 — UI 1.12.1과 Python 1.14.1

앱에 1.12.0과 1.14.0 후보를 넣어 보니 주기 바꾸기 창의 겹침 계산이 느린 서버에서 오래 걸렸다. 후보를 발행하지 않고 계산과 터치 화면의 높이를 고친 버전을 낸다([T-531](tasks/T-531-ui-1-12-py-1-14.md)).

## 2026-12-25 — UI·tokens·toast 1.12.0과 Python 1.14.0 후보 카탈로그

[UI 1.12.0](evidence/releases/ops-console-ui-1.12.0-catalog.md)과 [Python 1.14.0](evidence/releases/py-1.14.0.md) 후보의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 태그와 Release는 만들지 않았다.

## 2026-12-24 — UI 1.12와 Python 1.14 묶음

로그인 색과 메뉴에 이어, 미뤄 둔 표의 열 폭과 수집 표시를 한 버전으로 묶었다([T-531](tasks/T-531-ui-1-12-py-1-14.md)). 짧은 실행의 부하는 재지 않고 까닭만 표시한다. 재지 못한 긴 실행은 따로 표시해 측정 고장을 숨기지 않는다.

## 2026-12-24 — 관리자 로그인 색 시안

여덟 앱의 관리 메뉴와 로그인 화면을 비교하고, 메뉴 색 하나를 로그인에도 쓰는 설계와 안 두 개를 [T-530](tasks/T-530-admin-login-rail-tone.md)에 적었다. 소유자가 메뉴 자리와 단추에 색을 쓰는 안과 첫 메뉴 이름 "홈"을 골라 구현했다.

## 2026-12-24 — UI·tokens·toast 1.11.1과 Python 1.13.1 발행 준비

앱 일곱 개의 채택 PR에서 시험이 끝나 [UI 1.11.1](evidence/releases/ops-console-ui-1.11.1-catalog.md)과 [Python 1.13.1](evidence/releases/py-1.13.1.md)의 발행을 준비했다. 제작 기록에 시험 결과를 적고, 앱이 잠근 파일이 제작본과 같은 것을 확인했다. 제작 커밋과 카탈로그 커밋은 그대로라 앱의 고정값은 바뀌지 않는다. 다음 버전으로 미룬 화면 할 일 두 가지도 [T-526](tasks/T-526-ui-1-11-py-1-13.md)에 적었다.

## 2026-12-24 — UI·tokens·toast 1.11.1과 Python 1.13.1 후보 카탈로그

[UI 1.11.1](evidence/releases/ops-console-ui-1.11.1-catalog.md)과 [Python 1.13.1](evidence/releases/py-1.13.1.md) 후보의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 앞의 1.11.0과 1.13.0 후보는 발행하지 않는다. 태그와 Release는 만들지 않았다.

## 2026-12-24 — UI·tokens·toast 1.11.0과 Python 1.13.0 후보 카탈로그

[UI 1.11.0](evidence/releases/ops-console-ui-1.11.0-catalog.md)과 [Python 1.13.0](evidence/releases/py-1.13.0.md) 후보의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 태그와 Release는 만들지 않았다.

## 2026-12-24 — 겹침 빈도와 감지기 수집

수집의 겹침을 한 번의 계산 대신 지난 기록에서 고른 시간으로 여러 번 계산해 빈도로 알리게 했다. 실제 사흘에 기준에 닿은 수집 19개 가운데 3개만 알리던 것이 15개로 늘었고, 닿지 않은 29개 가운데 잘못 알린 것은 1개다([근거](architecture/overlap-forecast.md)). 감지기로 도는 수집은 앱이 대상의 요약만 넘기고 화면은 보기만 한다. 앱 채택에서 나온 고칠 점까지 [T-526](tasks/T-526-ui-1-11-py-1-13.md)으로 묶었다.

## 2026-12-24 — `av` 기준을 18.1.1로 낮춤

`faster-whisper` 1.2.1(최신)은 음성을 열 때 `av.open(metadata_errors=...)`를 부르는데 `av` 19가 그 인자를 없앴다. Concierge의 음성 전사가 이 때문에 실패해 [versions.json](../versions.json)의 `av`를 19.1.0에서 18.1.1로 낮췄다. 18.1.1, 18.0.0, 17.1.0, 16.1.0은 음성 파일을 열고 19.1.0은 열지 못하는 것을 CPython 3.14에서 확인했다. 18.1.1은 Python 3.11부터 되므로 Python 최저 버전 시험에서 `av`를 뺐다. `faster-whisper`를 올릴 때 `av` 19 이상으로 음성 파일이 열리는지 다시 본다.

## 2026-12-24 — common CI를 Python 3.14로

앱들이 3.14로 옮기기 시작해([T-519](tasks/T-519-python-314.md)) common의 CI와 재사용 workflow를 3.14로 올렸다. 3.14에서 실패하던 bytecode 시험 두 건은 명령 이름 대신 직접 컴파일한 결과와 비교한다. 패키지의 `requires-python`과 카탈로그는 그대로이고 릴리스는 만들지 않는다.

## 2026-12-24 — UI·tokens·toast 1.10.0과 Python 1.12.0 발행 기록

제작 커밋 `921bb02bf8ca`에 태그 네 개를 달고 Release를 만들었다. 공개한 파일을 다시 받아 [UI](evidence/releases/ops-console-ui-1.10.0-catalog.md)와 [Python](evidence/releases/py-1.12.0.md) 제작 기록의 해시와 대조했고 모두 같다. Map의 시험 결과는 PR의 CI까지만 끝난 것으로 고쳐 적었다.

## 2026-12-24 — UI·tokens·toast 1.10.0과 Python 1.12.0 발행 준비

앱 일곱 개의 채택 PR에서 시험이 끝나 [UI 1.10.0](evidence/releases/ops-console-ui-1.10.0-catalog.md)과 [Python 1.12.0](evidence/releases/py-1.12.0.md)을 정식 버전으로 발행하기로 했다. 제작 기록에 시험 결과를 적고 변경 기록을 실제 내용과 대조했다. 제작 커밋과 카탈로그 커밋은 그대로라 앱의 고정값은 바뀌지 않는다.

## 2026-12-23 — UI·tokens·toast 1.10.0과 Python 1.12.0 두 번째 후보 카탈로그

[UI 1.10.0](evidence/releases/ops-console-ui-1.10.0-catalog.md)과 [Python 1.12.0](evidence/releases/py-1.12.0.md) 후보를 #326까지 병합한 `921bb02bf8ca`에서 다시 만들고 카탈로그와 Python 핀을 바꿨다. 버전 번호는 그대로이고 내용만 다르다. 첫 후보는 버렸다. 앱은 첫 후보의 묶음을 되돌린 뒤 이 묶음을 넣는다. 태그와 Release는 만들지 않았다.

## 2026-12-23 — UI·tokens·toast 1.10.0과 Python 1.12.0 후보 카탈로그

[UI 1.10.0](evidence/releases/ops-console-ui-1.10.0-catalog.md)과 [Python 1.12.0](evidence/releases/py-1.12.0.md) 후보의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. 같은 커밋을 따로 빌드한 파일이 CI 제작본과 바이트까지 같다. 앱은 이 커밋을 정책 기준으로 고정하고 시험한다. 태그와 Release는 만들지 않았다.

## 2026-12-23 — 우리 API를 부르는 키의 확인 공용화

앱마다 따로 있던 서버끼리의 키 확인과 외부 키 발급을 공용으로 만들었다([T-524](tasks/T-524-service-tokens.md)). 두 방식은 저장하는 곳과 권한 이름을 나누고 같은 모양의 호출자를 돌려준다. 외부 키의 사용량과 한도는 요청마다 DB에 쓰지 않고 5초마다 모아 쓴다. 요청은 DB를 기다리지 않는다. 한도는 서버 보호용이며 정확한 계산에 쓰지 않는다. 화면은 소유자가 승인한 시안대로 만들고, 발급한 뒤 한도와 만료일을 바꾸는 창을 더했다.

리뷰 두 건의 의견을 반영했다. 요청을 받을 때 앞 요청의 이름을 비운다. uvicorn은 응답을 보내는 도중에 다음 요청을 준비해서 끝날 때 되돌리는 것으로는 늦었고, 실제 uvicorn으로 보는 시험을 넣었다. 앱의 내부 경로를 확인하는 시험은 응답 코드 대신 처리기가 실행됐는지를 본다. 만료된 키도 폐기할 수 있게 하고 되돌리는 순서를 적었다.

## 2026-12-23 — 여러 관리자 계정

공용 로그인을 여러 계정으로 넓혔다([T-523](tasks/T-523-admin-accounts.md), [설계](architecture/admin-accounts.md), [ADR-028](adr/028-admin-accounts-in-web-store.md)). 계정은 지금의 비밀번호 저장소에 두어 앱의 DB와 API를 바꾸지 않는다. 실패 횟수를 주소와 아이디의 짝으로 나누고 주소 전체의 한도를 따로 두었다. 계정을 찾기 전에 제한을 먼저 본다. 첫 적용은 PinVi다.

리뷰 두 건의 의견을 반영했다. 세션을 하나로 합치고 임시 비밀번호 계정은 상태 `password_change`로 나눴다. 비밀번호를 바꾼 그 초와 로그인 도중에 받은 옛 세션도 끝난다. 계정이 하나인 앱에도 적용된다. 임시 비밀번호 창은 다른 창에 다녀와도 남는다. 계정 ID의 유지 범위와 받는 쪽의 규칙을 적었다.

## 2026-12-23 — UI·tokens·toast 1.10.0과 Python 1.12.0 버전 올림

수집 화면(T-522), 수집 시각 추천안(T-521), 외부 API 키 저장(T-520), 관리자 로그인(T-224, T-517의 코드)을 PR 하나로 모으고 버전을 한 번에 올렸다. 앱이 할 일은 [CHANGELOG](../CHANGELOG.md)의 맨 앞에 적었다. 태그와 Release는 만들지 않았다.

## 2026-12-23 — 관리 화면 로그인 공용화

앱마다 따로 있던 로그인, 로그아웃, 비밀번호 변경, 화면 진입 검사를 `@kor-travel/ui/admin-auth`로 옮겼다([T-224](tasks/T-224-ui-admin-server-session.md)). 쿠키와 저장된 비밀번호의 형식은 바꾸지 않았다. 실패 제한과 기록 규칙은 여섯 앱이 같은 기본값을 쓰고, 규칙은 [관리자 표준 §4](standards/admin-console.md#4-로그인)에 적었다. 소유자가 [T-517](tasks/T-517-admin-port-access.md)을 시작하기로 해 프록시 단 수 설정의 이름과 읽는 규칙을 함께 정했다. 리뷰를 받아 주소 표기, 저장소를 읽지 못할 때의 응답, 읽을 수 없는 해시 설정, 실패 기록의 상한을 고치고 비밀번호를 바꾸면 다른 기기의 세션을 끝내는 옵션을 더했다.

## 2026-12-23 — 관리 화면의 수집 주기, 겹침과 부하, 수집 설명

[설계](architecture/schedule-settings.md)와 공용 구현을 함께 만들었다([T-522](tasks/T-522-schedule-settings.md)). 공용에는 화면과 동작 이름만 있었고 저장과 반영은 Map에만 있어, Map의 방식을 공용으로 올렸다. Dagster는 코드 위치를 읽을 때만 주기를 받으므로 저장한 뒤 그 앱의 코드 위치를 다시 읽는다. 화면은 소유자가 승인한 시안대로다. 원장 시험 두 개는 서버 전체의 xid로 세어 autovacuum이 돌면 실패했다. 자기 연결의 하위 트랜잭션만 세게 고쳤고 기준은 그대로다.

## 2026-12-23 — 정기 수집 간격과 시각 조사

실행 기록과 원천의 갱신 주기를 대조해 [추천안](reports/2026-12-23-collection-schedule.md)을 만들었다. 오래 걸리는 수집이 같은 때에 몰려 있었다. 기존 규칙이 바뀌는 다섯 가지는 추천안과 나눠 물었고, 답을 [T-521](tasks/T-521-collection-schedule-spread.md)에 적었다. 도시철도 시간표가 7일 주기로 바뀌면 다른 수집이 기다릴 일이 줄어, 옮길 시각을 20개에서 16개로 줄였다.

## 2026-12-23 — 외부 API 키 암호화 저장의 공용 모듈과 화면

소유자가 배포와 나란히 진행하라고 해서 [T-520](tasks/T-520-provider-key-store.md)의 구현을 앞당겼다. `kortravelcommon.provider_keys`와 `SecretSettingsForm`의 출처·지우기를 만들고, 그사이 main에 들어간 Map과 Geo의 구현을 비교 표에 더했다. 계약 시험은 PostgreSQL 18에서 동기와 비동기로 돌렸고, 표 잠금을 빼거나 풀 수 없는 값을 환경 설정으로 대신하는 등 결함 여덟 가지를 일부러 넣어 시험이 잡는지 확인했다. Map과 Geo 모양의 표에 옛 고정 암호문을 넣고 옮겼다가 되돌려 암호문이 그대로인 것도 확인했다. PR은 수집 주기 설정(T-522)과 합친다. 발행과 앱 이관은 아직이다.

## 2026-12-23 — cryptography 51.0.1로 옮기는 앱의 이음 기준

Dagster 1.13.24를 유지한 채 cryptography만 51.0.1로 올리는 앱은 옛 카탈로그 고정으로는 버전 검사를 통과하지 못한다. 옛 기준에서 필요한 값만 바꾼 커밋 세 개를 만들었다. 릴리스가 아니며 main에 병합하지 않는다.

| 커밋 | 바탕 | 바꾼 것 | 쓰는 앱 |
|---|---|---|---|
| `b477339549d1679c609916be22471f674e9de681` (태그 `bridge-py-1.11-crypto-51`) | `124cf2b6`, 화면 묶음 1.8.1 | cryptography 51.0.1, Common Python 1.11.0 | forest |
| `607b8ae89c87dbd63f1eded423d47df119c1f0b1` (태그 `bridge-py-1.11-crypto-51-ui-1.7.4`) | `8e981143`, 화면 묶음 1.7.4 | 위와 같음 | Transport. Geo는 cryptography를 넣을 때 |
| `8fe9b7a8deae208837d77c91ab538046423ae2a6` (태그 `bridge-crypto-51-py-1.10`) | `124cf2b6`, 화면 묶음 1.8.1 | cryptography 51.0.1만 | PinVi |

앱의 CI가 이 커밋을 내려받으므로 쓰는 동안 브랜치와 태그를 지우지 않는다. 지우는 조건은 [T-513](tasks/T-513-consumer-followups.md#190-다음-패치에서-할-일)에 있다.

- Python 1.11.0으로 바꾼 두 커밋에서는 extra `daemon-pool`과 `dagster-webserver`를 쓸 수 없다. 둘은 Dagster 1.13.35를 요구하며, 그래서 두 커밋의 자체 시험이 바탕보다 2건씩 더 실패한다. extra 없이 `dagster_webserver.create_schema`를 부르는 시험도 Dagster 1.13.35가 아니면 `RuntimeError`가 난다. forest와 Transport는 시험에서 처리했다.
- `8fe9b7a8`에서는 extra `secrets`를 쓸 수 없다. Python 1.10.0의 `secrets`는 cryptography 51을 받지 않으며, 그래서 관련 자체 시험 2건이 실패한다. PinVi의 lock에는 이 extra가 없다.
- 세 커밋은 독립 리뷰에서 승인됐다.

## 2026-12-23 — 외부 API 키 암호화 저장의 공용화 계획

네 앱의 저장·읽기·관리 API·화면·교체 명령을 코드로 비교해 [T-520](tasks/T-520-provider-key-store.md)에 적었다. Transport와 forest가 거의 같아 그 모양을 기준으로 삼았다. 소유자가 결정 다섯 가지를 추천대로 정했고, 구현은 진행 중인 앱 배포가 끝난 뒤 시작한다. 같은 PR에서 cryptography 50.0.2가 만든 고정 암호문을 51이 읽는 시험을 더하고, [gate 안내](runbooks/ci-gate.md)에 쌓은 PR과 `{base}`를 보탰다.

## 2026-12-23 — UI·tokens·toast 1.9.0과 Python 1.11.0 발행

[UI 1.9.0](evidence/releases/ops-console-ui-1.9.0-catalog.md#발행)과 [Python 1.11.0](evidence/releases/py-1.11.0.md#발행)의 태그와 Release를 만들고 다시 받은 파일 다섯 개를 대조했다. forest 시험 PR은 병합한 카탈로그 기준으로 CI가 모두 통과해 닫았다.

## 2026-12-23 — UI·tokens·toast 1.9.0과 Python 1.11.0 제작본 확인

[UI 1.9.0](evidence/releases/ops-console-ui-1.9.0-catalog.md)과 [Python 1.11.0](evidence/releases/py-1.11.0.md)의 제작본을 확인하고 카탈로그와 Python 핀을 갱신했다. forest의 병합하지 않는 PR에서 화면과 백엔드를 시험했고, 새 FastAPI로 OpenAPI가 달라지는 것을 찾아 이관 안내에 더했다.

## 2026-12-23 — UI·tokens·toast 1.8.1 발행

[1.8.1을 발행하고 다시 받아 대조했다](evidence/releases/ops-console-ui-1.8.1-catalog.md#발행). PinVi의 병합 전 PR에서 브라우저 시험이 통과한 것을 확인한 뒤 태그를 달았다. 1.8.0은 [이유](evidence/releases/ops-console-ui-1.8.0-catalog.md#발행하지-않은-이유)를 남기고 발행하지 않았다.

## 2026-12-23 — UI·tokens·toast 1.8.1 제작본 확인

[1.8.1 제작 기록](evidence/releases/ops-console-ui-1.8.1-catalog.md)에 파일 세 개를 별도 빌드와 대조한 결과를 남기고 카탈로그를 갱신했다. 발행은 PinVi 시험 뒤로 미뤘다.

## 2026-12-22 — 공용 의존성 기준 최신화와 Python 3.12 통일

린트 도구의 `minimatch` 취약점은 ESLint와 typescript-eslint를 함께 올려야 풀려서 전체 기준을 한 번에 갱신했다. 시험에서 cryptography 51이 표준 base64 키를 거절하는 것과 PyYAML 6.0.5가 두 번째 `<<`만 남기는 것을 찾아 공용 코드에서 처리했다. `radix-ui` 1.9.1은 공용 focus-scope 수정본을 옮긴 뒤로 미뤘다. 웹 이미지에 개발 도구가 들어가는 것을 막는 검사를 UI 패키지에 넣었다.

## 2026-12-22 — UI·tokens·toast 1.8.1 준비

forest에 1.8.0을 넣다가 나온 결함이다. Chromium이 `window`의 capture를 앞세우지 않는다는 것을 세 브라우저에서 재고, 루트가 없는 Next 화면을 시험에 더해 옛 코드에서 실패하는 것을 먼저 확인했다. 결정은 [T-227](tasks/T-227-back-dismiss-detail-sheet.md#결정)에 있다. forest 관리 메뉴 색은 소유자가 숲 초록으로 정했다.

## 2026-12-22 — 앱의 정책 검사 묶음과 필수 검사 gate

정책 검사를 job 하나로 묶는 `policy-check.yml`, push 전에 같은 검사를 돌리는 `tools/policy.py`, `gate` 판정, 시험 조각 검사, Python·Node 준비 action을 만들었다. `policy`는 의존성이 common의 지금 기준과 맞아야 통과하므로, 앱에는 Python 1.11.0 발행 뒤 의존성 기준을 맞추는 PR에서 켠다. `gate`는 `!cancelled()`로 돌게 해 취소된 실행이 새 실행을 늦추지 않게 했다. common PR의 검사도 `ci.yml` 하나로 모으고 경로 필터를 `changes` job으로 옮겼다. 옮기면서 시험이 읽는데도 필터에서 빠져 있던 파일(UI와 Python이 서로 읽는 역할 오류 목록, Prometheus fixture와 검사 도구)을 더하고, 시험이 새 파일을 읽으면 규칙에도 넣게 하는 시험을 만들었다. 옮기는 절차는 [CI policy와 gate](runbooks/ci-gate.md)에 있다.

## 2026-12-22 — 프로젝트별 CI 시간과 구성 조사

9개 저장소의 실행 기록 16,005개로 PR 대기 시간, 대기열, 중복 실행을 재고 [보고서](reports/2026-12-22-ci-survey.md)와 할 일 [T-518](tasks/T-518-ci-speed-and-uniformity.md)을 만들었다. 바쁜 시간에는 시험보다 대기열이 길었다. 다시 잴 수 있게 `tools/ci_timing.py`를 더했다. 다른 저장소의 CI는 고치지 않았다. 소유자가 개선 순서를 승인해 필수 검사 방식을 [ADR-027](adr/027-single-gate-required-check.md)로, 나머지를 CI 규약에 적었다.

## 2026-12-22 — UI·tokens·toast 1.8.0 제작본 확인

[1.8.0 제작 기록](evidence/releases/ops-console-ui-1.8.0-catalog.md)에 파일 세 개를 별도 빌드와 대조한 결과를 남기고 카탈로그를 갱신했다. 발행은 PinVi 시험 뒤로 미뤘다.

## 2026-12-22 — UI·tokens·toast 1.7.4 발행과 1.8.0 준비

1.7.4 태그 세 개와 Release를 만들고 다시 받은 파일을 제작본과 대조했다. 1.8.0 버전 올림에서는 리뷰에서 미룬 문서 정리를 함께 했다. 1.x의 파괴 변경은 rc 없이 minor로 내고 태그를 만들기 전에 앱 하나에서 시험하는 것으로 정했다([ADR-026](adr/026-breaking-changes-ship-as-minor-in-1x.md)). 과거 조사와 계획 문서에서 앱의 접근 제한을 적은 표현은 결정 내용을 바꾸지 않고 중립적으로 고쳤다.

## 2026-12-22 — 관리 화면 접속 경로 계획

관리 화면의 접속 경로를 프록시로 제한하고 로그인 실패 제한을 접속자별로 맞추는 작업을 [T-517](tasks/T-517-admin-port-access.md)에 적었다. 소유자가 할 일로만 남기기로 해 구현과 운영 변경은 하지 않았다.

## 2026-12-22 — UI·토큰·토스트 1.7.4 제작본 확인

[1.7.4 제작 기록](evidence/releases/ops-console-ui-1.7.4-catalog.md)에 파일 세 개를 독립 빌드와 대조한 결과를 남기고 카탈로그를 갱신했다. `mcp >=2` 차단을 해제 대상으로 보는 이유는 [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md)에 적었다.

## 2026-12-22 — Next.js 16.5.3 보안 기준

Next.js 공지의 취약점 8건이 16.5.2에서 고쳐져 기준을 16.5.3으로 올렸다. 정기 Dependabot PR을 끄는 결정과 다음에 볼 버전은 [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md)에 기록했다. GitHub 취약점 목록에 늦게 올라온 사례라 제작사 공지 확인을 [versions §3.9](standards/versions.md)에 넣었다.

## 2026-12-22 — #295 뒤로 가기, 지도 상세 틀, forest 등록

[T-227](tasks/T-227-back-dismiss-detail-sheet.md)에서 뒤로 가기 처리를 한 곳으로 모으고 로그 상세의 별도 처리를 지웠다. 배포 형태로 설치한 Next 앱의 브라우저 시험에서 단위 시험이 놓친 결함을 찾아 고쳤다. 창을 닫으며 새 문서로 이동하면 기록 정리가 그 이동을 취소했고, 마우스로 머리글을 빠르게 끌면 높이가 따라오지 않았다. WebKit에서는 창을 닫을 때 스크롤이 맨 위로 튀었다.

[T-515](tasks/T-515-forest-consumer.md)에서 forest를 여덟 번째 소비자로 등록했다. 소비자 저장소는 수정하지 않았다.

[T-512](tasks/T-512-admin-settings-unification.md)의 비밀번호 변경 준비 상태를 꺼짐, 읽기 전용, 정상, 고장으로 나눴다.

정체 감시의 I/O 관측 시험은 pytest-xdist의 수신 스레드가 읽은 양까지 세어 간헐적으로 실패할 수 있었다. 스레드가 하나인 하위 프로세스에서 재도록 바꿨다.

## 2026-12-22 — Feature 배포 검증

[T-514](tasks/T-514-feature-contract.md)의 [운영 결과와 제한 사항](evidence/feature-110/README.md)을 기록했다. Python 1.10.0 파일과 병합본을 대조하고 WSL에서 직접 호출, 캐시 장애와 복구를 시험했다. 운영에서 Pinvi의 저장 여행과 교통 화면을 PC와 모바일로 검증했다. 최초 전환 검증 누락은 별도 실측으로 확인했으며 원래 표본을 복원할 수 없었다. 양조장은 실패 뒤 중단했다. 관련 개선안을 별도 Draft로 기록했다.

## 2026-12-21 — Feature 소비자 변경 기록

[T-514](tasks/T-514-feature-contract.md)의 [소비자 변경과 합성 화면 14쌍](evidence/feature-110/README.md)을 정리했다. Python 1.10.0 게시 파일 대조를 마쳤다. 다음에는 소비자 병합본의 로컬 시험과 배포 후 결과를 분리해 기록한다.

## 2026-12-21 — Python 1.10.0 정책 고정

[T-514](tasks/T-514-feature-contract.md)의 [제작 기록](evidence/releases/py-1.10.0.md)에 따라 버전 정책의 Python 소스와 트리를 갱신했다. 다음에는 공개 파일과 소비자 고정 커밋을 대조한다.

## 2026-12-21 — #291 Feature 계약

[T-514](tasks/T-514-feature-contract.md)에서 Map의 식별자와 좌표, 종류별 상세 모델, 카테고리와 표시 규칙을 Python 1.10.0 후보로 옮겼다. Concierge의 144개 코드는 Map의 149개에 모두 포함되며 표시명이 같다. 기존 저장 참조와 새 UUID 생성을 구분해 시험한다.

## 2026-12-21 — #290 소비자 적용 근거 정리

[T-513](tasks/T-513-consumer-followups.md)에 [7개 앱의 진행 표와 합성 화면 45쌍](evidence/common-286/README.md)을 연결했다. 병합 결과와 배포 후 확인 결과를 분리하고, Manager의 두 대상은 각각 집계했다. 화면 조회 실패와 권한 확인 중인 예시에 설명을 붙였다.

공개 후보에서 두 문서의 화면 순서와 설명, 이미지 90장의 원본 일치를 대조했다. 소비자 코드, 발행 패키지와 태그는 변경하지 않았다.

## 2026-12-21 — #289 설정 구역 이동 버튼 높이

Concierge #354에서 [설정 구역 이동 버튼 네 개](tasks/T-513-consumer-followups.md)가 320px와 390px 화면에서 높이 40px로 표시됐다. SettingsWorkspace의 해당 버튼에만 48rem 미만에서 최소 높이 44px를 지정했다.

packages/ui에서 `vitest run --no-cache --maxWorkers=2 test/settings*.test.tsx`로 확인했다. 추가한 시험은 수정 전에 실패했고 수정 후 설정 시험 51건과 변경 파일 ESLint가 통과했다. 합성 Chromium 화면에서 320·390·767px는 44px, 768·1280px는 40px였다. 320·390px에서 두 줄로 배치됐고 모든 폭에서 가로 넘침 없이 Enter로 각 구역에 초점이 이동했다. 소비자 저장소는 수정하지 않았고 Concierge CI는 재실행하지 않았다.

## 2026-12-21 — #287 제작본 확인

[1.7.3과 1.9.2 제작 기록](evidence/releases/ops-console-ui-1.7.3-catalog.md)에 소스와 배포 파일 다섯 개를 대조한 결과를 남겼다. 다음은 카탈로그 병합, 발행 후 원격 검증, 적용 안내 게시다.

## 2026-12-21 — #286 소비자 적용 후속

[T-513](tasks/T-513-consumer-followups.md)에서 공용 코드와 가이드의 수용 기준을 대조했다. 7개 소비자의 워크플로 읽기 실패를 재현한 뒤 수정했다. 문서·의존성·화면 검사 진입점을 통합하고 Dagster 회수 상태, 지표 응답과 관리자 UI 어댑터를 보완했다. 공개 API의 호환성과 앱별 적용은 별도 시험한다.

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

## 2026-12-18 — 컨테이너 베이스 이미지 권장안(T-510, 문서)

7개 저장소 운영 이미지의 베이스를 코드로만 조사해 보니 Python은 전부 3.12인데 베이스가 다섯 갈래, Node는 전부 26.13.1인데 alpine·bookworm-slim 두 갈래였다 — odroid용 arm64 이미지를 개발 PC QEMU로 빌드하면서 캐시를 나눠 쓰지 못하는 원인이다. 첫 판은 ADR로 versions §2를 뒤집고 FROM 검사기를 `enforce`까지 올리는 제안이었으나, 소유자가 **강제 없는 권장안**으로 정했다. 그래서 검사기·`enforce`·`versions.json` 강제 축·ADR 요구를 걷어 내고 앱 팀용 정식 표준 문서 [container-base-images](standards/container-base-images.md)(권장 베이스·digest 고정과 갱신·배포판 근거·다단계/non-root/런타임 최소·QEMU 가이드·앱별 현황과 개선 항목·도입 순서·예외 기록·FAQ)를 썼다. T-510은 조사 원자료와 §최근 채택 digest 표로 남는다. ADR은 나중에 필수로 바꿀 때만 쓴다. 앱별 적용은 각 저장소 `[향후]` draft PR 몫이다.

## 2026-12-18 — 역할 형식 오류 보고기 공용화(T-225, UI 1.7.0 · Python 1.9.0 후보)

geo(#707)와 PinVi(#919)가 같은 설계로 복제한 `onIssue` 보고기를 common으로 올렸다. 설계 리뷰 두 번에서 계약(닫힌 5값·512B·Origin 필수·세션 필수·5/60s·30/60s)은 건전하지만 스케치의 조합이 안전하지 않다는 판정이 나왔다 — 가입이 열린 PinVi의 일반 사용자가 Origin을 직접 써 경보를 울릴 수 있고, Next 팩토리가 Origin·세션 검사를 호출자에게 맡겼으며, Python 모듈이 `[web]` 규약을 깨고 Prometheus를 끌어오고 카운터 생성이 비멱등이었다. 그래서 Origin·세션 검사를 필수 옵션으로 올리고 검사 순서를 고정했으며, 어휘는 말단 모듈 두 개와 양방향 원문 일치 시험으로 묶고 모르는 형식 맞는 값은 그 항목만 버리게 했다(서버 먼저 배포). Python은 Prometheus 없는 핵심(라우터·상한기)과 카운터 도우미로 나눴다. 새 상한기를 둔 이유는 `web.rate_limit` 저장소에 메모리 상한이 없고 1시간 중복 제거가 따로 필요해서다. 시험: vitest 처리기·보고기·어휘, pytest 라우터·카운터·multiprocess, Next smoke(격리 설치본에서 POST → scrape). 로컬 도구 메모: 이 worktree는 Windows 경로로 만들어 WSL git이 안 되므로 git은 Git Bash에서, 검사(`scan_secrets`)는 `GIT_DIR`·`GIT_WORK_TREE`를 지정해 WSL에서 돌렸다.

## 2026-12-18 — Prometheus 경보 공용 도구와 앱별 인계(T-509, Python 1.9.0 후보)

첫 판(조사 기록)을 독립 검토 둘에 맡겨 사실 오류(신선도 gauge 이름·Manager 사실·concierge 자기 계측·순서 근거·Map 작업량)와 규칙 결함(concierge `QueueStuck`이 빈 벡터라 영원히 안 울림, annotation 없음, 늦게 생기는 counter의 첫 사건 손실, 5xx 오류 수 하한, 계산 gauge 상태 불명 짝, ScrapeDown 폭풍)을 고쳤다. 그 결과를 [prometheus-alerting](standards/prometheus-alerting.md)(PA-n)과 T-509 인계 절로 고정하고, common 몫을 구현했다: `tools/prometheus_rules_lint.py`(표준 라이브러리 YAML 부분집합 파서 — weather 실제 규칙·시험 파일을 PyYAML과 같은 결과로 읽고, 모르는 구문은 실패)와 재사용 workflow, `testing.prometheus`(규칙이 고르는 지표·`le` 리터럴 노출 대조·pre-init 대조·운영 이미지 promtool), `sync_freshness_metrics`(weather 원본 코드를 실행한 oracle과 바이트 동일), `initialize_closed_labels`·`status_class`, `web.metrics_auth`.

- 검사기를 weather `origin/main` 규칙 파일에 소급해 보니 시험이 없는 규칙 다섯(`ScrapeDown`·`ApiErrors`·`ProviderErrors`·`ForwardPartitionsLow`·`ForwardPartitionsUnknown`)과 `ktw_provider_requests_total`의 첫 사건 방침 미선언이 나왔다(채택 때 앱 PR로 처리).
- promtool 이미지는 운영 Manager `v2.53.1`로 고정했다(weather CI는 `v3.5.0`).
- 보류: 표준 규칙 생성기(F) — 소유자가 코드 생성을 원하는지 먼저 정한다.

## 2026-12-18 — 백업 엔진: v1 호환을 버리고 manifest v2·directory를 기본으로(Python 1.9.0 후보)

#266(머지 `524c96c`)의 후속이다. 소유자 결정(2026-12-18): "개발 중이고 지금까지 만든 백업이 없으니 v1 호환은 신경 쓰지 않는다." 그래서 읽기 우선·opt-in 롤아웃을 접고 v2·directory를 유일한 형식이자 기본값으로 단순화했다. `create_backup`의 `dump_format` 기본을 `directory`로 바꾸고 `manifest_version` 인자·v1 writer·v1 reader·`dump.filename`·`table_count` 없는 manifest 허용·`RESTORE_CHECK_LIMITED`/`RESTORE_CHECK_SKIPPED` 경고를 지웠다. `dump.table_count`는 필수다. `SUPPORTED_SCHEMA_VERSIONS`는 `(2,)`이고 `schema_version`이 2가 아닌 artifact(옛 1, 3 이상, 0, bool·문자열)는 `MANIFEST_UNSUPPORTED`로 `unreadable`이며 보존 정리가 지우지 않는다(fail-closed) — 어딘가 남은 옛 디렉터리가 조용히 사라지지 않는다. custom 한 파일은 #266이 구현한 대로 v2 manifest에 `db.dump`를 담는 명시 선택(`dump_format="custom"`)으로 남겼다: Manager가 `docker exec` 어댑터에 `prepare_output`·`adopt_output`을 아직 못 줘서 directory를 쓸 수 없는 동안 쓴다. `requires`·`PgTools` hook·gc 안전(`tools=`·`.deleting`·advisory 잠금)·계획 token 결속은 그대로다. 1.8.1 엔진 골든 fixture(`db_backup_1_8_1.py.txt`)와 옛 엔진 호환 시험을 지우고 "지원하지 않는 판은 unreadable이고 지워지지 않는다" 시험으로 바꿨다(PG 시험은 v1 관련 두 개를 custom 단일 파일 교체·경고 없음 시험으로 바꿈, 실행은 CI 전용). UI는 형식 열의 `· v1`·계획 요약의 `manifest v1(이전 형식)` 분기를 지우고 `schema_version` 타입에서 리터럴 1을 뺐다(`sha256_kind`·열 id `dump_format` 유지). 설계 §12(롤아웃 문단·§12.6 판 섞임 절을 "v1은 데이터를 내보낸 적 없고 모르는 판은 unreadable로 보존"으로 축소), consumers §17, CHANGELOG(기본값 변경·Breaking)를 맞췄다. 버전은 올리지 않았다. 다음 한 작업은 2인 리뷰·CI·병합 뒤 릴리스 PR(Python 1.9.0 · UI 1.7.0)과 Manager 채택 PR(`dump_format="custom"` 명시)이다.

## 2026-12-18 — [향후] 백업 엔진 v2: manifest v2·directory 형식(Python 1.9.0 · UI 1.7.0 후보, draft)

1.8.0·1.8.1에서 저장 형식·복원 절차 변경이라 보류한 엔진 v2를 draft PR [#266](https://github.com/digitie/kor-travel-common/pull/266)로 냈다(머지하지 않는다). manifest v2(`schema_version` 2·`engine_version`·`requires`·파일별 checksum `files[]`·내용 digest·자기 일관성 검사), v1 artifact 읽기·복원 유지, 원자적 쓰기(파일·디렉터리 fsync 뒤 rename), 두 형식 보존 정리(`.deleting` rename 뒤 삭제), 복원 확인 `RESTORE_INCOMPLETE`. 독립 설계 리뷰 두 라운드 뒤 소유자가 **읽기 우선**으로 정했다: 1.9.0의 쓰기 기본값은 1.8.x와 같은 v1·custom이고 `pg_dump --format=directory --jobs N`·v2는 opt-in, 기본값 전환은 읽는 쪽이 모두 1.9.x가 된 뒤 후속 minor. 리뷰 반영(어댑터 hook 계약·gc 견고성·계획 token 결속·복원 확인 fail-open 차단 등)과 보류 항목은 설계 [§12](architecture/backup-restore.md#12-manifest-v2와-directory-형식python-190-후보)(§12.8·§12.9), 채택 [consumers §17](architecture/consumers.md#17-백업-엔진-v2--manifest-v2directory-형식-채택python-190--ui-170-후보). Manager 채택 draft PR(#729)이 이 head에 임시 고정한다.

## 2026-12-18 — 결과 캐시 적재 SQL을 적재를 맡은 요청에 귀속(Python 1.8.2 후보)

Geo #705(common 1.8.1 채택)에서 `ResultCache`의 합쳐진 적재가 빈 문맥 task에서 돌아 그 SQL이 어느 요청 계수에도 잡히지 않는 것이 드러났다 — miss를 일으킨 요청의 느린 요청 표본이 `sql_count=0`이었고 Geo는 `result_cache_load: 1` 표시로 우회했다. 빈 문맥(읽기 마감·앱 문맥을 물려받지 않음)은 유지하고, 시작한 요청이 관측 중일 때만 적재 전용 `RequestTiming`을 걸어 끝에 한 요청에만 넘기게 했다. 귀속 규칙은 owner → (owner가 떠났으면) 끝을 본 첫 대기 요청 → (모두 떠나 취소되면) 마지막으로 떠난 요청이고, 나머지는 `cache_waits`·`cache_wait_seconds`만 받는다. 같은 SQL을 여러 표본에 세면 합계가 부풀어서 대기 요청에는 SQL을 나누지 않았다. Geo가 Starlette 때문에 `web.timing`을 지연 import한 이유를 없애려 계수 문맥을 `web.timing_context`로 떼고 `web.timing`이 같은 객체를 다시 내보내게 했다. `Server-Timing` 헤더는 공개 client 노출·Transport 파서를 고려해 바꾸지 않았고 로그 줄은 값이 있을 때만 끝에 붙인다. 시험은 WSL uv 0.11.21·Python 3.13 venv(`--extra dev ops web prometheus pg`)에서 `wsl flock /tmp/kt-heavy.lock`으로 돌렸다.

## 2026-12-18 — 닫힌 어휘 실패 원인 라벨과 수집 정지 판정(Python 1.8.1 후보)

Weather가 `sync_failure.py`·`sync_freshness.py`를 남긴 이유는 common `ops.signature`가 해시 서명(dedup 키)이라 Prometheus label(사람이 읽는 cause)로 쓸 수 없어서였다. 해시 서명은 그대로 두고 그 옆에 닫힌 어휘의 원인 라벨(`failure_cause`, 기본 17 + 상태 3 + 앱 확장 16 = 최대 36)과 정지·신선도 판정(`sync_freshness`)을 더했다. 판정 신호는 `provider_errors`·`pg_errors` 정본을 그대로 쓴다. `failure_kind` 표는 로컬 `python-*-api` 저장소에서 쓰는 값을 조사해 정했다. 여섯 앱(Map·Transport·Geo·Concierge·PinVi·Manager) origin/main을 조사해 확장 지점(SQLSTATE 선언·규칙 함수·연속 실패·다음 예정 시각·임계 여유)을 정했고, 메시지 문구로 판정하는 코드는 일부러 대상 밖에 두었다. Weather 원래 코드를 oracle로 둔 무작위 비교 시험이 정지 판정·건너뜀·임계·운영 콘솔 상태의 1:1 동작을 고정한다. cause 라벨 값만 바뀌므로 Weather는 같은 배포에서 schema drift 경보 정규식을 바꾼다. [설계·앱별 대응](architecture/failure-cause-labels.md)

## 2026-12-18 — 관리자 메뉴의 설계 용어 라벨 정리(ui 1.6.1 후보)

Map 관리자 셸 사이드바에 `opsMenuGroups()` 앱 전용 링크 그룹 이름 "앱 확장 칸"(ops-console 설계 용어)이 그대로 보였다. 기본 이름을 `운영 도구`로 바꾸고 앱이 `extensionsLabel`로 정하게 했다. 이 그룹은 운영 구역(`/ops/x/*`)의 앱 고유 운영 화면(Map 오프라인 업로드·POI 캐시, Geo 원천 파일, PinVi import job, Concierge `crawl_runs`)이라 그 성격을 말하는 명사구를 골랐다. "이 앱"은 지시 대상이 모호하고, 처음 고른 "앱 메뉴"는 리뷰에서 "주 메뉴" 안의 "메뉴"로 낭독되고 앱 도메인 그룹과 헷갈린다는 지적을 받아 버렸다. 같은 리뷰로 `buildAdminMenu`가 겹치는 그룹 이름을 거부하게 했다(같은 이름의 목록은 화면 낭독기에서 구분되지 않는다). 그룹 id `ops-extensions`·순서·빈 그룹 생략은 그대로다. 다른 내장 이름(`수집 파이프라인`·`모니터링`·`시스템`·시스템 항목, 메뉴 `aria-label` "운영 콘솔 화면")은 사용자 말이라 바꾸지 않았다. Python에는 메뉴 라벨이 없다. 1.8.1 묶음 PR #256에 합쳤다.

## 2026-12-18 — 지도 표시 불가 공용 오버레이(ui 1.6.0)

`vworld-map-web` 1.1.0(maplibre-vworld-react #35)의 `errorFallback`·`loadingSkeleton`에 바로 넘기는 `MapStatusOverlay`·`mapStatusFallback`을 `@kor-travel/ui/map-engine`에 더했다. 엔진 의존 없이 코드 목록을 구조적으로 옮겼다. 1.8.0 / ui 1.6.0 발행의 마지막 막힘이며, 다음 한 작업은 발행 뒤 여섯 앱의 엔진 1.1.0·ui 1.6.0 채택이다. [사용](architecture/vworld-map-engine.md#지도를-표시할-수-없을-때--errorfallbackvworld-map-web-110-이상) · [채택](architecture/consumers.md#10-지도-표시-불가-오버레이-채택ui-160-2단계)

## 2026-12-18 — UI 2차 후속 gap(앱 이관 1·2단계)

앱 이관에서 나온 UI gap을 [PR #252](https://github.com/digitie/kor-travel-common/pull/252)에 모았다(배지 상태 variant·size, 쪽 넘김 더 보기·전체 수, 필터 id, 화면 오류 제목·상세, 막대 폭, 2진 바이트, 앱 상태 domain, 정적 로그, 자원 Docker 필드, 카탈로그 설명·시작 방식, 동작 확정·이력 adapter, 백업 표 정렬·ID·신선도, 패널 묶음 확인, BFF 경로별 설정·관측·거절 상태). 앞선 후속(실행 띠 24px·같은 이름 센서 범위·실패 원인 상세·서버 step 필터·상세 화면 h1·polling 전용)은 main에 이미 있었고 job 상세 소요 막대만 24px로 고쳤다. 지도 오버레이는 `vworld-map-web` 쪽 slot이 나온 뒤 별도 PR로 연결한다. 검증은 WSL Docker node:26.13.1 컨테이너에서 CI와 같은 명령으로 돌렸다.

## 2026-12-17 — 공용 설정 구역·메뉴·역할(T-223)

별도 worktree `claude/shared-settings-sections`에서 WSL Node 26.13.1·npm 12.0.1과 uv 0.11.21로 빌드·시험했다. Windows 경로로 만든 worktree라 WSL git은 쓸 수 없어 git 명령은 Git Bash에서 실행했다. tokens·toast는 내장 정책 파일 때문에 1.5.0으로 함께 올렸다. 브랜드 rail 대비는 OKLCH→sRGB 변환과 색역 보정 스크립트로 계산했고 브라우저 실측은 소비자 e2e 몫이다.
## 2026-12-17 — 공통 CI 직렬 대기·중복 검사 축소

[PR #247](https://github.com/digitie/kor-travel-common/pull/247) 전 측정(GitHub API, 최근 성공 run): docs 중앙값 약 11분·최대 42분, python-package 3–4분·최대 36분, common frontend 2–3분·최대 27분. 최대값은 job queue 1,400–2,000초(계정 동시 실행 한도)였다. docs의 실행 critical path는 secret-scan(60–110초) → `tools (windows-2025)`(7–11분)이고, 전체 트리 비밀·운영 정보 검사의 시간 대부분은 vendor lightningcss tgz 재귀 해제다(텍스트 정규식 합계 약 9초). 조치: docs·tools의 needs 제거(`bd308c4`의 조기 실패 순서는 runner 비용 절감 목적이며 `pull_request`에는 secret이 없어 보안 경계가 아니다. 배포 후보 artifact를 만드는 packages는 needs 유지), Linux 중복인 `tools (ubuntu-24.04)`를 docs로 합침, Windows PR 비밀 검사 `--base`, npm 캐시, python-package·common frontend의 PR 경로 필터. 원격 ruleset은 `[]`, main protection은 없음(2026-12-17 조회)이므로 필수 check 변경은 `NOT_RUN(ruleset 없음, 문서만 갱신)`이다. `python-package.yml`의 `codex/release-*` push 트리거 부재는 기존 차이로 §9에 `NOT_RUN`을 명시했다. 리뷰 중 조정 요청으로 PR 전용 취소(push는 commit별 group)와 재사용 `frontend-consumer-guard`의 npm 캐시(소비자 호출당 준비 약 57초)를 더했다. 리뷰는 [공통 CI 속도 개선](reviews/adversarial/2026-12-17-ci-speed.md).

## 2026-12-16 — 요청 타임라인의 좁은 화면 넘침 재현

Transport #412의 인바운드 요청에서 긴 경로를 표시하면 390px 화면에서 문서는 맞아도 타임라인이 넘친다. 공용 행의 줄바꿈과 배치를 고치고 두 Tailwind 구성에서 320px·390px·넓은 화면의 요약, 참조 링크와 상태 표시를 검증한다. 소비자와 발행본은 변경하지 않는다.

## 2026-12-15 — [T-330](tasks/T-330-shared-defaults.md) 완료

여섯 앱의 적용과 Manager 두 호스트 전환을 마쳤다. Map의 422 설명을 고정 계약에 맞추고 운영 응답을 대조했다. 사용자 역할별 검사와 프록시 예외, 일정 복원 결과를 기록했다. [검증 기록](evidence/releases/ops-console-1.0-checks.md)

## 2026-12-15 — Common #195 종료 처리와 소비자 대조

[최종 후보 검증](evidence/releases/ops-console-1.0-checks.md)에 여섯 앱의 호출 경로와 기능별 적용 범위를 기록했다. 두 검토자가 Python과 UI의 제작 커밋, 공유 vendor와 정책 참조를 대조했다. Concierge의 소유자 역할 회수 뒤 같은 요청 키 재제출과 조회·복구를 추가 확인했다. 신규 발행 전까지는 #178의 제작본을 검증에만 사용한다.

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

## 2026-12-13 — 운영 콘솔 후속(PR129) 병합·py 0.1.0.dev10 발행·ui 0.2.12 catalog 동결

- PR129 병합(`f874eaff1dcfaf83de19c7a1f7668450ad0258bf`).
  - 내용: 정상 취소·재조회 확정·purge 가드·파이프라인 계약 정본화·가림 확장·호출 기록 본문 완료 시점·UI 잔여.
  - 적대 리뷰 A는 FAIL 3회, B는 FAIL 2회였고, 고친 뒤 최종 두 PASS.
  - 리뷰가 잡은 것과 고친 방법:
    - 좀비 `STARTED` 강제 종료 불가 → 강제 종료를 끝나지 않은 run 전체로 넓혔다.
    - 정비 역할 UPDATE로 결과를 위조할 수 있었다 → trigger가 만료 확정만 허락한다.
    - 상대 URL 정규식이 2차 시간이었다 → lookbehind와 같은 RFC 3986 토큰 집합으로 바꿔 선형이 됐다.
    - 경로·값에 상한을 두자 꼬리가 새어 나갔다 → 상한을 없앴다.
    - 호출 기록 경계 사례(`raise_for_status`·`GeneratorExit`·HEAD)를 고쳤다.
- `py-v0.1.0.dev10`을 발행했다(tag object bc8bb56, packageTree 1930d82).
  - main push CI가 모두 success다(python-package 48995379653·frontend 48995379689·docs 48995379606).
  - 두 번 빌드해 바이트가 같았다(wheel `4a9dc662…269b`, sdist `98546cff…e2c4`).
- artifact 16625253641로 ui 0.2.12·tokens 0.1.13·toast 0.1.12 catalog를 동결했다.
- NOT_RUN: consumer-smoke.

## 2026-12-12 — py 0.1.0.dev9 발행·ui 0.2.11 catalog 동결

- `py-v0.1.0.dev9`(tag object d84685e → 16f3c426e2dacef901b9181ea3673dc2085b801b, packageTree 06867d2, pre-release)를 발행했다. PR123(dev9 묶음)·PR122(T-323)·PR120(T-324)이 들어 있다. main push CI(python-package 48983523080·common frontend 48983523064·docs 48983523058)가 모두 success다. uv 0.11.21·python:3.13로 두 번 빌드해 바이트가 같았다(wheel `a798cbb5…b6e8`, sdist `669528b7…5d0e`).
- 같은 소스의 main pack artifact 16621478017로 ui 0.2.11·tokens 0.1.12·toast 0.1.11 catalog를 동결했다. SRI·SHA256, package metadata(peer tokens 0.1.12·`./ops` export·`Ops*` 타입 37개), 고지 동봉을 확인했다.
- PR123: 적대 리뷰 2인(A 정확성·B 보안/계약)이 FAIL을 네 차례 냈고 모두 고친 뒤 최종 PASS. 남은 P3 가림 한계(숫자 비밀번호 + `?k=v`, `:` 없는 토큰에 `?#`, `/` 든 비밀번호, nip.io, 경로 키)는 설계 §10에 적었다. CI 전체 트리 prod-redaction 검사가 주석의 IPv6 대역 리터럴과 인계 가이드의 bridge 주소를 잡아 고쳤다.
- NOT_RUN: consumer-smoke(채택 PR의 각 저장소 CI가 맡는다).

## 2026-12-12 — T-320a 종료(ui 0.2.10·tokens 0.1.11·toast 0.1.10 발행 확인, 문서)

- PR119가 main pack(source `060ee844`, artifact 16603492602)으로 catalog를 동결했고, Concierge #301(병합 `66b9fd0b`)이 새 tarball을 vendor한 채 frontend guard를 `02d08af8`(PR119 병합)로 호출해 PR check와 main push run 48957039850이 success였다. 수용 기준 셋을 모두 채워 [T-320a](tasks/T-320a-ui-0.2.10-release-artifacts.md)를 DONE으로 옮겼다.
- 소비자 guard ref 상향(`e6f3d50f` → `02d08af8`)과 ui 0.2.10·tokens 0.1.11·toast 0.1.10·py dev8 정렬은 각 소비자 저장소 PR이 맡는다. 이 PR은 문서만 바꾼다.

## 2026-12-12 — 운영 콘솔 파이프라인 화면(T-323, `claude/ops-screens-pipeline`)

- `@kor-travel/ui/ops`에 개요·Dagster 카탈로그·job 상세·실행 상세(간트·원인 사슬·정체 추정·이벤트 로그)·실패 알림·스케줄·데이터셋 신선도 화면 부품과 payload 타입(`ops-contract-pipeline.ts`)을 더했다. 조회·동작·링크는 앱 주입, 상태는 레지스트리만.
- 설계 공백: 개요·job 상세·실행 이벤트 JSON이 설계에 없어 임시 모양을 정했다. Dagster tick 상태·코드 위치 로드 상태는 레지스트리 domain이 없어 run·step·source domain을 빌렸다. `delivery` `pending`(§8)은 §2.3 표에 없어 처음 보는 값 규칙을 탄다. `dataset.refresh` dry-run의 tier(설계 "dry-run 0")를 서버가 따로 내려 주는 모양이 없어 같은 항목의 tier를 쓴다(더 엄격한 쪽).
- 검증(WSL Docker node:26.13.1): `tsc --noEmit`·eslint·react-doctor 통과, `test/ops-screens-pipeline.test.tsx` 통과. NOT_RUN: 전체 ui vitest·build·consumer smoke(CI가 맡는다).
- 2인 적대 리뷰(fb34013) 반영: 미리보기를 서버 `dry_run_action`으로 분리(효과 없음 문구·계획 slot·`onResult.dryRun`), 동작 상태 저장소(가상 행 remount에도 의도·params·초안 유지), 목록 원천 확인 불가 시 빈 목록 문구 대체, 개요·자원 "미제공(키 없음) ≠ 확인 불가(null)", `ActionButton` accepted 뒤 반영 대기, 입력 잠금·메모 상한, href `\`·제어 문자 거절, 경과·간트의 서버 기준 시각 고정과 1초 갱신 비용 축소, JSON 창 열 때만 mount, 띠 roving tabindex, job 상세 JSON 보기, `src_ver`, 레지스트리 `tick`·`location`·`delivery pending`, `failure_total`, UUID 대체. 검증(Windows node 25, engine-strict 해제 — 정본 runtime 아님): tsc·eslint·react-doctor 통과, `vitest run test/ops-` 222 통과. NOT_RUN: `preview.test`(dist 빌드 필요 — CI).
- 재검토(ddf5035) 반영: 반영 대기 잠금을 객체 참조가 아니라 스냅샷 토큰(`meta.generated_at`)·동작 항목 내용으로(react-query 구조 공유 대응), 토큰 변화 시 낡은 확정 결과 숨김·저장소 상한·확정 params 삭제, dry-run을 `AllowedAction.dry_run`(py 모델·스냅샷 재생성)으로, 개요 `provided`·job `resource_usage_provided`, 레지스트리 라벨 공유를 Breaking으로 기록, 스케줄 코드 위치별 상태, 미리보기 계획의 데이터셋 지문, 간트 폭 분 단위 올림, 설계 §2.3·§4.3·§4.8a·§4.9·§13.1 갱신. 검증: Windows node 25 tsc·eslint·react-doctor·`vitest run test/ops-` 226, WSL Docker python:3.13 ruff·`pytest tests/ops` 58 통과(pg 60 skip).

## 2026-12-12 — 운영 콘솔 화면: 로그·API 호출·요청 타임라인(T-324, `claude/ops-console-logs-calls-timeline`, PR #120)

- py `ops.models`에 로그·타임라인·아웃바운드 집계·인바운드 요청·의존성 모델을 더하고(추가만) 스냅샷·생성 타입을 재생성했다. ui에 `LogExplorer`·`CallExplorer`(+표 셋·`QuotaBar`)·`DependencyHealthList`·`RequestExplorer`·`RequestTimeline`과 공용 부품을 더했다.
- 파이프라인 화면 작업과 병행이라 task 번호는 T-323을 비우고 T-324를 썼다.
- 2인 적대 리뷰(0137358): A CONDITIONAL·B BLOCK(P1 — 스냅샷을 다시 읽는 중에 온 `log.tail` 줄 영구 유실). 수정: 읽는 중 줄을 모았다가 응답 콜백에서 `seq ≤ liveCursor` 기준으로 합치기, `onSnapshot`·`OpsPage.liveCursor`, 필터 키로 묶은 목록 상태(옛 cursor·행 폐기), 상한 초과 알림, 순수 함수 `ops-explorer-model` 분리, 생산자 `fullmatch`. 첫 CI의 react-doctor 경고 4건과 secret-scan 1건(시험 문자열)도 고쳤다. [리뷰](reviews/adversarial/2026-12-12-ops-console-logs-calls-timeline.md).
- 검증(WSL, Node 22 — 정본 26.13.1이 없어 `npm ci --engine-strict=false`): `npm run check` 통과, vitest `ops-log-viewer`·`ops-explorer`·`ops-contract` 37건 통과(수정 뒤, 부하로 `--maxWorkers=1`), react-doctor 통과, eslint 대상 파일 clean. pytest `test_ops_primitives.py`·`test_ops_request_id.py` 44건(`--noconftest` — 루트 conftest가 dagster extra를 요구), ruff·mypy --strict(models.py) 통과. 전체 vitest·pytest는 CI가 판정한다.

## 2026-12-12 — 운영 콘솔 채택 앱에 concierge 추가(P1, 문서)

- 소유자가 concierge를 P1에 더했다. `ops-console.md` §1.3에 concierge 조사 행 3개(공용 Dagster plane의 code location·job 5·sensor 3, BFF 세션·admin proxy, 로그·호출 표면 — LLM은 동기 `requests`·ETL 호출은 run worker), §13 표에 "P1 Concierge", §13.2 채택 메모(DB 역할 하나라 §5.7 권한 강제가 DB 경계로 안 됨·`ops_console` 스키마·run worker sink·`datasets` 미제공·`crawl_runs` 앱 확장 칸·BFF ticket·Manager `ops_console` 블록은 #691 뒤 별도 PR·배포는 Claude).

## 2026-12-12 — T-320a 등록(ui 0.2.10 권장값·발행 산출물 불일치)

- PR114가 `versions.json` 권장값을 ui 0.2.10·tokens 0.1.11·toast 0.1.10으로 올렸지만 발행 산출물이 없어, frontend consumer guard를 `d564519c`(py dev7 릴리스 기록)로 올린 H1 B PR 7개가 모두 실패했다. 소비자는 Python policy checkout만 `d564519c`, frontend guard는 dev6 릴리스 기록 `e6f3d50f`로 나눠 두었다. 발행(또는 권장값 되돌림)은 [T-320a](tasks/T-320a-ui-0.2.10-release-artifacts.md).

## 2026-12-12 — py 0.1.0.dev8 발행·ui 0.2.10 catalog 동결

- `py-v0.1.0.dev8`(tag object d1df9b8 → 060ee844b6e57db68b17a32344201e41b9316315, packageTree a2344e4, pre-release)를 발행했다. dev7(088fa94)이 P0b 병합 전에 발행돼 같은 버전 재발행 금지로 dev8이다. python-package(3.11·3.13·ops-postgres) success(run 48943277245). uv 0.11.21·python:3.13로 두 번 빌드해 바이트 일치(wheel `50b77b84…e376`, sdist `a5dab41c…cda9`), 재다운로드 `sha256sum -c` OK.
- 같은 소스의 main pack artifact 16603492602로 ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog(`frontend-artifacts.json`)를 동결했다. SRI·SHA256·package metadata·고지 동봉 확인.
- NOT_RUN: consumer-smoke(채택 PR의 각 저장소 CI가 맡는다).

## 2026-12-12 — 운영 콘솔 P0b(T-322, `claude/ops-console-p0b`, PR #116)

- `RequestIdMiddleware`(M4.1·peer 판정 trust), `ops_action`·`ops_log`·`ops_request_log`·`ops_call_log` DDL, `ActionStore`(멱등·lease 만료 unknown·rejected 미저장·actor 격리·원장 `action` 원자), `OpsLogHandler`(가림·`log.tail` 같은 transaction), `RequestLogMiddleware`(표본·route 템플릿·HMAC client). ticket ADR-015 처분을 T-312에 기록.
- 시험(PostgreSQL 18, WSL Docker): `tests/ops` + `test_http.py` 134 통과 — 동시 같은 키 6건 중 1건만 new, lease 만료 → unknown → recover → accepted, 늦은 complete 거절, 로그 행과 `log.tail` 1:1, runtime 역할 로그 삭제 거부.

## 2026-12-12 — py 0.1.0.dev7 발행·기록

- `py-v0.1.0.dev7`(tag object 567b9e2 → 088fa9450471b5317580f0c23139633115a1728e, packageTree e43de92, pre-release)를 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev7.md)을 남겼다. dev7 하나에 PR114(운영 콘솔 P0)와 PR115(heartbeat 재시작 고리 수정)가 함께 들어 있다. `versions.json` Common ref·packageTree를 이 값으로 올렸다 — 소비자 핀 PR은 이 PR 병합 커밋을 policy ref로 쓴다.
- python-package CI(3.11·3.13·ops-postgres) success(run 48938630780). uv 0.11.21·python:3.13로 두 번 빌드해 바이트 일치(wheel `bc1b156b…0171`, sdist `65f8aa5f…ed33`). 재다운로드 `sha256sum -c` OK.
- 소비자(H1 heartbeat): Transport #373·Weather #350·Geo #666·Map #1643·PinVi #865·Concierge #295·Manager #687(초안, dev6 → dev7 재핀).

## 2026-12-12 — py 0.1.0.dev7 준비(heartbeat check의 앞 실행 파일 무시, `claude/py-heartbeat-stale-file`)

- H1 적대 리뷰 P1: 재시작 뒤 `/tmp`에 남은 앞 실행의 낡은 heartbeat 파일 + `init: true` 아래 같은 writer PID로, 첫 healthcheck이 새 프로세스를 SIGKILL하는 재시작 고리. dev6 이미지로 재현(45초에 재시작 6회).
- `check_heartbeat`가 PID 1 시작(BOOTTIME)보다 오래된 파일로는 escalation하지 않고, 죽이기 전 PID가 heartbeat 래퍼인지 cmdline으로 확인한다. dev7 이미지 같은 시나리오 재시작 0회·healthy.
- 시험: 재현 시나리오(beat·starting), PID 1 직후 파일, PID 재사용, `/proc/<pid>/stat` comm 괄호·공백 파싱, 실제 `/proc` 읽기.

## 2026-12-12 — 운영 콘솔 P0 공용 프리미티브(T-320, `claude/ops-console-p0`, PR #114)

- py extra `ops`: 원장 DDL(두 번 미루는 deferred apply·CACHE 1·advisory xact 잠금·RC/RR dedupe 분기·`SECURITY DEFINER`·권한), tailer, WS `{ops}/live`·ticket 발급·polling 대체, Dagster 브리지(leader·epoch fencing·catch-up), 가림·서명·동작 계약·calllog(`bounded_request(sink=)`)·cursor·purge. ui `@kor-travel/ui/ops`·`ops-ticket`. PinVi `api_call_logging`은 B1(T-420 BLOCKED) 때문에 이식하지 않고 명세로 새로 썼다.
- 통합 시험(실제 PostgreSQL 18, WSL Docker — 지원 대상은 PG18만): 동시 commit 8×40 + 10% rollback에서 tail reader 누락 0(30회 반복 통과 — 처음 1/12 실패는 시험 reader의 종료 판정 경합이었고 고쳤다), 긴 transaction 중 다른 commit 지연 <1초, savepoint, RR 생산자, RR·SERIALIZABLE + 같은 dedupe_key, 458형 once-deferred 대조군은 40P01이 나고 두 번 미루기는 IMMEDIATE 경로 포함 무교착, 삭제 중 재전송 RR snapshot 무누락, runtime 역할 우회 6종 거부, WS handoff 동시 쓰기 60건 빈틈·중복 0.
- 실측(dev box WSL Docker, PG 18 — n150 아님): 단일 생산자 emit commit p50 6.4·p99 10.7 ms(기준 commit p99 9.6 ms), 잠금 보유 추정 p50 5.9·p99 10.4 ms; 8 생산자 동시 emit commit p50 43·p99 200 ms(기준 p99 13.9 ms) — 원장 잠금이 WAL flush를 직렬화해 group commit 이점을 잃는다(대기 추정 p99 195 ms). WAL fsync 평균 5.4 ms(분포는 NOT_RUN). 브리지 catch-up 500 이벤트: 할당 xid 1(subtransaction 0), 반영 insert 구간 4.6 ms, fenced transaction 0.07초(`emit_events` 묶음 전 0.53초). RR 500 이벤트: 충돌 없음 subxact 1, 충돌 1건 fallback subxact 501(드문 경로). 100k 행 tail 조회 0.07~0.19 ms, 재전송 1,000건 0.9 ms.
- NOT_RUN: n150급 장비 실측, 공용 Dagster webserver GraphQL 비용(외부 장비), Map 긴 적재 transaction 포함 실측(P1 Map 채택에서).

## 2026-12-12 — py 0.1.0.dev6 발행·기록

- `py-v0.1.0.dev6`(tag object 88dd505 → cda3c1a7fcdc64acde9a2ab6b2cfeebf35bc73c1, packageTree 76eee32, pre-release)를 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev6.md)을 남겼다. `versions.json` Common ref·packageTree를 이 값으로 올렸다 — 소비자 핀 PR은 이 PR 병합 커밋을 policy ref로 쓴다.
- python-package CI(3.11·3.13) success(run 48921675741). uv 0.11.21·python:3.13로 두 번 빌드해 바이트 일치(wheel `b85e56d6…7f22`, sdist `5b234cb5…2960`). 재다운로드 `sha256sum -c` OK.
- 소비자(H1 heartbeat): Transport #373·Weather #350·Geo #666·Map #1643·PinVi #865·Concierge #295·Manager #687(초안).

## 2026-12-12 — heartbeat 파일 healthcheck(py 0.1.0.dev6 준비, `claude/py-heartbeat`)

- odroid healthcheck 실측(읽기 전용 `docker inspect` 23개): Python 분당 약 7.5회·Node 약 6.7회 새 프로세스. 부하 때 probe timeout이 건강한 서비스를 unhealthy로 만든다.
- `kortravelcommon.heartbeat`를 더했다 — 프로세스 안 스레드가 serving 경로(loopback gRPC `Check`·HTTP GET)를 점검하고 성공할 때만 파일을 원자적으로 갱신, Docker는 `find -mmin +2 -exec false {} +`로 신선도만 본다. 래퍼 CLI는 대상 명령을 같은 프로세스에서 실행한다.
- 시험 18개(실제 프로세스: 정상·SIGSTOP 정지·serving 경로만 막힘·SIGKILL, gRPC SERVING·NOT_SERVING·지연, GNU find 종료 코드 경계). 전체 874 통과(WSL, Python 3.13).
- 병합·태그 `py-v0.1.0.dev6`·발행 기록은 별도(release.md). 소비자: Transport code server, Manager의 Geo·Weather code server.

## 2026-12-12 — py 0.1.0.dev5 발행·기록

- `py-v0.1.0.dev5`(tag object 6633e11 → 8216eeb4007eef8d34cf882d1e8af6a63d979650, packageTree 70b0e48, pre-release)를 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev5.md)을 남겼다. `versions.json` Common ref·packageTree를 이 값으로 올렸다 — 소비자 핀 PR은 이 PR 병합 커밋을 policy ref로 쓴다.
- python-package CI(3.11·3.13) success(run 48882964967). uv 0.11.21·python:3.13로 두 번 빌드해 바이트 일치(wheel `f93417fb…3fcd`, sdist `62f128f7…6acf`). 재다운로드 `sha256sum -c` OK.
- 소비자: Weather #347·Transport #371·Geo #663(초안). Map·PinVi·호스트 이미지는 갱신 불필요.

## 2026-12-12 — Dagster run 런타임 공용화(py 0.1.0.dev5)

- Weather(`prometheus_multiprocess`·`process_role`·`runtime`·`transient_retry`)와 Transport(`app.dagster.runtime`)의 프로젝트 무관 부품을 `dagster_runtime`·`dagster_retry`·`process_role`·`prometheus_multiprocess`로 옮겼다. 두 저장소 적대 리뷰의 수정(float 압축 단조성, 읽는 쪽 공유 잠금, `orig_argv`의 `api grpc` 판정, op 안 대기의 종료 요청, 별칭 충돌, job 수준 `op_retry_policy` 대기)과 시험을 함께 옮겼다.
- `build_bytecode`에 `--source DIR`(앱 소스 checked-hash)을 더했다. Weather·Transport Dockerfile의 `compileall -q -j 0 --invalidation-mode checked-hash`와 같은 결과다(force·optimize 0, 범위 밖 cache 목적지 거절).
- 새 extra `prometheus`(`prometheus-client>=0.20,<1`). CI python-package는 이 extra도 설치한다.
- `prometheus_multiprocess`·`process_role`·op 안 재시도는 현재 Weather 한 곳이 쓴다(AGENTS §6.7 "소비자 1곳" 예외). 사용자가 공용화를 지시했고, 같은 문제(run마다 새 run worker가 multiprocess 파일을 남김)가 Dagster code location마다 같은 형태로 생긴다는 근거로 옮긴다.

## 2026-12-04 — py 0.1.0.dev4 발행·기록

- `py-v0.1.0.dev4`(tag object d2ec2f9 → ebae0766505b81985de3c072ebbad117d4c04d1d, packageTree 89a3b0e, pre-release)를 발행하고 [릴리스 기록](evidence/releases/py-0.1.0.dev4.md)을 남겼다. `versions.json` Common ref·packageTree를 이 값으로 올렸다 — 소비자 CI의 `check_versions.py --strict-python-application`이 이 registry로 핀을 판정하므로, 소비자 핀 PR은 이 PR 병합 커밋을 policy ref로 써야 green이 된다.
- python-package CI(3.11·3.13) success(run 47279557103). uv 0.11.21·python:3.13로 두 번 빌드해 digest 일치(wheel `540a39bc…aeaf4`, sdist `c12e6cd4…f35f8`). 재다운로드 `sha256sum -c` OK.
- 소비자: Transport·Weather 핀 PR(초안). Map·PinVi·호스트 이미지는 갱신 불필요.
- 후속(기록만): `refresh_reverse_addresses` 끝의 잔여 확인 `page(cursor, 1, …)`·`page("", 1, …)`도 `_work` 술어 + `LIMIT`(+ ORDER BY target_key)라 같은 nested loop 형태다. 운영 transport의 `page` 계열 질의(같은 술어 + ORDER BY·LIMIT)는 평균 약 0.75~1초·회당 약 8.5~9.2천 블록이지만 refresh run에서만 돌아(17일 수십 회) sensor보다 훨씬 드물다. 고치려면 잔여 확인을 `_any`로 바꾸되 cursor 의미(`target_key > cursor`)를 보존해야 한다.

## 2026-12-04 — 주소 갱신 sensor `has_work` count 전환(py 0.1.0.dev4)

- 출처: Transport PR #345 "후속 제안 4" — `fuel_stations` seq scan 최대 호출자가 common reverse-address `has_work`(PR #345 작성 시점까지 2,067회·평균 4.1초·회당 4.8만 블록), 할 일이 없을 때 LIMIT 1 nested loop가 목표 1.4만 개를 전부 probe.
- 재측정(읽기 전용, odroid `kor-travel-shared-postgres`, `kor_travel_geo.x_extension.pg_stat_statements` dbid별, stats_reset 2026-11-17): transport queryid -3158613868308732705 2,154회·평균 4,136 ms·최대 9,742 ms·회당 48,302 블록, 누적 8,908초(17일, 하루 약 520초). weather -6850323125540156720 2,289회·평균 361 ms·회당 4,460 블록. 같은 원천 비교의 count 형태(`summary()`의 due count)는 이미 회당 약 8,480 블록이었다 — hash join.
- EXPLAIN: `LIMIT 1`·`NOT EXISTS … LIMIT 1`·`SELECT EXISTS(…)` 모두 Nested Loop (Anti) Join, 추정 due 13,734행(실제 0). count(LEFT JOIN 술어 그대로)·count(NOT EXISTS)는 Hash (Anti/Left) Join. 교대 4회: transport 0.89~2.14초 → 0.17~0.35초(49,455 → 8,520 블록), weather 55~96 → 14~16 ms(4,463 → 253 블록). 측정 중 odroid load average 11(4코어)이라 시간은 흔들리고 블록 수가 안정 지표다.
- 수정: `has_work`·`pending_failures`가 `select(count()).select_from(_joined()).where(술어)`를 쓴다(`_any`). 술어는 그대로다. 회귀 시험은 SQLite에서 원천·entries 비교 SQL에 `COUNT(`가 있고 `LIMIT`이 없음을 본다(CI에 PG가 없어 plan은 위 운영 EXPLAIN이 근거).
- 기각: entries만 보는 시간 기준 사전 검사(10 ms)는 신규·좌표 변경 위치를 못 보므로 원천 비교를 대신할 수 없다. 원천 watermark(`updated_at` 등)·trigger는 소비자마다 원천 SELECT가 달라(Transport 5개 표 UNION ALL) 누락 시 할 일을 놓치는 정확성 위험이 있고, 남은 비용(하루 약 144회 × 0.2~0.35초)에 비해 크다.
- 적대 리뷰 2인(planner·성능 / 의미·시험): P1·P2 없음. 합성 PG17에서 1M행 할 일 없음 count 0.46초(Parallel Hash, temp spill) vs LIMIT 1 4.1초·400만 블록, 모든 행이 할 일(force)이어도 0.53초, entries 통계를 낡게 해도 hash 유지. 새 시험은 옛 코드에서 2건 실패 확인. P3 반영: 시험에 회귀 의도·`pending_failures` COUNT 확인, docstring의 hash join 단정 완화, CHANGELOG에 `pending_failures`는 일관성 목적임을 명시.
- 별도 관찰(이 PR 밖): transport `reverse_address_entries`는 `last_autoanalyze`가 비어 있고 `n_live_tup` 244(실제 14,142). 오추정의 주원인은 OR 술어라 이 수정과 무관하다. `page(cursor, 1, …)` 잔여 확인(LIMIT·ORDER BY)은 refresh run에서만 돌아(17일 수십 회) 그대로 둔다.

## 2026-12-04 — ui 0.2.9 main pack catalog 동결

ui 0.2.9·tokens 0.1.10·toast 0.1.9를 #104 병합 커밋 6aacddb4의 main CI 산출물로 `frontend-artifacts.json`에 동결했다. [산출물 검증 기록](evidence/releases/pressed-toggle-ui-0.2.9-catalog.md)

## 2026-12-04 — 토글 버튼 눌림 표시(issue #103, ui 0.2.9에 포함)

- Map 관리 UI Dagster 실행 상세 리뷰(Map PR #1570)에서 나왔다: `DagsterLogControls` "오류 로그만 보기"가 `Button variant="outline" aria-pressed`인데 outline에 `aria-pressed:` 스타일이 없어 켜짐/꺼짐이 같았다.
- 컴포넌트 한 곳(`variant={on ? "secondary" : "outline"}`)이 아니라 디자인 시스템에서 고쳤다: `outline`·`ghost`에 `aria-pressed:border-primary bg-accent text-accent-foreground`(+ `dark:aria-pressed:*`). 지도 종류 필터 눌림과 같은 brand 테두리·tint 배경이다. Toggle 원시 컴포넌트를 새로 두지 않은 까닭: 현재 토글은 모두 `Button`+`aria-pressed`이고, variant에 두면 앱의 같은 패턴도 함께 고쳐진다.
- ui 0.2.9는 #102로 main에 올랐지만 catalog 동결·소비자 채택 전이라 같은 버전에 넣었다(버전 재발행 아님). tokens·toast의 내장 정책 bytes는 바뀌지 않는다.
- 문구: Common의 "다음 로그 페이지"를 정본으로 두고, Map events-panel의 "다음 이벤트 페이지"는 Map 이관 때 맞춘다.
- 접근성 리뷰 반영: dark에서 켜짐/꺼짐이 색상(hue)으로만 갈려(테두리 2.06:1·배경 1.02:1) inset 1px 굵기 단서를 더했고, forced-colors에서 켜짐 배경이 지워져 `Highlight`/`HighlightText`(`forced-color-adjust: none`)로 칠한다. 켜짐 hover는 지도 종류 필터처럼 brand-hover. 지도 종류 필터도 굵기 단서·forced-colors를 받는다. PinVi admin의 accent 재정의(#ff385c on #ffeef1 3.14:1)는 PinVi 채택 항목으로 남겼다.
- 재리뷰: `forced-color-adjust: none`이 켜진 버튼의 포커스 outline까지 `--kt-focus`로 고정해 검은 Canvas에서 2.96:1이었다 — forced-colors 켜짐 포커스 outline을 `CanvasText`로(버튼·지도 종류 필터). smoke는 세 버튼의 forced-colors 키보드 포커스 outline 색과 inset 굵기 단서의 색·1px을 대조한다.
- 시험: vitest `button-pressed.test.tsx`, 설치형 Next smoke `pressed-browser.spec.ts` 16건(light·`.dark`·OS 설정 dark·forced-colors, hover·키보드 포커스, 색 해석 실패 표식). Chromium의 `Highlight`는 반투명이라 같은 표면 위 probe와 합성색으로 비교한다. 로컬은 Playwright 1.65·Node 26.13.1 컨테이너에서 CI packages job 순서로 실행했다.

## 2026-12-03 — 지도 필터 칩 해제 버튼 coarse 터치 영역(ui 0.2.9)

- Transport admin UI 수정 중 발견: `map-controls.css` 칩 해제 버튼이 24px이고 coarse 블록이 combobox만 44px로 키워, 터치 화면 해제 영역이 24px였다. 공용 패키지가 소유하도록 고쳤다 — Transport는 로컬 덮어쓰기를 넣는 중이고 이관 때 지운다.
- 보이는 버튼·아이콘·칩 높이는 그대로 두고 `::after` 44×44px로 넓혔다. 칩 줄이 가로 스크롤 상자라 영역을 잘라내므로, coarse에서 칩 줄을 combobox border까지 늘리고(음수 margin-block) 칩 간격·끝 여백을 10px로 둬 이웃 칩과 겹치지 않게 했다. `.kt-map-workspace` 밖·fine 포인터는 그대로다.
- 시험: 새 smoke `map-chip-browser.spec.ts`(320/390 coarse·1440 fine). 로컬에서는 정적 HTML + Chromium(hasTouch)으로 hit 44×44·넘침 없음·fine 24px을 먼저 확인했고, 설치형 Next smoke는 CI(docs workflow)가 실행한다.
- ui 0.2.9·tokens 0.1.10·toast 0.1.9(내장 정책 bytes 변화로 patch). npm 발행 없음 — 병합 뒤 main pack catalog를 동결하고 소비자가 vendored tgz를 올린다.

## 2026-12-02 — vworld 고정 ref 되돌림(3b174abe)

- 직전 갱신(#100)에서 python-vworld-api ref를 `88e93f54`로 올렸으나, `packages/py/kor-travel-common/pyproject.toml`이 vworld를 `3b174abe`로 직접 의존한다. 소비자(transport)가 레지스트리를 따라 vworld를 올리면 같은 lock 안에서 URL이 충돌해 해석이 실패한다(`conflicting URLs for package python-vworld-api`).
- 그래서 레지스트리 vworld ref를 패키지 의존과 같은 `3b174abe`로 되돌린다. vworld `88e93f54`(형식 변경 감지·GetFeature 경로 수정) 채택은 다음 py 릴리스에서 패키지 의존과 레지스트리를 함께 올린다. kasi·krex ref는 그대로다.

## 2026-12-02 — provider 라이브러리 고정 ref 갱신(kasi·krex·vworld)

- 레지스트리 `providers.packages`의 고정 ref 세 개를 각 저장소 main 머지 커밋으로 올렸다: python-kasi-api `4259e574`→`132ff7c2`(#8 공휴일 `holiday_month`·#9 형식 변경 감지), python-krex-api `989dfebf`→`c5b31609`(#22 휴게소 표준데이터 새 필드 이름·#23 형식 변경 감지), python-vworld-api `3b174abe`→`88e93f54`(#5 형식 변경 감지·GetFeature 응답 경로 수정).
- 배경: 2026-12-02 data.go.kr 휴게소 표준데이터가 필드 이름을 바꿔 krex가 노선·방향·주유소 여부를 약 6주간 None으로 읽은 사고. 모든 python-*-api에 형식 변경(schema drift) 감지를 넣었다. transport CI의 `check_versions.py --strict-python-application`이 이 ref와 다른 핀을 NOT_RECOMMENDED로 막으므로, 소비자(transport #324·#325 등)가 새 ref로 핀을 올리려면 이 갱신이 먼저다.
- ref가 없는 provider(krairport·kma·airkorea 등)는 정책상 보고만 한다 — 바꾸지 않았다.

## 2026-11-29 — py 0.1.0.dev3 릴리스 후속 기록

- 2026-11-28 발행한 `py-v0.1.0.dev3`(tag object 95ed2f5 → aefdc8695aecc09fd73c97c083b00e6379681c07, packageTree 10aec37, pre-release)의 main 문서 기록이다. CHANGELOG py 0.1.0.dev3 절과 [릴리스 기록](evidence/releases/py-0.1.0.dev3.md)을 추가했다.
- 발행자 기록: python-package CI(3.11·3.13) success(run 46099700423), uv 0.11.21·python:3.13로 두 번 빌드해 digest 일치. wheel `4b282edf…87eb80`, sdist `fc39353e…655618`. 이 PR에서 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS` OK와 wheel 안의 `dagster_ops.py`·LICENSE·NOTICE를 확인했다. 두 번째 빌드 재현은 NOT_RUN이다.
- 소비자: Map #1572(6ddb0eba)·PinVi #817(ca0002ba)이 py 0.1.0.dev3·ui 0.2.8·tokens 0.1.9를 채택했다. 공용 Dagster 호스트 이미지는 Manager vendored wheel 갱신 전까지 dev2다. dev2→dev3 `packages/py` 차이는 `dagster_ops`와 시험·README·버전뿐이라 daemon 동작에는 영향이 없다.
- `pyproject.toml` 버전은 `0.1.0.dev3`로 둔다. 버전 규칙(T-026, [commonization plan](plan/commonization-plan-2026-11-17.md))상 dev 번호는 다음에 `packages/py`를 바꾸는 PR이 올리고, 릴리스 §2.2-4에 따라 이 문서 PR은 package·lock을 바꾸지 않는다.

## 2026-11-28 — 수집 파이프라인 Common 산출물 정본 고정

운영 UI·tokens·toast 패키지의 main CI 산출물과 Python Common 0.1.0.dev3를 고정했다. [산출물 검증 기록](evidence/releases/collection-pipeline-ui-0.2.8-catalog.md)

## 2026-11-28 — Dagster 운영 실행 제어 계약

관리자가 공용 인스턴스의 자기 저장소 실행을 즉시 취소하거나 실패한 전체 실행을 재실행할 때 쓰는 Python 계약을 추가했다. 실행 위치와 저장소를 확인하고, 원본에 고정한 제출 키로 중복을 막는다.

## 2026-11-24 — kor-travel-common Python canonical ref f1faf56(py 0.1.0.dev2)

- #90 병합(f1faf56, tag `py-v0.1.0.dev2`, release 자산 wheel·sdist·SHA256SUMS, 같은 source 두 번 빌드 digest 일치)에 맞춰 `providers.packages.kor-travel-common`의 ref·packageTree를 ec5e168/18d82c4 → f1faf56/b715d42로 옮긴다. 소비자는 Python 핀과 정책 checkout ref를 함께 올린다.

## 2026-11-24 — daemon 연결 풀 잠금 밖 대기·env 설정·webserver pre-ping(py 0.1.0.dev2)

- 감사(2026-11-23 수집 실패) §1.4: n150 daemon에서 기동 4.8시간 동안 pool 부족 경고 574건, sensor/scheduler 반복 실패. #86에서 2+2→4+4로 늘렸지만 대기 10초는 `DaemonQueuePool.connect`가 수명 잠금 안에서 대기해 대기자가 직렬화(N×timeout)되어 1초로 묶어 두었다.
- 잠금을 scope·퇴역 검사와 `_inflight` 증감으로 좁히고 대기·생성·pre-ping은 잠금 밖 원 QueuePool에 맡겼다. dispose/recreate는 `_inflight`도 대여 중으로 본다. 대여가 `checkedout()`에 잡힌 뒤 `_inflight`를 줄여 공백이 없다. 시험: 대기자 8명·timeout 1초가 합계 3초 안에 모두 timeout(이전 약 8초), 반환 하나가 대기자 하나만 깨움, 16 thread×40회에서 상한 2+2 초과 0·누수 0, 생성 실패·timeout 뒤 `_inflight`·overflow 원복, 원 QueuePool 안에 있는 대여 중 dispose/recreate 즉시 거절, 퇴역과 대여 경합 50회 중 정확히 한쪽만 성공.
- 기본 대기 10초, 크기·대기 env(1~10·0~10·합 10 이하·1~20, ASCII 정수만). 기동 stderr에 적용 수치 한 줄. 상한은 리뷰 B 지적으로 좁혔다: 같은 DB role을 webserver·run worker가 함께 써 role 접속 한도가 먼저 걸리고, heartbeat 한 번은 storage 호출 둘이라 2×(6×20+11.4)≈262초가 Manager heartbeat 허용 300초 안에 들어야 한다(재검토 nit로 30→20). 대기 뒤 scope 재검증은 리뷰 A가 activation 종료와 잠금 밖 대기자 경합(이전 수명 pool이 다음 수명에서 연결을 빌려줌)을 재현해 넣었다. 두 리뷰어 재검토 APPROVE_WITH_NITS.
- webserver pre-ping: dagster-postgres 0.29.24 `optimize_for_webserver`가 `pool_pre_ping` 키 없이 engine을 다시 만든다. SQLAlchemy `CreateEnginePlugin`으로 그 호출(명시 `pool_size`, `poolclass` 없음)에만 pre-ping을 더하는 opt-in(`KOR_TRAVEL_DAGSTER_WEBSERVER_POOL_PRE_PING=1`)을 넣었다. 설치된 SDK의 세 storage `optimize_for_webserver`를 DB 없이 불러 pre-ping이 켜짐을 시험한다.
- Manager는 common wheel을 `docker/dagster-host/vendor/`에 vendor하므로 호스트 이미지 재빌드와 vendor 갱신이 있어야 운영에 적용된다(소비자 재핀만으로는 daemon 동작 불변).

## 2026-11-24 — PR88 병합과 ui 0.2.7 main pack catalog

- PR CI 9 job SUCCESS·로컬 Docker RED/GREEN·적대 리뷰 2인 반영으로 병합 R=f159ef3ca2883fae6dd33f0d0d46dc2bf98032e1. main push CI 3종 SUCCESS, artifact 14894046767의 ui 0.2.7·tokens 0.1.8·toast 0.1.7을 [catalog](evidence/releases/dialog-overflow-ui-0.2.7-catalog.md)에 동결했다. 소비자 이관은 R4 작업 뒤 각 저장소 PR이 소유한다(concierge는 ui 채택만으로 작업 상세 모달 넘침 해소, PinVi는 본문 수정 PR이 별도).

## 2026-11-24 — Dialog·AlertDialog 넓은 본문 가로 넘침(ui 0.2.7)

- 0.2.6 소비자 채택 중 발견: concierge 반복 작업 상세 모달이 390/320에서 본문 표 때문에 머리글·본문째 가로로 넘쳤다(390: 칸 419px > 안쪽 326px, 모달 scrollWidth 451 > 358; PinVi POI 생성 Dialog도 390에서 본문 넘침). 원인은 `DialogContent`(`AlertDialogContent`도 같음)의 grid가 칸을 지정하지 않아 암시적 `auto` 칸이 자식 min-content만큼 커지는 것이다. 칸 하나를 `grid-cols-[minmax(0,1fr)]`로 명시했다(소비자 `grid-cols-*` 우선, `unstyled` 제외). 넓은 표는 `Table` 컨테이너가 가로 스크롤한다.
- 앱 본문 안의 자기 grid(암시적 auto 칸)·폭 없는 입력 넘침은 common 몫이 아니라 각 앱 PR로 고친다. PinVi POI 생성 Dialog가 그 경우라(본문 grid 칸 313px > 본문 안쪽 294px) PinVi PR로 따로 고치고, concierge는 이 변경의 dist만으로 390/320 모달 넘침이 사라짐을 확인했다(표가 자체 스크롤).
- 시험: jsdom 클래스 계약 + smoke 320/390/1440(`dialog-overflow-browser.spec.ts`). 옛 클래스로 되돌리면 단위 1건·smoke 6건 FAIL(RED), 새 코드로 radix smoke 전체 94 passed/2 skipped. 적대 리뷰 2인 P0/P1 없음, P2(수치·서술·시험 공백)를 같은 PR에서 반영. ui 0.2.7·tokens 0.1.8·toast 0.1.7. catalog 동결은 main pack 뒤 별도 PR, 소비자 이관은 R4 작업 뒤 각 저장소 PR.

## 2026-11-24 — kor-travel-common Python canonical ref ec5e168(py 0.1.0.dev1)

- #86 병합(ec5e168, tag `py-v0.1.0.dev1`)에 맞춰 `providers.packages.kor-travel-common`의 ref·packageTree를 67efe2e/87951f9 → ec5e168/18d82c4로 옮긴다. 소비자는 Python 핀과 정책 checkout ref를 함께 올린다(이 registry를 담은 common commit). 정책 ref를 올리면 python-krex-api canonical ref 6646be5(#85)도 함께 맞춘다.

## 2026-11-24 — 재시도 sensor 순회·사유 없는 실패 분류·연속 실패 차단기(py 0.1.0.dev1)

- 감사(2026-11-23 수집 실패) §2.5 #6: 재시도 sensor가 FAILURE run을 최신순 100건씩 끝까지 다시 순회해, 실패 run이 쌓인 odroid에서 자기 10초 deadline으로 tick 338건이 실패했다. RUN_FAILURE event를 storage id high-water로 오래된 순서부터 읽고 판정한 곳까지만 전진하게 바꿨다(6시간 창, 다른 project는 `run_ids` 한 번으로 거름).
- §2.5 #8: `report_run_failed(run)`(데이터 없음)로 기록된 47건을 건너뛰던 것을 event 구조(RUN_CANCELING·STEP_FAILURE·RUN_START)로 분류해 launch 실패·worker 소실은 재예약, 취소·step 실패는 tag로 보고한다. 원문 message는 보지 않는다.
- §2.5 #9: `coalescing_schedule`에 선택 QUEUED 나이 상한. common에는 `max_runtime` 기본값이 없어(소비자가 RecoveryPolicy에 준다) 주기 비례 조정은 소비자 몫으로 CHANGELOG 이관에 적었다.
- §4 #2용 재사용 부품 `failure_breaker`(run 이력에서 같은 지문 연속 실패를 다시 계산, 저장 상태 없음)와 core-only `backoff`(jitter·Retry-After). common에는 다건 호출 재시도 헬퍼가 없다(`http.bounded_request`는 재시도하지 않는 계약). 기존 backoff는 주소 갱신 `next_retry_at` 하나뿐이라 jitter를 넣었다.
- §4 #8 common 몫: daemon primary pool 2+2 → 4+4. 대기 10초는 적대 리뷰에서 `DaemonQueuePool.connect`가 수명 잠금 안에서 대기해 대기자가 직렬화(N×timeout)됨을 실측해 1초로 두었다(잠금 밖 대기는 후속).
- 적대 리뷰 2인 반영: settle 120초(상태 갱신·id commit 역전·늦은 worker), 실패 뒤 실행 event·launch 경로 오류면 `worker_alive`로 보고만(중복 실행 방지), 옛 3필드 checkpoint가 cursor None으로 sensor를 멈추던 것 수정, 창 1시간, 빈 결과 전진. 차단기는 worker·launch 장애·취소·backfill을 세지 않고 RetryPolicy 래퍼를 풀며 page를 넘겨 센다. 분류·차단기 tag는 child에 상속하지 않는다. 재검토(2인 APPROVE_WITH_NITS) 뒤: settle을 SQL 필터 대신 순회 중 젊은 event에서 멈추는 방식으로(id·시각 역전 누락 방지), worker_alive engine 판별을 실패 기록 직전의 step 없는 오류로 좁힘, 차단기 지문 계산 수 상한(2×창)과 tag 선판정.

## 2026-11-27 — python-krex-api canonical ref 989dfeb

- transport가 휴게소 먹거리(Map ADR-127)를 수집하려고 python-krex-api #21(0502 `restBestfoodList` 경로 정정, 0615·0124 추가,
  404였던 `food_price`/`FoodPrice` 제거)을 핀한다(transport #304). `providers.packages.python-krex-api.ref`를 6646be5 → 989dfeb로
  옮긴다. 기존 메서드의 파서는 바뀌지 않았다. weather(894ea64)는 다음 정책 ref 갱신 때 맞춘다(`food_price` 미사용).

## 2026-11-24 — python-krex-api canonical ref 6646be5

- transport가 0405 부분 파싱 실패의 유효 행을 쓰려고 python-krex-api #20(`KrexPartialParseError`, `KrexParseError` 하위·기본 계약 불변)을
  핀한다. `providers.packages.python-krex-api.ref`를 894ea64 → 6646be5로 옮긴다. weather는 894ea64를 핀하고 있어 다음 common 정책 ref
  갱신 때 같은 SHA로 맞춘다(동작 변화 없음 — 예외 하위 클래스만 추가).

## 2026-11-23 — PR83 병합과 ui 0.2.6 main pack catalog

- PR CI 9 job SUCCESS·n150 RED/GREEN·적대 리뷰 반영으로 병합 R=05d7f91a4151a69d72b8bf1dc0007291c6ab2a61. main push CI 3종 SUCCESS, artifact 14803131043의 ui 0.2.6·tokens 0.1.7·toast 0.1.6을 [catalog](evidence/releases/touch-focus-ui-0.2.6-catalog.md)에 동결했다. 소비자 이관은 R4 작업 뒤 각 저장소 PR이 소유한다.

## 2026-11-23 — 선택 칸 터치 영역·아코디언 포커스·Dialog 긴 제목(ui 0.2.6)

- 0.2.5 뒤 prod 점검: concierge와 Map admin 390px에서 VirtualTable 행 체크박스의 44px `after`가 이웃 행으로 1~3px 넘쳤다(Map admin: 중심 왼쪽 21px hit-test가 다른 요소). 원인은 37~41px 행·24~36px 칸보다 큰 터치 영역이었다. md 미만 선택 칸을 44×44·padding 0으로 키워 체크박스 `after`와 칸을 일치시켰다(칸은 positioned로 만들지 않음 — 첫 안은 행 outline을 끊을 수 있어 적대 리뷰 뒤 바꿈).
- `AccordionContent`의 `overflow-hidden`이 열린 뒤에도 안쪽 포커스 outline을 잘랐다 → `overflow: clip` + clip-margin 4px(첫 안 clip-path는 레이아웃 넘침을 바깥 스크롤에 더해 리뷰 뒤 바꿈). Dialog 닫기 버튼이 긴 제목과 겹쳤다 → 버튼이 있을 때만 `DialogTitle` 자신이 `pr-7`(context, 소비자 `pr-*` 우선), `wrap-anywhere`.
- 시험: jsdom 클래스 계약 + smoke 320/390/1440 브라우저 기하·픽셀(잘림 대조군). ui 0.2.6·tokens 0.1.7·toast 0.1.6. catalog 동결은 main pack 뒤 별도 PR, 소비자 이관은 R4 작업 뒤 각 저장소 PR.

## 2026-11-23 — PR81 병합과 ui 0.2.5 main pack catalog

- PR CI 9 job SUCCESS·적대 리뷰 2인 P0/P1 없음으로 병합 R=fe141143cc8ba75e8fd0b6134e1c9e518e294fa2. main push CI 3종 SUCCESS, artifact 14782962353의 ui 0.2.5·tokens 0.1.6·toast 0.1.5를 [catalog](evidence/releases/field-focus-ui-0.2.5-catalog.md)에 동결했다. 소비자 이관은 각 저장소 PR이 소유한다.

## 2026-11-23 — 입력·선택 컨트롤 포커스 FS-7.8 정합(ui 0.2.5)

- concierge 390/320 격리 점검에서 input·select·textarea가 `outline-none`+3px 반투명 ring+테두리 색 변화로, 버튼·링크(2px outline·offset 2)와 다른 포커스를 그렸다. 원인은 공통 `Input`·`Textarea`·`NativeSelect`·`SelectTrigger`(와 `Checkbox`·`Switch`·`AccordionTrigger`·`ScrollArea`·`Badge`·선택 카드 `FieldLabel`)가 shadcn 원본 ring 레시피를 그대로 두고 있던 것이다. 0.2.3 Button·0.2.4 TabsTrigger와 같은 outline 하나로 맞췄다.
- 체크박스·스위치는 md 미만에서 after 터치 영역을 44px 이상으로 넓혔다(보이는 크기·데스크톱 밀도 유지). 새 `field-focus.test.tsx`. ui 0.2.5·tokens 0.1.6·toast 0.1.5. catalog 동결은 main pack 뒤 별도 PR, 소비자 이관은 각 저장소 PR이 소유한다.

## 2026-11-21 — PR79 병합과 ui 0.2.4 main pack catalog

- PR CI 9 job SUCCESS로 병합 R=9691080c73d582f581c0c40fd5c300a70c34d326. main push CI 3종 SUCCESS, artifact 14698374408의 ui 0.2.4·tokens 0.1.5·toast 0.1.4를 [catalog](evidence/releases/tabs-focus-ui-0.2.4-catalog.md)에 동결했다. 소비자 이관은 각 저장소 PR이 소유한다.

## 2026-11-21 — TabsTrigger 포커스 FS-7.8 정합(ui 0.2.4)

- 0.2.3의 `TabsTrigger`가 포커스에서 3px 반투명 ring·1px outline·`border-ring` 테두리 변화를 함께 그려 Button에 채택한 FS-7.8(outline 2px·offset 2px 하나)을 어겼다. Map은 로컬 tabs wrapper에서 덮어쓰고 있었다. 공통 `TabsTrigger`를 Button 레시피로 맞추고 `transition-all`을 색·배경·테두리 색·그림자 전환으로 좁혔다.
- 새 `tabs-focus.test.tsx`(default·line variant)는 옛 클래스로 되돌리면 실패함을 확인했다(RED→GREEN). ui 0.2.4·tokens 0.1.5·toast 0.1.4(내장 정책 bytes 변화로 patch). catalog 동결은 main pack 뒤 별도 PR, 소비자 이관은 각 저장소 PR이 소유한다.

## 2026-11-19 — T-222 병합과 ui 0.2.3 main pack catalog

- PR70 첫 CI의 320·390px drawer smoke 실패는 셀렉터 문제였다. 모달이 열리면 Radix가 바깥에 `aria-hidden`을 걸어 `getByRole`로 트리거를 못 찾는다(정상 접근성 동작). 225ddcd에서 열린 뒤 확인을 `data-slot` 핸들로 바꾸고 바깥 버튼이 역할 트리에서 빠지는 단언을 더했다. 시험 단언은 줄이지 않았다.
- PR CI 9 job SUCCESS로 병합 R=0e2a3f5aa16323df0d009360802661c9bc496dc6. main push CI 3종 SUCCESS, artifact 14500111373의 ui 0.2.3·tokens 0.1.4·toast 0.1.3을 [catalog](evidence/releases/admin-shell-ui-0.2.3-catalog.md)에 동결했다. T-222 DONE. 소비자 이관은 각 저장소 PR이 소유한다.

## 2026-11-19 — 관리자 셸(T-222, ADR-021)과 ui 0.2.3

- 소유자 요청: 모든 관리자 화면의 모바일 메뉴를 좌측 drawer로, 페이지 제목·설명을 한 줄 상단 바("영역 - 페이지")로. `AdminShell`·`AdminTopBar`·`AdminPageTitle`·`formatAdminTitle`과 `AppMenu` `orientation`·`compact`를 더했다. 기존 `AppMenu` 기본 마크업은 시험으로 고정했다.
- 공개 API 추가만 있어 ui 0.2.3 patch. 내장 정책 bytes 변화로 tokens 0.1.4·toast 0.1.3. UX-G1.2·G1.5·G1.6·RW-9·ui-contract를 ADR-021로 갱신했다.
- 로컬 WSL(Node 26.13.1/npm 12.0.1) `npm test` 전체·lint·check·doctor·check:policy PASS. drawer 이동 닫힘 시험은 변이(렌더 중 닫힘 제거)로 RED를 확인했다. Next build·브라우저 smoke는 로컬 디스크 여유 부족으로 NOT_RUN(로컬), CI가 실행한다.

## 2026-11-18 — PR68 main pack과 불변 catalog 후속

- 실제 source R=706aaa7821588dfca72f660c9161f56be2d0445f의 main push CI 3종 SUCCESS와 canonical artifact14430019630을 확인하고 SHA256/SRI·embedded policy·실제 minimal npm ci/127파일·exports/import를 검증했다. 첫 offline Pretendard metadata 누락 실패는 보존하고 prefer-offline 재시도로 PASS했다.
- [취득·설치·catalog evidence](evidence/releases/virtual-table-ui-0.2.2-catalog.md)의 실제 bytes로 세 공통 패키지 catalog만 동결한다. 원본 두 리뷰와 manifest·disposition/index도 bytes를 보존해 archive한다. source/versions/정책·다른 asset은 바꾸지 않는다.
- P merge 및 main pack R/P 동일성 대조는 부모 merge 뒤 후속이며 소비자 편집·이미지 빌드·배포는 미실행이다.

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

## 2026-11-18 — T-417 DONE(map 새 guard), T-416·T-419 종료

- map PR #1511 squash 병합 `7dc2af78915e7617ecbff3c748551f6442aecbff`: guard 호출 SHA·`common-ref` = `0dec9543c8c8730ce7b05837f2fbe6c31d4ede65`(T-029), 도구 규칙 입력 채움. 병합 head에서 '공통 프론트엔드 정책'·`frontend`·`docker-images`·`ci` success. 선행으로 map PR #1513(dev 포함 npm audit 게이트 한시 완화, GHSA-fc5q-39xc-vjpf)을 병합했다.
- T-417 DONE. T-416은 map ADR-124(PR #1507)와 integration map·T-417 기록으로 수용 기준을 모두 채워 DONE. T-419는 T-417이 T-025보다 먼저 병합돼 대상 없음으로 닫았다.
- integration map §4에 map 호출 SHA 갱신 행을 더했다. tasks.md 완료·열린 수를 실제 행 수(30·115)로 맞췄다.

## 2026-11-18 — T-029 병합, 병합 커밋 기록

- 옛 판 호출자 여섯(pinvi #778·weather #250·transport #209·docker-manager #612·geo #640·concierge #271)이 모두 병합된 것을 `gh pr view`와 기본 브랜치 workflow로 확인한 뒤 PR #65를 squash 병합했다. 병합 커밋 `0dec9543c8c8730ce7b05837f2fbe6c31d4ede65`, 트리는 head와 같다.
- 이 커밋을 호출 SHA·`common-ref`로 고정한 fixture 소비자 guard가 Node 26.13.1·npm 12.0.1로 PASS([44197736859](https://github.com/digitie/kor-travel-common/actions/runs/44197736859)).
- T-029 DONE. integration map과 T-417에 병합 커밋을 적었다. T-417은 T-416(Map ADR-124 PR) 때문에 BLOCKED로 남는다.

## 2026-11-18 — T-029 구현: 공통 Node 축 26.13.1

- 소유자가 2026-11-17에 모든 저장소의 Node 26 이전을 확인했다(조정 세션을 거친 구두 확인이라 저장소 안 링크는 없다). `versions.json` `axes.node.recommended` 26.13.1·`image` `node:26.13.1-bookworm-slim`, common `.nvmrc`·`engines.node`·lock을 같은 값으로. `frontend.yml`·`consumer-smoke.yml`은 `.nvmrc`(`node-version-file`)와 `axes.npm.recommended`를 읽는다. npm 축·floor·`@types/node`는 그대로.
- guard를 PR head로 고정한 fixture 소비자 실행에서 `test:toolchain`의 `B2 alias default registry` 시험이 실패했다. 실제 `versions.json`을 기본 registry로 읽으면서 정합 선언은 상수 22.23.1이던 결박이라, 그 값을 실제 `versions.json`에서 읽게 고쳤다. 고친 head에서 guard는 Node 26.13.1·npm 12.0.1로 PASS. [evidence](evidence/t029-node-axis.md).
- 공식 `node:26.13.1-bookworm-slim` index digest `sha256:5df79989ed685e09f0a98019db4cebfb22fb9df1a53c0161664a011f7ff6b0f1`(2026-11-18 조회)를 evidence에 적었다. `versions.json`은 digest를 싣지 않는다.
- 병합 조건: 옛 판 호출자 여섯(pinvi #778·weather #250·transport #209·docker-manager #612·geo #640·concierge #271) 전부 병합.

## 2026-11-18 — T-024 병합, 채택 커밋 기록

- PR #63을 squash 병합했다. 채택 커밋은 `e18d1892dcc3915a5e6e57ccad550a852b793780`. 병합 커밋 트리는 리뷰·CI를 마친 head와 같다.
- 이 커밋을 checkout해 일곱 소비자 main에 새 guard 대조 단계를 다시 돌렸다. pinvi·weather·transport·docker-manager·geo·concierge PASS, map은 도구 규칙 두 건(`.nvmrc`·`engines`, T-029 커밋으로 옮긴다). [evidence](evidence/t024-guard-model.md).
- T-024 DONE. 선행이 T-024뿐이던 T-424·T-467·T-436·T-474를 READY로 바꿨다(소비자 저장소에서 실행).

## 2026-11-18 — T-024 guard 모델 구현(ADR-019)

- `frontend-consumer-guard.yml`: main 정책 checkout을 없애고 `--policy`·`--canonical`·`--registry`를 `common-ref`에서 읽는다. 검사기 Node는 ref의 `.nvmrc`(`node-version-file`), npm은 ref의 `axes.npm.recommended`. 다른 저장소 호출이면 `job.workflow_sha`와 `common-ref`가 같아야 한다. 선택 입력 `root`(기본 `.`)는 fixture가 저장소 루트가 아닌 곳에 `.nvmrc`를 두기 위해 더했다.
- selftest: 시험 전용 고정 ref `81810cc`(브랜치 `selftest/t024-guard-ref-fixture`, Node 24.22.3·npm 11.20.0·zustand 5.0.16)를 `common-ref`로 고정한 fixture 소비자가 통과하고, 같은 fixture를 main 값 쪽으로 바꾼 네 변형은 실패한다. 이 ref가 main과 달라서 '그 뒤 main이 바뀌어도 통과'와 'guard 자신의 Node·npm이 ref 값'을 한 job이 함께 보인다.
- 옛 판 판정 불변은 시험 사본 대신 정책 세 파일 bytes 불변으로 확인했다(사본은 다음 정책 변경마다 결과가 달라져 영구 시험이 되지 못한다).
- 주간 지연 보고 `tools/frontend_guard_lag_report.py`: 일곱 소비자 main의 workflow에서 호출 SHA·`common-ref`·guard 판·main보다 뒤 커밋 수·정책 파일 차이·벤더 버전 차이를 표로 낸다. 어떤 실패에도 exit 0.
- 일곱 소비자 main 읽기 전용 실행: map 외 여섯 PASS. map은 도구 규칙 두 건(`.nvmrc`·`engines`, 이미 26.13.1)에 걸리며 T-029 커밋으로 옮긴다. 표는 [evidence](evidence/t024-guard-model.md).
- 채택 커밋 40자리는 병합 뒤 후속 문서 PR이 적는다.

## 2026-11-17 — T-486b 안 (가) 구현: 공용 instance에 `run_retries`만 추가

- 소유자가 안 (가)를 골랐다. Manager [#610](https://github.com/digitie/kor-travel-docker-manager/pull/610)(병합 `79032717`)가 `run_retries` 블록(standalone 사본과 같은 값)만 더하고 concierge 리터럴 다섯은 그대로 뒀다. `dagster/max_retries≥1` tag를 단 run(오늘은 pinvi 멱등 job 다섯)만 재시도된다.
- 운영 적용 전이라 task는 BLOCKED(외부 선행: 운영 적용, 소유자 일정)로 둔다.

## 2026-11-17 — T-486b 영향 자료: 값별 한도 1 일반 규칙은 map 동시 run을 줄여 미채택

- n150 공용 Dagster 최근 30일 41,116 run을 읽기 전용 GraphQL로 셌다. map의 `feature_update_request_queue_sensor`가 같은 job tag 값(`map/feature_update_request_worker`)으로 worker run을 tick당 최대 10개 내고 instance가 의도적으로 동시 4를 허용한다(실측 동시 실행 2·동시 존재 11). 적재 job도 동시 실행 2가 있었다. pinvi·concierge는 같은 값 동시 실행 최대 1, weather·transport는 odroid로 이전해 run 0.
- task의 차단 조건에 걸려 일반 규칙을 구현하지 않았다(Manager PR 없음). `run_retries`는 pinvi `max_retries=1` job 다섯만 재시도하게 되므로 별도 결정. 소유자에게 (가)~(라)를 물었다. 자세한 표는 [T-486b](tasks/T-486b-ktdm-shared-dagster-per-job-limit.md).

## 2026-11-17 — 소유자 결정: ADR-019·ADR-020 accepted, T-416 Node 26.13.1, T-486b 권고대로

- 소유자 답(원문): "ADR-019 … 추천안은 검사기가 각 서비스가 고정해 둔 common 버전에서 정책과 Node/npm 버전을 읽는 것입니다. / ADR-020 … 항목별로 수락·거부·보류를 정합니다. / Map의 Node 버전 고정 (T-416) … / 공용 Dagster의 job별 실행 한도와 재시도 설정 (T-486b) … — 이것들은 추천안 대로 node는 최신버전으로".
- [ADR-019](adr/019-frontend-policy-guard-model.md) accepted: guard가 정책 세 파일과 Node/npm 축(guard 자신의 Node·npm 포함)을 호출자의 `common-ref`에서 읽고, 지연은 막지 않는 보고로 본다. ADR-018은 축을 읽는 자리만 부분 대체. T-023 DONE, T-024 READY.
- [ADR-020](adr/020-python-ui-scope-after-resurvey.md) accepted: 계획 §1.5 15행을 권고대로 — 수락 12, 보류 2(C12·C13), 수락+보류 1(C2: 로깅 설정 철회·request-id 보류), 거부 0. ADR-011 부분 대체. T-027의 외부 선행 충족(남은 선행 T-022).
- T-416 채택. "최신 버전"은 nodejs.org 색인(2026-11-17 조회)의 가장 새 LTS 줄 최신 patch **26.13.1**(26 Lithium, 2026-11-10 보안 릴리스)로 읽었다. 가장 새 항목 `v27.0.0-alpha.0.1.1`은 alpha라 제외. npm은 공통 축 12.0.1 유지(26.13.1 동봉 npm 11.20.0으로 내리지 않음). Map 기록·핀은 Map ADR-124 PR.
- 공통 축이 22.23.1이라 Map이 새 guard로 옮기려면 축을 26.13.1로 올린 커밋이 필요하다. [T-029](tasks/T-029-node-axis-to-latest-lts.md)를 더했다(선행 T-024. 외부 선행: 공통 축 상향에 대한 소유자 확인, geo·concierge를 포함한 옛 판 호출자 전부의 이전 — 옛 판은 Node 22.23.1로 검사기를 돌리고 `--runtime`으로 main 축과 대조하므로 당일 갱신으로 피할 수 없다). T-417의 선행에 T-029.
- T-486b: 권고대로. 영향 자료를 먼저 만들고 자료가 권고를 뒷받침하면 구현한다. 자료는 별도 문서 PR로 task 파일에 싣는다.
- 리뷰: 독립 적대 리뷰 2명(둘 다 PASS-with-fixes, BLOCKER 0). MAJOR(T-029 외부 선행·geo/concierge·guard 자신의 Node, T-023 완료 처리, resume·journal, T-417 잔여 문구, T-029의 결정 범위)와 MINOR를 반영했다. [report](reviews/adversarial/2026-11-17-adr-019-020-owner-decisions.md).
- 검증: `tools/validate_plan.py` 상세 task 145·오류 0, `tools/validate_document_links.py` 오류 0, `git diff --check` 통과. 패키지 빌드·unittest는 `NOT_RUN(문서 전용)`.

## 2026-11-17 — 공통화 계획 확인 pass(N1~N4) 반영

- 2회차 리뷰어의 확인 pass가 25건 해소를 확인하고 새 지적 넷을 냈다. 넷 다 코드에서 확인하고 반영했다.
- N1: T-025 릴리스 날 옛 guard에 남은 소비자의 재vendor에 task가 없었고 T-415가 그것과 어긋났다. Map의 T-419(T-025 릴리스 당일 `ui`·`tokens` 재vendor, T-417 미완일 때)를 더하고, T-025의 외부 선행에 T-424·T-474 병합과 T-467·T-436 병합 또는 당일 재vendor 확인을 넣었다.
- N2: T-025의 올림을 patch(`ui` 0.2.2·`tokens` 0.1.3·`toast` 0.1.2, breaking 없음)로, admin-kit의 peer를 `@kor-travel/ui` `>=0.2.1 <0.3.0`·`@kor-travel/tokens` `>=0.1.2 <0.2.0`으로 적고 두 조합 설치·빌드를 수용 기준에 넣었다.
- N3: 새 guard는 고정 커밋의 정책에 admin-kit이 없으면 건너뛴다. 공백을 적어만 두는 안 대신, 호출 SHA를 T-221이 지정한 admin-kit 채택 커밋으로 올리고 `ui`·`tokens`를 재vendor하는 것을 채택의 첫 단계로 넣었다(계획 문서 §4.8). T-221이 그 커밋을 지정한다.
- N4: shim 넷은 경로나 이름이 다르다(`tabs-variants`→`ui/tabs`, `native-select-option`→`ui/native-select`, `data-table`→`ui/virtual-table`과 이름 둘, `AlertDialogClose`→`AlertDialogCancel`). T-418·T-468·T-437을 원 경로·원 이름으로 고치고 K-50의 앱 잔류 목록에서 `data-table.tsx`를 뺐다.
- task 33개(common 11·map 6·pinvi 2·weather 5·transport 6·manager 3). 후보 수는 그대로다(63건).
- 검증: `tools/validate_plan.py` 상세 task 144·오류 0, `tools/validate_document_links.py` 오류 0, redaction·secret scan 0건, `git diff --check` 통과. 패키지 빌드·전체 unittest는 `NOT_RUN(문서 전용)`.

## 2026-11-17 — 공통화 계획 리뷰 2회차 반영

- 2회차 적대 리뷰(BLOCKER 2, MAJOR 8, MINOR 15)의 finding을 코드에서 다시 확인하고 반영했다. 기각한 finding은 없다.
- 관리자 부품 묶음을 `@kor-travel/ui` 0.3.0의 하위 경로가 아니라 선택형 산출물 패키지 `@kor-travel/admin-kit`로 내기로 바꿨다(계획 문서 §4.8의 비교). 부품을 쓰지 않는 소비자의 재vendor, 현재 값 전환 단계, 그 단계가 다른 팀과 범위 밖 저장소를 기다리는 일, Map의 T-416 의존이 없어진다. 검사기 두 판 모두 선언하지 않은 산출물을 건너뛰고(`:145@97f8ed9`, `:129@55a921b`) `@kor-travel/toast`가 같은 모양의 선례다. 선행은 T-025 하나다: 지금은 정책에 패키지를 더하는 것만으로 `ui`·`tokens`·`toast`가 다시 pack된다.
- guard 모델의 권고를 '정책과 Node/npm 도구 축을 호출 커밋에서 읽기'로 바꿨다. 예고 필드 안은 예고 자리 하나·끝이 없는 창·Node/npm 미포함·긴급 경로 부재가 드러나 대안으로 내렸다. 결정은 ADR-019(소유자)다.
- T-314는 새 cursor 기능을 켠 호출자만 새 형식을 쓰게 고쳤다. `StallClock.from_dict`가 필드 추가를 거절해(`stall.py:79-83`) weather가 직접 읽는 cursor 안에 구획을 넣을 자리가 없었다.
- T-025는 내장 사본을 패키지 자기 것으로 줄이는 방식(소비자 `check:dependencies` 명령 줄 불변)으로 정하고 세 패키지의 릴리스를 범위에 넣었다.
- K-40·K-41을 '나중에 공유'로 내렸다(tag는 각 저장소의 자기 관리자만 읽는다. pinvi는 API 쪽 정적 sensor 목록이 묶여 있다). K-25(보안 헤더·CORS, 공유하지 않음)와 K-66(순수 재수출 shim, 지금 공유)을 더했다. T-222·T-315는 없앴다.
- task 32개(common 11·map 5·pinvi 2·weather 5·transport 6·manager 3), 후보 63건(지금 7·나중 26·공유하지 않음 30).
- 검증: `tools/validate_plan.py` 상세 task 143·오류 0, `tools/validate_document_links.py` 오류 0, redaction·secret scan 0건, `git diff --check` 통과. 패키지 빌드·전체 unittest는 `NOT_RUN(문서 전용)`.

## 2026-11-17 — 공통화 계획 리뷰 1회차 반영

- 1회차 적대 리뷰(BLOCKER 1, MAJOR 8, MINOR 10)의 finding을 코드에서 다시 확인하고 반영했다. 기각한 finding은 없다. 설계 패널 문서가 다른 뜻으로 쓴 T-414·T-480a는 T-416·T-417·T-480b로 바꿨다. `docs/survey/`의 T-026·T-219·T-314 언급은 geo·pinvi 저장소 자체의 task 번호라 그대로 뒀다.
- guard 모델(§4.1)을 다시 설계했다. 처음의 '직전 버전 허용 + 만료일'은 소비자가 고정한 옛 검사기(`55a921b`·`9e16393`·`97f8ed9`)가 정책의 현재 값 하나만 읽으므로 아무도 보호하지 못했다. 새 버전을 추가 필드에 예고하고 현재 값은 채택 뒤 별도 PR(T-222)이 바꾸는 안으로 바꿨다. 세 검사기가 읽는 정책 키는 각 커밋의 소스에서 확인했다.
- 추가한 task: T-027(standards 반영), T-222(현재 값 전환), T-416(Map 정확 Node/npm 핀 결정, 소유자 답 대기), T-417(그 이관), T-424·T-474(pinvi·docker-manager 재vendor). T-219·T-220은 앱 의존(`status-label`, `next/link`, `sonner`) 기준으로 다시 나눴고 `ConfirmDialog`를 뺐다.
- 기존 ADR·standards와 어긋나는 판정을 계획 문서 §1.5 표에 모두 모았다(C12·C4·C13·C20·C1·C9·C2·C3·C5·C10·C15·C18·`validateForm`·UI 엔진 표기).
- 조사 중 확인한 weather 서버 쪽 `sanitizeLocalPath` 구현의 검증 차이는 kor-travel-weather #244(`8c3b4744`)로 맞췄다(배포는 weather 담당). T-465·T-434는 중복 제거만 남아 P2·P3으로 낮췄다.
- 검증: `tools/validate_plan.py` 상세 task 140·오류 0, `tools/validate_document_links.py` 오류 0, redaction·secret scan 0건, `git diff --check` 통과. 패키지 빌드·전체 unittest는 `NOT_RUN(문서 전용)`.

## 2026-11-17 — 공통화 재조사와 계획 초안(문서 전용)

- 대상과 기준: pinvi `b1605949`, kor-travel-map `f1788da9`, kor-travel-weather `e68f16a7`, kor-travel-transport `60095379`, kor-travel-docker-manager `31d56e4e`, common `97f8ed98`. 각 저장소를 새로 받아 읽기만 했다. 테스트·빌드·배포·운영 호스트 접근은 하지 않았다.
- 방법: 일곱 영역(백엔드 골격·횡단, 도메인 헬퍼, Dagster, 프론트 셸·UI, 프론트 지도·e2e·lint, Ops·CI)을 나눠 조사하고, 판정에 쓰는 인용을 같은 커밋에서 다시 읽었다(문서의 `✔`). 다시 읽은 표본에서 어긋난 인용은 없었다. 2026-11-17 재vendor PR의 시각·파일 수와 CI 결과는 `gh`로 조회했다.
- 결과: 후보 61건(지금 공유 8, 나중에 공유 24, 공유하지 않음 29)과 task 24개. 기존 계획과 어긋나는 판정(C1·C4 라우터·C5·C9·C10·C3을 공유하지 않음으로)은 제안으로만 적었고 반영은 T-022와 ADR 개정이 소유한다. 기존 ADR·task·코드·`versions.json`은 바꾸지 않았다.
- 검증: `tools/validate_plan.py` 상세 task 135·오류 0, `tools/validate_document_links.py` 오류 0, `git diff --check` 통과. 전체 unittest·패키지 빌드는 문서 전용 변경이라 실행하지 않았다(`NOT_RUN(문서 전용, 도구·패키지 미변경)`).
- 미확인: 계획 문서 §7. 특히 실행 확인이 없고, 고정 운영 이미지 안의 probe 동작과 공용 instance의 실제 렌더링은 보지 않았다.
- 남은 것: 독립 적대 리뷰 2건, finding 반영, PR. 다섯 저장소의 backlog 포인터는 각 저장소의 문서 전용 브랜치로 준비했다.

## 2026-11-17 — 후보12 산출물 동결(ui 0.2.1·tokens 0.1.2·toast 0.1.1·vworld web 1.0.4/rn 1.0.2)

- producer는 #57의 main merge `938d1db`다. 그 main push docs `packages` job artifact `common-release-packs-938d1db…`의 ui·tokens·toast pack을 그대로 원장에 옮겼다. PR head `53472b4`(같은 tree)의 artifact와 세 tgz의 SHA256이 같아 재현됐다.
- 세 pack의 내장 정책은 web 1.0.4·rn 1.0.2·ui 0.2.1·tokens 0.1.2·toast 0.1.1이고, ui의 tokens peer는 0.1.2다(풀어서 확인).
- vworld 3종은 maplibre-vworld-react main `79b70997` push Marker CI artifact의 pack이다. core 1.0.1은 기존 원장 bytes와 같다.
- toast 0.1.1 tgz를 `vendor/`에 추가했다(0.1.0은 역사 보존). smoke lock의 ui/tokens integrity를 동결 pack으로 맞췄다. 기존 소비자는 고정 SHA를 쓰므로 영향이 없다.

## 2026-11-17 — vworld-map-web 1.0.4·rn 1.0.2 정책과 ui 0.2.1·tokens 0.1.2·toast 0.1.1 후보

- Pinvi 운영 Firefox에서 바탕지도 타일이 0건이던 결함을 maplibre-vworld-react #33(web 1.0.4)이 고쳤다. rn은 web과 대조한 #34(1.0.2: fitBounds padding·마커 anchor·명시 mapStyle)로 고친다. 정책 정본 `versions.json`의 두 축과 생성물(frontend-dependencies.json·라이브러리 문서)을 갱신했다.
- ui·tokens·toast는 실행 코드·CSS 변경이 없다. 내장 정책 사본이 새 정본을 담도록 patch로 올렸다. 기존 소비자(Map 55a921b, Transport·Weather·Concierge·Geo·Manager 9e16393)는 고정 SHA의 정책·정본·checker를 읽으므로 이 변경의 영향이 없다. 새 ref를 채택할 때 vendored 3종과 vworld 산출물을 함께 갱신한다.
- 산출물 동결은 이 source의 main push에서 docs `packages` job이 남기는 `common-release-packs-<SHA>` artifact로 별도 PR에서 한다(이전 후보와 같은 2단계: source → 동결).

## 2026-11-13 — 선택형 차트·애니메이션 의존성 정본 보강

- Weather·Transport의 추가 기능에서 공통으로 소비하는 두 패키지의 중앙 관리 누락을 확인했다. 공식 npm registry/latest 조회일과 후보 버전은 버전 정본·외부 evidence에 결박하고, 중앙 생성 정책·필요 라이브러리 규약만 보강했다.
- 프로필 필수 목록·C11 vendor bytes·root lock·공개 컴포넌트/API/CSS는 그대로다. 소비자 변경은 각 저장소 PR에서 처리하며 이 Common 후보에 앱 코드를 포함하지 않는다.
- 로컬 정책 회귀194개와 생성 문서 계약6개, 실제 중앙 CLI의 선택형 경계8경우/16관찰을 확인했다. 기존 정책에서 허용하던 두 패키지의 이전 버전·lock drift·alias를 새 정책이 거부하고 미사용 web/mobile·정확 버전·무관 선택 의존성은 통과했다. fixture graph 대조이며 실제 소비자 설치·이미지 수용은 아니다.
- 문서·링크 오류0, plan·registry 자체 검사·diff 검사를 통과했다. 로컬 순수 정책/생성 검사의 Node는22.22.2였고 실제 정본22.23.1/npm12.0.1 검증은 정확 CI에서 별도 확인한다. 원2 독립 리뷰·정확 CI·소비자 전파는 미완이다. CI 순서 감사·이미지·운영 작업은 실행하지 않았다.

## 2026-11-13 — 설치 별칭과 실제 패키지 identity 연결

B-COMMON-RADIX-P2-01과 Aquinas A-P2-01의 actual tools alias 반례를 읽고 같은 정책/canonical CLI로 재현했다. 기존 resolveInstalled를 사용해 bare/scoped literal root의 요청 이름·npm 별칭 대상·workspace lock 실제 이름을 기존 검사에 연결한다. source overlay·native forbidden 외 registry 별칭의 exact selector/lock identity/version도 검사한다. managed vendor alias는 기존 전체 graph/SRI 검사를 유지해 common UI wrapper를 허용하며 무관한 alias 전체를 금지하지 않는다.

source2는 alias 경계19 PASS(이전15 FAIL/4 PASS), 별도 버전7 PASS(이전5 FAIL/2 PASS), 모든 literal forms를 합친 추가34 PASS·전체193 PASS다. 실제 Manager048의 전체 frontend source·manifest/lock·dep/dev file vendor/canonical을 복사한12회 대조에서 원 앱/common vendor alias/unrelated는0→0, Radix/scoped subpath는0→1이다. 1.8.0 drift의 metadata만 합성한 별도 대조도0→1이며 해당 버전 설치·runtime을 실행했다고 주장하지 않는다.

Node22.22.2/고정 TypeScript5.9.3을 재사용했고 새 dependency·C11 재pack·앱/Map 수정0이다. source1의 MDX 부재 Python400 실패와 이후 dependency-equipped bb CI400/skip3 성공은 별도 역사이며 source2 결과로 소급하지 않는다. 전체 Python/UI/build/Doctor·canonical runtime·새 CI는 여기서 재실행하지 않는다. 코드 실행 ref와 main 정책 데이터는 별개라 독립 원2 closure·parent의 최종 non-Map uses/common-ref 갱신·실제 중앙 CI가 여전히 필요하다.

추가 정상 constructor alias의 prototype 오인을 별도 RED로 확인해 정책 자체 키만 대조하도록 제한했다. 초기193 PASS 원문을 유지하며 최종 전체194 PASS/skip0·38.243초와 같은 최종 코드의 실제 Manager12회 대조를 별도로 고정한다.

## 2026-11-13 — 통합 Radix의 공통 UI 우회 검사

B-COMMON36-COVERAGE-01에 따라 실제 tools guard에서 정확 버전 radix-ui 직접 선언 및 UI 전이 설치를 통한 Dialog.Root import가 모두 exit0인 것을 재현했다. 동일 중앙 정책/canonical 입력에서 공통 wrapper와 native tokens는 전후 exit0이다. 기존 AST의 모듈 경로 조건에 radix-ui root와 slash 경계만 추가하고 UI/tokens 생성 checker source 사본을 맞췄다.

같은 테스트 bytes의25개는 이전18 FAIL/7 PASS에서25 PASS로 바뀌었고 전체 정책159 PASS다. 정적 import·재export·literal import/require·타입 참조 및 하위 경로, 인접 이름·주석·native/전이 구현 대조를 포함한다. Node22.22.2와 기존 TypeScript5.9.3을 readonly 참조했으며 canonical22.23.1 runtime·소비자 전체 빌드/브라우저·정확 CI는 이 결과로 주장하지 않는다. 수동 caller 추적을 사용했으며 Windows CodeGraph launcher는 이 작은 MJS 조건 영향 분석에 실행하지 않았다.

중앙 workflow는 inputs.common-ref로 받은 코드의 tools/check_frontend_dependencies.mjs를 실행하고 main의 정책 JSON만 별도로 읽는다. 따라서 live policy만 바꾸거나 C11 설치를 유지하는 것으로 이 수정이 전파되지는 않는다. 기존 C11 tgz·runtime·버전·lock·정책 JSON은 그대로이며, parent의 non-Map caller ref 갱신과 새 중앙 CI가 후속 gate다. 작성자는 독립 source 판정을 내리지 않고 동일 불변 후보를 원 B와 새 독립 reviewer에게 인계한다. 과거 원문과 phase1 기록은 삭제하지 않았다.

Python 전체400은 MDX 의존성이 없는 격리 환경에서38 FAIL/3 ERROR/1 SKIP으로 실패했다. 41개 실패/오류는 모두 MDX parser 실행 불가이며 원문을 보존한다. 전체 PASS로 표시하지 않고 의존성 준비 후 CI 재검증을 요구한다. 문서 링크852/3275·계획111·공백 검사는 통과했다.

## 2026-11-13 — 공식 shell token과 전체 RUN 제어 경계 후보5

8a2c의 점 캐시 조치는 유지하되 비점 캐시·node/echo의 npm data 오인과 전체 AND-list background 누락은 미해결임을 보존한다.
공식 shell-quote 1.12.0을 private 도구에 추가해 실행 파일 위치와 data를 구분하고, npm 구간 선택 전에 전체 RUN의 && 외 연산자를 거부한다.
호스트 환경·shell은 실행하지 않는다. 정적 script 본문·전체 Docker 동작은 보증하지 않으며 알려지지 않은 wrapper는 추론 승인하지 않는다.
동일 회귀는 기존 helper에서 81 PASS/9 FAIL을 보존하고 새 후보에서 90 PASS다. 공식 두 parser 외 lock 항목·공개 C11·소비자 graph는 불변이다.
정본 runtime·7개 소비자·원 두 reviewer·정확 CI의 후속 판정은 각각 별도로 정산한다. 원 source BLOCK과 녹색 CI를 섞지 않는다.

## 2026-11-13 — npm 캐시 경로와 Docker CLI 감지 구분

404a의 실제 소비자 정적 검사에서 .npm 캐시 디렉터리를 npm 명령으로 오인하여 Geo·Weather·Transport를 거부했다.
같은 소비자 입력 해시를 유지한 직접 재현과 77 PASS/4 FAIL을 보존하고, 경로의 점 접두사는 CLI 감지에서 제외한다.
실제 npm/npx의 exact pin·strict 검사와 절대 경로 CLI·wrapper·동적 명령의 기존 거부는 유지한다.
후속 회귀 81개와 7개 소비자 정적 검사는 통과했으며, 정본 Node/npm 실행과 독립 재검토·새 정확 CI는 각각 별도 증거로 정산한다.
원 404a의 CI 성공·SOURCE BLOCK 및 이전 c4cc/e1d0 반례·리뷰를 수정하지 않는다. 공개 C11·dependency graph·운영 변경은 없다.

## 2026-11-13 — 공식 INI·shell 경계·기본 registry 후보3

A2/B2의 INI 인용 key·section·전역 shadow, shell 단일 & 및 alias 기본 registry 반례를
기존 helper에서 62 PASS/11 FAIL로 보존했다. 수기 INI 해석은 제거하고 npm12가 사용하는
공식 ini의 root private 정확 dependency만 승인된 예외로 추가한다. canonical lock-only 생성과
공식 SRI를 대조하며 기존 lock 항목·public C11/소비자 graph는 보존한다. Node 내장 runner도
해당 설치 dependency가 필요하다. e1d0/62/CI·원 두 BLOCK을 유지하며 후보3의 실제 결과는
별도 receipt와 원 reviewer 재검토로 정산한다. build/repack/운영 변경은 하지 않는다.

## 2026-11-13 — 도구 guard 후보2·A의 네 P2 수정

c4cc와 원 CI47을 유지하고 같은 확정 공격7을 47 PASS/7 FAIL로 재현했다.
`.npmrc` 유효 force, strict 해제 옵션, 미지원 Docker heredoc/escape와 npm 재선택을
fail-closed로 보완한다. 무관한 peer/lifecycle 설정과 공개 C11·graph는 유지하며
후보2의 테스트/runtime·독립 재검토·새 CI는 c4cc 성공과 구분한다. 이후 부모가 전달한 B의 symlink entry false PASS도 원문을 보존하고, argv/module URL 양쪽 실제 경로 일치와 direct/alias/preserve-main 및 import 대조로 조치한다.

## 2026-11-13 — private Node/npm 선택·경로/runtime guard 후보

parent의 checker 초안을 보존하고 목록/경로/Node 이미지 검증과 Node 내장 음성 대조를 추가했다.
root toolchain metadata와 기존 CI step 내 명시 npm 선택/guard를 연결했다.
C11/public packages와 graph/SRI는 변경하지 않으며 runtime 실측·검증 결과는 별도 증거로 정산한다.
로컬 freeze commit은 독립 검토 입력이며 push·repack·운영 변경은 보류한다.

## 2026-11-12 — Transport Geo형 메뉴·지도 실제 수용 후 문서 마감 후보

Transport184의 PC 왼쪽256px 세로 메뉴·모바일 왼쪽296px 드로어, 185의 서버 frame·포커스 보존, 186의 잘린 사용자 로더 수정을 반영했다. 실제 mergef30의 정상 ARM image0ac을 SDK508로 관리자만 교체하고 첫 정상 세션9 PASS·PNG decode2+2·zoom7→8·9폭/11행·폰트·로그아웃 후 보호401을 확인했다. 부모가 동결63개와 실제 화면4개를 직접 확인했다. 184 운영 연락처 실패와185 최초 canvas5초 실패·진단 실패는 보존하며 새 피드백5초/전체 bootstrap60초 계약과 동등하다고 주장하지 않는다.

Common50에 기존 원 두 reviewer의 원문·CI·실제 merged ARM/SDK/정상 수용 정산을 byte 그대로 추가한다. 패키지·버전·CI·scanner 예외·동결 산출물은 변경하지 않는다. 문서 출판의 원2검토·정확 CI 후 Common50, 이어 Geo 단일 MD를 마감한다. Transport 남은 PR/빌드 체계와 전체 프로젝트 규칙 일관화는 그 이후, CI 순서 최적화는 가장 마지막이다. Map 추가 소스·빌드·이미지·배포는 제외하고 native 실기기/EAS/스토어는 NOT_RUN으로 유지한다. 현재 근거는 [최종 정산](reviews/adversarial/2026-11-12-consumer-sdk-final.md#최종-운영-수용-6개-정산)이다.

## 2026-11-12 — 문서 입력1 두 PASS·Geo 실제 수용 추가

1742c375의46개 문서/증거/attributes를 원 A/B가 독립 검토해 두 PASS·신규0을 확인했고, 정확3개 workflow와 docs6개 job 모두 성공했다. 원문·불변 입력을 byte 그대로 별도 receipt에 보존했다. 이후 Geo image82c7/common263의 공식4단계 exit0과 실제 표37행·지오코딩 후보1·타일9응답200·정상 로그아웃/보호401까지 확인하여 실제 완료5개다. 새 공개 JSON에는 별도 과거 공유PG 설정1차이 미확정과 Geo 검증기 실패/재시도를 보존한다. Transport/Map/native 한계를 완료로 바꾸지 않는다. source 정책·패키지·버전·vendor·workflow 변경0이며 이 사실 delta의 원 두 검토와 정확 CI는 후속이다.

## 2026-11-12 — 소비자 7개 머지와 독립 source 증거 출판

공통·fork 5개와 소비자 주 이관 PR 7개의 정확 CI·두 독립 리뷰·fetched main tree를 확인했다. 소비자와 Manager candidate SDK의 원 A/B 보고서18개 및 불변 입력8개를 원문 bytes 그대로 보존하고 SHA256 원장으로 연결했다. SDK 입력2의 raw 달러 BLOCK은 입력3의 자기 지적 FIXED와 별개로 유지한다. Mounts 최상위 순서만 정규화한590도 원 두 SOURCE PASS·backend3931 PASS/40 SKIP·frontend54/browser2·정책 CI 성공 후 ca1d32b로 머지했고 전체 tree가 같다.

실제 완료 수용은 Manager·Concierge·Pinvi·Weather 4개이며 나머지 앱은 배포·수용 진행 중이다. Geo ARM64 빌드 exit0 후 Weather 우선 배포와 실제 수용을 마쳤다. 이후 사용자 지시로 Map 추가 빌드·배포는 Claude에 맡기고 Map 소스·이미지·current·pin의 추가 변경을 중단한다. Pinvi 모바일의 Expo 네 patch와 필수 Doctor를 문서에 정리했다. UI0.2.0/tokens0.1.1 및 7종 동결 산출물·버전 정책 코드·lock·vendor bytes는 변경하지 않았다. 이 문서 후속 PR의 독립 출판/규약 검토·CI와 전체 배포 완료는 별도다. 실패·SKIP·native 실기기 NOT_RUN을 성공에 합산하지 않는다.

## 2026-11-12 — Common49와 FocusScope2 원본 머지·최종 독립 증거

- Common exact2d4579b의 원 A/B COMMON7은 모두 PASS·신규0이며 Doctor finding은 각 원 리뷰어가 FIXED를 확인했다. 정확 frontend/docs/packages/selftest/Python workflow가 모두 성공했다. 실제 C11 packed browser65·두 builder 및 UI/tokens 전체 SRI 일치를 확인했다.
- Common PR49 mergee8ed3ae, Scope PR1 merge408bb40을 fetch해 reviewed source/delivery와 각각 전체 tree 동일을 검증했다. UI0.2.0/tokens0.1.1은 이제 출시 산출물이므로 같은 버전의 다른 bytes 재발행을 금지한다.
- Scope source1752/delivery01e의 원 A/B input2도 모두 PASS·신규0이다. source38·Storybook17, actual packed17, 원 A actual browser20 및 원 B CJS/ESM38 각각의 범위를 구분한다. Build·집중 regression·SSR·Chromatic 모두 SUCCESS다.
- 원문·불변 입력을 byte 동일하게 보존하고 각각 SHA256 receipt를 추가했다. 이전 Common6 Doctor BLOCK/CONDITIONAL·Scope1 fieldset CONDITIONAL은 역사 그대로 유지한다. Geo43/Concierge50/Mapf55의 원 A source finding도 후속 직접 검증으로 FIXED다.
- 앱별 C11 최종 브라우저·CI·새 Manager 공식 candidate SDK 원 A/B 검토·각 앱 PR 머지·merged SHA 이미지와 실제 화면 수용은 계속 진행 중이다. 운영 신규 배포는 아직0건이다.

## 2026-11-12 — Scope2 최종 후보11 동결

- preferred source1752a53·고유1.3.1+kortravel.fix.2·고정1ca0487을 common exact 축과 세 설치 경로에 연결했다. 원본38·NPM/ESM/CJS, 공통 actual engine2에서 정책175·UI101·tokens9·빌드·Doctor80파일0·도구400(399 PASS/1 SKIP)을 확인했다.
- producera354813에서 UI0.2.0/tokens0.1.1을 한 번 pack했다. C10 대비 정책 JSON 두 파일만 달라 나머지117개 파일이 동일하다. 외부 Scope는 실제 변경이므로 새 packed/browser·소비자 검증을 요구한다.
- 원 A/B의 C10 Doctor 차단과 Scope1 fieldset 잔여를 당시 판정으로 보존했다. helper5715e94에서 Set/Map으로3경고→0을 확인했고 최종 C11/fix2 입력으로 같은 원 리뷰어 재확인·정확 CI를 수행한다. 기존 지적을 문서만으로 자동 닫지 않는다.
- scanner1380파일 발견0·정확 예외32/4, 문서831/링크3152오류0이다. 앱·fork/common PR merge와 새 운영 배포는 후속 gate다.

## 2026-11-12 — 후보10 단일 산출물과 원본 FocusScope 연결

- 원본 수정 Scope1.3.1+kortravel.fix.1의 고정31,214bytes·f97c1dd를 exact axis/직접 vendor/root override로 연결했다. 앱의 개별 Radix source import 금지는 유지한다.
- 모든 도달 artifact 복사본을 검사하는 정책175, 스키마·생성기 full tools400(399 PASS/1 SKIP), 실제 세 설치 경로의 고정 engine·lock snapshot을 통과했다. 공통 root의 패치 엔진 설치 후 UI101/tokens9·빌드/타입도 통과했다.
- producer55a921b에서 UI/tokens를 한 번 pack했다. 후보9 대비 checker·정책4파일만 달라115파일 byte 동일, Scope는 실제 runtime 변경이므로 새 packed browser/앱 수용을 요구한다. 기존 지도3/CSSfix.4 bytes는 같다.
- exact447 전체CI 및 gzip 원 A/B closure를 보존했다. 최종C10 원장·새 두 리뷰·CI·소비자·PR머지·새 배포는 후속 gate다. 상세 계보는 [필수 라이브러리](standards/frontend-libraries.md)와 [vendor 출처](../vendor/README.md)를 따른다.

# 2026-11-12 — 후보9 검사기·archive 감사 통합

2c1182e의 모듈 구문/linked workspace 회귀68개와97ccc97의 도구379실행(378 PASS/1 SKIP)·두 정보 유출 검사 발견0을 확인했다. 후보9는 UI/tokens checker만 바꾸고 실행 코드·CSS·metadata117개의 원문을 유지한다. 중앙 단일 원장과 원 리뷰3차 BLOCK/후속 수정 원문을 보존하며 source4 검토·정확 CI·소비자·운영 gate는 남아 있다.

# 2026-11-12 — 최종 공통 후보8 통합

Dialogd29869a와 CSS 정책256d263/47cca0a/633b4b8/00f0aae를 통합 source670a753으로 고정했다. UI101·정책41·tokens9·타입·빌드·lint·예시·Doctor0·정책 생성 검사를 통과했다. 단일 pack6개의 버전·SHA512·대응 source는 frontend-artifacts.json을 따른다. 소비자 재설치와 최종 독립 리뷰·CI·머지·배포 gate는 남아 있다. 앞선 실패와 불변 후보6/7 evidence는 보존했다.

# 2026-11-11 Radix 공통 라이브러리 구현 후보

[T-218](tasks/T-218-radix-library-unification.md)에 따라 UI0.2.0·tokens0.1.1 후보를 구성하고 공유 정책·lock/bytes·소스 재도입 검사를 추가했다. common lint/type/build/UI99/정책21/Doctor0을 확인했으며 소비자·리뷰·배포 gate는 진행 중이다.

중앙 reusable CI는 실행 코드를 정확 커밋에 고정하고 최신 main의 정책 데이터와 단일 산출물 원장을 별도로 읽어 비교한다. --policy/--canonical 외부 정본 누락, 오래된 내장 정책, 개별 Radix 선언/import를 거부하는 회귀를 포함해 정책21개가 통과했다. 독립 재리뷰와 소비자 최종 산출물 갱신은 아직 남아 있다.

## 2026-10-27 — T-217 병합과 실제 소비자 후보 정산

Common47의 main aa232ad/최종44d7 전체 tree 동일, CI8 SUCCESS 및 J/W 제품·최종 delta PASS를 저장 원장과 Git/GitHub로 대조했다. Transport6913의 실제 UI32 PASS26.014초·SSR script 보류8·인증 cookie·tile40/API10·도메인 쓰기0·정리를 [정산 보고서](reports/2026-10-27-common47-consumer-ui-closure.md)에 기록했다.
최종 r12는 성공 빌드6e의 원 두 receipt·소스·산출물 검산 후 새 UUID45로 복제한 runtime 재실행이며 새 빌드로 집계하지 않는다. 원 CI4실패·cookie FAIL·stale wrapper FAIL을 보존하고 공개 TLS/운영 배포·CPU/RSS는 미완으로 분리했다. 별도 clean Linux 문서 worktree만 사용하며 원본 checkout과 제품·tgz·패키지 변경, 운영 query는 없다.
문서 검증은 링크·plan·diff 검사와 도구336 PASS/기존1 SKIP(81.741초)다. 새 worktree의 MDX 의존성 부재로 첫 도구 실행은 실패했으며 원로그를 보존했다. 같은 lock의 기존 로컬 의존성을 임시 연결해 재검증하고 연결을 제거했으며 설치·다운로드는 하지 않았다.

## 2026-10-26 — T-217 원 CI 4실패와 최소 정렬

후보 f0b60bb의 tools 양 OS·secret-scan은 새 시험의 DOM 식별자/고정 예시가 비밀 할당 패턴에 걸려 실패했다. 검사기·예외를 바꾸지 않고 DOM변수와 예시 상수만 기존 시험 표기처럼 정리했다. packages는 smoke의 옛 dev.8 파일명을 찾아 실패했으므로 기존 manifest/lock/helper의 후보 참조만 dev.9로 정렬했다.
원 4job 로그는 보존한다. prod-redaction0은 secret-scan0과 다른 검사였으며 이 범위를 정정한다. 새 secret/prod 전체0·관련13PASS와 정상 prepare-lock을 확인했고 제품/login 산출물 b738은 그대로다. 새 CI·두 delta리뷰·소비자 공개 UI는 미완이다.

## 2026-10-26 — T-217 제품·경계 검증

SSR/최초 client HTML의 입력 두 개와 submit을 닫고 effect 후 활성화했다.
pending 자체의 포커스/aria 계약은 바꾸지 않았다. 새 SSR 지연 click/Enter·layout-before-effect·hydrated callback 회귀와 기존 전체 UI79/tokens7·빌드/타입이 통과했다.
정규 dev.9 pack을 tokens와 함께 실제 offline 설치하고 ESM/SSR을 확인했다. pack stdout JSON 파싱과 CJS resolver를 쓴 설치 probe의 최초 실패는 보존했으며 제품 수정 없이 검사만 정정했다.
개발환경 Node22.22.2는 선언된 floor를 만족하며 recommended/CI 고정22.23.1과 구분한다. 독립 두 리뷰·정확 CI·소비자 UI/배포는 미완이다.

## 2026-10-26 — T-217 초기 설계

최신 main의 공통 LoginForm과 Transport에 고정된 기존 배포 tarball을 대조했다.
SSR 활성 폼이 client handler 준비 전 기본 제출될 수 있는 경계를 native disabled로 닫는 최소 계약을 [T-217](tasks/T-217-login-hydration-readiness.md)에 적었다.
원본 dirty checkout은 보존하고 별도 worktree를 사용한다. 제품·운영 변경과 검증 완료 주장은 없다.

## 2026-10-25 — C-MAP-01 공통 작업면

Map/Transport/Weather의 중복 고정 지도 높이를 opt-in flex 계약으로 대체할 공용 UI를 추가했다. 기존 Map의 공개 dev.7 계약은 유지한다. 엔진·조회·선택·소비자 코드는 변경하지 않았다. 검증 범위와 한계는 [검증 기록](reports/2026-10-25-map-workspace.md)을 따른다.

CI를 통과한 후보 `80b97f2c1e36e646fc0c6d03e0d9e4ccee75ae58`를 James/Popper가 독립 검토했다.
James는 레이어·양방향 초점 보강 뒤 잔여 지적 없이 통과했고, Popper는 `false` 상세도 빈 공간58px를
예약하는 P2를 WSL Chromium/Firefox로 재현했다. boolean 슬롯을 없는 슬롯처럼 취급하도록 수정했다.
WSL 회귀는 수정 전 boolean2개 실패·null/undefined/숫자0 통과, 제품 `a74ac808752fd6d6062e529909fd0dd656724f08`에서
UI76개·타입 통과다. 같은 제품의 fresh archive/Docker도 UI76·tokens7·타입/빌드 통과이며
정규 pack SHA256은 `71d9f6ce8c178e3c66a47593a70a7fd9274938587ef9d96c1c7023673370059f`다.
최종 CI·독립 재리뷰와 소비자 pack 고정 결과는 PR46에서 별도 정산한다.

실제 소비자에서 요약35%가 가격을 가리는 후속을 재현해 자연 높이와 상세 동작 최소공간으로
배분하도록 수정했다. 짧은 높이의 필터 접힘·긴 label 접근도 보강했다. 가로/200%의 물리적
내용 부족은 통과로 세지 않으며 [검증 기록](reports/2026-10-25-map-workspace.md)의 v2 절에 남겼다.


## 2026-10-24 — 공통 지도 UI 후보

사용자 요청에 따라 Map의 Feature 필터·탭·상세 작업면을 공용 API로 추출했다. UI54와 Weather375/1440px 소비2 검증 PASS. [계약](standards/map-controls.md)을 추가했고 배포는 수행하지 않는다.

CI의 설치 산출물 검사가 이전dev.6 파일명을 요구해 실패했다. smoke manifest·lock·무결성 준비 스크립트를
dev.7로 맞추고 새 peer/dependency를 lock에 반영했다. WSL에서 tarball 설치와 Next webpack/Turbopack
두 빌드를 통과했다. 소비자 고정 UI tarball의 내용은 변경하지 않았다.
설치 smoke 화면이 실제 지도 export도 import·렌더하도록 보강했고, 로컬 tarball의 옛 lock 메타데이터를
다시 읽혀 Base UI peer와 lucide 런타임 의존성을 포함했다. 두 bundler의 최종 빌드도 통과했다.
James의 검증 P2 두 건을 반영해 지도 CSS export도 실제 import하고 저장소 밖의 독립 디렉터리에서
tarball을 설치·빌드한다. 부모 node_modules가 의존성을 대신 제공할 수 없는 WSL 격리 검사에서
webpack/Turbopack 두 빌드 PASS다. 공통 UI 산출물의 해시는 계속 동일하다.

## 2026-10-23 — daemon workspace 갱신 비용 분리

공유 plane의 동시30초 차분에서 host97.47%, daemon70.27%/1core를 관찰했다.
별도 GIL 표본은86개 중44개가 workspace refresh JSON/serdes 경로였으며 CPU 기여율로
해석하지 않는다. 기본60초 갱신을 명시opt-in180초로 늦추는 후보를 작성했다.
원SDK failure grace240초·controller 함수·원CLI/pool/신호를 보존한다.
집중49 PASS(3.62초)와Ruff PASS, 전체·wheel·두 독립 리뷰/CI는 후속이다.
프로파일러 파일은 배포 저장소 밖이며 운영 instance/sensor 상태 변경은 없었다.
소비자 실제 설치·운영 CPU 개선은 NOT_RUN이다.

## 2026-10-21 — 정체 시계의 wall clock 역행 보정

PR #42(6c275a0) 후속. wall clock이 뒤로 가면 `first_failed_at > now`(또는 `alerted_at > now`)가
역행 폭만큼 경보를 억제했다. `observe_failure`는 미래 시작 시각을 손상·역행으로 보고 같은 key로
`now`에서 다시 시작하며, `due_alert`는 미래 경보 시각을 경보하지 않은 것으로 본다. 리뷰 P3-2(오래
멈췄던 sensor의 cursor에 남은 옛 시계가 재기동 뒤 첫 일시 실패에 바로 경보)는 고정 4필드에 마지막
관측 시각이 없어 코드로 구분할 수 없으므로 모듈 docstring과 가이드 §19에 문서화만 했다(재기동 전
cursor 삭제). 검증: 새 단위 테스트, 수정 되돌림·경계(`>`→`>=`) 변이 4건 모두 RED.

## 2026-10-21 — 회수 sensor tick 예산·정체 경보와 PG 오류 분류

kor-travel-map ADR-112 조사에서 weather·transport 회수 sensor가 tick 예산·cursor·정체 경보 없이
각각 18시간·8시간 수집 정체를 놓친 사실을 근거로, `reconciliation_sensor`에 opt-in
`budget_seconds`·`on_stall`을 더하고 core-only `stall`·`pg_errors`와 `call_with_deadline(slots=)`를
추가했다. 기존 호출 경로는 바꾸지 않았다. 검증: n150 throwaway python:3.11 컨테이너에서 locked
전체 pytest·Ruff·wheel core-only import, 핵심 단언 변이 14건 모두 RED. 독립 리뷰는 사용자 지시에
따라 1인으로 수행했다. 소비자 채택·운영 경보 도달은 NOT_RUN(소비자 PR 몫)이다.

## 2026-10-18 — Common38과 native webserver 통합 후보

소유 clean WT 061008f에 최신 main f914873을 일반 merge했다. 충돌5파일은
Python workflow extras 합집합, pyproject의 두 CLI/두 extra, lock 및 journal/resume다.
기존92d의 daemonpool/CLI/plugin과 main의 webserver/주소 제품·회귀를 바꾸지 않았다.
offline lock은 기존 외부64 package entry의 version/source/artifact를 모두 보존하고
Common41 webserver 의존18개만 추가했다. Dagster/GraphQL/Webserver1.13.24,
PG0.29.24와 SQLAlchemy2.0.54는 기존 daemon profile 의도대로 고정한다.
CHANGELOG에 daemon-pool extra·정식 CLI·plugin 누락을 정산했다.
최종 검증 수치는 다음 기록에서 정확 HEAD·산출물로 정산하며 운영은 실행하지 않았다.
기존 미완료 운영 gate·독립 리뷰·CI는 소스 merge 정합과 별도다.
검증: Python3.12.13 locked 전체599 PASS(156.00초), compile·Ruff PASS,
문서777개/2991targets·plan109 오류0. wholewheel63,151B/SHA1abf0547…,
Python16개/RECORD23행/두 CLI·plugin 등록과 core lazy import를 별도 설치에서 확인했다.
작성자는 독립 리뷰어가 아니며 최종2리뷰·CI·소비자/운영 수용은 별도다.

## 2026-10-18 — native timeout 정책을 제출 연결에 계승

독립 P2(a68의 별도 engine에서 native statement_timeout80ms→0)를 실제 운영 조합
.24/.29.24/SQLAlchemy2.0.54에서 작성자도1FAIL로 확인했다. 제품89291f3은 공식
Pool.recreate로 원 creator/options/connect listener를 계승하고 요청끝dispose한다.
native NullPool/QueuePool만 지원하며 custom pool은 명시 거절한다. 새 SQL/SET나
SDK 본문 복사는 없다. 원 pool 전량 대여 중 동작과 같은 물리 연결 fencing을 확인했다.

두 SDK SQLite51/실제 전용PG58 및 locked전체565 PASS(140.23초), Ruff PASS, wheel58,563B/SHA14dd0d99…의14Git/21RECORD,
두 설치/schema42/console--help를 확인했다. 최초 custom pool 시험 cleanup1FAIL과
pip 부재 준비 실패는 보존·정정했다. [가이드](runbooks/dagster-idempotent-launch.md)의
최신 절이 과거 NullPool/connect_timeout5 설명을 대체한다. Common38 통합 wheel과
daemon CLI 보존·독립2리뷰/최종CI/소비자·운영 수용은 root 소유 후속이며 운영/daemon은 NOT_RUN이다.

## 2026-10-18 — native run 쓰기를 잠금 session과 결합

270의 별도PG sessionlock이 끊긴 후 stale 제출이 다른 run 상태를 덮는 두 번째 독립 P1을
작성자도 실제 owned PG 원270에서1FAIL로 확인했다. a68d049는 ContextVar adapter로
현재 native run-store 호출만 advisory 소유 connection에 결합하고 invalidated/closed의
재연결을 거절한다. 다른 thread/기존 mutation은 원 factory다. native SQL/body복사는 없다.

두SDK SQLite48 PASS와 ownedPG53 PASS(잠금 backend 한 개 종료→STARTED유지/행1/실패요청
성공반환0/actor재연결0/sameIDreplay 포함), locked562 PASS131.43초와 Ruff PASS를 확인했다.
eventlog에 먼저 남은 실패 시도는 권위 run상태/수집성공과 구분한다. 정식 console alias와
python-m은 같은 native main을 쓰며 새 wheel58,401B/SHA81888c56…의 Python14/RECORD21,
두SDK 설치/schema42/실제console--help도 확인했다. P1 원문·초기실패는 그대로 보존했다.
post-fix 두 독립 리뷰/CI·소비자·운영 수용은 root 후속이며 작성자 검증으로 대체하지 않는다.

## 2026-10-18 — native 제출 stale context P1 보강

제품23e의 독립 반례를 작성자도1FAIL로 확인했다. NOT_STARTED인 제출 context가 지연되는 동안
다른 제출이 STARTED까지 진행하면 늦은 native enqueue가 상태를 QUEUED로 되돌렸다.
제품2704830은 run별 SQLite flock/PG session advisory try-lock 안의 fresh read→submit으로
이를 직렬화한다. 기존 native pool은 사용하지 않고 별도 NullPool session을 닫는다.
busy는 명시 오류이며 원 요청UUID를 보존한다. 원문과 첫 후보를 성공 이력으로 덮지 않는다. 새 wheel57,664B/SHA ec557447…의 Python14개 Git exact·RECORD20행과 두SDK 설치/schema42도 확인했다.

SQLite 두SDK 각44 PASS, root가 승인한 신규 전용 PostgreSQL DB 두SDK 각45+추가3 PASS,
locked 전체558 PASS(130.17초)·Ruff PASS다. 기존 애플리케이션 DB·provider·Daemon은 실행하지 않았다.
tools는 Node MDX 의존성 부재38FAIL/3ERROR를 보존하고 owned npm ci 뒤336PASS/1SKIP로 정산했다.
두 post-fix 독립 리뷰·CI·소비자 실제 연결은 root 후속이며 작성자 검증과 별도로 집계한다.

## 2026-10-18 — native GraphQL 영속 요청 식별자 후보

응답이 유실된 native launch를 같은 UUID로 재시도해도 서로 다른 run을 만들던
Transport/Weather 소비자 문제를 Common opt-in adapter로 다룬다. 최신 main27cd146의 별도
Linux WT/feature에서 [가이드](runbooks/dagster-idempotent-launch.md)와 Draft PR41을 먼저 만들었다.
native schema subclass+app 클래스 binding 뒤 기존 CLI main 호출 최소 실험이 통과했다.
SDK 본문/vendor 수정·새 서버·DB/schema는 없다.

동일 selector/UUID의 UUIDv5 native run ID와 config/tag digest를 사용하고 기존 권한·config/
create_valid_pipeline_run을 호출한다. native unique 충돌만 재조회하며 NOT_STARTED만 재개,
기존 queued/실행/종료 상태는 replay한다. QueuedRunCoordinator만 지원하며 소비자의
dagster/code_location은 selector exactmatch일 때 허용한다. 기존 lock version/source 변경0,
선택 webstack18개 추가·CI sync extra1개를 보강했다.

소유 .24/.25 각각41 PASS와 locked553 PASS(130.22초, 마지막2회귀 전 collection), wheel
설치/42field 일치를 확인했다. 초기 fixture accessor 2FAIL/4PASS와 공유 .24 pytest 부재는
준비 실패이며 수정 뒤 재실행했다. 독립 리뷰·최종 CI·소비자 실제 연결은 아직 후속이다.
원 r3 REQUEST/CONDITIONAL 보고서는 변경하지 않았다. 외부 DB/provider/운영/daemon은 NOT_RUN.

## 2026-10-18 — Common38/main 충돌 정합

별도 agent/codex-pool-reconcile-20261018에서 PR38 92d5cf1과 main27cd146을
일반 merge했다. 충돌 두 파일은 Python workflow의 extra 합집합과 uv.lock의
SQLAlchemy extra metadata를 보존하도록 정산했다. pyproject 자동 병합의
daemon-pool exact profile과 reverse-address 의존을 함께 유지하고 uv lock --offline으로
재생성했다. 기존92d의 모든 외부 package version/artifact는 같고 main의 고정 VWorld
package만 추가했다. daemon pool/CLI와 main 주소 제품·회귀 파일은 변경하지 않았다.
새 소유 venv의 uv sync --offline --locked --all-extras, 관련72 PASS, Ruff,
문서766개/2969targets 오류0, plan109 오류0을 확인했다.
원격 push/PR38 metadata/병합·소비자 배포·provider·DB·daemon/worker 실행은 하지 않았다.
독립 리뷰/정확 통합 HEAD CI와 기존 운영 수용 미완료는 이 소스 정합과 별도다.

## 2026-10-18 — 주소 집계 후속 리뷰 종결

제품522525a에 대해 A/B가 같은 immutable manifest로 독립 FULL 검토 후 PASS·OPEN0를 확정했다.
[원문·통합 정산](reviews/adversarial/2026-10-18-address-summary-closure.md)에 byte·SHA256과
독립 검사·작성자 검증·미실행 한계를 보존했다. 제품CI8 SUCCESS를 직접 확인했다.
closure는 source/test/lock/규범을 바꾸지 않으며 사용자 문서 CI 생략 지시에 따라 기록한다.
소비자 pin/CI/UI·운영·수집기 CPU/RSS는 이번 source 종결과 별도다.

## 2026-10-18 — 주소 갱신의 현재 원천 집계 보정

Transport86 r2 독립 리뷰의 T86-B-P2-02를 재현했다. provider 전체의 resolved_at MAX 때문에
원천에서 제외한 항만의 시각이 빈 현재 목록에도 남았다. 공통 summary 집계에 현재 source
join과 경도·위도 일치를 적용한다. 과거 행은 수정·삭제하지 않고 같은 좌표의 재실패가
보존한 마지막 정상 시각은 유지한다. 삭제·SELECT 제외·경도 이동·위도 이동·더 최근 orphan과
현재 좌표의 실패 5개 반례를 기존 코드에서 5 FAIL로 확인한 뒤 주소 엔진 28 PASS를 확인했다.
전체 패키지·도구·CI·두 독립 재검토와 소비자 pin 갱신은 별도로 기록한다.
운영 DB·provider·배포·Daemon 기동과 수집기 최적화는 실행하지 않았다.

## 2026-10-16 — Common35 최종 Common34 기준선 충돌 정산

원58d2426을 로컬 보존 ref에 유지한 채 Common34 최종4ad615e 위로 feature commit4개를
rebase했다. 충돌 task/journal/resume/review index는 양쪽의 독립 절·원문 링크를 모두
보존했다. 기존 product03396709의 packages tree와 A/D 원문·기존 closure는 byte exact다.
Common34 원문6개·가이드 singleton/serial 전제도 그대로다. 새 제품 변경·운영·병합0이다.
문서 links726개/2884targets 오류0·plan109 오류0·도구337실행(336PASS/1SKIP,63.710초)·diff0·secret1129파일 발견0을 확인했다. 새 HEAD CI는 이전8SUCCESS를 전용하지 않는다.

## 2026-10-16 — Common35 두 독립 소스 리뷰 원문 보존

고정03396709에서 A와 팀 D의 독립 FULL9 PASS/OPEN0를 확인한 뒤 root가 두 원문을
FULL 읽고 docs closure를 맡겼다. 원본 SHA를 확인하여 evidence reviewer-a/b로 bytes
그대로 복사하고 [통합 판정](reviews/adversarial/2026-10-16-multi-job-retry-closure.md)·
색인·manifest 종결 절·현재 상태/task를 갱신했다. archive B는 팀 D이며 Common34
작성분을 새로운 독립 리뷰로 세지 않는다. source/test/lock 바이트는03396709와 같다.
문서 종결 전 candidate CI8SUCCESS를 실제 GH로 확인했지만 새 HEAD의 CI는 별도다.
종결본 문서 links718개/2867targets 오류0·plan109 오류0·도구337개 실행(336PASS/1SKIP,64.248초)·diff check0을 확인했다. 소비자 운영·merge는 수행하지 않았다.

## 2026-10-16 — Common34 리뷰 closure

A/C 두 독립 제품·문서 최종 판정과 초기 차단/정정/수정 이력을
[통합 보고서](reviews/adversarial/2026-10-16-native-incarnation-closure.md)에 보존했다.
원문6개 SHA/bytes exact, 제품·가이드 §15 불변이다. C의 최초 PASS 초안은 철회 이력으로만
보관하고 정정 BLOCK→C-P2-01 FIXED를 최종 판정으로 기록한다. 운영 변경0·병합0이다.

문서 links721개/2866targets 오류0·plan109 오류0·도구337실행(336PASS/1SKIP,62.912초)·diff0을 확인했다. 원문 SHA/bytes와 제품/§15 불변·staged 보안 감사를 확인하고 feature branch에 push한다. 새 closure SHA CI와 소비자 활성화는 별도다.

## 2026-10-16 — Common34 singleton 활성화 전제 보완 후보

제품 d1aa를 그대로 두고 C의 정정 C-P2-01을 수용했다. private PID namespace/exact
origin만으로 살아 있는 구 worker를 구분할 수 없으므로 단일 endpoint 독점·rolling/
blue-green overlap 미지원과 기존 serial 교체의 구 init/PID ticks·worker/cgroup 소멸
증거를 가이드에 명시했다. UNKNOWN이면 STOPPED를 유지한다. 새 runtime guard나
핀/이미지 변경은 없으며 초기 PASS 초안·정정 BLOCK 원문을 덮지 않았다.
문서 links714개/2851targets 오류0·plan109 오류0·도구337실행(336PASS/1SKIP,63.227초)·diff0을 확인했다. 새 문서 HEAD의 C/A 재검토·최종 CI·소비자 활성화는 후속이다.

## 2026-10-16 — 단일 다중-job 인프라 재시도 factory 후보

Common34 d1aa4bb에서 별도 격리 feature worktree로 시작하고 원본 dirty/작업자를
보존했다. Linux CodeGraph init/status/context로 공개 factory·caller 영향을 확인했다.
정본 로컬 git identity는 값 출력 없이 해당 WT-local에만 적용했다. 설계 먼저 commit하고
Draft PR35를 만든 뒤 새17-job scan 회귀1FAIL을 보존했다.

추가 API는 명시 job/policy mapping을 고정하고 기존 단일 API와 동일 private 판정으로
위임한다. 원 provider 실패 이력·부분 선택·origin/project/job·멱등/예산·child 중복·
active/pending 인계 계약을 유지했다. 다중 factory만 project FAILURE page를 공유하고
RunRequest.job_name을 명시한다. source diff는 기존 재시도 판정 body를 공유하며
Common34 dagster_recovery.py·다른 runtime/의존성은 바꾸지 않았다.

신규22·기존56 관련78PASS, 잠긴1.13.25 전체443PASS/110.31초와 별도1.13.24의
관련161PASS/14.86초를 확인했다. 기존 도구337개 중336PASS/1SKIP, links/plan/ruff를
확인했고 wheel/core-only Python3.11.15·설치 module bytes·새 API import를 검증했다.
이 결과는 운영 실패 재현·소비자 채택·CPU/RSS 절감 실측이 아니다. 두 독립 리뷰와 CI,
Weather 별도 pin/등록·pending 전이와 실제 복구/live가 다음 gate다.

## 2026-10-16 — gRPC proxy 환경 우회 P2 수정 후보

독립 리뷰 A가 source3ed16d1에서 grpc_proxy CONNECT 때문에 정상 loopback 생존을
실패로 판정하고 native stderr를 출력하는 반례를 재현했다. 별도 터널 모형은 닫힌 target을
다른 합성 건강 서버로 연결해 정상 오인할 수 있음도 보였다. 이 두 원문·SHA를 root가
보존하며 작성자는 제공된 재현 모형만 읽고 상대 리뷰 원문은 읽지 않았다.

새 실제 회귀를 기존 source에서 먼저 실행해1FAIL RED를 보존했다.
제품 변경은 grpc.enable_http_proxy=0 한 옵션이며 retry0·deadline·parser·legacy
동작은 유지한다. 신규12조건과 기존48을 합한60PASS, 전체338PASS/104.81초,
별도 Dagster1.13.24 신규60PASS·ruff·새 wheel/core-only/grpc-only 설치/pipcheck/
설치source 동일·proxy 환경 실제CLI6건을 확인했다. proxy fixture는 종료 뒤 accept
backlog와 handler까지 닫아 늦은 연결을 놓치지 않고, 닫힌 target 포트를 바인드한
socket을 유지해 재할당 race를 막는다. 이 과정은 외부/운영 호출0이다.

이전 cold CPU/RSS 측정은6ffc 제품의 원문으로 보존하며 이 옵션 수정의 재측정으로
표시하지 않는다. 초기 manifest/리뷰·실패는 그대로이고 새 post-fix manifest로 두
독립 reviewer의 재검토·CI를 진행한다. 소비자/운영 적용은 NOT_RUN이다.

## 2026-10-16 — 조회 전용 gRPC health 후보

Common32(2587915)와 Common31(1bb5f6e)을 새 feature branch에서만 통합했다.
양쪽 원 PR의 main merge나 기존 작업 checkout 변경은 하지 않았다. git local identity가
비어 있어 정본 HEAD의 공개 committer metadata를 값 출력 없이 WT-local에 적용했다.
CHANGELOG/journal/resume의 독립 절을 모두 보존했고 두 Python 모듈 바이트를 대조했다.

T-319의 health/복구 격리 설계에 따라 새 live/ready API·quiet CLI·선택 extra를 구현했다.
기존 RPC별4초 API는 유지하고 parser 결과만 재사용하여 JSON 재해석을 피한다.
새 채널에는 자동 retry 비활성 옵션을 명시했다. unknown profile과 expected repository
불일치는 실패로 판정한다. Dagster1.13.24/1.13.25의 설치 generated wire SHA가 동일했다.

신규 모듈 부재 회귀 RED 후 관련112PASS, 큰 정수 예산 거절 추가 후 신규48PASS를 확인했다.
기존 함수를 호출하는 mock에 새 retry 옵션을 요구해 첫 수정 시험1FAIL이 있었고,
legacy와 새 계약의 옵션 검증을 분리해 고쳤다. 제품 legacy API 변경이 원인은 아니다.
최종 Python3.11/Dagster1.13.25 전체326PASS/102.90초, Dagster1.13.24 신규48PASS,
ruff·wheel/설치·문서 link707/2838targets·plan109·도구337(336PASS/1SKIP)을 확인했다.
첫 문서 unittest는 tools/tests 잘못된 경로로 실패했고, 별도 venv에서는 jsonschema
미설치로337중3SKIP였다. 정본 tests 경로/system Python에서336PASS/1플랫폼SKIP를
다시 확인했다. 이전 실패·수치 원문은 보존하며 CI는 후속이다.

로컬 cold CLI 측정 wrapper의 argv0 누락으로 최초 legacy 시험이 실패해 수정했다.
초기 RUSAGE maxrss는 fork-parent high-water floor가 섞일 수 있어 원문을 보존하고,
새 표본에 post-exec /proc/self/status VmHWM과 RUSAGE 값을 구분해 기록했다.
최종3표본에서 기존 ready CPU0.077745초/peak RSS41328KiB,
새 ready0.081461초/41032KiB, live0.062884초/38432KiB다.
동등 ready의 CPU/RSS 개선을 입증하지 않았고 live는 정의 조회를 생략하는 다른 계약이다.
wall/CPU에는 interpreter·관측 hook이 포함되고 운영 ARM/DB/worker 효과는 미실측이다.
core-only/grpc-only wheel 설치·pip check·모듈 SHA·quiet CLI 성공/실패/timeout을 확인했다.

CodeGraph는 선택 도구이며 이번 작은 모듈 영향은 rg/직접 parser 추적/회귀로 확인했다.
두 독립 제품 리뷰·소비자 exact pin/HC override 전환·배포/live·운영 CPU는 NOT_RUN이다.

## 2026-10-16 — HTTP 상태 줄 P2 수정

두 독립 원문에서 `HTTP/1.1 200` 뒤 SP 없이 줄이 끝나는 응답을 초기 후보가
healthy로 판정하는 반례를 확인했다. 상태 줄 split3요소를 요구하는 한 조건을 고치고,
HTTP/1.0·1.1 SP 누락 거부2건과 빈 이유문구의 필수 SP 유지2건을 추가했다.
`uv run --no-sync ruff check .`·`uv run --no-sync pytest -q`가 PASS(208건/102.11초)였다.
초기204와 합산하지 않는다. 새 wheel을 빈 core-only venv에 일반 의존 해석으로 설치하고
pip check·설치source SHA·실제CLI200/503/누락SP 종료0/1/1을 확인했다.
이전 wheel과 원문은 별도 보존했고 post-fix 두 독립 재검토·CI·소비자 운영은 후속이다.

## 2026-10-16 — HTTP 생존 점검의 반복 import 비용 보강

Weather API와 Transport backend의 반복 urllib 점검 관측을 근거로 stdlib-only
`http_health`를 추가했다. loopback 한 번·전체 예산·헤더16KiB·strict2xx·조용한 종료이며
앱별 경로/주기/재시작·provider/DB/run 판정은 소유하지 않는다.
`rg`로 새 import와 기존 소비자를 추적하고 socket·monotonic·CLI 회귀로 범위를 검증했다.
새 경로에는 기존 호출자가 없어 CodeGraph 영향 그래프는 사용하지 않았다.

`uv sync --locked --all-extras` 뒤 전체 Python204PASS, 신규44PASS,
core-only wheel 정상 의존 해석·빈 venv 설치·pip check·설치 모듈 SHA 동일·CLI200/503을 확인했다.
문서 링크694/2804targets·plan109오류0·도구337실행 중336PASS/1SKIP였다.
초기 ruff는103자 줄1건을 거절했고 줄바꿈 후 PASS, 기능 변경 없이 신규44를 다시 통과했다.
이 수치는 별도 예약 분산 branch의230과 합산하지 않으며 소비자 운영 효과도 아니다.
검증된 prototype의 단일 비통제 CPU 표본과 새 완전한 헤더/CLI 구현은 가이드에서 구분했다.
두 독립 리뷰·실제 소비자 설치/같은 workload/live는 NOT_RUN이다.
기존 예약 개선이 빠지지 않도록 소비자는 두 Common 후보를 통합한 고정 commit을 사용해야 한다.

## 2026-10-15 — 고정 phase 예약 분산 리뷰 원문 보존

`41b672c` 전체 delta 독립 FULL 2인 PASS / OPEN 0, 고정 HEAD CI 8개 SUCCESS를
확인했다. 두 원문을 SHA 대조 후 바이트 그대로 archive하고 manifest·closure·resume을
갱신했다. reviewer의 초기 환경 실패와 후속 검증 범위도 원문에 유지한다.
제품 변경 없이 문서 gate와 최종 CI를 다시 확인한다. 소비자 운영 검증은 별도다.

## 2026-10-15 — 고정 phase 예약 분산 후보

T-319의 수용 설계를 먼저 추가한 뒤 Dagster import 없는 `scheduling.staggered_cron`을
구현했다. Weather/Transport 두 고정 소스의 동일 cron 집중이 근거이며 소비자 파일은
수정하지 않았다. 설치된 CodeGraph init/status/impact로 범위를 확인했다.
설치 CLI에 explore가 없어 실패한 뒤 지원되는 impact로 대체했다.

최신 Python 전체230PASS·ruff·wheel build, Dagster1.13.24 달력70PASS,
core-only wheel 새 프로세스2개/Dagster 미설치·미import·phase 동일을 확인했다.
필수 문서 link693/target2803·plan109·unittest337(336PASS/1SKIP)·diff 검사를 통과했다.
첫 ruff는 신규 zip의 strict 누락2건으로 실패해 고쳤고 재검사했다.
추가 DST 달력 회귀를 포함한 최신 lock(Dagster1.13.25/Python3.13) 전체를 재실행해
230PASS/103.00초를 확인했다. 두 독립 리뷰·CI·소비자 pin/운영 실측은 아직 완료가 아니다.

로컬 x86 Python3.13 순수 함수 고정 입력10만회에서 wall0.931147초·processCPU0.931098초,
tracemalloc current80/peak916바이트를 관측했다. 입력/SDK/run worker·운영 RSS는 포함하지
않으며 다른 구현 대비 절감률 또는 실제 호스트 CPU 개선으로 해석하지 않는다.
지원 범위·DST·동시성/coalescing·발표 시각 및 후속 실측은 가이드 §13에 기록했다.

## 2026-10-15 — Geo 실제 복구 교훈 보강

Dagster1.13.24의 두 구간 시작 RPC 예산, 일반 timeout의 영향 범위, None/False origin ID
차이와 strict 비교, 특정 checkpoint snapshot/CAS, healthcheck 경량화의 heartbeat 계약을
adoption guide §12에 추가했다. 실제 새 NOOP SUCCESS·두 sensor 최초 SKIPPED/0run·Janitor
fresh start를 관측했으며 기존 실패 이력은 보존했다. 첫 실제 Janitor cron·전체 배치와
모든 소비자의 이전 완주는 NOT_RUN/미완료다. 운영 주소·로그·자격 증명은 올리지 않는다.
이 문서 델타의 필수 검사와 독립 리뷰 2인은 진행 중이며 기존 승인 원문을 덮지 않는다.

## 2026-10-15 — Dagster 호스트 이전·중지 복구 가이드 보강

[적용 가이드](runbooks/dagster-adoption.md#12-호스트-이전과-중지-상태-복구)에 proxy와 API child의 RPC 차이, STOPPED schedule checkpoint, 실제 file bind mount, 큐 실행 검증과 sensor 복원, 대용량 백업의 일정 메모리 검증 및 UNKNOWN 복구를 추가했다. Geo 이전에서 발견한 동작을 다른 소비자가 재검증할 수 있게 설명하며 Python 공개 API·앱별 튜닝·채택 완료 상태를 변경하지 않는다. 소비자 운영 결과와 최초 cron·전체 배치 실행 여부는 소비자 기록에서 별도로 검증한다.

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

## 2026-10-05 — Map·PinVi HTTP 최종 독립 리뷰

고정1f8e339의 두 독립 FULL 리뷰 PASS와 모든 finding FIXED, Python95/HTTP26·strict 타입·wheel·문서 도구 검증을 [최종 판정](reviews/adversarial/2026-10-05-map-http-closure.md)에 보존했다. 소비자 실제 재구축/live 및 공통 PR28 exact CI gate는 후속이다.

## 2026-10-05 Map·PinVi 공용 HTTP 후속

[T-319](tasks/T-319-dagster-recovery.md)의 HTTP 응답 cap·deadline·별도 정리 예산과 dev 의존을 보강했다. 신규 26개 HTTP 회귀가 통과했다. 두 독립 사전 리뷰 원문은 보존하고 고정 후보 전체 post-fix 리뷰·CI는 진행 중이다. 소비자 재구축·live는 해당 저장소 검증이며 현재 완료로 표시하지 않는다.

## 2026-10-05 — PinVi Common Dagster dev.6 후속

[최종 판정](reviews/adversarial/2026-10-05-pinvi-common.md)에 두 독립 code PASS·최초 조건부 원문/closure·SHA와 실제 PinVi N150 live 4PASS를 연결했다. dev.4 cap 미확인 모델·nullable schedule migration·소비자 actual autodiscovery gate를 가이드에 기록했다. UI50/check/build/tarball smoke, 기존337 tool tests·문서 gate PASS. 운영 shared daemon/worker kill/RSS는 NOT_RUN이다. CodeGraph index empty는 manual module/caller trace fallback으로 명시한다. 원본 T-301 checkout은 보존했다. 최종 CI 후 PR #27 merge다.

## kor-travel-common 작업 일지

이 문서는 작업 재현 정보(기준선·명령·결과·미실행·도구 fallback·소비 저장소 상태)의 역시간순 기록이다([documentation maintenance §4](runbooks/documentation-maintenance.md)). 최신 항목을 위에 추가하고 기존 항목은 사실 오류 correction 외에 수정하지 않는다. 현재 상태와 다음 작업은 [resume](resume.md)가 정본이다.

## 2026-10-04 — Transport Dagster 공통 UI 채택 후보

사용자 후속 요청으로 common `090f984`에서 feature branch를 시작했다. UI `0.1.0-dev.2`는
한국어 주기·표 키보드 진입·종료 경과 시간을 보완한다. UI 42 tests, build/pack과 smoke lock
생성 PASS. Python API 변경은 없다. Transport의 소유권 migration/fencing·작업별 호출 보호·
메모리 개선은 소비자 PR로 분리하며 [적용 가이드](runbooks/dagster-adoption.md)에 경계를 남긴다.
최종 CI·2인 적대 리뷰·n150 live UI는 아직 진행 중이다.


## 2026-10-04 (Codex, T-319·T-216 review·live·회귀 closure)

[최종 리뷰](reviews/adversarial/2026-10-04-dagster-recovery.md)에 독립 2인 원본/post-fix/final delta와 8 finding FIXED를 보존했다. [실행 증거](reviews/adversarial/evidence/2026-10-04-dagster-live-e2e.md)는 weather Python345/frontend64, common Python21/UI34/floor21, clean tarball build, 실제 production-build UI 로그인·메뉴·실패상세·상한·모바일·Dagster 중단/복원 재시도 PASS를 기록한다. 합성192000fact tracemalloc 피크446740271→12766381bytes이며 운영 RSS가 아니다. [적용 가이드](runbooks/dagster-adoption.md)를 사용자 요청대로 PR에 포함했다.

최종 코드 common ed47e9a/weather74882e1의 GitHub CI가 전부 PASS다. evidence-only closure PR CI 확인 후 common#24를 merge commit으로 먼저 병합하여 weather의 고정 Python SHA를 main에서 보존하고 weather#72를 병합한다. registry 발행·운영 배포·다른 앱 실제 이관은 NOT_RUN이다. 원본 common T-301 미커밋 변경은 보존했다. 상세 task의 IN_PROGRESS는 외부 채택/운영 검증 잔여를 뜻하며 이번 코드/PR 범위가 미구현이라는 뜻이 아니다.

## 2026-10-04 (Codex, T-319·T-216 실행 복구와 공용 운영 UI 후보)

사용자 요청으로 최신 weather·transport·map·pinvi·geo의 Dagster 정책을 비교했다. common 원본의 사용자 미커밋 T-301 변경은 보존하고 main `be7f21f`에서 별도 worktree를 만들었다. Python 공통은 정책 태그·예약 합침·주입형 회수 sensor·동기 deadline을 제공한다. weather의 DB 소유권/부분 게시 변경은 weather PR이 소유한다. 사용자 추가 요청에 따라 weather Dagster 운영 화면을 공용 UI `0.1.0-dev.1`로 추출했고 소비자에 로그인·메뉴도 적용한다.

검증은 WSL Ubuntu-26.04, Python 3.13에서 수행한다. Python 단위·UI 단위·tarball·weather 소비자 회귀·빌드의 최종 결과와 2인 리뷰는 후속 closure 기록으로 남긴다. 운영 shared plane 교체·장애 주입·다른 소비자 채택은 NOT_RUN이다. CodeGraph는 사용하지 않고 신규 심볼·공개 export의 영향도를 rg·TypeScript·소비자 빌드로 추적했다.

## 2026-09-29 (Codex, T-215 WSL 검증·post-fix PASS)

사용자 로컬 권한 변경 후 WSL Ubuntu-26.04에서 설치·Git 쓰기·최신 React/Next 실행을 확인했다. 원 main에서 별도 branch로 T-215만 분리하고 사용자 T-301 변경과 PR #22를 보존했다. 로그인·실제 리모트 메뉴20/8/7/15/12/9개·프로젝트 색상 예시를 최신 런타임으로 다시 촬영했다. 소스 import·Tailwind 해석·문서 title을 실제 빌드와 브라우저에서 수정했다.

최초 CI는 생성 tarball의 로컬 고정 integrity가 checkout 환경과 달라 실패했다. 두 로컬 file 산출물만 갱신하고 registry lock은 유지하는 준비 스크립트로 수정했고 실제 npm ci·후속 packages CI가 통과했다. Python은337개 중336성공·Windows전용1skip이며 wrapper 종료문 오류를 별도 보존했다. 두 독립 post-fix 코드 PASS·새 finding0 및 전체 후보 CI 성공은 [최종 리뷰](reviews/adversarial/2026-09-29-t215-wsl-post-fix.md)에 기록했다. [PR #23](https://github.com/digitie/kor-travel-common/pull/23)의 최종 closure CI 성공 후 머지한다. 소비자 수정·배포·registry 발행은 수행하지 않았다.

## 2026-09-09 (Codex, T-010 최종 PASS·PR #21 merge 대기)

T-010의 반복 no-go 원인은 consumer checkout pin과 common package artifact 원천을 하나의 repository 계약으로 취급한 점, GPL tarball 고지를 metadata 문자열만으로 신뢰한 점, 미등록 versions repo를 report로 낮춘 점, 그리고 closure evidence를 immutable candidate와 분리하지 않은 점이었다. 구현은 checkout pin과 common artifact URL을 분리하고 canonical GPL `LICENSE` 본문·`NOTICE`·`THIRD_PARTY_NOTICES.md`·repository provenance를 실제 tarball에서 검증하며, unknown repo와 fixture base/caller/common 저장소 조건을 fail-closed로 고정했다. 소비자 저장소는 수정하지 않았다.

기능 후보 `f220bb5aeae860972b80d4c07fe9104f8e69c968`(tree `68c8a8f19517dacf0a53d86e1efb5d85e22f464f`) 이후 문서-only closure `5b77390c28e117386195fd8f37161665e5f77daa`(tree `9764ae596592c76474245d4f28ed1a3ff5c04443`)에서 A 실행 `A-T010-final-a-5b77390`, B 실행 `T010-B-20260909-final-5b77390`가 동일 최종 manifest SHA `c9a726502eb465bdd14e352d69b23f085b94a24d00b481d4a8010da487a2e38e`를 기준으로 독립 재검토해 모두 PASS했다. 신규·잔여 P0/P1/P2는 0건이다. A가 재현한 task evidence 수치 stale(P1)와 B가 지적한 closure CI·candidate 표기(P2)는 `0bc375d`와 `5b77390`에서 정정했다.

로컬 최종 closure tree 검증은 전체 unittest 337건, consumer 10건, versions 88건, 문서 링크 524/2576, plan 106, SPDX 68, redaction 673/0, `git diff --check` 모두 성공했다. reviewer 실행 당시 수치 522/2570·671은 각 원본 evidence에 보존했다. closure CI [34289912536](https://github.com/digitie/kor-travel-common/actions/runs/34289912536)와 [34289912727](https://github.com/digitie/kor-travel-common/actions/runs/34289912727)도 모두 성공했다. 실제 소비자 dispatch/build/e2e·주간 smoke, npm/PyPI·GitHub Release 게시, actionlint는 `NOT_RUN`이며 T-010a 또는 사용자 범위로 남겼다. PR #21은 ready 전환과 merge 후 main CI 확인 뒤 대기한다.

## 2026-09-09 (Codex, T-010 재사용 workflow·consumer-smoke 구현 중)

사용자 재개 지시에 따라 `codex/t010-reusable-workflows`에서 T-010을 시작했다. common만 수정했으며 소비자 저장소 checkout은 읽지 않았다. 실제 도구 CLI를 다시 읽어 `versions-check`는 registry 소유 report 기본을 유지하고, `docs-check` redaction은 caller Git root의 `--scope`, `contrast-check`는 `kt_contrast.py` report를 사용하도록 연결했다. 세 workflow는 caller head SHA와 `common-ref` 태그/SHA를 별도로 checkout하고 permissions·concurrency·timeout·`ubuntu-24.04`·액션 SHA pin을 갖는다.

`consumers.pins.json`에는 조사 기준의 map(`c494e227e010565be295de3f9670b2f7c8c20944`)·weather(`6003da995fa4b35799f9dadc406c6ba2878bfbae`)·airport(`2bb1111fc322843de40a35276613feb4d67bac5b`) source만 등록했다. pinvi는 L6 외부 LICENSE 반영 전이라 제외했다. `tests/test_consumer_pins.py`는 정상 tarball의 실제 npm 설치, digest mismatch, 승인 거부, 누락 파일, `--engine-strict` 설치 실패를 모두 재현한다. node fixture는 React 18.3.1, Python fixture는 Python 3.10/FastAPI 0.114.0으로 `BELOW_FLOOR` report(exit 0)를 확인했다. 대비 override는 의도적 미달을 report로 남긴다.

로컬 결과: `python -B -X utf8 -m unittest discover -s tests -p 'test_*.py'` 329 tests OK, `validate_document_links.py` 516/2564 오류 0, `validate_plan.py` 106 오류 0, `check_spdx.py` 68 오류 0, `check_prod_redaction.py --all` 발견 0, `git diff --check` OK. GitHub Actions `workflows-selftest`와 consumer-smoke 실제 dispatch는 candidate push 뒤 실행하며, map·weather 실제 consumer build/e2e·npm/PyPI 게시·주간 실행은 `NOT_RUN(외부 선행; T-010a)`이다.

## 2026-09-08 (Codex, T-103 반복 리뷰 근본 수정·최종 PASS·병합 후 대기)

수동 MDX lexer에 반례별 조건을 추가한 것이 36회 반복의 중심 원인이었다. 상태 스택 교체도 정상 ESM·정규식·비교 연산자를 모두 소유하지 못해 BLOCK이었다. ADR-016으로 MDX 검사에만 Node 의존을 허용하고 직접 문법 해석을 제거했다. 고정 파서가 구문 트리를 제공하며 입력 오류는 exit2, 사용자 소스는 실행하지 않는다. 마지막 BOM offset 차이는 모든 AST 범위를 원문 좌표로 변환해 해결했다. 누적 자료·변형·Git CLI·정확한 원문 마스킹과 실패 주입을 저장소 시험에 남겼다. 실제 파서와 다른 기존 시험 기대값도 문법 근거로 정정했다.

최종 코드 `49d3867fd8fb941fde260966d2b4b3296c0f3d77`에서 Windows 전체322개 성공·skip0, 두 독립 reviewer PASS·신규 finding0, 기록 source `ef91306`의 CI34218404453 6job 성공이다. 각 원본·digest·명령·이전 실패와 중단된 WSL 실행·공유 절차 오류는 [최종 통합 리뷰](reviews/adversarial/2026-09-08-t103-parser-post-fix.md)에 보존했다. Airport dark의 과거 성공 표기는 실제10미달·신규6·exit1로 정정했고 소비자 T-431을 완료로 바꾸지 않았다. CodeGraph 없이 코드·rg·시험으로 확인했으며 다른 저장소를 수정하지 않았다.

T-103을 완료 원장으로 옮겼고 선행을 충족한 T-010은 READY로만 갱신했다. 사용자 최신 지시에 따라 PR #20의 완료 기록 CI 확인·병합 후 대기하며 다음 task는 시작하지 않는다. 실제 소비자 build/e2e·MDX compile/render·npm/PyPI·Release 게시를 수행하지 않았다.

## 2026-09-08 (Codex, T-103 구현 시작)

T-103을 `codex/t103-kt-contrast-ux-lint`에서 시작했다. 조사 원문과 현재 `packages/tokens/tokens.css`를 다시 대조해 `tools/kt_contrast.py`(OKLCH·hex·`var()`·alpha 합성·TK-8 27쌍·light/dark·baseline)와 `tools/ux_lint.py`(UX-G9 P1~P8·`--root`·`--token-files`·baseline·diff)를 common 안에 작성했다. ktdm·concierge·geo·airport 조사 스냅샷 오버라이드와 baseline 예제, 회귀 fixture/evidence도 common에만 추가했다.

현재 Windows Python 전체 247 tests, focused T-103 11 tests, 문서 link 394/2410, plan 106, SPDX 56, secret/redaction 526, `git diff --check`가 통과했다. canonical 대비는 light/dark 27쌍 모두 PASS이며 4앱 미달 수치는 [T-103 evidence](evidence/t103-kt-contrast-ux-lint.md)에 기록했다. 소비자 저장소 build/e2e·재사용 workflow selftest는 `NOT_RUN(T-010 및 소비자 task)`. 다음은 동일 immutable candidate에 대한 reviewer A/B 독립 적대적 리뷰다.

## 2026-09-08 (Codex, T-104·T-020·T-021 최종 PASS·PR #17 merge·main CI 완료)

T-104 디자인 토큰 표준과 T-020 pinvi·T-021 concierge·docker-manager GPL-3.0-or-later 결정·요청 문서를 최종 정리했다. 반복 no-go의 근본 원인은 WCAG 일반 텍스트/비텍스트 기준, 조사 재현 오차/검사기 합격 판정, 소비자 license-only PR/후속 코드 채택 evidence, common 완료/외부 gate 완료, chart palette 소유권을 한 gate에 섞은 문서 계약이었다. TK-8·T-103·style-delivery의 4.5:1/3:1 기준과 `±0.03` 재현 오차를 분리하고 반올림 합격을 금지했으며, chart 슬롯은 앱 소유로 전환하고 Breaking/Migration·회귀 시험을 기록했다. T-020/T-021의 DONE은 common 결정·요청 문서 gate만 닫고 외부 LICENSE PR과 소비자 채택은 `OPEN/NOT_RUN`으로 유지한다.

최종 candidate `2ca6b0c491ddcf542d0c77540b78d18ddf100dfb`에서 reviewer A/B가 각각 누적 finding 7건/4건을 모두 FIXED로 확인하고 신규·잔여 P0–P3 0건으로 PASS했다. 원본 SHA256은 A `935C2F57F9FF313307FE5C8498463BD50AC635D99EFAEF6D5E593031A7ABDE0C`, B `0FD0B3BE1E0EB26B90F9CAF3D801FA72FF249163CDB9BB7EEA9779FBBF480685`다. [최종 통합 리뷰](reviews/adversarial/2026-09-08-t104-t020-t021.md)와 [A/B 원본](reviews/adversarial/evidence/2026-09-08-t104-t020-t021-reviewer-a-post-fix-04.md), [B](reviews/adversarial/evidence/2026-09-08-t104-t020-t021-reviewer-b-post-fix-04.md)에 기준선·명령·disposition을 보존했다.

PR #17(`4131c9d`)의 6개 job CI `34168541026`이 성공했고, squash merge SHA는 `c573e7c9477623b5c0e938d7b2fd1962be99cff2`다. merge 후 main CI `34168628049`의 6개 job도 모두 성공했다. 로컬에서는 문서 링크(393/2403, 오류 0), plan(106, 오류 0), SPDX(45, 오류 0), secret/redaction(508, 발견 0), tokens check·7 tests, Python 238 tests OK를 확인했다. T-103 실제 검사기·소비자 build/e2e/시각 검증·외부 LICENSE evidence·npm/PyPI 게시는 `NOT_RUN`이다. 다음 작업은 T-103 READY다.

## 2026-09-08 (Codex, T-102 반복 no-go 근본 원인 수정·최종 PASS·PR #15 merge·main CI 완료)

T-102의 반복 no-go는 reviewer별 판단 차이가 아니라, 초기 checker가 CSS를 변수 정규식과 부분 블록 문자열로만 다뤄 실제 적용 scope·import 변형·Unicode identifier·escape 경계를 브라우저 의미와 다르게 승인한 데서 시작됐다. Windows에서는 lexical 8.3 표기와 canonical 경계를 섞어 정상 fixture를 외부 경로로 오판했고, 진단이 입력 경로·식별자·값을 재출력할 수 있었다. 고정 원천을 다시 대조하기 전에는 map의 `radius-md` control과 weather의 panel 의미도 분리되지 않았다. raw reviewer evidence의 줄바꿈·공백을 immutable bytes로 보존하는 CI 정책도 후보 artifact와 함께 닫지 못해 문서/Windows gate가 반복 실패했다.

`0b50a63`·`ded1631`에서 parser를 지원 문법에 맞춰 fail-closed로 보강하고 direct mode stack, combined selector 중복, Unicode 정의·참조, escape·import·path/redaction 경계를 회귀 시험으로 고정했다. map shim은 control radius를 유지하고 weather 예제는 panel radius·dark shadow·앱 spacing을 소유하며, 원본 provenance를 보존했다. 최종 code candidate `ded1631b81d464ed919d36d73ab9c2a1111d38f4`(tree `41dd1c6551994b62d94a04c8a3c1f8bf98414de7`)에서 A/B final2 원본이 모두 PASS·신규 P0–P3 0건이다([통합 판정](reviews/adversarial/2026-09-08-t102-post-fix-01.md)). 원본 SHA256은 A `735D4718F53B8349A89638D3BCE1D4DF28593BD5418D14B56DA3EC5B3A03C63B`, B `B675AC97A9A9B9574B809008513BC187B0D18DA3368EF63CC66E53A1EDE6ECDA`이며 review archive와 path별 attributes 예외로 bytes를 보존했다.

정확한 candidate CI [34137474603](https://github.com/digitie/kor-travel-common/actions/runs/34137474603)의 docs·tools(Windows/Ubuntu)·packages·secret-scan·check-versions 6개 job이 모두 성공했다. reviewer가 Windows 전체 238 tests·focused alias 35 tests, WSL 전체 235 pass·focused 34 pass(+플랫폼 skip), tokens check/build/test 7개·임시 tarball 19개 파일·install smoke를 확인했다. 소비자 저장소 변경, npm/PyPI 게시, T-461 weather 실교체/6폭 visual diff, T-103·T-104 후속 작업은 `NOT_RUN(범위 또는 후속 task)`로 유지한다. 초기 draft [#14](https://github.com/digitie/kor-travel-common/pull/14)는 같은 source의 기록으로 보존한 뒤 닫았고, ready PR [#15](https://github.com/digitie/kor-travel-common/pull/15)를 `4cde7e83910fba08f5b92a3c2f08274297e94223`로 squash merge했다. merge 후 main push CI [34139949549](https://github.com/digitie/kor-travel-common/actions/runs/34139949549)의 6개 job이 모두 성공했다.

## 2026-09-07 (Codex, T-101 반복 no-go 근본 원인 수정·post-fix PASS)

T-101 초기 candidate `f8894e293ca9677f457011197052cd55dbdc9696`에서 A/B가 각각 BLOCK했다. A는 DTCG 자료형·token/group 충돌·Tailwind z/easing·dark-media·scoped dark 상속·profile/media drift·dark 전수 시험 누락을, B는 build 전 drift 검사 부재·scoped `color-scheme`·Tailwind 없는 hairline·T-102 경로 불일치를 독립 재현했다. 원인은 리뷰어가 달랐기 때문이 아니라, 생성물을 덮어쓴 뒤 검사하는 순서와 정본에서 파생되지 않는 중복 값, 실행 의미를 확인하지 않는 부분 시험이 한 계약으로 묶이지 않았기 때문이다.

`4c33a5d951e32df0c2170b7a865f324d122dbe05`에서 DTCG 2025.10 변환과 `$root` 계층, dark/profile 생성, build 전 `check`·생성 후 Git diff, 44개 light/dark 전수 비교, Tailwind v4/v3·Chromium·순수 CSS probe를 추가했다. 두 reviewer가 같은 immutable SHA/tree를 detached clean worktree에서 독립 재검토해 최초 12건을 모두 FIXED, 신규 P0–P3 0건으로 PASS했다([통합 리뷰](reviews/adversarial/2026-09-07-t101-post-fix-01.md), [manifest](reviews/adversarial/evidence/2026-09-07-t101-post-fix-01-manifest.md), [A](reviews/adversarial/evidence/2026-09-07-t101-post-fix-01-reviewer-a.md), [B](reviews/adversarial/evidence/2026-09-07-t101-post-fix-01-reviewer-b.md)). 원본 SHA256은 통합 보고서와 evidence에 보존했다.

PR #11 정확한 head의 CI `34126309766` 6개 job이 성공했고 Windows/WSL package 7 tests·pack/install·plan/link/SPDX/secret/redaction/version gate를 직접 확인했다. workflow와 표준 문서의 검사 순서 drift도 `6ab650d`에서 정렬했으며, 후속 표준 문서 리뷰 A/B가 PASS·신규 finding 0, CI `34128018010` 6개 job 성공을 확인했다([후속 판정](reviews/adversarial/2026-09-07-t101-ci-docs-post-fix.md), [A](reviews/adversarial/evidence/2026-09-07-t101-ci-docs-post-fix-reviewer-a.md), [B](reviews/adversarial/evidence/2026-09-07-t101-ci-docs-post-fix-reviewer-b.md)). main merge 후 main CI와 `codex/release-*` 실제 push CI는 `NOT_RUN(merge 후 gate)`로 남겼으며, 소비자 build/e2e·T-103·Release·npm/PyPI 게시·소비자 저장소 수정은 사용자 범위 또는 후속 task로 실행하지 않았다.

## 2026-09-07 (Codex, T-101 merge·main/release push CI·완료 원장 반영)

PR #12에서 T-101 candidate `fd5b42ccd0388dbac9eedadc9019d6f923affd5a`를 squash merge해 main `34c15b688b4c8663c1ca8608ab30336ac9ac0e01`에 반영했다. ready PR CI `34129028534`와 merge 후 main push CI `34129164333`은 각각 정확한 source SHA에서 docs·tools 양 OS·secret-scan·check-versions·packages 6개 job이 성공했다.

수용 기준의 release push 경계를 확인하기 위해 main에서 코드 변경 없는 `codex/release-tokens-verify` commit `65397a987f65831ba6cf358609751d576de31d53`을 push했다. [CI `34129337363`](https://github.com/digitie/kor-travel-common/actions/runs/34129337363)의 6개 job과 source SHA 일치를 확인한 뒤 branch를 삭제하고 `ci-t101-verify-20260907` 보존 tag의 peeled commit을 원격에서 확인했다. npm/PyPI·GitHub Release·소비자 저장소 변경은 하지 않았다.

T-101 상세를 DONE으로 바꾸고 완료 원장에 추가했으며 T-102·T-103·T-104를 READY로 열었다. 현재 상세 task는 106개, 완료 17개·열린 89개이며 다음 순차 작업은 T-102다. 초기 draft PR #11은 동일 source의 기록을 보존한 뒤 닫고, 실제 merge는 REST로 생성한 ready PR #12에서 수행했다.

## 2026-09-07 (Codex, T-011 최종 review PASS·PR #10 merge gate)

T-011 `consumer-manifest.v1` strict schema·validator·10개 앱 표면 초안과 `check_versions --manifest` 저장소 root 경계를 `4680bacdf285f2cc86f1a18cc1de29ff4129f2a8`에서 마쳤다. 반복된 적대 리뷰 no-go의 근본 원인은 매니페스트·lock·workspace·app 입력을 각 호출부에서 `resolve/is_file/exists`로 따로 검사해 OS별 symlink loop와 누락 leaf의 결과가 달라지고, 존재성 조기 반환이 중간 symlink를 경계 검사 전에 소거한 데 있었다. `_resolve_input_path`·`_path_contains_symlink`로 경계를 중앙화하고 app 조기 반환·validator registry·check_versions registry 오류 원문을 닫았으며, Windows/WSL direct·중간·외부·self-symlink와 redaction 회귀를 고정했다.

post-fix-04~07에서 reviewer A/B가 서로 독립적으로 BLOCK finding을 재현하고 수정했으며, 최종 post-fix-07은 A/B 모두 PASS·신규 P0–P3 0·T011-R17~R20 FIXED다([통합 리뷰](reviews/adversarial/2026-09-07-t011-post-fix-07.md), [A](reviews/adversarial/evidence/2026-09-07-t011-post-fix-07-reviewer-a.md), [B](reviews/adversarial/evidence/2026-09-07-t011-post-fix-07-reviewer-b.md)). PR #10 exact CI `34120043104`의 5개 job이 성공했고 Windows/WSL 전체 203 tests·focused 23 tests, plan 106/오류0, link 353문서·2304대상, SPDX 32/오류0, secret/redaction 443/발견0, versions self-check를 확인했다. T-011을 완료 원장으로 옮기고 현재 완료 16개·열린 90개, 다음 READY는 T-101이다.

소비자 저장소 수정·build/e2e·npm ci·uv sync·공용 패키지 build/pack/install·Release·npm/PyPI 게시·실제 소비자 채택은 `NOT_RUN(사용자 범위와 외부 환경 밖)`이다. GPL-3.0-or-later와 common 전용 범위를 유지했다.

## 2026-09-07 (Codex, T-016 완료·PR #9 병합 대기)

T-016 공용 시스템 범위 재점검을 `a9fc2f5187bcf2517cb1da54ece9b12ab04b82ff`에서 마쳤다. ADR-015로 common을 독립 운영 시스템이 아닌 위젯·디자인 토큰·공용 코어·로그인 UI/주입형 인증 프리미티브를 제공하는 저장소로 확정하고, 서버·사용자/세션 DB·운영 비밀·IdP·앱 정책은 소비자 소유로 남겼다. T-213a common UI 0.2 후보 보존과 T-214 로그인 위젯을 외부 UI 정식 릴리스 T-213에서 분리했으며 T-011은 READY가 됐다.

두 reviewer가 같은 immutable candidate/tree에서 독립 PASS했다. A/B 누적 finding 10건과 중복 B finding을 모두 FIXED로 재확인했고 새 finding은 없다([통합 리뷰](reviews/adversarial/2026-09-07-t016-common-scope-post-fix.md), [manifest](reviews/adversarial/evidence/2026-09-07-t016-common-scope-post-fix-manifest.md)). PR #9 CI `34107732188`의 5개 job, plan 106/오류0, link 324문서·2261대상, redaction 399파일, Windows 전체 179 tests·skip 0, diff 검사가 성공했다.

소비자 저장소 변경·패키지 실물 build/pack/wheel 설치·실제 후보 tag/Release·소비자 build/e2e·npm/PyPI 게시·권리 gate는 `NOT_RUN(후속 task 또는 외부 범위)`이다. PR #9를 병합한 뒤 main CI를 확인하고 다음 작업은 T-011부터 순차 진행한다.

## 2026-09-07 (Codex, T-016 공용 범위 재점검 시작)

사용자가 common의 목표를 위젯·디자인 토큰·공용 코어 로직·로그인과 같은 공용 시스템을 한 저장소에 모으는 것으로 재확인했다. 기존 ADR-001·ADR-011·AGENTS·architecture·backend/UI 규칙의 “인증 전체 제외” 문구와 충돌하므로 [ADR-015](adr/015-common-shared-systems-scope.md)와 [범위 재점검](plan/common-scope-recheck-2026-09-07.md)을 작성하고 T-016으로 정본·task를 동기화한다. 로그인 UI와 저장소·키 주입형 인증 프리미티브는 common 책임으로 포함하되 인증 서버·사용자/세션 DB·운영 비밀·외부 IdP·앱별 정책은 소비자 소유로 고정했다.

독립 reviewer A/B의 사전 대조에서 T-011의 9/10 초안 수 불일치와 기존 `--manifest` 경로·workflow 경계 위험, common `130xx`를 운영 대역처럼 읽을 수 있는 T-014/CI-20 문구를 확인했다. T-011은 10개 앱 표면 대응표와 경계 회귀를 요구하도록 BLOCKED로 조정하고, T-014/CI-20/T-108은 임시 fixture 포트 원칙으로 바꾼다. 소비자 저장소 수정·소비자 빌드/e2e·npm/PyPI 게시·인증 구현은 `NOT_RUN(이번 범위 밖)`이다.

## 2026-09-07 (Codex, T-005c 문서 post-fix PASS·merge gate)

문서 gate에서 확인된 세 finding을 `7b35ff07b077cef85d7d0d6e0971cacff210374f`로 수정했다. reviewer-B evidence의 공백 예외를 `-blank-at-eof`로 좁혔고, mixed-line-ending manifest의 `-text -eol -whitespace`로 원본·Git blob·checkout SHA256 `D1AB00A0F4462AEEB1F99E14C6E3FA2C36A5BDD7FA28AE23C6B60278F3C8C451`을 보존했으며, resume의 다음 시작 파일을 T-011로 갱신했다. package/npm/PyPI 항목은 범위 밖 `NOT_RUN(사유)`로 분리했다.

두 docs reviewer가 Windows/WSL에서 독립 post-fix 검증을 완료해 PASS했고 새 finding은 없었다. [문서 post-fix 통합 보고서](reviews/adversarial/2026-09-07-t005c-docs-post-fix.md), [A 원본](reviews/adversarial/evidence/2026-09-07-t005c-docs-postfix-reviewer-a.md), [B 원본](reviews/adversarial/evidence/2026-09-07-t005c-docs-postfix-reviewer-b.md)에 기록했다. exact PR CI `34099960667`의 5개 job도 성공했다. 소비자 저장소와 npm/PyPI는 건드리거나 게시하지 않았고, PR #8 merge 후 main CI만 남은 gate다.

## 2026-09-07 (Codex, T-005c 최종 review 완료·PR #8 merge gate)

T-005c workflow 고정 참조·CI Node 선언 정적 보고를 `codex/t005c-workflow-static-report`에서 마쳤다. 최종 code candidate `5807e535c16310c41c21f9efce87b2113aa17ee5`는 plain/flow YAML quote·delimiter 경계, workflow 출력 redaction, 저장소 식별자 분리, Docker 이름 문법, local action root containment와 빈 구조 fail-close를 포함한다. PR #8 CI `34097813843`의 docs·tools(Windows/Ubuntu)·check-versions·secret-scan 5개 job이 모두 성공했다.

Windows/WSL에서 전체 179 tests·focused 84 tests를 각각 skip 0으로 실행했다. 문서 link(311/2202), plan(102), SPDX(29), secret/redaction(386), self-check와 diff 공백 검사가 오류 없이 통과했다. 전문 영역이 다른 두 reviewer의 최종 post3d 원본과 manifest를 [최종 통합 리뷰](reviews/adversarial/2026-09-07-t005c-post-fix-03.md) 및 [evidence](reviews/adversarial/evidence/2026-09-07-t005c-post3d-manifest.md)에 보존했고 A/B 모두 PASS, 누적 finding은 모두 FIXED다.

이번 변경은 common 저장소의 코드·fixture·문서·리뷰 evidence만 포함하며 소비자 저장소 변경과 npm/PyPI 게시를 하지 않았다. 실제 소비자 workflow·CI·빌드·e2e, 원격 action major·Docker image 조회, package build/install/publish와 merge 후 main CI는 `NOT_RUN(사유)` 범위로 남긴다. 완료 원장과 [resume](resume.md)을 T-005c DONE·다음 T-011 READY로 갱신하고 PR #8 merge gate에 올린다.

## 2026-09-07 (Codex, T-005b 완료·PR #7 병합 준비)

T-005b를 `codex/t005b-poetry-requirements`에서 완료했다. 최종 candidate `5b687585cddf6e7a5145911e75647a0e814d9078`은 PR #7에 push했고 [CI 34087885355](https://github.com/digitie/kor-travel-common/actions/runs/34087885355)의 5개 check가 모두 성공했다. Poetry lock의 package/source·metadata·조건별 Git reference, 재귀 requirements의 include·hash·editable·범위/차단·`NO_LOCK`, URL 오류 비공개와 PEP 508 marker 문법을 common 코드와 회귀 시험으로 마무리했다.

Windows Python 3.14.3·WSL Python 3.11.15에서 각각 전체 162 tests·skip 0, focused 67 tests·skip 0이 성공했다. 문서 link 283/2166, plan 102, SPDX 22, secret/redaction 351, self-check와 diff 공백 검사가 오류 0이다. `ktdm`·`ktc`·`geo-no-lock` fixture와 합성 `mcp>=2` 차단 사례를 실행했으며, 실제 소비자 설치·빌드·e2e·Poetry/pip/uv 설치·전환은 `NOT_RUN`이다. 조사 fixture의 `mcp<2`는 차단되지 않는 음성 사례로 보존했다.

최초부터 post4까지 A/B 독립 원본을 서로 비공개로 확정했다. 최초·post-fix·post2·post3은 BLOCK finding을 수정해 누적 finding을 닫았고, 최종 post4에서 A/B 모두 PASS·새 finding 0을 확인했다([최종 통합 리뷰](reviews/adversarial/2026-09-07-t005b-post4.md), [manifest](reviews/adversarial/evidence/2026-09-07-t005b-manifest.md)). 소비자 저장소는 수정하지 않았고 npm/PyPI에 게시하지 않았다. PR #7 merge와 main CI 확인 후 T-005c를 순차 진행한다.

## 2026-09-07 (Codex, T-005b 시작)

T-005a 문서 후속 커밋 `a9bef6c4ca4ac93544040961874e00e5238e7116`을 PR #6으로 squash merge해 main `796445fadb9b4fa6de2f392d6169f31abdccc0fa`에 반영했다. PR CI `34081699365`와 main CI `34081751051`의 필수 5개 check가 모두 성공했고 리뷰 worktree를 정리했다. 이제 T-005b를 `codex/t005b-poetry-requirements`에서 시작한다. 소비자 저장소 쓰기·npm/PyPI 게시·설치는 하지 않는다.

## 2026-09-07 (Codex, T-005a 완료·PR #6 병합 준비)

T-005a의 최종 code candidate `3c5801f14855a067080f257ec83d2279de32c74a`를 PR #6에 올렸다. `uv.lock`의 version/revision/source와 Python 하한, 공유 lock의 전이 축·차단·git source, PEP 735 group, `tool.uv.sources` 복수 항목을 검사하고 malformed input은 exit 2로 닫는다. branch/tag/rev 이름에 `@`가 들어간 경우 마지막 조각을 버전 태그로 오인하지 않도록 보수적으로 FLOATING_REF 처리했다. npm·PyPI 게시나 소비자 저장소 쓰기는 하지 않았다.

최초 A/B 적대적 리뷰는 BLOCK이었고, 고정 선언 우회·구조 fail-open·PEP 735 검증 누락·입력 원문 노출을 각각 수정했다. 후속 후보 `9027500`, `735efed`에서 잔여 반례를 추가로 수정했으며 최종 post-fix `3c5801f`에서 A/B가 독립적으로 PASS, 누적 8개 finding FIXED·새 finding 0을 확인했다([통합 리뷰](reviews/adversarial/2026-09-07-t005a-post3.md)).

Windows Python 3.14.3·WSL Python 3.11.15에서 각각 전체 140 tests·skip 0과 focused 45 tests가 성공했다. PR CI run `34080403871`의 5개 check도 모두 성공했다. 문서 link 272/2151, plan 102, SPDX 20, secret/redaction guard와 self-check가 오류 0이다. 공항 소비자 파일은 양 OS에서 읽기 전용으로 `findings=24 failing=2 exit=0`을 재현했으며 이는 제품 gate가 아니다. 실제 `uv sync --locked`·설치·빌드·e2e 및 소비자 CI는 NOT_RUN이다. PR #6 병합 후 다음 작업은 T-005b다.

## 2026-09-07 (Codex, T-009 두 리뷰 종료·완료 기록)

f15072f의 post-fix 원본을 각각 확정한 뒤 교차 비교했다. A/B PASS·원 finding 8개 FIXED·새 finding 0이다([최종 리뷰](reviews/adversarial/2026-09-07-t009-post-fix.md)). Windows/WSL 각각 135 tests·skip 0, 두 reviewer의 경로/정규식·8.3 별칭·step summary 원 반례가 성공했다. 초기 CI 실패·수정과 각 검증 수치/한계는 [T-009](tasks/T-009-ci-hardening.md#evidence)에 연결했다.

candidate PR CI 34070365064, 같은 tree의 빈 검증 commit 18b83bd에 대한 PR 34070419814/release push 34070419969가 5 check 모두 성공했다. source·보고 digest 일치를 확인했고 실제 Release·태그·registry 게시·ruleset·다른 저장소 쓰기는 하지 않았다. T-009를 DONE으로 옮기고 선행이 충족된 T-005c를 READY로 정렬했다. 다음 한 작업은 T-005a이며 이번 완료 기록 CI와 PR merge·main CI 후 착수한다.

## 2026-09-07 (Codex, T-009 CI·스냅샷 정보 검사 구현)

사용자 재개 지시로 T-009를 착수하고 [PR #5](https://github.com/digitie/kor-travel-common/pull/5)를 draft로 만들었다. docs·tools(ubuntu-24.04/windows-2025)·secret-scan·check-versions에 액션 SHA·읽기 권한·timeout·concurrency·PR/main/release push source SHA를 연결했다. report는 비설치용 고정 fixture로 비어 있지 않은 판정·step summary를 확인한다. 원격 branch protection 설정은 변경하지 않고 절차만 작성했다.

검사기는 같은 작업 트리/index/HEAD 스냅샷의 파일과 정책을 읽는다. Git·정규식·인코딩·링크·빈 범위 오류는 exit 2, 발견은 exit 1이며 원문 대신 파일·행·규칙 ID만 출력한다. 조사 문서의 민감 값은 [보안 정정](survey/README.md#9-t-009-보안-정정)에 따라 치환했고 다른 저장소는 수정하지 않았다. 삭제된 원문 값이 diff 로그에 다시 나오지 않도록 리뷰 출력도 마스킹한다.

Windows 131 tests·skip 0(29.892초), WSL Python 3.11의 131 tests·skip 0(13.107초), link260/2107·plan101·SPDX18·전체 트리 두 검사·diff가 성공했다. 실제 CI·release push 및 두 독립 리뷰는 candidate 이후 실행하며 현재 NOT_RUN이다. 초기 검사에서 발견한 실패와 수정 근거는 T-009 evidence에 기록했다.

## 2026-09-07 (Codex, T-015 최종 리뷰·완료 기록·대기)

95c139f의 두 reviewer 원본을 각각 확정한 뒤 교차 비교했다. 최종 PASS/PASS, 누적 9개 ID 모두 FIXED·새 finding 0이다([최종 리뷰](reviews/adversarial/2026-09-07-t015-post-fix-03.md)). 두 reviewer가 수정된 자산 명령 8개 시나리오와 문서·plan·diff를 새로 확인했고, 변경 없는 코드/정본의 이전 115 tests·발행/source 검증은 동일성 확인 후 재사용했음을 원본에 구분했다. candidate CI 34066138272 성공도 확인했다.

T-015와 T-006의 변경된 범위 기록을 완료 원장으로 옮겼다. T-006의 이전 npm/PyPI 이름 조회·예약은 NOT_RUN(사용자 제외)이며 계정 확보 성공을 주장하지 않는다. 완료 기록에서 link 258문서·2099대상, plan101·diff 오류 0과 Windows 115 tests·skip 0(13.223초)을 새로 확인했다. 최종 CI 성공 뒤 PR #4를 병합하고 대기한다. T-009와 다음 구현 task는 착수하지 않으며 소비자 저장소를 수정하지 않았다.

## 2026-09-07 (Codex, T-015 잔여 발행 명령 정리)

d1c7263의 두 독립 리뷰는 기존 7개 finding을 FIXED로 확인했지만 T-109·T-212의 오래된 발행 명령을 각각 A-P1-03·B-P1-06으로 보고했다([통합](reviews/adversarial/2026-09-07-t015-post-fix-02.md)). 두 원본 확정 후 비교했고 coordinator도 실패 3건을 재현했다. 두 task의 중복 발행 절을 정본 release 절차로 연결했으며 checksum/tar 6개 mock이 기대 결과와 같았다. Windows 115 tests·skip 0(12.916초), 문서·101 task·diff 검사 성공이다. 규범 문서에서 태그 생성·Release 생성은 runbook에만 남았다. 실제 발행·소비자 쓰기 없이 새 commit의 두 재확인 뒤 현재 PR #4를 병합하고 대기한다.

## 2026-09-07 (Codex, T-015 발행 실패 전파·CI 경로 보완)

첫 post-fix ae86185의 CI 34065243380 성공과 별개로 A PASS/B BLOCK이었다. 최초 5건은 모두 FIXED이며 새 B-P1-04·B-P2-05를 수용했다([재검토](reviews/adversarial/2026-09-07-t015-post-fix.md)). coordinator도 T-213 원문의 tag/push 실패 뒤 발행 도달을 bash mock으로 재현했다. 중복 발행 블록을 제거하고 정본의 tag/push/원격 peeled SHA/발행 실패를 즉시 종료하도록 보완했다. rc·정식 합계10개 mock 경계가 기대 결과와 같고 Windows 115 tests 성공·skip 0(17.619초), 문서·101 task·diff 검증 성공이다. 실제 발행은 실행하지 않았다. release merge commit을 위한 push/필수 job/source SHA 검증은 ci-deploy와 T-009/101/302의 구현·수용 기준으로 연결했으며 실제 구현은 NOT_RUN이다.

사용자가 “지금작업 머지 후 대기”로 지시했다. PR #4의 필수 두 재검토·CI와 완료 기록을 마쳐 병합한 뒤 대기하며, 준비만 읽어 둔 T-009는 착수하지 않는다. 소비자 저장소에는 쓰지 않았다.

## 2026-09-07 (Codex, T-015 독립 리뷰 수정)

[PR #4](https://github.com/digitie/kor-travel-common/pull/4) candidate a28c2a7의 CI 34064724584는 성공했지만 독립 리뷰는 A/B 모두 BLOCK이었다. 두 원본을 보존한 뒤 P1 ref 충돌 중복 2건과 P2 세 건을 모두 수용했다([통합 리뷰](reviews/adversarial/2026-09-07-t015.md)). release 태그는 후보에서 분기한 release base의 준비 PR merge commit을 명시하고, 실제 명령·workflow 예외·체크리스트를 정렬했다. T-010a에 후보 생산 선행을 연결하고 0.2 후보 보존 책임을 해당 릴리스 준비 task에 두었다. 과거 release branch의 task 원장은 스냅샷으로 보존하고 현재 main의 원장 commit·evidence로 선행을 확인한다. 실제 발행 뒤 main의 문서 전용 PR에서 완료와 후속 상태를 반영하며 패키지/lock은 가져오지 않는다.

Windows 전체 115 tests 성공·skip 0(14.668초), link·101 task DAG·diff 검증 성공이다. 실제 validator로 과거 branch 보존/현재 main 완료 상태 모델을 대조해 오류 0을 확인했고 release bash 블록은 WSL bash -n을 통과했다. 모델은 실제 task 완료·발행이 아니다. 두 post-fix 리뷰 전이며 패키지·소비자·실제 태그/발행은 NOT_RUN이다. 소비자 저장소에 쓰지 않았다.

## 2026-09-07 (Codex, T-015 미게시·common 구현 선행 정리)

PR #3은 closure ad00caa의 CI 34064140128 성공 후 659aa6d로 squash merge했고 source tree 동일성을 확인했다. 두 T-005 리뷰 worktree를 clean 상태에서 제거·prune했다. T-015에서는 사용자 npm/PyPI 미게시와 common만 구현 범위를 ADR-014로 반영하고 계정 확보 조건을 철회했다. 실제 소비자 dispatch(T-010a)와 세 패키지 0.1 후보 보존 task를 분리했으며 정식 릴리스·채택·권리 gate를 유지했다. 검증한 이전 후보를 원격 불변 ref·digest로 보존하고 다음 minor를 개발 버전으로 전환한 뒤 구현한다. 외부 릴리스는 후보에서 분기한 release branch의 PR로 준비한다.

문서 242개·1991 target, task 101개 검사가 오류 0이다. Windows Python 3.14.3 전체 115 tests 성공·skip 0, 버전 자체 검사 성공, diff 공백 검사 성공이다. 외부 노드를 제외한 DAG 도달성 검사에서 common UI/Python 구현 경로는 열리고 외부 dispatch·정식 릴리스·미래 재평가는 대기를 유지했다. source·workflow·registry 수치는 바꾸지 않았다. 패키지 build·실제 후보 보존·소비자 실행은 NOT_RUN(각 후속 task). 같은 후보의 독립 두 리뷰와 CI는 commit 후 수행하며 완료 전이다.

## 2026-09-07 (Codex, T-005 최종 리뷰·완료 기록)

f050997에서 A/B 두 원본이 독립 확정된 뒤 교차 비교했다. 최종 PASS/PASS, 최초 9개 ID 모두 FIXED이며 새 finding은 없다([최종 리뷰](reviews/adversarial/2026-09-07-t005-post-fix.md)). A는 Windows/WSL 115 tests와 환경당 공격 CLI 30개, B는 Windows 115 tests·판정/모드 30조합을 실행했다. 7곳 고정 입력 48파일·306행 전체 재현과 새 digest를 확인했으며 report의 102개 위반을 정상으로 세지 않았다. candidate CI 34063775506도 성공했다. T-005를 완료 원장으로 옮기고 T-005a/b·T-011을 READY로 바꾼다. 완료 기록의 CI를 확인한 뒤 PR #3을 병합한다. 다음은 사용자 지시의 npm/PyPI 미게시·common 구현 선행 정리다. 소비자 저장소는 수정하지 않았다.

## 2026-09-07 (Codex, T-005 독립 리뷰 수정)

두 원본 확정 후 9개 ID를 모두 수용했다([통합](reviews/adversarial/2026-09-07-t005.md)). 미해석 차단 버전 두 finding은 같은 원인이나 원 ID/심각도를 유지했다. 전이 링크·URL/branch·npm 이름·런타임 문법·build metadata·차단 범위·예외 공백을 고쳤다. 회귀 8개를 먼저 추가해 20 실패를 확인했고 수정 후 Windows 3.14.3·WSL 3.11.15에서 전체 115 tests 성공·skip 0이다. 같은 7개 고정 입력 48파일과 report 306행이 양 OS에서 원본과 같았다. 새 검사기 digest는 별도 post-fix evidence에 남기고 최초 원본을 덮어쓰지 않았다. 독립 재확인 전 T-005를 완료하거나 merge하지 않는다.

## 2026-09-07 (Codex, 병합·배포 채널 사용자 지시)

사용자가 완료 PR의 병합을 요구해 PR #1을 d4a992a, PR #2를 a3a8444로 squash merge했다. PR #2는 main 위로 재정렬한 7a1aee7이 기존 검토 트리 219e44d와 완전히 같음을 `git diff --exit-code`로 확인했고 [재정렬 CI](https://github.com/digitie/kor-travel-common/actions/runs/34063209673)도 성공했다. PR #3은 main 위의 3bec3eb로 재정렬했으며 최초 리뷰 후보 409b95c와 트리가 동일하다. 리뷰 격리 기준은 원래 commit을 유지했다.

사용자는 npm·PyPI에 게시하지 않는다고 확정했다. GitHub Release·고정 태그 채널과 빌드/설치 검증을 유지하고 불필요한 계정·게시 선행 및 common 구현을 외부 릴리스에 묶은 순서를 후속 계획 task에서 정리한다. 다른 저장소에 쓰지 않는 범위는 유지한다.

T-005 사후 재현: WSL uv Python 3.11.15 전체 107 tests 성공·skip 0이며 7개 report 306행과 48개 입력 digest가 Windows와 동일했다. 소비자 상태 사후 읽기에서는 airport의 HEAD 변경·dirty 6개가 관찰됐다. 이 작업은 소비자 저장소에 쓰지 않았고 bb47f107 고정 object 입력을 유지했다. 나머지 6곳은 시작 SHA와 같고 clean이었다.

## 2026-09-07 (Codex, T-005 버전 검사 구현 후보)

T-003 완료 commit 219e44d에서 `codex/t005-version-registry`를 분기했다. 회귀 7개에서 24 실패를 먼저 재현했고 strict 중첩 정책·역전 범위·만료·prerelease·optional/hoist·전이·shrinkwrap 처리를 보완했다. 코드 변경 후 Windows·WSL 전체 107 tests 성공·skip 0. [고정 입력 evidence](evidence/t005/README.md)는 7개 소비자 306개 판정과 입력 digest를 보존한다. 입력 원문은 common의 무시된 임시 위치에만 두고 소비자 저장소에는 쓰지 않았다. report exit 0을 정책 준수로 세지 않았고 `enforce`·`clean_runs`와 12개 예외 값/기한은 유지했다. 정본 간 충돌은 task를 versions 정책 §7에 맞춰 해소했다. CodeGraph는 기존 미초기화 상태이므로 rg·직접 코드·고장 주입으로 확인했다.

## 2026-09-07 (Codex, T-003 완료)

a2c1891에서 A/B 모두 PASS, 최초 6 finding 전부 FIXED다([최종 판정](reviews/adversarial/2026-09-07-t003-post-fix-02.md)). Python 3.11.15에서도 실제 100 tests·SPDX를 확인했고 [CI](https://github.com/digitie/kor-travel-common/actions/runs/34062228366)도 성공했다. T-003을 완료 원장으로 옮기고 그 선행이 닫힌 T-009·T-101·T-107·T-302를 READY로 표시했다. 완료 7개·열린 89개, 다음은 T-005다. 상태 이동은 완료 evidence의 기록이며 수용 기준·규칙·릴리스 gate를 변경하지 않았다.

## 2026-09-07 (Codex, T-003 확장자 별칭 보완)

951b443 재검토에서 B PASS, A는 기존 경로 별칭 finding의 확장자 변형을 OPEN으로 유지했다. 추가 음성/양성 시험을 먼저 실행해 실패 3개를 확인했고 확장자·주석 판별과 editorconfig·Windows 끝 공백/점 경계를 보완했다. Windows Python 3.14.3·WSL Python 3.14.4 모두 전체 100 tests 성공·skip 0, SPDX 13개·문서 222개/1869 target·task 96개 오류 0이다. 새 review 기록 추가 후 문서 검증은 commit 전에 다시 실행한다.

사용자가 모든 라이브러리를 GPLv3로 변경할 예정이라고 알렸다. 이 미래 방향과 고정 원천의 현재 선언을 구분하며, common은 현재 GPL-3.0-or-later를 유지한다. -only/or-later 표기는 별도 확인 질문을 전달했다. 다른 저장소는 수정하지 않았고 원문 사본·소비자 gate도 자동 변경하지 않았다.

## 2026-09-07 (Codex, T-003 독립 리뷰 수정)

017fef1의 두 원본을 확정한 뒤 6 finding을 모두 수용했다([통합 리뷰](reviews/adversarial/2026-09-07-t003.md)). 경로 별칭·qualified geo·PV 행 공백 우회를 회귀 시험으로 고정했다. canview 원본 재대조로 제목 검사는 기존 기능임을 확인해 수정 고지를 바로잡았다. 템플릿의 고지·PV 사본·라이선스 동반 목적지를 명시했다.

Windows·WSL 전체 98 tests 성공·skip 0, SPDX 13개 오류 0. 격리 전달 fixture는 설정 6개와 고지·PV·원문 사본을 확인했다. 제품·소비자 gate와 T-009 CI 확장은 미실행이며 리뷰 수정 candidate를 다시 commit·push한 뒤 동일 두 reviewer가 재확인한다. T-003을 닫기 전 다음 task 구현은 시작하지 않는다.

## 2026-09-07 (Codex, T-003 고지·SPDX 구현 후보)

PR #1의 b36c99fb6c7f4df2a27364842ee197fc947e461e에서 `codex/t003-license-provenance`를 분기했다. PR #1은 merge하지 않고 이 branch의 base로 유지한다. 사용자 요청에 따라 T-003 → T-005 → T-009 순서로 진행한다.

원문 확보 결과·94개 회귀 시험·SPDX 13개·문서/DAG·수정한 초기 시험 실패는 [T-003 evidence](tasks/T-003-notices-provenance-spdx.md#evidence)에 있다. 초안의 geo 설정 출처 누락을 실제 Git object 대조로 찾아 PV-007~012와 GPL-3.0-only 고지로 보완했다. 새 소비자 제품 코드를 복사하거나 소비 저장소를 수정하지 않았다. CodeGraph의 기존 미초기화 상태 대신 코드 읽기·rg·고장 주입 시험으로 검증했다. 두 독립 reviewer는 같은 commit의 별도 detached worktree에서 검사한다.

## 2026-09-06 (Codex, T-013 종료 대조의 숨은 선행 정정)

8fb1334에서 완료 6개·인계·draft PR/리모트 SHA·CI run 34025999506은 일치했다. coordinator가 T-009의 미구현 SPDX 도구 의존을 추가 질문했고 두 reviewer가 같은 원인을 A-P1-06/B-P2-10으로 독립 확인했다. 심각도는 원본 그대로 보존하며 통합 차단은 높은 P1을 따른다. T-009 상세/원장에 T-003 선행을 넣고 BLOCKED로 되돌렸다. T-005 전체 DONE은 기술적 필수와 구분하고 기본 실행 대기열의 T-003 → T-005 → T-009는 유지한다.

후속 에이전트가 T-009를 직접 지정받아 backlog를 읽지 않아도 필수 도구 선행을 알 수 있게 했다. 코드·CI는 불변이며 새 문서·DAG·공백 검사와 같은 두 reviewer의 수정 기준선 재검토로 닫는다. 과거 종료 원본은 [종료 판정](reviews/adversarial/2026-09-06-phase0-closure.md)에 보존한다.

## 2026-09-06 (Codex, T-013 문서 task 종료·순차 인계)

5670642에서 두 reviewer가 모두 PASS이며 최초 14건과 후속 B-P2-09까지 FIXED를 확인했다([세 번째 통합 판정](reviews/adversarial/2026-09-06-phase0-post-fix-03.md)). T-001·T-002·T-004·T-007·T-008·T-013의 실제 evidence를 연결하고 상세 H1/상태와 완료 원장 제목을 동기화했다. 총 96개 중 완료 6개·열린 90개이며 다음은 T-003 READY, 이후 T-005·T-009다. 개별 규칙 확정과 SPDX/라이선스 원문·소비자 보고·실물 구현은 완료하지 않았다.

정본 서두의 리뷰 전/IN_PROGRESS를 문서 초기판 완료 범위와 맞추고 패키지 실물 대조·소비자 첫 적용의 초안 상태는 유지했다. 기존 원본·조사 스냅샷·소비자 checkout을 보존했다. 이번 종료 delta도 별도 immutable 기준선으로 같은 두 reviewer에게 제출하며 최종 CI·리모트 SHA·판정은 [리뷰 색인](reviews/README.md)과 draft PR #1에 연결한다. 이번 작업은 PR merge·릴리스를 포함하지 않는다.

## 2026-09-06 (Codex, T-013 두 번째 재검토·종료 기준 대조)

84759b6 CI run 34025270597 성공. 두 번째 post-fix에서 원 14 finding은 모두 FIXED지만 B가 T-005b의 빈 입력 성공 지침을 새 P2(B-P2-09)로 기록했다. 유효 선언과 lock 부재 fixture의 NO_LOCK/report 결과를 입력 자체가 없는 exit 2 음성 사례와 분리했다. 도구 코드는 바꾸지 않았다. 원본과 disposition은 [두 번째 통합 판정](reviews/adversarial/2026-09-06-phase0-post-fix-02.md)에 보존한다.

종료 기준 대조로 resume 5절·다음 작업 3불릿, 소비자 7곳 조사 §8·§9 링크 14개, maintenance의 버전 정본(versions.json) 안내를 정정했다. ADR 13편 H1/색인 상태·다음 번호 014·decisions.md 부재와 CLAUDE 32줄을 직접 검사했다. 새 문서 검사 201개·1734 target 오류 0, 96 task/DAG 오류 0, diff 공백 오류 0. 코드 회귀는 같은 84759b6의 Windows·WSL 67 tests·skip 0을 재사용한다. 종료 상태는 두 reviewer의 새 기준선 확인 뒤 이동한다.

## 2026-09-06 — T-013 post-fix 잔여와 인계 정합

12fb3a8 CI run 34024615020이 통과했다. A 재검토는 원 6건 중 5건 FIXED, Python 선언 fragment의 A-P1-05 OPEN으로 BLOCK이었다. 추가 CLI 회귀는 수정 전 24 tests 중 3 subtest 실패, 문맥별 ref 해석 후 전체 67 tests 성공·skip 0이다. npm 선언은 fragment, Python 선언은 path의 @rev, uv git lock source는 resolved 전체 SHA로 구분했다. 공식 문서·로컬 pip 재현 근거는 [인계 재확인](plan/handoff-verification.md)에 연결했다.

인계 대조에서 canview A 49개·R 77개가 원본 ID와 빠짐없이 대응하고 CLAUDE 포인터는 32줄임을 확인했다. ADR 13편 H1·상태/색인을 일치시켰다. 생성된 파일의 예정 상태를 정정하고 test_plan_validation의 추가 시험·출처 헤더를 PROVENANCE에 반영했다. 미완료 규칙 task를 READY/BLOCKED와 잔여 evidence로 되돌렸으며 개별 규칙 확정·도구 실행을 수행 완료로 세지 않았다. 다음 재검토는 이 정정까지 포함한 immutable commit으로 진행한다.

## 2026-09-06 — T-013 독립 리뷰 finding 정정

원본 후보 d3712a8을 리뷰어 A(도구·CI)와 B(계획·계약)가 격리 checkout에서 독립 검토했고 모두 BLOCK이었다. A의 5개 P1 음성 사례를 재현한 최초 회귀 실행은 22 tests 중 11 subtest 실패였으며 구현 수정 후 전체 65 tests가 Windows에서 통과했다(skip 0). B의 L6 결정/적용 역전, pinvi UI 0.1/0.2 순환, 다음 minor 코드 혼입, Python 0.2 릴리스 누락, 승인 전 스모크, useRender peer 누락을 ADR-013·선행 DAG·T-311/T-422a/T-422b로 정정했다. 공개 Python facade와 tokens 호환 minor도 명시했다. 원본 보고서는 수정하지 않고 evidence에 보존한다.

추가 직접 대조: T-432가 0.1에 없는 Button을 import하던 범위를 소형 공개 부품으로 제한했고, 아직 없는 T-211 검사기는 수동 shim/patch evidence로 분리했다. T-003의 고정 항목 수·존재 미확인 cva NOTICE 요구를 실제 고정 upstream 파일 대조로 바꿨다. 라이선스 원문 확보·소비자 7곳 버전 보고·패키지 구현은 후속 task이며 수행 완료로 집계하지 않았다.

## 2026-09-06 (Codex, T-013 인수·계획 원장·CI 재현)

PR #1 `09104ed`와 미커밋 초안을 실제 파일로 대조했다. 착수 검증은 링크 33건 오류·원장 누락 등 plan 94건 오류·unittest 57건 성공이었다. `d3712a8`에 로컬 초안과 T-013·93개 원장·통합 계획을 통합해 같은 draft PR에 push했다. 소비자 저장소를 수정하지 않았다.

- Windows에서는 통과했던 link validator가 [CI run 34023326750](https://github.com/digitie/kor-travel-common/actions/runs/34023326750)에서 `docs/survey/cross/backend.md`의 inline code를 링크로 오인했다. code span 제외와 회귀 2건을 추가했다. 조사 본문은 보존했다.
- `python3 -B -X utf8 tools/validate_document_links.py`, `tools/validate_plan.py`, `-m unittest discover -s tests -p "test_*.py"`: Windows Python 3.14.3과 WSL에서 오류 0·59 tests OK·skip 0. `git diff --check` 통과, 추적 파일 `i/crlf`·`i/mixed` 없음. Windows 명령 치환은 [개발 환경](dev-environment.md) §5를 적용했다.
- CodeGraph context 호출은 미초기화 오류로 실패했다. `rg`·직접 코드 읽기·회귀 테스트로 대체했다.
- 재확인(2026-09-06): 공식 [Next 메타데이터](https://registry.npmjs.org/next/16.3.4), [React 메타데이터](https://registry.npmjs.org/react/19.2.8), [TypeScript 메타데이터](https://registry.npmjs.org/typescript/7.0.2)에서 초안의 해당 버전 존재를 확인했다. 이 확인은 전체 버전 레지스트리·소비자 설치 검증이 아니며 T-005 잔여는 유지한다.
- 직접 읽은 소비자 HEAD·manifest: map `c494e227e010565be295de3f9670b2f7c8c20944` clean, weather `6003da995fa4b35799f9dadc406c6ba2878bfbae` clean, geo `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` clean. airport 로컬은 조사 이후 `2e114b0a0530b32b72cca035ad0366ddb93c6cd2`로 진행했고 dirty 4건이 있어 보존했다. 기존 WIP의 현재 병합·CI evidence는 T-430에서 다시 대조한다. 선언값을 설치본으로 취급하지 않았다.
- 두 reviewer는 `d3712a8` detached worktree에서 동일 manifest로 검토 중이다. 원본 확정 전 상대 finding을 공유하지 않는다. 패키지·소비자 빌드·e2e는 NOT_RUN(이번 범위에 실물·소비자 변경 없음).

Git Bash에서 동일. 다음은 reviewer 원본 보존·finding 수정·post-fix 재검토·최종 인계다.

## 2026-09-06 (claude, 저장소 부트스트랩·조사·설계·계획)

기준선 `b92fabeb1c96a11c1fc9507d93271c1ebeee09b0`(Initial commit, 추적 파일 `LICENSE` 1개)에서 브랜치 `feat/bootstrap-survey-and-integration-plan`을 만들어 작업했다. 사용자 dirty 변경은 없었다. 환경은 Windows 11(Git Bash, Tier 2), Python 3.14.3(Windows), 원격 `origin = https://github.com/digitie/kor-travel-common.git`이다. CodeGraph MCP는 연결에 실패해 사용하지 않았고 `rg`·직접 읽기·validator로 대체했다.

**작업**

- canview(`F:/dev/canview` `1f93b8a`, 읽기 전용) 구조를 대조해 scaffold를 만들었다: `tools/validate_plan.py`·`tools/validate_document_links.py`(대상 경로·절대 링크 오류·산문 오탐 제외로 재작성)·`tests/test_plan_validation.py`·`tests/test_document_links.py`(신규 5건), `docs/tasks-rule.md`(common ID 대역·5열 문법 명문화), `docs/tasks-done.md`, `docs/tasks/README.md`, `docs/runbooks/{README,documentation-maintenance,agent-failure-patterns}.md`, `docs/reviews/README.md`, `docs/reviews/adversarial/TEMPLATE.md`(diff 0), `.gitignore`·`.gitattributes`·`.editorconfig`·`.github/workflows/docs.yml`. 출처는 `PROVENANCE.md`에 기록했다.
- 조사 워크플로: 7개 소비 저장소를 기준 커밋 단위로 고정해 인벤토리 7편 + 횡단 비교 10편 + README·공통화 매트릭스를 `docs/survey/`에 작성했다(서브에이전트 병렬). 17개 산출물 중 14개는 파일이 완결된 상태로 세션 한도(스키마 응답만 실패)에 걸렸고, 완결 여부를 마지막 절로 확인한 뒤 재실행하지 않았다. 나머지 3개는 미완결이어서 해당 에이전트만 다시 실행해 완결했다. 문서 간 불일치 19건은 `docs/survey/README.md` §6.2에 재확인 값과 함께 남겼다.
- 설계 판정: coordinator 초안 레지스터 + 독립 설계안 2(risk-first·velocity-first) + 판정 3(fact-consistency·migration-feasibility·directive-fidelity)을 실행하고 원본을 `docs/plan/design-panel/`(7파일)에 보존했다. 합의 문안을 채택해 `docs/plan/design-brief.md`(결정 D-01~D-33, 열린 결정 O-1~O-25, 파일 지도, ADR 12, task 92)를 확정했다.
- `09104ed0fa7f8564936fbbc3b9c17057f86d3e7c` "docs: bootstrap kor-travel-common with survey, design brief, validators"(2026-09-06 17:01 KST)를 커밋·push하고 [Draft PR #1](https://github.com/digitie/kor-travel-common/pull/1)을 열었다(base `main`).
- Phase 0 문서군(entry·runbooks·architecture·standards-fe·standards-be·versions-conventions·task 5·ledger)을 파일 지도의 소유자별로 병렬 작성했다. 이 항목 작성 시점에는 미커밋이며 상호 링크는 파일 지도 경로를 따른다.

**결정**: 브리프 D-01~D-33 채택(canview 계층·5열 원장·`decisions.md` 미보유·저장소 상대 링크만·Python 도구·GPL-3.0-or-later·tarball 배포·SemVer 0.x·`--kt-*`). 열린 결정 O-1~O-25는 사용자 확인 전까지 기본값으로 진행하고 문서에는 "열림(사용자 확인 필요)"로 적는다. 사용자 지시 완화로 보일 수 있는 항목은 pinvi mobile Tailwind 3 예외(O-8)뿐이며 "승인 대기"로만 적었다.

**검증(작성자 실제 실행, `09104ed` 기준)**

| 명령/환경 | 결과 |
|---|---|
| `python -B -X utf8 tools/validate_plan.py` (Windows, Python 3.14.3) | 오류 3: `docs/tasks: 상세 task 파일이 없음`, `docs/tasks.md: 읽기 실패`, `상세 task 수 불일치 (실제 0)` — 원장(ledger) 산출 전이므로 **통과 아님**, 문서군 완성 후 재실행 필요 |
| `python -B -X utf8 tools/validate_document_links.py` | 36 문서·60 local target·오류 19 — 전부 미작성 문서(`agent-workflow.md`·`consumer-adoption.md`·`release.md`·`docs/README.md`·`docs/tasks.md`·`docs/dev-environment.md`·`docs/standards/*`·`docs/architecture/README.md`)를 가리키는 링크. 산문 오탐은 도구 정정 후 0. **통과 아님** |
| `python -B -X utf8 -m unittest discover -s tests -p "test_*.py"` | 40 tests OK(plan validator 35 + link validator 5), 1.3s |
| `git diff --check HEAD~1 HEAD` | trailing whitespace 1건 `docs/plan/design-panel/register-coordinator-draft.md:77`(exit 2) — 판정 원본 파일, 미수정 |
| 조사 워크플로(서브에이전트 17) | 14 완결 + 3 재실행 후 완결 → `docs/survey/` 19파일 |
| 설계 판정 워크플로(설계자 2·판정자 3) | `docs/plan/design-panel/` 7파일 + `docs/plan/design-brief.md` |
| `gh pr create --draft` | PR #1 생성(2026-09-06T08:01:57Z UTC), CI `docs` run `34020728074` `validate-docs` **failure**(위 두 validator 오류와 동일 원인) |

**미실행(NOT_RUN)**: 패키지 빌드·타입 검사(패키지 미존재), `npm pack`·tarball 설치, wheel 빌드·설치, 소비자 빌드(`consumer-smoke`)·e2e, 브라우저·시각 기준선 캡처, `check_versions.py`·`kt_contrast.py`·`ux_lint.py`(미작성), 2인 독립 적대적 리뷰. 어느 것도 통과로 집계하지 않았고 task는 모두 `IN_PROGRESS`/`READY`/`BLOCKED`로 둔다.

**환경·fallback**: Windows에서 작성한 `.py`·`.md`는 `.gitattributes`(`* text=auto eol=lf`)가 add 시 LF로 정규화한다는 전제이며 첫 add에서 `git ls-files --eol`로 확인해야 한다(canview checklist Q6). 조사 대상 저장소와 canview에는 아무 파일도 쓰지 않았고 실행 전후 `git status`로 부산물이 없음을 확인했다(`docs/survey/README.md` §2.3).

**소비 저장소 상태(조사 기준, `docs/survey/README.md` §2.1)**: airport `2bb1111`(clean, WIP `codex/shadcn-ui-foundation` `99b3f98`), concierge `7945305`, docker-manager `862562d`, geo `1d9d74d`, map `c494e227`, weather `6003da9`, pinvi `9af25e5`(shallow clone). 어느 저장소도 수정하지 않았다.

**다음**: [resume](resume.md) "다음 한 작업" — 2인 적대적 리뷰 → task `DONE` → PR #1 본문 갱신·머지.

## 2026-10-05 — geo 운영 대시보드 비교·공용 UI 확장

T-216의 geo 비교 기준과 `dev.3` 수용 기준을 기록했다. 기존 사용자 checkout을 보존하고 별도 branch에서 작업했다. UI 45 tests·타입·빌드·예제 타입 PASS. 리뷰와 소비자 live gate는 진행 중이다.

## 2026-10-05 Geo 채택·최종 코드 검증

[최종 판정](reviews/adversarial/2026-10-05-geo-common.md)에 fixed73e3ff8/Geo4c59efe, 두 독립 최종 PASS, 최초 BLOCK와 전체 수정 원문·SHA256, Python69/UI48·Geo UI231·실제 PostgreSQL17·Linux Chromium/Firefox13항목씩의 증거를 보존했다. 메모리는 유한 page·응답·동시성 구조를 적용했고 운영 RSS 실측은 NOT_RUN이다. 운영 설정/다른 앱 채택은 완료로 세지 않는다. 가이드를 포함한 common PR26·Geo PR570의 최종 checks PASS 후 merge한다.
