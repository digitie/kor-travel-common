# T-523 관리자 계정 여러 개와 계정 관리 화면

- 상태: IN_PROGRESS
- 우선순위: P1
- Gate: 2인 적대적 리뷰, PinVi 후보 시험
- 선행: T-224
- 외부 선행: 없음

## 목표

공용 로그인에 여러 관리자 계정, 권한, 계정 관리 화면을 더한다. PinVi 관리자 로그인에 먼저 쓰고 다른 앱으로 넓힌다. UI 1.10.0에 넣는다(2026-12-23 소유자).

## 고정 결정

- 설계는 [관리자 계정 여러 개](../architecture/admin-accounts.md), 저장 위치는 [ADR-028](../adr/028-admin-accounts-in-web-store.md)을 따른다.
- 앱마다 계정을 따로 둔다.
- 소유자가 시안과 규칙을 승인했다(2026-12-23). 계정은 잠그지 않는다. 계정을 바꿀 때 자기 비밀번호를 다시 입력한다. 임시 비밀번호는 3일 뒤 만료된다. 계정은 지우지 않고 사용을 중지한다. Manager는 여러 계정을 쓰지 않고 계정 하나로 둔다(2026-12-24).
- 지금의 관리자가 같은 아이디와 비밀번호로 첫 계정이 된다. 이전 버전으로 되돌려도 그 계정으로 로그인된다.
- PinVi는 `admin`, `operator`, `cpo`를 유지한다. 다른 앱은 계정 관리만 `admin`이 한다.

## 구현 범위

계정 저장소, 로그인·세션·비밀번호 변경 연결, 계정 관리 API와 화면, 임시 비밀번호, 채택 안내, CHANGELOG(1.10.0에 더함).

## 범위 밖

앱 저장소의 변경(앱마다 PR 하나), 2단계 인증, 공용 계정 서버. Manager의 여러 계정은 하지 않기로 했다(소유자 결정, 2026-12-24).

## 예상 변경 파일

`packages/ui/src/{admin-accounts,admin-auth,admin-login-limit,admin-password-rotation,settings-accounts,settings-management}.*`, `packages/ui/test/{admin-accounts,admin-login-limit,settings-accounts}.test.*`, `packages/ui/package.json`, `docs/architecture/{admin-accounts,admin-server-session}.md`, `docs/standards/admin-console.md`, `CHANGELOG.md`.

## 수용 기준

- 이전 버전이 만든 저장소를 새 버전이 열면 같은 비밀번호로 로그인되고 세션이 유지된다. 그 파일을 이전 버전의 코드가 다시 읽어도 로그인된다.
- 계정을 끄거나, 비밀번호를 초기화하거나, 세션을 끊으면 그 계정의 세션만 끝난다.
- 마지막 관리자를 끄거나 권한을 뺄 수 없다. 두 요청이 겹쳐도 같다.
- 임시 비밀번호는 응답 한 번에만 나오고 저장소, 기록, 로그에 남지 않는다. 바꾸기 전에는 다른 화면과 API를 쓸 수 없다.
- 한 사람이 자기 계정으로 로그인하기를 되풀이해도 다른 계정의 실패 수가 지워지지 않는다. 한 주소가 여러 계정을 돌아가며 시도해도 막힌다. 계정이 하나인 앱의 제한은 바뀌지 않는다.
- 없는 아이디와 틀린 비밀번호를 응답과 응답 시간으로 구분할 수 없다.
- 1440px과 390px에서 계정 관리 화면의 모든 동작을 할 수 있다. 접근성 검사와 확대 글자에서 문제가 없다.

## 검증 명령

`npm test --workspace packages/ui`, `npm run build`, `npm run doctor`, `tools/validate_plan.py`, `tools/validate_document_links.py`, `tools/check_spdx.py`.

## Evidence

단위 시험은 실제 SQLite 파일과 이전 버전의 저장소 코드로 돌린다. 브라우저 확인은 실제 처리기와 화면을 붙여 1440px과 390px에서 계정 추가, 첫 비밀번호 변경, 사용 중지, 세션 끊기를 끝까지 했다. 앱 적용은 `NOT_RUN(후보 커밋 뒤 PinVi부터)`이다.

## Rollback

앱을 이전 이미지로 되돌리면 첫 계정으로 로그인된다. 더한 계정은 저장소에 남고 다시 올리면 쓸 수 있다.

## 2026-12-30 통합 검증

공용 UI의 인증 관련 15개 파일에서 299건을 통과했다. 임시 SQLite 저장소에서 기존 계정, 마지막 관리자를 동시에 바꾸는 경우, 비밀번호 변경 강제, 세션 종료와 감사 실패 시 원복을 확인했다. 로그인 실패 40쌍의 상태 코드, 본문과 헤더가 일치했다. 이 결과만으로 계정 변경 화면과 권한을 모든 앱에서 확인할 수는 없다.
