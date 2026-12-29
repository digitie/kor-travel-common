# kor-travel-common 에이전트 운영 Runbook

이 디렉터리에는 반복 실행 절차만 둔다. 배포 단위·계약 설계는 [architecture](../architecture/README.md), 공통 규칙은 [standards](../standards/README.md), 작업 정본은 [tasks](../tasks.md)와 `docs/tasks/`, 전체 문서 선택은 [문서 지도](../README.md)를 따른다.

모든 runbook을 작업 시작 때 읽지 않는다. 현재 상황에 해당하는 문서만 연다.

| 문서 | 읽는 시점 | 책임 |
|---|---|---|
| [agent workflow](agent-workflow.md) | branch 생성, 구현 검증, 2인 리뷰, PR, merge를 수행할 때 | branch/worktree, CodeGraph, gate, 독립 적대적 리뷰, 보안 감사, 정리 |
| [documentation maintenance](documentation-maintenance.md) | 문서·ADR·task·review를 만들거나 이동할 때 | 정본 관계, 갱신 조건, 누적 기록, link 검증 |
| [분기별 소비자 감사](quarterly-drift-audit.md) | 분기 마감과 소비자 핀 검토 | 8개 앱의 버전·예외·기준선과 provider 차이 확인, 조사 기준 커밋 기록 |
| [consumer adoption](consumer-adoption.md) | 소비 저장소(kor-travel-*, pinvi)에 common 패키지·규약을 도입하거나 버전을 올릴 때 | 이관 순서, 검증 계층, 되돌리기, 소비자 PR 본문 |
| [branch protection](branch-protection.md) | required check·GitHub ruleset 설정을 검토할 때 | 실제 check 이름·PR 필수·linear history·변경 검증 |
| [CI policy와 gate](ci-gate.md) | 앱의 정책 검사를 한 job으로 묶거나 필수 검사를 `gate`로 옮길 때 | 옮기는 순서, 설정 예, 되돌리기 |
| [release](release.md) | common 패키지·규약 버전을 발행할 때 | 버전 규칙, tarball 검증, 소비자 스모크, 기록 |
| [검사 단계 올리기](gate-promotion.md) | 앱의 의존성 검사를 `report`, `warn`, `fail` 사이에서 바꿀 때 | 올릴 조건, common PR, 앱에서 확인, 되돌리기 |
| [repo tooling](repo-tooling.md) | 소비 저장소의 문서 조각·운영 정보 가림·common 사본 검사를 공용 도구로 바꿀 때 | `fragments.py`·`check_vendored_copies.py`·재사용 workflow 설정과 저장소별 차이 |
| [Dagster 멈추기](dagster-quiesce.md) | 배포하며 앱의 코드 서버를 바꿀 때 | 일정과 감지기를 멈추고 되살리는 순서, 실패했을 때 할 일, 앱에 들이는 방법 |
| [web layer adoption](web-layer-adoption.md) | FastAPI 서비스가 `kortravelcommon.web`(problem·일시 DB 503·시간 상한·입장 제한·보안 헤더·ETag/304·Server-Timing·warmup 등)을 채택할 때 | 모듈별 계약, 앱별 이관 메모, 검증 |
| [provider keys adoption](provider-keys-adoption.md) | 앱의 외부 API 키 저장·화면·교체 코드를 공용으로 바꿀 때 | 표, 저장소, 관리 API, 화면, 암호화 키 교체, 경보, 계약 시험 |
| [api callers](api-callers.md) | API를 부르는 키의 확인을 공용으로 바꾸거나, 키를 바꾸거나, 외부에 발급할 때 | 서버끼리의 키, 용도별 권한, 외부 키의 한도와 사용량, 앱마다 바꿀 곳 |
| [failure patterns](agent-failure-patterns.md) | 실제 실패를 분류하거나 반복을 막을 때 | 환경·패키징·스타일·소비자 통합 실패의 진단과 복구 |

새 반복 절차를 추가할 때 설계 결정이나 일회성 작업 로그를 이 디렉터리에 넣지 않는다. 설계 결정은 ADR, 현재 구조는 architecture, 일회성 결과는 task·review·journal에 둔다.
- [ops-console-codex-handoff.md](ops-console-codex-handoff.md) — 통합 운영 콘솔 Codex 인계(2026-12-12): 저장소별 상태·열린 PR·남은 일·배포·후속 과제
- [codex-handoff-2026-12-26.md](codex-handoff-2026-12-26.md) — UI 1.15.1·Python 1.17.0 채택과 배포의 Codex 인계(2026-12-26): 배포 순서, 이어 갈 PR, 묻고 할 일, 작업 규칙
