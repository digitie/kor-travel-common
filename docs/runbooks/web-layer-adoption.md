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
