# 웹 계층(extra `web`) 채택 가이드

`kortravelcommon.web`은 FastAPI·ASGI 서비스가 같은 방식으로 실패를 알리고, 시간 상한을 지키고, 입장을 제한하도록 돕는 프리미티브다. 앱의 오류 봉투·설정 이름·지표 이름·DB 스키마는 앱이 소유한다. common은 계약과 기본 구현만 제공한다.

설치는 `kor-travel-common[web]`(FastAPI·pydantic·SQLAlchemy asyncio)이다. 하위 모듈은 서로 독립이므로 필요한 것만 import한다.

## 1. 문제 응답과 일시 DB 오류

| 모듈 | 제공 | 원천 |
|---|---|---|
| `web.problems` | `problem_body`·`problem_response`·`ProblemException`·`unavailable`·`too_many_requests`·`problem_exception_handler`·`retry_after_seconds` | Transport `core/problems.py` |
| `web.db_errors` | `is_transient_db_error(exc, contention=True, extra_types=())`·`is_connection_loss`·`sqlstate`·`transient_cause`·`driver_error_name` | Weather `api/db_errors.py`, Transport `core/problems.py` |
| `web.transient_db` | `TransientDbMiddleware`(응답 시작 전만 503 변환)·`OutageLog` | Transport `core/export_guard.py` |
| `web.deadline` | `deadline_route`·`mark_phase`, `read_deadline`·`statement_timeout_ms`·`apply_statement_budget`, `DeadlineQueuePool`·`DeadlineAsyncQueuePool` | Transport `export_guard.py`, Weather `read_deadline.py`·`read_limits.py`, Map `infra/public_read_budget.py` |

계약:

- problem 본문에 `code`가 없으면 예전 본문과 바이트까지 같다. 소비자는 모르는 `code`를 `code` 없음과 같게 다룬다. `code` 목록과 code별 `Retry-After`는 앱이 `StrEnum`으로 가진다.
- `Retry-After`는 1 이상 정수 초다. 힌트일 뿐이며 소비자가 정기 polling을 멈출 근거가 아니다.
- 일시 DB 분류는 `orig`→`__cause__` 사슬의 SQLSTATE만 본다. 처리 중 새로 난 예외(`__context__`)가 분류를 바꾸지 않는다. 문장 상한(57014)을 따로 code로 가르는 앱은 `contention=False`로 부른다.
- `TransientDbMiddleware`는 가장 안쪽에 둔다. 이미 시작된 stream의 예외는 바꾸지 않고 원래대로 올린다. 앱 전체 exception handler를 DB 예외 class에 등록하지 않는다.
- `deadline_route`의 상한은 앞단 소비자의 read timeout보다 짧게 잡는다(예: Map read timeout 30초 → 25초). handler 안에서 난 `TimeoutError`는 상한 초과가 아니므로 그대로 올라간다.
- 읽기 마감이 없는 문맥(Dagster·CLI·관리)에서는 `apply_statement_budget`·`Deadline*Pool`이 아무것도 바꾸지 않는다. 마감 여유 이하만 남으면 SQL을 보내기 전에 `ReadBudgetExceeded`가 올라간다.

### 앱별 이관 메모

| 앱 | 바꿀 것 | 유지할 것 |
|---|---|---|
| Transport | `core/problems.py`의 `CodedHTTPException`·`problem_body`·`is_transient_db_error`·`transient_cause` → `web.problems`·`web.db_errors`(`contention=False`, `extra_types=(DatabaseConnectError,)`). `ExportTransientDbMiddleware` → `TransientDbMiddleware(path_prefixes=("/v1/service/exports/",))`. `ExportDeadlineRoute` → `deadline_route(25, on_timeout=...)` + `mark_phase("building")` | `ProblemCode`·`RETRY_AFTER_SECONDS`·`source_retry_after_seconds`·`coded_not_found` |
| Weather | `api/db_errors.py`·`export_db_errors.py` → `web.db_errors`. `read_deadline.ReadDeadlineQueuePool` → `DeadlineQueuePool`(`PUBLIC_READ_DEADLINE` 대신 `READ_DEADLINE`) | psycopg 동기 engine의 문장별 재무장 listener(`read_limits.install_public_read_limits`)와 `read_stage` 관측은 앱에 남긴다. 마감 값만 `READ_DEADLINE`에서 읽는다 |
| Map | `infra/public_read_budget.py`의 계산 → `statement_timeout_ms(deadline)`·`apply_statement_budget(session, deadline, lock_timeout_ms=None)` | 마감을 `session.info`에 싣는 방식(ADR-112 `transaction_limits`와 섞지 않으려는 결정)은 유지하고 `deadline=`으로 넘긴다 |
| Geo·PinVi·Concierge | 공개 503에 `code`·`Retry-After`가 필요할 때 `web.problems` | 앱 고유 봉투(geo VWorld 형식, PinVi `build_error`)는 `ProblemException.code`·`retry_after`만 읽어 옮긴다 |

검증: 앱 시험에서 503 본문의 `code`·`Retry-After`, stream 도중 예외가 503으로 바뀌지 않음, 마감 없는 문맥에서 문장 상한을 걸지 않음을 확인한다.
