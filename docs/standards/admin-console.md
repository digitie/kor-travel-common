# 관리자 메뉴·역할 규칙

- 정본 지위: 일곱 소비자 관리자 화면의 주 메뉴 구성·이름과 기준 역할·라우트 권한 규칙의 정본. 구현 위치와 소비자 이관은 [공용 설정·메뉴 구성](../architecture/shared-admin-settings.md)을 따른다.
- 확정 task: [T-223](../tasks/T-223-shared-settings-sections.md). 결정 근거: [ADR-024](../adr/024-admin-baseline-roles-menu-and-settings-sections.md). 마지막 갱신: 2026-12-17(소유자 결정).

## 1. 주 메뉴 구성

| ID | 수준 | 규칙 |
|---|---|---|
| AC-1 | MUST | 그룹 순서는 홈(이름 없음) → 앱 도메인 그룹 → 수집 파이프라인 → 모니터링 → 앱 확장 칸 → 시스템이다. `@kor-travel/ui/admin-menu`의 `buildAdminMenu`로 만든다. |
| AC-2 | MUST | 수집 파이프라인·모니터링·앱 확장 칸 그룹은 `opsMenuGroups()`가 만든 그룹과 이름을 그대로 쓴다. |
| AC-3 | MUST | 시스템 그룹의 표준 항목 이름은 `파일 관리`, `백업`, `설정`, `API 점검`이며 이 순서다. 앱에 없는 항목은 생략한다. 개발 전용 도구는 시스템 그룹 맨 끝(`extra`)에 둔다. |
| AC-4 | MUST | 메뉴·그룹 라벨은 한국어다. 영어는 고유명사(Dagster, Grafana, POI, VWorld 등)와 제공자 원문에만 쓴다. |
| AC-5 | SHOULD | 같은 개념은 앱 사이에 같은 이름을 쓴다(예: `대시보드`, `설정`). 앱 도메인 그룹 이름은 앱이 정하되 기존 그룹과 겹치지 않게 한다. |
| AC-6 | MUST | rail 하단에는 `AdminIdentity`로 로그인 계정과 권한 라벨을 표시하고 그 아래에 로그아웃을 둔다. 역할 키 원문은 표시하지 않는다. |
| AC-7 | MUST | 관리자 rail은 `AdminShell railTone="brand"`(Concierge식 브랜드 색 어두운 면)를 쓴다. UI 1.5.0의 기본값은 `surface`이므로 각 앱이 채택 PR에서 rail 안의 앱 고유 토큰 사용을 `kt-` 토큰으로 옮긴 뒤 켠다. 색 조정은 `--kt-rail-*`로만 하고 rail 요소의 `--kt-surface-card`를 직접 덮지 않는다. shadcn 계열 부품의 대비는 `@kor-travel/tokens/shadcn.css`(scoped alias 재계산)를 불러온 앱에서만 보장된다. |

## 2. 기준 역할

| ID | 수준 | 규칙 |
|---|---|---|
| AC-10 | MUST | 기준 역할은 `viewer`(조회자: 조회), `operator`(운영자: 수집 실행·운영 조작), `admin`(관리자: 설정·키·파괴적 작업)이다. 위계는 `admin` ⊇ `operator` ⊇ `viewer`이며 Python `kortravelcommon.admin_roles`와 UI `ADMIN_ROLE_LABELS`가 정본이다. |
| AC-11 | MUST | 앱 고유 역할은 기준 역할과 함께 두고 `implies`로 기준 역할에 대응시킨다. 예: Geo `source_file_viewer`→`viewer`, `source_file_manager`·`rebuild_operator`→`operator`, `destructive_admin`→`admin`; PinVi `user`는 관리자 화면 역할이 아니며 `operator`·`admin`은 기준 역할, `cpo`는 고유 역할로 둔다. |
| AC-12 | MUST | 라우트 권한 등급: 조회는 `viewer` 이상, 수집 실행·재시도·취소 등 운영 동작은 `operator` 이상, 설정·provider 키·공개 API 키 쓰기와 삭제·초기화 같은 파괴적 작업은 `admin`이다. 라우트별 등급 지정과 앱 역할 대응은 앱이 주입하며(ADR-024), 검사는 `has_role(granted, required, implies=…)`로 한다. `implies`는 앱 역할만 키로 받고 기준 역할을 다시 대응시킬 수 없다. |
| AC-13 | MUST | 역할 환경 변수는 `<앱 접두>ADMIN_SESSION_ROLES`(쉼표 구분, 예: `KOR_TRAVEL_WEATHER_ADMIN_SESSION_ROLES`, `roles_env_name()`)이며 `parse_session_roles`로 읽는다. 값이 없으면 기존 단일 관리자와 호환되도록 `admin`이고, 빈 값은 역할 없음이다. 요청 헤더에는 이 함수를 쓰지 않는다. |
| AC-14 | SHOULD | 신뢰 프록시가 역할·행위자를 백엔드로 넘길 때는 [OpenAPI M8.1](openapi.md) 형식 `X-<AppId>-Roles`(쉼표 구분)·`X-<AppId>-Actor`를 쓴다(`roles_header_name(app_id)`·`actor_header_name(app_id)`). 기존 헤더 이름은 유지할 수 있다. 신뢰 프록시 검증(T-308 C8)을 통과한 요청에서만 읽는다. |
| AC-15 | MUST | 운영 환경에서 역할 헤더가 없거나 비어 있으면 fail-closed로 거부한다(`parse_roles_header`는 기본값 없이 빈 집합을 돌려준다). 형식이 틀린 값의 `ValueError`는 401/403으로 처리하고 500으로 내보내지 않는다. |
