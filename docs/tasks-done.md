# kor-travel-common 완료 task archive

완료·종료 task를 newest-first로 이동해 기록한다. 요약 행의 형식은 [tasks-rule](tasks-rule.md) §4와 같은 5열이며 상세 파일은 `docs/tasks/`에 유지한다.

## 완료 목록

| ID | 상태 | 우선순위 | 작업 | 선행 |
|---|---|---:|---|---|
| [T-527](tasks/T-527-overlap-forecast.md) | DONE | P2 | 겹침 예상을 실제에 가깝게 하기 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-512](tasks/T-512-admin-settings-unification.md) | DONE | P2 | 관리자 설정·점검·파일 관리와 공통 메뉴 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-522](tasks/T-522-schedule-settings.md) | DONE | P3 | 관리 화면에서 Dagster 수집 주기 바꾸기 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-521](tasks/T-521-collection-schedule-spread.md) | DONE | P2 | 정기 수집·정리 작업의 간격과 시각 조정 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-520](tasks/T-520-provider-key-store.md) | DONE | P2 | 관리 화면에서 바꾸는 외부 API 키의 암호화 저장 공용화 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-530](tasks/T-530-admin-login-rail-tone.md) | DONE | P2 | 관리자 로그인의 색을 메뉴 색과 맞추기 — 완료 (2026-12-30, PR #384) | T-511 |
| [T-517](tasks/T-517-admin-port-access.md) | DONE | P2 | 관리 화면의 접속자 주소 설정과 로그인 실패 제한 통일 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-511](tasks/T-511-admin-rail-tone-identity-contrast.md) | DONE | P3 | 관리 메뉴의 서비스별 색과 대비 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-226](tasks/T-226-map-basemap-outage-notice.md) | DONE | P2 | 바탕지도 타일 장애 안내와 복구 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-218](tasks/T-218-radix-library-unification.md) | DONE | P1 | Radix 공통 UI와 소비 앱 의존성 일치 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-482b](tasks/T-482b-transport-retry-sensor-for-jobs.md) | DONE | P3 | transport-dagster: job별 재시도 sensor 3개를 다중 job sensor 1개로 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-519](tasks/T-519-python-314.md) | DONE | P2 | 전 프로젝트 Python 3.14 이전 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-518](tasks/T-518-ci-speed-and-uniformity.md) | DONE | P2 | 프로젝트별 CI 대기 시간 줄이기와 구성 통일 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-227](tasks/T-227-back-dismiss-detail-sheet.md) | DONE | P1 | 뒤로 가기로 창 닫기와 지도 상세 틀 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-532](tasks/T-532-ui-1-13-py-1-15.md) | DONE | P2 | UI 1.13과 Python 1.15 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-536](tasks/T-536-shared-contracts.md) | DONE | P1 | 공개 장소 정보와 화면·운영 도구 공용화 — 완료 (2026-12-30, PR #384) | 없음 |
| [T-502](tasks/T-502-gate-promotion-enforce-fail.md) | DONE | P2 | gate 승격: `check_versions`·`kt_contrast`·`ux_lint`를 소비자별 2회 green 후 `enforce: fail`(common PR) + 승격 절차 runbook — 완료 (2026-12-30, PR #384) | T-403, T-103 |
| [T-506](tasks/T-506-quarterly-drift-audit.md) | DONE | P2 | 분기별 cross-repo drift 감사 runbook + 첫 실행 + 조사 기준 커밋 갱신 절 — 완료 (2026-12-30, PR #384) | T-012 |
| [T-513](tasks/T-513-consumer-followups.md) | DONE | P1 | 소비자 적용 후속과 차기 패치 검증 | 없음 |
| [T-526](tasks/T-526-ui-1-11-py-1-13.md) | DONE | P2 | UI 1.11과 Python 1.13 | 없음 |
| [T-523](tasks/T-523-admin-accounts.md) | DONE | P1 | 관리자 계정 여러 개와 계정 관리 화면 | T-224 |
| [T-225](tasks/T-225-ui-admin-roles-issue-reporter.md) | DONE | P2 | 관리 셸 역할 형식 오류 보고기 공용화 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-025](tasks/T-025-decouple-embedded-policy.md) | DONE | P1 | 내장 정책을 패키지 자기 것으로 줄이고 ui·tokens·toast 릴리스 — 완료 (2026-12-30, PR #377) | T-023, T-024 |
| [T-437](tasks/T-437-transport-ui-reexport-shims.md) | DONE | P3 | transport-admin: ui 순수 재수출 shim을 공통 경로 직접 import로 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-507](tasks/T-507-reevaluate-publishing-and-baselines.md) | DONE | P3 | 재평가: Renovate·Vitest 5·Node 24/26·react-table 9·lucide 1.x·mypy 2·TS 7 → `versions.json` 갱신 — 완료 (2026-12-30, PR #377) | T-005 |
| [T-418](tasks/T-418-map-ui-reexport-shims.md) | DONE | P3 | map: ui 순수 재수출 shim을 공통 경로 직접 import로 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-510](tasks/T-510-container-base-image-uniformity.md) | DONE | P3 | 전 프로젝트 컨테이너 베이스 이미지 통일 권장안 — 조사·권장·도입 순서 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-505](tasks/T-505-shared-library-marker-palette-request.md) | DONE | P3 | 마커 색(P-01~P-16)의 정본 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-481a](tasks/T-481a-weather-collection-outcome.md) | DONE | P3 | weather-dagster: 로컬 수집 결과 tag 함수를 공통 구현으로 교체 — 완료 (2026-12-30, PR #377) | T-313 |
| [T-468](tasks/T-468-weather-ui-reexport-shims.md) | DONE | P3 | weather-admin: ui 순수 재수출 shim을 공통 경로 직접 import로 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-528](tasks/T-528-sensor-collections.md) | DONE | P2 | 감지기로 도는 수집을 수집 화면에 보이기 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-515](tasks/T-515-forest-consumer.md) | DONE | P2 | kor-travel-forest를 공통 소비자로 등록 — 완료 (2026-12-30, PR #377) | 없음 |
| [T-535](tasks/T-535-next-ui.md) | DONE | P2 | UI 1.16 — 종료: 1.17.0 후보에 통합 (2026-12-30, PR #372) | 없음 |
| [T-314](tasks/T-314-reconciliation-sensor-consumer-cursor.md) | DONE | P3 | 회수 sensor의 선택형 소비자 cursor와 정체 시계 전달 — 완료 (2026-12-30, PR #372) | 없음 |
| [T-509](tasks/T-509-prometheus-alerts-map-transport-concierge.md) | DONE | P2 | Map·transport·concierge Prometheus 경보 — common 공용 도구와 앱별 인계 — 완료 (2026-12-30, PR #372) | 없음 |
| [T-012](tasks/T-012-collect-manifests.md) | DONE | P2 | tools/collect_manifests.py → `docs/integration-map.md` 생성 + `docs/architecture/adoption-readiness.md` gate 표 갱신 | T-010, T-011 |
| [T-508](tasks/T-508-deferred-items-reevaluation.md) | DONE | P3 | 보류 항목 재평가(api-client-core·pagination 코덱·VirtualTable 흡수·ConfirmDialog API·토스트·전면 레지스트리) | T-213, T-310 |
| [T-486b](tasks/T-486b-ktdm-shared-dagster-per-job-limit.md) | DONE | P2 | ktdm: 공용 Dagster instance의 job별 한도와 run_retries 결정 자료와 구현 | 없음 |
| [T-534](tasks/T-534-next-ui-py.md) | DONE | P2 | UI 1.15와 Python 1.17 | 없음 |
| [T-516](tasks/T-516-version-freshness-report.md) | DONE | P3 | 고정한 버전과 최신 버전을 비교하는 읽기 전용 도구 | 없음 |
| [T-108](tasks/T-108-playwright-baseline.md) | DONE | P1 | templates/playwright.baseline.ts(6폭 스크린샷) + 기준선 캡처 절차(consumer-adoption 절) | 없음 |
| [T-531](tasks/T-531-ui-1-12-py-1-14.md) | DONE | P2 | UI 1.12와 Python 1.14 — 완료 (2026-12-25, PR #343) | 없음 |
| [T-529](tasks/T-529-public-web-ui-survey.md) | DONE | P3 | 공개 웹 화면 부품의 공용화 조사 — 완료 (2026-12-25, PR #333) | 없음 |
| [T-525](tasks/T-525-dialog-footer-tab-order.md) | DONE | P3 | 휴대전화 창 아래 버튼의 화면 순서와 키보드 순서 맞추기 — 종료: 바꾸지 않기로 함 (2026-12-25, PR #341) | 없음 |
| [T-503](tasks/T-503-adoption-report-2026-q4.md) | DONE | P2 | 회수 지표 1회차 보고 `docs/reports/adoption-2026-Q4.md` 정리 — 종료: T-506으로 합침 (2026-12-25, PR #341) | T-411, T-461 |
| [T-501](tasks/T-501-release-runbook-rehearsal.md) | DONE | P1 | 릴리스 runbook 1회 완주 검증(rc→소비자 PR→정식→되돌리기 리허설) — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-109, T-212 |
| [T-486a](tasks/T-486a-ktdm-api-http-health-probe.md) | DONE | P1 | ktdm: map-api·pinvi-api healthcheck를 공통 HTTP probe로 교체 — 종료: 다른 방법으로 대체 (2026-12-25, PR #341) | 없음 |
| [T-486](tasks/T-486-ktdm-py-second.md) | DONE | P3 | ktdm: py 2차(request-id `trust_incoming=False`·quality baseline) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-471, T-311 |
| [T-485](tasks/T-485-concierge-py-first.md) | DONE | P2 | concierge: py 1차(export·request-id·quality) + features export 계약 문서화(map provider 동시 수정 계획) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-451, T-311 |
| [T-484a](tasks/T-484a-pinvi-retry-sensor-for-jobs.md) | DONE | P3 | pinvi: job별 재시도 sensor 5개를 다중 job sensor 1개로(API 정적 목록 포함) — 완료 (2026-12-25, PR #341) | 없음 |
| [T-484](tasks/T-484-pinvi-py-lock-export-drift.md) | DONE | P2 | pinvi: `uv.lock` CI·Docker 소비 + etl `@main` 제거 + export 파이프라인·drift CI + request-id(additive) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-311, T-420 |
| [T-483](tasks/T-483-geo-py-second.md) | DONE | P2 | geo: py 2차(health alias 병행·securitySchemes+typegen 재생성·admin problem+json opt-in·request-id) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-311, T-440 |
| [T-482a](tasks/T-482a-transport-collection-outcome.md) | DONE | P3 | transport-dagster: 로컬 수집 결과 tag 함수를 공통 구현으로 교체 — 완료 (2026-12-25, PR #341) | T-313 |
| [T-482](tasks/T-482-airport-py-first.md) | DONE | P1 | airport: py 1차 채택 + `code`/`request_id` additive + 스펙 422 정합 + `--check` CI + Docker `uv sync --locked` 정리 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-310 |
| [T-481](tasks/T-481-weather-api-py-first.md) | DONE | P1 | weather-api: py 1차 채택 + `--check` 전환 + airkorea 스냅샷 정본 결정(L15) + Python 3.11/3.12/3.13 정합 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-310 |
| [T-480b](tasks/T-480b-map-api-http-health-probe.md) | DONE | P1 | map-api: compose healthcheck를 공통 HTTP probe로 교체 — 종료: 다른 방법으로 대체 (2026-12-25, PR #341) | 없음 |
| [T-480](tasks/T-480-map-api-py-first.md) | DONE | P1 | map-api: py 1차 채택(export CLI·health·time·quality) + `type` URI·429 코드 정렬 + pinvi/ktdm pin 갱신 PR 동반 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-310 |
| [T-474](tasks/T-474-ktdm-guard-ref.md) | DONE | P2 | ktdm: guard 호출 SHA를 채택 커밋으로 갱신 — 종료: 더 새 guard로 대체 (2026-12-25, PR #341) | T-024 |
| [T-473](tasks/T-473-ktdm-ui-partial.md) | DONE | P3 | ktdm: ui 부분 채택(StatStrip·AppErrorPanel·SectionCard; `ops-*` 잔존 허용) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-021, T-472, T-213 |
| [T-472](tasks/T-472-ktdm-tokens-adoption.md) | DONE | P2 | ktdm: tokens 채택(`@theme`→`--kt-*`·Ember 값 유지·tint 4종) + contrast baseline + 매니페스트 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-470, T-109 |
| [T-471](tasks/T-471-ktdm-poetry-to-uv.md) | DONE | P1 | ktdm: Poetry→`uv.lock`·하한 상향·CI 핀 정리 + quality baseline — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-305 |
| [T-470](tasks/T-470-ktdm-next16-react19-upgrade.md) | DONE | P1 | ktdm: Next 16·React 19·ESLint 9·Node 22 CI 업그레이드(재포맷 금지, recharts 3·`target es5` 실검증, 별도 PR) — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-005 |
| [T-467](tasks/T-467-weather-guard-ref.md) | DONE | P2 | weather: guard 호출 SHA를 채택 커밋으로 갱신 — 종료: 더 새 guard로 대체 (2026-12-25, PR #341) | T-024 |
| [T-466](tasks/T-466-weather-admin-kit-adoption.md) | DONE | P2 | weather-admin: admin-kit 채택 — 종료: 하지 않음, 부품은 UI 패키지에 있음 (2026-12-25, PR #341) | T-221 |
| [T-465](tasks/T-465-weather-navigation-sanitize.md) | DONE | P3 | weather-admin: 로컬 경로 정규화 사본을 공통 export로 교체 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-464](tasks/T-464-weather-preflight-domain-css.md) | DONE | P2 | weather: preflight 활성화 + 잔존 도메인 CSS `@layer components` + 마커 색 토큰화 + 셸 문서-코드 불일치 해소 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-463 |
| [T-463](tasks/T-463-weather-shell-panels-forms-login.md) | DONE | P1 | weather: 셸/패널·표/폼·로그인 → common 컴포넌트 3분할 PR, 해당 CSS 절 삭제 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-462, T-213 |
| [T-462](tasks/T-462-weather-tailwind-v4-intro.md) | DONE | P1 | weather: Tailwind v4 도입(theme+utilities, preflight 제외) + `@theme inline` 1:1 매핑 — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-460, T-461 |
| [T-461](tasks/T-461-weather-tokens-css-swap.md) | DONE | P0 | weather: `app/tokens.css` → `@kor-travel/tokens/tokens.css` + `aliases/map-vocabulary.css` + navy·`--rail`·font 오버라이드 + 매니페스트(6폭 diff 0 evidence) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-109 |
| [T-460](tasks/T-460-weather-next16-vitest4-node22.md) | DONE | P1 | weather: Next 16·Vitest 4·Node 22 CI·eslint-config-next 16·`moduleResolution: bundler`·react-query 미사용 정리·CI vitest/mypy 추가(별도 PR) — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-005 |
| [T-454](tasks/T-454-concierge-ui-v02.md) | DONE | P2 | concierge: ui v0.2 채택(18종 shim·base-ui 1.8·`render` 9줄) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-021, T-453, T-213 |
| [T-453](tasks/T-453-concierge-theme-tokens.md) | DONE | P1 | concierge: hex fallback 블록 제거 → `@config`→`@theme inline` → `--ktc-*`를 `--kt-*` 오버라이드로 + contrast baseline + 매니페스트 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-451, T-109 |
| [T-451](tasks/T-451-concierge-ci-dockerfile.md) | DONE | P0 | concierge: CI 신설(재사용 워크플로 호출·versions-check) + production `frontend/Dockerfile` 정리 — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-401, T-450 |
| [T-450](tasks/T-450-concierge-pyproject-uvlock.md) | DONE | P0 | concierge: `pyproject.toml`·`uv.lock`(`mcp<2` blocked)·ruff/mypy baseline 도입 — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-305 |
| [T-444](tasks/T-444-geo-baseui-ui-v02.md) | DONE | P2 | geo: radix→base-ui 이관(12파일·`asChild` 17곳) + ui v0.2 채택(셀렉터 diff evidence; VirtualTable 잔류) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-443, T-441, T-213 |
| [T-443](tasks/T-443-geo-react19.md) | DONE | P2 | geo: React 19 업그레이드(ADR-019 갱신, 별도 PR, 실검증) — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-440 |
| [T-441](tasks/T-441-geo-theme-unify-tokens.md) | DONE | P1 | geo: `@config` 실효값 빌드 검증 → `@theme` 단일화·`tailwind.config.ts` 삭제 → tokens 채택(`--ui-*` 별칭 유지) + contrast baseline + 매니페스트 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-109 |
| [T-440](tasks/T-440-geo-node22-uvlock.md) | DONE | P1 | geo: Node 22 CI + `uv.lock` 도입 + pre-commit rev 정렬 — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-005 |
| [T-436](tasks/T-436-transport-guard-ref.md) | DONE | P2 | transport: guard 호출 SHA를 채택 커밋으로 갱신 — 종료: 더 새 guard로 대체 (2026-12-25, PR #341) | T-024 |
| [T-435](tasks/T-435-transport-admin-kit-adoption.md) | DONE | P2 | transport-admin: admin-kit 채택 — 종료: 하지 않음, 부품은 UI 패키지에 있음 (2026-12-25, PR #341) | T-221 |
| [T-434](tasks/T-434-transport-navigation-sanitize.md) | DONE | P3 | transport-admin: 로컬 경로 정규화 사본을 공통 export로 교체 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-433](tasks/T-433-airport-ts7-exception-hygiene.md) | DONE | P2 | airport: TS 7 예외 등록·ESLint 도입 판정·절대 링크 상대화·prod placeholder 치환·`engines` 선언 — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-005 |
| [T-432](tasks/T-432-airport-small-ui.md) | DONE | P2 | airport: 소형 ui 채택(백업·collector 패널: Alert·StatStrip·SectionCard·EmptyState) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-431, T-212 |
| [T-431](tasks/T-431-airport-tokens-adoption.md) | DONE | P1 | airport: tokens 채택(alias 재매핑 유지·`dark-media.css`·contrast baseline) + 매니페스트 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-430, T-109 |
| [T-430](tasks/T-430-airport-wip-merge.md) | DONE | P0 | airport: WIP `codex/shadcn-ui-foundation` 병합(값 유지·`cn`→clsx+twMerge·devDeps 이동·Button D-09 레시피) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | 없음 |
| [T-424](tasks/T-424-pinvi-guard-ref.md) | DONE | P2 | pinvi: guard 호출 SHA를 채택 커밋으로 갱신 — 종료: 더 새 guard로 대체 (2026-12-25, PR #341) | T-024 |
| [T-422b](tasks/T-422b-pinvi-admin-ui-v02.md) | DONE | P1 | pinvi admin UI 0.2 부품 채택 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-213, T-422a |
| [T-422a](tasks/T-422a-pinvi-admin-ui-v01.md) | DONE | P1 | pinvi admin UI 0.1 소형 부품 채택 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-212, T-421 |
| [T-422](tasks/T-422-pinvi-admin-ui.md) | DONE | P1 | pinvi: ui v0.1/v0.2 채택(`AdminTable` 어댑터 유지·`cn` 재수출·44px 예외 등록·webpack 빌드) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-422a, T-422b |
| [T-421](tasks/T-421-pinvi-admin-tokens.md) | DONE | P1 | pinvi: admin `--color-admin-*`→`--kt-*` 오버라이드 + `base.scoped.css` + 매니페스트(사용자 표면 무변경 e2e) — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-420, T-109 |
| [T-415](tasks/T-415-map-admin-kit-adoption.md) | DONE | P1 | map: admin-kit 채택 — 종료: 하지 않음, 부품은 UI 패키지에 있음 (2026-12-25, PR #341) | T-221 |
| [T-413](tasks/T-413-map-framework-bump.md) | DONE | P2 | map: Next 16.3·base-ui 1.8·Playwright 1.63 상향(`verify-next-sharp.mjs`·`test_frontend_dependency_security.py`·이미지 동반, 별도 PR) — 종료: 버전 목표를 지남 (2026-12-25, PR #341) | T-005 |
| [T-412](tasks/T-412-map-ui-v02-adoption.md) | DONE | P1 | map: ui v0.2 채택(Checkbox 호출부 3파일) + `data-table.test.tsx` 이관 + `ux_lint` report — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-213, T-411 |
| [T-411](tasks/T-411-map-ui-v01-shim.md) | DONE | P1 | map: ui v0.1 소형 shim 채택 + `@source` + `verify:frontend-eslint` 집합 갱신 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-212, T-410 |
| [T-410](tasks/T-410-map-tokens-adoption.md) | DONE | P0 | map: `globals.css` → `@import "@kor-travel/tokens"` + 빈 brand 오버라이드 + 매니페스트(값 diff 0) + LICENSE 전문 복원(L9)·`license` 필드 — 종료: 1.x 채택으로 대체 (2026-12-25, PR #341) | T-109 |
| [T-403](tasks/T-403-consumer-ci-alignment.md) | DONE | P1 | 공통 CI 정렬: Node 20→22(ktdm·geo·wx)·액션 SHA 핀·`check_versions` report job 삽입·매니페스트 커밋(7 저장소) — 종료: T-518로 합침 (2026-12-25, PR #341) | T-010, T-011 |
| [T-402](tasks/T-402-visual-baseline-capture.md) | DONE | P2 | 7앱 시각 회귀 기준선 초기 캡처(앱별 evidence; 미실행 NOT_RUN) — 종료: T-108로 합침 (2026-12-25, PR #341) | 없음 |
| [T-401](tasks/T-401-reusable-workflows-quality.md) | DONE | P1 | 재사용 워크플로 3단계(`node-quality.yml`·`python-quality.yml`) + selftest(concierge CI 신설용) — 종료: T-518로 합침 (2026-12-25, PR #341) | T-010 |
| [T-313](tasks/T-313-collection-outcome-tag.md) | DONE | P3 | 수집 결과 run tag 기록 함수를 공통 Dagster 모듈에 추가 — 종료: 다른 이름으로 구현 (2026-12-25, PR #341) | T-026 |
| [T-312](tasks/T-312-auth-core-primitives.md) | DONE | P1 | Python 공용 인증 코어 프리미티브 — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-016, T-302 |
| [T-311](tasks/T-311-py-v0-2-0-release.md) | DONE | P1 | Python 0.2 모듈 rc 검증·wheel 발행 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-308, T-309, T-310 |
| [T-310a](tasks/T-310a-py-common-candidate.md) | DONE | P1 | Python 0.1 common 검증 후보 보존 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-303, T-304, T-305, T-309 |
| [T-310](tasks/T-310-py-v0-1-0-release.md) | DONE | P1 | py-v0.1.0(1차) → weather-api·map-api·airport 검증 → 정식(wheel 자산) — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-310a |
| [T-309](tasks/T-309-openapi-typegen-drift-workflows.md) | DONE | P1 | 재사용 워크플로 2단계(`openapi-drift.yml`·`typegen-drift.yml`) + selftest — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-303, T-010 |
| [T-308](tasks/T-308-api-third-tier-modules.md) | DONE | P2 | C5 errors/problem(`exclude_paths`)·C16 security_headers·C17 cors·C8 trusted_proxy·C11 testing·C10 alembic 템플릿·C15 http·C18 dagster — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-306, T-307 |
| [T-307](tasks/T-307-request-id-and-metrics.md) | DONE | P1 | C2 request_id(`trust_incoming`·형식 검증) + C3 metrics(표준 라벨·센티널·multiproc; 접두 인자) — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-304, T-310a |
| [T-306](tasks/T-306-settings-db-api-key.md) | DONE | P1 | C1 settings 베이스 + C9 db 엔진 팩토리 + C7 public_api_key — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-304, T-310a |
| [T-305](tasks/T-305-quality-baseline.md) | DONE | P1 | C20 quality 산출물(ruff extend·mypy·import-linter·pre-commit·CI 템플릿; format 미포함) + common 자기 적용 — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-302 |
| [T-304](tasks/T-304-health-and-time.md) | DONE | P1 | C4 health(`/health`·`/readyz`·`/version`·alias 옵션) + C13 time — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-302 |
| [T-303](tasks/T-303-openapi-export-cli.md) | DONE | P0 | C12 openapi export CLI(`--check`·profile 콜백·결정적 직렬화) + typegen 규약 템플릿 — 종료: ADR-020으로 대체 (2026-12-25, PR #341) | T-302 |
| [T-302](tasks/T-302-python-package-skeleton.md) | DONE | P0 | packages/py/kor-travel-common 골격(hatchling·extras·3.11 문법 검사·uv.lock·starlette 0.4x/1.6 CI 매트릭스) + `docs/standards/backend-stack.md` 확정 — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-003 |
| [T-027](tasks/T-027-standards-after-reclassification.md) | DONE | P1 | 재분류 결정을 표준 문서에 반영(backend-stack·openapi·ci-deploy·ui-contract) — 완료 (2026-12-25, PR #346) | T-022 |
| [T-301](tasks/T-301-openapi-standard.md) | DONE | P0 | docs/standards/openapi.md 확정 + `openapi-exceptions.yaml` 초기 등록 + 헤더·X-Request-ID 형식 규칙 — 종료: T-027로 합침 (2026-12-25, PR #341) | 없음 |
| [T-224](tasks/T-224-ui-admin-server-session.md) | DONE | P1 | 관리 UI 서버 세션·로그인 제한·감사·BFF 공용 모듈 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-223](tasks/T-223-shared-settings-sections.md) | DONE | P1 | 공용 설정 구역·관리자 메뉴·기준 역할 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-221](tasks/T-221-admin-kit-0-1-0-freeze.md) | DONE | P1 | admin-kit 0.1.0 동결과 선택형 산출물 등록 — 종료: 하지 않음, 부품은 UI 패키지에 있음 (2026-12-25, PR #341) | T-219, T-220 |
| [T-220](tasks/T-220-admin-kit-injected.md) | DONE | P1 | admin-kit 2차: 사전·링크 주입이 필요한 부품과 폼·오류 — 종료: 하지 않음, 부품은 UI 패키지에 있음 (2026-12-25, PR #341) | T-219 |
| [T-219](tasks/T-219-admin-kit-package-self-contained.md) | DONE | P1 | 선택형 패키지 admin-kit 골격과 앱 의존이 없는 부품 — 종료: 하지 않음, 부품은 UI 패키지에 있음 (2026-12-25, PR #341) | T-022 |
| [T-217](tasks/T-217-login-hydration-readiness.md) | DONE | P1 | 로그인 폼 hydration 준비 경계 — 완료 (2026-12-25, PR #341) | T-215 |
| [T-216](tasks/T-216-dagster-operations.md) | DONE | P1 | 공용 Dagster 운영 화면 — 완료 (2026-12-25, PR #341) | T-215 |
| [T-214](tasks/T-214-ui-login-widget-contract.md) | DONE | P1 | 공용 로그인 위젯·상태 계약 — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-210, T-213a |
| [T-213a](tasks/T-213a-ui-v0-2-common-candidate.md) | DONE | P1 | UI `v0.2.0` common 검증 후보 보존 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-208, T-209, T-210, T-212a |
| [T-213](tasks/T-213-ui-v0-2-0-release.md) | DONE | P1 | ui `v0.2.0`(Button·overlay·Table·DataTable·Pager·Copy/Json/Detail·Header/Form) rc → 정식 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-212, T-213a |
| [T-212a](tasks/T-212a-ui-common-candidate.md) | DONE | P1 | UI 0.1 common 검증 후보 보존 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-203, T-204, T-109a |
| [T-212](tasks/T-212-ui-v0-1-0-release.md) | DONE | P1 | ui `v0.1.0` rc → map + pinvi admin(L6) 또는 airport 검증 → 정식 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-212a, T-109 |
| [T-211](tasks/T-211-ui-registry-channel-drift.md) | DONE | P3 | 레지스트리 채널(셸 골격·로그인 페이지·playwright 기준선 템플릿) + `tools/ui_drift.py`(npm 소비자 로컬 패치 탐지) — 종료: 하지 않음 (2026-12-25, PR #341) | T-214 |
| [T-210](tasks/T-210-ui-admin-header-form.md) | DONE | P2 | AdminPageHeader·AdminSkipLink·AdminRailGrid + FormFieldInput/FormSelect/FormTextArea + form-validation(헤드리스) — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-206 |
| [T-209](tasks/T-209-ui-copy-json-detail-status.md) | DONE | P2 | CopyButton·JsonViewer·DetailList(`onNotify` 주입)·StatusBadge(사전 주입형) — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-206 |
| [T-208](tasks/T-208-ui-data-table-pager.md) | DONE | P1 | DataTable(manualSorting 기본 true·removal·testid·sr-only·4상태) + OffsetPager/CursorPager — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-206 |
| [T-206](tasks/T-206-ui-overlay-table-checkbox.md) | DONE | P1 | overlay 세트(Dialog(hasUnsavedInput·viewportProps)·AlertDialog·Popover·Tooltip·Tabs·Breadcrumb·HelpTip) + Table primitive + native Checkbox — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-205 |
| [T-205](tasks/T-205-ui-button-error-panel.md) | DONE | P1 | Button(D-09 계약)·AppErrorPanel·error-recovery — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-203, T-212a |
| [T-204](tasks/T-204-ui-contract-standard.md) | DONE | P0 | docs/standards/ui-contract.md 확정(data-slot·testid·heading·sr-only·geo 셀렉터 대응·SemVer 0.x) — 종료: T-027로 합침 (2026-12-25, PR #341) | T-203 |
| [T-203](tasks/T-203-ui-small-components.md) | DONE | P0 | ui 1차 소형 13종(Badge·Skeleton·Separator·Card·Alert·Input·Textarea·NativeSelect·Field·EmptyState·SectionCard·FilterBar·StatStrip) + 단위 테스트(vitest+RTL+jsdom) — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-201 |
| [T-201](tasks/T-201-ui-package-skeleton.md) | DONE | P0 | packages/ui 골격(ESM·d.ts·subpath exports·`'use client'`/`'use no memo'` 보존·peer react ^19·인라인 아이콘·`cn` extendTailwindMerge·noUncheckedIndexedAccess) + base-ui 사실 확인 3건 기록 + pack 스모크(webpack/Turbopack) — 종료: 1.x 구현으로 대체 (2026-12-25, PR #341) | T-109a |
| [T-109a](tasks/T-109a-tokens-common-candidate.md) | DONE | P1 | tokens 0.1 common 검증 후보 보존 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-101, T-102, T-103, T-104, T-010 |
| [T-109](tasks/T-109-tokens-v0-1-0-release.md) | DONE | P1 | tokens `v0.1.0-rc.1` → map·weather 검증 → `tokens-v0.1.0` 정식 + SHA256SUMS — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-109a, T-010a |
| [T-107](tasks/T-107-frontend-stack-templates.md) | DONE | P1 | docs/standards/frontend-stack.md 확정 + `templates/eslint/*.mjs`·tsconfig base·postcss·components.json 조각 — 종료: T-027로 합침 (2026-12-25, PR #341) | T-003 |
| [T-106](tasks/T-106-responsive-web-standard.md) | DONE | P1 | docs/standards/responsive-web.md 확정 — 종료: T-027로 합침 (2026-12-25, PR #341) | 없음 |
| [T-105](tasks/T-105-ux-guide-standard.md) | DONE | P1 | docs/standards/ux-guide.md 확정(UX-Gn.m·MUST/SHOULD·C1~C22·baseline·예외) — 종료: T-027로 합침 (2026-12-25, PR #341) | 없음 |
| [T-026](tasks/T-026-python-version-rule.md) | DONE | P2 | Python 공통 패키지의 버전 올림 규칙 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-022](tasks/T-022-ledger-reality-reconcile.md) | DONE | P0 | UI·Python task 원장을 실물과 대조해 재분류 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-014](tasks/T-014-ports-130xx.md) | DONE | P3 | common 테스트 fixture 포트 점검 + ktdm sibling 포트 문서 정합성 요청 — 완료 (2026-12-25, PR #341) | 없음 |
| [T-010a](tasks/T-010a-external-consumer-smoke.md) | DONE | P1 | 승인 소비자 2곳의 tokens 후보 dispatch 검증 — 종료: 1.x 발행으로 대체 (2026-12-25, PR #341) | T-010, T-109a |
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
