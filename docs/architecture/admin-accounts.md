# 관리자 계정 여러 개

- 정본 지위: 관리 화면의 여러 관리자 계정(저장, 로그인, 권한, 계정 관리 화면)의 설계 정본이다. 결정은 [ADR-028](../adr/028-admin-accounts-in-web-store.md), 할 일은 [T-523](../tasks/T-523-admin-accounts.md)에 있다. 로그인 순서와 응답은 [관리 UI 서버 세션](admin-server-session.md)을 따른다.
- 상태: 소유자가 화면과 규칙을 승인했다(2026-12-23). 공용 코드가 있고 앱 적용 전이다.

## 1. 한눈에 보기

| 정할 것 | 결정 |
|---|---|
| 저장 위치 | 앱의 웹 서버가 이미 쓰는 비밀번호 저장소(SQLite 파일)에 계정 표를 더한다. 앱끼리 나눠 쓰지 않는다 |
| 첫 계정 | 지금의 관리자. 아이디와 비밀번호가 그대로이고 모든 권한을 가진다 |
| 되돌리기 | 첫 계정의 비밀번호는 지금 자리에 둔다. 이전 버전도 그 자리를 읽으므로 같은 비밀번호로 로그인한다 |
| 권한 | 앱이 이름과 설명을 정한다. 계정 관리는 `admin`만 한다 |
| 세션 | 쿠키 형식은 그대로다. 계정을 끄거나 비밀번호를 바꾸면 그 계정의 세션이 끝난다 |
| 작업 기록 | 로그인한 계정의 이름을 남긴다. 첫 계정의 이름은 지금까지의 기록과 같다 |
| 실패 제한 | 접속 주소와 아이디의 짝마다, 그리고 주소 전체로 센다. 계정은 잠그지 않는다 |

## 2. 저장 위치

| 안 | 좋은 점 | 나쁜 점 |
|---|---|---|
| **A. 지금의 비밀번호 저장소를 넓힘(선택)** | 앱의 API와 DB를 바꾸지 않는다. 공용 구현 하나로 모든 앱이 쓴다. 백업, 복원, 배포 관문이 이미 있다. API가 멈춰도 로그인할 수 있다 | 웹 컨테이너가 하나여야 한다. API가 계정 정보를 직접 읽지 못한다 |
| B. 앱마다 DB 표 | DB 백업에 함께 들어간다. API가 바로 읽는다 | 앱마다 migration, 내부 API, 시험을 만든다. 웹은 DB에 붙지 않으므로 로그인이 API 상태에 달린다 |
| C. 모든 앱이 쓰는 계정 서버 | 한 번에 관리한다 | 새 서비스가 멈추면 모든 앱의 로그인이 멈춘다. 앱마다 계정을 따로 두는 기준과 맞지 않는다 |

A를 고른다. **웹 컨테이너 하나를 전제로 한다.** 배포 중 두 개가 겹치는 동안 비밀번호 변경과 로그인이 같은 순간에 일어나면 옛 세션이 남을 수 있는 아주 짧은 틈은 받아들인다. 웹 컨테이너를 여러 개로 늘리려면 그때 저장소를 바꾼다. 계정 정보가 API에도 필요한 앱(PinVi)은 §8의 방법으로 넘긴다.

```sql
-- 지금 있는 표. 바꾸지 않는다. 첫 계정의 비밀번호가 여기 있다.
credential(id=1, actor, version, hash)

-- 더하는 표
account(
  id TEXT PRIMARY KEY,                       -- UUID. 이 저장소 파일 안에서만 유지된다
  username TEXT UNIQUE COLLATE NOCASE,       -- 바꾸지 않고, 다른 사람에게 다시 쓰지 않는다
  roles TEXT,                                -- 권한 이름의 JSON 배열
  active INTEGER,
  version INTEGER, hash TEXT,                -- 첫 계정은 비워 두고 credential을 읽는다
  temporary_version INTEGER,                 -- 임시 비밀번호를 만든 때의 version. 달라졌으면 바꾼 것이다
  temporary_until INTEGER,
  valid_from INTEGER,                        -- 이보다 먼저 발급한 세션은 끝난 것으로 본다
  last_login_at INTEGER, created_at INTEGER
)
account_event(at, actor, target, action, roles_before, roles_after)     -- 계정 관리 기록
```

- `login_failure(account, hour, count)`는 목록에 보일 24시간 실패 수를 센다. 로그인을 막는 데는 쓰지 않는다.
- 새 버전이 저장소를 처음 열 때 표를 만들고 첫 계정을 넣는다. 손으로 할 일은 없다. 표는 한 트랜잭션에서 만들므로 중간에 끊기면 다음에 다시 만든다.
- 설정한 첫 계정의 이름이 저장소와 다르면 표를 만들지 않고 로그인은 503이다. 설정을 고치면 그대로 들어간다.
- 저장소를 켜지 않은 앱은 지금처럼 설정된 계정 하나로 로그인한다. 계정 관리 화면은 저장소를 켜야 한다고 안내한다. 처음 비밀번호는 해시만 받는다. 원문이나 읽을 수 없는 해시면 로그인은 503이다.
- 켰던 앱의 배포에서 경로가 빠져도 같은 상태(`unconfigured`)로 보인다. 끈 첫 계정이 처음 비밀번호로 들어올 수 있으므로, **켠 앱의 배포 점검은 `state`가 `ready`가 아니면 실패로 본다.**
- **계정 ID는 저장소 파일 하나 안에서만 유지된다.** 저장소를 새로 만들거나, 표를 더하기 전의 백업을 복원하면 같은 이름의 계정도 새 ID를 받는다. ID를 받아 두는 앱은 §8의 규칙을 따른다.
- 저장소가 읽기 전용이면 로그인은 되고 계정은 바꾸지 못한다. 마지막 로그인 시각도 남지 않는다.
- 비밀번호 형식과 규칙은 지금 것을 쓴다. 바꾸지 않는다.

## 3. 업그레이드와 되돌리기

| 상황 | 결과 |
|---|---|
| 업그레이드 | 지금의 아이디와 비밀번호로 로그인된다. 남아 있는 세션도 그대로다 |
| 이전 버전으로 되돌림 | 첫 계정만 로그인된다. 새 버전에서 바꾼 비밀번호도 통한다. 더한 계정은 로그인하지 못하지만 지워지지 않는다 |
| 되돌린 동안 첫 계정의 비밀번호를 바꿈 | 다시 올리면 바꾼 비밀번호가 통한다. 두 버전이 같은 자리를 읽고 쓴다 |
| 첫 계정을 끈 뒤 되돌림 | 로그인할 수 없다. 끌 때 비밀번호를 아무도 모르는 값으로 바꾸기 때문이다. Manager의 비밀번호 재설정 명령으로 복구한다 |
| 임시 비밀번호를 받은 첫 계정이 되돌린 동안 비밀번호를 바꿈 | 다시 올리면 그 비밀번호를 그대로 쓴다. 다시 바꾸지 않아도 된다 |
| 재설정 명령으로 저장소를 새로 만듦 | 첫 계정만 남는다. **더한 계정은 모두 사라지고** 첫 계정의 ID도 바뀐다. 사라진 아이디를 다른 사람에게 주지 않는다 |

첫 계정을 끄려고 하면 화면이 이전 버전으로 되돌렸을 때의 영향을 알린다.

## 4. 로그인과 세션

- `sub`에는 지금처럼 계정 이름을 넣는다. 이름을 바꾸거나 다시 쓰지 않으므로 이름만으로 계정이 정해진다.
- 요청마다 저장소에서 계정이 켜져 있는지, `valid_from`, 권한을 읽는다. 쿠키에는 권한을 넣지 않는다. 권한을 바꾸면 다음 요청부터 적용된다.
- **Edge 미들웨어:** SQLite를 읽을 수 없다. Map은 Next.js 16의 `proxy.ts`(Node에서 실행)로 옮겨 다른 앱과 같은 검사를 한다. 옮기기 전에는 미들웨어가 서명과 만료만 보고, Node에서 도는 화면과 API가 계정을 확인한다.
- **임시 비밀번호로 로그인하면** 비밀번호 변경 화면만 열린다. 다른 화면은 그리로 보내고, API는 403 `PASSWORD_CHANGE_REQUIRED`로 답한다. 비밀번호 변경과 로그아웃은 된다. 세션의 상태가 `valid`가 아니라 `password_change`이므로, `valid`만 받는 앱의 검사는 고치지 않아도 막는다.
- 임시 비밀번호의 기한이 지나면 로그인할 수 없고, 그 비밀번호로 로그인해 둔 세션도 끝난다.
- 비밀번호를 바꾸면 그 계정의 다른 세션이 끝나고 지금 기기는 유지된다. 바꾼 그 초에 받은 세션도 끝난다. 로그인은 비밀번호를 확인하기 전과 세션을 주기 직전의 `valid_from`을 비교해, 그 사이에 비밀번호가 바뀌었거나 계정이 멈췄으면 세션을 주지 않는다.

## 5. 계정 관리

설정 화면에 "관리자 계정" 구역을 둔다. `admin`만 보고 바꾼다. 다른 계정은 설정에서 자기 비밀번호만 바꾼다.

| 동작 | 규칙 |
|---|---|
| 추가 | 아이디와 권한을 정한다. 임시 비밀번호는 서버가 만든다 |
| 비밀번호 초기화 | 새 임시 비밀번호를 만들고 그 계정의 세션을 끝낸다 |
| 권한 바꾸기 | 하나 이상 고른다 |
| 사용 중지 | 세션을 끝내고 비밀번호를 지운다. 다시 켜면 임시 비밀번호를 준다 |
| 세션 끊기 | 그 계정의 모든 기기에서 로그아웃한다 |

- 임시 비밀번호는 만든 직후 한 번만 보여 준다. 3일 안에 로그인하지 않으면 쓸 수 없다. 첫 로그인 때 바꾸게 한다.
- **자기 계정은 끄거나 `admin`을 뺄 수 없다.** 두 관리자가 동시에 서로를 끄는 경우를 막으려고, 잠금 안에서 요청한 사람이 아직 켜진 `admin`인지와 켜진 `admin`이 하나 이상 남는지 다시 확인한다.
- 계정을 바꾸는 요청에는 자기 비밀번호를 함께 받는다. 로그인과 같은 실패 제한을 쓰고 횟수도 함께 센다.
- 계정은 지우지 않는다. 작업 기록이 가리키는 이름을 다른 사람이 다시 쓰지 못하게 하려는 것이다.
- 목록에는 아이디, 권한, 상태, 마지막 로그인, 최근 24시간의 로그인 실패 수를 보인다.

HTTP 계약은 `GET /api/auth/accounts`(목록)와 `POST /api/auth/accounts`(`action`과 `current_password`) 두 가지다. `action`은 `create`, `enable`, `disable`, `reset`, `set_roles`, `revoke_sessions`다. 오류는 `INVALID_REQUEST`(400), `AUTH_REQUIRED`(401), `INVALID_CREDENTIALS`, `FORBIDDEN`, `INVALID_ORIGIN`(403), `NOT_FOUND`(404), `LAST_ADMIN`, `SELF_CHANGE`, `USERNAME_TAKEN`, `STATE_CHANGED`(409), `RATE_LIMITED`(429), `READ_ONLY`, `UNCONFIGURED`, `UNAVAILABLE`(503)이다.

## 6. 권한

| 앱 | 권한 | 뜻 |
|---|---|---|
| PinVi | `admin`, `operator`, `cpo` | 지금의 뜻을 유지한다. 한 계정이 여러 개를 가질 수 있다. 첫 계정은 셋을 모두 가진다 |
| 그 밖의 앱 | `admin`, `operator` | 처음에는 할 수 있는 일이 같다. 계정 관리만 `admin`이 한다 |

그 밖의 앱에서 `operator`의 범위를 좁히는 것은 앱마다 따로 정한다. 그때까지 화면의 권한 설명에는 "계정 관리를 뺀 모든 화면"이라고 적는다.

## 7. 작업 기록과 실패 제한

- 웹이 API로 보내는 작업자 이름은 설정값이 아니라 **세션의 계정 이름**이다. 첫 계정의 이름은 지금까지 기록한 이름과 같으므로 이전 기록을 바꾸지 않는다. API의 필드와 형식도 그대로다.
- 로그인 기록은 있는 계정의 이름만 남기고, 없는 아이디는 지금처럼 "다른 아이디"로 남긴다. 계정 관리 기록은 저장소의 `account_event`에 남기고 화면에 최근 것을 보인다. 계정을 더하거나 권한을 바꾸면 전과 뒤의 권한도 남긴다. 자기 계정을 바꾼 일도 같다.
- **계정별로 막지 않는다.** 계정을 잠그면 남이 일부러 틀려서 관리자를 못 들어오게 할 수 있다. 접속 주소의 제한과 12자 이상의 비밀번호로 추측을 막고, 계정별 실패 수는 목록에 보여 주기만 한다.
- **실패는 두 가지로 센다.** 접속 주소와 입력한 아이디의 짝마다 세고, 로그인에 성공하면 그 짝만 지운다. 자기 계정으로 로그인해도 다른 계정의 실패 수는 남는다. 주소 전체는 따로 세고 성공해도 지우지 않는다. 한 주소에서 여러 계정을 돌아가며 시도하는 것을 막는다. 아이디는 있는지 확인하지 않고 센다.
- 접속 주소를 모르면 모두 함께 세고 성공해도 지우지 않는다. 짝마다 세면 남이 틀려서 주인을 막을 수 있다.
- **제한을 먼저 보고 계정을 찾는다.** 막힌 요청은 저장소를 읽지 않고, 기록에 아이디를 남기지 않는다. 없는 아이디, 끈 계정, 만료된 임시 비밀번호도 비밀번호를 같은 만큼 계산하고 같은 401로 답한다.
- 계정별 제한이 필요해지면 "그 계정으로 로그인한 적이 있는 주소는 막지 않는다"는 조건을 붙인다. 이번에는 만들지 않는다.

## 8. PinVi

PinVi의 API는 작업 기록과 예약 작업에서 관리자가 누구인지 직접 확인해야 한다. 웹이 계정 목록(`id`, 이름, 권한, 켜짐)을 API로 보내고 API는 그것을 `admin_accounts` 표에 둔다. 비밀번호는 보내지 않는다.

- 보내는 때는 로그인할 때와 계정을 바꾼 뒤다. 늘 목록 전체를 보내므로 한 번 놓쳐도 다음에 맞는다.
- 로그인할 때 보내지 못하면 로그인을 503으로 끝낸다. 계정을 바꾼 뒤 보내지 못하면 바꾼 것은 유지하고 화면에 알린다. 다음 로그인 때 다시 보낸다. 웹이 먼저 막으므로 끈 계정이 관리 API를 쓰지는 못한다.
- 공용 코드에는 `onChange(accounts, signal)` 하나만 둔다. 5초 안에 끝나지 않으면 실패로 본다. 다른 앱은 쓰지 않는다.
- 저장소가 없거나 읽기 전용이라 ID가 없으면 `onChange`를 부르지 않고 실패로 끝낸다. 서버 로그에 이유를 남긴다.

**받는 쪽의 규칙:**

- 처음 보는 ID는 새 줄로 넣는다. 이름이 같은 줄이 있어도 그 줄을 고치지 않는다.
- 목록에 없는 줄은 지우지 않고 끈다. 작업 기록이 가리키고 있다.
- 이름에 유일 제약을 걸지 않는다. 저장소를 새로 만들면 같은 이름이 다른 ID로 온다.

`admin`은 자기 계정에 다른 권한(`cpo`)을 줄 수 있다. 나눌지는 PinVi의 설계에서 정한다.

나머지는 PinVi 저장소의 `docs/architecture/admin-login.md`에 적는다.

## 9. Manager

Manager는 여러 계정을 쓰지 않는다(소유자 결정, 2026-12-24). 로그인은 지금처럼 계정 하나로 둔다. 다른 앱의 계정을 위해 Manager에서 할 일은 새 앱(PinVi)을 비밀번호 저장소 목록에 더하고, 첫 비밀번호를 복사하는 명령을 만드는 것이다.

백업을 복원하면 끈 계정이나 옛 비밀번호가 되살아날 수 있다. 복원 명령은 끝날 때 모든 세션을 끝내고 계정 목록을 확인하라고 안내한다.

## 10. 공용 코드

`@kor-travel/ui/admin-accounts`(Node 전용)와 `@kor-travel/ui/settings-accounts`(화면)를 쓴다. 로그인 설정은 [관리 UI 서버 세션](admin-server-session.md#로그인)과 같고 아래만 다르다.

```ts
const accounts = createAdminAccounts({
  path: process.env.APP_UI_PASSWORD_DB,
  username: "admin",                         // 첫 계정. 저장소를 만들 때 준 이름
  bootstrapHash: process.env.APP_UI_PASSWORD_HASH,
  // roles: ["admin", "operator", "cpo"],    // 기본은 admin·operator
});

// 지금 쓰는 세션에 accounts.session을 더하고 expectedSubject를 뺀다.
export const adminSession = createAdminSession({ ...options, ...accounts.session });

const auth = { ...adminAuth, session: adminSession, username: accounts.login.username };
const limit = createAdminLoginLimit({ key: SESSION_AUDIENCE, perAccount: true });

createAdminLoginHandler({ ...auth, ...accounts.login, sanitizeNext, limit });
createAdminLogoutHandler(auth);
createAdminPasswordHandler({ ...auth, ...accounts.password });
createAdminPageGate({ ...auth, sanitizeNext });
createAdminAccountsHandler({ ...auth, accounts, limit });   // GET·POST /api/auth/accounts
```

- 세션에 `accounts.session`을 빠뜨리면 로그인과 계정 관리가 503으로 끝나고 서버 로그에 이유가 남는다. 앱이 세션을 여러 개 만들면 모두에 준다.
- 세션의 상태는 `valid`, `password_change`, `invalid`, `misconfigured`, `unavailable`이다. **BFF와 API route는 `valid`만 받는다.** 임시 비밀번호를 아직 바꾸지 않은 계정은 `password_change`, 끈 계정은 `invalid`다. `password_change`를 받는 것은 공용 처리기와 화면 진입 검사뿐이다.
- BFF의 `authorize`는 세션의 `subject`를 작업자 이름으로 보낸다. 권한이 필요하면 `accounts.current(subject)`로 읽는다.
- `limit`은 하나를 만들어 로그인과 계정 관리가 함께 쓴다. `perAccount` 없이 만들면 두 처리기가 만들 때 예외를 던진다.
- `/password`에 `AdminFirstPasswordPage`를 둔다. 로그인과 같은 색이 되도록 `AdminLoginPage`에 넘긴 `brand`와 `railService`를 함께 넘긴다. 공개 경로에 넣지 않는다. 경로를 바꾸면 로그인과 화면 진입 검사에 `passwordPath`로 알린다. `/api/auth/password`와 `/api/auth/logout`은 화면 진입 검사가 스스로 통과시킨다.
- 설정 화면은 `accounts.current(subject)`의 권한에 `admin`이 있으면 `AdminAccountsSection`을, 없으면 `AdminPasswordSection`을 그린다. 앞의 것에는 "내 비밀번호"가 들어 있다.
- `AdminAccountsSection`에는 `useAdminSettingsSession`의 결과를 `session`으로 그대로 준다. 창에 돌아올 때마다 바뀌는 `sessionKey`로 감싸거나 조건을 걸지 않는다. 다시 그리면 열린 임시 비밀번호 창이 사라진다. `roles`는 서버에 준 권한과 같아야 하며, 다르면 화면이 저장을 막는다.
- 로그인 화면이 `/login`이 아니면 `createAdminPageGate`와 `createAdminLogoutHandler`에 `loginPath`를 준다.

## 11. 적용 순서

1. common PR 하나에 넣고 후보 커밋을 만든다.
2. PinVi에서 먼저 시험한다. 이어서 다른 앱에도 시험으로 넣어 본다.
3. 문제가 없으면 UI 1.10.0, Python 1.12.0으로 릴리스한다.
4. 앱마다 PR 하나로 이번 릴리스의 기능을 모두 넣는다.

앱마다 확인할 것: 업그레이드 앞뒤로 같은 비밀번호로 로그인됨, 남아 있던 세션이 유지됨, 이전 이미지로 되돌려도 첫 계정으로 로그인됨, 작업 기록에 로그인한 계정의 이름이 남음.
