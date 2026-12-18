# 관리자 메뉴·역할 규칙

- 정본 지위: 일곱 소비자 관리자 화면의 주 메뉴 구성·이름과 기준 역할·라우트 권한 규칙의 정본. 구현 위치와 소비자 이관은 [공용 설정·메뉴 구성](../architecture/shared-admin-settings.md)을 따른다.
- 확정 task: [T-223](../tasks/T-223-shared-settings-sections.md). 결정 근거: [ADR-024](../adr/024-admin-baseline-roles-menu-and-settings-sections.md). 마지막 갱신: 2026-12-18(AC-2 앱 전용 링크 그룹 이름, AC-17 identity 응답 형식 오류).

## 1. 주 메뉴 구성

| ID | 수준 | 규칙 |
|---|---|---|
| AC-1 | MUST | 그룹 순서는 홈(이름 없음) → 앱 도메인 그룹 → 수집 파이프라인 → 모니터링 → 앱 전용 링크 그룹(id `ops-extensions`) → 시스템이다. `@kor-travel/ui/admin-menu`의 `buildAdminMenu`로 만든다. |
| AC-2 | MUST | 수집 파이프라인·모니터링·앱 전용 링크 그룹은 `opsMenuGroups()`가 만든 그룹을 그대로 쓴다. 수집 파이프라인·모니터링 이름은 바꾸지 않는다. 앱 전용 링크 그룹의 표시 이름은 앱이 `extensionsLabel`로 정할 수 있고(예: `지도 데이터`), 정하지 않으면 `운영 도구`(`OPS_EXTENSIONS_GROUP_LABEL`)다. 링크가 없으면 그룹을 그리지 않는다. 그룹 이름은 서로 겹치면 안 된다(목록의 접근 가능한 이름이 같아진다) — `buildAdminMenu`가 겹침을 예외로 막는다. 설계 용어("확장 칸"·"slot" 등)를 메뉴 라벨로 쓰지 않는다. |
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
| AC-17 | MUST | identity 응답(`GET /v1/admin/me` 등) 형식 오류 → **최소 권한 + 안내, 셸은 유지**. 역할(`roles`)이 없거나 `null`·배열이 아님·문자열 아닌 값 섞임·모르는 역할뿐이면 빈 역할 집합으로 보고 관리자로 보지 않는다. 모르는 역할 문자열은 버린다(일부만 알면 아는 역할만 준다). 이때도 셸·로그아웃·읽기 전용 홈은 그리고, 메뉴·쓰기 동작은 숨기며, 본문 위에 `AdminRolesNotice`(`권한 정보를 받지 못했습니다. 다시 로그인하거나 관리자에게 문의하세요.` + `다시 시도`, `role="alert"`)를 둔다. 401은 로그인 이동, 403은 접근 거부 화면 그대로이고 형식 오류와 섞지 않는다. 메뉴 필터·쓰기 버튼·설정 구역 `canEdit`·ops 화면 권한은 모두 `parseAdminRoles`/`useAdminRoles` 결과와 `hasAdminRole`로 정하고 응답의 `roles`를 직접 읽지 않는다. 응답을 기다리는 동안 관리자 역할(`ADMIN_ROLE`)을 미리 보이지 않는다. 형식 오류는 `console.warn`(페이지에서 한 번)과 앱 지표 훅(`onIssue`)으로 알리며 응답 내용은 남기지 않는다. 서버 응답 모델은 `roles`를 필수 필드로 둔다. 지표 보고는 공용 보고기를 쓴다(브라우저 `createAdminRolesIssueReporter`, 서버 `createAdminRolesIssueMetrics`·`make_admin_roles_issue_router` — [T-225](../tasks/T-225-ui-admin-roles-issue-reporter.md), 채택 [소비자 §18](../architecture/consumers.md#18-역할-형식-오류-보고기-채택ui-170python-190-후보)). |

## 3. provider 비밀값 저장

| ID | 수준 | 규칙 |
|---|---|---|
| AC-16 | MUST | 관리 화면에서 쓴 provider 비밀값(API key·인증 키 등)은 Python `kortravelcommon.secrets.SecretCipher`(extra `secrets`)로 암호화해 저장한다. 평문·복호화한 값은 DB·로그·응답·감사 기록에 남기지 않는다. key는 `<앱 접두>CREDENTIAL_ENCRYPTION_KEY`(`credential_key_env_name()`, 쉼표로 구분한 Fernet key 목록 — 첫 key로 암호화, 모든 key로 복호화)이며 `SecretCipher.from_env(prefix, required=False)`로 읽는다(설정 모델·`.env`로 값을 받는 앱은 같은 규칙의 `SecretCipher.from_value(value, required=False, env_name=…)`). key가 없으면 비밀값 **쓰기**는 503 problem `code` `SECRET_KEY_MISSING`(`SECRET_KEY_MISSING`·`SECRET_KEY_MISSING_STATUS`, FastAPI 앱은 `secret_key_missing_problem()`)으로 거절하고, 설정 여부·힌트 같은 **읽기·상태** 응답은 그대로 돌려준다 — 상태는 복호화하지 않고 저장할 때 남긴 메타데이터(`SecretStatus.from_value`로 만든 설정 여부·힌트)로 만든다. 암호화된 값이 저장돼 있는데 key가 없으면 그 값을 건너뛰고 env 자격 증명으로 넘어가지 않고 `SecretKeyMissing`으로 실패한다. key 목록이 틀리면(`SecretKeyInvalid`) 기동 또는 첫 사용에서 실패시키고 "key 없음"으로 넘기지 않는다. **저장한 값을 읽을 수 없으면**(key 없음 `SecretKeyMissing`·지금 key로 복호화 실패 `SecretDecryptError`) 설정 **상태** 응답은 500이 아니라 `SecretStatus.unreadable(error, hint=<저장할 때 따로 남긴 힌트>)` — `{configured: true, hint, error: "SECRET_KEY_MISSING"|"SECRET_DECRYPT_FAILED"}`(`SECRET_DECRYPT_FAILED`는 `kortravelcommon.secrets` 상수)로 돌려주고, env 자격 증명으로 조용히 넘어가지 않으며, 값·암호문은 상태에 싣지 않는다. provider 호출 경로도 같다 — `SecretDecryptError`에서도 env 자격 증명으로 넘어가지 말고 실패한다(key 교체 실수가 쓰이는 자격 증명을 몰래 바꾸지 않게). UI `SecretSettingsForm`·`SecretField`는 이 상태를 이유 문구와 함께 읽기 전용으로 보인다(`data-state=error`). 앱 고유 `error` 필드를 따로 두지 않는다. key 교체는 ① 새 key를 맨 **뒤**에 더해 모든 프로세스에 배포(복호화만) → ② 새 key를 맨 앞으로 옮겨 배포 → ③ `rotate`로 저장값 재암호화 → ④ 옛 key 제거 순서다(①을 건너뛰면 아직 옛 설정인 프로세스가 새 key 암호문을 읽지 못한다). 행 간 암호문 바꿔치기 방지(연관 데이터)는 범위 밖이다. |
