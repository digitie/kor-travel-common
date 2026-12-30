# 열린 task 원장

이 원장은 열린 task의 요약과 선행 관계를 관리한다. 수용 기준과 검증 기록은 상세 파일, 바로 다음에 할 일은 [resume](resume.md)이 정본이다. 작성 문법은 [task 규칙](tasks-rule.md)을 따른다.

총 190개의 상세 작업이 있다. 완료하거나 종료한 182개는 [완료 원장](tasks-done.md)에 있고 열린 8개는 아래 표에 있다.

2026-12-25에 열린 할 일 전부를 공용 코드와 여덟 앱의 main에 대조했다. 끝났거나 다른 방법으로 대신한 99개를 닫았고, 까닭은 각 상세 파일의 "종료" 절에 적었다.

## 버전 묶음

배포를 마친 버전과 지금 채택할 버전이다. 1.14.0과 1.16.0의 할 일은 [T-533](tasks/T-533-next-ui-py.md)에, 그다음 버전의 할 일은 [T-534](tasks/T-534-next-ui-py.md)에 있다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-527](tasks/T-527-overlap-forecast.md) | IN_PROGRESS | P2 | 겹침 예상을 실제에 가깝게 하기 | 없음 |
| [T-533](tasks/T-533-next-ui-py.md) | IN_PROGRESS | P2 | UI 1.14와 Python 1.16 | 없음 |

## 앱 채택과 운영 확인이 남은 것

공용 코드는 있고 앱의 채택이나 배포 뒤 확인이 남았다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-319](tasks/T-319-dagster-recovery.md) | IN_PROGRESS | P1 | Dagster 실행 복구 프리미티브 | 없음 |
| [T-512](tasks/T-512-admin-settings-unification.md) | IN_PROGRESS | P2 | 관리자 설정·점검·파일 관리와 공통 메뉴 | 없음 |
| [T-520](tasks/T-520-provider-key-store.md) | IN_PROGRESS | P2 | 관리 화면에서 바꾸는 외부 API 키의 암호화 저장 공용화 | 없음 |
| [T-521](tasks/T-521-collection-schedule-spread.md) | IN_PROGRESS | P2 | 정기 수집·정리 작업의 간격과 시각 조정 | 없음 |
| [T-522](tasks/T-522-schedule-settings.md) | IN_PROGRESS | P3 | 관리 화면에서 Dagster 수집 주기 바꾸기 | 없음 |
| [T-524](tasks/T-524-service-tokens.md) | IN_PROGRESS | P2 | 서버끼리의 키와 외부에 발급하는 키의 확인 공용화 | 없음 |

## 공용화와 자동 검증

선행은 모두 끝났다. 순서는 P1부터이고 같은 순위는 번호 순이다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
