# API를 부르는 키: 확인, 교체, 발급

앱의 API를 부르는 키는 두 종류다. 확인하는 코드를 공용으로 바꾸고 키를 관리하는 절차를 적는다. 결정과 범위는 [T-524](../tasks/T-524-service-tokens.md)에 있다.

| | 서버끼리의 키 | 외부에 발급하는 키 |
|---|---|---|
| 쓰는 곳 | 우리 앱이 우리 앱의 내부 기능을 부를 때 | 다른 사람이나 앱이 공개 자료를 읽을 때 |
| 두는 곳 | 받는 앱의 환경 변수 | 받는 앱의 DB. 원문은 저장하지 않고 SHA-256만 둔다 |
| 보내는 방법 | 헤더 | 헤더. 브라우저 지도만 주소에 붙일 수 있다 |
| 권한 이름 | `ops:read`처럼 앱이 정한다. `public:`은 쓸 수 없다 | 반드시 `public:`으로 시작한다. 기본은 `public:read` 하나 |
| 바꾸는 방법 | 지금 키와 다음 키를 함께 받다가 바꾼다 | 새 키를 발급하고 옛 키를 폐기한다. 한도와 만료일은 발급한 뒤에도 바꾼다 |
| 모듈 | `service_tokens`, `web.service_tokens` | `external_keys`(`.store`, `.runtime`, `.api`), `web.external_keys` |

두 방식 모두 통과하면 `Caller`를 돌려준다. 종류(`server`나 `external`), 이름, 권한, 기록에 남길 이름(`actor`)이 있고 키의 값이나 해시는 없다. 외부 키가 내부 권한을 가진 `Caller`는 만들 수 없다.

## 서버끼리의 키

```python
from kortravelcommon.service_tokens import ServiceKey, require_usable_service_keys
from kortravelcommon.web.service_tokens import hidden_rejection, service_token_dependency

def keys(settings):
    return [ServiceKey("exports", settings.export_token, settings.export_token_next,
                       actor="service:pinvi")]

require_exports = service_token_dependency(
    lambda request: keys(get_settings()),
    header="X-App-Service-Token",
    networks=lambda request: get_settings().export_networks,   # 없는 앱은 뺀다
    on_reject=hidden_rejection,                                # 모두 404로 답하던 앱
)
```

- 앱이 뜰 때 `require_usable_service_keys(keys)`를 부른다. 너무 짧거나(32자 미만) 예시 값이거나 서로 다른 이름이 같은 값을 쓰면 멈춘다. 개발 환경은 `ServiceKey(…, strict=False)`로 길이와 예시 값 검사를 끈다.
- 키가 설정되지 않았거나 쓸 수 없는 값이면 막는다. 개발 환경에서 열어 두던 앱만 `allow_unconfigured=True`를 준다. 값이 있는데 쓸 수 없으면 이때도 열지 않는다.
- 같은 이름의 헤더가 둘 이상이면 값이 맞아도 막는다. 앞단과 앱이 서로 다른 값을 볼 수 있기 때문이다.
- 응답은 앱이 정한다. 기본(`default_rejection`)은 키가 없거나 접속 주소가 다르면 404, 권한이 없으면 403, 나머지는 401이다. 다른 본문이 필요하면 `on_reject`에서 사유(`reason`)를 앱의 예외로 바꾼다.
- SHA-256만 설정하던 앱은 `current_sha256`과 `next_sha256`을 준다.
- 교체할 때 볼 지표를 내려면 프로세스마다 `ServiceTokenUsage`를 하나 만들어 `usage=`로 주고, 지표 뒤에 `exposition()`을 붙인다.
- 배포 전에 `python -m kortravelcommon.service_tokens 환경변수이름…`으로 값을 보이지 않고 확인한다. 쉼표로 나눈 목록은 항목마다 본다.
- 키마다 권한이 다르면 경로마다 `scope=`를 준다. 빠뜨리면 의존성을 만들 때 실패한다.

### 채택하기 전에: 키의 길이

공용 검사는 32자 이상만 받는다. 짧은 키를 그대로 두고 채택하면 앱이 뜨지 않거나 요청이 401이다. **모든 앱에서** 채택할 새 이미지로 위 점검 명령을 운영 환경 변수에 돌려 본다. "쓸 수 없음"이 하나라도 나오면 옛 이미지에서 먼저 새 키로 바꾸고, 다시 확인한 뒤 채택한다. 옛 이미지가 키를 하나만 받으면 받는 앱과 부르는 앱을 바로 이어서 바꾼다. 그 사이의 요청은 막힌다.

### 끊김 없이 바꾸기

받는 앱이 지금 키와 다음 키를 함께 받는 동안 부르는 앱을 바꾼다. 어느 단계에서 멈춰도 요청이 막히지 않는다.

1. 새 키를 만든다: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
2. 받는 앱의 `<이름>_NEXT`에 새 키를 넣고 다시 띄운다. 두 키가 모두 된다.
3. 부르는 앱의 키를 새 키로 바꾸고 다시 띄운다.
4. 옛 키가 더 쓰이지 않는지 지표로 본다. 부르는 앱의 가장 긴 호출 간격보다 오래 기다린다.
   `max_over_time(<앱>_service_token_last_used_timestamp_seconds{key="exports",slot="current"}[1d])`
5. 받는 앱의 `<이름>`을 새 키로 바꾸고 `<이름>_NEXT`를 비운 뒤 다시 띄운다. 두 칸이 잠시 같은 값이어도 된다.

되돌리려면 부르는 앱을 먼저 옛 키로 바꾼다. 키가 샜으면 순서를 기다리지 않고 받는 앱의 지금 키를 바로 바꾼다. 부르는 앱이 바뀔 때까지 요청은 막힌다.

지표는 프로세스마다 따로 센다. worker가 여럿이면 scrape마다 다른 worker의 값이 나오므로 횟수가 아니라 마지막 시각을 본다.

접근 키로 다른 값을 서명하는 앱은 교체할 때 그 값도 깨진다. 서명은 다음 키가 있으면 다음 키로 하고, 확인은 둘 다로 한다. 가림 목록과 "다른 비밀과 같은 값인지" 검사에도 다음 키를 넣는다.

### 부르는 쪽

부르는 앱(PinVi 등)의 도우미는 만들지 않는다. 할 일이 요청에 헤더 하나를 넣는 것뿐이고, 교체는 받는 쪽이 두 키를 받아 처리하므로 부르는 쪽은 언제나 키 하나만 안다. 부르는 쪽은 두 가지만 지킨다. 키를 실은 요청이 다른 주소로 redirect되면 따라가지 않는다. 오류를 기록할 때 요청 헤더를 넣지 않는다.

## 용도별 권한

키마다 할 수 있는 일을 `scopes`로 선언하고, 경로가 필요한 권한을 `scope=`로 요구한다.

```python
KEYS = [ServiceKey("ops-read", read, read_next, scopes=["ops:read"], actor="service:pinvi"),
        ServiceKey("ops-cancel", cancel, cancel_next, scopes=["ops:cancel"], actor="service:pinvi")]
router = APIRouter(dependencies=[Depends(service_token_dependency(KEYS, header=H, scope="ops:read"))])
```

맞는 키지만 권한이 없으면 사유가 `scope`, 모르는 키면 `invalid`다. 둘을 403과 401로 나누려면 다른 권한의 키도 목록에 함께 넣는다.

### Map의 지금 권한

2026-12-23의 `main`(`125779d1`)을 읽고 정리했다. 옮긴 뒤에도 이 표와 같아야 한다.

| 헤더 | 키 | 권한 | 닿는 곳 | 기록 이름 |
|---|---|---|---|---|
| `X-Kor-Travel-Map-Service-Token` | 일반 키 | 이름 없음 | `require_service_token`을 건 경로와 공개 읽기 경로 | 없음 |
| 〃 | `cache_target_service_principals`의 키마다 | `cache-target:` 뒤에 `command`, `read`, `restore-fence`, `claim`, `ack`, `nack`, `recovery-replay`, `recovery`, `snapshot` 가운데 설정한 것 | cache target 경로. 소비자와 외부 시스템도 설정과 같아야 한다 | 설정한 principal |
| 〃 | SHA-256 키 | `pinvi:ai-research:submit` | AI 조사 제출 | 〃 |
| 〃 | SHA-256 키 | `pinvi:admin-features:read` | 관리용 장소 읽기 | 〃 |
| 〃 | SHA-256 키 | `pinvi:curation-snapshot:read`, `pinvi:curation-cutover:read` | 추천 목록 스냅샷, 전환표 | 〃 |
| 〃 | SHA-256 키 | `feature-request:submit` | 장소 요청 제출. 설정이 없으면 503 | `service:feature-request` |
| 〃 | SHA-256 키 | `feature-reference-reconciliation:read`, `…:ack` | 참조 맞추기 읽기, 확인. 설정이 없으면 503 | `service:feature-reference-reconciliation` |
| `X-Kor-Travel-Map-Ops-Token`과 `…-Ops-Scope` | 읽기 | `ops:read` | 운영 경로의 GET. 로그 권한을 요구하는 곳은 빼고 | `service:pinvi` |
| 〃 | 취소 | `ops:cancel` | 적재 작업 취소 POST 하나 | `service:pinvi` |
| 〃 | 로그 | `ops:logs` | 로그, 시스템 로그, 타임라인, 호출 한 건의 GET | `service:pinvi` |
| 〃 | 시험 자료 | `ops:fixture` | 취소 시험 자료 경로 | `service:docker-manager` |

- 운영 키의 답은 순서가 있다. 키 없음 401, 모르는 키 403, 권한 헤더 없음이나 모르는 권한 422, 권한과 메서드·경로가 맞지 않음 403이다.
- 메서드와 경로를 묶는 규칙, 권한 헤더의 422, 소비자와 외부 시스템 검사는 앱에 남긴다. 키가 누구의 것인지와 어떤 권한이 있는지만 공용 함수가 정한다.
- 공용 시험 [test_map_service_scopes.py](../../packages/py/kor-travel-common/tests/web/test_map_service_scopes.py)가 옮긴 모양과 지금 규칙을 키, 권한 헤더, 메서드, 경로, 요구 권한의 모든 조합으로 대조한다. 다음 키도 지금 키와 같은 답을 받는다. Map은 이 파일의 `ops_verdict`와 `scoped_verdict`를 옮겨 쓴다.
- 403과 401을 나누는 목록에는 `inbound_credentials`가 돌려주는 값을 모두 넣는다. 관리 화면의 비밀도 들어 있다. 그 비밀을 확인하는 코드는 옮기지 않는다.
- 같은 헤더가 둘 이상이면 모두 막는다.

## 외부에 발급하는 키

### 요청을 확인하는 방식

요청은 메모리에 있는 키 목록과 호출 수만 확인하며 DB를 기다리지 않는다. 프로세스마다 작업 하나가 쌓인 호출 수를 기록한 뒤 키 목록을 다시 읽는다. [동기화 주기](../../packages/py/kor-travel-common/src/kortravelcommon/external_keys/runtime.py)는 시작 시각 기준 2.5초다. 첫 조회부터 처리 시간을 빼고 남은 시간만 기다린다. 한 주기를 넘기면 다음 작업을 바로 한 번 시작하고 밀린 횟수만큼 반복하지 않는다.

정상 DB에서 다른 프로세스에 변경을 반영하는 목표는 5초 이내다. 목록을 읽은 직후 바뀌어도 다음 동기화의 쓰기·읽기와 실행 지연에 2.5초의 여유가 있다. DB 지연이나 이벤트 루프 정체가 길어지면 5초를 넘을 수 있다.

| 상황 | 하는 일 |
|---|---|
| 키를 폐기함 | 폐기한 프로세스는 커밋 뒤 바로 다시 읽고, 다른 프로세스는 다음 조회가 성공하면 막는다 |
| DB가 멈춤 | 마지막 목록을 60초까지 쓴다. 그 뒤에는 폐기를 알 수 없으므로 503과 `Retry-After: 5`로 답한다 |
| 처음부터 DB를 읽지 못함 | 앱은 뜬다. 외부 키만 503이고 읽히면 바로 받는다 |
| 사용량을 쓰지 못함 | 메모리에 모았다가 다음에 쓴다. 경로 종류가 5,000개를 넘으면 `(기타)`로 합친다 |
| 앱이 정상으로 내려감 | 남은 사용량을 쓰고 끝난다(4초까지) |
| 앱이 갑자기 죽음 | 마지막 몇 초의 사용량이 빠진다 |

호출 한도는 시각 1분(예: 12:03:00~12:03:59)과 한국 시각 하루의 고정 창으로 센다. 넘으면 429와 창이 끝날 때까지의 초를 `Retry-After`로 준다. 막은 호출은 한도에 세지 않고 사용량에 따로 남긴다. 한도는 서버 보호용이며 정확한 계산에 쓰지 않는다. 다시 떠도 그날과 그 1분의 수를 이어서 센다.

### 새로 발급할 때의 한도

| 쓰는 곳 | 1분 | 하루 | 계산 |
|---|---:|---:|---|
| 서버나 앱(헤더) | 60회 | 10,000회 | 평균 1초에 한 번이다. 이런 키 10개가 모두 한도까지 불러도 초당 10회다 |
| 브라우저 지도(주소) | 300회 | 20,000회 | 사이트를 보는 사람이 키 하나를 함께 쓴다. 지도를 한 번 움직일 때 두세 번 부른다고 보면 1분에 100번 남짓 움직일 수 있다 |

소유자가 2026-12-23에 정했다. 사용량을 재서 정한 값이 아니라 추정이므로, 한 달 동안 쌓인 사용량을 보고 다시 본다. 발급할 때마다 바꿀 수 있고, `null`은 제한 없음이다.

**우리 앱끼리 쓰는 키는 한도를 비우고 만료를 "없음"으로 고른다.** 서버끼리의 통신에는 호출 수 제한이 없다고 소유자가 정했다. 화면은 기본 한도와 만료 1년을 미리 채워 둔다. 그대로 발급하면 대량 적재가 429로 막히고 1년 뒤에는 모든 호출이 막힌다. 이미 그렇게 발급했으면 "바꾸기"에서 고친다. 우리 앱의 호출을 서버끼리의 키로 옮기는 것은 [다음 단계](../tasks/T-524-service-tokens.md#다음-단계)다.

### 발급한 뒤에 바꾸기

- 한도, 만료일, 브라우저 키의 허용 사이트를 바꿀 수 있다. 이 기능 전에 발급한 키에도 한도와 만료일을 넣을 수 있다.
- 키의 값, 권한, 쓰는 곳(헤더나 브라우저)은 바꾸지 못한다. 새로 발급한다.
- 폐기했거나 만료된 키는 되살리지 않는다. 만료된 키도 폐기할 수 있다.
- 바꾼 값은 폐기와 같은 속도로 닿는다. 하루 한도를 올리면 다음 조회가 성공한 뒤 새 한도까지 다시 쓸 수 있다. 그날 센 호출 수는 그대로다.
- 누가 무엇을 바꿨는지는 앱의 감사 기록에 남긴다. `update_public_api_key`가 돌려주는 `changed`에 바꾸기 전과 후의 값이 있다.

### 주소에 붙이는 키

- 브라우저 지도처럼 헤더를 붙일 수 없는 곳에만 쓴다. 발급할 때 사이트(`https://example.com`)를 적으면 그 사이트에서 온 요청만 받는다. 적지 않으면 헤더로만 받는다.
- **사이트 확인은 보안 장치가 아니다.** `Origin`과 `Referer`는 브라우저 밖에서 마음대로 적을 수 있다. 다른 사이트가 키를 그대로 가져다 쓰는 것을 막을 뿐이고, 주소에 든 키는 누구나 볼 수 있다고 생각한다. 그래서 공개 자료 읽기 권한과 한도만 준다.
- 사이트를 적은 키는 헤더로 와도 사이트를 확인한다.
- `Referrer-Policy: no-referrer`인 사이트의 GET 요청에는 둘 다 없어 막힌다. 그 사이트는 `strict-origin-when-cross-origin`(브라우저 기본값)으로 바꾼다.
- 앱을 만드는 함수에서 `install_access_log_redaction()`을 부른다. uvicorn의 접근 로그와 오류 로그, httpx 로그에서 `key=` 값을 가린다. 운영 콘솔의 가림 규칙을 그대로 쓰므로 공인 IP도 가려진다. gateway와 CDN의 접근 로그는 앱이 가릴 수 없으니 그쪽 형식에서 query를 뺀다.

### 이미 발급한 키

migration을 해도 이미 발급한 키는 지금의 조건을 그대로 유지한다. 지금 되던 방법으로 그대로 된다. 옛 이미지가 넣는 행도 같으므로 옛 이미지와 새 이미지가 같은 표를 함께 쓸 수 있다.

### 되돌리기

1. 새 이미지에서 만료일, 한도, 사이트를 넣은 키를 모두 폐기한다. **만료된 키도 폐기한다.** 옛 이미지는 이 제한을 모르므로, 폐기하지 않으면 만료된 키를 다시 받는다. 사이트가 없고 아직 만료되지 않은 키는 폐기하는 대신 "바꾸기"로 한도와 만료일을 비워도 된다. 한도와 만료일이 없는 헤더 키는 그대로 두면 된다. 되돌린 뒤에는 예전 키처럼 주소로도 통한다.
2. 시작할 때 migration을 실행하거나 번호를 확인하는 앱(Map)은 새 이미지로 migration을 먼저 되돌린다. 그러지 않으면 옛 이미지가 모르는 번호를 보고 뜨지 않는다. 제한이 있는 키가 남아 있으면 되돌리기가 멈춘다. 새 표의 사용량은 사라진다.
3. 옛 이미지를 띄운다. 번호를 확인하지 않는 앱은 migration을 그대로 두어도 된다.

### 채택

0. engine을 만들 때 `hide_parameters=True`를 준다. SQLAlchemy가 문구와 로그에 붙이는 값(키의 지문)이 나오지 않는다. PostgreSQL이 오류의 상세(`DETAIL`)에 적는 값은 가리지 못한다. 공용 저장소의 발급은 이 상세까지 보고 지문이 없는 오류로 바꾼다. 앱이 키 표에 직접 쓰는 SQL이 있으면 그 오류를 그대로 로그에 남기지 않는다.
1. 표를 선언하고 `public_api_key_upgrade_sql(tables)`의 결과를 앱의 migration에 옮겨 적는다. 새 표 두 개에는 runtime 역할의 `SELECT, INSERT, UPDATE, DELETE` 권한이 필요하다.

   ```python
   TABLES = public_api_key_tables(metadata, schema="ops")            # Map, Geo
   TABLES = public_api_key_tables(metadata, id_column="id", id_type="integer")   # Concierge
   ```

2. 프로세스마다 저장소 하나를 만들고 lifespan에서 `await keys.start()`와 `await keys.stop()`을 부른다. `server_keys`에는 그 앱이 받는 서버 키를 모두 준다. 같은 값이 외부 키로 등록돼 있으면 쓰지 않는다. 사용 중인 키가 하나도 없을 때 받는 대체 키(`fallback_sha256`)가 있는 앱은 첫 키를 발급하는 순간 대체 키를 받지 않는다. **첫 발급 전에 대체 키를 쓰는 앱이 있는지 확인하고**, 있으면 그 앱의 키부터 발급해 바꾼다.
3. `public_api_key_dependency(keys, header=…, query=…)`를 공개 경로에 건다. 자기 규칙으로 키를 꺼내는 앱은 `keys.authenticate(value, via=…, site=…, operation=…)`를 직접 부른다.
4. 관리 API는 `issue_public_api_key`, `update_public_api_key`, `revoke_public_api_key`, `list_public_api_keys`, `public_api_key_usage`를 감사 기록과 같은 트랜잭션에서 부르고, commit한 뒤 `await keys.refresh()`를 부른다. 모델은 `external_keys.api`에 있다. 발급 응답에는 `Cache-Control: no-store`를 붙인다.
5. 정리 작업에서 `purge_public_api_key_usage(conn, TABLES, before=오늘-90일)`을 하루 한 번 부른다. 키 10개가 경로 30개를 쓰면 하루 300행이다.
6. 지표 뒤에 `keys.exposition("앱")`을 붙인다. 확인 결과별 횟수와 받을 수 있는 상태인지가 나오고 키 번호는 없다.
7. 앱의 라우터 전체로 `testing.api_callers.assert_external_key_stays_outside`를 돌린다. 외부 키를 앱이 읽는 모든 인증 헤더와 주소, Bearer에 넣어 보고, 내부 경로의 처리기가 실행되지 않은 채 401이나 403으로 막히는지 본다. 404는 없는 경로의 응답과 똑같을 때만 막힌 것으로 본다. 처리기 안에서 키를 확인하는 경로는 `checks_inside`로 적는다. `app.mount`로 붙인 ASGI 앱처럼 안을 볼 수 없는 것과 HEAD나 OPTIONS만 받는 경로는 실패로 알리므로, 따로 시험하고 `public`에서 뺀다. 응답만으로 구분할 수 없는 것도 있다. 키는 받아 놓고 의존성이 자료가 없다며 404나 403을 내는 경로와, 연결하기 전에 닫는 WebSocket이다. 이런 경로는 앱이 따로 시험한다.

### 관리 화면

아래 표와 기존 채택 절차는 T-524 전환 전의 동작을 기록한다. 새 버전은 이 문서 끝의 여섯 앱 외부 읽기 전환 규칙을 우선한다. Map도 브라우저 키를 발급하고 Geo도 두 위치의 키를 함께 받지 않는다.

`@kor-travel/ui/public-api-keys`의 `ExternalKeysScreen`에 앱의 요청 함수를 준다. 응답은 Python 모델의 JSON을 그대로 넣는다.

```tsx
<ExternalKeysScreen keys={list.data} loading={list.loading} error={list.failed ? "키 목록을 읽지 못했습니다." : null}
  onRetry={list.retry} canEdit={isAdmin}
  onRefresh={list.refresh}
  onIssue={(input) => post("/admin/api-keys", input)}                       // PublicApiKeyIssued
  onChange={(id, changes) => patch(`/admin/api-keys/${id}`, changes)}       // PublicApiKeyUpdate
  onRevoke={(id) => remove(`/admin/api-keys/${id}`)}
  loadUsage={(id, signal) => get(`/admin/api-keys/${id}/usage`, { signal })} />
```

- 요청 함수 세 개는 요청만 보낸다. 끝나면 화면이 `onRefresh`를 부른다. 목록을 다시 읽지 못해도 "바꾸지 못했습니다"로 보이지 않는다.
- 헤더로만 받는 앱(Map)은 `places={["server"]}`를 준다. 주지 않으면 쓸 수 없는 브라우저 키를 발급하게 된다. 예전 키의 표기도 "제한 없음" 대신 "헤더"가 된다.
- 발급 응답은 캐시와 로그에 남기지 않는다. 원문은 결과 창을 닫으면 사라진다.
- `canEdit`은 버튼을 숨길 뿐이다. 관리자 확인은 서버가 한다.
- 사용량은 한국 날짜로 30일 치를 준다. 주소로 화면을 구분하는 앱은 `usageKeyId`와 `onUsageKeyChange`를 준다.
- 바꾸기에서 폐기했거나 만료된 키(`PublicApiKeyNotEditable`)는 409로 답한다.

## 요청 기록

의존성을 통과하면 요청 기록(`ops_request_log`)의 `actor`에 이름이 남는다. 외부 키는 `external:<키 번호>`다. 종류와 권한도 남기려면 `request_log_caller_sql(cfg)`를 migration에 넣고, `RequestLogMiddleware`와 `request_log_writer`를 모두 `callers=True`로 켠다. 먼저 열을 만들고 나서 켠다. `RequestIdMiddleware`는 `RequestLogMiddleware`보다 바깥에 둔다. 가장 바깥에서 앞 요청의 이름을 비우기 때문이다. 안쪽에 두면 `actor_var`로만 남긴 이름이 기록 전에 지워진다. 운영 콘솔의 읽기 계약은 바뀌지 않는다.

## 앱마다 바꿀 곳

환경 변수의 지금 이름과 값은 그대로 둔다. 단, 32자보다 짧은 키는 [채택 전에](#채택하기-전에-키의-길이) 바꾼다. 새 이름은 키를 바꿀 때만 채운다. 부르는 앱과 함께 배포할 필요가 없다.

### 서버끼리의 키

| 앱 | 코드 | 새 환경 변수 | 함께 바꿀 곳 |
|---|---|---|---|
| forest | `backend/app/service_exports.py`의 `require_service_access`, `core/config.py` | `FOREST_SERVICE_EXPORT_TOKEN_NEXT` | 가림과 구별 목록(`core/http_metrics.py`, `core/ops_console.py`, `dagster/definitions.py`), compose 두 개와 `.env` 예시. 시험의 토큰이 같은 글자를 반복한 값이면 무작위 모양으로 |
| Transport | `backend/app/service_exports.py`의 `require_service_access`, `fuel_mcp.py`의 `ServiceTokenGate`(ASGI라 `check_service_token`을 쓴다), `core/config.py` | `TRANSPORT_SERVICE_EXPORT_TOKEN_NEXT` | 위와 같은 목록과 `main.py`, `services/fuel_manual_refresh.py`. 페이지 표시(cursor)를 이 키로 서명하는 `service_transport.py`, `services/export_current.py`, `export_price_history.py`, `export_references.py`, `fuel_price_history.py` |
| Weather | `kortravelweather_api/auth.py`의 `require_service_reader`, `src/kortravelweather/settings.py` | `KOR_TRAVEL_WEATHER_SERVICE_READ_TOKEN_NEXT` | `ops_live.py`의 가림 목록, `compose.yaml`, `.env.example` |
| Map | `kortravelmap/api/auth.py`, `settings.py`의 자격 증명 목록, `build_request_id_trust` | 지금 이름마다 `_NEXT`. SHA-256 이름은 `…_TOKEN_SHA256_NEXT`. cache target은 principal에 `next_token_sha256` | `docker-compose.yml`, `docker/api-entrypoint.sh`, `.env.example`, `route_policy.py`(의존성 이름을 바꾸지 않으면 그대로) |
| Concierge | `core/config.py`의 `API_KEYS`, `core/security.py`. 목록의 항목마다 `ServiceKey`를 하나씩 만든다 | 없음. 목록에 새 키를 더했다가 옛 키를 뺀다 | 화면이 쓰는 `BACKEND_API_KEY`는 목록에 있는 값이어야 한다. 외부 키 저장소의 `server_keys`에 같은 목록을 준다 |
| Geo, PinVi | 없음 | 없음 | 없음 |

forest와 Transport는 `on_reject=hidden_rejection`과 `networks`를, Weather는 앱의 401·404를 그대로 내는 `on_reject`를 준다. migration은 없다.

### 외부에 발급하는 키

| 앱 | migration | 코드 | 지킬 것 |
|---|---|---|---|
| Map | `ops.public_api_keys`에 열 다섯 개, 새 표 두 개, `runtime_privileges.py`와 `alembic_exclusions.py`에 새 표 | `src/kortravelmap/infra/public_api_keys.py`를 지우고 공용 저장소로. `auth.py`의 `require_public_api_key`, `routers/admin_auth.py`, `app.py`의 lifespan. OpenAPI와 두 곳의 타입 다시 만들기 | 관리 화면과 서버 키가 먼저 통과하는 순서, `public_api_key_required`. `public_api_key_cache_ttl_s`는 쓰지 않게 된다. 헤더로만 받는다. `_require_scoped_service_principal`이 공개 키를 조회해 401과 403을 나누는 곳은 `keys.recognizes(value)`로 바꾼다. 호출을 세지 않고 DB를 읽지 않는다 |
| Geo | 같음. 이름에 `schema="ops"`. `infra/sql.py`와 `sql/ddl/001_schema.sql`에도 같은 열과 새 표를 넣는다. `init-db`로 만드는 DB는 migration을 거치지 않는다 | `infra/public_api_keys.py`, `api/public_api_key.py`, `api/routers/admin.py`, `client.py`, `dto/admin.py`. `api/log_redaction.py`는 `install_access_log_redaction(REDACTOR)`로 | VWorld 호환 `?key=`와 두 자리에 같은 키를 보내도 되는 규칙은 앱의 `_resolve_public_api_key`에 남긴다. 활성 키가 없을 때 받던 키는 `fallback_sha256`으로 준다. 첫 키를 발급하기 전에 그 키를 쓰는 앱이 있는지 확인한다 |
| Concierge | `public_api_keys`에 같은 열, 새 표 두 개. 지금의 `scope` 열은 남긴다 | `services/public_api_key_service.py`, `core/security.py`, `api/routes.py`, `frontend/src/components/SettingsPanel.tsx` | migration 맨 앞에 `public_api_key_admin_guard_sql(TABLES)`를 넣는다. 공개 읽기가 아닌 사용 중인 키가 있으면 아무것도 바꾸지 않고 멈춘다. 발급 화면과 API에서 관리자 권한을 뺀다. 고정 키 목록은 [서버 키](#서버끼리의-키-1)로 만든다. 새로 발급하는 키의 이름은 80자까지다 |
| forest, Transport, Weather, PinVi | 없음 | 없음 | 외부에 열기로 정한 뒤 같은 순서로 새로 만든다 |

채택 전후로 이미 발급한 키 하나로 헤더와 주소의 답이 같은지 확인한다. 실제로 외부에 열거나 키를 발급하는 것은 소유자가 정하며, 그 전에 내보낼 자료마다 출처의 이용 조건을 확인한다. 한 장소에 여러 출처의 값이 섞이면 칸마다 확인한다.

## T-524 · 여섯 앱 외부 읽기 전환

외부 읽기의 헤더는 Geo `X-KTG-API-Key`, Concierge `X-KTC-API-Key`, Map `X-KTM-API-Key`, Forest `X-KTF-API-Key`, Transport `X-KTT-API-Key`, Weather `X-KTW-API-Key`다. Map의 `X-Kor-Travel-Map-Api-Key`와 Concierge의 `X-API-Key`는 전환 중 한 이름으로만 받는다. 중복이나 헤더와 주소의 혼용은 값이 같아도 거절한다.

- 앱은 관리자 프록시와 역할 또는 내부 호출자의 목적별 서비스 인증을 먼저 검사한다. 보낸 인증이 틀리면 외부 키나 IP 대역만으로 통과시키지 않는다. 사용자 지도에는 별도 로그인 세션이 필요하다.
- 브라우저 키의 주소 전달은 앱이 지정한 공개 읽기 경로의 GET·HEAD만 허용한다. 헤더도 같은 범위이며 아래 Geo 예외만 추가한다. 서비스 토큰·관리자 키는 주소로 받지 않는다. 브라우저용은 허용 사이트를 등록해 발급하고 `?key=`를 쓸 수 있다. 사이트 없는 옛 키와 대체 키는 헤더로 전환한다. 프록시·앱·오류 기록에 주소의 키를 남기지 않는다.
- 전환 전에 앱마다 기존 호출자의 헤더·주소·서비스 토큰 유무를 값 없이 조사한다. 옛 주소 키 이용자는 허용 사이트가 있는 브라우저 키로 교체하고, 익명 외부 이용자는 키를 발급받는다. 내부 이용자는 서비스 인증을 먼저 연결한다. 호출자 전환과 거절 시험 뒤 운영에 반영한다.

Geo는 본문 조회용 POST 여섯 개만 `header_read_posts`에 지정한다. 대상은 `/v2/geocode`, `/v2/reverse`, `/v2/search`, `/v2/regions/within-radius`, `/v2/dataset/version`, `/v2/dataset/history`다. 다른 다섯 앱은 비워 둔다. 이때도 `?key=`는 금지한다. 허용 목록에 외부 변경 기능이나 관리자 기능은 등록하지 않는다. 기존 고정 키와 외부 키가 헤더를 공유하는 앱은 `credential`로 중복부터 검사하고, 서버 인증에 해당하지 않는 경우에만 `check`로 공개 읽기를 확인한다.
