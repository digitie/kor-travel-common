# ADR-024: 관리자 기준 역할·메뉴 구성·설정 구역을 공통 기준으로 둔다

- 상태: accepted(소유자 2026-12-17)
- 날짜: 2026-12-17
- 근거 문서: [T-223](../tasks/T-223-shared-settings-sections.md), [공용 설정·메뉴·역할](../architecture/shared-admin-settings.md), [관리자 메뉴·역할 규칙](../standards/admin-console.md)
- Supersedes: ADR-015 결정 3의 "라우트별 접근 정책"과 결정 4의 "셸 nav·RBAC의 앱별 구성" 가운데, 관리자 화면의 **기준 역할 위계·라우트 권한 등급·주 메뉴 그룹 순서와 표준 이름** 부분(partially)

## 컨텍스트

일곱 앱의 관리 화면이 같은 `AdminShell`·`AppMenu`를 쓰지만 메뉴 이름·구성, rail 하단의 계정·권한 표시, 설정 화면(공개 API 키·로그인 기록·provider 키)이 앱마다 다르다. Map·Concierge·Weather·Transport·Docker Manager에는 역할이 없다(단일 관리자·프록시 actor). 소유자는 2026-12-17에 설정 구역을 "구역 컴포넌트 + 계약"으로 공통화하고, 모든 앱이 권한을 표시하며, 메뉴 구성·이름을 맞추고, 역할이 없는 앱에 같은 방식의 역할을 넣도록 결정했다.

ADR-015는 라우트별 접근 정책과 앱별 nav·RBAC 구성을 소비자 소유로 두었다. 기준 없이 각 앱이 역할을 새로 만들면 같은 결정을 다섯 번 다르게 내리게 된다.

## 결정

1. common은 기준 역할 `viewer` ⊂ `operator` ⊂ `admin`과 표시 라벨, 위계 검사(`has_role`), 역할 환경 변수 이름, 신뢰 헤더 이름 규칙(OpenAPI M8.1의 `X-<AppId>-Roles`·`X-<AppId>-Actor`)을 제공한다.
2. 라우트 권한 **등급**(조회=viewer, 운영 동작=operator, 설정·키 쓰기·파괴적 작업=admin)과 운영 환경 fail-closed는 공통 규칙(AC-12·AC-15)이다. 어느 라우트가 어느 등급인지, 앱 고유 역할과 그 대응(`implies`), 세션·프록시 인증, 저장소는 계속 앱이 소유하고 주입한다.
3. 주 메뉴의 그룹 순서와 시스템 항목 이름은 공통 규칙(AC-1~AC-6)이며 `buildAdminMenu`로 만든다. 항목·경로·권한 필터는 앱 소유다.
4. 설정 구역 UI는 어댑터를 받는 표시 부품이다. 응답 봉투·멱등 키·저장·감사 저장소는 앱 소유이며 감사 가림은 운영 콘솔 가림 규칙(`ops/redaction.json`)을 정본으로 쓴다.
5. T-312(공용 인증 코어)는 이 기준 역할 위에 정책 프로토콜을 둔다. T-308 C8(신뢰 프록시)은 헤더 이름을 인자로 받는 검증을 맡고, `parse_roles_header`는 그 값 해석만 한다.

## 대안 검토

- **ADR-015 유지(앱별 역할)**: 역할이 없는 다섯 앱이 각자 다른 이름과 위계를 만든다. 소유자 결정과 맞지 않아 기각한다.
- **ops `/capabilities` 계약에 역할 필드 추가**: 운영 콘솔 계약 변경과 다섯 앱의 백엔드 동시 갱신이 필요하다. 화면 표시는 세션 조회 응답으로 충분해 이번에는 하지 않는다.
- **접두 없는 `X-Admin-Roles` 헤더**: OpenAPI M8.1과 충돌해 기각한다.

## 결과

- Python 1.7.0에 `kortravelcommon.admin_roles`, UI 1.5.0에 `AdminIdentity`·`adminIdentityRoles`·`buildAdminMenu`가 생긴다.
- 각 앱은 자기 PR에서 역할 환경 변수·라우트 등급·메뉴·rail 하단 표시를 채택한다. 소비자 빌드·e2e는 common에서 `NOT_RUN`이다.
