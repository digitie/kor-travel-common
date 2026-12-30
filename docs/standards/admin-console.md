# 관리자 메뉴·역할 규칙

- 정본 지위: 여덟 소비자 관리자 화면의 주 메뉴 구성·이름과 기준 역할·라우트 권한 규칙의 정본. 구현 위치와 소비자 이관은 [공용 설정·메뉴 구성](../architecture/shared-admin-settings.md)을 따른다.
- 확정 task: [T-223](../tasks/T-223-shared-settings-sections.md). 결정 근거: [ADR-024](../adr/024-admin-baseline-roles-menu-and-settings-sections.md). 마지막 갱신: 2026-12-18(AC-2 앱 전용 링크 그룹 이름, AC-17 identity 응답 형식 오류).

## 1. 주 메뉴 구성

| ID | 수준 | 규칙 |
|---|---|---|
| AC-1 | MUST | 그룹 순서는 홈(이름 없음) → 앱 도메인 그룹 → 수집 파이프라인 → 모니터링 → 앱 전용 링크 그룹(id `ops-extensions`) → 시스템 → 보안·감사다. `@kor-travel/ui/admin-menu`의 `buildAdminMenu`로 만든다. |
| AC-2 | MUST | 수집 파이프라인·모니터링·앱 전용 링크 그룹은 `opsMenuGroups()`가 만든 그룹을 그대로 쓴다. 수집 파이프라인·모니터링 이름은 바꾸지 않는다. 앱 전용 링크 그룹의 표시 이름은 앱이 `extensionsLabel`로 정할 수 있고(예: `지도 데이터`), 정하지 않으면 `운영 도구`(`OPS_EXTENSIONS_GROUP_LABEL`)다. 링크가 없으면 그룹을 그리지 않는다. 수집 화면은 앱 전용 링크가 아니라 `collections`로 넘긴다. 그룹 이름은 서로 겹치면 안 된다(목록의 접근 가능한 이름이 같아진다) — `buildAdminMenu`가 겹침을 예외로 막는다. 설계 용어("확장 칸"·"slot" 등)를 메뉴 라벨로 쓰지 않는다. |
| AC-3 | MUST | 시스템 그룹의 표준 항목은 시스템 상태, 파일 관리, 백업, 보존 정책, 설정, API 점검 순서다. 보안·감사는 로그인·관리자 감사, 비밀번호·키, MCP 토큰 순서다. 앱에 없는 항목은 생략한다. 개발 전용 도구는 시스템 그룹 맨 끝(`extra`)에 둔다. |
| AC-4 | MUST | 메뉴·그룹 라벨은 한국어다. 영어는 고유명사(Dagster, Grafana, POI, VWorld 등)와 제공자 원문에만 쓴다. |
| AC-5 | SHOULD | 같은 개념은 앱 사이에 같은 이름을 쓴다(예: `홈`, `설정`). 첫 메뉴는 `adminHomeItem()`으로 만들어 이름을 `홈`으로 한다. 이름이 정해진 항목은 공용 기본 아이콘을 그대로 쓰고 앱에서 따로 넘기지 않는다. 앱 도메인 그룹 이름은 앱이 정하되 기존 그룹과 겹치지 않게 한다. |
| AC-6 | MUST | rail 하단에는 `AdminIdentity`로 로그인 계정과 권한 라벨을 표시하고 그 아래에 로그아웃을 둔다. 역할 키 원문은 표시하지 않는다. |
| AC-7 | MUST | 관리자 rail·drawer는 아래 서비스별 어두운 면과 중립 메뉴 글자를 쓴다. 서비스명과 도메인 아이콘을 함께 표시한다. 색 외에도 선택 표시와 `aria-current="page"`를 유지한다. 관리자 로그인도 `AdminLoginPage`에 같은 `railService`를 넘겨 메뉴와 같은 색을 쓴다. 밝은 면은 아래 예외 절차를 따른다. |

### AC-7 이관

UI와 tokens를 함께 갱신한다. 전역에서 `@kor-travel/tokens/theme.css`(내부에 `tokens.css` 포함)와 `@kor-travel/tokens/shadcn.css`를 불러오고 Tailwind의 검사 경로에 UI 배포 코드를 넣는다. `AdminShell`에 다음과 같이 서비스 식별자를 지정한다.

```tsx
<AdminShell railTone="brand" railService="weather" brand={brand} menu={menu} railFooter={footer}>
  {children}
</AdminShell>
```

`@kor-travel/ui`의 `AdminRailService`가 허용하는 값은 아래 여덟 개다. 서비스만 지정하면 `brand`, 둘 다 생략하면 기존 `surface`다. 명시한 `surface`는 프로필을 끈다. 서비스 없는 `brand`는 이전 앱 호환용으로만 브랜드 색에서 파생한다. 두 속성은 데스크톱 rail과 포털 drawer에 직접 붙으므로 상위 요소에 서비스 속성을 두지 않는다.

로그인 화면에도 같은 값을 넘긴다. 1024px부터는 왼쪽 메뉴 자리, 그보다 좁으면 위쪽 띠가 메뉴 색이 되고 로그인 단추도 같은 색을 쓴다. 값을 두 번 적지 않도록 앱에 상수 하나를 두고 셸과 로그인이 함께 읽는다. 일반 사용자용 로그인에는 쓰지 않는다.

```tsx
<AdminLoginPage brand="Weather Scraper Admin UI" railService="weather" />
```

| 서비스와 조사 기준(origin/main) | 색조 | 선택자 |
|---|---|---|
| Map `b336830` | Forest Green | `[data-kt-surface="rail"][data-kt-service="map"]` |
| Pinvi Admin `0a35a2b` | Deep Rose (Modern Rose) | `[data-kt-surface="rail"][data-kt-service="pinvi-admin"]` |
| Geo `dc03493` | Trust Blue | `[data-kt-surface="rail"][data-kt-service="geo"]` |
| Weather `9f27360` | Ocean Teal | `[data-kt-surface="rail"][data-kt-service="weather"]` |
| Transport `3091321` | Warm Amber | `[data-kt-surface="rail"][data-kt-service="transport"]` |
| Forest `160c2db` | Moss Green | `[data-kt-surface="rail"][data-kt-service="forest"]` |
| Concierge `208602f` | Royal Violet | `[data-kt-surface="rail"][data-kt-service="concierge"]` |
| Docker Manager `7c974d6` | Slate Gray | `[data-kt-surface="rail"][data-kt-service="manager"]` |

T-511 조사 시점에는 일곱 앱 모두 `railTone="brand"`만 지정했고 Pinvi만 별도 팔레트를 선언했다. Pinvi는 현재 어두운 면의 `pinvi-admin`을 쓴다. Transport의 `admin-polish.css`에서 배경을 연장할 때도 같은 토큰을 쓴다. 다른 앱도 rail 안의 앱 전용 색을 공용 의미 토큰으로 바꾼다. `--kt-surface-card`를 직접 덮지 않는다. `AppMenu` 아이콘은 `currentColor`를 쓰고 활성 상태에서는 선택 글자색을 따른다.

- [토큰 정본](../../packages/tokens/tokens.css)의 서비스별 명시 팔레트를 사용한다. 밝기와 채도를 고정하는 기존 파생식에서 가까워졌던 서비스 쌍을 구분하도록 28쌍의 배경 ΔEOK를 0.08 이상으로 유지한다. 배경·hover·누름 위 글자와 위험 문구, 선택 면 위 글자, 위험 배지와 위험 버튼의 글자는 4.5:1 이상, 아이콘·포커스·테두리·선택 면은 3:1 이상이어야 한다.
- 공용 저장소에서 `python3 -m unittest tests.test_admin_rail`과 `node tools/check_admin_rail.mjs weather 경로/admin-shell.tsx`를 실행한다. 두 번째 명령은 해당 서비스와 실제 셸 파일로 바꾼다. 정적 검사는 직접 쓴 JSX 문자열을 확인한다. 동적 값이나 스프레드로 덮는 경우에는 렌더링 결과를 따로 확인한다. 채택 PR에서 데스크톱 펼침·접힘, 모바일 drawer, 키보드 포커스, 위험 상태와 본문 색 보존을 검증한다.

### AC-7 밝은 면 예외

소유자 결정·날짜·근거를 앱 ADR 또는 채택 PR과 아래 표에 기록한다. 밝은 면은 서비스 프로필 없이 `brand`를 쓰고 rail과 drawer 양쪽에 `--kt-rail-` 접두의 `bg`, `fg`, `muted`, `hover`, `press`, `icon`, `active-bg`, `active-fg`, `border`, `focus`, `disabled`, `destructive`, `destructive-tint`, `destructive-foreground`, `destructive-hover`, `destructive-active`를 모두 명시해 같은 대비 기준을 통과해야 한다. 위험 글자와 채운 버튼은 `destructive`를 공유하고 배지는 `destructive-tint`, 채운 버튼 글자는 `destructive-foreground`를 쓴다.

| 앱 | 소유자 결정과 근거 | 종료 조건 |
|---|---|---|
| Pinvi | 2026-12-19 #922 `0a35a2bd`에서 Manager와 유사한 적갈색을 피해 밝은 면으로 복원했다. 기존 위험 색은 대비 미달이므로 이관 전 상태를 합격으로 보지 않는다. | 종료. `e4fed877`에서 `pinvi-admin`을 사용한다. |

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
| AC-16 | MUST | 관리 화면에서 쓴 provider 비밀값(API key·인증 키 등)은 Python `kortravelcommon.secrets.SecretCipher`(extra `secrets`)로 암호화해 저장한다. 평문·복호화한 값은 DB·로그·응답·감사 기록에 남기지 않는다. key는 `<앱 접두>CREDENTIAL_ENCRYPTION_KEY`(`credential_key_env_name()`, 쉼표로 구분한 Fernet key 목록 — 첫 key로 암호화, 모든 key로 복호화)이며 `SecretCipher.from_env(prefix, required=False)`로 읽는다(설정 모델·`.env`로 값을 받는 앱은 같은 규칙의 `SecretCipher.from_value(value, required=False, env_name=…)`). key가 없으면 비밀값 **쓰기**는 503 problem `code` `SECRET_KEY_MISSING`(`SECRET_KEY_MISSING`·`SECRET_KEY_MISSING_STATUS`, FastAPI 앱은 `secret_key_missing_problem()`)으로 거절하고, 설정 여부·힌트 같은 **읽기·상태** 응답은 그대로 돌려준다 — 상태는 복호화하지 않고 저장할 때 남긴 메타데이터(`SecretStatus.from_value`로 만든 설정 여부·힌트)로 만든다. 암호화된 값이 저장돼 있는데 key가 없으면 그 값을 건너뛰고 env 자격 증명으로 넘어가지 않고 `SecretKeyMissing`으로 실패한다. key 목록이 틀리면(`SecretKeyInvalid`) 기동 또는 첫 사용에서 실패시키고 "key 없음"으로 넘기지 않는다. **저장한 값을 읽을 수 없으면**(key 없음 `SecretKeyMissing`·지금 key로 복호화 실패 `SecretDecryptError`) 설정 **상태** 응답은 500이 아니라 `SecretStatus.unreadable(error, hint=<저장할 때 따로 남긴 힌트>)` — `{configured: true, hint, error: "SECRET_KEY_MISSING"|"SECRET_DECRYPT_FAILED"}`(`SECRET_DECRYPT_FAILED`는 `kortravelcommon.secrets` 상수)로 돌려주고, env 자격 증명으로 조용히 넘어가지 않으며, 값·암호문은 상태에 싣지 않는다. provider 호출 경로도 같다 — `SecretDecryptError`에서도 env 자격 증명으로 넘어가지 말고 실패한다(key 교체 실수가 쓰이는 자격 증명을 몰래 바꾸지 않게). UI `SecretSettingsForm`·`SecretField`는 이 상태를 이유 문구와 함께 읽기 전용으로 보인다(`data-state=error`). 앱 고유 `error` 필드를 따로 두지 않는다. 저장한 값을 지우는 것은 key가 없어도 받는다 — 풀 수 없는 값은 화면이나 명령에서 지운 뒤 다시 넣는다. DB를 한 번도 읽지 못했을 때도 env 자격 증명으로 넘어가지 않고 그 키를 쓰는 작업만 멈춘다. 저장·실효 값·관리 API·교체 명령은 `kortravelcommon.provider_keys`를 쓴다([채택 안내](../runbooks/provider-keys-adoption.md)). key 교체는 ① 새 key를 맨 **뒤**에 더해 모든 프로세스에 배포(복호화만) → ② 새 key를 맨 앞으로 옮겨 배포 → ③ `rotate`로 저장값 재암호화 → ④ 옛 key 제거 순서다(①을 건너뛰면 아직 옛 설정인 프로세스가 새 key 암호문을 읽지 못한다). 행 간 암호문 바꿔치기 방지(연관 데이터)는 범위 밖이다. |

**cryptography 51로 올릴 때**: 51의 `Fernet`은 `+`나 `/`가 든 표준 base64 key를 거절한다. `SecretCipher`는 Python 1.11.0부터 key를 바꿔 넘기므로, 공통 패키지를 1.11.0 이상으로 올리는 PR에서 함께 올린다. 앱에는 cryptography 50.0.2가 만든 아래 고정 값을 앱의 설정과 저장소 경로로 읽는 시험을 둔다. 실행할 때 만든 값은 같은 버전으로 쓰고 읽으므로 호환을 확인하지 못한다. key는 시험용이며 두 key는 같은 32바이트다. [공용 계약 시험](../runbooks/provider-keys-adoption.md#9-계약-시험)을 돌리는 앱은 이 확인이 들어 있어 따로 두지 않아도 된다.

```python
KEYS = [
    "+//+AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw=",
    "-__-AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw=",
]
SEALED = (
    "gAAAAABlU_EAAAAAAAAAAAAAAAAAAAAAAJ-gndoNssKi0oV0NUH9ayzMxWcU3a8zARZzIOEQ6vcQ"
    "gKcaQJyReJWne6m4ErZUPGmvpfAe-lbVY68siTRk74o="
)
PLAIN = "시험용-provider-키"

# provider 키로 ASCII만 받는 앱은 이 값을 쓴다. KEYS는 같다.
SEALED_ASCII = (
    "gAAAAABlU_EAAAAAAAAAAAAAAAAAAAAAAFBegPnI8womqYGWWCN08UKQ-vy7GAYhoIDpAZYmBGN0"
    "7DYEWv0U3KWBA3jvH-g_QQW-xDDn3yZvlVWIYuWUAZU="
)
PLAIN_ASCII = "test-provider-key-0001"
```

## 4. 로그인

Map, Geo, Concierge, Transport, Weather, Forest는 `@kor-travel/ui/admin-auth`를 쓴다. 사용법은 [관리 UI 서버 세션](../architecture/admin-server-session.md#로그인)에 있다. PinVi는 관리자 계정을 일반 사용자와 나누면서 같은 코드를 쓴다. Manager는 자기 서버 코드로 같은 규칙을 지킨다.

| ID | 수준 | 규칙 |
|---|---|---|
| AC-18 | MUST | 접속 주소는 `parseTrustedProxyHops`와 `trustedClientIp`로만 정한다. 앱에서 전달 헤더를 직접 읽지 않는다. 주소로 읽을 수 없는 값은 주소를 모르는 것으로 본다. 설정은 `<앱 접두>UI_TRUSTED_PROXY_HOPS`(정수, 기본 0)다. 관리 화면에 프록시로만 접속할 수 있는지 확인하기 전에는 0보다 크게 두지 않는다. |
| AC-19 | MUST | 로그인 실패는 접속 주소를 알면 주소마다, 모르면 모두 함께 센다. 같은 접속자인지는 `clientIpBucket`으로 정한다. 횟수와 창은 `createAdminLoginLimit`의 기본값을 쓴다. 제한에 걸리면 429와 `Retry-After`로 답한다. 성공하면 그 묶음의 횟수를 지운다. 계정이 여럿이면 주소와 아이디의 짝마다 세고 성공하면 그 짝만 지우며, 주소 전체는 따로 세고 지우지 않는다. 계정은 제한을 확인한 뒤에 찾는다. 저장소를 읽지 못해 답할 수 없으면 실패로 세지 않고 503으로 답한다. |
| AC-20 | MUST | 로그인 기록의 아이디는 있는 관리자 계정의 이름과 같을 때만 그 이름을 적고, 다르면 고정 값 `다른 아이디`를 적는다. 입력한 글자, 비밀번호, 세션 값은 기록과 로그에 남기지 않는다. |
| AC-21 | MUST | 로그인 성공, 실패, 거절과 로그아웃을 기록한다. 기록의 실패가 로그인 결과를 바꾸지 않는다. 실패 기록은 접속자와 사유마다 건수를 제한하고 버린 건수를 남긴다. 기록을 세어 로그인을 제한하는 앱은 이 상한을 끈다. 사유는 `authenticated`, `invalid_credentials`, `rate_limited`, `misconfigured`, `rate_limit_unavailable`, `password_state_unavailable`, `session_state_unavailable`, `invalid_origin`, `invalid_json`, `body_too_large`, `user_logout`, `records_dropped.<건수>`를 쓴다. |
| AC-22 | MUST | 다시 로그인하면 이전 세션을 폐기한다. 비밀번호 변경은 유효한 세션과 같은 출처를 확인하고 자기 비밀번호만 바꾼다. 비밀번호를 바꾸면 다른 기기의 세션을 끝낸다. 화면 진입 검사는 쿠키의 유무가 아니라 세션을 검증한다. |
| AC-23 | MUST | 일반 사용자가 있는 앱(PinVi)은 관리자 계정, 비밀번호, 쿠키, 세션을 일반 사용자와 나눈다. 일반 세션으로 관리 화면과 관리 API를 열 수 없고, 관리자 세션으로 일반 사용자의 API를 열 수 없다. |
| AC-24 | MUST | 관리자 계정은 사람마다 하나씩 둔다. 계정 관리는 `admin`만 하고, 바꿀 때마다 자기 비밀번호를 다시 확인한다. 켜진 `admin`이 하나는 남아야 한다. 계정은 지우지 않고 사용을 중지하며 이름을 다시 쓰지 않는다. 임시 비밀번호는 서버가 만들어 한 번만 보이고, 첫 로그인 때 바꾸게 한다. API에 보내는 작업자 이름은 로그인한 계정의 이름이다. 구현은 `@kor-travel/ui/admin-accounts`를 쓴다. |
