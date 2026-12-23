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
| `network` | 연결 실패·끊김 | `ConnectionError`·`socket.gaierror`·httpx 전송 오류·errno `ECONNREFUSED`·`EHOSTDOWN` 등·urllib `URLError`의 `reason`·`failure_kind` `network`·`transport` |
| `rate_limited` | 초·분 단위 throttle | HTTP 429 |
| `quota` | 일일 한도 소진 | `provider_errors` 정책의 QUOTA(`failure_kind` `quota`·`rate_limit`, 선언 형식·data.go.kr 코드 22) |
| `auth` | 자격 증명 거부 | HTTP 401·403·407, `failure_kind` `auth`·`agreement` |
| `invalid_request` | 우리 요청이 잘못됨(HTTP 아님) | `failure_kind` `request`·`redirect`·`untrusted_host`·`unknown_operation`·`unknown_dataset`·`unsupported_kind` |
| `http_4xx` | 그 밖의 4xx | HTTP 400~499(`status_code`·`http_status` 속성 — `provider_errors`와 같은 속성 — httpx `HTTPStatusError`, urllib `HTTPError`의 `code`) |
| `http_5xx` | 그 밖의 5xx | HTTP 500~599 |
| `upstream_error` | 원천이 오류를 알림(결과 코드) | `failure_kind=server`, 분류 없는 `result_code`·`code`(표준 라이브러리 예외의 `code`는 제외) |
| `upstream_empty` | 원천에 데이터가 없음 | `failure_kind` `no_data`·`not_found` |
| `schema_drift` | 원천 형식 변경 | `provider_errors.find_schema_drift`(`…SchemaDriftError`이고 `retryable`이 True가 아님, `result_code="SCHEMA_DRIFT"`) |
| `parse` | 응답 해석 실패 | `failure_kind` `parse`·`envelope`·`csv`·`geometry`·`zip_bomb`, JSON·Unicode·XML 해석 오류, httpx 디코딩·protocol 오류 |
| `config` | 우리 설정·환경 문제 | `failure_kind` `config`·`client_init`·`dependency`, httpx 잘못된 URL·protocol |
| `db_transient` | 다시 하면 풀릴 DB 오류 | SQLSTATE 연결(08, `08P01` 제외)·`57P01~03`·`53300`·`40001`·`40P01`·`55P03`·`57014`, SQLAlchemy 연결 단절 |
| `db_error` | 그 밖의 DB 오류 | 다른 SQLSTATE, DB driver·SQLAlchemy 예외 |
| `canceled` | 취소·중단 | `asyncio.CancelledError`·`KeyboardInterrupt`·`SystemExit`·`DagsterExecutionInterruptedError` |
| `unknown` | 신호 없음·판정 실패 | 그 밖 전부 |

상태 라벨(`STATE_LABELS`, 예외에서 나오지 않고 실패 상태 gauge가 쓴다): `none`(실패 아님), `partial`(부분 성공), `unclassified`(실패했지만 저장된 라벨이 없음). `unknown`과 `unclassified`는 다르다 — 앞은 "판정했는데 신호가 없다", 뒤는 "판정 결과가 저장되지 않았다(옛 행·라벨을 붙이지 않는 경로)".

`failure_kind` 전체 표는 `DEFAULT_KIND_LABELS`가 정본이다(로컬 `python-*-api` 23개 저장소에서 쓰는 값을 조사해 정했다). 표에 없는 값은 다음 신호로 넘어간다.

## 3. 판정 순서

위에서 처음 맞은 것이 라벨이다. 결과는 늘 원인 라벨(기본 원인 또는 앱 확장)인 정확한 `str`이다.

1. **바깥 예외가 취소**(`CancelledError`·`KeyboardInterrupt`·`SystemExit`·Dagster 중단) → `canceled`. 재시도 대기 중 취소된 run이 앞선 한도 오류(`__context__`) 때문에 `quota`로 세지지 않는다.
2. **한도·형식 변경** — `quota`, `schema_drift`. `provider_errors.classify`와 같이 사슬 전체(`__context__`·ExceptionGroup 포함)를 보고, **앱 선언보다 먼저**다. 앱이 부모 클래스(예: `KrexParseError`)를 선언해도 그 하위의 형식 변경(`KrexSchemaDriftError`)이 가려지지 않는다. 대신 앱은 이 둘을 다른 라벨로 바꾸지 못한다(재시도 판정과 같게 둔다).
3. **예외 하나씩**(바깥부터 `__cause__`만, 최대 8단계): 그 예외에 대한 앱 선언(형식 `type_labels`, MRO 전체 → 규칙 함수 `rules`)이 먼저이고, 없으면 그 예외의 신호 — 취소 → DB(SQLSTATE, 앱 `sqlstate_labels` 먼저; SQLSTATE 없는 DB driver·SQLAlchemy 예외) → HTTP 오류 상태(400~599만, `status_code=200` 본문 오류는 무시) → `failure_kind`(앱 `kind_labels` 먼저) → httpx·표준 예외 → 결과 코드 → ExceptionGroup(하위마다 같은 규칙, 모두 같은 라벨이면 그것, 다르면 신호 없음). 바깥 예외의 신호가 안쪽 예외의 선언보다 먼저다 — **앱이 lib 예외를 자기 예외로 감싸고 그 감싼 예외에 `code`·`status_code`를 싣으면 감싼 예외의 신호(`upstream_error` 등)가 이긴다.** 안쪽 lib 예외의 라벨을 원하면 감싼 예외 클래스를 선언하거나(규칙 함수로 `__cause__`를 보거나) 감싼 예외에 결과 코드를 싣지 않는다.
4. 없으면 `unknown`.

판정 비용: 한 번의 판정은 예외를 최대 `MAX_VISITS`(256)개까지, 같은 객체는 한 번만 본다(ExceptionGroup 하위 32개, 그룹 깊이 8). 같은 하위 예외를 수천 번 담은 그룹이나 그룹을 거치는 순환에서도 끝난다. 판정은 **처음 본 256개 안에서** 내린다 — 신호 없는 하위가 예산을 다 쓰면 뒤의 하위는 보지 않는다(그룹 판정도 본 하위들만으로 내린다). 한도·형식 변경 탐색은 `provider_errors`의 64개 상한을 따른다.

판정 오류: 각 단계(속성 읽기·규칙 함수·정책)가 `Exception`이나 `asyncio.CancelledError`를 내면 그 단계만 "신호 없음"으로 보고 다음 단계로 간다. `KeyboardInterrupt`·`SystemExit` 같은 진짜 중단 신호는 삼키지 않는다(판정은 동기라 바깥에서 오는 `CancelledError`는 없다).

`provider_errors.classify`(재시도 판정)와 같은 신호를 쓴다: `quota` ↔ QUOTA, `schema_drift` ↔ SCHEMA_DRIFT, 같은 HTTP 상태 속성, HTTP 상태가 `failure_kind`보다 먼저인 것도 같다. 예외 하나: urllib `HTTPError`는 라벨이 상태(`http_5xx` 등)를 읽지만 `classify`는 상태를 모른다(재시도 판정에는 영향 없음). 그래서 `kind_labels`는 HTTP 상태가 실린 예외의 라벨을 바꾸지 못한다 — 그때는 `type_labels`를 쓴다.

## 4. API

```python
from kortravelcommon.failure_cause import DEFAULT_LABELER, CAUSE_NONE

LABELER = DEFAULT_LABELER.extend(
    labels=["grid_missing"],                                   # [a-z0-9_]{1,32}, 최대 16개
    type_labels={("krex", "KrexTimeoutError"): "timeout",      # (점 없는 최상위 모듈, 클래스) → 라벨
                 ("pykma", "KmaGridError"): "grid_missing"},
    kind_labels={"maintenance": "upstream_error"},             # failure_kind → 라벨
    sqlstate_labels={"57014": "timeout"},                      # SQLSTATE 5자 또는 class 2자
    rules=[my_rule],                                           # exc -> 라벨 | None, 최대 16개
    legacy_prefix=my_legacy,                                   # 옛 태그 서명 -> 라벨 | None
    policy=PROVIDER_POLICY,                                    # provider_errors 정책(한도 판정)
)
LABELER.label(exc)                       # 'timeout' — 원인 라벨, 예외를 내지 않는다
LABELER.with_prefix(exc, redacted_msg)   # '[timeout] …' — 저장 태그(메시지는 호출부가 가린다)
LABELER.prefix_of(stored_error)          # 'timeout' | None(없음·어휘 밖, 옛 형식은 legacy_prefix)
LABELER.failing_cause(stored_error, partial=False)  # 저장 라벨 | 'partial' | 'unclassified'
LABELER.causes                           # 원인 라벨(기본 + 확장)
LABELER.vocabulary                       # causes + 상태 라벨 — metric 문서·경보 규칙 시험에 쓴다
```

- 판정 순서상 쓰일 수 없는 선언은 거부한다: `kind_labels`의 `quota`·`rate_limit`(늘 `quota`), `type_labels`의 `…SchemaDriftError` 클래스(늘 `schema_drift`).
- 검증(생성 시 ValueError): 확장 라벨은 정확히 `str`(하위 클래스 불가)·형식·개수, 기본·상태 라벨과 겹침, 선언 값이 원인 라벨이 아님(상태 라벨 불가), 형식 키 모양(점 있는 모듈 불가), SQLSTATE 키 모양, 선언 합계 256개·규칙 16개 상한, 같은 키를 다른 라벨로 다시 선언, 문자열 하나를 모음 자리에 넘김. 같은 선언·같은 규칙 함수 반복은 멱등이다.
- 규칙 함수가 원인 라벨이 아닌 값(상태 라벨·어휘 밖·`str` 하위 클래스)을 돌려주면 그 판정은 `unknown`(설정 실수가 보이게)이다. 메시지 문구로 판정하는 규칙은 문구가 바뀌면 조용히 틀어지므로 형식·속성 선언을 먼저 쓴다.
- 저장 태그 `[라벨] 메시지`는 열을 더하지 않고 기존 오류 문자열 앞에 붙인다. 상태 라벨(`none`·`partial`·`unclassified`)은 저장 태그가 될 수 없다 — `[none] …`인 실패 행이 "실패 아님"으로 읽히지 않게. `prefix_of`는 원인 라벨만 돌려주므로 DB에 무엇이 있든 label 기수가 닫혀 있다.
- `legacy_prefix`: 이관 전 저장 태그(`[A-Za-z0-9_.:-]{1,80}`)를 읽는 앱 함수. 원인 라벨이 아닌 태그에만 부르고(상태 라벨 태그 `[none] …` 등은 넘기지 않는다. 소문자 옛 서명 `[gaierror] …`는 넘긴다), 결과가 원인 라벨이 아니면 버린다(기수 유지). 이관 창(예: 48시간)이 지나면 지워도 된다.
- 판정기는 불변이고 **동일성**으로 비교·hash한다(dict key로 쓸 수 있다). 선언이 같은지는 `declarations()`로 본다. pickle된다(규칙 함수도 pickle 가능하면).
- 함수형 별칭 `failure_cause_label`·`with_cause_prefix`·`cause_prefix_of`·`failing_cause`는 `labeler=` 인자로 같은 일을 한다. **확장을 쓰는 앱은 `labeler=`를 꼭 넘긴다** — 기본 판정기는 확장 라벨을 모르므로 `unclassified`가 된다. 모듈 수준에 판정기 하나를 두고 메서드를 쓰는 편이 안전하다.

## 5. 수집 정지·신선도(`sync_freshness`)

표준 라이브러리만 쓴다. 시각은 timezone이 있는 `datetime`(naive는 ValueError).

| API | 하는 일 |
|---|---|
| `StallPolicy(multiplier=3, min_seconds=5400, slack_seconds=0)` | 임계 = `ceil(max(간격 × multiplier + slack, min))` |
| `ScheduledDataset(provider, dataset, interval_seconds, policy=…)` | 정규 수집 단위. `.stall_threshold_seconds`. `from_cron(provider, dataset, cron, gap="max"\|"min", window_seconds=7일)` — 임계가 창 이상이면 ValueError(주·월 단위는 더 긴 창을 넘긴다) |
| `scheduled_datasets(entries, enabled_providers)` | 켜진 provider만(순서 유지) |
| `SyncFreshness`·`SyncStateSnapshot` | 앱이 DB에서 읽어 채우는 원천 행·scrape 묶음 |
| `stalled_since(row, window_start=, observed_since=)` | 나이 기준 시각(창 안 생존 신호, 없으면 min(창 안 첫 run, 관측 시작)) |
| `last_alive_age_seconds(row, now=, …)` | 정지 gauge 값(음수 0) |
| `skipping_reason(row, reasons=)` | 지금 건너뛰는 중이면 이유(`reasons` 밖이면 `other`), 아니면 None. `reasons`에 문자열 하나를 넘기면 ValueError |
| `validate_stall_window(entries, window_seconds=FIRST_RUN_WINDOW_SECONDS)` | 모든 임계가 창(기본 7일)보다 짧은지 확인. 주·월 단위 schedule은 창을 늘려야 한다 — 임계가 창 이상이면 정상 수집이 관측자 가동 시간만큼 늙어 보이거나(오경보) 재시작이 나이를 지운다(놓침). 앱 시작·시험에서 한 번 부른다 |
| `freshness_state(FreshnessInputs(...), now=, interval_seconds=, sla_seconds=, failing_after_failures=)` | 공용 `FreshnessState` 일곱 값 중 하나 |

`freshness_state` 순서: `disabled` → `never_run`(`ever_attempted=False`이고 성공·건너뜀 없음) → 건너뛰는 중(SLA 넘으면 `stale`, 아니면 `unknown`) → `failing`(실패이고 성공 없음·SLA 없음·SLA 넘음·연속 실패 ≥ `failing_after_failures`) → 성공 없음 `unknown` → SLA 넘음 `stale` → 간격 넘음·`next_due_at` 도달(`now >= next_due_at`)·부분 성공·SLA 안 실패 `due` → `fresh`. 경계는 모두 "이상". 값 목록은 `ops.models.FreshnessState`와 같다(시험 고정).

임계·표·건너뜀 이유는 앱 데이터다 — common은 판정만 갖는다. 시각은 생성 시점(`FreshnessInputs`)에도 timezone을 검사한다. 간격은 1초~1년 정수, 임계는 유한해야 한다.

### 5.1 Prometheus 노출(`sync_freshness_metrics`, Python 1.9.0 후보)

`kortravelcommon.sync_freshness_metrics`(extra `prometheus`)가 위 판정을 weather와 **바이트 동일한** 노출 텍스트로 만든다. 접두 `prefix`(weather `ktw`)만 인자다. 매 scrape마다 새 `CollectorRegistry`로 만들어 공유 registry·multiprocess 값 파일에 쓰지 않는다 — 계산하지 않은 프로세스가 gauge를 0으로 내는 일을 피한다(weather `forward_partition_days_exposition`과 같은 이유).

| 함수 | 노출 | 비고 |
|---|---|---|
| `sync_freshness_exposition(prefix, scheduled, rows, now=, window_start=, observed_since=, skip_reasons=, include_timestamp=False)` | `{p}_sync_last_success_age_seconds{provider,dataset}`·`{p}_sync_stall_threshold_seconds{provider,dataset}`·`{p}_sync_skipped{provider,dataset,reason}`, 선택 `{p}_sync_last_alive_timestamp_seconds` | 나이 gauge는 DB에서 scrape 때 계산해야 한다. 값을 보존하는 갱신 루프를 쓰면 갱신이 멈춰도 나이가 오르지 않으므로 `include_timestamp=True`로 절대 시각을 내고 규칙에서 `time() - ts`를 계산한다 |
| `sync_failing_exposition(prefix, states, labeler=)` | `{p}_sync_failing{provider,dataset,cause}`·`{p}_sync_state_pairs` | `state_pairs`가 "상태 불명" 경보(`absent()`)의 짝이다 |
| `metrics_errors_counter(prefix, registry)` | `{p}_metrics_errors_total{operation}` | 읽기 실패로 gauge가 빠진 원인 표시 |

규칙 계약은 [prometheus-alerting](../standards/prometheus-alerting.md) PA-17·18·30이다.

## 6. 앱별 대체 가능성(2026-12-18 조사)

| 앱 | 지금 가진 로컬 코드 | 대체 | 남는 것(이유) |
|---|---|---|---|
| Weather | `sync_failure.py`(클래스:종류 서명), `sync_freshness.py`(정지 판정), `ops_query.py` 상태 판정 | **전부**(§7) | 정규 schedule 표·건너뜀 이유 상수(앱 데이터 — 모듈을 옮긴다) |
| Map | `failure_summary.summarize_failure`(DB 일시 종류), `feature_operation_sensors._classify_failure`, `McstSlugFailure.reason`, `ops_dataset_service._freshness`(`overdue`) | DB 종류는 `sqlstate_labels`로(`40001→serialization` 등 확장 라벨), `reason`은 `label()`, 데이터셋 상태는 `freshness_state(sla_seconds=stale_after)` — `stale`을 Map 계약 `overdue`로 옮겨 적는다 | `_classify_failure`의 앱 범주(`observation`·`invariant_conflict`·`gate_busy`…)는 Map 고유 판단 — 규칙 함수로 옮길 수 있지만 그대로 둬도 된다. `describe()` 사람용 문장은 대상 밖. Map 상태 어휘(`overdue`)는 PinVi가 미러하는 외부 계약이라 바꾸지 않는다 |
| Transport | recovery `_failure_signature`(`Type:SQLSTATE`), `database_failure_reason`(`last_error` 접두), `ops_rest.datasets` | `label()`·`with_prefix()`(+ `sqlstate_labels`로 `lock_timeout`·`deadlock` 등), 데이터셋 상태는 `freshness_state(failing_after_failures=1, next_due_at=…)` | `_collection_failure_metadata`(메시지 키워드 → 운영 코드·복구 힌트)는 메시지 문구 판정이라 그대로. 유가 `evaluate_fuel_freshness`(`ok/warning/critical/expired`)는 다른 질문(참조 데이터 만료 단계) |
| Geo | `responses._classify_operational_error`(DB `error_type` label), `_datasets`(백업) | DB `error_type`은 `sqlstate_labels` + 확장 라벨(`statement_timeout`·`lock_timeout`·`too_many_connections`…), 백업 상태는 `freshness_state(failing_after_failures=2, sla_seconds=2×간격)` | `mv_not_populated`처럼 메시지로만 아는 것은 규칙 함수가 필요(문구 의존). 지표 이름·label 이름은 앱 계약이라 그대로 |
| Concierge | `telemetry.classify_error`(저장 문구 키워드), `_provider_error_kind`, transcript 분류 | `_provider_error_kind`는 `type_labels`로 그대로. `classify_error`는 쓰는 시점에 `with_prefix`로 저장하면 scrape의 키워드 판정을 없앨 수 있다(옛 행은 `unclassified`) | transcript 결과 코드(`no_captions`·`blocked`…)는 실패 원인이 아니라 도메인 결과라 대상 밖 |
| PinVi | `error_class`(클래스·`HTTP<상태>`, 로그·회로·outbox) | metric이 아니므로 필요 없음. 쓰고 싶으면 `label()` | 데이터셋 신선도 없음(Map 미러) |
| Manager | location 정지 `max(30분, 3 × 최소 간격)`, 무성공 창 `3 × 최대 간격 + 30분` | 임계 식은 `StallPolicy(min_seconds=1800)` + `from_cron(gap="min")`, `StallPolicy(slack_seconds=1800, min_seconds=0)`로 같은 값을 만든다. 계절마다 다르거나 쉬는 달이 있는 일정은 `cron_season`의 간격을 쓴다([지연 판정](schedule-settings.md#지연-판정과-경보)) | 판정 원천이 run이 아니라 Dagster tick이라 `stalled_since`의 run·건너뜀 의미와 다르다 — 임계 계산만 쓴다 |

남는 것은 모두 메시지 문구 판정이거나 앱 고유 도메인 결과다. 메시지 문구 판정은 일부러 기본 판정에 넣지 않았다(문구는 계약이 아니다).

## 7. Weather 이관(정확한 대응)

| 지금(Weather) | 바꿀 것(common) |
|---|---|
| `sync_failure.failure_signature(exc)` | `WEATHER_CAUSES.label(exc)` |
| `sync_failure.error_with_signature(exc, msg)` | `WEATHER_CAUSES.with_prefix(exc, msg)`(뒤의 `[:1000]` 자르기는 그대로) |
| `sync_failure.signature_of(error)` | `WEATHER_CAUSES.prefix_of(error)`(옛 행은 `legacy_prefix`) |
| `sync_failure.UNCLASSIFIED`·`SIGNATURE_MAX` | `failure_cause.CAUSE_UNCLASSIFIED`·(라벨은 32자 이하라 필요 없음) |
| `metrics.sync_failing_exposition`의 cause 선택(`"partial" if … else signature_of(error) or UNCLASSIFIED`, 정상 `"none"`) | 실패·부분이면 `WEATHER_CAUSES.failing_cause(error, partial=status == "partial")`, 정상 `CAUSE_NONE` |
| `sync_freshness.STALL_INTERVAL_MULTIPLIER`·`STALL_MIN_SECONDS` | `StallPolicy()` 기본값(같은 값) |
| `sync_freshness.ScheduledDataset` | `sync_freshness.ScheduledDataset`(같은 위치 인자, 임계 같음, 넷째 필드 `policy` 기본값) |
| `sync_freshness.SyncFreshness`·`SyncStateSnapshot` | 같은 이름·같은 필드 순서·같은 기본값 |
| `sync_freshness.skipping_reason(row)` | `skipping_reason(row, reasons=SKIP_REASONS)` |
| `sync_freshness.stalled_since(...)` | 같은 서명 |
| `sync_freshness.scheduled_datasets(enabled)` | `scheduled_datasets(SCHEDULED_DATASETS, enabled)` |
| `sync_freshness.FIRST_RUN_WINDOW_HOURS`(168) | 앱 상수로 남긴다(`FIRST_RUN_WINDOW_SECONDS`와 같은 7일). 시험 `test_the_window_outlasts_every_threshold`는 `validate_stall_window(SCHEDULED_DATASETS)`로 바꿀 수 있다 |
| `ops_query.py`의 상태 if 사슬 | `freshness_state(FreshnessInputs(last_success_at=complete, failed=failed, partial=partial, skipped=bool(skipped)), now=now, interval_seconds=entry.interval_seconds, sla_seconds=entry.stall_threshold_seconds)` — `skipped`·`failed`·`partial` 계산은 Weather 그대로 |

### 7.1 Weather 판정기(권장 선언)

원인 태그는 지역 원천(`regional_sources._failed_run_error` — krforest·khoa·krex)만 붙인다. KMA·AirKorea·외부 provider 실패는 지금도 이관 뒤에도 `unclassified`다. krforest·khoa는 모든 예외에 `failure_kind`가 있어 기본 표로 충분하다. krex는 `failure_kind`가 없고 `raise … from None`으로 원인을 지우므로 클래스를 선언한다. Weather 자체 예외 `UpstreamBlocked`(edge 차단 — 403이어도 자격 증명 문제가 아니다)는 HTTP 상태가 실려 있어 `kind_labels`가 아니라 `type_labels`로 선언한다.

```python
WEATHER_CAUSES = DEFAULT_LABELER.extend(
    labels=["upstream_blocked"],
    type_labels={
        ("kortravelweather", "UpstreamBlocked"): "upstream_blocked",
        ("krex", "KrexQuotaExceededError"): "quota",   # 429도 quota(옛 서명도 가르지 않았다)
        ("krex", "KrexNotFoundError"): "upstream_empty",
        ("krex", "KrexBadRequestError"): "invalid_request",
        ("krex", "KrexAuthError"): "auth",
        ("krex", "KrexConfigError"): "config",
        ("krex", "KrexParseError"): "parse",            # 하위 KrexSchemaDriftError는 schema_drift(§3-2)
        ("krex", "KrexServerError"): "upstream_error",
        ("krex", "KrexTimeoutError"): "timeout",
        ("krex", "KrexNetworkError"): "network",
    },
    kind_labels={"empty_page": "upstream_empty"},        # DustPageEmpty
    legacy_prefix=weather_legacy_cause,                  # §7.2
)
```

`policy`는 주지 않아도 된다(Weather에는 provider 정책이 없고, krex 한도는 형식 선언으로 잡는다). 이 선언과 원천 lib의 실제 클래스 계층(MRO)·속성을 그대로 옮긴 대응표가 [대응 시험](../../packages/py/kor-travel-common/tests/test_failure_cause_weather_parity.py)의 `MIGRATION_TABLE`이다 — 옛 서명이 서로 다른 원인을 말하던 실패가 `unknown`으로 뭉개지지 않는 것까지 고정한다. Weather 채택 PR은 같은 선언을 **실제 lib 클래스**로 다시 시험한다(모든 `*SchemaDriftError`가 `schema_drift`인지 포함).

### 7.2 옛 행과 경보 연속성

`ktw_sync_failing`은 48시간 창의 최근 run에서 계산한다. 배포 직후 그 창에는 옛 `[ForestSchemaDriftError:schema_drift] …` 꼴 행이 남아 있다. 옛 행을 `unclassified`로 읽으면 형식 변경 경보가 다음 실패 run(지역 원천은 최대 12시간 뒤)까지 풀렸다가 다시 울리고, `SyncFailed`의 cause도 두 번 바뀐다. 그래서 `legacy_prefix`로 옛 서명을 새 라벨로 읽는다:

```python
LEGACY_CLASS = {   # 7.1 type_labels와 같은 대응 + 선언하지 않은 krex 클래스
    "KrexError": "upstream_error", "KrexPartialParseError": "parse",
    "UpstreamBlocked": "upstream_blocked",
    "KrexQuotaExceededError": "quota", "KrexNotFoundError": "upstream_empty",
    "KrexBadRequestError": "invalid_request", "KrexMissingParameterError": "invalid_request",
    "KrexInvalidParameterError": "invalid_request", "KrexAuthError": "auth",
    "KrexConfigError": "config", "KrexParseError": "parse", "KrexTimeoutError": "timeout",
    "KrexNetworkError": "network", "KrexConnectionError": "network",
    "KrexServerError": "upstream_error", "KrexServiceUnavailableError": "upstream_error",
}

def weather_legacy_cause(signature: str) -> str | None:
    name, _, kind = signature.partition(":")
    if name.endswith("SchemaDriftError") or kind == "schema_drift":
        return "schema_drift"
    if name in LEGACY_CLASS:
        return LEGACY_CLASS[name]
    # failure_kind는 판정기와 같은 표로 읽는다(손으로 쓴 부분 표를 두지 않는다)
    return WEATHER_CAUSES_BASE.kind_labels.get(kind) or DEFAULT_KIND_LABELS.get(kind)

WEATHER_CAUSES = WEATHER_CAUSES_BASE.extend(legacy_prefix=weather_legacy_cause)
```

(`WEATHER_CAUSES_BASE`는 §7.1의 선언, 시험의 정본은 대응 시험의 같은 이름.) 이러면 옛 경보 `cause=~".*SchemaDriftError.*"`가 맞던 행은 새 경보 `cause="schema_drift"`도 맞고(시험 고정), 대부분의 실패 중 pair는 cause가 배포 때 한 번만 바뀐다(`ForestParseError:envelope` → `parse`). 예외: 옛 서명에 없던 HTTP 상태가 새 라벨을 정하는 경우(예: khoa `…:rate_limit` + 429 → 옛 행 `quota`, 새 run `rate_limited`; `…:server` + 500 → `upstream_error`, `http_5xx`)와 옛 서명에 원인 정보가 없는 경우(`CredentialError:credential_missing` 등 → `unclassified`)는 다음 run에서 한 번 더 바뀐다(pair당 `SyncFailed` 재알림 최대 1회, 형식 변경 경보 연속성에는 영향 없음). 48시간 창이 지나면 `legacy_prefix`를 지워도 된다.

### 7.3 형식 변경 판정의 차이

새 `schema_drift`는 `provider_errors.find_schema_drift`를 따른다. 옛 경보 정규식(바깥 예외 클래스 이름에 `SchemaDriftError`)과 다른 점:

- `__context__`·ExceptionGroup 하위·`result_code="SCHEMA_DRIFT"`도 본다 — 형식 변경을 처리하다 난 다른 예외도 `schema_drift`다(옛 규칙은 놓쳤다).
- `retryable is True`인 `*SchemaDriftError`는 형식 변경이 아니다.
- 바깥 예외가 취소면 `canceled`, 사슬 어디든 한도 소진이 있으면 `quota`가 먼저다.
- 클래스 이름은 예외 자신의 이름만 본다(Weather `is_schema_drift`는 MRO를 본다). Weather 원천 lib의 형식 변경 클래스는 모두 이름이 `SchemaDriftError`로 끝난다.

### 7.4 절차

1. common 고정을 이 모듈이 든 릴리스(Python 1.8.1 이상)로 올린다.
2. `kortravelweather/sync_catalog.py`(이름은 앱이 정한다)에 앱 데이터만 남긴다: provider 상수, `SCHEDULED_DATASETS` 표(`ScheduledDataset`는 common에서 import), `SKIP_*`·`SKIP_REASONS`, `FIRST_RUN_WINDOW_HOURS`, `WEATHER_CAUSES`와 `weather_legacy_cause`(§7.1·7.2).
3. 호출부를 위 표대로 바꾼다: `regional_sources._failed_run_error`, `metrics.sync_failing_exposition`(help 문구 "failure signature" → "failure cause label")·`sync_freshness_exposition`, `repository.sync_state_snapshot`, `ops_query`, API `app.py`, Dagster `definitions.py`. `sync_failure.py`·`sync_freshness.py`를 지운다.
4. 시험: `tests/test_sync_failure.py`(서명 기대값 → 라벨), `tests/test_sync_freshness.py`(import 경로, `skipping_reason` 인자), Dagster `test_sync_freshness_catalog.py`(표의 새 위치. cron 시각대가 있으므로 croniter 계산은 그대로 둔다 — `from_cron`은 시각대를 받지 않는다), promtool `tests/prometheus/alerts_test.yml`(`cause="ForestSchemaDriftError:schema_drift"`·`ForestParseError:envelope` 기대값 → `schema_drift`·`parse`).
5. 경보: `deploy/prometheus/alerts.yml`의 `KorTravelWeatherProviderSchemaDrift` 둘째 갈래 `cause=~".*SchemaDriftError.*"` → `cause="schema_drift"`, 주석(37~39행 원인 서명 설명, 126행 표 정본 위치) 갱신. 같은 배포에 넣는다.
6. 문서: `docs/architecture/observability.md`·`provider-contract.md`의 원인 서명 설명과 `sync_freshness` 경로.

Weather가 지금 내는 값과 다른 것은 cause 라벨 값(한 번 바뀜)과 §7.3의 형식 변경 판정 범위뿐이다. 정지 판정·건너뜀·임계·운영 콘솔 상태는 Weather 원래 코드를 oracle로 둔 무작위 비교 시험에서 같은 입력에 같은 출력이다.
