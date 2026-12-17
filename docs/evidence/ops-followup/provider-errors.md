# provider 실패 판정·재시도·회로 승격(2026-12-17)

공용화 브리프 B3·B11과 Concierge 추가 항목(재시도 루프, 호출 로그 대상)의 Python 몫이다. 이 PR은
소비자 저장소를 바꾸지 않는다. 아래 표는 각 앱이 이관 PR에서 할 일이다.

## 무엇을 합쳤나

| 앱 | 원천 | common |
|---|---|---|
| Map | `dagster/upstream_transient.py`(상태·lib 속성·전송 예외·선언 목록), `quota_exhaustion.py`(일일 한도), `upstream_retry.py`의 `NONRETRYABLE_FAILURE_KINDS` | `ProviderErrorPolicy.classify` — 판정 순서·429 처리·명시적 원인만 따르는 규칙이 같다 |
| PinVi | `apps/etl/pinvi/etl/provider_errors.py`(`*SchemaDriftError`) | `find_schema_drift`·`Verdict.SCHEMA_DRIFT`, `dagster_retry.fail_fast_on_terminal` |
| PinVi | `apps/api/app/clients/_resilience.py` `TransportCircuit` | `circuit.TransportCircuit`(임계 인자, 기본 3) |
| Concierge | `dagster/runtime.py` `is_transient_error`·`is_deterministic_error`, `scheduler/db_retry.py` `is_transient_database_error`, `etl/geocoding.py` `classify_geocode_exception`, `etl/admin_region_refresh.py` `is_transient_http_error` | HTTP는 `classify`, DB는 `pg_verdict(exc, also_transient=...)` |
| Concierge | `etl/gemini_client.py`·`deepseek_client.py`·`youtube_client.py`의 `for attempt in range(...)` 루프 | `retrying.call_with_retries(retry_result=..., cancelled=...)` |
| Concierge | `core/ops_console.py` `CallLogTransport`·`target_for` | `ops.calllog.AsyncCallLogTransport(target=host_target({...}))` |

## 판정 규칙(요약)

1. 예외 사슬 어디든(`__cause__`·`__context__`·ExceptionGroup) 일일 한도 소진이 있으면 `QUOTA`, 형식 변경이
   있으면 `SCHEMA_DRIFT`. HTTP 429는 한도가 아니다(초·분 throttle — 재시도한다).
2. 그 밖에는 바깥 예외부터 `__cause__`만 따라가며 처음 나온 판정: 오류 HTTP 상태(408·425·429·500·502·503·504만
   일시) → `retryable` → `failure_kind` → httpx 전송 예외·`TimeoutError`·`ConnectionError` → 선언 결과 코드 →
   선언 타입.
3. 신호가 없으면 `DETERMINISTIC`(fail-closed).

## 앱별 이관

| 앱 | 할 일 | 주의 |
|---|---|---|
| Map | `upstream_transient.is_transient_upstream_failure`를 `MAP_POLICY.classify(exc) is Verdict.TRANSIENT`로, `quota_exhaustion_cause`를 `MAP_POLICY.find_quota_exhaustion`으로 바꾼다. `MAP_POLICY = DEFAULT_POLICY.extend(transient_types={("datagokr","TransportError"),("mois","MoisServerError"),("mcst","McstNetworkError"),("seoulgokr","SeoulHttpError")}, transient_result_codes={"datagokr": ("code", {"FILE_METADATA_CHANGED"})}, quota_result_codes={"datagokr":"code","krheritage":"code","mois":"result_code"})` | `raise_terminal_if_quota_exhausted`의 관측 요청 수 metadata는 Map에 남기고, `terminal_failure`의 metadata에 더한다. `retry_upstream`의 `RetryBudget`(run 단위 예산)은 Map 고유라 남는다 |
| PinVi ETL | `fail_fast_on_provider_drift(provider)`를 `fail_fast_on_terminal(provider)`로 바꾼다 | 한도 소진도 재시도를 끈다(새 동작). provider가 `failure_kind="quota"`를 붙이는지 확인한다 |
| PinVi API | `clients/_resilience.py`의 `TransportCircuit`를 `circuit.TransportCircuit`로. `BULKHEAD_REJECTIONS` counter는 앱에 남긴다 | token이 `CircuitToken`(NamedTuple)이라 기존 tuple 비교는 그대로 동작한다 |
| Concierge | `is_transient_error`를 `classify(exc) is TRANSIENT or pg_verdict(exc, also_transient={"57014","53","58"}) is TRANSIENT`로, `is_deterministic_error`를 `pg_verdict(exc) is DETERMINISTIC`로. `db_retry.is_transient_database_error`는 `pg_verdict(exc) is TRANSIENT`(+ `OSError` errno 규칙은 앱에 남김). Gemini·DeepSeek 루프는 `call_with_retries(lambda n: recorded_post(..., attempt=n), retry_result=lambda r: r.status_code in RETRYABLE_STATUS, cancelled=cancelled, policy=RetryPolicy(max_attempts=LLM_RETRY_MAX_ATTEMPTS, ...))`. 호출 로그는 `CallLogTransport` 대신 common `AsyncCallLogTransport(inner, target=host_target(HOSTS), sink=...)` | `requests` 예외는 `ConnectionError`(`requests.ConnectionError`는 `IOError` 하위, builtin `ConnectionError` 아님)라 `should_retry=lambda e: isinstance(e, requests.RequestException) and not isinstance(e, _NON_RETRYABLE_REQUEST_EXC)`를 준다. 설정 URL(geo·RustFS) host는 시작 때 `HOSTS`에 넣는다 |
| Geo·Transport·Weather | 해당 코드가 비슷한 곳(transport `services/*` 재시도 루프)은 `retrying`과 `dagster_retry.retry_in_op(should_retry=policy.is_transient)`를 쓴다 | 이관은 각 앱 task로 |

## 검증

- `uv run pytest -q tests/test_provider_errors.py tests/test_retrying.py tests/test_circuit.py tests/test_dagster_retry.py tests/ops/test_ops_calllog.py`
- core 설치 import(httpx·dagster 없음): CI `python-package`의 core venv 검사에 세 모듈을 더했다.
- 소비자 실측: NOT_RUN(이관 PR에서)
