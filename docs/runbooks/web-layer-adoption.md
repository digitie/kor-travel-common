# 웹 계층(extra `web`) 채택 가이드

`kortravelcommon.web`은 FastAPI·ASGI 서비스가 같은 방식으로 실패를 알리고 시간 상한을 지키도록 돕는 프리미티브다. 앱의 오류 봉투·설정 이름·지표 이름·DB 스키마는 앱이 소유한다. common은 계약과 기본 구현만 제공한다.

설치는 `kor-travel-common[web]`(FastAPI·pydantic·SQLAlchemy asyncio)이다. 하위 모듈은 서로 독립이므로 필요한 것만 import한다. `web.db_errors`·`web.read_budget`은 FastAPI를 import하지 않는다(SQLAlchemy만). 앱 core(infra·repository)가 "core는 FastAPI를 import하지 않는다" 규칙(예: Map import-linter ADR-020)을 지키면서 쓸 수 있다.

## 1. 문제 응답, 일시 DB 오류, 시간 상한

| 모듈 | 제공 | 원천 |
|---|---|---|
| `web.problems` | `problem_body`·`problem_response`·`ProblemException`·`unavailable`·`too_many_requests`·`problem_exception_handler`·`retry_after_seconds`·`status_phrase` | Transport `core/problems.py` |
| `web.db_errors` | `is_transient_db_error(exc, contention=True, extra_types=())`·`is_connection_loss`·`sqlstate`·`transient_cause`·`driver_error_name` | Weather `api/db_errors.py`, Transport `core/problems.py` |
| `web.transient_db` | `TransientDbMiddleware`(응답 시작 전만 503 변환)·`OutageLog` | Transport `core/export_guard.py` |
| `web.deadline` | `deadline_route(seconds, on_timeout=, read_seconds=None)`·`mark_phase`·`current_phase` | Transport `core/export_guard.py` |
| `web.read_budget` | `READ_DEADLINE`·`read_deadline`·`statement_timeout_ms`·`statement_budget_params`·`apply_statement_budget`(async)·`apply_statement_budget_sync`·`ReadBudgetExceeded`·`DeadlineQueuePool`·`DeadlineAsyncQueuePool` | Map `infra/public_read_budget.py`, Weather `read_deadline.py`·`api/read_limits.py` |

계약:

- problem 본문에 `code`가 없으면 예전 본문과 바이트까지 같다. 소비자는 모르는 `code`를 `code` 없음과 같게 다룬다. `code` 목록과 code별 `Retry-After`는 앱이 `StrEnum`으로 가진다.
- `Retry-After`는 1 이상 정수 초다. 힌트일 뿐이며 소비자가 정기 polling을 멈출 근거가 아니다.
- `problem_exception_handler`는 204·304를 본문 없이 내고, 표준에 없는 상태(예: 499)의 title은 `"Error"`다. `code`가 있으면 status·code·경로·detail을 남긴다(5xx는 WARNING, 그 밖은 INFO).
- 일시 DB 분류는 `orig`→`__cause__` 사슬의 SQLSTATE만 본다. 처리 중 새로 난 예외(`__context__`)가 분류를 바꾸지 않는다. SQLSTATE 없는 `OperationalError`(접속 거부·끊김)는 인증·접속 규칙·없는 DB 같은 영문 서버 문장이 아니면 일시 장애다. 문장 상한(57014)을 따로 code로 가르는 앱은 `contention=False`로 부른다.
- `TransientDbMiddleware`는 가장 안쪽에 둔다. 이미 시작된 stream의 예외는 바꾸지 않고 원래대로 올린다. 앱 전체 exception handler를 DB 예외 class에 등록하지 않는다.
- `deadline_route`의 상한은 앞단 소비자의 read timeout보다 짧게 잡는다(예: Map read timeout 30초 → 25초). handler 안에서 난 `TimeoutError`는 상한 초과가 아니므로 그대로 올라간다. stream 본문 전송은 handler 반환 뒤라 상한 밖이다.
- 읽기 마감은 handler 범위에서만 건다. `deadline_route(read_seconds=...)`가 그렇게 하고, 끝나면 되돌린다. `asyncio.create_task`·`BackgroundTasks`·응답 뒤에 정리되는 yield 의존성 아래 작업은 문맥을 물려받으므로, 그런 곳에서 `read_deadline`을 열면 요청 뒤에도 지난 마감이 남는다(pool 대기 0, 즉시 `ReadBudgetExceeded`).
- `statement_timeout_ms(deadline)`의 `deadline`을 생략하면 `READ_DEADLINE`, `None`을 넘기면 "마감 없음"이다. 마감이 없으면 상한을 걸지 않는다(Dagster·CLI·관리).
- `ReadBudgetExceeded`는 `TimeoutError`가 아니다. 남은 시간은 줄기만 하므로 재시도하지 않고 503(예: `READ_TIMEOUT`)으로 바꾼다.
- `lock_timeout_ms`·`floor_ms`는 1 이상이다. PostgreSQL에서 0은 "상한 없음"이라 거절한다.
- `Deadline*Pool`의 `recreate()`(`engine.dispose()`)는 문맥 마감 대신 기준값으로 새 pool을 만든다.

### 앱별 이관 메모

| 앱 | 바꿀 것 | 유지할 것·주의 |
|---|---|---|
| Transport | `CodedHTTPException`·`problem_body` → `web.problems`. `is_transient_db_error` → `web.db_errors.is_transient_db_error(exc, contention=False, extra_types=(DatabaseConnectError,))`. `ExportTransientDbMiddleware` → `TransientDbMiddleware(path_prefixes=("/v1/service/exports/",))`. `ExportDeadlineRoute` → `deadline_route(25, on_timeout=...)` + `mark_phase("building")`(콜백이 phase로 `EXPORT_PREPARE_TIMEOUT`·`TRANSIENT_DB`를 가른다) | `ProblemCode`·`RETRY_AFTER_SECONDS`·`source_retry_after_seconds`·`coded_not_found`는 앱에 남긴다. **동작 차이**: 원본은 SQLSTATE 없는 `OperationalError`를 500으로 두고 `pg_error_info`로 `__context__`까지 SQLSTATE를 찾았다. 공용판은 그것을 503으로 보고 `__context__`를 보지 않는다. 채택 PR에서 두 경우를 시험으로 확인한다 |
| Weather | `api/db_errors.py`·`export_db_errors.py` → `web.db_errors`(export 쪽은 `contention=True` 기본). `read_deadline.ReadDeadlineQueuePool` → `DeadlineQueuePool`을 상속한 하위 class로 바꾸고 `connect()`의 `read_stage("pool_admission")` 관측을 그 하위 class에 남긴다. `PUBLIC_READ_DEADLINE` → `READ_DEADLINE` | psycopg 동기 engine의 문장별 재무장 listener(`read_limits.install_public_read_limits`)·`_STATEMENT_CAP`·`_CANCELLED`·`read_stage`는 앱에 남긴다. listener는 마감 값만 `READ_DEADLINE`에서 읽는다 |
| Map | `infra/public_read_budget.py`의 계산 → `statement_timeout_ms(deadline)`. `api/db.py`의 `after_begin` listener(동기)는 `apply_statement_budget_sync(connection, deadline, lock_timeout_ms=None)` 또는 `statement_timeout_ms`로 건다 | 마감을 `session.info`에 싣는 방식(ADR-112 `transaction_limits`와 섞지 않으려는 결정)은 유지하고 `deadline=`으로 명시해 넘긴다. 마감이 없는 세션은 `deadline=None`을 넘겨 문맥 값을 보지 않게 한다. `ReadBudgetExceeded`는 원본처럼 `Exception` 하위다 |
| Geo·PinVi·Concierge | 공개 503·429에 `code`·`Retry-After`가 필요할 때 `web.problems` | 앱 고유 봉투(geo VWorld 형식, PinVi `build_error`)는 `ProblemException.code`·`retry_after`만 읽어 옮긴다 |

검증: 앱 시험에서 503 본문의 `code`·`Retry-After`, stream 도중 예외가 503으로 바뀌지 않음, 마감 없는 문맥에서 문장 상한을 걸지 않음, background task가 마감을 물려받지 않음을 확인한다.

## 3. 조건부 응답, 직렬화 offload, 요청 관측, 결과 캐시, warmup

| 모듈 | 제공 | 원천 |
|---|---|---|
| `web.conditional` | `weak_etag(*parts, version=)`·`etag_matches`·`NotModified`·`raise_if_not_modified`·`not_modified_response`·`not_modified_handler` | Weather `export_conditional.py` |
| `web.offload` | `render_json(model, value, accept_encoding=, etag=, headers=)`·`respond(work)`·`accepts_gzip`·`accept_encoding` | Weather `api/public_response.py` |
| `web.timing` | `ServerTimingMiddleware(slow_threshold_ms=, path_thresholds_ms=, always_log_prefixes=, always_label=, header=False, counters=(), on_complete=)`·`observe_engine`·`observe_native_statement`·`count`·`current_timing`·`RequestSample`·`route_label` | Transport `core/read_timing.py` |
| `web.result_cache` | `ResultCache(max_bytes, ttl_seconds=, encode=, decode=, cacheable=, on_outcome=)`·`cache_key(namespace, release, **options)` | Geo `infra/result_cache.py` |
| `web.warmup` | `StartupWarmup(steps, state=, budget_seconds=, busy=)`·`WarmupStep`·`WarmupState.readiness(*checks)`·`readiness_status(state, *checks)`·`stop_warmup`·`RequestActivityMiddleware`·`prefill_pool` | Weather `api/prewarm.py`, Transport `services/startup_warmup.py` |

계약:

- ETag는 내용·페이지 식별·상태 token의 digest인 약한 ETag다. 입력은 JSON 값만 받는다(set·임의 객체·pydantic model·NaN은 거절 — worker마다 digest가 달라지면 304가 깨진다). pydantic은 `model_dump(mode="json")`으로 바꿔 넘긴다. handle·요청마다 바뀌는 값(snapshot id·`generated_at`·`request_id`·cursor)은 넣지 않는다. `If-None-Match` 비교는 약한 비교이고 `*`를 받는다. 본문을 읽기 **전에** `raise_if_not_modified`를 부르고, 304에는 200과 같은 `ETag`·상태 헤더와 `Vary`(기본 `Accept-Encoding`)를 싣는다. 헤더 이름은 소문자로 합친다. cursor가 있는 응답은 앱이 `Cache-Control: no-store`를 싣는다.
- `respond(work)`는 DB 읽기·변환·직렬화·gzip을 한 동기 함수로 worker thread에서 돌린다. `Request`는 thread로 넘기지 않는다. gzip은 `q=0` 없이 허용하고 본문이 1024바이트 이상일 때만 하며(`mtime=0`, 결정적), 항상 `Vary: Accept-Encoding`을 싣는다. 이런 경로에 `GZipMiddleware`를 겹치지 않는다.
- `Server-Timing` 헤더는 기본으로 끈다(`header=False`). `sql_count`·`pool`은 결과 캐시 적중과 내부 부하를 공개 client에 드러내므로 서비스 간 호출 경로에서만 켜거나 edge에서 지운다. 필드 순서는 `app`·`sql`·`sql_count`·`cpu`·`pool`·`loop_cpu`·앱 계수다. `counters=`로 등록한 계수는 0이어도 등록 순서로 싣고, 나머지 계수는 처음 센 순서로 뒤에 붙는다. 계수 이름은 ASCII 식별자다. 로그에는 route template·method·status·비용만 남고 실제 경로 값·질의·본문·예외 메시지는 남지 않는다. 느린 요청과 `always_log_prefixes` 경로는 WARNING 한 줄이다. 표본 저장·지표는 `on_complete` 콜백에서 앱이 한다(콜백 실패는 예외 종류만 WARNING).
- 결과 캐시 키에는 serving release와 결과를 바꾸는 옵션을 모두 넣는다. 일시 장애로 줄어든 답은 `cacheable`로 거른다. 처음 적재한 요청을 포함해 모든 호출자가 bytes에서 새로 decode한 값을 받는다(miss와 hit의 값 모양이 같다). 캐시를 쓰지 않는 bypass만 loader 값을 그대로 준다. 적재는 빈 문맥에서 돈다(요청 관측·마감을 물려받지 않는다). 그래서 loader가 DB를 읽으면 loader 안에서 `read_budget.read_deadline(<고정 상한>)`을 직접 열어 문장 상한을 건다. miss 적재의 SQL은 요청의 `Server-Timing`·느린 로그에 잡히지 않는다. 기본 인코더는 JSON 밖 값(날짜 등)을 문자열로 둔다. 기다리던 요청이 모두 끊기면 적재를 취소한다.
- warmup은 포트 열기를 막지 않는 task 하나다. 단계마다 남은 예산을 `asyncio.timeout`으로 건다. worker thread 단계는 취소로 멈추지 않으므로 단계 안에서 `read_budget.read_deadline`·문장 상한을 건다. `busy()`(예: `RequestActivity.active >= 2`)면 남은 단계를 생략한다. `/ready`는 warmup 중 503, 끝났거나 꺼져 있으면 200이며 다른 필수 점검(bool)과 `readiness_status(state, *checks)`·`readiness(*checks)`로 AND한다(본문 `ready`와 상태 코드가 같다). `bounded_probe` 결과는 `isinstance(result, ProbeSuccess)`로 bool을 만들어 넘긴다. 단계 반환값 형식이 틀리면 그 단계는 `failed`다. 완료 요약 한 줄은 성공도 WARNING이다(운영 uvicorn은 WARNING 미만을 버린다). 로그에는 예외 종류와 SQLSTATE만 남긴다. `prefill_pool`은 pool을 `size`까지 동시에 쥐어 채우고 새로 연 연결 수를 돌려준다.

### 앱별 이관 메모

| 앱 | 바꿀 것 | 유지할 것·주의 |
|---|---|---|
| Weather | `export_conditional.content_etag`·`matches_etag`·`ExportNotModified` → `weak_etag(..., version="content-v1")`·`etag_matches`·`web.conditional.NotModified`(digest 방식이 sha256→blake2b로 바뀌어 첫 배포 뒤 한 번은 200이다). `public_response.render`·`respond`·`accepts_gzip` → `web.offload`(봉투 `Envelope`·`Meta`는 앱이 만들어 `render_json`에 넘긴다). `prewarm.ApiPrewarm` → 앱 단계를 `WarmupStep`으로 감싼 `StartupWarmup`, `PrewarmState`·`ReadinessOut` → `WarmupState`·`readiness()` | `read_stage` 관측, 마커 묶음 나누기·상세 하위 읽기·thread 취소 신호(`_CANCELLED`)는 앱 단계 안에 남는다. **동작 차이**: (1) 원본 `public_response.NotModified`는 work가 **반환**하는 값이지만 공용판은 work가 `web.conditional.NotModified`를 **raise**한다. (2) 원본 `data_etag(data_type, data, *parts)`(`TypeAdapter.dump_json` digest)는 대응 함수가 없다 — `weak_etag(adapter.dump_python(data, mode="json"), *parts)`로 옮기며 digest가 바뀐다. (3) `accepts_gzip`이 `*`도 허용한다 |
| Transport | `ReadTimingMiddleware`·`observe_engine`·`observe_page_build`·`observe_fingerprint`·`observe_native_statement` → `ServerTimingMiddleware(header=True, counters=("page_builds", "fingerprint_calculations"), always_log_prefixes=("/v1/service/exports/",), always_label="export_request", path_thresholds_ms={"/v1/service/exports/": 5000})`·`observe_engine`·`count("page_builds")`·`count("fingerprint_calculations")`·`web.timing.observe_native_statement`(앱의 옛 ContextVar를 남기면 공용 계수와 따로 논다). `startup_warmup.prefill_pool` → `web.warmup.prefill_pool`(원본은 빈 자리만큼만 쥐었고 공용판은 쉬는 연결까지 `size`개를 동시에 쥔다) | 주차 이력 캐시 시작 순서. **동작 차이**: 로그 줄에서 `page_builds`·`fingerprint_calculations`가 `error=` 뒤 `이름=값`으로 옮겨 가고, `Server-Timing`에서 두 계수가 `pool`·`loop_cpu` 뒤로 간다(`counters=`로 등록하면 0이어도 항상 실린다). `docs/runbooks/request-timing-logs.md`와 로그 파싱·시험을 함께 고친다. `reference_payload_fingerprint`(코드 지문)는 ETag가 아니라 artifact 재사용 키라 범위 밖이다 |
| Geo | `infra/result_cache.MemoryResultCache` → `ResultCache(encode=orjson.dumps, decode=orjson.loads, ttl_seconds=300, max_in_flight=128, cacheable=<status OK·geometry_error 없음>, on_outcome=<record_memory_result_cache>)`, 키는 `cache_key(service, release, ...)` | `slow_observability`의 PG 표본 저장·EXPLAIN은 앱에 남기고 `ServerTimingMiddleware(on_complete=...)`에서 받는다. **동작 차이**: 원본은 적재가 첫 요청의 문맥(관측 `_REQUEST_CONTEXT`·마감)을 물려받았다. 공용판은 빈 문맥이라 loader가 마감을 직접 건다 |
| Concierge | `/health`만 있다. `/readyz`는 `ok = isinstance(await bounded_probe(db_check), ProbeSuccess)`, 상태 `readiness_status(WarmupState(), ok)`, 본문 `WarmupState().readiness(ok)`로 곧바로 만들 수 있다(warmup 없는 `WarmupState()`는 `disabled`=준비됨) | — |
| Map·PinVi | 큰 공개 응답·ETag가 필요한 경로부터 `web.offload`·`web.conditional` | — |

검증: 304에 본문이 없고 ETag가 200과 같음, 304 경로가 본문 적재를 부르지 않음, `Server-Timing`에 실제 경로 값이 없음, warmup 중 `/ready` 503·완료 뒤 200을 앱 시험으로 확인한다. `prefill_pool`은 PostgreSQL에서만 동작하며 common 시험은 PostgreSQL 없이 돈다(NOT_RUN).
