# 공용 설정 구역·관리자 메뉴·역할

Map·Geo·Concierge의 관리 화면 "설정"에 있던 공개 API 키, 로그인 기록, 비밀값 입력을 공용 구역 컴포넌트로 옮기고, Weather·Transport의 새 설정 화면(로그인 기록, provider 키 상태 읽기 전용, provider 키 쓰기)에 같은 부품을 쓴다. 관리자 rail 색, 계정·권한 표시, 주 메뉴 그룹 순서와 기준 역할도 함께 공통화한다. 저장소·인증·세션·전송(응답 봉투, 멱등 키)은 앱이 소유하고 어댑터 함수로 주입한다. 규칙은 [관리자 메뉴·역할 규칙](../standards/admin-console.md), 작업 범위와 검증은 [T-223](../tasks/T-223-shared-settings-sections.md)이 정본이다.

## 1. UI `@kor-travel/ui/settings`

| export | 역할 | 주요 props | 마크업 계약(`data-slot`) |
|---|---|---|---|
| `SettingsSection` | 제목·설명·본문 카드와 선택적 저장 막대 | `title`, `description?`, `actions?`, `headingLevel?`(2), `ariaLabel?`, `save?: {onSave, label?("저장"), disabled?, disabledReason?, pending?, notice?: {tone: "success"\|"error"\|"info", message}}` | `settings-section`, `settings-save-bar`, `settings-notice`(`role=status`, 오류는 `alert`) |
| `SecretStatusBadge` | 비밀값 설정 상태 | `status: {configured, hint?}` | `secret-status-badge`(`data-state=configured\|missing`) |
| `SecretField` | 쓰기 전용 password 입력. 저장된 값은 표시하지 않고 비워 두면 유지 | `label`, `status`, `value`, `onChange`, `description?`, `disabled?`, `name?`, `placeholder?` | `secret-field` |
| `SecretSettingsForm` | 여러 비밀값 + 저장 한 번 | `title`, `fields: {key, label, description?, status}[]`, `onSave(changed)`, `canEdit?`(true), `saveLabel?` | `secret-settings-form` |
| `AuthEventTable` | 로그인·로그아웃 기록(읽기 전용) | `rows?: AuthEventRow[]`, `loading?`, `error?`(true면 기본 문구), `onRetry?`, `ariaLabel?`("로그인 기록"), `emptyMessage?` | `auth-event-table`(`data-state=loading\|error\|empty\|ready`), `auth-event-row`, `auth-event-error` |
| `PublicApiKeyPanel` | 공개 API 키 발급·목록·폐기 | `keys?`, `onCreate({label, scope?}) => {key}`, `onRevoke(id)`, `scopeOptions?`, `defaultScope?`, `labelMaxLength?`(80), `loading?`, `error?`, `onRetry?`, `canEdit?`(true), `createLabel?`("랜덤 생성"), `title?`, `description?` | `public-api-key-panel`, `public-api-key-form`, `public-api-key-created`, `public-api-key-value`, `public-api-key-copy`, `public-api-key-row`(`data-state`), `public-api-key-revoke` |

- `SecretSettingsForm`은 앞뒤 공백을 제거한 비어 있지 않은 입력만 `onSave`에 넘긴다. 성공하면 입력을 비우고, 실패하면 입력을 남긴 채 일반 오류 문구만 보인다. 예외 원문은 비밀값이 섞일 수 있어 표시하지 않는다.
- `AuthEventRow`는 `{id, at, type: "login"|"logout", outcome: "success"|"failure", username?, reason?, client?}`다. `at`은 오프셋이 있는 ISO 8601이며 KST로 표시한다. 해석할 수 없으면 `—`다.
- `PublicApiKeyRow`는 `{id, label?, keyHint, state: "active"|"revoked", createdAt, revokedAt?, scope?}`다. 발급 원문 키는 한 번만 표시하고 패널 밖에 보관하지 않는다. 폐기는 `TriggerConfirm` 확인창을 거친다. Map e2e가 누르는 기본 문구 `랜덤 생성`을 유지한다.
- 패키지는 `data-testid`를 하드코딩하지 않는다([UC-3.2](../standards/ui-contract.md)). e2e는 위 `data-slot`, 역할, 문구로 요소를 찾는다.

## 2. Python `kortravelcommon.settings`

core 의존만 쓴다(stdlib).

- `SecretStatus(configured, hint=None)`, `SecretStatus.from_value(value)`, `.to_dict()` → `{configured, hint}`. 미설정이면 hint는 항상 `None`이다.
- `secret_hint(value, *, length=4)`: 끝 4자. 값이 길이의 3배(12자)보다 짧거나 비어 있으면 `None`이다.
- `redact_secrets(payload, secret_keys)`: 감사 기록용 사본. 키 이름이 일치하면(대소문자 무시) 값을 `REDACTED`(`"***"`)로 바꾼다. 중첩 dict·list·tuple을 따라가며 `None`과 빈 문자열은 그대로 둔다.
- `AuthEventRecord(id, at, type, outcome, username=None, reason=None, client=None)`: `at`은 시간대가 있는 datetime이어야 한다. `.to_dict()`가 UI `AuthEventRow`를 만든다.

T-306에서 계획한 앱 환경 설정 베이스(`BaseAppSettings`)는 이 모듈과 다르다. T-306을 구현할 때는 다른 모듈 이름(예: `app_settings`)을 쓴다.

## 3. 관리자 rail·계정·메뉴(UI)

- `AdminShell`의 rail과 drawer는 기본 `railTone="brand"`로 Concierge식 어두운 면을 쓴다. 각 앱 `--kt-brand`의 색상(hue)에서 밝기를 고정해 만들고, 앱은 다음 변수로 값을 바꿀 수 있다: `--kt-rail-bg`, `--kt-rail-fg`, `--kt-rail-muted`, `--kt-rail-hover`, `--kt-rail-press`, `--kt-rail-active-bg`, `--kt-rail-active-fg`, `--kt-rail-border`, `--kt-rail-focus`, `--kt-rail-disabled`. `railTone="surface"`는 1.4.0까지의 밝은 면이다. 클래스 묶음은 `ADMIN_RAIL_TONE_CLASS`로 공개한다.
- 기본값(OKLCH, `h`·`c`는 `--kt-brand`): 배경 L0.29·c×0.6, 글자 L0.97·0.015, 보조 글자 L0.84·c×0.4, hover L0.36, 누름 L0.40, 선택 알약 L0.95·0.035와 글자 L0.30·c×0.7, 테두리 L0.38, 포커스 L0.86·c×0.6. hue 169·255·263·293·15·330·90·100(채도 0.01~0.22)에서 sRGB 색역 보정 후 대비를 계산했다: 글자/배경 ≥12.7, 보조/배경 ≥8.5, 보조/hover ≥6.5, 선택 글자/알약 ≥11.6, 포커스/배경 ≥9.2, 위험 글자/배경 ≥7.6. 브라우저 실측은 소비자 e2e 몫이다.
- `AdminIdentity`(`./admin-identity`): `{name?, email?, roles: {key, label}[], collapsed?, testId?, className?}`. rail 하단(`railFooter`)에서 로그아웃 위에 둔다. 접힌 rail에서는 아이콘만 남기고 `title`과 sr-only로 `계정 · 권한: …`를 제공한다. 역할이 없으면 `권한 없음`이다. `adminIdentityRoles(keys, extraLabels?)`가 역할 키를 표시 라벨로 바꾸며 `ADMIN_ROLE_LABELS`(`viewer` 조회자, `operator` 운영자, `admin` 관리자)를 기본으로 쓴다. 역할 모델을 아직 넣지 않은 앱은 과도기에 `ADMIN_ROLE`을 넘긴다.
- `buildAdminMenu({home, domains, ops, system})`(`./admin-menu`): [AC-1](../standards/admin-console.md) 순서의 `AppMenuGroup[]`을 만든다. `ops`에는 `opsMenuGroups()` 결과를 넣고, `system`은 `files`·`backup`·`settings`·`apiCheck` 항목(라벨은 `ADMIN_SYSTEM_MENU_LABELS`가 채움)과 맨 끝 `extra`를 받는다. 빈 그룹은 빼고 예약 그룹 id(`home`·`system`·`ops-*`) 재사용, 항목 id 중복, `opsMenuGroups()` 밖의 ops 그룹은 예외로 막는다.

## 4. 기준 역할(Python `kortravelcommon.admin_roles`)

`VIEWER`·`OPERATOR`·`ADMIN`, `BASELINE_ROLES`, `ROLE_LABELS`, `ROLES_HEADER = "X-Admin-Roles"`, `ACTOR_HEADER = "X-Admin-Actor"`, `ROLES_ENV_SUFFIX = "ADMIN_SESSION_ROLES"`, `roles_env_name(prefix)`, `parse_roles(value, *, default=("admin",), allowed=None)`, `parse_roles_header(value, *, allowed=None)`, `expand_roles(granted, *, implies=None)`, `has_role(granted, required, *, implies=None)`, `role_labels(granted, extra_labels=None)`. 위계와 라우트 권한은 [AC-10~AC-15](../standards/admin-console.md)를 따른다. 공용 ops `/capabilities` 계약에는 역할 필드를 더하지 않았다. 앱은 세션 조회 응답(예: `/auth/me`)이나 서버 렌더 값으로 역할 키를 화면에 넘긴다.

## 5. 소비자 이관

UI·tokens·toast 1.5.0 tarball과 Python 1.7.0을 [갱신 절차](../evidence/releases/frontend-artifact-update.md)대로 받는다. 각 앱은 자기 저장소 PR에서 다음을 바꾼다.

- Map: 공개 API 키 `SectionCard`·`DataTable`을 `PublicApiKeyPanel`로, 로그인 감사 표를 `AuthEventTable`로 바꾼다. 응답 봉투 `{data, meta}`, `public_api_key_id`, POST `…/revoke`와 Idempotency-Key는 어댑터에 둔다.
- Geo: 공개 키·로그인 기록(로그인·로그아웃 병합)·RustFS 비밀값을 각각 `PublicApiKeyPanel`·`AuthEventTable`·`SecretSettingsForm`으로 바꾼다. 백엔드 `{configured, hint}`는 `SecretStatus`를 쓴다.
- Concierge: provider 키 9개 입력을 `SecretSettingsForm`으로, 공개 API 키(조회·관리 범위)를 `PublicApiKeyPanel scopeOptions`로 바꾼다. 감사 기록은 `redact_secrets`를 쓴다. `.concierge-common-rail`·`.concierge-common-drawer`의 `--kt-surface-card` 재정의와 rail 링크 클래스는 지우고 필요하면 `--kt-rail-*`만 둔다.
- Weather·Transport: 새 설정 화면에 `AuthEventTable`, provider 키 상태(`SecretStatusBadge` 또는 `canEdit={false}`인 `SecretSettingsForm`), provider 키 쓰기(`SecretSettingsForm`)를 둔다.
- 모든 앱: 메뉴를 `buildAdminMenu`로 만들고 rail 하단에 `AdminIdentity`를 둔다. PinVi의 `AdminRailFooter`는 `AdminIdentity`로 바꾼다. 역할이 없는 Map·Concierge·Weather·Transport·Docker Manager는 `<접두>ADMIN_SESSION_ROLES`와 `has_role`로 역할을 더한다.
