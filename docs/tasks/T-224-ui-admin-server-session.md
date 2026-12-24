# T-224 관리 UI 서버 세션·로그인 제한·감사·BFF 공용 모듈 — 완료 (2026-12-25, PR #341)

- 상태: DONE
- 우선순위: P1
- Gate: 패키지 빌드·단위 시험·2인 적대적 리뷰, 소비자 채택 빌드
- 선행: 없음
- 외부 선행: Map·Geo·Weather·Transport·Concierge 관리 UI 채택 PR(각 소비자 저장소)

## 목표

다섯 관리 UI가 각자 가진 HMAC 세션 쿠키, 로그인 실패 제한, 감사 기록, Origin/CSRF·신뢰 프록시 IP, BFF 프록시를 `@kor-travel/ui`의 서버 전용 subpath(`admin-session`·`admin-login-limit`·`admin-auth-audit`·`admin-request`·`admin-bff`)로 승격한다. 근거는 다섯 저장소의 같은 계보 구현(소비자 2곳 이상)과 2026-12-17 소유자의 공용화 지시다.

2026-12-23에 소유자가 관리 화면 로그인을 모든 앱에서 공용 코드로 쓰기로 해 범위를 넓혔다. 로그인, 로그아웃, 비밀번호 변경, 화면 진입 검사의 순서와 응답을 `admin-auth`로 옮긴다. PinVi는 관리자 계정을 일반 사용자와 나누면서 이 로그인을 쓰고, Manager는 서버 코드를 옮기지 않고 규칙만 맞춘다.

## 고정 결정

- [ADR-015](../adr/015-common-shared-systems-scope.md) §3: 순수 함수·타입·어댑터만 제공한다. 폐기 저장소·실패 제한 저장소·내부 API 경로·비밀은 앱이 지정하며 기본 저장소·기본 경로를 내장하지 않는다(`revocations`·`checkPath`·`revokePath`·`pathPrefix` 필수).
- 쿠키 형식(`aud`·`exp`·`fp`·`iat`·`sid`·`sub`·`v`)은 Geo·Map·Weather·Concierge와 바이트 단위로 같게 유지한다.
- 실패 제한의 횟수와 창은 여섯 앱과 PinVi 관리자가 같은 기본값을 쓴다(2026-12-23 소유자).
- 설정된 관리자 이름과 다른 아이디는 고정 값으로만 기록한다(2026-12-23 소유자).
- 프록시 단 수의 이름과 읽는 규칙은 [T-517](T-517-admin-port-access.md)을 따른다. 채택 PR에서 값은 바꾸지 않는다.
- Next.js·Node 전용 API를 import하지 않는다(Web Crypto·`fetch`만).
- Geo 유래 파일은 `GPL-3.0-or-later AND GPL-3.0-only`로 표기한다([licensing](../standards/licensing.md), PROVENANCE PV-140~144).

## 구현 범위

설계·사용법·앱별 이관 노트는 [관리 UI 서버 세션](../architecture/admin-server-session.md)이 정본이다.

## 범위 밖

Python 쪽 로그인 제한·세션 폐기 저장 API, 사용자 DB·IdP, 소비자 저장소 변경(각 앱 채택 PR), Concierge 파일 nonce 저장소(소비자 1곳).

## 예상 변경 파일

`packages/ui/src/admin-{auth,session,login-limit,auth-audit,request,bff,password}.ts`, `packages/ui/src/settings-query.ts`, `packages/ui/test/admin-*.test.ts`, `packages/ui/test/settings-session.test.tsx`, `docs/standards/admin-console.md`, `packages/ui/package.json`, `docs/architecture/admin-server-session.md`, `PROVENANCE.md`, `NOTICE`, `packages/ui/NOTICE`, `packages/ui/THIRD_PARTY_NOTICES.md`, `CHANGELOG.md`.

## 수용 기준

- 기존 앱 형식 쿠키의 검증, 위조·만료·UA·audience·version·subject 거절, 폐기 저장소 장애의 fail-closed를 단위 시험으로 고정한다.
- 로그인 가드의 동시 시도 예약·저장소 장애 503·내부 API 응답 계약을 시험한다.
- BFF의 경로 탈출 거절, 헤더 허용 목록, 304·Location·리디렉션, 취소 499·시간 초과 504를 시험한다.
- 로그인, 로그아웃, 비밀번호 변경, 화면 진입 검사의 순서와 응답, 이전 세션 폐기, 기록하지 않아야 할 값을 시험한다.
- 여섯 앱이 `admin-auth`를 채택하고 로컬 로그인 코드를 지운다. 이전 버전의 쿠키와 저장된 비밀번호로 로그인이 유지된다.
- PinVi가 관리자 로그인을 일반 로그인과 나누고 `admin-auth`를 쓴다. Manager가 [관리자 표준 §4](../standards/admin-console.md#4-로그인)를 지킨다.
- 위 항목을 확인하면 DONE으로 옮긴다.

## 검증 명령

`npm run build`·`npx vitest run test/admin-*.test.ts`(packages/ui), `npm run doctor`, `python -B -X utf8 tools/check_spdx.py`, `tools/validate_document_links.py`.

## Evidence

PR #236(common). Edge 런타임 실행과 소비자 빌드는 `NOT_RUN(소비자 저장소 채택 전)`.

## Rollback

추가 subpath만 있으므로 PR revert로 되돌린다. 채택한 소비자가 있으면 그 앱의 로컬 구현으로 되돌린 뒤 revert한다.

## 종료 (2026-12-25)

일곱 앱이 `@kor-travel/ui/admin-auth`를 채택했다. Manager는 계정 하나를 자기 서버에서 확인한다.
