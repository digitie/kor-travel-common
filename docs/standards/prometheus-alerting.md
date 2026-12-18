# Prometheus 경보 규칙 계약 (ADR-70)

이 문서는 [규칙 문서 색인](README.md)에 속한 앱 저장소의 Prometheus 경보 규칙 파일·시험·지표·발송 계약의 정본이다. 정본 지위: **확정 초안** — 확정 task [T-509](../tasks/T-509-prometheus-alerts-map-transport-concierge.md). 발송 경로(Alertmanager 없이 Manager가 읽어 Telegram으로 보냄)와 `severity` 의미는 Manager ADR-70과 `docs/plane-watchdog.md` §3.4가 정본이며 이 문서는 인용만 한다. 같은 계약을 이미 따르는 저장소는 weather(`deploy/prometheus/alerts.yml`)와 geo다.

경보 규칙 자체는 공용화하지 않는다(앱 지표·임계가 앱 데이터다). common이 주는 것은 계약, 규칙 파일 검사기, 지표 노출 대조 시험 helper, promtool 시험 harness, 수집 신선도 지표 조각이다. 아래 §6이 도구 목록이다.

## 1. 경로와 소유

| ID | 규칙 | 수준 |
|---|---|---|
| PA-1 | 규칙 **정본**은 앱 저장소 `deploy/prometheus/alerts.yml` 하나, 규칙 시험은 `tests/prometheus/alerts_test.yml`이다(`rule_files: [/etc/prometheus/alerts.yml]`). 시험 파일이 없으면 검사기가 실패한다 | MUST |
| PA-2 | 중앙 Prometheus(n150)가 읽는 **사본**은 Manager `config/prometheus/rules/<repo>.yml`이고 머리에 `# source: <repo>@<40자 sha> deploy/prometheus/alerts.yml`이 있다. sha는 **운영에 배포된** commit이다 — 배포되지 않은 지표를 고르는 규칙은 아무것도 고르지 않거나 거짓으로 운다. 사본은 손으로 고치지 않는다 | MUST |
| PA-3 | 규칙 이름은 앱 접두로 시작한다(weather `KorTravelWeather…`, geo `GeoUi…`, 새 앱 `KorTravel<App>…`). 접두는 검사기 설정 `alert_prefix`가 정본이다 | MUST |
| PA-4 | 규칙이 고르는 `job`은 Manager registry가 파생하는 job 이름이다(`config/docker-targets.yml` → `services/prometheus_targets.py`). Manager `test_every_job_a_rule_selects_is_a_derived_job`이 대조하고, 앱 쪽 검사기는 설정 `jobs` 목록과 대조한다. `up`을 쓰는 규칙은 반드시 `job`을 고른다 | MUST |
| PA-5 | 수집 인증은 **Bearer 하나**다(Manager가 `metrics_bearer_secret` → compose secret → `authorization.credentials_file`로 만든다). 임의 header(`X-API-Key`·관리 토큰·역할 header)는 실을 수 없다. 앱 `/metrics`는 지표 전용 토큰(32자 이상, 없으면 fail-closed)만 받는다 — common `web.metrics_auth.bearer_metrics_dependency` | MUST |

## 2. 심각도와 문구

| ID | 규칙 | 수준 |
|---|---|---|
| PA-6 | `labels.severity`는 `warning` 또는 `critical`이다. **critical = 지금 사람이 봐야 해서 Telegram으로 바로**, **warning = 매일 요약**(Manager `critical_severities: [critical]`). 같은 대상에 심각도가 둘이면 높은 쪽만 남는다 | MUST |
| PA-7 | 앱이 `severity`를 스스로 정한다. Manager `critical_alertnames`(Manager 쪽 승격)에 앱 규칙 이름을 더하는 방식은 저장소 사이 결합이라 쓰지 않는다(예외: 이미 있는 weather 두 규칙) | MUST |
| PA-8 | 모든 규칙에 `annotations.summary`·`annotations.description`이 비어 있지 않게 있다. Manager Telegram **제목은 `경보 이름: summary`**, **본문은 `description`(600자)** 이다 — 둘 다 없으면 이름만 간다. `description`의 `{{ $labels.x }}`는 `expr`가 그 라벨을 남길 때만 쓴다(집계 `sum(...)`은 `by`에 없는 라벨을 지운다) | MUST |
| PA-9 | `for`·`keep_firing_for`는 Prometheus duration(`5m`, `1h30m`)이다. `keep_firing_for`는 Prometheus 2.42 이상이다(Manager 이미지가 2.53.1). scrape 하나가 빠져도(재시작·조회 5초 timeout) 풀렸다 다시 울리지 않게 **계산 gauge 규칙에는 `keep_firing_for: 15m`** 을 둔다 | MUST |
| PA-10 | 규칙은 **Dagster run 실패·연속 실패를 다시 세지 않는다**. run 실패는 이미 앱 Telegram(공용 `ops.alert_delivery`)과 Manager plane watchdog(`location_tick_stall`·`schedule_no_success`·`tick_failures`·`consecutive_failures`·`launch_failure_*`)가 맡는다. Prometheus 규칙은 이 둘이 못 보는 것 — HTTP 표면, DB pool, 수집 대상 다운, run이 성공해도 데이터가 낡는 것, 닫힌 코드의 비밀 키 문제, AC-17 역할 형식 — 만 맡는다 | MUST |

## 3. 지표와 규칙의 모양

### 3.1 첫 사건을 잃지 않는다(pre-init)

`increase()`·`rate()`는 첫 sample이 1인 새 시계열을 "증가 없음"으로 읽는다. 사건이 일어날 때 처음 만들어지는 counter child는 **첫 사건에 경보가 울리지 않는다**(재시작 뒤 첫 사건도). 그래서:

| ID | 규칙 | 수준 |
|---|---|---|
| PA-11 | 닫힌 라벨 집합(값이 코드에 열거된) counter를 `increase()`·`rate()` 경보에 쓰면 **시작 시 모든 child를 0으로 만든다**(그 지표를 내보내는 **모든 프로세스**에서: API, 수집 worker). common `prometheus_http.initialize_closed_labels`. 시험은 `testing.prometheus.assert_counter_preinitialized`로 새 프로세스의 노출 텍스트에 child가 0으로 있음을 고정한다. weather `initialize_schema_drift`·`initialize_sync_values_skipped`가 선례다 | MUST |
| PA-12 | 열린 라벨(HTTP `route`)을 가진 **트래픽 counter**는 pre-init할 수 없다. 이때 첫 5xx는 rate에 잡히지 않는다는 것을 받아들이고, 규칙은 지속 조건(`for`)과 오류 수 하한(§3.2)으로 쓴다. 검사기는 `increase(X[…])`·`rate(X[…])`의 `*_total`을 설정 `preinitialized_counters` 또는 `traffic_counters`에 **선언**하게 한다 | MUST |

### 3.2 HTTP 5xx 규칙

| ID | 규칙 | 수준 |
|---|---|---|
| PA-13 | **비율 규칙은 세 조건의 `and on()`**이다: (1) 5xx 비율 > 0.05, (2) 요청률 하한(`rate > 0.05`/s — 저트래픽 오탐 방지), (3) **오류 수 하한** `increase(5xx[10m]) >= 5`(요청 둘 중 둘이 실패해도 page가 나가지 않게). `for: 10m`, `critical` | MUST |
| PA-14 | **건강 확인·scrape 경로를 분모·분자에서 뺀다**(`/health`·`/metrics`·`/v1/ops/live` 등). 앱 계측이 `/metrics`를 직접 세면 15초 scrape(0.067 rps)가 분모에 들어가 하한이 항상 만족되고 비율이 묽어진다 — 계측에서 빼는 것이 먼저, 규칙의 제외는 이중 안전이다. 표면(surface)·경로 라벨이 있으면 그것으로 제외한다 | MUST |
| PA-15 | 부하 차단(load shedding) 503(map `POOL_BUSY`)도 5xx다 — 규칙이 이것을 "5xx 비율"로 센다는 것을 `description`에 적는다 | SHOULD |
| PA-16 | "5xx가 있다" 경보는 weather형 `sum(rate(…{5xx}[5m])) > 0` + `for: 10m`, `warning`이다. 경계에 약한 `increase(…[15m]) > 0` + `for: 15m`을 쓰지 않는다 | SHOULD |

### 3.3 계산 gauge와 "상태 불명" 짝

scrape 때 DB에서 계산하는 gauge(수집 신선도·실패 상태)는 **그 읽기가 실패하면 gauge가 통째로 사라져** 그 gauge를 보는 규칙이 조용해진다.

| ID | 규칙 | 수준 |
|---|---|---|
| PA-17 | 계산 gauge 규칙에는 **상태 불명 짝**(`absent(<{prefix}_sync_state_pairs>)` 또는 같은 읽기로 함께 나오는 지표, `for: 30m`)과 `ktw_metrics_errors_total{operation}` 같은 오류 counter(원인 표시)가 있다. weather `KorTravelWeatherSyncStateUnknown`이 선례다. 검사기가 설정 `computed_gauges`로 짝을 요구한다 | MUST |
| PA-18 | 신선도는 **scrape 때 계산해서 낸다**. `gauge_refresh_loop`처럼 값을 보존하는 갱신 루프는 갱신이 멈춰도 마지막 값을 계속 내므로 "나이" gauge가 오르지 않는다 — 갱신 루프를 쓸 수밖에 없으면 **절대 시각**(`…_timestamp_seconds`)과 임계를 내고 규칙에서 `time() - ts`를 계산한다 | MUST |
| PA-19 | 시각 gauge의 기본값 0을 "아주 오래됨"으로 읽지 않는다(`run_metrics_lifespan(enabled=False)`에서 0). `and on() ts > 0` 조건을 둔다 | MUST |
| PA-20 | gauge가 **아직 배포되지 않았으면** 그것을 고르는 규칙(특히 `absent()`)을 넣지 않는다 — 거짓 경보. 규칙은 지표 배포 뒤에, 사본 sha는 배포된 commit이다 | MUST |
| PA-21 | 빈 벡터가 "정상"인 `sum(...) == 0`류는 값이 없을 때 **영원히 울리지 않는다**. 0이 의미 있는 비교는 `(sum(...) or vector(0)) == 0`로 쓴다(concierge `QueueStuck` 선례) | MUST |

### 3.4 수집 대상 다운

| ID | 규칙 | 수준 |
|---|---|---|
| PA-22 | `<App>ScrapeDown`은 `up{job="…"} == 0`, `for: 5m`이며, 호스트가 통째로 내려가면 앱마다 하나씩 울리는 폭풍을 막으려 **`unless on(host) up{job="kor-travel-node-exporter"} == 0`** 을 붙인다. 파생 job의 대상은 `host` 라벨을 가진다(Manager `prometheus_targets`). 호스트 다운은 Manager 호스트 경보가 말한다. 이 경보가 울리면 같은 앱의 다른 경보는 모두 침묵한다 — `description`에 적는다 | MUST |
| PA-23 | ScrapeDown은 `severity: critical`을 앱이 직접 라벨로 둔다(PA-7). 수집 job이 막 생긴 직후 첫 `up` 실측(1)을 배포 기준으로 기록한다 | MUST |

### 3.5 라벨과 닫힌 코드

| ID | 규칙 | 수준 |
|---|---|---|
| PA-24 | `by (…)`·`on (…)`은 **닫힌 라벨 목록**에서만 고른다(`job`·`instance`·`host`·`provider`·`dataset`·`cause`·`code`·`reason`·`source`·`kind`·`state`·`operation`·`outcome`·`issue`·`sink`·`surface`·`status_class`·`job_type`). 앱이 더하는 라벨은 설정 `by_labels`에 선언한다. `route`·`path`·사용자 값은 경보 라벨이 되지 않는다(경보마다 따로 울린다) | MUST |
| PA-25 | 비밀 복호화·키 누락은 **상태 gauge**다: `{prefix}_secret_unreadable{code}`가 읽지 못하는 동안 1, 아니면 0. `code`는 닫힌 어휘 `kortravelcommon.secrets.SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED`다. API 프로세스의 counter는 Dagster 프로세스의 실패를 못 보고, 읽을 수 없는 상태가 이어져도 15분 뒤 풀리므로 쓰지 않는다. 두 child는 시작 시 0으로 만든다 | MUST |
| PA-26 | AC-17 역할 형식 오류 경보는 T-225(common PR #268)의 `increase(<prefix>_admin_roles_issues_total[1h]) > 0`(`for` 없음, `warning`)이고 다섯 issue 값을 pre-init한다(PA-11) | SHOULD |

## 4. 시험

| ID | 규칙 | 수준 |
|---|---|---|
| PA-27 | `promtool check rules`와 **`promtool test rules`는 필수**다("가능하면"이 아니다). 이미지는 운영 Manager의 `PROMETHEUS_IMAGE`(2026-12-18 `prom/prometheus:v2.53.1`)와 같아야 한다 — weather CI가 `v3.5.0`을 쓰는 것은 운영과 다른 평가기를 시험하는 것이라 정렬 대상이다. common 상수는 `testing.prometheus.PROMTOOL_IMAGE`다. Manager 이미지가 오르면 이 상수·재사용 workflow 기본값·앱 CI를 함께 올린다(검사: `tests/test_prometheus_rules_lint.py`가 helper↔workflow를 대조) | MUST |
| PA-28 | 규칙 시험(`alerts_test.yml`)은 규칙마다 **울림**, **임계 경계에서 안 울림**, **`for` 동안 pending**, `keep_firing_for` 꼬리, 상태 불명 짝, 하한(요청률·오류 수)에서 안 울림, **첫 사건**(pre-init된 counter가 0 → 1로 가는 경우)을 담는다. 규칙 이름마다 `alertname:` 시험이 있어야 검사기가 통과한다 | MUST |
| PA-29 | 규칙이 고르는 지표 이름과 `le="…"` 리터럴은 앱이 **실제로 렌더링한** `/metrics` 텍스트에 있어야 한다 — `testing.prometheus.assert_rules_metrics_exposed(rules_path, exposition_text)`를 앱 시험에서 호출한다(지표 이름 바꿈·histogram 버킷 경계 바뀜이 규칙을 조용히 죽이는 것을 막는다) | MUST |
| PA-30 | 수집 신선도·실패 상태 지표는 [kortravelcommon.sync_freshness_metrics](../architecture/failure-cause-labels.md)(weather 노출 형식과 바이트 동일)로 낸다. 앱별로 다시 쓰지 않는다 | SHOULD |

## 5. 앱별 인계

앱 쪽 일은 [T-509](../tasks/T-509-prometheus-alerts-map-transport-concierge.md)의 인계 절(concierge → Map → transport, Manager)이 정본이다. 이 문서에는 앱 사실을 두지 않는다.

## 6. 도구

| 도구 | 위치 | 하는 일 |
|---|---|---|
| 규칙 검사기 | `tools/prometheus_rules_lint.py` + 재사용 workflow `.github/workflows/prometheus-rules-check.yml` | PA-1·3·4·6·8·9·12·17·21·22·24·27의 정적 부분. 표준 라이브러리만 쓴다. 이어서 같은 workflow가 운영 이미지로 `promtool check rules`·`test rules`를 실행한다 |
| 지표 노출 시험 | `kortravelcommon.testing.prometheus` | `assert_rules_metrics_exposed`·`assert_counter_preinitialized`·`PROMTOOL_IMAGE` |
| promtool harness | 같은 모듈 `run_promtool_check`·`run_promtool_test` | 앱의 pytest에서 docker로 운영 이미지 promtool을 부른다. docker·이미지가 없으면 skip |
| 신선도 지표 | `kortravelcommon.sync_freshness_metrics` | 수집 정지·실패 상태 gauge 노출(weather 바이트 동일) |
| pre-init·상태 분류 | `kortravelcommon.prometheus_http.initialize_closed_labels`·`status_class` | PA-11, 5xx 분류 |
| 지표 Bearer | `kortravelcommon.web.metrics_auth.bearer_metrics_dependency`(extra `web`) | PA-5 |

검사 대상이 아닌 것(문서만): 표준 `ScrapeDown`·5xx 규칙의 **생성기**는 두지 않는다. 규칙 문구·임계는 앱이 정하는 데이터이고 생성물은 사본(PA-2)과 diff 규율을 어렵게 한다. 소유자가 원하면 [T-509](../tasks/T-509-prometheus-alerts-map-transport-concierge.md) §보류에서 다시 평가한다.
