# 공용 설정 구역·관리자 메뉴·역할

Map·Geo·Concierge의 관리 화면 "설정"에 있던 공개 API 키, 로그인 기록, 비밀값 입력을 공용 구역 컴포넌트로 옮기고, Weather·Transport의 새 설정 화면(로그인 기록, provider 키 상태 읽기 전용, provider 키 쓰기)에 같은 부품을 쓴다. 관리자 rail 색, 계정·권한 표시, 주 메뉴 그룹 순서와 기준 역할도 함께 공통화한다. 저장소·인증·세션·전송(응답 봉투, 멱등 키)은 앱이 소유하고 어댑터 함수로 주입한다. 결정은 [ADR-024](../adr/024-admin-baseline-roles-menu-and-settings-sections.md), 규칙은 [관리자 메뉴·역할 규칙](../standards/admin-console.md), 마크업 계약은 [UI 계약 §4.9](../standards/ui-contract.md), 작업 범위와 검증은 [T-223](../tasks/T-223-shared-settings-sections.md)이 정본이다. 부품은 새로 작성했으며 소비자 코드를 복사하지 않았다.

## 1. UI `@kor-travel/ui/settings`

| export | 역할 | 주요 props | 마크업 계약(`data-slot`) |
|---|---|---|---|
| `SettingsSection` | 제목·설명·본문 카드와 선택적 저장 막대 | `title`, `description?`, `actions?`, `headingLevel?`(2), `ariaLabel?`, `save?: {onSave, label?("저장"), disabled?, disabledReason?, pending?, notice?: {tone: "success"\|"error"\|"info", message}, formId?}` | `settings-section`, `settings-save-bar`, `settings-notice`(항상 있는 `role=status`, 오류는 따로 그리는 `role=alert`) |
| `SecretStatusBadge` | 비밀값 설정 상태 | `status: {configured, hint?, error?}`, `label?`(상태 글자. 읽을 수 없는 상태는 바꾸지 않는다) | `secret-status-badge`(`data-state=configured\|missing\|error`) |
| `SecretField` | 쓰기 전용 password 입력. 저장된 값은 표시하지 않고 비워 두면 유지 | `label`, `status`, `value`, `onChange`, `description?`, `statusLabel?`, `origin?`, `action?`, `disabled?`, `name?`, `placeholder?` | `secret-field`, `secret-field-origin`(`data-source=db\|env`) |
| `SecretSettingsForm` | 여러 비밀값 + 저장 한 번(Enter 제출) | `title`, `fields: {key, label, description?, status, statusLabel?, source?, updatedAt?, updatedBy?}[]`, `onSave(changed)`, `onClear?(key)`, `clearDescription?`, `errorMessage?(error)`, `canEdit?`(true; false면 입력 없이 상태만), `readOnlyNotice?`("관리자만 변경할 수 있습니다."), `saveLabel?` | `secret-settings-form`(`data-readonly`), `secret-field-clear` |
| `providerKeyField` | 공용 관리 API의 한 줄을 `SecretSettingsForm`의 필드로 바꾸는 함수 | `ProviderKeyItem` | 없음 |
| `AuthEventTable` | 로그인·로그아웃 기록(읽기 전용) | `rows?: AuthEventRow[]`, `loading?`, `error?`(true면 기본 문구), `onRetry?`, `ariaLabel?`("로그인 기록"), `emptyMessage?` | `auth-event-table`(`data-state=loading\|error\|empty\|ready`), `auth-event-row`, `auth-event-error` |
| `PublicApiKeyPanel` | 공개 API 키 발급·목록·폐기 | `keys?`, `onCreate({label, scope?}) => {key}`, `onRevoke(id)`, `scopeOptions?`, `defaultScope?`, `labelMaxLength?`(80), `labelPlaceholder?`("예: 운영 연동"), `loading?`, `error?`, `onRetry?`, `canEdit?`(true), `createLabel?`("랜덤 생성"), `title?`, `description?` | `public-api-key-panel`, `public-api-key-form`, `public-api-key-created`, `public-api-key-value`, `public-api-key-copy`, `public-api-key-row`(`data-state`), `public-api-key-revoke` |

- `SecretSettingsForm`은 앞뒤 공백을 제거한 비어 있지 않은 입력만 `onSave`에 넘긴다. 성공하면 입력을 비우고, 실패하면 입력을 남긴 채 일반 오류 문구만 보인다. 예외 원문은 비밀값이 섞일 수 있어 표시하지 않는다. 앱이 아는 오류 코드의 문구는 `errorMessage`로 넘긴다.
- `onClear`를 넘기면 `source`가 `db`인 필드에 "저장한 값 지우기"가 생긴다. 확인창을 거치고, 끝나면 결과 안내로 초점을 옮긴다. 암호화 키가 없어도 지울 수 있으므로 `canEdit`가 false여도 보인다. 권한이 없는 사용자에게는 앱이 넘기지 않는다.
- 출처 줄은 `관리 화면에서 저장 · 시각(KST) · 사람` 또는 `환경 설정의 값 사용`이다. 읽기 전용 목록도 설명과 출처를 보인다.
- `AuthEventRow`는 `{id, at, type: "login"|"logout", outcome: "success"|"failure", username?, reason?, client?}`다. `at`은 오프셋이 있는 ISO 8601이며 KST로 표시한다. 해석할 수 없으면 `—`다.
- `PublicApiKeyRow`는 `{id, label?, keyHint, state: "active"|"revoked", createdAt, revokedAt?, scope?}`다. 발급 원문 키는 한 번만 표시하고 패널 밖에 보관하지 않으며 live region 밖에 두어 자동 낭독하지 않는다. 폐기는 `TriggerConfirm` 확인창을 거치고 성공하면 결과 안내로 포커스를 옮긴다. `scopeOptions`가 없으면 `defaultScope`는 쓰지 않는다. `SecretStatusBadge`는 hint를 끝 4자로 자른다.
- 패키지는 `data-testid`를 하드코딩하지 않는다([UC-3.2](../standards/ui-contract.md)). e2e는 위 `data-slot`, 역할, 문구로 요소를 찾는다.

## 2. Python `kortravelcommon.settings`

core 의존만 쓴다(stdlib).

- `SecretStatus(configured, hint=None, error=None)`, `SecretStatus.from_value(value)`, `.to_dict()` → `{configured, hint}`(`error`가 있을 때만 `error` 열쇠가 붙는다). 미설정이면 hint는 항상 `None`이다.
- `SecretStatus.unreadable(error, *, hint=None, length=4)`: 저장한 값을 읽을 수 없는 상태(`configured=True`, `error`는 `SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED` — 문자열 또는 `SecretKeyMissing`·`SecretDecryptError` 예외). `hint`는 저장할 때 따로 남긴 힌트만 넘긴다 — `length`(1~8, 기본 4)자보다 길면 원문으로 보고 `ValueError`다. 다른 값은 `ValueError`(메시지에 값을 싣지 않는다). [AC-16](../standards/admin-console.md#3-provider-비밀값-저장)
- `secret_hint(value, *, length=4)`: 끝 4자. 값이 길이의 3배(12자)보다 짧거나 비어 있으면 `None`이다.
- `redact_secrets(payload, secret_keys=())`: 감사 기록용 가린 사본. 운영 콘솔 가림 규칙(`ops/redaction.json`)이 정본이며 `secret_keys`는 키를 더하기만 한다. 명시한 키는 정본의 계약 허용 키(`signature` 등)보다 우선해 가린다. 키는 대소문자·`-`·`_`를 무시해 비교하고 값 문자열 안의 토큰·URL 자격 정보·개인정보 패턴도 가린다. 대체 문자열 `REDACTED`는 `[REDACTED]`다. `secret_keys`에 문자열 하나를 넘기면 `TypeError`다. JSON 호환 값만 순회하므로 dataclass·모델은 먼저 dict로 바꾼다.
- `AuthEventRecord(id, at, type, outcome, username=None, reason=None, client=None)`: `id`는 비어 있지 않은 문자열, `at`은 시간대가 있는 datetime이어야 한다. `.to_dict()`가 UI `AuthEventRow`를 만든다. `reason`·`client`는 화면에 그대로 보이므로 비밀값을 넣지 않고 개인정보는 앱 정책대로 줄인다.

외부 API 키의 저장과 읽기는 `kortravelcommon.provider_keys`가 맡는다. 표 선언, 동기·비동기 저장소, 관리 API 모델, 교체 명령, 지표, 계약 시험이 있다. 쓰는 법은 [채택 안내](../runbooks/provider-keys-adoption.md)를 본다.

T-306에서 계획한 앱 환경 설정 베이스(`BaseAppSettings`)는 이 모듈과 다르다. T-306을 구현할 때는 다른 모듈 이름(예: `app_settings`)을 쓴다.

## 3. 관리자 rail·계정·메뉴(UI)

- `AdminShell`의 `railTone="brand"`는 Concierge식 어두운 rail·drawer다. 1.5.0의 기본값은 1.4.0과 같은 `surface`이며 각 앱이 채택 PR에서 켠다([AC-7](../standards/admin-console.md)). `brand`는 `data-kt-surface`로 shadcn alias(`--background`·`--muted`·`--accent`·`--input`·`--ring` 등)도 rail 값으로 다시 계산하므로 rail 안 `Button` outline·ghost도 읽을 수 있다. rail 안에서 앱 고유 접두 토큰(`--text-primary` 등)을 쓰는 내용은 대비를 보장하지 않으므로 `kt-` 토큰으로 옮긴다. shadcn alias 재계산은 `@kor-travel/tokens/shadcn.css`를 불러온 앱에서만 일어난다. 각 앱 `--kt-brand`의 색상(hue)에서 밝기를 고정해 만들고, 앱은 다음 변수로 값을 바꿀 수 있다: `--kt-rail-bg`, `--kt-rail-fg`, `--kt-rail-muted`, `--kt-rail-hover`, `--kt-rail-press`, `--kt-rail-active-bg`, `--kt-rail-active-fg`, `--kt-rail-border`, `--kt-rail-focus`, `--kt-rail-disabled`. `railTone="surface"`는 1.4.0까지의 밝은 면이다. 클래스 묶음은 `ADMIN_RAIL_TONE_CLASS`로 공개한다.
- 기본값(OKLCH, `h`·`c`는 `--kt-brand`): 배경 L0.29·c×0.6, 글자 L0.97·0.015, 보조 글자 L0.84·c×0.4, hover L0.36, 누름 L0.40, 선택 알약 L0.95·0.035와 글자 L0.30·c×0.7, 테두리 L0.38, 포커스 L0.86·c×0.6. hue 169·255·263·293·15·330·90·100(채도 0.01~0.22)에서 색역 보정과 채널 clip 두 방식으로 계산한 최솟값은 글자/배경 12.75, 보조/배경 8.58, 보조/hover 6.58, 선택 글자/알약 11.64, 포커스/배경 8.68, 위험 글자/배경 7.47이다([계산 기록](../evidence/t223/rail-contrast.md)). 앱별 실제 브랜드 값과 브라우저 실측은 `NOT_RUN(소비자 e2e 몫)`이다.
- `AdminIdentity`(`./admin-identity`): `{name?, email?, roles: {key, label}[], collapsed?, testId?, className?}`. rail 하단(`railFooter`)에서 로그아웃 위에 둔다. 접힌 rail에서는 아이콘만 남기고 `title`과 sr-only로 `계정 · 권한: …`를 제공한다. 역할이 없으면 `권한 없음`이다. `adminIdentityRoles(keys, extraLabels?)`가 역할 키를 표시 라벨로 바꾸며 `ADMIN_ROLE_LABELS`(`viewer` 조회자, `operator` 운영자, `admin` 관리자)를 기본으로 쓴다. 역할 모델을 아직 넣지 않은 앱은 과도기에 `ADMIN_ROLE`을 넘긴다.
- 역할 응답 읽기([AC-17](../standards/admin-console.md)): `parseAdminRoles(value, {appRoles?})`·`parseAdminIdentity(body, {appRoles?})`(`./admin-identity`, 던지지 않음)는 바꿀 수 없는 `{roles, status: "ok"|"partial"|"malformed", issues, dropped}`를 돌려준다. 기준 역할과 `appRoles`에 있는 이름만 정확히 일치로 받고(대소문자·공백을 고치지 않는다) 나머지는 버린다. 목록은 64개(`ADMIN_ROLES_MAX`)까지다. `appRoles`에는 `implies`의 키를 포함한 앱 역할을 모두 넣는다 — 빠뜨리면 그 역할만 가진 계정이 형식 오류 안내를 본다.
- `hasAdminRole(roles, required, {implies?})`는 Python `has_role`과 같은 위계 검사다. 객체는 파서·`useAdminRoles`가 만든 결과만 믿고(응답 본문 `{roles}`를 그대로 넘기면 권한 없음), 배열은 같은 형식 검사(문자열만·구멍 없음·64개 이하)를 통과해야 한다. `adminIdentityRoles`도 같은 규칙이라 표시와 권한 검사가 어긋나지 않는다(1.6.0까지 하던 앞뒤 공백 제거는 없앴다). 파서 결과의 표식은 모듈 안에만 있으므로 번들에 `@kor-travel/ui`가 두 벌 들어가면 다른 벌이 만든 결과는 권한 없음으로 읽힌다(닫힌 쪽으로 실패) — 앱은 한 벌만 둔다. 같은 이유로 해석 결과를 복사하거나(spread·`structuredClone`) Server Component에서 만들어 client에 prop으로 넘기면 권한 없음이다(`console.warn` 한 번) — 역할은 client에서 해석한다.
- `readAdminIdentityResponse(response, {appRoles?, select?})`는 401 `unauthenticated`·403 `forbidden`·그 밖 실패와 본문 수신 실패 `error`·2xx `identity`로 나눈다. JSON이 아니면 `body`가 `null`이고 `roles.status`는 `malformed`다. 봉투가 있는 앱은 `select`로 벗긴다(예: Map `body => body.data`).
- client component에서는 `useAdminRoles(body, {appRoles, onIssue, pending})`(`./admin-roles-notice`)와 `<AdminRolesNotice status onRetry retrying? returnFocusTo?/>`를 쓴다. `body`는 봉투를 벗긴 identity 객체다. 로딩 중은 `pending: true`(또는 `body`를 `undefined`로)로 알린다 — `data ?? null`을 넘기면 로딩 중에 형식 오류로 보인다. `pending`에는 `isPending`을 넘긴다 — `isFetching`을 넘기면 다시 받을 때마다 안내가 사라졌다 나타나고 초점이 본문으로 옮겨진다. 5xx·연결 실패는 이 훅에 넘기지 말고 앱의 오류 화면을 쓴다. `onIssue`는 해석 결과가 바뀔 때 한 번 불린다(개발 모드 StrictMode에서는 두 번). 안내는 다시 받은 뒤에도 형식 오류면 `다시 확인했지만 권한 정보를 받지 못했습니다.`를 polite로 알리고, 성공해 사라질 때 안내 안에 있던 초점을 본문(`AdminShell` main)으로 옮긴다. `AdminIdentity`는 `rolesStatus="malformed"`이면 `권한 확인 불가`로 표시한다.

```tsx
"use client";
function AdminRailIdentity() {
  const me = useQuery(adminMeQuery); // 401·403·5xx는 앱의 기존 처리
  const roles = useAdminRoles(me.data?.data, {
    pending: me.isPending,
    appRoles: ["cpo"],
    onIssue: event => recordUiEvent("admin_roles_malformed", event),
  });
  const canEdit = hasAdminRole(roles, "admin"); // 메뉴·쓰기 버튼·설정 구역 canEdit
  return (
    <>
      <AdminRolesNotice status={roles.status} onRetry={() => void me.refetch()} retrying={me.isFetching} />
      <AdminIdentity roles={adminIdentityRoles(roles, { cpo: "개인정보 보호책임자" })}
        rolesStatus={roles.status === "pending" ? undefined : roles.status} />
    </>
  );
}
```
- `buildAdminMenu({home, domains, ops, system})`(`./admin-menu`): [AC-1](../standards/admin-console.md) 순서의 `AppMenuGroup[]`을 만든다. `ops`에는 `opsMenuGroups()` 결과를 넣고(앱 전용 링크 그룹 이름은 `opsMenuGroups({ extensionsLabel })`, 기본 `운영 도구`), `system`은 `files`·`backup`·`settings`·`apiCheck` 항목(라벨은 `ADMIN_SYSTEM_MENU_LABELS`가 채움)과 맨 끝 `extra`를 받는다. 빈 그룹은 빼고 예약 그룹 id(`home`·`system`·`ops-*`) 재사용, 항목 id 중복, `opsMenuGroups()` 밖의 ops 그룹은 예외로 막는다.

## 4. 기준 역할(Python `kortravelcommon.admin_roles`)

`VIEWER`·`OPERATOR`·`ADMIN`, `BASELINE_ROLES`, `ROLE_LABELS`, `ROLES_ENV_SUFFIX = "ADMIN_SESSION_ROLES"`, `roles_env_name(prefix)`, `roles_header_name(app_id)`(→ `X-<AppId>-Roles`), `actor_header_name(app_id)`(→ `X-<AppId>-Actor`), `parse_roles(value, *, default, allowed=None)`(default 필수), `parse_session_roles(value, *, allowed=None)`(환경 변수용, 없으면 `admin`), `parse_roles_header(value, *, allowed=None)`(헤더용, 없으면 빈 집합), `expand_roles(granted, *, implies=None)`, `has_role(granted, required, *, implies=None)`, `role_labels(granted, extra_labels=None)`. 역할 이름은 ASCII 소문자·숫자·밑줄이며 `implies`는 앱 역할 → 기준 역할만 받는다(기준 역할 재매핑·기준 밖 값은 `ValueError`). 위계와 라우트 권한은 [AC-10~AC-15](../standards/admin-console.md)를 따른다. 공용 ops `/capabilities` 계약에는 역할 필드를 더하지 않았다. 앱은 세션 조회 응답(예: `/auth/me`)이나 서버 렌더 값으로 역할 키를 화면에 넘긴다.

## 5. 소비자 이관

UI·tokens·toast 1.5.0 tarball과 Python 1.7.0을 [갱신 절차](../evidence/releases/frontend-artifact-update.md)대로 받는다. 각 앱은 자기 저장소 PR에서 다음을 바꾼다.

- Map: 공개 API 키 `SectionCard`·`DataTable`을 `PublicApiKeyPanel`로, 로그인 감사 표를 `AuthEventTable`로 바꾼다. 응답 봉투 `{data, meta}`, `public_api_key_id`, POST `…/revoke`와 Idempotency-Key는 어댑터에 둔다. live e2e(`settings-write.live.spec.ts`)는 `labelPlaceholder="예: production-service"`를 넘기거나 단언을 바꾸고, 상태 단언을 `revoked`에서 `폐기됨`으로, 폐기는 확인창의 `폐기` 클릭을 더하며, 감사 `outcome: "denied"`는 어댑터에서 `failure`로 바꾼다.
- Geo: 공개 키·로그인 기록(로그인·로그아웃 병합)·RustFS 비밀값을 각각 `PublicApiKeyPanel`·`AuthEventTable`·`SecretSettingsForm`으로 바꾼다. 백엔드 `{configured, hint}`는 `SecretStatus`를 쓴다.
- Concierge: provider 키 9개 입력을 `SecretSettingsForm`으로, 공개 API 키(조회·관리 범위)를 `PublicApiKeyPanel scopeOptions`로 바꾼다. 감사 기록은 `redact_secrets`를 쓴다. `.concierge-common-rail`·`.concierge-common-drawer`의 `--kt-surface-card` 재정의와 rail 링크 클래스는 지우고 `railTone="brand"`를 켠 뒤 필요하면 `--kt-rail-*`만 둔다.
- Weather·Transport: 새 설정 화면에 `AuthEventTable`, provider 키 상태(`canEdit={false}`와 `readOnlyNotice="환경 변수로 관리합니다."` 같은 안내의 `SecretSettingsForm`), provider 키 쓰기(`SecretSettingsForm`)를 둔다.
- 모든 앱: 메뉴를 `buildAdminMenu`로 만들고 rail 하단에 `AdminIdentity`를 두고 rail 안 앱 고유 토큰을 `kt-` 토큰으로 옮긴 뒤 `railTone="brand"`를 켠다. Map·Transport의 `MapBrand`·`railRowClass`·`ButtonLogout`처럼 앱 접두 토큰을 쓰는 rail 내용이 대상이다. PinVi의 `AdminRailFooter`는 `AdminIdentity`로 바꾼다. 역할이 없는 Map·Concierge·Weather·Transport·Docker Manager는 `<접두>ADMIN_SESSION_ROLES`(`parse_session_roles`)와 `has_role`로 역할을 더하고, 프록시를 거치는 앱은 `X-<AppId>-Roles` 헤더를 `parse_roles_header`로 읽는다. 감사 기록의 가림 토큰은 `[REDACTED]`로 바뀐다(Concierge 기존 `***`).
