# advisory lock·나가는 호출 입장 제한·프로세스 감시 승격(2026-12-17)

공용화 브리프 B8(advisory lock / CLI mutex), B4의 나가는 호출 몫(Concierge Gemini 제한기), Concierge
추가 후보(`process_guard.py`)의 Python 몫이다. 이 PR은 소비자 저장소를 바꾸지 않는다.

## 무엇을 합쳤나

| 앱 | 원천 | common |
|---|---|---|
| Map | `infra/advisory_lock.py`(`advisory_lock_key`·`advisory_lock`·`try_advisory_lock`), `cli/mutex.py`(키 규약) | `pg_advisory` — 문자열 키 값이 같다(BLAKE2b 8바이트) |
| Geo | `infra/concurrency.py`(`AdvisoryLockKey`·`cross_process_lock`) | `namespaced_lock_key(ns, resource)` — 정수 값이 같다(ns<<32 \| CRC32), `exclusive(engine, key)` → `LockBusy` |
| Concierge | `core/database.py` bootstrap `pg_advisory_xact_lock` | `xact_advisory_lock(conn, key)` |
| Concierge | `etl/gemini_rate_limiter.py` | `outbound_rate.PgRateLimiter` + `rate_state_ddl` |
| Concierge | `backend/ktc/process_guard.py` | `process_guard`(같은 인자·종료 코드·회수 순서) |

옮기지 않은 것(앱 고유):
- Map `infra/lock_wait.py` — `lock_timeout`을 무장하고 만료를 표시하는 Map 적재 경로 전용 절차.
- Concierge `dagster/runtime.py`의 `claim`(`FOR UPDATE SKIP LOCKED`)·lease — `CrawlRun` 상태 기계(재시도·세대·
  취소 요청)와 한 몸이라 일반화하면 조건 목록만 남는다. 앱에 둔다. PinVi `m05_operation_lease`도 같다.

## 원식 대비 개선

- session lock 해제가 실패하면(본문 DB 오류로 transaction 중단 → `pg_advisory_unlock`도 거부) rollback 뒤 한 번
  더 풀고, 그래도 실패하거나 해제 중 취소되면 연결을 폐기한다. Map 원식은 unlock 예외가 본문 예외를 가리고,
  lock을 쥔 연결이 pool로 돌아갈 수 있었다.
- `exclusive`는 AUTOCOMMIT 전용 연결로 lock만 쥔다(Geo 원식과 같음). 기다리는 잠금 중 취소되면 연결을 버린다.
- 입장 제한: 대기 한도를 넘으면 `RateBusy`(원식은 `GeminiQuotaExceeded`로 섞였다), 시계가 거꾸로 가도
  분 창을 새로 연다.

## 앱별 이관

| 앱 | 할 일 | 주의 |
|---|---|---|
| Map | `infra/advisory_lock.py`를 지우고 `from kortravelcommon.pg_advisory import advisory_lock, try_advisory_lock, advisory_lock_key`. `cli/mutex.py`의 키 함수는 `mutex_key("import", provider, dataset)` 등으로 | 키 값이 같아 배포 중 옛·새 프로세스가 섞여도 서로를 막는다 |
| Geo | `AdvisoryLockNamespace` enum은 앱에 두고 `namespaced_lock_key(ns, resource)`와 `exclusive(engine, key, label=...)`로. `LockBusy`를 앱의 `ConcurrentExecutionError`(E0409)로 바꿔 올린다 | 정수 키 값이 같다 |
| Concierge | bootstrap은 `xact_advisory_lock(conn, DATABASE_BOOTSTRAP_ADVISORY_LOCK_ID)`. Gemini 제한기는 alembic에서 `rate_state_ddl("llm_rate_state")`를 실행하고, 기존 `gemini_rate_state` 행을 키 `gemini`·`gemini-search` 등으로 옮긴 뒤 `PgRateLimiter(session_factory, table=..., limits=RateLimits(rpm, tpm, rpd, day_tz=ZoneInfo("America/Los_Angeles")))`. `GeminiQuotaExceeded`/`Busy`는 `RateExhausted`/`RateBusy`를 감싸 유지한다. `process_guard`는 `python -m kortravelcommon.process_guard`로 띄우고 자식 bootstrap은 `protect_child(env="KTC_PROVIDER_GUARD_PID")` 또는 새 이름 `KT_PROCESS_GUARD_PID`(양쪽을 한 PR에서 같이 바꾼다) | LLM 게이트웨이 밖 `acquire` 금지 시험(`test_llm_gateway_guard.py`)의 대상 이름을 새 모듈로 바꾼다 |
| PinVi·Transport·Weather | 같은 helper가 필요한 곳(배포 mutex, 외부 API 공유 키)에 새로 쓴다 | — |

## 검증

- `uv run pytest -q tests/test_pg_advisory.py tests/test_outbound_rate.py tests/test_process_guard.py`
  (process_guard 실행 시험은 Linux에서만 돈다)
- PostgreSQL 18: `KT_OPS_PG_DSN=... uv run pytest -q -m pg tests/ops/test_pg_advisory_pg.py` — 로컬 WSL Docker
  `python:3.13` + `postgres:18`에서 process_guard·advisory·제한기 12건 통과
- 소비자 실측: NOT_RUN(이관 PR에서)
