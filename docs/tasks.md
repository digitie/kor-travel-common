# 열린 task 원장

이 원장은 열린 task의 요약·선행 관계를 관리한다. 수용 기준·외부 선행·검증·evidence는 상세 파일, 현재 다음 한 작업은 [resume](resume.md), 실행 선택과 단계별 출구는 [통합 계획](plan/integration-plan.md)이 정본이다. 작성 문법은 [task 규칙](tasks-rule.md)을 따른다.

총 185개의 상세 작업이 있다. 완료 44개는 완료 원장에 보존하고 열린 141개는 아래 표에서 관리한다. 패키지 실물·소비자 검증이 필요한 task는 해당 gate를 닫기 전 DONE으로 옮기지 않는다.

## 실행 대기열

T-013 문서·계획 인계를 마쳤다. T-003 고지·SPDX를 완료했다. T-005 버전 검사·고정 보고와 T-005a uv.lock 파서를 완료했다. T-005b Poetry·requirements 파서와 `NO_LOCK`·`BLOCKED` 보고를 완료했다. T-015와 T-006의 범위 변경 기록을 마쳤다. T-009(CI 하드닝)의 구현·두 리뷰·실제 CI를 완료했다. T-005c workflow 고정 참조·CI Node 선언 정적 보고와 두 reviewer PASS·PR CI를 완료했다. T-016 공용 시스템 범위 재정의·두 reviewer PASS·PR #9 candidate CI를 완료했다. T-011 소비자 매니페스트 validator·경계 회귀·두 reviewer 최종 PASS·PR #10 candidate CI를 완료했다. T-101 토큰 패키지·생성물·tarball gate와 두 reviewer post-fix·main/release push CI를 완료했다. T-102 별칭 shim·weather 예제·충돌 검사기와 두 reviewer final2 PASS·PR #15 candidate CI를 완료했다. T-104 디자인 토큰 표준·T-020/T-021 GPL 결정 문서·두 reviewer 최종 PASS·PR #17 merge·main CI를 완료했다. T-103 대비·UX 검사기와 MDX 파서 전환·두 reviewer 최종 PASS·후보 CI를 완료했다. T-010 재사용 workflow 1단계 구현·실제 tarball 경계·두 reviewer 최종 PASS·PR #21 candidate CI를 완료했다. 사용자 후속 요청으로 T-215 공용 로그인·메뉴의 구현·WSL 검증·2인 리뷰·후보 CI를 완료했다. 이후 새 구현 task는 후속 요청 전 시작하지 않는다. 각 task의 선행·외부 선행 충족이 우선이며, 충족되지 않으면 BLOCKED 이유를 기록하고 독립적인 다음 항목으로 넘어간다.

그 이후 아래 표에서 모든 선행이 DONE인 항목만 선택한다. 현재 범위의 common 작업만 기반 → 토큰 → UI → Python → 공통 운영/도구 분류 안에서 P0~P3 우선, 동순위는 ID 순이다. T-006의 계정 확보는 사용자 지시로 철회했다. T-010a·T-109·T-212·T-213·T-310·T-311 및 소비자 이관/미래 시점 task는 외부 evidence를 기다리고 독립적인 common READY 항목을 진행한다. 후보 보존 T-109a·T-212a·T-213a·T-310a가 후속 common 구현을 연다(ADR-014). rc 검증·정식 채택 경계는 [통합 계획 §4](plan/integration-plan.md#4-rc-검증과-정식-채택)를 따른다.

완료 요약은 [완료 원장](tasks-done.md)에 보존한다. 선행 값의 정본은 아래 표와 상세 metadata이며, 브리프의 과거 task 목록은 최초 설계 근거다.

## 공통화 재조사 묶음 (2026-11-17)

소유자 요청으로 다섯 저장소(pinvi·map·weather·transport·docker-manager)를 다시 조사해 만든 33개 task와, 2026-11-17 소유자 결정 뒤 더한 T-029다. 근거·판정·순서는 [공통화 재조사·계획](plan/commonization-plan-2026-11-17.md)이 정본이고 수용 기준은 각 상세 파일에 있다. ID는 [task 규칙](tasks-rule.md) §2의 대역을 따랐지만(기반 T-02x, UI T-21x~, Python T-31x, 소비자 T-4xx) 한 묶음으로 읽히도록 이 절에 모았다. 소비자 저장소 task는 그 저장소에서 실행하며 이 저장소는 수정하지 않는다. T-022가 끝나기 전에는 기존 T-2xx·T-3xx와 이 묶음의 관계를 계획 문서 §1.5와 §6의 '기존 task에 맡긴 것'으로 읽는다. 소유자 결정(2026-11-17): ADR-019·ADR-020 accepted(T-023 DONE, T-027의 외부 선행 충족), T-416 채택(Node 26.13.1, 공통 축 상향은 T-029), T-486b는 권고대로 영향 자료를 만들었으나 차단 조건에 걸려 구현하지 않았다(소유자 재결정 대기). T-025의 동결은 소비자별 호출 SHA 갱신 또는 당일 재vendor 확인(상세 파일의 외부 선행) 뒤에 병합한다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-022](tasks/T-022-ledger-reality-reconcile.md) | READY | P0 | UI·Python task 원장을 실물과 대조해 재분류 | 없음 |
| [T-025](tasks/T-025-decouple-embedded-policy.md) | BLOCKED | P1 | 내장 정책을 패키지 자기 것으로 줄이고 ui·tokens·toast 릴리스 | T-023, T-024 |
| [T-026](tasks/T-026-python-version-rule.md) | READY | P2 | Python 공통 패키지의 버전 올림 규칙 | 없음 |
| [T-027](tasks/T-027-standards-after-reclassification.md) | BLOCKED | P1 | 재분류 결정을 표준 문서에 반영(backend-stack·openapi·ci-deploy·ui-contract) | T-022 |
| [T-219](tasks/T-219-admin-kit-package-self-contained.md) | BLOCKED | P1 | 선택형 패키지 admin-kit 골격과 앱 의존이 없는 부품 | T-022, T-025 |
| [T-220](tasks/T-220-admin-kit-injected.md) | BLOCKED | P1 | admin-kit 2차: 사전·링크 주입이 필요한 부품과 폼·오류 | T-219 |
| [T-221](tasks/T-221-admin-kit-0-1-0-freeze.md) | BLOCKED | P1 | admin-kit 0.1.0 동결과 선택형 산출물 등록 | T-219, T-220 |
| [T-313](tasks/T-313-collection-outcome-tag.md) | BLOCKED | P3 | 수집 결과 run tag 기록 함수를 공통 Dagster 모듈에 추가 | T-026 |
| [T-314](tasks/T-314-reconciliation-sensor-consumer-cursor.md) | READY | P3 | 회수 sensor의 선택형 소비자 cursor와 정체 시계 전달 | 없음 |
| [T-415](tasks/T-415-map-admin-kit-adoption.md) | BLOCKED | P1 | map: admin-kit 채택 | T-221 |
| [T-418](tasks/T-418-map-ui-reexport-shims.md) | READY | P3 | map: ui 순수 재수출 shim을 공통 경로 직접 import로 | 없음 |
| [T-480b](tasks/T-480b-map-api-http-health-probe.md) | READY | P1 | map-api: compose healthcheck를 공통 HTTP probe로 교체 | 없음 |
| [T-424](tasks/T-424-pinvi-guard-ref.md) | READY | P2 | pinvi: guard 호출 SHA를 채택 커밋으로 갱신 | T-024 |
| [T-484a](tasks/T-484a-pinvi-retry-sensor-for-jobs.md) | READY | P3 | pinvi: job별 재시도 sensor 5개를 다중 job sensor 1개로(API 정적 목록 포함) | 없음 |
| [T-465](tasks/T-465-weather-navigation-sanitize.md) | READY | P3 | weather-admin: 로컬 경로 정규화 사본을 공통 export로 교체 | 없음 |
| [T-466](tasks/T-466-weather-admin-kit-adoption.md) | BLOCKED | P2 | weather-admin: admin-kit 채택 | T-221 |
| [T-467](tasks/T-467-weather-guard-ref.md) | READY | P2 | weather: guard 호출 SHA를 채택 커밋으로 갱신 | T-024 |
| [T-468](tasks/T-468-weather-ui-reexport-shims.md) | READY | P3 | weather-admin: ui 순수 재수출 shim을 공통 경로 직접 import로 | 없음 |
| [T-481a](tasks/T-481a-weather-collection-outcome.md) | BLOCKED | P3 | weather-dagster: 로컬 수집 결과 tag 함수를 공통 구현으로 교체 | T-313 |
| [T-434](tasks/T-434-transport-navigation-sanitize.md) | READY | P3 | transport-admin: 로컬 경로 정규화 사본을 공통 export로 교체 | 없음 |
| [T-435](tasks/T-435-transport-admin-kit-adoption.md) | BLOCKED | P2 | transport-admin: admin-kit 채택 | T-221 |
| [T-436](tasks/T-436-transport-guard-ref.md) | READY | P2 | transport: guard 호출 SHA를 채택 커밋으로 갱신 | T-024 |
| [T-437](tasks/T-437-transport-ui-reexport-shims.md) | READY | P3 | transport-admin: ui 순수 재수출 shim을 공통 경로 직접 import로 | 없음 |
| [T-482a](tasks/T-482a-transport-collection-outcome.md) | BLOCKED | P3 | transport-dagster: 로컬 수집 결과 tag 함수를 공통 구현으로 교체 | T-313 |
| [T-482b](tasks/T-482b-transport-retry-sensor-for-jobs.md) | READY | P3 | transport-dagster: job별 재시도 sensor 3개를 다중 job sensor 1개로 | 없음 |
| [T-474](tasks/T-474-ktdm-guard-ref.md) | READY | P2 | ktdm: guard 호출 SHA를 채택 커밋으로 갱신 | T-024 |
| [T-486a](tasks/T-486a-ktdm-api-http-health-probe.md) | READY | P1 | ktdm: map-api·pinvi-api healthcheck를 공통 HTTP probe로 교체 | 없음 |
| [T-486b](tasks/T-486b-ktdm-shared-dagster-per-job-limit.md) | BLOCKED | P2 | ktdm: 공용 Dagster instance의 job별 한도와 run_retries 결정 자료와 구현 | 없음 |

## 저장소 기반

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-010a](tasks/T-010a-external-consumer-smoke.md) | BLOCKED | P1 | 승인 소비자 2곳의 tokens 후보 dispatch 검증 | T-010, T-109a |
| [T-012](tasks/T-012-collect-manifests.md) | BLOCKED | P2 | tools/collect_manifests.py → `docs/integration-map.md` 생성 + `docs/architecture/adoption-readiness.md` gate 표 갱신 | T-010, T-011 |
| [T-014](tasks/T-014-ports-130xx.md) | BLOCKED | P3 | common 테스트 fixture 포트 점검 + ktdm sibling 포트 문서 정합성 요청 | 없음 |



## 디자인 토큰

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-105](tasks/T-105-ux-guide-standard.md) | READY | P1 | docs/standards/ux-guide.md 확정(UX-Gn.m·MUST/SHOULD·C1~C22·baseline·예외) | 없음 |
| [T-106](tasks/T-106-responsive-web-standard.md) | BLOCKED | P1 | docs/standards/responsive-web.md 확정 | T-108 |
| [T-107](tasks/T-107-frontend-stack-templates.md) | READY | P1 | docs/standards/frontend-stack.md 확정 + `templates/eslint/*.mjs`·tsconfig base·postcss·components.json 조각 | T-003 |
| [T-108](tasks/T-108-playwright-baseline.md) | READY | P1 | templates/playwright.baseline.ts(6폭 스크린샷) + 기준선 캡처 절차(consumer-adoption 절) | 없음 |
| [T-109](tasks/T-109-tokens-v0-1-0-release.md) | BLOCKED | P1 | tokens `v0.1.0-rc.1` → map·weather 검증 → `tokens-v0.1.0` 정식 + SHA256SUMS | T-109a, T-010a |
| [T-109a](tasks/T-109a-tokens-common-candidate.md) | BLOCKED | P1 | tokens 0.1 common 검증 후보 보존 | T-101, T-102, T-103, T-104, T-010, T-108 |

## React UI

현재 후속 사용자 요청: [T-217 로그인 hydration 준비 경계](tasks/T-217-login-hydration-readiness.md)는 Common47 병합·CI8·독립 두 리뷰와 Transport 후보 UI32를 수용했다. 공개 TLS·운영 배포 외부 선행이 남아 IN_PROGRESS이며 기존 광역 UI task의 완료를 뜻하지 않는다.

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-223](tasks/T-223-shared-settings-sections.md) | IN_PROGRESS | P1 | 공용 설정 구역·관리자 메뉴·기준 역할 | 없음 |
| [T-217](tasks/T-217-login-hydration-readiness.md) | IN_PROGRESS | P1 | 로그인 폼 hydration 준비 경계 | T-215 |
| [T-218](tasks/T-218-radix-library-unification.md) | IN_PROGRESS | P1 | Radix 공통 UI와 소비 앱 의존성 일치 | 없음 |
| [T-224](tasks/T-224-ui-admin-server-session.md) | IN_PROGRESS | P1 | 관리 UI 서버 세션·로그인 제한·감사·BFF 공용 모듈 | 없음 |
| [T-225](tasks/T-225-ui-admin-roles-issue-reporter.md) | IN_PROGRESS | P2 | 관리 셸 역할 형식 오류 보고기 공용화 | 없음 |
| [T-226](tasks/T-226-map-basemap-outage-notice.md) | IN_PROGRESS | P2 | 바탕지도 타일 장애 안내와 복구 | 없음 |
| [T-227](tasks/T-227-back-dismiss-detail-sheet.md) | IN_PROGRESS | P1 | 뒤로 가기로 창 닫기와 지도 상세 틀 | 없음 |
| [T-201](tasks/T-201-ui-package-skeleton.md) | BLOCKED | P0 | packages/ui 골격(ESM·d.ts·subpath exports·`'use client'`/`'use no memo'` 보존·peer react ^19·인라인 아이콘·`cn` extendTailwindMerge·noUncheckedIndexedAccess) + base-ui 사실 확인 3건 기록 + pack 스모크(webpack/Turbopack) | T-109a |
| [T-203](tasks/T-203-ui-small-components.md) | BLOCKED | P0 | ui 1차 소형 13종(Badge·Skeleton·Separator·Card·Alert·Input·Textarea·NativeSelect·Field·EmptyState·SectionCard·FilterBar·StatStrip) + 단위 테스트(vitest+RTL+jsdom) | T-201 |
| [T-204](tasks/T-204-ui-contract-standard.md) | BLOCKED | P0 | docs/standards/ui-contract.md 확정(data-slot·testid·heading·sr-only·geo 셀렉터 대응·SemVer 0.x) | T-203 |
| [T-205](tasks/T-205-ui-button-error-panel.md) | BLOCKED | P1 | Button(D-09 계약)·AppErrorPanel·error-recovery | T-203, T-212a |
| [T-206](tasks/T-206-ui-overlay-table-checkbox.md) | BLOCKED | P1 | overlay 세트(Dialog(hasUnsavedInput·viewportProps)·AlertDialog·Popover·Tooltip·Tabs·Breadcrumb·HelpTip) + Table primitive + native Checkbox | T-205 |
| [T-208](tasks/T-208-ui-data-table-pager.md) | BLOCKED | P1 | DataTable(manualSorting 기본 true·removal·testid·sr-only·4상태) + OffsetPager/CursorPager | T-206 |
| [T-209](tasks/T-209-ui-copy-json-detail-status.md) | BLOCKED | P2 | CopyButton·JsonViewer·DetailList(`onNotify` 주입)·StatusBadge(사전 주입형) | T-206 |
| [T-210](tasks/T-210-ui-admin-header-form.md) | BLOCKED | P2 | AdminPageHeader·AdminSkipLink·AdminRailGrid + FormFieldInput/FormSelect/FormTextArea + form-validation(헤드리스) | T-206 |
| [T-211](tasks/T-211-ui-registry-channel-drift.md) | BLOCKED | P3 | 레지스트리 채널(셸 골격·로그인 페이지·playwright 기준선 템플릿) + `tools/ui_drift.py`(npm 소비자 로컬 패치 탐지) | T-214 |
| [T-212](tasks/T-212-ui-v0-1-0-release.md) | BLOCKED | P1 | ui `v0.1.0` rc → map + pinvi admin(L6) 또는 airport 검증 → 정식 | T-212a, T-109 |
| [T-212a](tasks/T-212a-ui-common-candidate.md) | BLOCKED | P1 | UI 0.1 common 검증 후보 보존 | T-203, T-204, T-109a |
| [T-213a](tasks/T-213a-ui-v0-2-common-candidate.md) | BLOCKED | P1 | UI `v0.2.0` common 검증 후보 보존 | T-208, T-209, T-210, T-212a |
| [T-213](tasks/T-213-ui-v0-2-0-release.md) | BLOCKED | P1 | ui `v0.2.0`(Button·overlay·Table·DataTable·Pager·Copy/Json/Detail·Header/Form) rc → 정식 | T-212, T-213a |
| [T-214](tasks/T-214-ui-login-widget-contract.md) | BLOCKED | P1 | 공용 로그인 위젯·상태 계약 | T-210, T-213a |

| [T-216](tasks/T-216-dagster-operations.md) | IN_PROGRESS | P1 | 공용 Dagster 운영 화면 | T-215 |

## Python 공통

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-301](tasks/T-301-openapi-standard.md) | READY | P0 | docs/standards/openapi.md 확정 + `openapi-exceptions.yaml` 초기 등록 + 헤더·X-Request-ID 형식 규칙 | 없음 |
| [T-302](tasks/T-302-python-package-skeleton.md) | READY | P0 | packages/py/kor-travel-common 골격(hatchling·extras·3.11 문법 검사·uv.lock·starlette 0.4x/1.6 CI 매트릭스) + `docs/standards/backend-stack.md` 확정 | T-003 |
| [T-303](tasks/T-303-openapi-export-cli.md) | BLOCKED | P0 | C12 openapi export CLI(`--check`·profile 콜백·결정적 직렬화) + typegen 규약 템플릿 | T-302 |
| [T-304](tasks/T-304-health-and-time.md) | BLOCKED | P1 | C4 health(`/health`·`/readyz`·`/version`·alias 옵션) + C13 time | T-302 |
| [T-305](tasks/T-305-quality-baseline.md) | BLOCKED | P1 | C20 quality 산출물(ruff extend·mypy·import-linter·pre-commit·CI 템플릿; format 미포함) + common 자기 적용 | T-302 |
| [T-306](tasks/T-306-settings-db-api-key.md) | BLOCKED | P1 | C1 settings 베이스 + C9 db 엔진 팩토리 + C7 public_api_key | T-304, T-310a |
| [T-307](tasks/T-307-request-id-and-metrics.md) | BLOCKED | P1 | C2 request_id(`trust_incoming`·형식 검증) + C3 metrics(표준 라벨·센티널·multiproc; 접두 인자) | T-304, T-310a |
| [T-308](tasks/T-308-api-third-tier-modules.md) | BLOCKED | P2 | C5 errors/problem(`exclude_paths`)·C16 security_headers·C17 cors·C8 trusted_proxy·C11 testing·C10 alembic 템플릿·C15 http·C18 dagster | T-306, T-307 |
| [T-309](tasks/T-309-openapi-typegen-drift-workflows.md) | BLOCKED | P1 | 재사용 워크플로 2단계(`openapi-drift.yml`·`typegen-drift.yml`) + selftest | T-303, T-010 |
| [T-310](tasks/T-310-py-v0-1-0-release.md) | BLOCKED | P1 | py-v0.1.0(1차) → weather-api·map-api·airport 검증 → 정식(wheel 자산) | T-310a |
| [T-310a](tasks/T-310a-py-common-candidate.md) | BLOCKED | P1 | Python 0.1 common 검증 후보 보존 | T-303, T-304, T-305, T-309 |
| [T-311](tasks/T-311-py-v0-2-0-release.md) | BLOCKED | P1 | Python 0.2 모듈 rc 검증·wheel 발행 | T-308, T-309, T-310 |
| [T-312](tasks/T-312-auth-core-primitives.md) | BLOCKED | P1 | Python 공용 인증 코어 프리미티브 | T-016, T-302 |

| [T-319](tasks/T-319-dagster-recovery.md) | IN_PROGRESS | P1 | Dagster 실행 복구 프리미티브 | 없음 |

## 소비자 이관

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-401](tasks/T-401-reusable-workflows-quality.md) | BLOCKED | P1 | 재사용 워크플로 3단계(`node-quality.yml`·`python-quality.yml`) + selftest(concierge CI 신설용) | T-010 |
| [T-402](tasks/T-402-visual-baseline-capture.md) | BLOCKED | P2 | 7앱 시각 회귀 기준선 초기 캡처(앱별 evidence; 미실행 NOT_RUN) | T-108 |
| [T-403](tasks/T-403-consumer-ci-alignment.md) | BLOCKED | P1 | 공통 CI 정렬: Node 20→22(ktdm·geo·wx)·액션 SHA 핀·`check_versions` report job 삽입·매니페스트 커밋(7 저장소) | T-010, T-011 |
| [T-410](tasks/T-410-map-tokens-adoption.md) | BLOCKED | P0 | map: `globals.css` → `@import "@kor-travel/tokens"` + 빈 brand 오버라이드 + 매니페스트(값 diff 0) + LICENSE 전문 복원(L9)·`license` 필드 | T-109 |
| [T-411](tasks/T-411-map-ui-v01-shim.md) | BLOCKED | P1 | map: ui v0.1 소형 shim 채택 + `@source` + `verify:frontend-eslint` 집합 갱신 | T-212, T-410 |
| [T-412](tasks/T-412-map-ui-v02-adoption.md) | BLOCKED | P1 | map: ui v0.2 채택(Checkbox 호출부 3파일) + `data-table.test.tsx` 이관 + `ux_lint` report | T-213, T-411 |
| [T-413](tasks/T-413-map-framework-bump.md) | BLOCKED | P2 | map: Next 16.3·base-ui 1.8·Playwright 1.63 상향(`verify-next-sharp.mjs`·`test_frontend_dependency_security.py`·이미지 동반, 별도 PR) | T-005 |
| [T-421](tasks/T-421-pinvi-admin-tokens.md) | BLOCKED | P1 | pinvi: admin `--color-admin-*`→`--kt-*` 오버라이드 + `base.scoped.css` + 매니페스트(사용자 표면 무변경 e2e) | T-420, T-109 |
| [T-422](tasks/T-422-pinvi-admin-ui.md) | BLOCKED | P1 | pinvi: ui v0.1/v0.2 채택(`AdminTable` 어댑터 유지·`cn` 재수출·44px 예외 등록·webpack 빌드) | T-422a, T-422b |
| [T-422a](tasks/T-422a-pinvi-admin-ui-v01.md) | BLOCKED | P1 | pinvi admin UI 0.1 소형 부품 채택 | T-212, T-421 |
| [T-422b](tasks/T-422b-pinvi-admin-ui-v02.md) | BLOCKED | P1 | pinvi admin UI 0.2 부품 채택 | T-213, T-422a |
| [T-430](tasks/T-430-airport-wip-merge.md) | BLOCKED | P0 | airport: WIP `codex/shadcn-ui-foundation` 병합(값 유지·`cn`→clsx+twMerge·devDeps 이동·Button D-09 레시피) | 없음 |
| [T-431](tasks/T-431-airport-tokens-adoption.md) | BLOCKED | P1 | airport: tokens 채택(alias 재매핑 유지·`dark-media.css`·contrast baseline) + 매니페스트 | T-430, T-109 |
| [T-432](tasks/T-432-airport-small-ui.md) | BLOCKED | P2 | airport: 소형 ui 채택(백업·collector 패널: Alert·StatStrip·SectionCard·EmptyState) | T-431, T-212 |
| [T-433](tasks/T-433-airport-ts7-exception-hygiene.md) | BLOCKED | P2 | airport: TS 7 예외 등록·ESLint 도입 판정·절대 링크 상대화·prod placeholder 치환·`engines` 선언 | T-005 |
| [T-440](tasks/T-440-geo-node22-uvlock.md) | BLOCKED | P1 | geo: Node 22 CI + `uv.lock` 도입 + pre-commit rev 정렬 | T-005 |
| [T-441](tasks/T-441-geo-theme-unify-tokens.md) | BLOCKED | P1 | geo: `@config` 실효값 빌드 검증 → `@theme` 단일화·`tailwind.config.ts` 삭제 → tokens 채택(`--ui-*` 별칭 유지) + contrast baseline + 매니페스트 | T-109 |
| [T-443](tasks/T-443-geo-react19.md) | BLOCKED | P2 | geo: React 19 업그레이드(ADR-019 갱신, 별도 PR, 실검증) | T-440 |
| [T-444](tasks/T-444-geo-baseui-ui-v02.md) | BLOCKED | P2 | geo: radix→base-ui 이관(12파일·`asChild` 17곳) + ui v0.2 채택(셀렉터 diff evidence; VirtualTable 잔류) | T-443, T-441, T-213 |
| [T-450](tasks/T-450-concierge-pyproject-uvlock.md) | BLOCKED | P0 | concierge: `pyproject.toml`·`uv.lock`(`mcp<2` blocked)·ruff/mypy baseline 도입 | T-305 |
| [T-451](tasks/T-451-concierge-ci-dockerfile.md) | BLOCKED | P0 | concierge: CI 신설(재사용 워크플로 호출·versions-check) + production `frontend/Dockerfile` 정리 | T-401, T-450 |
| [T-453](tasks/T-453-concierge-theme-tokens.md) | BLOCKED | P1 | concierge: hex fallback 블록 제거 → `@config`→`@theme inline` → `--ktc-*`를 `--kt-*` 오버라이드로 + contrast baseline + 매니페스트 | T-451, T-109 |
| [T-454](tasks/T-454-concierge-ui-v02.md) | BLOCKED | P2 | concierge: ui v0.2 채택(18종 shim·base-ui 1.8·`render` 9줄) | T-021, T-453, T-213 |
| [T-460](tasks/T-460-weather-next16-vitest4-node22.md) | BLOCKED | P1 | weather: Next 16·Vitest 4·Node 22 CI·eslint-config-next 16·`moduleResolution: bundler`·react-query 미사용 정리·CI vitest/mypy 추가(별도 PR) | T-005 |
| [T-461](tasks/T-461-weather-tokens-css-swap.md) | BLOCKED | P0 | weather: `app/tokens.css` → `@kor-travel/tokens/tokens.css` + `aliases/map-vocabulary.css` + navy·`--rail`·font 오버라이드 + 매니페스트(6폭 diff 0 evidence) | T-109 |
| [T-462](tasks/T-462-weather-tailwind-v4-intro.md) | BLOCKED | P1 | weather: Tailwind v4 도입(theme+utilities, preflight 제외) + `@theme inline` 1:1 매핑 | T-460, T-461 |
| [T-463](tasks/T-463-weather-shell-panels-forms-login.md) | BLOCKED | P1 | weather: 셸/패널·표/폼·로그인 → common 컴포넌트 3분할 PR, 해당 CSS 절 삭제 | T-462, T-213 |
| [T-464](tasks/T-464-weather-preflight-domain-css.md) | BLOCKED | P2 | weather: preflight 활성화 + 잔존 도메인 CSS `@layer components` + 마커 색 토큰화 + 셸 문서-코드 불일치 해소 | T-463 |
| [T-470](tasks/T-470-ktdm-next16-react19-upgrade.md) | BLOCKED | P1 | ktdm: Next 16·React 19·ESLint 9·Node 22 CI 업그레이드(재포맷 금지, recharts 3·`target es5` 실검증, 별도 PR) | T-005 |
| [T-471](tasks/T-471-ktdm-poetry-to-uv.md) | BLOCKED | P1 | ktdm: Poetry→`uv.lock`·하한 상향·CI 핀 정리 + quality baseline | T-305 |
| [T-472](tasks/T-472-ktdm-tokens-adoption.md) | BLOCKED | P2 | ktdm: tokens 채택(`@theme`→`--kt-*`·Ember 값 유지·tint 4종) + contrast baseline + 매니페스트 | T-470, T-109 |
| [T-473](tasks/T-473-ktdm-ui-partial.md) | BLOCKED | P3 | ktdm: ui 부분 채택(StatStrip·AppErrorPanel·SectionCard; `ops-*` 잔존 허용) | T-021, T-472, T-213 |
| [T-480](tasks/T-480-map-api-py-first.md) | BLOCKED | P1 | map-api: py 1차 채택(export CLI·health·time·quality) + `type` URI·429 코드 정렬 + pinvi/ktdm pin 갱신 PR 동반 | T-310 |
| [T-481](tasks/T-481-weather-api-py-first.md) | BLOCKED | P1 | weather-api: py 1차 채택 + `--check` 전환 + airkorea 스냅샷 정본 결정(L15) + Python 3.11/3.12/3.13 정합 | T-310 |
| [T-482](tasks/T-482-airport-py-first.md) | BLOCKED | P1 | airport: py 1차 채택 + `code`/`request_id` additive + 스펙 422 정합 + `--check` CI + Docker `uv sync --locked` 정리 | T-310 |
| [T-483](tasks/T-483-geo-py-second.md) | BLOCKED | P2 | geo: py 2차(health alias 병행·securitySchemes+typegen 재생성·admin problem+json opt-in·request-id) | T-311, T-440 |
| [T-484](tasks/T-484-pinvi-py-lock-export-drift.md) | BLOCKED | P2 | pinvi: `uv.lock` CI·Docker 소비 + etl `@main` 제거 + export 파이프라인·drift CI + request-id(additive) | T-311, T-420 |
| [T-485](tasks/T-485-concierge-py-first.md) | BLOCKED | P2 | concierge: py 1차(export·request-id·quality) + features export 계약 문서화(map provider 동시 수정 계획) | T-451, T-311 |
| [T-486](tasks/T-486-ktdm-py-second.md) | BLOCKED | P3 | ktdm: py 2차(request-id `trust_incoming=False`·quality baseline) | T-471, T-311 |

## 운영·재평가

| Task | 상태 | 우선순위 | 제목 | 선행 |
|---|---|---|---|---|
| [T-501](tasks/T-501-release-runbook-rehearsal.md) | BLOCKED | P1 | 릴리스 runbook 1회 완주 검증(rc→소비자 PR→정식→되돌리기 리허설) | T-109, T-212 |
| [T-502](tasks/T-502-gate-promotion-enforce-fail.md) | BLOCKED | P2 | gate 승격: `check_versions`·`kt_contrast`·`ux_lint`를 소비자별 2회 green 후 `enforce: fail`(common PR) + 승격 절차 runbook | T-403, T-103 |
| [T-503](tasks/T-503-adoption-report-2026-q4.md) | BLOCKED | P2 | 회수 지표 1회차 보고 `docs/reports/adoption-2026-Q4.md` 정리 | T-411, T-461 |
| [T-505](tasks/T-505-shared-library-marker-palette-request.md) | BLOCKED | P3 | 공유 라이브러리·마커 팔레트 정본 결정 요청 문서(`maplibre-vworld-react` npm·`license`·`vworld-style.ts` 중복·airkorea 이중 경로·kma/kasi SHA·P-01~16 hex) | T-008 |
| [T-506](tasks/T-506-quarterly-drift-audit.md) | BLOCKED | P2 | 분기별 cross-repo drift 감사 runbook + 첫 실행 + 조사 기준 커밋 갱신 절 | T-012 |
| [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md) | BLOCKED | P3 | 재평가: Renovate·Vitest 5·Node 24/26·react-table 9·lucide 1.x·mypy 2·TS 7 → `versions.json` 갱신 | T-005 |
| [T-508](tasks/T-508-deferred-items-reevaluation.md) | BLOCKED | P3 | 보류 항목 재평가(api-client-core·pagination 코덱·VirtualTable 흡수·ConfirmDialog API·토스트·전면 레지스트리) | T-213, T-310 |
| [T-509](tasks/T-509-prometheus-alerts-map-transport-concierge.md) | IN_PROGRESS | P2 | Map·transport·concierge Prometheus 경보 — common 공용 도구와 앱별 인계 | 없음 |
| [T-510](tasks/T-510-container-base-image-uniformity.md) | IN_PROGRESS | P3 | 전 프로젝트 컨테이너 베이스 이미지 통일 권장안 — 조사·권장·도입 순서 | 없음 |
| [T-511](tasks/T-511-admin-rail-tone-identity-contrast.md) | IN_PROGRESS | P3 | 관리 메뉴의 서비스별 색과 대비 | 없음 |
| [T-512](tasks/T-512-admin-settings-unification.md) | IN_PROGRESS | P2 | 관리자 설정·점검·파일 관리와 공통 메뉴 | 없음 |
| [T-513](tasks/T-513-consumer-followups.md) | IN_PROGRESS | P1 | 소비자 적용 후속과 차기 패치 검증 | 없음 |
| [T-515](tasks/T-515-forest-consumer.md) | IN_PROGRESS | P2 | kor-travel-forest를 공통 소비자로 등록 | 없음 |
| [T-516](tasks/T-516-version-freshness-report.md) | READY | P3 | 고정한 버전과 최신 버전을 비교하는 읽기 전용 도구 | 없음 |
| [T-517](tasks/T-517-admin-port-access.md) | IN_PROGRESS | P2 | 관리 화면의 접속자 주소 설정과 로그인 실패 제한 통일 | 없음 |
| [T-518](tasks/T-518-ci-speed-and-uniformity.md) | IN_PROGRESS | P2 | 프로젝트별 CI 대기 시간 줄이기와 구성 통일 | 없음 |
| [T-519](tasks/T-519-python-314.md) | IN_PROGRESS | P2 | 전 프로젝트 Python 3.14 이전 | 없음 |
| [T-520](tasks/T-520-provider-key-store.md) | IN_PROGRESS | P2 | 관리 화면에서 바꾸는 외부 API 키의 암호화 저장 공용화 | 없음 |
| [T-521](tasks/T-521-collection-schedule-spread.md) | IN_PROGRESS | P2 | 정기 수집·정리 작업의 간격과 시각 조정 | 없음 |
| [T-522](tasks/T-522-schedule-settings.md) | IN_PROGRESS | P3 | 관리 화면에서 Dagster 수집 주기 바꾸기 | 없음 |
| [T-523](tasks/T-523-admin-accounts.md) | IN_PROGRESS | P1 | 관리자 계정 여러 개와 계정 관리 화면 | T-224 |
| [T-524](tasks/T-524-service-tokens.md) | IN_PROGRESS | P2 | 서버끼리의 키와 외부에 발급하는 키의 확인 공용화 | 없음 |
| [T-525](tasks/T-525-dialog-footer-tab-order.md) | READY | P3 | 휴대전화 창 아래 버튼의 화면 순서와 키보드 순서 맞추기 | 없음 |
| [T-526](tasks/T-526-ui-1-11-py-1-13.md) | IN_PROGRESS | P2 | UI 1.11과 Python 1.13 | 없음 |
| [T-527](tasks/T-527-overlap-forecast.md) | IN_PROGRESS | P2 | 겹침 예상을 실제에 가깝게 하기 | 없음 |
| [T-528](tasks/T-528-sensor-collections.md) | IN_PROGRESS | P2 | 감지기로 도는 수집을 수집 화면에 보이기 | 없음 |
| [T-529](tasks/T-529-public-web-ui-survey.md) | IN_PROGRESS | P3 | 공개 웹 화면 부품의 공용화 조사 | 없음 |
| [T-530](tasks/T-530-admin-login-rail-tone.md) | IN_PROGRESS | P2 | 관리자 로그인의 색을 메뉴 색과 맞추기 | T-511 |
| [T-531](tasks/T-531-ui-1-12-py-1-14.md) | IN_PROGRESS | P2 | UI 1.12와 Python 1.14 | 없음 |
