# T-223 공용 설정 구역·관리자 메뉴·기준 역할 — 완료 (2026-12-25, PR #341)

- 상태: DONE
- 우선순위: P1
- Gate: 패키지 빌드·단위 테스트·tarball 설치·Next 스모크, 2인 리뷰, 발행 자산 대조
- 선행: 없음
- 외부 선행: 각 소비자 저장소의 채택 PR(Map·Geo·Concierge 전환, Weather·Transport 새 설정 화면, 전 앱 메뉴·역할)

## 목표

소유자 결정(2026-12-17, "구역 컴포넌트 + 계약")에 따라 Map·Geo·Concierge 관리 화면의 설정 구역을 공용 부품으로 만들고 Weather·Transport의 새 설정 화면이 같은 부품을 쓰게 한다. 같은 날 추가 결정으로 rail 색(Concierge 방식), rail 하단 계정·권한 표시, 메뉴 그룹 순서와 이름, 역할이 없는 앱을 위한 기준 역할을 함께 제공한다. 설계와 공개 API는 [공용 설정·메뉴·역할](../architecture/shared-admin-settings.md), 규칙은 [관리자 메뉴·역할 규칙](../standards/admin-console.md)이 정본이다.

## 고정 결정

- 저장소·인증·세션·전송은 앱 소유다([ADR-015](../adr/015-common-shared-systems-scope.md)). UI는 어댑터 함수를 받고 Python은 응답 형태와 순수 함수만 제공한다.
- 기준 역할 위계·라우트 권한 등급·메뉴 순서는 [ADR-024](../adr/024-admin-baseline-roles-menu-and-settings-sections.md)로 ADR-015 일부를 대체한다. 감사 가림은 운영 콘솔 가림 규칙이 정본이다. 역할 헤더는 OpenAPI M8.1 형식이다.
- 공개 API 키 생성·지문은 기존 `kortravelcommon.public_api_keys`를 그대로 쓴다. [T-306](T-306-settings-db-api-key.md)의 `BaseAppSettings`는 범위 밖이며 이 task가 `kortravelcommon.settings` 이름을 먼저 사용했으므로 T-306은 다른 모듈 이름을 쓴다.
- tokens·toast 묶음은 `dependency-policy.json`에 UI 버전을 담으므로 같은 1.4.0 이름으로 다른 바이트를 만들지 않도록 1.5.0으로 함께 올린다. Python은 1.7.0이다.

## 구현 범위

1. `@kor-travel/ui/settings`: `SettingsSection`·`SecretStatusBadge`·`SecretField`·`SecretSettingsForm`·`AuthEventTable`·`PublicApiKeyPanel`.
2. `@kor-travel/ui/admin-identity`·`./admin-menu`와 `AdminShell` `railTone`(기본 `surface`, 채택 PR에서 `brand`).
3. `kortravelcommon.settings`·`kortravelcommon.admin_roles`.
4. 버전·정책·CHANGELOG·문서, 2인 리뷰, PR 병합, 발행(태그·Release·카탈로그).

## 범위 밖

소비자 저장소 변경(각 저장소 PR), 공용 ops `/capabilities` 계약의 역할 필드, 비밀값 저장·암호화, 감사 저장소 스키마.

## 예상 변경 파일

```text
packages/ui/src/{settings.tsx,admin-identity.tsx,admin-menu.ts,admin-shell.tsx,index.ts}
packages/ui/test/{settings.test.tsx,admin-menu-identity.test.tsx}
packages/py/kor-travel-common/src/kortravelcommon/{settings.py,admin_roles.py}
packages/py/kor-travel-common/tests/test_settings_contracts.py
docs/architecture/shared-admin-settings.md, docs/standards/admin-console.md
```

## 수용 기준

- [x] 설정 부품이 비밀값을 렌더하지 않고 비어 있지 않은 입력만 저장하며 성공 뒤 입력을 비운다(단위 테스트).
- [x] `PublicApiKeyPanel` 기본 생성 문구가 `랜덤 생성`이고 원문 키를 한 번만 보이며 폐기는 확인창을 거친다.
- [x] `AuthEventTable`이 loading·error·empty·ready를 구분하고 KST로 표시한다.
- [x] 브랜드 rail 대비(글자 ≥4.5, 포커스 ≥3)를 대상 hue에서 계산했다([계산 기록](../evidence/t223/rail-contrast.md)). 앱별 실제 브랜드 값과 브라우저 실측은 `NOT_RUN(소비자 e2e)`이다.
- [x] `buildAdminMenu`가 AC-1 순서와 표준 시스템 이름을 만든다.
- [x] Python 역할 위계·fail-closed 헤더·환경 변수 이름, 비밀 힌트·가림·감사 기록 형태를 시험한다.
- [x] tarball 설치·Next 스모크(webpack·Turbopack), CI green, 2인 리뷰 PASS, 병합(#248, `ddee2322418d5e71678e5dc9947d2cf1d15fc7d3`), 제작본 대조([제작 기록](../evidence/releases/ops-console-ui-1.5.0-catalog.md)).
- [ ] 공개 태그·Release 자산 대조와 소비자 채택(외부 선행: Weather #392, Map #1684, Geo #704, Concierge #345, PinVi #916, Docker Manager #727, Transport).

## 검증 명령

```bash
npm ci --engine-strict && npm run build --workspaces && npm test --workspace packages/ui
cd packages/py/kor-travel-common && uv sync --locked --all-extras && uv run pytest && uv run ruff check src tests && uv build
```

## evidence

실행 결과는 PR 본문과 [CHANGELOG](../../CHANGELOG.md), 발행 기록은 `docs/evidence/releases/`에 둔다. 소비자 빌드·e2e는 `NOT_RUN(소비자 저장소 실행)`이다.

## rollback·release 차단 조건

- 패키지 추가 export라 `git revert` 1회로 되돌린다. rail 색은 소비자가 `railTone`을 지우면 1.4.0 화면으로 돌아간다.
- 단위 테스트·스모크 실패, 미해결 P0/P1 finding이 있으면 발행하지 않는다.

## 종료 (2026-12-25)

남아 있던 앱 채택 PR이 모두 병합됐다.
