# 열린 task 원장

이 원장은 열린 task의 요약과 선행 관계를 관리한다. 수용 기준과 검증 기록은 상세 파일, 바로 다음에 할 일은 [resume](resume.md)이 정본이다. 작성 문법은 [task 규칙](tasks-rule.md)을 따른다.

총 190개의 상세 작업이 있다. 완료하거나 종료한 146개는 [완료 원장](tasks-done.md)에 있고 열린 44개는 아래 표에 있다.

2026-12-25에 열린 할 일 전부를 공용 코드와 여덟 앱의 main에 대조했다. 끝났거나 다른 방법으로 대신한 99개를 닫았고, 까닭은 각 상세 파일의 "종료" 절에 적었다.

## 버전 묶음

배포를 마친 버전과 지금 채택할 버전이다. 1.14.0과 1.16.0의 할 일은 [T-533](tasks/T-533-next-ui-py.md)에, 그다음 버전의 할 일은 [T-534](tasks/T-534-next-ui-py.md)에 있다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-526](tasks/T-526-ui-1-11-py-1-13.md) | IN_PROGRESS | P2 | UI 1.11과 Python 1.13 | 없음 |
| [T-527](tasks/T-527-overlap-forecast.md) | IN_PROGRESS | P2 | 겹침 예상을 실제에 가깝게 하기 | 없음 |
| [T-528](tasks/T-528-sensor-collections.md) | IN_PROGRESS | P2 | 감지기로 도는 수집을 수집 화면에 보이기 | 없음 |
| [T-530](tasks/T-530-admin-login-rail-tone.md) | IN_PROGRESS | P2 | 관리자 로그인의 색을 메뉴 색과 맞추기 | T-511 |
| [T-532](tasks/T-532-ui-1-13-py-1-15.md) | IN_PROGRESS | P2 | UI 1.13과 Python 1.15 | 없음 |
| [T-533](tasks/T-533-next-ui-py.md) | IN_PROGRESS | P2 | UI 1.14와 Python 1.16 | 없음 |
| [T-534](tasks/T-534-next-ui-py.md) | IN_PROGRESS | P2 | UI 1.15와 Python 1.17 | 없음 |
| [T-535](tasks/T-535-next-ui.md) | IN_PROGRESS | P2 | UI 1.16 | 없음 |
| [T-536](tasks/T-536-shared-contracts.md) | IN_PROGRESS | P1 | 공개 장소 정보와 화면·운영 도구 공용화 | 없음 |

## 앱 채택과 운영 확인이 남은 것

공용 코드는 있고 앱의 채택이나 배포 뒤 확인이 남았다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-218](tasks/T-218-radix-library-unification.md) | IN_PROGRESS | P1 | Radix 공통 UI와 소비 앱 의존성 일치 | 없음 |
| [T-225](tasks/T-225-ui-admin-roles-issue-reporter.md) | IN_PROGRESS | P2 | 관리 셸 역할 형식 오류 보고기 공용화 | 없음 |
| [T-226](tasks/T-226-map-basemap-outage-notice.md) | IN_PROGRESS | P2 | 바탕지도 타일 장애 안내와 복구 | 없음 |
| [T-227](tasks/T-227-back-dismiss-detail-sheet.md) | IN_PROGRESS | P1 | 뒤로 가기로 창 닫기와 지도 상세 틀 | 없음 |
| [T-319](tasks/T-319-dagster-recovery.md) | IN_PROGRESS | P1 | Dagster 실행 복구 프리미티브 | 없음 |
| [T-486b](tasks/T-486b-ktdm-shared-dagster-per-job-limit.md) | BLOCKED | P2 | ktdm: 공용 Dagster instance의 job별 한도와 run_retries 결정 자료와 구현 | 없음 |
| [T-506](tasks/T-506-quarterly-drift-audit.md) | BLOCKED | P2 | 분기별 cross-repo drift 감사 runbook + 첫 실행 + 조사 기준 커밋 갱신 절 | T-012 |
| [T-509](tasks/T-509-prometheus-alerts-map-transport-concierge.md) | IN_PROGRESS | P2 | Map·transport·concierge Prometheus 경보 — common 공용 도구와 앱별 인계 | 없음 |
| [T-510](tasks/T-510-container-base-image-uniformity.md) | IN_PROGRESS | P3 | 전 프로젝트 컨테이너 베이스 이미지 통일 권장안 — 조사·권장·도입 순서 | 없음 |
| [T-511](tasks/T-511-admin-rail-tone-identity-contrast.md) | IN_PROGRESS | P3 | 관리 메뉴의 서비스별 색과 대비 | 없음 |
| [T-512](tasks/T-512-admin-settings-unification.md) | IN_PROGRESS | P2 | 관리자 설정·점검·파일 관리와 공통 메뉴 | 없음 |
| [T-513](tasks/T-513-consumer-followups.md) | IN_PROGRESS | P1 | 소비자 적용 후속과 차기 패치 검증 | 없음 |
| [T-515](tasks/T-515-forest-consumer.md) | IN_PROGRESS | P2 | kor-travel-forest를 공통 소비자로 등록 | 없음 |
| [T-517](tasks/T-517-admin-port-access.md) | IN_PROGRESS | P2 | 관리 화면의 접속자 주소 설정과 로그인 실패 제한 통일 | 없음 |
| [T-518](tasks/T-518-ci-speed-and-uniformity.md) | IN_PROGRESS | P2 | 프로젝트별 CI 대기 시간 줄이기와 구성 통일 | 없음 |
| [T-519](tasks/T-519-python-314.md) | IN_PROGRESS | P2 | 전 프로젝트 Python 3.14 이전 | 없음 |
| [T-520](tasks/T-520-provider-key-store.md) | IN_PROGRESS | P2 | 관리 화면에서 바꾸는 외부 API 키의 암호화 저장 공용화 | 없음 |
| [T-521](tasks/T-521-collection-schedule-spread.md) | IN_PROGRESS | P2 | 정기 수집·정리 작업의 간격과 시각 조정 | 없음 |
| [T-522](tasks/T-522-schedule-settings.md) | IN_PROGRESS | P3 | 관리 화면에서 Dagster 수집 주기 바꾸기 | 없음 |
| [T-523](tasks/T-523-admin-accounts.md) | IN_PROGRESS | P1 | 관리자 계정 여러 개와 계정 관리 화면 | T-224 |
| [T-524](tasks/T-524-service-tokens.md) | IN_PROGRESS | P2 | 서버끼리의 키와 외부에 발급하는 키의 확인 공용화 | 없음 |

## 공용화와 자동 검증

선행은 모두 끝났다. 순서는 P1부터이고 같은 순위는 번호 순이다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-025](tasks/T-025-decouple-embedded-policy.md) | IN_PROGRESS | P1 | 내장 정책을 패키지 자기 것으로 줄이고 ui·tokens·toast 릴리스 | T-023, T-024 |
| [T-108](tasks/T-108-playwright-baseline.md) | IN_PROGRESS | P1 | templates/playwright.baseline.ts(6폭 스크린샷) + 기준선 캡처 절차(consumer-adoption 절) | 없음 |
| [T-012](tasks/T-012-collect-manifests.md) | IN_PROGRESS | P2 | tools/collect_manifests.py → `docs/integration-map.md` 생성 + `docs/architecture/adoption-readiness.md` gate 표 갱신 | T-010, T-011 |
| [T-502](tasks/T-502-gate-promotion-enforce-fail.md) | IN_PROGRESS | P2 | gate 승격: `check_versions`·`kt_contrast`·`ux_lint`를 소비자별 2회 green 후 `enforce: fail`(common PR) + 승격 절차 runbook | T-403, T-103 |
| [T-314](tasks/T-314-reconciliation-sensor-consumer-cursor.md) | IN_PROGRESS | P3 | 회수 sensor의 선택형 소비자 cursor와 정체 시계 전달 | 없음 |
| [T-418](tasks/T-418-map-ui-reexport-shims.md) | IN_PROGRESS | P3 | map: ui 순수 재수출 shim을 공통 경로 직접 import로 | 없음 |
| [T-437](tasks/T-437-transport-ui-reexport-shims.md) | IN_PROGRESS | P3 | transport-admin: ui 순수 재수출 shim을 공통 경로 직접 import로 | 없음 |
| [T-468](tasks/T-468-weather-ui-reexport-shims.md) | IN_PROGRESS | P3 | weather-admin: ui 순수 재수출 shim을 공통 경로 직접 import로 | 없음 |
| [T-481a](tasks/T-481a-weather-collection-outcome.md) | IN_PROGRESS | P3 | weather-dagster: 로컬 수집 결과 tag 함수를 공통 구현으로 교체 | T-313 |
| [T-482b](tasks/T-482b-transport-retry-sensor-for-jobs.md) | IN_PROGRESS | P3 | transport-dagster: job별 재시도 sensor 3개를 다중 job sensor 1개로 | 없음 |
| [T-505](tasks/T-505-shared-library-marker-palette-request.md) | IN_PROGRESS | P3 | 마커 색(P-01~P-16)의 정본 | 없음 |
| [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md) | IN_PROGRESS | P3 | 재평가: Renovate·Vitest 5·Node 24/26·react-table 9·lucide 1.x·mypy 2·TS 7 → `versions.json` 갱신 | T-005 |
| [T-508](tasks/T-508-deferred-items-reevaluation.md) | IN_PROGRESS | P3 | 보류 항목 재평가(api-client-core·pagination 코덱·VirtualTable 흡수·ConfirmDialog API·토스트·전면 레지스트리) | T-213, T-310 |
| [T-516](tasks/T-516-version-freshness-report.md) | IN_PROGRESS | P3 | 고정한 버전과 최신 버전을 비교하는 읽기 전용 도구 | 없음 |
