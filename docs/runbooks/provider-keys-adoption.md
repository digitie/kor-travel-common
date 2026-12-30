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

### 이미 저장한 키가 있는 표를 바꿀 때

Map(`ops.provider_credentials`)과 Geo(`ops.provider_keys`)처럼 이름 열이 `name`인 표는 표를 새로 만들지 않고 고친다. 암호문은 건드리지 않는다. 아래 `<표>`는 schema를 뺀 이름이다.

```sql
ALTER TABLE ops.<표> RENAME COLUMN name TO key;
ALTER TABLE ops.<표>
    ALTER COLUMN key TYPE varchar(64),
    ALTER COLUMN hint TYPE varchar(8),
    ALTER COLUMN updated_by TYPE varchar(200) USING left(updated_by, 200),
    ADD CONSTRAINT ck_<표>_ciphertext CHECK (ciphertext LIKE 'gAAAAA%');
```

- 같은 이름의 CHECK가 이미 있으면 같은 문장에서 먼저 지운다. Map의 `ck_provider_credentials_ciphertext`는 길이만 본다. Geo의 CHECK는 자동으로 붙은 이름이므로 지우고 위 이름으로 다시 만든다.
- 내리는 migration은 열 형식과 이름, CHECK를 되돌린다. 표를 지우지 않는다. 지우면 저장한 키가 사라진다.
- 옛 이미지는 바뀐 표를 읽지 못하고 새 이미지는 옛 표를 읽지 못한다. 둘을 함께 띄우지 않는다.
- 암호화 키의 환경 변수 이름과 값은 그대로 둔다. `CREATE TABLE`을 따로 적어 둔 곳(새 DB를 만드는 SQL)도 함께 고친다.

**저장한 키를 그대로 읽는지 확인한다.** Fernet 암호문은 한 글자만 바뀌어도 풀리지 않는다. 암호문이 전과 같고 새 코드로 풀리면 값도 전과 같다. 그래서 값을 출력하거나 옮겨 적지 않고 확인할 수 있다.

1. 앱의 시험: 옛 표에 [AC-16의 고정 암호문](../standards/admin-console.md#3-provider-비밀값-저장)을 넣고, migration을 올린 뒤 새 코드로 읽고, 내린 뒤 행이 처음과 같은지 본다. 환경 설정에는 다른 값을 넣어 그 값으로 넘어가지 않는 것도 본다. common의 [`test_provider_keys_pg.py`](../../packages/py/kor-travel-common/tests/ops/test_provider_keys_pg.py)에 Map과 Geo 모양의 표로 한 예가 있다.
2. 배포 전: 운영 DB의 복사본과 운영 암호화 키로 아래를 한다. 암호화 키는 복사본을 되살린 서버 밖으로 옮기지 않는다.
   1. migration 전에 행의 지문을 남긴다. 암호문 대신 해시만 나온다.

      ```sql
      SELECT name, encode(sha256(convert_to(ciphertext, 'UTF8')), 'hex'), hint, updated_at, updated_by
      FROM ops.<표> ORDER BY 1;
      ```

   2. migration을 올리고 같은 조회를 `key`로 다시 한다. 결과가 모두 같아야 한다. 200자가 넘는 `updated_by`만 다를 수 있다.
   3. 새 이미지에서 [`status`](#7-암호화-키-교체)를 실행한다. 저장한 이름은 모두 `available source=db`이고 끝값은 0이어야 한다. `unreadable`이 있으면 배포하지 않는다. 옛 코드에서도 읽지 못하던 키인지 관리 화면의 상태로 먼저 본다.
   4. migration을 내리고 지문이 처음과 같은지, 옛 이미지의 관리 화면이 키를 전처럼 보이는지 본다.
3. 배포할 때: 새 앱을 띄우기 전에 2의 1~3을 운영 DB에서 되풀이한다. 다르면 migration을 내리고 옛 이미지로 돌아간다. 키를 다시 입력해서 맞추지 않는다.
4. 배포한 뒤: 관리 화면의 출처와 저장한 때가 전과 같은지 보고, 키를 쓰는 작업을 하나씩 실행해 본다.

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
- **동기 앱은 연결 풀 대기와 연결 수립 시간을 함께 관리한다.** 사용하는 풀의 `pool_timeout`과 드라이버의 `connect_timeout`을 확인한다. PostgreSQL의 `statement_timeout`은 연결을 얻은 뒤 SQL 문에 적용된다. 세 설정은 각 단계에만 적용되므로 각각 5초로 정해도 전체 읽기가 5초 안에 끝난다는 보장은 없다. 비동기 쪽은 읽기 5초, 쓰기 10초 상한이 있다.

## 4. 키 쓰기

외부 호출 직전에 `get(이름)`을 부른다. 마지막 읽기 시작 후 25초가 지난 첫 호출에서 다시 읽는다. 값을 전역 변수나 client에 오래 담아 두지 않는다. 비동기 앱에서 호출이 없을 때도 미리 반영하려면 아래의 `watch()`를 쓴다.

**동기 앱에서 30초 전파 목표를 지키려면 남은 5초 안에 갱신을 마쳐야 한다.** 25초가 지난 뒤 첫 호출까지의 지연, 잠금과 연결 풀 대기, 연결 수립, 쿼리 실행과 결과 수신, 값 적용 시간을 모두 합산한다. 예를 들어 25초 시점에 바로 호출해 풀 대기와 연결 수립, 조회에 각각 2초가 걸리면 다른 지연이 없어도 31초에 끝난다. 동기 저장소는 합계가 5초를 넘었다고 쿼리를 취소하지 않는다.

배포 전에는 풀이 붐비거나 새 연결이 필요한 조건에서 별도 프로세스의 마지막 읽기 시작부터 교체한 키를 처음 읽을 때까지 측정한다. 첫 호출이 늦거나 DB 읽기가 실패하면 30초를 넘길 수 있다. 키 값은 기록하지 않는다.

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

`status`는 이름마다 상태와 출처를 `vworld=available source=db`처럼 보이고, 쓸 수 없는 키가 있으면 끝값이 1이다. 표를 바꾸지 않으므로 언제든 실행해도 된다.

1. 새 키를 목록 **뒤**에 더해 모든 프로세스에 배포한다.
2. 새 키를 맨 **앞**으로 옮겨 배포한다.
3. `rotate`를 실행한다. 풀리지 않는 값이 하나라도 있으면 이름을 알리고 아무것도 바꾸지 않는다. 필요 없는 값이면 `clear <이름>`으로 지우고 다시 실행한다.
4. `rotate --check`가 `pending=0`이고 끝값이 0인지 본다.
5. 옛 키를 목록에서 빼고 배포한다. 옛 키로 만든 백업을 되살릴 일이 있으면 옛 키를 따로 보관한다.

출력은 이름, 상태, 개수뿐이다. 허용 목록에서 빠졌지만 표에 남은 행도 교체하고 지울 수 있다.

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

표를 바꾸는 앱은 [저장한 키를 그대로 읽는지](#이미-저장한-키가-있는-표를-바꿀-때) 따로 시험한다.
