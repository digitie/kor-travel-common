# 실행 복구 프리미티브

`kor-travel-common`의 최소 Python 개발 후보다. 공개 import는 `kortravelcommon`이며
Dagster가 필요할 때만 `[dagster]` extra를 설치한다. 인증·DB·provider client를 소유하지 않는다.
이번 후보는 [T-319](../../../docs/tasks/T-319-dagster-recovery.md) 범위이며 다른 Python task의
구현·릴리스 완료를 뜻하지 않는다.
소비자 적용 순서는 [Dagster 적용 가이드](../../../docs/runbooks/dagster-adoption.md)를 따른다.

```python
from kortravelcommon.dagster import RecoveryPolicy, coalescing_schedule

tags = RecoveryPolicy(7200, idempotent=True, infrastructure_retries=1).tags(
    project="weather", job_name="collect"
)
# job(tags=tags) 또는 define_asset_job(..., tags=tags)
# coalescing_schedule(project="weather", location_name="앱의 실제 location", job=job, ...)
```

`coalescing_schedule`은 동일 location/job에 QUEUED·STARTING·STARTED·CANCELING 실행이 남아
있으면 새 tick을 합친다. 이전 배포의 무태그 run도 origin으로 판정한다. 다른 location의 동명
job은 영향을 받지 않는다. metadata 조회 실패는 tick 실패로 전달한다.

멱등성 기본값은 false, 재시도 기본값은 0이다. Pinvi email/Telegram 전송·geo restore처럼
전체 재실행이 안전하지 않은 작업에 자동 재시도를 켜지 않는다. op/provider 오류는 provider
자체 재시도와 다음 schedule이 처리하며, worker/launcher 장애만 Dagster native run retry에
맡긴다. 수동 취소는 자동 재시도하지 않는다.

`reconciliation_sensor`에는 앱의 CAS/lease 회수 함수를 주입한다. 원천 소유권·orchestrator
run ID·회수 SQL·부분 게시된 데이터의 멱등성은 앱이 유지한다. 오래된 heartbeat만으로 생존이
확인된 worker를 죽이지 않는다. 조회 장애와 없는 run ID를 terminal로 간주하지 않는다.
선택 `budget_seconds`·`on_stall`과 core-only `stall`·`pg_errors`는
[가이드 §19](../../../docs/runbooks/dagster-adoption.md#19-회수-sensor의-tick-예산과-정체-경보)를 따른다.

`call_with_deadline`은 동기 호출의 **대기만** 제한한다. `DeadlineExceeded` 후 같은 client를
재사용하거나 close하지 않고 해당 step을 끝낸다. daemon thread를 강제 종료하거나
transaction을 취소하는 기능은 없다. OS process 회수는 launcher·run monitoring의 책임이다.

## instance 설정

태그만으로 native run monitoring/retry가 켜지지 않는다. 실제 daemon의 `dagster.yaml`에
다음 설정을 병합하고 재시작한다. `run_coordinator`와 `concurrency.runs`를 동시에 선언하지
않으며, 이미 pools를 쓰는 instance는 `concurrency.runs`에 limits를 넣는다.

```yaml
run_monitoring:
  enabled: true
  start_timeout_seconds: 300
  cancel_timeout_seconds: 300
  max_resume_run_attempts: 0
  poll_interval_seconds: 60
run_retries:
  enabled: true
  max_retries: 0
  retry_on_asset_or_op_failure: false
# 기존 queued coordinator의 config.tag_concurrency_limits에 병합:
# - key: kortravelcommon/job
#   value: {applyLimitPerUniqueValue: true}
#   limit: 1
# - key: kortravelcommon/project
#   value: weather
#   limit: 6
```

프로젝트별 상한은 호스트 메모리 실측으로 정한다. weather의 6은 동시 실행 기본 10개 중
다른 앱에 슬롯을 남기는 상한이며, external provider 그룹은 기존 3개 상한을 함께 유지한다.
다른 앱에 6을 일괄 복사하지 않는다. 장애를 반복하는 실행은 재시도 상한에서 멈추고 이후
정상 tick이 새 실행을 만든다. code server/daemon 자체가 내려간 상태는 서비스 관리자가
복구해야 한다. shared plane에 설정을 반영하지 않은 상태는 운영 검증 완료가 아니다.

## 검증

```bash
uv sync --extra dev --extra dagster
uv run pytest -q
uv run ruff check .
uv build
```


## HTTP 응답 제한

선택 extra `http`는 HTTPX 0.x를 설치하고 `kortravelcommon.http.bounded_request`를 제공한다.
사용법·인증/정리/transport 제한은 [Dagster 적용 가이드](../../../docs/runbooks/dagster-adoption.md#9-graphql상태-조회의-응답과-대기-상한)에 있다.
core-only·Dagster-only 설치는 HTTP 모듈을 import하지 않는다. 테스트용 `dev`에는 httpx를
직접 선언하여 깨끗한 `dev+dagster` CI에서도 HTTP 회귀를 실행한다.

## 고정 phase 예약 분산

`kortravelcommon.scheduling.staggered_cron(interval_minutes=180, phase_minutes=27)`은
명시적인 phase로 5필드 cron을 만든다. Dagster를 import하지 않는 core-only 함수다.
지원 주기·시간대·기존 coalescing과의 관계는
[적용 가이드 §13](../../../docs/runbooks/dagster-adoption.md#13-명시적인-고정-phase로-예약-시작-분산)을 따른다.

## 경량 code-server health

`python -I -m kortravelcommon.dagster_health 12703`은 loopback proxy health와 유효한 자식
저장소 protobuf/JSON을 확인한다(각 RPC 4초·수신 4MiB). 빈/손상/오류 응답은 exit1이다.
Dagster 전체 import와 프로세스 재시작은 하지 않는다. [가이드 §10](../../../docs/runbooks/dagster-adoption.md#10-code-server-자식-로딩을-확인하는-경량-건강-점검)을 따른다.

## 경량 HTTP 생존 점검

`python -m kortravelcommon.http_health --port 8000 --path /health`는 core-only로
loopback GET의2xx 헤더를 확인한다. 전체4초·헤더16KiB 상한이며 redirect·재시도·본문 완료 대기는 없다.
경로·Docker timeout·소비자 실제 검증은 [전용 가이드](../../../docs/runbooks/http-health-probe.md)를 따른다.

## heartbeat 파일 healthcheck

`kortravelcommon.heartbeat`(core, 표준 라이브러리만)는 긴 수명 프로세스 **안에서** 자기 serving 경로(loopback
gRPC `Check`·HTTP GET)를 주기적으로 점검하고 성공할 때만 heartbeat 파일을 원자적으로 갱신한다. Docker
healthcheck은 인터프리터 없이 파일 신선도만 본다:
`["CMD", "find", "/tmp/kt-heartbeat", "-mmin", "+2", "-exec", "false", "{}", "+"]`(신선 0, 낡음·없음 1).
래퍼 `python -m kortravelcommon.heartbeat run --file F (--grpc-port P | --http-port P | --probe mod:factory) -- <명령>`은
대상 명령(console script 또는 `-m module`)을 같은 프로세스에서 실행한다. serving 경로가 멈추거나(probe 실패)
프로세스가 죽으면 파일이 낡는다. 시작할 때 옛 파일을 지운다.
Dagster code server는 `--probe kortravelcommon.dagster_heartbeat:code_server_probe`(옛 inline probe의 자식 판정·PID 1
종료·고아 run 정리를 프로세스 안에서).
정지한 프로세스는 healthcheck이 파일이 낡았을 때만 띄우는 `heartbeat check --escalate-*`(별도 프로세스)가 writer를 SIGKILL한다. 앞 컨테이너 실행이 남긴 파일(BOOTTIME이 PID 1 시작보다 앞섬)로는 죽이지 않는다(0.1.0.dev7).

## 조회 전용 gRPC health

새 kortravelcommon.grpc_health는 liveness와 기대 repository의 readiness를 분리한다.
두 RPC는 기본4초 이하의 한 논리 예산을 공유하며 기존 dagster_health API/CLI는 유지한다.
grpc-health extra만으로 liveness를 쓸 수 있고 readiness에는 지원 Dagster distribution의
생성 protobuf 파일이 추가로 필요하다. Dagster 본체·DB·복구 동작은 import/실행하지 않는다.
[적용 가이드 §14](../../../docs/runbooks/dagster-adoption.md#14-생존정의-준비-조회와-복구-동작-분리)를 따른다.

## Dagster 실행 제어

`kortravelcommon.dagster_ops`는 공용 인스턴스의 데몬 상태 조회와 실행 제어에 사용할 계약을 제공한다.
호출하는 앱이 관리자 권한과 GraphQL 연결을 관리하며, 변경 직전에 저장소와 위치가 일치하는지
검증한다. 즉시 취소는 Dagster 상태의 즉시 전환을 요청하며 작업 프로세스 종료를 증명하지 않는다. 실패한 전체 실행은 원본 설정으로 처음부터 다시 시작할 수 있다.
원본 실행에 고정한 요청 ID로 `launchIdempotentRun`을 호출해 중복 실행을 막는다.
Dagster 네이티브 재실행의 부모·자식 연결 대신 원본 실행 태그를 남긴다. 앱이 별도 상태를 소유한 실행의 재시도는 앱에서 처리한다.
앱 상태를 식별하는 태그는 Dagster GraphQL에서 보이는 태그여야 한다.

## run 하나 = 프로세스 하나(executor·op 안 재시도)

`kortravelcommon.dagster_runtime`(`[dagster]`)은 Weather·Transport가 따로 두던 executor 도구를
합친 것이다. `SINGLE_PROCESS_EXECUTOR`(in-process, run 하나 = 프로세스 하나)와 재시도 대기가 있는
job용 `RETRY_WAIT_EXECUTOR`(multiprocess, `max_concurrent=1`)를 `executor_for(*ops,
op_retry_policy=None)`가 고른다. in-process executor의 재시도 대기(`RetryPolicy.delay`·
`RetryRequested(seconds_to_wait>0)`)는 op 밖 `time.sleep`이라 그동안 종료 요청을 보지 않기
때문이다. `single_process_job`은 executor를 고정하고 대기가 있는 job 수준 `op_retry_policy`를
거절한다. `consolidated_job`은 같은 주기의 독립 사슬을 run 하나에 담고(사슬별 실패 격리·선언 순서·
별칭 충돌 회피), `escalate_run_tag`는 run 요약 태그를 더 나쁜 값으로만 올린다.

in-process를 유지하면서 재시도 대기가 필요하면 `kortravelcommon.dagster_retry.retry_in_op`으로
대기를 op 안에서 끝내고 `seconds_to_wait=0`으로 재시도를 요청한다. 재시도 대상 분류와 간격
(`kortravelcommon.backoff.backoff_seconds`)은 앱이 정한다.

`kortravelcommon.process_role.is_code_server_process()`(core)는 `dagster api grpc` 진입점인지
`sys.orig_argv`로 판정한다(run worker·multiprocess forkserver 자식은 아니다). code server에서만
켜야 하는 부작용(metrics listener 등)을 고를 때 쓴다.

`kortravelcommon.prometheus_multiprocess`(`[prometheus]`)는 `PROMETHEUS_MULTIPROC_DIR`의 죽은
worker 파일을 archive 하나로 접고(`compact_dead_multiprocess_files`, float 합의 단조성 여유 포함),
읽는 쪽은 `multiprocess_read_lock` 안에서 병합하며, 겹친 scrape는 `SingleFlightRegistry`가
수집 한 번을 나눠 쓴다.

이미지 빌드에서 `python -I -m kortravelcommon.build_bytecode --stdlib --source /app/src ...`는
stdlib와 명시한 앱 소스 디렉터리를 checked-hash로 미리 컴파일한다(editable 설치 소스는 pip/uv가
컴파일하지 않는다).

## Dagster 운영 패턴

놓친 정규 tick 보충(`dagster_catch_up`, `[dagster]`), 겹친 수집 run의 기록된 skip(`dagster_overlap`, core),
짧은 job 몫의 예약 슬롯 tag(`dagster_capacity`, core), 프로세스 간 provider 슬롯·메모리 예약
(`process_slots`, core·POSIX), code location·소유 tag로 좁힌 run 조회(`dagster_run_scope`)는
[적용 가이드 §21](../../../docs/runbooks/dagster-adoption.md#21-놓친-tick-보충겹침-skip예약-슬롯프로세스-슬롯run-조회-범위)을 따른다.
## 수집 주기·부하·설명

수집 설명과 CI 검사(`collection_spec`, core), 바꾼 주기의 저장(`schedule_settings`, SQLAlchemy)과 싣기(`dagster_schedule_settings`, core),
반영과 대조(`schedule_apply`), 겹침 계산(`schedule_overlap`, core), 겹치는 빈도(`overlap_forecast`, core), 실행별 부하(`collection_load`·`collection_sampler`),
관리 화면의 조회와 저장(`ops.collection_console`)은 [적용 가이드 §23](../../../docs/runbooks/dagster-adoption.md#23-수집-화면-채택)을 따른다.

## Dagster 진단

compute log 보존 sweep(`dagster_compute_log_retention`, `[dagster]`), asyncio 정체 진단(`stall_watchdog`, core),
run 완주 게이트와 탐침 job(`dagster_run_completion`, `[dagster]`), tick 정지 판정(`dagster_tick_watch`, core)은
[적용 가이드 §22](../../../docs/runbooks/dagster-adoption.md#22-compute-log-보존asyncio-정체-진단run-완주-게이트tick-정지-판정)를 따른다.
## 수집 품질 게이트

세 모듈 모두 core(표준 라이브러리만)이고 Dagster·DB를 import하지 않는다. 측정·저장·차단·경보는 앱이 정한다.

- `field_completeness`: 배치 필드 채움률을 직전 성공 실행의 기준선과 비교한다(`all_null`·`collapsed`·`dropped`,
  연속 N회 재기준선, 운영자 확인). `evaluate(counts, previous_baseline, max_drop=, previous_streaks=)`의 결과를
  `CompletenessReport(...).as_json(checked_at=)`로 실행 기록에 남기고, 다음 실행은 그 `baseline`·`streaks`를 넘긴다.
  저장된 이전 상태의 형식이 어긋나면(문자열·범위 밖 값) `ValueError`다 — 조용히 이력 없음으로 보지 않는다.
- `schema_drift`: `check_schema_drift(source, endpoint, rows, {필드: (alias, ...)})`는 모든 행에서 키가 사라진
  필드만 형식 변경으로 본다(빈 값·희소 키는 정상). `run_error_message(exc, secrets=, own_message_errors=)`는
  형식 변경·앱 자체 예외만 문장을 남기고 나머지는 예외 이름만 남긴다(기본 가림 `ops.redaction.redact_text` +
  비밀값의 모든 URL 인코딩 형태).
- `region_gate`: `region_conflict(hint, *addresses)`는 힌트와 확정 주소의 시도가 모두 있고 다를 때만 True다.
  공백을 지운 뒤 가장 긴 별칭을 찾으므로 조사가 붙은 힌트도 잡는다. 시도 접두 없는 "세종대로"는 세종으로 읽는다(알려진 한계).

## 웹 계층 프리미티브(extra `web`)

`pip install "kor-travel-common[web]"`(FastAPI·pydantic·SQLAlchemy asyncio). 하위 모듈은 서로 독립이며
`kortravelcommon.web` 자체는 아무것도 import하지 않는다. `web.db_errors`·`web.read_budget`은 앱 core(infra)에서도 쓰도록
FastAPI를 import하지 않는다. 채택 절차와 앱별 이관 메모는
[웹 계층 채택 가이드](../../../docs/runbooks/web-layer-adoption.md)가 정본이다.

| 모듈 | 내용 |
|---|---|
| `web.problems` | RFC 7807 본문, 가산 `code`, `Retry-After`, `ProblemException`·`problem_exception_handler` |
| `web.db_errors` | 일시 DB 불가·읽기 경합 분류(`is_transient_db_error`) |
| `web.transient_db` | 응답 시작 전 일시 DB 오류 → 503 problem 미들웨어 |
| `web.deadline` | handler 전체 상한 route(`deadline_route`, 선택 handler 범위 읽기 마감) |
| `web.read_budget` | 요청 읽기 마감·문장 상한(동기·비동기)·마감 연동 pool. FastAPI 없이 import(SQLAlchemy만) |
| `web.admission` | scope별 동시성 입장 제한(`AdmissionController`·`AdmissionMiddleware`) |
| `web.rate_limit` | 고정 창 요청 수 제한(HMAC bucket, 메모리·PostgreSQL 저장소, `RateLimitMiddleware`) |
| `web.security_headers` | API 기본 보안 헤더(CSP·HSTS 조건부) |
| `web.client_ip` · `web.geoip` | 신뢰 proxy 뒤 client IP, 대한민국 IP 게이트(HTTP·WebSocket, extra `geoip`의 maxminddb) |
| `web.conditional` · `web.offload` | 내용 기반 약한 ETag·본문 읽기 전 304, worker thread 직렬화·gzip |
| `web.timing` | `Server-Timing`·느린 요청 로그·SQL/pool 계수(`observe_engine`) |
| `web.timing_context` | Starlette 없는 요청 계수 문맥과 분리 적재 비용 귀속(`detached_context`·`credit_load`·`record_load_wait`) |
| `web.result_cache` | release 포함 키의 바이트 예산 LRU·동시 적재 합치기(적재 SQL은 적재를 맡은 요청에, 합쳐진 요청엔 대기 표시) |
| `web.warmup` | 기동 warmup 단계 실행기·`/ready` 상태·pool 미리 채우기 |

## 운영 콘솔 프리미티브(extra `ops`)

[공용 운영 콘솔 설계](../../../docs/architecture/ops-console.md)·ADR-022·ADR-023의 P0 몫이다(T-320). `pip install "kor-travel-common[ops]"`(FastAPI·pydantic·httpx·SQLAlchemy asyncio).

| 모듈 | 내용 |
|---|---|
| `ops.events` | 원장 DDL(`ledger_upgrade_sql(LedgerConfig(...))` — alembic `op.execute`로 실행), `emit_event`·`emit_events`(도메인 변경과 같은 transaction), `read_live_cursor`, `purge_ledger`(seq 기준) |
| `ops.tailer` · `ops.live` | 프로세스별 tailer, `LiveHub` + `build_live_router(hub, authenticate=...)` → `WS /live`·`POST /live/ticket`·`GET /live/events` |
| `ops.ticket` | `kt1.` 1회용 ticket 발급·검증(TS 발급기 `@kor-travel/ui/ops-ticket`와 같은 바이트) |
| `ops.dagster_bridge` | leader(advisory lock + epoch fencing) 브리지, 명명 operation(`KtOps*`) 클라이언트 |
| `ops.models` | 운영 계약 Pydantic 모델(정본). UI 스냅샷 갱신: `python -m kortravelcommon.ops.models > packages/ui/src/ops-contract.schema.json` |
| `ops.request_id` · `ops.store` · `ops.action_store` · `ops.log_handler` · `ops.request_log` | `RequestIdMiddleware`(M4.1), 저장 레코드 DDL, 동작 멱등 저장소(`ActionStore`), `OpsLogHandler`, 요청 로그 미들웨어(T-322) |
| `ops.redaction` · `ops.signature` · `ops.cursor` · `ops.actions` · `ops.calllog` · `ops.purge` | 가림(`redaction.json` 정본), 실패 서명, S3 cursor, 동작 계약, 호출 로그 훅·싱크, 보존 삭제 — 표준 라이브러리만(`calllog`은 httpx) |

앱 규칙: `SET CONSTRAINTS ALL IMMEDIATE` 금지(원장 trigger 이름도 넣지 않는다), 원장을 쓰는 transaction의 2PC 금지, 다른 deferred trigger는 깊이 1까지, runtime 역할에는 `ledger_upgrade_sql`이 주는 권한만. 통합 시험(PostgreSQL 18만 지원)은 `KT_OPS_PG_DSN=postgresql+asyncpg://… uv run pytest -m pg tests/ops`.

## provider 실패 판정·재시도·회로

| 모듈 | extra | 내용 |
|---|---|---|
| `provider_errors` | core(httpx 선택) | `ProviderErrorPolicy.classify(exc)` → `TRANSIENT`·`QUOTA`·`SCHEMA_DRIFT`·`DETERMINISTIC`, `retry_after(exc)`, DB용 `pg_verdict(exc)` |
| `failure_cause` | core(httpx 선택) | `CauseLabeler.label(exc)` → 닫힌 어휘 원인 라벨(`timeout`·`http_5xx`·`schema_drift`…, Prometheus label용), 저장 태그 `with_prefix`·`prefix_of`·`failing_cause`, 앱 확장(`extend`) — [설계](../../../docs/architecture/failure-cause-labels.md) |
| `sync_freshness` | core | 수집 정지 임계(`StallPolicy`·`ScheduledDataset`·`validate_stall_window`)·`stalled_since`·`skipping_reason`, 운영 콘솔 상태 `freshness_state` |
| `retrying` | core | `call_with_retries`·`acall_with_retries` — 예외·결과 재시도, `Retry-After` 상한, 취소 |
| `circuit` | core | `TransportCircuit` — 연속 실패로 열림, half-open 시험 하나, 세대가 다른 늦은 결과 무시 |
| `dagster_retry.fail_fast_on_terminal` | `dagster` | 한도 소진·형식 변경을 재시도 없는 `Failure`로 |

provider 목록(모듈·클래스·결과 코드)은 앱이 `DEFAULT_POLICY.extend(...)`로 주입한다.
[이관 기준](../../../docs/evidence/ops-followup/provider-errors.md)을 따른다.
## advisory lock·입장 제한·프로세스 감시

| 모듈 | extra | 내용 |
|---|---|---|
| `pg_advisory` | `ops`(SQLAlchemy asyncio) | `advisory_lock`·`try_advisory_lock`(session), `xact_advisory_lock`, `exclusive(engine, key)` → `LockBusy`, 키 `advisory_lock_key`·`namespaced_lock_key`·`mutex_key` |
| `outbound_rate` | core(`PgRateLimiter`는 SQLAlchemy asyncio) | 키별 RPM·TPM·RPD 입장 허가 — `rate_state_ddl(table)`, `PgRateLimiter.acquire(key, tokens=...)` |
| `process_guard` | core(Linux) | `python -m kortravelcommon.process_guard <read_fd> <slot_fds> <memory_mb> <timeout> -- <cmd>` |

[이관 기준](../../../docs/evidence/ops-followup/lock-rate-guard.md)을 따른다.

## 작은 프리미티브

| 모듈 | extra | 내용 |
|---|---|---|
| `yaml_strict` | `yaml` | 중복 매핑 키를 거부하는 `load_strict` |
| `secure_state_file` | core | 임시 파일 → fsync → `os.replace` → 디렉터리 fsync(`atomic_write_bytes`·`atomic_write_json`) |
| `cron_period` | core | cron 식의 최소·최대 실행 간격(`cron_period`) — 정체 감시용 |
| `dagster_cron` | core(`dagster`나 extra `cron`) | cron을 Dagster의 해석기로 다시 읽어 우리 계산과 같은지 확인(`reads_like_dagster`) |
| `pg_partitions` · `pg_guc` | `pg` | 일별 range 파티션 생성·보존·DEFAULT 하한, 시간 GUC 읽기와 `SET LOCAL` 상한 |
| `hash_chain` | core | 감사 원장 content hash 사슬 계산·전체/구간 검증 |
| `pii_masking` | core | 이메일·IP 가림, 접근 로그 IP 가림 필터 |
| `secrets` | `secrets`(cryptography) | 관리 화면에서 쓴 provider 비밀값의 저장 시 암호화 — `SecretCipher.from_env(prefix, required=…)`·`from_value(value, required=…)`(`<접두>CREDENTIAL_ENCRYPTION_KEY`, 쉼표 구분 Fernet key, 첫 key 암호화·전부 복호화), `encrypt`·`decrypt`·`rotate`, key 없음 503 `SECRET_KEY_MISSING`. 표준 라이브러리 `secrets`(난수)와 다른 모듈이다([AC-16](../../../docs/standards/admin-console.md#3-provider-비밀값-저장)) |
| `provider_keys` | `secrets` + SQLAlchemy(`pg`·`ops`), 관리 API 오류 변환은 `web` | 관리 화면에서 바꾸는 외부 API 키의 표 선언, 동기·비동기 저장소(`ProviderKeys`·`AsyncProviderKeys`), 30초 갱신, 관리 API 모델, 교체 명령, 지표. 앱용 계약 시험은 `testing.provider_keys`([채택 안내](../../../docs/runbooks/provider-keys-adoption.md)) |
| `callers` | core | 우리 API를 부른 쪽(`Caller`): 종류, 이름, 권한, 기록에 남길 이름 |
| `service_tokens` | core, FastAPI 의존성은 `web` | 서버끼리의 키 확인. 지금 키와 다음 키를 함께 받고 용도별 권한을 나눈다. 배포 전 점검은 `python -m kortravelcommon.service_tokens` |
| `external_keys` | `pg` 또는 `ops`, FastAPI 의존성은 `web` | 외부에 발급하는 키의 표, 발급·바꾸기·폐기, 만료, 한도, 사용량. [채택 안내](../../../docs/runbooks/api-callers.md) |

원천과 앱별 이관은 [이관 기준](../../../docs/evidence/ops-followup/py-primitives.md)을 따른다.

## 공간 파일 이관

이 변경을 포함한 wheel에서 GPX·SHP가 필요하면 `kor-travel-common[geo]`를 설치한다. GeoJSON만 쓸 때는 기본 설치로 충분하다. [ADR-025](../../../docs/adr/025-geo-file-io.md)에 설계 근거가 있다.

```python
from kortravelcommon.geoio import read_gpx, write_geojson, read_shp

def export_track(gpx_bytes: bytes) -> bytes:
    return write_geojson(read_gpx(gpx_bytes))

def shelter_points(zip_bytes: bytes) -> list[dict]:
    return read_shp(zip_bytes)["features"]
```

- `read_geojson`, `read_gpx`, `read_shp`는 bytes를 받아 WGS84 FeatureCollection dict를 반환한다. `write_geojson`, `write_gpx`, `write_shp`는 Feature 또는 FeatureCollection을 bytes로 내보낸다. 파일당 16 MiB 이내로 입력을 제한한다. 데이터 오류는 `GeoIOError`로 처리하고 원본을 격리한다. 누락된 의존성은 `ImportError`로 구분한다.
- GeoJSON은 UTF-8, properties 객체와 Point·LineString·Polygon 및 각 Multi 형식을 지원한다. 좌표는 유한한 [경도, 위도, 선택 고도] 배열이다. null 도형·별도 crs·빈 도형·열린 링은 거부한다.
- GPX XML 한 건을 넘긴다. `properties.kind`가 wpt이면 Point, rte이면 LineString, trk이면 구간별 MultiLineString이다. `name`과 좌표에 대응하는 `times`(시각 원문 또는 null)를 보존한다. 시각 유효성은 호출자가 검사한다. 각 선에 점이 두 개 이상 필요하다. 내보낼 때 웨이포인트, 루트, 트랙 순으로 정렬하고 다른 속성과 확장은 생략한다. 종류가 없는 LineString은 루트가 된다.
- SHP는 단일 레이어 ZIP(저장·Deflate, 최대 64개, 해제 합계 32 MiB)으로 주고받는다. 같은 경로·이름의 shp, dbf를 넣는다. shx는 읽을 때 불필요하다. prj가 없으면 검증한 `source_crs="EPSG:5179"` 등을 명시한다. 4326·5179·5181·5186만 지원하고 변환 전후 원점은 거부한다. 명시한 CRS와 encoding이 파일보다 우선한다. CPG는 UTF-8·CP949·EUC-KR로 제한하고 없으면 이 순서로 시도한다. 10바이트 경계에서 잘린 필드명의 미완성 문자는 제거하며 이름 충돌은 거부한다.
- SHP 출력은 WGS84·UTF-8, 한 종류의 2D 도형과 동일한 필드 집합을 요구한다. 1~255개 필드의 이름은 영문 또는 밑줄로 시작하는 ASCII 영숫자·밑줄 10자 이내로 매핑한다. 열별로 bool, 정수, 소수점 이하 최대 8자리 수, 앞뒤 공백 없는 문자열(254바이트 이내)을 쓴다. null·중첩 속성은 먼저 변환한다. 단일 부분의 MultiLineString·MultiPolygon은 읽을 때 단일 도형이 될 수 있다.

### 적용 순서와 확인

1. KOMOUNT·두루누비에서는 기존 다운로드와 아카이브 한도를 유지하고 각 GPX 멤버를 읽는다. 출처 ID와 멤버 경로를 유지하고 구간별 점 수·순서·고도를 기존 결과와 대조한다. Map으로 넘길 때 구간 사이를 연결하지 않는다.
2. KNPS·산림청은 단일 레이어부터 적용한다. 여러 레이어나 중첩 ZIP은 기존 SDK에서 선별한다. 속성 이름 매핑·건수·경위도 범위를 기존 경로와 병행 검증한 뒤 전환한다. 불일치하면 기존 경로를 유지한다.
3. 패키지 폴더에서 `uv run --locked --extra dev --extra dagster --extra geo pytest -q tests/test_geoio.py`로 회귀 시험을 실행한다. Dagster는 공용 pytest fixture에만 필요하다.

2026-12-20 Ubuntu-26.04 WSL ext4, CPython 3.13.14에서 wheel 기본 설치로 GeoJSON과 선택 의존성 부재를 확인했다. 추가 설치 후 공공데이터포털 fileDownload.do(fileDetailSn=1) 실자료로 검증했다.

| 자료 | 확인 결과 |
| --- | --- |
| KOMOUNT 15098177 · FILE_000000002504862 | GPX 607건 모두 GPX·GeoJSON 재입력 결과가 정규화한 원본과 동일 |
| KNPS FILE_000000003681543 | 실자료와 SDK 2023 fixture 바이트 일치. 22건 모두 경도 124~132·위도 33~39 이내, 전체 속성 GeoJSON 왕복, 속성을 정수 id로 매핑한 뒤 SHP ZIP 왕복 |

소비 앱 배포·통합 전환은 NOT_RUN(별도 소비자 작업). 이 검증은 후보 wheel의 파일 입출력에 한정한다.

### Google 로그인

API에서만 `service-login` extra를 사용한다. 기존 미들웨어를 설정한 뒤
`kortravelcommon.service_login.install(app, group="transport")` 또는
`group="forest"`를 한 번 호출한다. PinVi는 Google 모듈과 기존 회원 저장소를 사용한다.

Transport는 Fuel 웹·Android, EV, Parking Radar에 하나의 Google 웹 클라이언트와
`fuel_ev_auth` DB를 쓴다. 개별 서비스의 세션과 리디렉션은 분리한다. 각 API
게이트웨이는 콜백에서 요청자가 보낸 `X-KT-Login-Callback`을 각각
`fuel`(Android 포함), `ev`, `parking`으로 덮어쓴다. 콜백 주소는 각
fuel-api, ev-api, pr-api 호스트의 `/auth/oauth/google/callback`이다.
Forest는 fr-api와 `forest_auth`를 단독으로 사용한다. 공개망에서 백엔드에
직접 접근하지 못하게 하고 콜백 쿼리와 인증 헤더를 기록하지 않는다.

각 서비스의 TRANSPORT_MAP_AUTH_ 또는 FOREST_MAP_AUTH_ 접두사로
DATABASE_URL, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, PKCE_SECRET을 주입한다.
인증 DB는 해당 호스트에서만 sql/provision.sql의 auth_store를 지정해 준비한다.
기존 DB는 같은 스크립트로 허용 클라이언트를 갱신한다.

Android에서 Google이 발급한 ID 토큰을 받을 때는
`service_login.native.verify_google_id_token`을 사용한다. 서버가 발행한 nonce를
한 번만 소비하고 서버 설정에서 웹 클라이언트 ID를 읽어 전달한다.
Fuel Android는 `/map-auth/fuel-android/native-start`와 `native-exchange`를 사용한다.
PinVi는 회원과 세션 수명 정책을 그대로 유지한다.
