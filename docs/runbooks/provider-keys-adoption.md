# 외부 API 키 저장 채택

관리 화면에서 바꾸는 외부 API 키를 앱의 자체 코드 대신 `kortravelcommon.provider_keys`와 `@kor-travel/ui/settings`로 다루게 바꾸는 절차다. 규칙은 [AC-16](../standards/admin-console.md#3-provider-비밀값-저장), 결정과 앱별 할 일은 [T-520](../tasks/T-520-provider-key-store.md)에 있다.

대상은 외부 서비스가 발급한 API 키뿐이다. 앱이 발급하는 키, DB 비밀번호, 앱끼리의 토큰, 서명 비밀은 넣지 않는다.

## 1. 설치

extra는 `secrets`가 필요하다. SQLAlchemy는 `pg`나 `ops` extra로 들어온다. `provider_key_problem()`을 쓰면 `web`도 필요하다. 설정에는 암호화 키 `<접두>CREDENTIAL_ENCRYPTION_KEY`를 둔다.

## 2. 표

migration은 앱이 소유한다. 표 이름만 앱이 정하고 열은 바꾸지 않는다.

```python
from kortravelcommon.provider_keys import provider_key_table

runtime_settings = provider_key_table(Base.metadata, name="runtime_settings", schema="app")
```

| 열 | 형식 |
|---|---|
| `key` | `varchar(64)`, 기본 키 |
| `ciphertext` | `text`, 비울 수 없음, CHECK `ciphertext LIKE 'gAAAAA%'`(이름 `ck_<표>_ciphertext`) |
| `hint` | `varchar(8)` |
| `updated_at` | `timestamptz`, 비울 수 없음 |
| `updated_by` | `varchar(200)` |

- 앱의 DB 역할에는 `SELECT`, `INSERT`, `UPDATE`, `DELETE`를 준다. 값을 읽기만 하는 프로세스는 `SELECT`면 된다.
- 열 이름이나 표를 바꾸는 migration은 암호문을 풀지 않고 그대로 옮긴다. 내리는 migration도 같다.
- 저장, 지우기, 교체는 표에 `EXCLUSIVE` 잠금을 걸어 한 줄로 선다. 읽기는 막히지 않는다. 5초 안에 잠그지 못하면 503 `PROVIDER_KEYS_BUSY`다. 자동 commit(`AUTOCOMMIT`) engine은 쓸 수 없다.

## 3. 저장소 만들기

프로세스마다 하나 만든다. 비동기 앱은 `AsyncProviderKeys`, 동기 앱과 Dagster는 `ProviderKeys`를 쓴다. 인자는 같고 `audit`과 메서드가 비동기인지만 다르다. `AsyncProviderKeys`는 이벤트 루프 하나에서만 쓴다.

```python
KEYS = [
    ProviderKey("vworld_api_key", "VWorld", "APP_VWORLD_API_KEY"),
    # 수집 서버만 쓰는 키: API는 환경 설정이 있는지 알 수 없다.
    ProviderKey("data_go_kr_service_key", "공공데이터포털", "APP_DATA_GO_KR_SERVICE_KEY", env_visible=False),
]

async def record(conn, changes):          # 저장과 같은 트랜잭션
    await conn.execute(insert(audit_events), [
        {"action": f"provider_key_{c.action}", "target": c.name, "actor": c.actor} for c in changes
    ])

keys = AsyncProviderKeys(
    engine, runtime_settings, KEYS,
    environment=lambda name: getattr(settings, name),
    cipher=SecretCipher.from_value(settings.credential_encryption_key, required=False,
                                   env_name="APP_CREDENTIAL_ENCRYPTION_KEY"),
    key_env="APP_CREDENTIAL_ENCRYPTION_KEY",
    audit=record,
    on_change=lambda names: refresh_redaction(keys.secret_values()),
)
```

- **만들 때 DB를 읽지 않는다.** DB가 멈춰 있어도 앱은 뜬다. 암호화 키의 형식이 틀리면 `SecretKeyInvalid`로 바로 실패한다.
- **`audit`은 꼭 넘긴다.** 감사 기록이 없는 앱만 `None`을 적는다. 받는 것은 이름, 동작(`set`, `clear`, `rotate`), 사용자뿐이다. 예외가 나면 저장도 취소된다.
- **`on_change`는 쓸 값이 달라진 이름을 받는다.** 키를 쥔 client를 다시 만들고 로그 가림 목록을 갱신한다. 첫 읽기에서는 모든 이름이 온다. 동기 함수이며 오래 걸리는 일은 하지 않는다. 예외가 나도 키 읽기는 이어진다.
- **동기 engine에는 연결 상한을 둔다.** `connect_args={"connect_timeout": 5}`처럼 정하지 않으면 DB가 응답하지 않을 때 `get()`이 오래 기다린다. 비동기 쪽은 읽기 5초, 쓰기 10초 상한이 있다.

## 4. 키 쓰기

외부 호출 직전에 `get(이름)`을 부른다. 30초가 지났으면 다시 읽는다. 값을 전역 변수나 client에 오래 담아 두지 않는다.

```python
try:
    key = await keys.get("vworld_api_key")
except ProviderKeyUnavailable:
    raise            # 이 작업만 멈춘다. 환경 설정이나 표본 자료로 대신하지 않는다.
if key is None:
    ...              # 설정이 없다. 건너뛸지 실패시킬지는 앱이 정한다.
```

| `state(이름)` | 뜻 | `get()` |
|---|---|---|
| `available` | 값 있음 | 값 |
| `unset` | DB와 환경 설정에 모두 없음 | `None` |
| `not_loaded` | DB를 한 번도 읽지 못함 | `ProviderKeyUnavailable`(`PROVIDER_KEYS_NOT_LOADED`) |
| `unreadable` | 저장한 값을 풀 수 없음 | `ProviderKeyUnavailable`(`SECRET_KEY_MISSING`, `SECRET_DECRYPT_FAILED`) |

비동기 앱의 동기 코드나 키를 미리 넣은 client처럼 `get()`을 부를 수 없는 곳은 `peek(이름)`을 쓴다. 이때는 앱을 띄울 때 `asyncio.create_task(keys.watch())`를 시작하고 끝낼 때 취소한다. `watch()`가 없으면 30초를 지키지 못한다.

`bind_settings(settings)`는 `settings.vworld_api_key`를 읽는 코드가 남아 있는 동안만 쓰는 연결부다. 실효 값을 같은 이름의 필드에 넣고, 쓸 수 없는 키는 비운다. 코드를 모두 옮기면 지운다.

키 하나를 여러 서비스가 함께 쓰거나 다른 키로 대신하는 규칙은 `environment` 함수나 앱의 함수에 둔다. 대신할 키를 고르기 전에 `ProviderKeyUnavailable`을 먼저 던지게 한다.

## 5. 관리 API

[`provider_keys.api`](../../packages/py/kor-travel-common/src/kortravelcommon/provider_keys/api.py)의 모델과 예를 쓴다. 경로, 인증, 역할, Origin 검사는 앱이 붙인다.

```json
PATCH {"provider_keys": {"vworld": "<새 값>", "juso": null}}
```

빠진 이름과 빈 값은 그대로 두고 `null`은 저장한 값을 지운다. `clear_…` 목록은 없앤다.

| 상태 | `code` | 뜻 |
|---|---|---|
| 503 | `SECRET_KEY_MISSING` | 암호화 키가 없어 저장할 수 없다. 지우기는 된다 |
| 422 | `INVALID_PROVIDER_KEY` | 모르는 이름이거나 값의 형식이 틀렸다. 하나라도 틀리면 아무것도 바꾸지 않는다 |
| 503 | `PROVIDER_KEYS_BUSY` | 다른 요청이 바꾸는 중이다. 다시 시도한다 |
| 503 | `PROVIDER_KEYS_UNAVAILABLE` | DB를 읽거나 쓰지 못했다 |

요청 모델은 `ProviderKeyUpdate`를 그대로 쓴다. 다른 모델 안에 필드로 다시 적으면 FastAPI의 422 응답에 입력한 값이 되돌아갈 수 있다.

SQLAlchemy의 `echo`를 켜는 환경은 `hide_parameters=True`를 함께 둔다. 암호문과 힌트가 로그에 남지 않는다.

## 6. 화면

```tsx
<SecretSettingsForm title="외부 API 키" fields={data.provider_keys.map(providerKeyField)}
  canEdit={isAdmin && data.writable}
  readOnlyNotice={data.writable ? undefined : "암호화 키가 없어 새 값을 저장할 수 없습니다."}
  onSave={changed => patch({ provider_keys: changed })}
  onClear={isAdmin ? key => patch({ provider_keys: { [key]: null } }) : undefined}
  errorMessage={error => messageForKnownCode(error)} />
```

- `onClear`를 넘기면 저장한 값이 있는 키에 "저장한 값 지우기"가 생긴다. 암호화 키가 없거나 풀 수 없는 값도 지울 수 있게 `canEdit`와 따로 판단한다. 권한이 없는 사용자에게는 넘기지 않는다.
- `errorMessage`는 앱이 아는 오류 코드만 문구로 바꾼다. 나머지는 `null`을 돌려주면 기본 문구가 나온다. 예외 원문을 그대로 넘기지 않는다.
- `providerKeyField`는 API가 환경 설정을 볼 수 없는 키를 "미설정" 대신 "저장 안 함"으로 보인다. 다른 글자는 필드의 `statusLabel`로 정한다. 풀 수 없는 상태의 글자는 바꿀 수 없다.
- 앱이 따로 그리던 출처, 바꾼 때, 지우기 목록, 상태 표시와 그것을 숨기던 CSS를 지운다.

## 7. 암호화 키 교체

앱은 실행 파일 하나를 둔다. `python -m app.provider_keys rotate`처럼 부른다.

```python
from kortravelcommon.provider_keys.cli import main

if __name__ == "__main__":
    raise SystemExit(main(build_provider_keys()))
```

1. 새 키를 목록 **뒤**에 더해 모든 프로세스에 배포한다.
2. 새 키를 맨 **앞**으로 옮겨 배포한다.
3. `rotate`를 실행한다. 풀리지 않는 값이 하나라도 있으면 이름을 알리고 아무것도 바꾸지 않는다. 필요 없는 값이면 `clear <이름>`으로 지우고 다시 실행한다.
4. `rotate --check`가 `pending=0`이고 끝값이 0인지 본다.
5. 옛 키를 목록에서 빼고 배포한다. 옛 키로 만든 백업을 되살릴 일이 있으면 옛 키를 따로 보관한다.

출력은 이름과 개수뿐이다. 허용 목록에서 빠졌지만 표에 남은 행도 교체하고 지울 수 있다.

## 8. 지표와 경보

`provider_keys_exposition("app", keys)`의 결과를 앱의 `/metrics` 뒤에 붙인다. DB를 읽지 않고 메모리의 상태만 보므로 `watch()`를 띄운 프로세스에서 쓴다. 이름표에는 사유만 있고 키 이름은 없다.

```yaml
- alert: AppProviderKeyUnreadable
  expr: max by (code) (app_secret_unreadable{job="app-api"}) == 1
  for: 5m
  annotations:
    summary: "저장한 외부 API 키를 쓸 수 없습니다({{ $labels.code }})"
- alert: AppProviderKeyMetricMissing
  expr: absent(app_secret_unreadable{job="app-api"})
  for: 15m
```

어느 키인지는 관리 화면과 로그의 `provider_key_unreadable`에서 본다.

## 9. 계약 시험

앱의 migration으로 만든 PostgreSQL 18 표와 앱의 감사 함수로 공용 시험을 돌린다. 앱의 DB 역할로 접속하면 권한이 맞는지도 함께 본다.

```python
from kortravelcommon.testing.provider_keys import PROVIDER_KEY_CASES, run_provider_key_case

@pytest.mark.parametrize("case", PROVIDER_KEY_CASES, ids=lambda case: case.__name__)
def test_provider_keys(case, migrated_database):
    run_provider_key_case(case, make_keys, names=("vworld_api_key", "juso_api_key"),
                          audit_count=count_audit_rows)
```

`make_keys(암호화_키, 환경_설정)`은 부를 때마다 새 engine을 단 저장소를 돌려준다. 옛 버전의 고정 암호문을 읽는 시험이 들어 있어 [AC-16](../standards/admin-console.md#3-provider-비밀값-저장)이 앱에 요구하는 호환 시험을 대신한다. 경로, 인증, 역할, 감사 기록의 내용은 앱의 시험이 본다.

표를 옮기는 앱은 저장한 값이 있는 DB에서 migration을 올리고 내려 실효 값이 같은지 따로 시험한다.
