# 실패 원인 라벨과 수집 정지·신선도 판정

- 정본 지위: `kortravelcommon.failure_cause`·`kortravelcommon.sync_freshness`의 설계·어휘·앱 채택 정본. 마지막 갱신: 2026-12-18(Python 1.8.1 후보).
- 근거: Weather `sync_failure.py`·`sync_freshness.py`·`ops_query.py`(원천, [PROVENANCE](../../PROVENANCE.md) PV-257~PV-259), 여섯 앱(Map·Transport·Geo·Concierge·PinVi·Manager) origin/main 조사(2026-12-18, 아래 §5).

## 1. 왜 두 개인가 — 해시 서명과 원인 라벨

| | `ops.signature`(그대로) | `failure_cause`(새) |
|---|---|---|
| 값 | `v1:<sha256 12자>`·`infra:…`·`CANCELED:…` | `timeout`·`http_5xx`·`schema_drift` … 닫힌 어휘 |
| 목적 | 같은 원인의 실패를 하나로 묶는 dedup 키(실패 원장·Telegram) | 사람이 읽는 원인 이름. Prometheus label·짧은 저장 태그 |
| 기수 | 열림(job·step·앱 frame 조합마다 새 값) | 닫힘: 최대 `MAX_VOCABULARY`(17 + 상태 3 + 앱 확장 16 = 36) |
| 입력 | Dagster GraphQL 실패 정보 | Python 예외(사슬 포함) |

서명을 metric label로 쓰면 series가 끝없이 늘고, 라벨로 dedup하면 서로 다른 실패가 합쳐진다. 둘은 서로를 대신하지 않는다. 라벨에는 예외 메시지·클래스 이름·lib 속성 값·URL이 들어가지 않는다.

## 2. 어휘

기본 원인(`BUILTIN_CAUSE_LABELS`, 예외에서 나온다):

| 라벨 | 뜻 | 주된 신호 |
|---|---|---|
| `timeout` | 시간 초과 | `TimeoutError`·httpx timeout·HTTP 408·504·errno `ETIMEDOUT`·`failure_kind=timeout` |
| `network` | 연결 실패·끊김 | `ConnectionError`·httpx 전송 오류·errno `ECONNREFUSED` 등·`failure_kind` `network`·`transport` |
| `rate_limited` | 초·분 단위 throttle | HTTP 429 |
| `quota` | 일일 한도 소진 | `provider_errors` 정책의 QUOTA(`failure_kind` `quota`·`rate_limit`, 선언 형식·data.go.kr 코드 22) |
| `auth` | 자격 증명 거부 | HTTP 401·403·407, `failure_kind` `auth`·`agreement` |
| `invalid_request` | 우리 요청이 잘못됨(HTTP 아님) | `failure_kind` `request`·`redirect`·`untrusted_host`·`unknown_operation`·`unknown_dataset`·`unsupported_kind` |
| `http_4xx` | 그 밖의 4xx | HTTP 400~499 |
| `http_5xx` | 그 밖의 5xx | HTTP 500~599 |
| `upstream_error` | 원천이 오류를 알림(결과 코드) | `failure_kind=server`, 분류 없는 `result_code`·`code` |
| `upstream_empty` | 원천에 데이터가 없음 | `failure_kind` `no_data`·`not_found` |
| `schema_drift` | 원천 형식 변경 | `provider_errors.find_schema_drift`(`…SchemaDriftError`이고 `retryable`이 True가 아님, `result_code="SCHEMA_DRIFT"`) |
| `parse` | 응답 해석 실패 | `failure_kind` `parse`·`envelope`·`csv`·`geometry`·`zip_bomb`, JSON·Unicode·XML 해석 오류, httpx 디코딩·protocol 오류 |
| `config` | 우리 설정·환경 문제 | `failure_kind` `config`·`client_init`·`dependency`, httpx 잘못된 URL·protocol |
| `db_transient` | 다시 하면 풀릴 DB 오류 | SQLSTATE 연결(08, `08P01` 제외)·`57P01~03`·`53300`·`40001`·`40P01`·`55P03`·`57014`, SQLAlchemy 연결 단절 |
| `db_error` | 그 밖의 DB 오류 | 다른 SQLSTATE, DB driver·SQLAlchemy 예외 |
| `canceled` | 취소·중단 | `asyncio.CancelledError`·`KeyboardInterrupt`·`DagsterExecutionInterruptedError` |
| `unknown` | 신호 없음·판정 실패 | 그 밖 전부 |

상태 라벨(`STATE_LABELS`, 예외에서 나오지 않고 실패 상태 gauge가 쓴다): `none`(실패 아님), `partial`(부분 성공), `unclassified`(실패했지만 저장된 라벨이 없음). `unknown`과 `unclassified`는 다르다 — 앞은 "판정했는데 신호가 없다", 뒤는 "판정 결과가 저장되지 않았다(옛 행·라벨을 붙이지 않는 경로)".

`failure_kind` 전체 표는 `DEFAULT_KIND_LABELS`가 정본이다(로컬 `python-*-api` 23개 저장소에서 쓰는 값을 조사해 정했다). 표에 없는 값은 다음 신호로 넘어간다.

## 3. 판정 순서

위에서 처음 맞은 것이 라벨이다. 판정 중 무엇이 터져도 `unknown`이고, 결과는 늘 기본 원인 또는 앱 확장 라벨이다.

1. **앱 선언** — 예외 형식(`type_labels`, MRO 전체), 그다음 규칙 함수(`rules`). 명시적 원인 사슬(`__cause__`)을 바깥부터.
2. **한도·형식 변경** — `quota`, `schema_drift`. `provider_errors.classify`와 같이 사슬 전체(`__context__`·ExceptionGroup 포함)를 본다 — 처리 중에 난 다른 예외 뒤에 숨어도 놓치지 않는다.
3. **예외 하나씩**(바깥부터 `__cause__`만, 최대 8단계, 순환 중단):
   취소 → DB(SQLSTATE, 앱 `sqlstate_labels` 먼저; SQLSTATE 없는 DB driver·SQLAlchemy 예외) → HTTP 오류 상태(400~599만, `status_code=200` 본문 오류는 무시) → `failure_kind`(앱 `kind_labels` 먼저) → httpx·표준 예외 → 결과 코드(`result_code`·`code`) → ExceptionGroup(하위가 모두 같은 라벨이면 그것, 다르면 신호 없음).
4. 없으면 `unknown`.

`provider_errors.classify`(재시도 판정)와 같은 신호를 쓰므로 둘은 어긋나지 않는다: `quota` ↔ QUOTA, `schema_drift` ↔ SCHEMA_DRIFT, HTTP 상태가 `failure_kind`보다 먼저인 것도 같다.

## 4. API

```python
from kortravelcommon.failure_cause import DEFAULT_LABELER, CAUSE_NONE

LABELER = DEFAULT_LABELER.extend(
    labels=["grid_missing"],                                   # [a-z0-9_]{1,32}, 최대 16개
    type_labels={("krex", "KrexTimeoutError"): "timeout",      # (top-level 모듈, 클래스) → 라벨
                 ("pykma", "KmaGridError"): "grid_missing"},
    kind_labels={"maintenance": "upstream_error"},             # failure_kind → 라벨
    sqlstate_labels={"57014": "timeout"},                      # SQLSTATE 5자 또는 class 2자
    rules=[my_rule],                                           # exc -> 라벨 | None, 최대 16개
    policy=PROVIDER_POLICY,                                    # provider_errors 정책(한도 판정)
)
LABELER.label(exc)                       # 'timeout' — 어휘 안 값, 예외를 내지 않는다
LABELER.with_prefix(exc, redacted_msg)   # '[timeout] …' — 저장 태그(메시지는 호출부가 가린다)
LABELER.prefix_of(stored_error)          # 'timeout' | None(없음·어휘 밖·옛 형식)
LABELER.failing_cause(stored_error, partial=False)  # 저장 라벨 | 'partial' | 'unclassified'
LABELER.vocabulary                       # metric 문서·경보 규칙 시험에 쓴다
```

- 검증(생성 시 ValueError): 확장 라벨 형식·개수, 기본·상태 라벨과 겹침, 선언 값이 기본 원인·확장 라벨이 아님(상태 라벨 불가), 형식 키 모양, SQLSTATE 키 모양, 선언 합계 256개·규칙 16개 상한, 같은 키를 다른 라벨로 다시 선언. 같은 선언 반복은 멱등이다.
- 규칙 함수가 어휘 밖 값을 돌려주면 그 판정은 `unknown`(설정 실수가 보이게), 예외를 내면 "신호 없음"이다. 메시지 문구로 판정하는 규칙은 문구가 바뀌면 조용히 틀어지므로 형식·속성 선언을 먼저 쓴다.
- 판정기는 불변이다. 모듈 수준에 하나 만들어 두고 재사용한다. 함수형 별칭 `failure_cause_label`·`with_cause_prefix`·`cause_prefix_of`·`failing_cause`는 `labeler=` 인자로 같은 일을 한다.
- 저장 태그 `[라벨] 메시지`는 열을 더하지 않고 기존 오류 문자열 앞에 붙인다. `prefix_of`는 어휘 안 값만 돌려주므로 DB에 무엇이 있든 label 기수가 닫혀 있다.

## 5. 수집 정지·신선도(`sync_freshness`)

표준 라이브러리만 쓴다. 시각은 timezone이 있는 `datetime`(naive는 ValueError).

| API | 하는 일 |
|---|---|
| `StallPolicy(multiplier=3, min_seconds=5400, slack_seconds=0)` | 임계 = `ceil(max(간격 × multiplier + slack, min))` |
| `ScheduledDataset(provider, dataset, interval_seconds, policy=…)` | 정규 수집 단위. `.stall_threshold_seconds`. `from_cron(provider, dataset, cron, gap="max"\|"min")` |
| `scheduled_datasets(entries, enabled_providers)` | 켜진 provider만(순서 유지) |
| `SyncFreshness`·`SyncStateSnapshot` | 앱이 DB에서 읽어 채우는 원천 행·scrape 묶음 |
| `stalled_since(row, window_start=, observed_since=)` | 나이 기준 시각(창 안 생존 신호, 없으면 min(창 안 첫 run, 관측 시작)) |
| `last_alive_age_seconds(row, now=, …)` | 정지 gauge 값(음수 0) |
| `skipping_reason(row, reasons=)` | 지금 건너뛰는 중이면 이유(`reasons` 밖이면 `other`), 아니면 None |
| `freshness_state(FreshnessInputs(...), now=, interval_seconds=, sla_seconds=, failing_after_failures=)` | 공용 `FreshnessState` 일곱 값 중 하나 |

`freshness_state` 순서: `disabled` → `never_run`(`ever_attempted=False`이고 성공·건너뜀 없음) → 건너뛰는 중(SLA 넘으면 `stale`, 아니면 `unknown`) → `failing`(실패이고 성공 없음·SLA 없음·SLA 넘음·연속 실패 ≥ `failing_after_failures`) → 성공 없음 `unknown` → SLA 넘음 `stale` → 간격 넘음·`next_due_at` 지남·부분 성공·SLA 안 실패 `due` → `fresh`. 경계는 모두 "이상". 값 목록은 `ops.models.FreshnessState`와 같다(시험 고정).

임계·표·건너뜀 이유는 앱 데이터다 — common은 판정만 갖는다.

## 6. 앱별 대체 가능성(2026-12-18 조사)

| 앱 | 지금 가진 로컬 코드 | 대체 | 남는 것(이유) |
|---|---|---|---|
| Weather | `sync_failure.py`(클래스:종류 서명), `sync_freshness.py`(정지 판정), `ops_query.py` 상태 판정 | **전부**(§7) | 정규 schedule 표·건너뜀 이유 상수(앱 데이터 — 모듈을 옮긴다) |
| Map | `failure_summary.summarize_failure`(DB 일시 종류), `feature_operation_sensors._classify_failure`, `McstSlugFailure.reason`, `ops_dataset_service._freshness`(`overdue`) | DB 종류는 `sqlstate_labels`로(`40001→serialization` 등 확장 라벨), `reason`은 `label()`, 데이터셋 상태는 `freshness_state(sla_seconds=stale_after)` — `stale`을 Map 계약 `overdue`로 옮겨 적는다 | `_classify_failure`의 앱 범주(`observation`·`invariant_conflict`·`gate_busy`…)는 Map 고유 판단 — 규칙 함수로 옮길 수 있지만 그대로 둬도 된다. `describe()` 사람용 문장은 대상 밖. Map 상태 어휘(`overdue`)는 PinVi가 미러하는 외부 계약이라 바꾸지 않는다 |
| Transport | recovery `_failure_signature`(`Type:SQLSTATE`), `database_failure_reason`(`last_error` 접두), `ops_rest.datasets` | `label()`·`with_prefix()`(+ `sqlstate_labels`로 `lock_timeout`·`deadlock` 등), 데이터셋 상태는 `freshness_state(failing_after_failures=1, next_due_at=…)` | `_collection_failure_metadata`(메시지 키워드 → 운영 코드·복구 힌트)는 메시지 문구 판정이라 그대로. 유가 `evaluate_fuel_freshness`(`ok/warning/critical/expired`)는 다른 질문(참조 데이터 만료 단계) |
| Geo | `responses._classify_operational_error`(DB `error_type` label), `_datasets`(백업) | DB `error_type`은 `sqlstate_labels` + 확장 라벨(`statement_timeout`·`lock_timeout`·`too_many_connections`…), 백업 상태는 `freshness_state(failing_after_failures=2, sla_seconds=2×간격)` | `mv_not_populated`처럼 메시지로만 아는 것은 규칙 함수가 필요(문구 의존). 지표 이름·label 이름은 앱 계약이라 그대로 |
| Concierge | `telemetry.classify_error`(저장 문구 키워드), `_provider_error_kind`, transcript 분류 | `_provider_error_kind`는 `type_labels`로 그대로. `classify_error`는 쓰는 시점에 `with_prefix`로 저장하면 scrape의 키워드 판정을 없앨 수 있다(옛 행은 `unclassified`) | transcript 결과 코드(`no_captions`·`blocked`…)는 실패 원인이 아니라 도메인 결과라 대상 밖 |
| PinVi | `error_class`(클래스·`HTTP<상태>`, 로그·회로·outbox) | metric이 아니므로 필요 없음. 쓰고 싶으면 `label()` | 데이터셋 신선도 없음(Map 미러) |
| Manager | location 정지 `max(30분, 3 × 최소 간격)`, 무성공 창 `3 × 최대 간격 + 30분` | 임계 식은 `StallPolicy(min_seconds=1800)` + `from_cron(gap="min")`, `StallPolicy(slack_seconds=1800, min_seconds=0)`로 같은 값을 만든다 | 판정 원천이 run이 아니라 Dagster tick이라 `stalled_since`의 run·건너뜀 의미와 다르다 — 임계 계산만 쓴다 |

남는 것은 모두 메시지 문구 판정이거나 앱 고유 도메인 결과다. 메시지 문구 판정은 일부러 기본 판정에 넣지 않았다(문구는 계약이 아니다).

## 7. Weather 이관(정확한 대응)

| 지금(Weather) | 바꿀 것(common) |
|---|---|
| `sync_failure.failure_signature(exc)` | `WEATHER_CAUSES.label(exc)` |
| `sync_failure.error_with_signature(exc, msg)` | `WEATHER_CAUSES.with_prefix(exc, msg)` |
| `sync_failure.signature_of(error)` | `WEATHER_CAUSES.prefix_of(error)` |
| `sync_failure.UNCLASSIFIED` | `failure_cause.CAUSE_UNCLASSIFIED` |
| `metrics.sync_failing_exposition`의 cause 선택(`"partial" if … else signature_of(error) or UNCLASSIFIED`, 정상 `"none"`) | `WEATHER_CAUSES.failing_cause(error, partial=status == "partial")`, 정상 `CAUSE_NONE` |
| `sync_freshness.STALL_INTERVAL_MULTIPLIER`·`STALL_MIN_SECONDS` | `StallPolicy()` 기본값(같은 값) |
| `sync_freshness.ScheduledDataset` | `sync_freshness.ScheduledDataset`(같은 위치 인자, 임계 같음) |
| `sync_freshness.SyncFreshness`·`SyncStateSnapshot` | 같은 이름·같은 필드 순서 |
| `sync_freshness.skipping_reason(row)` | `skipping_reason(row, reasons=SKIP_REASONS)` |
| `sync_freshness.stalled_since(...)` | 같은 서명 |
| `sync_freshness.scheduled_datasets(enabled)` | `scheduled_datasets(SCHEDULED_DATASETS, enabled)` |
| `sync_freshness.FIRST_RUN_WINDOW_HOURS`(168) | 앱 상수로 남기거나 `FIRST_RUN_WINDOW_SECONDS // 3600` |
| `ops_query.py`의 상태 if 사슬 | `freshness_state(FreshnessInputs(last_success_at=complete, failed=failed, partial=partial, skipped=bool(skipped)), now=now, interval_seconds=entry.interval_seconds, sla_seconds=entry.stall_threshold_seconds)` |

절차:

1. `kortravelweather/sync_catalog.py`(이름은 앱이 정한다)에 앱 데이터만 남긴다: provider 상수, `SCHEDULED_DATASETS` 표(`ScheduledDataset`는 common에서 import), `SKIP_*`·`SKIP_REASONS`, `FIRST_RUN_WINDOW_HOURS`, 그리고 `WEATHER_CAUSES = DEFAULT_LABELER.extend(type_labels={("krex", "KrexTimeoutError"): "timeout", ("krex", "KrexNetworkError"): "network", ("krex", "KrexAuthError"): "auth", ("airkorea", "AirKoreaNetworkError"): "network", …}, policy=<앱 provider 정책>)`. `failure_kind`가 없는 lib(krex·airkorea)의 클래스만 선언하면 된다.
2. 위 표대로 호출부(`regional_sources._failed_run_error`, `metrics.sync_failing_exposition`·`sync_freshness_exposition`, `repository.sync_state_snapshot`, `ops_query`, API `app.py`, Dagster `definitions.py`)를 바꾸고 `sync_failure.py`·`sync_freshness.py`를 지운다. `test_sync_freshness_catalog.py`는 표의 새 위치를 import한다(cron 최대 간격은 `ScheduledDataset.from_cron`으로도 계산할 수 있다).
3. **경보 규칙** `KorTravelWeatherProviderSchemaDrift`의 `cause=~".*SchemaDriftError.*"`를 `cause="schema_drift"`로 바꾼다. 같은 배포에 넣는다 — 그 사이 옛 정규식은 새 라벨에 맞지 않는다.
4. 배포 직후 `ktw_sync_failing`의 cause가 바뀌므로(`ForestParseError:envelope` → `parse`) 실패 중이던 pair는 새 series로 한 번 다시 울린다. 배포 전 기록된 failed run(48시간 창)은 옛 형식이라 `unclassified`로 보이다가 다음 run에서 바뀐다.
5. 대응표 시험(`tests/test_failure_cause_weather_parity.py`의 `MIGRATION_TABLE`)이 Weather가 보는 예외의 옛 서명 → 새 라벨을 고정한다.

Weather가 지금 내는 값과 다른 것은 3·4의 cause 라벨 값뿐이다. 정지 판정·건너뜀·임계·운영 콘솔 상태는 Weather 원래 코드를 oracle로 둔 무작위 비교 시험에서 같은 입력에 같은 출력이다.
