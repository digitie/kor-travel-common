# PROVENANCE

이 문서는 다른 저장소에서 common으로 옮겨 온 파일군의 원천·커밋·경로·라이선스·수정 여부를 파일군 단위로 기록한다(브리프 D-17, ADR-004; 형식은 `docs/survey/cross/licensing.md` §2.3). 고지·검사 구현 task는 T-003이다. 파일 단위 표기는 각 파일의 SPDX 헤더 `Origin:`/`Derived-From:`/`Modified:` 행이 정본이고, 이 표는 그 색인이다. 마지막 갱신 2026-12-17.

## 규칙

1. 코드·문서·CSS를 다른 저장소에서 옮기기 **전에** 이 표에 행을 추가한다. 행이 없는 이식은 리뷰 `P0`(라이선스 위반 후보)다.
2. 원천 커밋은 40자 또는 7자 이상 short hash로 적고, 경로는 원천 저장소 상대 경로다. 여러 파일이면 디렉터리 + 개수.
3. 추출 규칙(D-17): GPL 원천(map·weather·airport)은 그대로 옮기고 `Origin:`을 남긴다. geo(`GPL-3.0-only`) 유래는 헤더에 `GPL-3.0-only`를 병기하고 권리자가 `-or-later`로 재선언하기 전까지 유지한다(O-20). MIT 원천(concierge·docker-manager)은 MIT 고지를 [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md) 또는 헤더에 보존한다. shadcn CLI 생성물은 MIT 고지(`Derived-From: shadcn/ui`)를 단다.
4. 금지 원천: pinvi 전체(L6 결정 전, B1), pinvi 벤더 tgz·`maplibre-vworld-*` 소스(영구, B2), Hallmark `SKILL.md` 본문(B3), `python-*-api`·`python-kraddr-base` 코드(의존만). concierge `AppShell.tsx`·`globals.css`의 map 참조는 diff로 복사 여부를 확정한 뒤에만 기록한다(B4).
5. 수정 열에는 "없음" 또는 바꾼 점의 요약과 날짜를 적고, 원천이 바뀌어도 이 표의 기존 행은 고치지 않는다(재이식은 새 행).
6. 앱 사본과의 drift 비교는 선두 주석 블록(SPDX·Hallmark 스탬프)을 정규화한 뒤 수행한다(D-17).

## 표

| ID | common 파일군 | 원천 저장소 | 커밋 | 원천 경로 | 원천 라이선스 | 수정 | 근거 |
|---|---|---|---|---|---|---|---|
| PV-080 | `packages/ui/src/notifications.tsx` | kor-travel-weather | `49547bc36a2c96dc034d8664dc54f65c3c661e25` | `packages/kor-travel-weather-admin/frontend/components/ui/sonner.tsx` | GPL-3.0-or-later | 알림 표시 기본값을 렌더러에서 분리(2026-12-14) | [화면 공통화](docs/evidence/releases/shared-patterns.md) |
| PV-090 | `packages/ui/src/ops-sample-reader.ts` | kor-travel-map | `d9ab353f228cb193eb636380b06662a03349454d` | `packages/kor-travel-map-admin/frontend/src/app/ops/logs/console.ts` | GPL-3.0-or-later | 공개 열 가림과 원천별 표본 병합, 첫 쪽 복귀 및 선택적 재사용을 공용화(2026-12-14) | [Map 로그 검토](docs/evidence/releases/ops-console-1.0-adoption.md#map) |
| PV-091 | `packages/ui/test/ops-sample-reader.test.ts` | kor-travel-map | `d9ab353f228cb193eb636380b06662a03349454d` | `packages/kor-travel-map-admin/frontend/src/app/ops/logs/console.test.ts` | GPL-3.0-or-later | 원천별 조회와 커서 검증을 분리하고 접근 거절, 만료, 동시 조회 회귀 시험을 추가(2026-12-14) | [Map 로그 검토](docs/evidence/releases/ops-console-1.0-adoption.md#map) |
| PV-092 | `packages/py/kor-travel-common/src/kortravelcommon/ops/action_handler.py` | kor-travel-geo | `a75deb2f54dbd572d038ccbd294d5e5b07658db8` | `src/kortravelgeo/api/ops_rest.py` | GPL-3.0-only | 사용자별 동작 권한과 확인 단계, 멱등 처리 및 결과 조회를 주입형 라우터로 분리(2026-12-14) | [T-330](docs/evidence/releases/shared-access.md) |
| PV-093 | `packages/py/kor-travel-common/src/kortravelcommon/ops/dagster_actions.py` | kor-travel-geo | `a75deb2f54dbd572d038ccbd294d5e5b07658db8` | `src/kortravelgeo/api/ops_rest.py` | GPL-3.0-only | 저장소·위치와 앱 상태 조건을 주입하고 실행·스케줄·센서 제어를 공용화(2026-12-14) | [T-330](docs/evidence/releases/shared-access.md) |
| PV-094 | `packages/py/kor-travel-common/src/kortravelcommon/ops/failure_actions.py` | kor-travel-geo | `a75deb2f54dbd572d038ccbd294d5e5b07658db8` | `src/kortravelgeo/api/ops_rest.py` | GPL-3.0-only | 실패 서명 잠금과 확인·음소거 동작을 공용 원장 상태 제약에 맞게 변경(2026-12-14) | [T-330](docs/evidence/releases/shared-access.md) |
| PV-056 | `packages/ui/src/error-recovery.ts` | kor-travel-geo | `bd558ad35dc35cad87ed1a0698711fdcc19e3a98` | `kor-travel-geo-ui/lib/error-recovery.ts` | GPL-3.0-only | 런타임 오류 분류를 이식하고 앱별 저장소 키·재시도 간격 및 페이지 이탈·복귀 처리를 통합(2026-12-14) | [T-330 #01](docs/evidence/releases/shared-recovery.md) |
| PV-050 | `packages/py/kor-travel-common/src/kortravelcommon/ops/log_query.py` | kor-travel-geo | `c56b72b80ce766e04e9b63c699413e6873a07588` | `src/kortravelgeo/api/ops_logs.py` | GPL-3.0-only | 원천·가림 주입과 한도·집계 선택(2026-12-14) | [T-329](docs/tasks/T-329-ops-log-console.md) |
| PV-084 | `packages/py/kor-travel-common/src/kortravelcommon/ops/grouped_alerts.py` | kor-travel-geo | `a75deb2f54dbd572d038ccbd294d5e5b07658db8` | `src/kortravelgeo/api/ops_bridge.py` | GPL-3.0-only | 집계 저장소의 예약·결과 갱신을 스키마 주입형으로 분리하고 회차 검사 추가(2026-12-14) | T-330 |
| PV-085 | `packages/py/kor-travel-common/src/kortravelcommon/ops/failure_processor.py` | kor-travel-map | `d9ab353f22` | `packages/kor-travel-map-api/src/kortravelmap/api/ops_failures.py` | GPL-3.0-or-later | 재발·음소거 판정과 지수 지연을 정책별로 분리하고 비동기 전달 절차 추가(2026-12-14) | T-330 |
| PV-051 | `packages/py/kor-travel-common/src/kortravelcommon/ops/log_models.py` | kor-travel-geo | `c56b72b80ce766e04e9b63c699413e6873a07588` | `src/kortravelgeo/api/ops_models.py` | GPL-3.0-only | 선택적 목록·타임라인 응답 분리(2026-12-14) | [T-329](docs/tasks/T-329-ops-log-console.md) |
| PV-052 | `packages/ui/src/shared-fields.tsx` | kor-travel-map | `9911f3a670854cbab08d71cc58947b42dc7a4759` | `packages/kor-travel-map-admin/frontend/src/components/ui` | GPL-3.0-or-later | 폼 4개 파일의 라벨·도움말·오류 연결을 통합하고 입력과 메시지 슬롯을 주입(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-053 | `packages/ui/src/pagination-bar.tsx` | kor-travel-map | `9911f3a670854cbab08d71cc58947b42dc7a4759` | `packages/kor-travel-map-admin/frontend/src/components/pagination-bar.tsx` | GPL-3.0-or-later | 커서·오프셋 이동과 로딩을 통합하고 버튼과 표시 규칙을 주입(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-054 | `packages/ui/src/filter-combobox.tsx` | kor-travel-map | `9911f3a670854cbab08d71cc58947b42dc7a4759` | `packages/kor-travel-map-admin/frontend/src/components/multi-filter-combobox.tsx` | GPL-3.0-or-later | 직접 입력과 목록 선택이 검색·키보드 이동·포커스 처리를 공유하도록 분리(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-055 | `packages/ui/src/chart-runtime.tsx` | kor-travel-weather | `49547bc36a2c96dc034d8664dc54f65c3c661e25` | `packages/kor-travel-weather-admin/frontend/components/evilcharts` | GPL-3.0-or-later AND MIT (EvilCharts 파생) | 차트 3개 파일의 색상·범례·선택과 자원 정리를 통합하고 렌더러를 주입(2026-12-14) | [MIT 고지](packages/ui/THIRD_PARTY_NOTICES.md) |
| PV-070 | `packages/ui/src/stat-strip.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/stat-strip.tsx` | GPL-3.0-or-later | 숫자 형식·링크·도움말과 반응형 표시를 주입한다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-071 | `packages/ui/src/detail-list.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/detail-list.tsx` | GPL-3.0-or-later | 빈 값과 복사 가능 여부를 통합하고 앱의 표시 부품을 유지한다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-072 | `packages/ui/src/status-badge.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/status-badge.tsx` | GPL-3.0-or-later | 같은 폴더의 `status-badge-variants.ts` 기본 매핑도 통합하고 상태 사전은 앱에 남겼다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-073 | `packages/ui/src/empty-filter.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components` | GPL-3.0-or-later | 빈 상태와 필터의 색상·명시적 라벨 연결 방식을 선택할 수 있게 했다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-074 | `packages/ui/src/copy-button.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/copy-button.tsx` | GPL-3.0-or-later | 복사 상태와 타이머를 공유하고 실패 시 안내를 앱에 위임한다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-075 | `packages/ui/src/help-tip.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/help-tip.tsx` | GPL-3.0-or-later | 도움말의 포커스 복귀 정책·클릭 전용 모드와 포털 표현을 분리했다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-076 | `packages/ui/src/confirm-dialog.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/confirm-dialog.tsx` | GPL-3.0-or-later | 동사 검증·대기 중 약속의 취소와 트리거 확인창을 분리한다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-077 | `packages/ui/src/selectable-row.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/selectable-row.tsx` | GPL-3.0-or-later | 목록 키보드 이동과 비활성 행 처리를 공통 모듈로 옮겼다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-078 | `packages/ui/src/app-error-panel.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/app-error-panel.tsx` | GPL-3.0-or-later | 복구 상태와 오류 문구를 공유하고 셸별 표현을 보존한다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-079 | `packages/ui/src/json-viewer.tsx` | kor-travel-weather | `7e6d4bd0a7cdcc69d0c2787eebe66670a1590250` | `packages/kor-travel-weather-admin/frontend/components/json-viewer.tsx` | GPL-3.0-or-later | 빈 값과 복사 가능 여부를 통합하고 앱의 표시 부품을 유지한다(2026-12-14) | [T-330](docs/tasks/T-330-shared-defaults.md) |
| PV-018 | `packages/ui/src/map-controls.tsx` | kor-travel-map | `974e2d025` | `packages/kor-travel-map-admin/frontend/src/app/features/features-client.tsx` | GPL-3.0-or-later | Feature 필터·탭·상세 작업면을 공용 API로 추출(2026-10-24) | [계약·세 소비자 채택](docs/standards/map-controls.md) |
| PV-019 | `packages/ui/map-controls.css` | kor-travel-map | `974e2d025` | `packages/kor-travel-map-admin/frontend/src/app/features/features-client.tsx` | GPL-3.0-or-later | Feature 작업면과 button·tabs·native-select 치수를 공용 범위로 구성(2026-10-24) | [계약·검증](docs/standards/map-controls.md) |
| PV-001 | `tools/validate_plan.py` | canview | `1f93b8adb34a48537db69b950c8a99ce89859760` | `tools/validate_plan.py` | GPL-3.0(원문, 버전 미지정) → common `GPL-3.0-or-later`(권리자 동일) | docstring 1줄("G0–G6 통과" → "gate 통과"), 파서·규칙 무변경 (2026-09-06) | `docs/survey/cross/canview-structure-checklist.md` §1.2 |
| PV-002 | `tools/validate_document_links.py` | canview | `1f93b8a` | `tools/validate_document_links.py` | 동상 | 대상 경로(`docs/`·`packages/`·`tools/`·`templates/`·`tests/`·루트) 변경, 절대 경로 링크를 오류로 판정, 공백 포함 target(산문)·inline code span 제외 — 사실상 재작성 (2026-09-06) | 동상 §1.2·§4.3 |
| PV-003 | `tests/test_plan_validation.py` | canview | `1f93b8a` | `tests/test_plan_validation.py` | 동상 | 모듈명 `canview_plan_validation` → `kor_travel_common_plan_validation`, tempdir prefix; 기존 35 tests 보존 + 완료 날짜·PR 제목 회귀 1건 추가·출처 헤더 (2026-09-06) | 동상 §1.2·§4.2 |
| PV-004 | `docs/reviews/adversarial/TEMPLATE.md` | canview | `1f93b8a` | `docs/reviews/adversarial/TEMPLATE.md` | 동상 | 없음(diff 0) | 동상 §1.2 |
| PV-005 | `docs/tasks-rule.md`, `docs/tasks-done.md`, `docs/tasks/README.md`, `docs/runbooks/README.md`, `docs/runbooks/documentation-maintenance.md`, `docs/runbooks/agent-failure-patterns.md`, `docs/reviews/README.md`, `.gitignore`, `.gitattributes` | canview | `1f93b8a` | 동일 경로 9개 | 동상 | 도메인 치환(ID 대역·5열 문법·standards 행·Node/Python ignore·전역 LF); 변경 줄 수는 checklist §1.2 표 | 동상 §1.2 |
| PV-006 | `docs/runbooks/agent-workflow.md`, `docs/resume.md`(5절 구조), `docs/journal.md`(항목 형식·검증 표), `CHANGELOG.md`(형식), `AGENTS.md`·`SKILL.md`·`docs/README.md`(절 구조) | canview | `1f93b8a` | `docs/runbooks/agent-workflow.md`, `docs/resume.md`, `docs/journal.md`, `CHANGELOG.md`, `AGENTS.md`, `SKILL.md`, `docs/README.md` | 동상 | 절 제목·규칙 어휘만 채택하고 본문은 kor-travel-common으로 전면 치환(2026-09-06) | 동상 §2·§3, `docs/survey/cross/docs-conventions.md` §3 |
| PV-007 | `templates/agent-config/codex.config.toml` | kor-travel-geo | `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` | `.codex/config.toml` | GPL-3.0-only | common 설명·SPDX 헤더 추가, 설정 본문 동일 (2026-09-07 확인) | [설정 고지](templates/agent-config/README.md) |
| PV-008 | `templates/agent-config/antigravity.json` | kor-travel-geo | `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` | `antigravity.json` | GPL-3.0-only | 없음(정규화 JSON 동일) (2026-09-07 확인) | [설정 고지](templates/agent-config/README.md) |
| PV-009 | `templates/agent-config/claude.json` | kor-travel-geo | `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` | `claude.json` | GPL-3.0-only | 없음(정규화 JSON 동일) (2026-09-07 확인) | [설정 고지](templates/agent-config/README.md) |
| PV-010 | `templates/agent-config/mcp.json` | kor-travel-geo | `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` | `.mcp.json` | GPL-3.0-only | 없음(정규화 JSON 동일) (2026-09-07 확인) | [설정 고지](templates/agent-config/README.md) |
| PV-011 | `templates/agent-config/opencode.json` | kor-travel-geo | `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` | `opencode.json` | GPL-3.0-only | instructions 추가·키 정렬 (2026-09-07 확인) | [설정 고지](templates/agent-config/README.md) |
| PV-012 | `templates/agent-config/gemini.mcp.json` | kor-travel-geo | `1d9d74d3a852bbaaa09144b75bb69b99a58a6002` | `antigravity.json` | GPL-3.0-only | filesystem 항목 제거 (2026-09-07 확인) | [설정 고지](templates/agent-config/README.md) |
| PV-013 | `packages/tokens/tokens.css` | kor-travel-map | `c494e227e010565be295de3f9670b2f7c8c20944` | `packages/kor-travel-map-admin/frontend/src/app/globals.css` | GPL-3.0-or-later | semantic 토큰·다크 값·형태·모션 값을 추출해 `--kt-*` 이름과 공개 패키지 계약에 맞게 재구성. 의미·접근성 규칙은 같은 커밋의 `packages/kor-travel-map-admin/frontend/design.md`와 대조 (2026-09-07) | [T-101](docs/tasks/T-101-tokens-package.md), [디자인 토큰 조사](docs/survey/cross/design-tokens.md) §3.2·§3.6 |
| PV-014 | `packages/tokens/examples/weather-overrides.css` | kor-travel-weather | `6003da995fa4b35799f9dadc406c6ba2878bfbae` | `packages/kor-travel-weather-admin/frontend/app/tokens.css` | GPL-3.0-or-later | weather light/dark 값을 `--kt-*` 앱 오버라이드와 비배포 `--space-*` 호환 예제로 재표현. 원천 파일은 수정하지 않으며 실제 이관·6폭 diff는 T-461 범위 (2026-09-07) | [T-102](docs/tasks/T-102-map-vocabulary-shim.md), [weather 토큰 조사](docs/survey/inventory/kor-travel-weather.md) §3.1 |
| PV-020 | `packages/ui/src/alert-dialog.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/alert-dialog.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결; 2026-11-12 viewport 제한·내부 스크롤·단일 overlay 전달·unstyled 표현 선택 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-021 | `packages/ui/src/alert.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/alert.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-022 | `packages/ui/src/badge.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/badge.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-023 | `packages/ui/src/breadcrumb.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/breadcrumb.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-024 | `packages/ui/src/button.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/button.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-025 | `packages/ui/src/card.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/card.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-026 | `packages/ui/src/checkbox.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/checkbox.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-027 | `packages/ui/src/collapsible.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/collapsible.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-028 | `packages/ui/src/dialog.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/dialog.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결; 2026-11-12 viewport 제한·내부 스크롤·반응형 크기별 폭·단일 overlay 전달·unstyled 표현 선택 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-029 | `packages/ui/src/dropdown-menu.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/dropdown-menu.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-030 | `packages/ui/src/input.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/input.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-031 | `packages/ui/src/label.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/label.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-032 | `packages/ui/src/native-select.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/native-select.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-033 | `packages/ui/src/popover.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/popover.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-034 | `packages/ui/src/progress.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/progress.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-035 | `packages/ui/src/select.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/select.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-036 | `packages/ui/src/separator.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/separator.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-037 | `packages/ui/src/skeleton.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/skeleton.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-038 | `packages/ui/src/switch.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/switch.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-039 | `packages/ui/src/table.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/table.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결; TableRow 색상 전환에서 outline 제외 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-040 | `packages/ui/src/tabs.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/tabs.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-041 | `packages/ui/src/textarea.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/textarea.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-042 | `packages/ui/src/tooltip.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/tooltip.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-043 | `packages/ui/src/scroll-area.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/scroll-area.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-044 | `packages/ui/src/accordion.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/accordion.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-045 | `packages/ui/src/field.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/field.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-046 | `packages/ui/src/empty.tsx` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/empty.tsx` | MIT 파생 | 공통 경로·아이콘·계약 연결 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-047 | `packages/tokens/shadcn-tailwind.css` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `packages/shadcn/src/tailwind.css` | MIT 파생 | 공식 eject 원문 CSS에 출처 헤더만 추가 | [MIT 고지](packages/tokens/SHADCN_LICENSE) |
| PV-048 | `packages/ui/src/button-variants.ts` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/button.tsx` | MIT 파생 | 순수 CVA 정의를 서버용 모듈로 분리 | [MIT 고지](packages/ui/SHADCN_LICENSE) |
| PV-049 | `packages/ui/src/badge-variants.ts` | shadcn-ui/ui | `dd41d19e2f80ff6891951f7ced74c2c9a650b065` | `apps/v4/registry/bases/radix/ui/badge.tsx` | MIT 파생 | 순수 CVA 정의를 서버용 모듈로 분리 | [MIT 고지](packages/ui/SHADCN_LICENSE) |

| PV-015 | `packages/ui/src/dagster-operations.tsx` | kor-travel-weather | `5da6e15` | `packages/kor-travel-weather-admin/frontend/app/admin/dagster/page.tsx` | GPL-3.0-or-later | 날씨 조회·label·URL·페이지 헤더를 제거하고 주입형 표시 컴포넌트와 자체 실행 상한 판정으로 추출(2026-10-04) | [T-216](docs/tasks/T-216-dagster-operations.md) |
| PV-016 | `packages/ui/src/dagster-model.ts` | kor-travel-weather | `5da6e15` | `packages/kor-travel-weather-admin/frontend/lib/dagster.ts` | GPL-3.0-or-later | provider label·HTTP 조회를 제외하고 공용 타입/표시 함수와 선택 실행 상한으로 추출(2026-10-04) | [T-216](docs/tasks/T-216-dagster-operations.md) |

| PV-017 | `packages/py/kor-travel-common/src/kortravelcommon/deadline.py` | kor-travel-weather | `5da6e15` | `packages/kor-travel-weather-dagster/src/kortravelweather_dagster/external_weather.py` | GPL-3.0-or-later | provider 없이 동기 callable에 적용하는 대기 상한/오류 계약으로 추출(2026-10-04) | [T-319](docs/tasks/T-319-dagster-recovery.md) |
| PV-057 | `packages/py/kor-travel-common/src/kortravelcommon/dagster_active.py` | kor-travel-geo | `bd558ad35dc35cad87ed1a0698711fdcc19e3a98` | `kor-travel-geo-dagster/src/kortravelgeo_dagster/recovery.py` | GPL-3.0-only | 활성 실행 판정과 조회 실패 시 발화 보류를 통합했다(2026-12-14) | [작업 정의 비교](docs/evidence/releases/shared-dagster-jobs.md) |
| PV-058 | `packages/py/kor-travel-common/src/kortravelcommon/dagster_monitoring.py` | kor-travel-geo | `bd558ad35dc35cad87ed1a0698711fdcc19e3a98` | `src/kortravelgeo/api/ops_bridge.py` | GPL-3.0-only | 앱별 오류 분류와 위치 검증을 분리하고 종료 로그 재시도를 통합했다(2026-12-14) | [작업 정의 비교](docs/evidence/releases/shared-dagster-jobs.md) |
| PV-059 | `packages/py/kor-travel-common/tests/ops/test_dagster_monitoring.py` | kor-travel-geo | `bd558ad35dc35cad87ed1a0698711fdcc19e3a98` | `src/kortravelgeo/api/ops_bridge.py` | GPL-3.0-only | 실패 선택·서명·재시도 경계를 독립적으로 검증한다(2026-12-14) | [작업 정의 비교](docs/evidence/releases/shared-dagster-jobs.md) |
| PV-060 | `packages/py/kor-travel-common/src/kortravelcommon/dagster_deadline.py` | kor-travel-transport | `25415235e9dd9172e50fce7f6cee60229a965313` | `backend/app/dagster/recovery.py` | GPL-3.0 원문 | 실행 시간 계산과 메타데이터 판정을 분리하고 회수 정책은 호출자에 둔다(2026-12-14) | [작업 정의 비교](docs/evidence/releases/shared-dagster-jobs.md) |
| PV-061 | `packages/py/kor-travel-common/tests/test_dagster_deadline.py` | kor-travel-map | `9911f3a670854cbab08d71cc58947b42dc7a4759` | `packages/kor-travel-map-dagster/tests/test_mois_chunked_load.py` | GPL-3.0-or-later | 실행 시간과 소유권 확인의 경계 조건을 독립적으로 검증한다(2026-12-14) | [작업 정의 비교](docs/evidence/releases/shared-dagster-jobs.md) |
| PV-062 | `packages/py/kor-travel-common/src/kortravelcommon/dagster_jobs.py` | kor-travel-geo | `bd558ad35dc35cad87ed1a0698711fdcc19e3a98` | `kor-travel-geo-dagster/src/kortravelgeo_dagster/recovery.py` | GPL-3.0-only | 작업 등록, 실행 정책 적용, asset graph 재사용을 통합했다(2026-12-14) | [작업 정의 비교](docs/evidence/releases/shared-dagster-jobs.md) |
| PV-100 | `packages/py/kor-travel-common/src/kortravelcommon/backoff.py` | kor-travel-weather | `7e6d4bd` | `src/kortravelweather/providers/base.py` | GPL-3.0-or-later | 시간대 없는 날짜의 UTC 해석을 선택 사항으로 통합 (2026-12-14) | T-330 |
| PV-101 | `packages/py/kor-travel-common/src/kortravelcommon/pg_errors.py` | kor-travel-map | `d9ab353` | `src/kortravelmap/infra/failure_summary.py` | GPL-3.0-or-later | 명시적 예외 사슬 순서·깊이를 분리 (2026-12-14) | T-330 |
| PV-102 | `packages/ui/src/admin-logout.ts` | kor-travel-map | `16d3683997945496bb3f54c9eefddb2447006afb` | `packages/kor-travel-map-admin/frontend/src/lib/admin-auth-events.ts` | GPL-3.0-or-later | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-103 | `packages/ui/src/admin-status.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/lib/status-label.ts` | GPL-3.0-or-later | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-104 | `packages/ui/src/echarts-brush.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/components/evilcharts/ui/echarts-brush.tsx` | GPL-3.0-or-later AND MIT | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-105 | `packages/ui/src/echarts-dot.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/components/evilcharts/ui/echarts-dot.tsx` | GPL-3.0-or-later AND MIT | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-106 | `packages/ui/src/echarts-line-chart.tsx` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/components/evilcharts/charts/echarts-line-chart.tsx` | GPL-3.0-or-later AND MIT | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-107 | `packages/ui/src/echarts-line-options.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/components/evilcharts/charts/echarts-line-chart.tsx` | GPL-3.0-or-later AND MIT | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-108 | `packages/ui/src/echarts-tooltip.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/components/evilcharts/ui/echarts-tooltip.tsx` | GPL-3.0-or-later AND MIT | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-109 | `packages/ui/test/echarts-line-chart.test.tsx` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/components/evilcharts/charts/echarts-line-chart.test.ts` | GPL-3.0-or-later | 공용 구현과 소비자 설정을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-3.md) |
| PV-114 | `packages/py/kor-travel-common/src/kortravelcommon/build_inputs.py` | kor-travel-weather | `ab6a2b21010b8e443e5d5e6f12f1fc9f7fc83204` | `scripts/build-images.py` | GPL-3.0-or-later | Git 실행을 분리하고 COPY 옵션과 경로를 검사한다. Weather가 명시한 원형은 Transport `ab69bdc`다(2026-12-15) | [검증](docs/evidence/ops-followup/group-5.md) |
| PV-116 | `packages/py/kor-travel-common/src/kortravelcommon/ops/sql_freeze.py` | kor-travel-weather | `ab6a2b21010b8e443e5d5e6f12f1fc9f7fc83204` | `scripts/gen_ops_console_sql.py` | GPL-3.0-or-later | 앱별 설정과 머리말을 분리하고 UTF-8 바이트 검사를 적용했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-5.md) |
| PV-110 | `packages/ui/src/address-refresh-browser-test.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/e2e/address-refresh.spec.ts` | GPL-3.0-or-later | 시나리오와 서버 구동을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-4.md) |
| PV-111 | `packages/ui/src/address-refresh-delay.ts` | kor-travel-weather | `e88ec2b3a8c6af4dd3398814941268229d19d0ef` | `packages/kor-travel-weather-admin/frontend/e2e/fixtures/native-delay-proxy.mjs` | GPL-3.0-or-later | 시나리오와 서버 구동을 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-4.md) |
| PV-118 | `packages/ui/src/address-refresh.tsx` | kor-travel-weather | `ab6a2b21010b8e443e5d5e6f12f1fc9f7fc83204` | `packages/kor-travel-weather-admin/frontend/components/address-refresh.tsx` | GPL-3.0-or-later | 응답 확인과 조회 취소, 수동 예약 및 최근 결과 표를 공유한다(2026-12-15) | [검증](docs/evidence/ops-followup/admin-206.md) |
| PV-117 | `packages/ui/src/admin-feedback.tsx` | kor-travel-weather | `ab6a2b21010b8e443e5d5e6f12f1fc9f7fc83204` | `packages/kor-travel-weather-admin/frontend/components/ui/button.tsx` | GPL-3.0-or-later | 관리자 버튼 표현·링크 클래스·알림을 합치고 로딩 차단은 공용 버튼에 위임했다(2026-12-15) | [회귀 시험](packages/ui/test/admin-feedback.test.tsx) |
| PV-112 | `packages/py/kor-travel-common/src/kortravelcommon/dagster_deploy_runs.py` | kor-travel-transport | `1c52b06a44c97ff1a095e17a637d152e739bc723` | `scripts/dagster-transport-quiesce.py` | GPL-3.0 원문 | 활성 실행의 전체 응답 검사를 독립 함수로 분리했다(2026-12-15) | [검증](docs/evidence/ops-followup/group-1.md) |
| PV-119 | `packages/py/kor-travel-common/src/kortravelcommon/opening_hours.py` | kor-travel-map | `db8d46616f68b1ab316173057ad1555f0006d8ed` | `src/kortravelmap/dto/opening_hours.py` | GPL-3.0-or-later | 장소 현지 시간과 영업일, 날짜별 예외 및 원문 보존을 지원한다(2026-12-16) | [회귀 시험](packages/py/kor-travel-common/tests/test_opening_hours.py) |
| PV-120 | `packages/ui/src/admin-section-card.tsx` | kor-travel-map | `db8d46616f68b1ab316173057ad1555f0006d8ed` | `packages/kor-travel-map-admin/frontend/src/components/section-card.tsx` | GPL-3.0-or-later | 제목 단계와 좁은 카드의 동작 배치를 지원한다(2026-12-16) | [회귀 시험](packages/ui/test/admin-section-card.test.tsx) |
| PV-121 | `packages/ui/src/dialog-focus-return.ts` | kor-travel-concierge | `c016447d7e017e3974e571b9d19eb7a8b7bd25d9` | `frontend/src/lib/dialog-focus-return.ts` | GPL-3.0-or-later | 초기 초점과 호출 요소가 사라질 때의 복귀 위치를 분리했다(2026-12-16) | [회귀 시험](packages/ui/test/dialog-focus-return.test.tsx) |
| PV-122 | `packages/ui/src/map-presentation.tsx`, `packages/ui/map-presentation.css` | kor-travel-map | `db8d46616f68b1ab316173057ad1555f0006d8ed` | `packages/kor-travel-map-admin/frontend/src/components/vworld-map-view.tsx` | GPL-3.0-or-later | 타일 안내, 묶음 버튼 및 겹친 장소 선택을 공통화했다(2026-12-16) | [회귀 시험](packages/ui/test/map-presentation.test.tsx) |
| PV-140 | `packages/ui/src/admin-session.ts` | kor-travel-weather | `b54d0535` | `packages/kor-travel-weather-admin/frontend/lib/session.ts` | GPL-3.0-or-later | 앱 환경 변수·audience·쿠키 이름을 옵션으로 받고 폐기 저장소(메모리·내부 API·읽기 캐시)를 주입형으로 분리(2026-12-17) | [관리 UI 서버 세션](docs/architecture/admin-server-session.md) |
| PV-141 | `packages/ui/src/admin-login-limit.ts` | kor-travel-weather | `b54d0535` | `packages/kor-travel-weather-admin/frontend/lib/session.ts` | GPL-3.0-or-later | 메모리·내부 API 실패 제한을 같은 저장소 계약으로 묶고 동시 시도 예약을 가드로 통합(2026-12-17) | [관리 UI 서버 세션](docs/architecture/admin-server-session.md) |
| PV-142 | `packages/ui/src/admin-auth-audit.ts` | kor-travel-map | `b4489a1d7` | `packages/kor-travel-map-admin/frontend/src/lib/auth-audit.ts` | GPL-3.0-or-later | 전송 대상·헤더를 주입하고 신호를 따르지 않는 전송에도 대기 상한을 보장(2026-12-17) | [관리 UI 서버 세션](docs/architecture/admin-server-session.md) |
| PV-143 | `packages/ui/src/admin-request.ts` | kor-travel-geo | `fa8f1e7b` | `kor-travel-geo-ui/lib/request-ip.ts` | GPL-3.0-only | 프록시 단 수·공개 origin·Origin 부재 허용을 옵션으로 받고 Origin 정규화·본문 상한을 합침(2026-12-17) | [관리 UI 서버 세션](docs/architecture/admin-server-session.md) |
| PV-144 | `packages/ui/src/admin-bff.ts` | kor-travel-map | `b4489a1d7` | `packages/kor-travel-map-admin/frontend/src/lib/proxy.ts` | GPL-3.0-or-later | 허용 경로·헤더를 옵션으로 받고 세션 확인·취소·시간 초과·리디렉션 처리를 handler로 통합(2026-12-17) | [관리 UI 서버 세션](docs/architecture/admin-server-session.md) |
| PV-210 | `packages/ui/src/human-error.ts` | kor-travel-docker-manager | `917126a6adb019257562a85b41c2a00d0be30e06` | `frontend/src/lib/errors.ts` | GPL-3.0-or-later | 앱 오류 코드 사전과 예외 읽기를 주입받고 일반 상태 문구만 남겼다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-211 | `packages/ui/src/inline-error.tsx` | kor-travel-docker-manager | `917126a6adb019257562a85b41c2a00d0be30e06` | `frontend/src/components/InlineError.tsx` | GPL-3.0-or-later | 공용 Alert와 접힘 영역으로 그렸다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-212 | `packages/ui/src/admin-lists.ts` | kor-travel-map | `900b70131894a23ef8d425243ab6aba0aeb2bc10` | `packages/kor-travel-map-admin/frontend/src/lib/occurrence-key.ts` | GPL-3.0-or-later | 같은 커밋의 `src/lib/string-list.ts`와 한 진입점으로 합치고 정렬 로캘을 ko-KR로 고정했다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-213 | `packages/ui/src/refresh-button.tsx` | kor-travel-geo | `fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4` | `kor-travel-geo-ui/components/admin/shared/RefreshButton.tsx` | GPL-3.0-only | 진행 중 포커스 유지(aria-disabled)와 움직임 줄이기를 더했다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-214 | `packages/ui/src/wizard-steps.tsx` | kor-travel-geo | `fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4` | `kor-travel-geo-ui/components/admin/shared/WizardSteps.tsx` | GPL-3.0-only | 앱 CSS 대신 공용 토큰과 data-state·숨김 문구로 단계를 알린다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-215 | `packages/ui/src/issue-list.tsx` | kor-travel-geo | `fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4` | `kor-travel-geo-ui/components/admin/shared/IssueList.tsx` | GPL-3.0-only | 경고를 status로 알리고 반복 문구의 key를 분리했다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-216 | `packages/ui/src/typed-confirm-field.tsx` | kor-travel-geo | `fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4` | `kor-travel-geo-ui/components/admin/shared/TypedConfirmField.tsx` | GPL-3.0-only | 공용 Input·토큰과 주입 문구로 바꿨다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-217 | `packages/ui/src/admin-metrics.ts` | kor-travel-geo | `fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4` | `kor-travel-geo-ui/lib/metrics.ts` | GPL-3.0-only | 접두어·경로 허용 목록 주입, 시계열 상한, 본문 크기 제한과 표준 Request/Response 처리기(원천 `app/api/metrics/**/route.ts`)를 더했다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-218 | `packages/ui/src/web-vitals-beacon.ts` | kor-travel-geo | `fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4` | `kor-travel-geo-ui/components/metrics/WebVitalsReporter.tsx` | GPL-3.0-only | `next/web-vitals` 없이 콜백만 만든다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-219 | `packages/ui/src/admin-format.ts` | kor-travel-map | `900b70131894a23ef8d425243ab6aba0aeb2bc10` | `packages/kor-travel-map-admin/frontend/src/lib/format.ts` | GPL-3.0-or-later | 기본 시간대를 Asia/Seoul로 고정하고 밀리초로 보이는 숫자·무한대를 `—`로 처리한다(2026-12-17) | [관리 부품](docs/architecture/admin-parts.md) |
| PV-220 | `packages/ui/src/vworld-key.ts` | kor-travel-concierge | `69444971f764e96e5f7c7ac2f2c2323694f97f40` | `frontend/src/lib/vworld-browser-key.ts` | GPL-3.0-or-later | env 이름을 호출자가 정하고 Map·Weather의 키 판정·키 없는 배경을 합쳤다(2026-12-17) | [회귀 시험](packages/ui/test/vworld-key.test.ts) |
| PV-221 | `packages/ui/src/map-engine.tsx`, `packages/ui/map-engine.css` | kor-travel-concierge | `69444971f764e96e5f7c7ac2f2c2323694f97f40` | `frontend/src/components/VWorldMap.tsx` | GPL-3.0-or-later | 엔진 주입형 적재·WebGL 확인·상태 표시·카메라로 분리했다. 키 Provider·카메라(Concierge)와 Map·Weather·Geo(GPL-3.0-only, `isMapUsable`)·PinVi(`syncMapSize`) 보조는 파일 헤더 Derived-From에 적는다(2026-12-17) | [회귀 시험](packages/ui/test/map-engine.test.tsx) |
| PV-222 | `packages/ui/assert-no-baked-map-key.mjs` | kor-travel-concierge | `69444971f764e96e5f7c7ac2f2c2323694f97f40` | `frontend/scripts/assert-no-baked-map-key.mjs` | GPL-3.0-or-later | env 이름 인자·여러 키·심볼릭 링크 미추적·프로그램 호출을 지원한다(2026-12-17) | [회귀 시험](packages/ui/test/assert-no-baked-map-key.node.test.mjs) |
| PV-223 | `packages/ui/copy-maplibre-worker.mjs` | kor-travel-map | `b4489a1d7f75d4784286048c20edd6677270133b` | `packages/kor-travel-map-admin/frontend/scripts/copy-maplibre-worker.mjs` | GPL-3.0-or-later | 소비 앱 기준으로 maplibre-gl을 찾고 대상 경로 인자와 누락 검사를 더했다. Concierge·Weather 사본과 같은 계보다(2026-12-17) | [회귀 시험](packages/ui/test/copy-maplibre-worker.node.test.mjs) |

### 2026-09-07 출처 대조 정정

고정 canview 원문과 다시 대조한 결과 PV-001의 `validate_plan.py`는 docstring 1줄과 출처 헤더만 다르며, 완료 상세 제목과 archive 제목 일치 검사는 원본에 이미 있다. common이 이 검사를 추가했다는 이전 설명은 오기다. PV-002에는 여러 길이의 inline code backtick 처리, PV-003에는 대응 회귀 시험이 추가되었다. 원천 커밋은 그대로이며 현재 수정 고지는 파일 헤더로 확인한다.

PV-007~012는 T-013에 이미 들어 있던 geo 설정 사본을 원본과 대조해 누락된 출처를 보완한 것이다. 새 소비자 코드를 반입하지 않았다. 주석 불가 JSON의 파일별 고지는 [설정 고지](templates/agent-config/README.md)가 맡는다. 소비 저장소의 제품 코드(tokens·UI·Python)는 아직 없다. 이후 이식은 다음 PV 번호부터 행과 헤더를 함께 추가한다.

검사 대상 소스는 행마다 명시적 common 경로·원천 경로 하나씩 기록한다. `tools/check_spdx.py`는 이 색인과 헤더를 대조한다. 소스 재이식 시 이전 행 원문은 별도 이식 기록 문서에 보존·링크하고 현재 표에 같은 common 경로가 두 번 나오지 않게 한다. 수정 여부를 원격 원본과 자동 비교하거나 미등록 복사를 탐지하는 도구는 아니므로, 원본 diff와 금지 원천 검토는 이식 PR의 2인 리뷰에서 수행한다.

### 2026-10-25 공용 작업면 후속 수정

PV-018·PV-019의 원천 헤더를 보존한 채 common 고유의 opt-in 높이 전달·모바일 필터 접기·
상세 header/body 슬롯과 초점 복원을 추가했다. 추가 소비자·지도 SDK/provider 코드는 반입하지 않았다.
[공개 계약](docs/standards/map-controls.md)을 따른다.

### 2026-11-11 shadcn Radix와 공통 VirtualTable

공식 Radix Nova MIT 원문을 packages/ui/src에 이관했다. URL·조회본 SHA256·컴포넌트별 위치는 [원장](shadcn-sources.json), MIT 전문은 [고지](packages/ui/SHADCN_LICENSE)에 보존한다. 변경은 내부 import·Lucide 자리표시자 해소·로딩 계약·컨테이너 속성이다. VirtualTable 원천은 kor-travel-map@32668d003ea6a259468e03970bd167359c19ecdb의 packages/kor-travel-map-admin/frontend/src/components/ui/data-table.tsx이며 TanStack9·공통 계약으로 이관한다.

### 2026-11-11 공통 CSS 빌드 산출물

사용자 승인으로 vendor의 고정 Lightning CSS tarball을 root·웹·모바일에서 같은 빌드 의존성으로 사용한다. 상류 원본 source 1d680fa14e9a089c92dc0929f869d6757ae91c30, fix.4 수정 1e94372a6da4a55eac4a6dc3ff9cdeec103e8ac1 및 serde-content 수정 67fe4a9c5b4595433a731b70dbe31412721bea8c를 [vendor provenance](vendor/lightningcss-provenance-fix4.json)와 [고지/소스 위치](vendor/README.md)에 보존한다. tarball bytes를 변경하지 않으며 common 소스 이식 행으로 등록하지 않는다.

### 2026-12-14 운영 로그 조회 확장

PV-050의 Geo 원천과 GPL-3.0-only 표기를 유지했다. 기존 공개 계약을 기준으로
SQLAlchemy 키셋, 이력 기간, 표시값 검색 중단·재개, 타임라인 병합을 공통 모듈에서
구현했다. 원천별 SELECT와 접근 권한, 커서의 원장 범위는 소비 앱에서 정한다.
### 2026-12-14 Dagster 작업 등록·실행 판정·관측의 추가 원천

위 표와 파일 머리말의 Origin은 대표 원천 한 곳을 가리킨다. 다음은 같은 파일에 반영한 나머지 원천이다.
Transport의 ops_bridge.py는 Geo #672에서 가져온 코드임을 명시한다. 두 브리지의 공통 부분은 Geo의 GPL-3.0-only 조건을 유지한다.
Concierge의 저작권과 허가문은 [Python 배포 고지](packages/py/kor-travel-common/THIRD_PARTY_NOTICES.md)에 보존했다.

| 대상 | 저장소 | 커밋 | 경로 | 원천 라이선스 |
| --- | --- | --- | --- | --- |
| 대상 PV-112 | kor-travel-docker-manager | `824083ee0a00b8e96f47a910b63f92780683ca61` | `backend/src/kor_travel_docker_manager/services/service_release_core_candidate.py` | GPL-3.0-or-later |
| 대상 PV-057 | kor-travel-concierge | `857a7704ab176a6fc9af7bf49106393cb7cbf9bc` | `backend/ktc/dagster/definitions.py` | MIT |
| 대상 PV-058·059 | kor-travel-transport | `25415235e9dd9172e50fce7f6cee60229a965313` | `backend/app/core/ops_bridge.py` | GPL-3.0-or-later |
| 대상 PV-060 | kor-travel-map | `9911f3a670854cbab08d71cc58947b42dc7a4759` | `packages/kor-travel-map-dagster/src/kortravelmap/dagster/upstream_signal.py` | GPL-3.0-or-later |
| 대상 PV-060 | kor-travel-map | `9911f3a670854cbab08d71cc58947b42dc7a4759` | `packages/kor-travel-map-dagster/src/kortravelmap/dagster/mois_chunked_load.py` | GPL-3.0-or-later |
| 대상 PV-060 | kor-travel-transport | `25415235e9dd9172e50fce7f6cee60229a965313` | `backend/app/dagster/address_refresh.py` | GPL-3.0 원문 |
| 대상 PV-060 | kor-travel-weather | `49547bc36a2c96dc034d8664dc54f65c3c661e25` | `packages/kor-travel-weather-dagster/src/kortravelweather_dagster/retention.py` | GPL-3.0-or-later |
| 대상 PV-060 | kor-travel-weather | `49547bc36a2c96dc034d8664dc54f65c3c661e25` | `packages/kor-travel-weather-dagster/src/kortravelweather_dagster/sync_recovery.py` | GPL-3.0-or-later |
| 대상 PV-060 | kor-travel-concierge | `857a7704ab176a6fc9af7bf49106393cb7cbf9bc` | `backend/ktc/dagster/runtime.py` | MIT |
| 대상 PV-114 | kor-travel-transport | `1c52b06a44c97ff1a095e17a637d152e739bc723` | `scripts/build-images.py` | GPL-3.0-or-later |
| 대상 PV-061 | kor-travel-transport | `25415235e9dd9172e50fce7f6cee60229a965313` | `backend/tests/test_collector_recovery.py` | GPL-3.0 원문 |
| 대상 PV-061 | kor-travel-weather | `49547bc36a2c96dc034d8664dc54f65c3c661e25` | `packages/kor-travel-weather-dagster/tests/test_retention_status.py` | GPL-3.0-or-later |
| 대상 PV-061 | kor-travel-concierge | `857a7704ab176a6fc9af7bf49106393cb7cbf9bc` | `backend/tests/test_dagster_recovery.py` | MIT |
| 대상 PV-062 | kor-travel-weather | `49547bc36a2c96dc034d8664dc54f65c3c661e25` | `packages/kor-travel-weather-dagster/src/kortravelweather_dagster/definitions.py` | GPL-3.0-or-later |
| 대상 PV-062 | kor-travel-transport | `25415235e9dd9172e50fce7f6cee60229a965313` | `backend/app/dagster/definitions.py` | GPL-3.0 원문 |

### 2026-12-14 폼·페이지 이동·검색·차트 이식

- PV-052의 원천은 Map `ui/`의 `form-field-shared.ts`, `form-field-input.tsx`, `form-select.tsx`, `form-textarea.tsx`다. PV-053의 비활성 사유와 포커스 유지, PV-054의 직접 입력과 후보 이동도 같은 Map 커밋을 기준으로 한다.
- PV-055의 원천은 Weather `components/evilcharts/`의 `charts/echarts-line-chart.tsx`, `ui/echarts-chart.tsx`, `ui/echarts-legend.tsx`다. 세 파일의 SHA-256을 [Weather 원장](https://github.com/digitie/kor-travel-weather/blob/49547bc36a2c96dc034d8664dc54f65c3c661e25/packages/kor-travel-weather-admin/frontend/vendor/evilcharts-echarts.json)의 설치본과 대조했다. [EvilCharts](https://github.com/legions-developer/evilcharts)의 MIT 고지는 소스와 [UI 패키지 고지](packages/ui/THIRD_PARTY_NOTICES.md)에 보존한다. Apache ECharts 엔진은 소비자가 제공한다.

### 2026-12-15 주소 갱신 시험의 추가 원천

PV-110에는 같은 Weather 커밋의 `packages/kor-travel-weather-admin/frontend/e2e/address-refresh-native-retry.spec.ts`에서 동일 예약을 확인하는 검사도 포함한다.

PV-117은 같은 Weather 커밋·디렉터리의 `button-variants.ts`와 `alert.tsx`도 함께 이식했다(GPL-3.0-or-later).
대조한 Transport 원본은 `kor-travel-transport@1c52b06a44c97ff1a095e17a637d152e739bc723`의
`packages/kor-travel-transport-admin/frontend/components/ui/` 아래 같은 세 파일이다(저장소 LICENSE는 GPL-3.0 원문).
버튼과 알림은 동일하며 링크 클래스는 설명·서식만 다르다. 기존 shadcn/ui 기본 부품은 수정 없이 호출한다.

PV-118의 추가 원천은 Transport `1c52b06a44c97ff1a095e17a637d152e739bc723`의 `packages/kor-travel-transport-admin/frontend/components/address-refresh.tsx`다. 같은 커밋의 `transport-map.tsx`와 PV-118의 Weather 커밋의 `weather-map.tsx`에서 지도 검색 및 출처 선택 구성을 대조했다. Transport는 저장소의 GPL-3.0 원문을 따르고 Weather는 GPL-3.0-or-later다.

PV-122는 Transport `886735eb9f04579c36046f14847d740a6496ce8d`의 `transport-map.tsx`와 `map-overlays.tsx`, Weather `50215890afdf05c266f88528af24c3c0e4e52adf`의 `vworld-map-view.tsx`도 참조했다. 경로는 각 파일의 Derived-From에 기록했다.

PV-122의 `map-presentation.tsx`는 Pinvi `9b1a58b8277912a571382a46fed2c9050a382f17`의 `apps/web/components/map/ServerClusterBubble.tsx`와 `apps/web/lib/exploreMapPoints.ts`에서 묶음 구성과 건수 집계를 가져왔다. Geo `b2d3adbf9a1ea64d66388bf097452943aabe07a2`의 `kor-travel-geo-ui/components/vworld/CoordinateMap.tsx`에서 유래한 타일 오류 처리에는 GPL-3.0-only 조건이 적용된다. TSX 파일에 `GPL-3.0-or-later AND GPL-3.0-only`를 병기했다. 별도 CSS는 Map과 Transport에서 유래했다.

### 2026-12-17 관리 UI 서버 세션의 추가 원천

- PV-140의 추가 원천은 Geo `fa8f1e7b`의 `kor-travel-geo-ui/lib/auth.ts`(GPL-3.0-only, 같은 세션 형식의 최초 구현), Map `b4489a1d7`의 `packages/kor-travel-map-admin/frontend/src/lib/auth.ts`, Concierge `6944497`의 `frontend/src/lib/auth.ts`다(Map·Concierge는 GPL-3.0-or-later). PV-140·141·143의 파일 SPDX는 `GPL-3.0-or-later AND GPL-3.0-only`다.
- PV-141의 추가 원천은 Geo `fa8f1e7b`의 `kor-travel-geo-ui/lib/auth.ts`(GPL-3.0-only, 메모리 실패 창), Weather `b54d0535`의 `packages/kor-travel-weather-admin/frontend/app/api/auth/login/route.ts`, Transport `2a85eb67`의 `packages/kor-travel-transport-admin/frontend/lib/rate-limit.ts`, Map `b4489a1d7`의 `src/lib/auth.ts`다.
- PV-142의 추가 원천은 Concierge `6944497`의 `frontend/src/lib/auth-audit.ts`다.
- PV-143(Origin은 Geo, GPL-3.0-only)의 추가 원천은 Transport `2a85eb67`의 `packages/kor-travel-transport-admin/frontend/lib/origin.ts`, Weather `b54d0535`의 `packages/kor-travel-weather-admin/frontend/app/api/auth/login/route.ts`다.
- PV-144의 추가 원천은 Geo `fa8f1e7b`의 `kor-travel-geo-ui/lib/proxy.ts`(GPL-3.0-only, 응답 헤더 허용 목록)와 Concierge `6944497`의 `frontend/src/app/api/v1/[...path]/route.ts`다. Geo 유래가 있어 파일 SPDX는 `GPL-3.0-or-later AND GPL-3.0-only`다.
### 2026-12-17 관리 부품·오류 안내·UI 지표

PV-212·PV-219의 Map 원천 세 파일(`src/lib/format.ts`·`occurrence-key.ts`·`string-list.ts`)은 Weather `b54d0535de4e216c6a418b52be3f19bfeff9f8a5`와 Transport `2a85eb67fc261f49c49db245dca800849a474381`의 `packages/kor-travel-{weather,transport}-admin/frontend/lib/` 같은 이름 파일과 바이트 단위로 같다(2026-11-14 Map에서 복사). Transport는 저장소의 GPL-3.0 원문을 따른다. PV-213~218은 geo 원천이므로 SPDX 식별자 `GPL-3.0-only`를 유지한다.
