# kor-travel-common 완료 task archive

완료·종료 task를 newest-first로 이동해 기록한다. 요약 행의 형식은 [tasks-rule](tasks-rule.md) §4와 같은 5열이며 상세 파일은 `docs/tasks/`에 유지한다.

## 완료 목록

| ID | 상태 | 우선순위 | 작업 | 선행 |
|---|---|---:|---|---|
| [T-514](tasks/T-514-feature-contract.md) | DONE | P1 | Feature와 장소 분류 공용화 (2026-12-22, PR #294) | 없음 |
| [T-330](tasks/T-330-shared-defaults.md) | DONE | P1 | 여섯 소비자의 운영 공통 코드 전환 (2026-12-15, PR #178) | T-324 |
| [T-420](tasks/T-420-pinvi-license-l6.md) | DONE | P0 | pinvi: L6 결정 반영 PR(루트 LICENSE·README/AGENTS 정합·`apps/api` pyproject·maplibre 문서 정정) (2026-12-14, PR #178) | T-020 |
| [T-324](tasks/T-324-ops-console-logs-calls-timeline-screens.md) | DONE | P1 | 운영 콘솔 화면 — 로그·API 호출·요청 타임라인 (2026-12-14, PR #178) | T-320 |
| [T-329](tasks/T-329-ops-log-console.md) | DONE | P3 | 로그 검색과 상세 조회 (2026-12-14, PR #178) | T-328 |
| [T-328](tasks/T-328-ops-console-overview.md) | DONE | P3 | 운영 콘솔 메뉴와 운영 개요 화면 (2026-12-14, PR #178) | T-327 |
| [T-327](tasks/T-327-ops-navigation.md) | DONE | P3 | 운영 콘솔 공용 메뉴 (2026-12-14, PR #178) | T-323 |
| [T-326](tasks/T-326-ops-resource-board.md) | DONE | P3 | 운영 콘솔 호스트·컨테이너·DB 자원 화면 (2026-12-14, PR #178) | T-320, T-323 |
| [T-325](tasks/T-325-ops-failure-store.md) | DONE | P1 | 운영 콘솔 실패·실행·전달 저장소 (2026-12-14, PR #178) | T-320 |
| [T-323](tasks/T-323-ops-console-pipeline-screens.md) | DONE | P1 | 운영 콘솔 화면 — 개요·Dagster 카탈로그·job·실행·실패 알림·스케줄·데이터셋 (2026-12-14, PR #178) | T-320 |
| [T-322](tasks/T-322-ops-console-p0b-store-logs-request-id.md) | DONE | P1 | 운영 콘솔 P0b — 동작 멱등 저장소·로그/요청 로그 표·요청 ID 미들웨어 (2026-12-14, PR #178) | T-320 |
| [T-320](tasks/T-320-ops-console-p0-primitives.md) | DONE | P1 | 운영 콘솔 P0 공용 프리미티브(py `ops` extra·ui `ops` 경로) (2026-12-14, PR #178) | 없음 |
| [T-320a](tasks/T-320a-ui-0.2.10-release-artifacts.md) | DONE | P1 | ui 0.2.10·tokens 0.1.11·toast 0.1.10 발행 산출물 (2026-12-12, PR #119) | 없음 |
| [T-222](tasks/T-222-admin-shell.md) | DONE | P1 | 관리자 셸(모바일 좌측 drawer·한 줄 상단 제목 바)과 ui 0.2.3 (2026-11-19, PR #70) | 없음 |
| [T-417](tasks/T-417-map-guard-ref-toolchain.md) | DONE | P2 | map: guard 검사 코드 ref 갱신과 정확 Node/npm 도구 규칙 이관 (2026-11-18, map PR #1511) | T-416, T-024, T-029 |
| [T-419](tasks/T-419-map-ui-tokens-revendor-on-t025.md) | DONE | P2 | map: T-025 릴리스 당일 ui·tokens 재vendor — 대상 없음, T-417 선행 병합으로 종료 (2026-11-18, map PR #1511) | T-417 |
| [T-416](tasks/T-416-map-exact-node-npm-pin-decision.md) | DONE | P1 | map: 정확 Node/npm 핀 채택 여부 결정 — 채택, Node 26.13.1 (2026-11-17, map PR #1507) | 없음 |
| [T-029](tasks/T-029-node-axis-to-latest-lts.md) | DONE | P2 | 공통 Node 도구 축을 최신 LTS(26.13.1)로 올림 (2026-11-18, PR #65) | T-024 |
| [T-024](tasks/T-024-guard-model-implementation.md) | DONE | P0 | ADR-019가 정한 프론트 guard 모델 구현과 채택 커밋 지정 | T-023 |
| [T-023](tasks/T-023-frontend-guard-release-model-adr.md) | DONE | P0 | 프론트 정책 guard·릴리스 모델 ADR(정책을 읽는 자리와 내장 정책) (2026-11-17, PR #60) | 없음 |
| [T-215](tasks/T-215-shared-login-menu.md) | DONE | P1 | 공용 로그인·탐색 메뉴 구현 (2026-09-29, PR #23) | 없음 |
| [T-010](tasks/T-010-reusable-workflows-stage1.md) | DONE | P1 | 재사용 워크플로 1단계(`versions-check`·`contrast-check`·`docs-check`) + `workflows-selftest` fixture + `consumers.pins.json` + consumer-smoke | T-005, T-009, T-101, T-103 |
| [T-103](tasks/T-103-kt-contrast-ux-lint.md) | DONE | P1 | tools/kt_contrast.py(report·`contrast-baseline.json`) + `tools/ux_lint.py`(금지 7종+window.confirm, 전체 report·diff fail) + 4앱 오버라이드 예제 보고 (2026-09-08, PR #20) | T-101 |
| [T-104](tasks/T-104-design-tokens-standard.md) | DONE | P0 | docs/standards/design-tokens.md 확정(패키지 실물과 대조·규칙 ID TK-n) | T-101 |
| [T-021](tasks/T-021-ktc-ktdm-license-l8.md) | DONE | P1 | ktc·ktdm 라이선스 정렬(L8) 결정 반영: 결정 기록·각 저장소 PR 요청 문서 | 없음 |
| [T-020](tasks/T-020-pinvi-license-l6.md) | DONE | P0 | pinvi 라이선스 결정(L6) 반영: 결정 기록·pinvi PR 요청 문서·common 소비 gate 해제 조건 | 없음 |
| [T-102](tasks/T-102-map-vocabulary-shim.md) | DONE | P0 | 레거시 어휘 별칭 shim `aliases/map-vocabulary.css`(map·weather·geo 공통 이름 → `--kt-*`) + weather `--rail`·font 오버라이드 예제 + 별칭 충돌 검사 스크립트 (2026-09-08, PR #15) | T-101 |
| [T-101](tasks/T-101-tokens-package.md) | DONE | P0 | packages/tokens(tokens.css map 값+.dark·theme.css `kt-`·shadcn.css·base.css·base.scoped.css·dark-class/media.css) + 생성물(tokens.json·tokens.ts·tailwind-preset.cjs; 정본 CSS) + 루트 npm workspace·lock + `npm pack` 설치 스모크 (2026-09-07, PR #12) | T-003, T-004 |
| [T-011](tasks/T-011-consumer-manifest-schema.md) | DONE | P1 | 소비자 매니페스트 스키마 `consumer-manifest.v1` + `tools/validate_manifest.py` + 7 소비자 초기 매니페스트 초안 | T-005, T-016 |
| [T-016](tasks/T-016-common-shared-systems-scope.md) | DONE | P0 | 공용 시스템 범위 재정의와 전체 계획 동기화 (2026-09-07, PR #9) | 없음 |
| [T-005c](tasks/T-005c-workflow-static-report.md) | DONE | P2 | workflow 고정 참조·CI Node 선언의 정적 보고 (2026-09-07, PR #8) | T-005, T-009 |
| [T-005b](tasks/T-005b-check-versions-poetry-requirements.md) | DONE | P2 | check_versions: `poetry.lock`·`requirements.txt` 파서 + `NO_LOCK` 보고 | T-005 |
| [T-005a](tasks/T-005a-check-versions-uv-lock.md) | DONE | P1 | check_versions: `uv.lock` 파서 | T-005 |
| [T-009](tasks/T-009-ci-hardening.md) | DONE | P1 | common CI 하드닝(permissions·concurrency·timeout·ubuntu-24.04·액션 SHA 핀)·`tools` windows 매트릭스·`secret-scan`·`check-versions(report)` job·branch protection 문서·redaction guard (2026-09-07, PR #5) | T-002, T-003 |
| [T-015](tasks/T-015-common-delivery-plan.md) | DONE | P0 | npm·PyPI 미게시와 common 구현·외부 릴리스 선행 분리 (2026-09-07, PR #4) | T-005 |
| [T-006](tasks/T-006-npm-scope-pypi-name.md) | DONE | P1 | 공개 registry 이름 확보 철회와 패키지 식별자 확정 (2026-09-07, PR #4) | T-015 |
| [T-005](tasks/T-005-versions-registry.md) | DONE | P0 | versions.json v1 + `tools/check_versions.py`(npm lock v3·report·판정 어휘) + `docs/standards/versions.md` + 7 소비자 현재값·예외 등록 (2026-09-07, PR #3) | 없음 |
| [T-003](tasks/T-003-notices-provenance-spdx.md) | DONE | P0 | 고지·출처 파일(NOTICE·THIRD_PARTY_NOTICES·LICENSES/·PROVENANCE·CONTRIBUTING)·SPDX 헤더 규약·tools/check_spdx.py (2026-09-07, PR #2) | 없음 |
| [T-013](tasks/T-013-plan-handoff-closure.md) | DONE | P0 | PR #1·로컬 초안 통합과 순차 실행 계획·인계 마무리 (2026-09-06, PR #1) | 없음 |
| [T-008](tasks/T-008-architecture-docs.md) | DONE | P0 | docs/architecture/*(README·packages·style-delivery·consumers·adoption-readiness)·`docs/integration-map.md` 초기판 (2026-09-06, PR #1) | 없음 |
| [T-007](tasks/T-007-runbooks-conventions-templates.md) | DONE | P0 | runbook 본문(agent-workflow·consumer-adoption·release)·`docs/standards/agent-conventions.md`·templates/ (2026-09-06, PR #1) | 없음 |
| [T-004](tasks/T-004-adr-index.md) | DONE | P0 | ADR-001~012 + `docs/adr/README.md` 단일 색인 (2026-09-06, PR #1) | 없음 |
| [T-002](tasks/T-002-doc-validators.md) | DONE | P0 | 문서 검증 도구 정정(절대 링크 금지·산문 오탐·Windows 동작·LF)·validator 회귀 테스트·docs.yml 정비 (2026-09-06, PR #1) | 없음 |
| [T-001](tasks/T-001-entry-docs.md) | DONE | P0 | 진입 문서·문서 지도·canview 대조표(AGENTS·CLAUDE·SKILL·README·docs/README·dev-environment·canview-checklist·PR 템플릿) (2026-09-06, PR #1) | 없음 |
