# advisory lock·나가는 호출 입장 제한·프로세스 감시 승격(2026-12-17)

공용화 브리프 B8(advisory lock / CLI mutex), B4의 나가는 호출 몫(Concierge Gemini 제한기), Concierge
추가 후보(`process_guard.py`)의 Python 몫이다. 이 PR은 소비자 저장소를 바꾸지 않는다.

## 무엇을 합쳤나

| 앱 | 원천 | common |
|---|---|---|
| Map | `infra/advisory_lock.py`(`advisory_lock_key`·`advisory_lock`·`try_advisory_lock`·`connection_advisory_lock`·`discard_connection`·`discard_connection_on_failure`·`acquire/release_session_advisory_lock`), `cli/mutex.py`(키 규약) | `pg_advisory` — 문자열 키 값이 같다(BLAKE2b 8바이트). `connection_advisory_lock(conn, key)` = `advisory_lock(conn, key, commit_after_acquire=True)` |
| Geo | `infra/concurrency.py`(`AdvisoryLockKey`·`cross_process_lock`) | `namespaced_lock_key(ns, resource)` — 정수 값이 같다(ns<<32 \| CRC32), `exclusive(engine, key)` → `LockBusy` |
| Concierge | `core/database.py` bootstrap `pg_advisory_xact_lock` | `xact_advisory_lock(conn, key)` |
| Concierge | `etl/gemini_rate_limiter.py` | `outbound_rate.PgRateLimiter` + `rate_state_ddl` |
| Concierge | `backend/ktc/process_guard.py` | `process_guard`(같은 인자·종료 코드·회수 순서) |

옮기지 않은 것(앱 고유):
- Map `infra/lock_wait.py` — `lock_timeout`을 무장하고 만료를 표시하는 Map 적재 경로 전용 절차.
- Concierge `dagster/runtime.py`의 `claim`(`FOR UPDATE SKIP LOCKED`)·lease — `CrawlRun` 상태 기계(재시도·세대·
  취소 요청)와 한 몸이라 일반화하면 조건 목록만 남는다. 앱에 둔다. PinVi `m05_operation_lease`도 같다.

## 원식 대비 바뀐 점

- Map `connection_advisory_lock`의 폐기 규칙(획득·본문 실패·취소 → 해제 시도 없이 연결 폐기, 해제 실패 →
  폐기 후 올림)을 모든 session lock(`advisory_lock`·`try_advisory_lock`)에 적용했다. Map의 옛
  `advisory_lock`·`try_advisory_lock`은 본문 실패 때 unlock 예외가 본문 예외를 가릴 수 있었다.
  `AsyncSession`은 `AsyncSession(bind=AsyncConnection)`만 받는다(engine에 묶인 session은 `TypeError`) — commit이
  연결을 pool로 돌려보내 lock이 새는 길을 막는다. `commit_after_acquire`는 `AsyncConnection` 전용이고, 본문이
  열어 둔 transaction은 해제 전에 되감는다(Map 원식).
- `exclusive`는 AUTOCOMMIT 전용 연결로 lock만 쥔다(Geo 원식과 같음). 기다리는 잠금 중 취소되면 연결을 버린다.
- 입장 제한: `max_wait_seconds` 안에 자리가 없으면 `RateBusy`, 대기 반복 상한을 다 쓰면 원식처럼
  `RateExhausted`. 시각을 DB(`clock_timestamp()`)에서 읽어 프로세스 사이 시계 차이가 분 창·하루 경계 판정에
  들어가지 않는다(원식은 프로세스 시계 — 자정 전후로 RPD가 흔들릴 수 있었다).
- 감시자: 제어 FD를 `select.select` 대신 `poll`로 본다(FD 1024 이상에서 원식은 즉시 종료). `setsid()`로
  group을 떠난 자손은 회수되지 않는다(원식과 같은 한계).

## 앱별 이관

| 앱 | 할 일 | 주의 |
|---|---|---|
| Map | `infra/advisory_lock.py`를 common 재수출로 줄인다: `connection_advisory_lock` → `advisory_lock(..., commit_after_acquire=True)`, `discard_connection`·`discard_connection_on_failure`·`acquire/release_session_advisory_lock`은 같은 이름. `client/__init__.py`와 `test_provider_run_lock_single_connection.py`의 monkeypatch 대상 경로를 바꾼다. `cli/mutex.py`의 키 함수는 `mutex_key("import", provider, dataset)` 등으로 | 키 값이 같아 배포 중 옛·새 프로세스가 섞여도 서로를 막는다. engine에 묶인 일반 session(`dedup_review`·`feature_update_runner`)은 `AsyncSession(bind=conn)`으로 바꾸거나 `conn`을 직접 넘긴다(그대로 넘기면 `TypeError`) |
| Geo | `AdvisoryLockNamespace`(IntEnum)는 앱에 두고 `namespaced_lock_key(ns, resource)`와 `exclusive(engine, key, label=...)`로. `LockBusy`를 앱의 `ConcurrentExecutionError`(E0409)로 바꿔 올린다 | 정수 키 값이 같다 |
| Concierge | bootstrap은 `xact_advisory_lock(conn, DATABASE_BOOTSTRAP_ADVISORY_LOCK_ID)`. 제한기는 alembic에서 `rate_state_ddl("llm_rate_state")`를 실행하고 `gemini_rate_state`의 행을 옮긴다 — `id` 1→`key='gemini'`, 2→`'openai'`, 3→`'anthropic'`(`llm_client._SEARCH_PROVIDERS`), 열은 `minute_window_start`→`minute_start`, `day_date`→`day`(나머지 같은 이름). 세 행이 같은 Gemini 한도를 쓰므로 `PgRateLimiter(session_factory, table="llm_rate_state", limits=RateLimits(rpm, tpm, rpd, day_tz=ZoneInfo("America/Los_Angeles")))` 하나로 키만 바꿔 부른다. `GeminiQuotaExceeded`/`GeminiQuotaBusy`는 `RateExhausted`/`RateBusy`를 감싸 유지한다(`batch_poi_service`는 Exceeded만 잡는다 — 반복 상한 소진도 Exhausted라 그대로 동작). `estimate_tokens`는 앱에 남긴다. 감시자는 `python -m kortravelcommon.process_guard --env KTC_PROVIDER_GUARD_PID <read_fd> <slots> <mem> <timeout> <cmd...>`로 띄우거나, `--env` 없이 띄우고 자식 `protect_child()`(기본 `KT_PROCESS_GUARD_PID`)로 함께 바꾼다 | LLM 게이트웨이 밖 `acquire` 금지 시험(`test_llm_gateway_guard.py`)의 대상 이름을 새 모듈로 바꾼다 |
| PinVi·Transport·Weather | 같은 helper가 필요한 곳(배포 mutex, 외부 API 공유 키)에 새로 쓴다 | — |

## 검증

- `uv run pytest -q tests/test_pg_advisory.py tests/test_outbound_rate.py tests/test_process_guard.py`
  (process_guard 실행 시험은 Linux에서만 돈다)
- PostgreSQL 18: `KT_OPS_PG_DSN=... uv run pytest -q -m pg tests/ops/test_pg_advisory_pg.py` — 로컬 WSL Docker
  `python:3.13` + `postgres:18`에서 process_guard·advisory·제한기 시험 통과(본문 실패·대기 취소 시 연결 폐기와
  서버 lock 해제, 연결 고정 session, `commit_after_acquire` 포함)
- 소비자 실측: NOT_RUN(이관 PR에서)
