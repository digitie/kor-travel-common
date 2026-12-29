# T-509 Map·transport·concierge Prometheus 경보 — common 공용 도구와 앱별 인계 — 완료 (2026-12-30, PR #372)

- 상태: DONE
- 우선순위: P2
- Gate: 문서 검증·독립 리뷰·Common 단위 시험·재사용 workflow, 앱별 promtool·실제 수집 확인·Manager 사본 검증
- 선행: 없음
- 외부 선행: 앱 배포 및 수집 승인, Manager의 단계별 활성화·배포 SHA 사본 반입

## 목표

앱은 지표·경보 정본과 임계를 소유하고 Manager가 중앙 수집과 규칙 평가를 맡는다. Common은 [경보 계약](../standards/prometheus-alerting.md)과 공용 도구를 제공한다. 처음 조사한 상태와 12월 30일 운영 확인 결과를 나누어 기록한다.

## 초기 진행 상황 (Common #286 검토 기준)

일곱 저장소 모두 경보 정본·시험과 공용 workflow 호출이 있다. 정본은 각 저장소의 `deploy/prometheus/alerts.yml`이며 Pinvi만 `infra/prometheus/alerts.yml`이다. 아래 커밋은 검사 대상이며 실제 배포 SHA는 별도로 확인해야 한다.

| 앱 | 검토 커밋 | 규칙 수 | 소스에서 확인한 내용 |
|---|---|---:|---|
| Concierge | `9b538eb6` | 6 | 상태 확인·수집 요청 계측 제외, 갱신 정체·대기열·저장 키 경보. Manager 수집 비활성 |
| Map | `2b750abc` | 7 | Bearer, 풀 대기·초과·계열 누락 경보. Manager 수집 비활성 |
| Transport | `0d9bb202` | 8 | 전용 Bearer, 유가 신선도·저장 키 상태와 조회 불명 경보. Manager 수집 비활성 |
| Geo | `f84f1564` | 4 | UI 및 API 수집 장애와 API 오류 경보. 기존 중앙 사본 있음 |
| Weather | `dc3b845a` | 15 | API·수집기 job 분리, 공용 신선도 노출. 기존 중앙 사본 있음 |
| Pinvi | `e3b02138` | 3 | 역할 형식·API 수집 장애·오류 경보. 중앙 사본 없음 |
| Manager | `f0f752c6` | 6 | 노드·수집 대상 누락·Docker·수집 정체 경보. 자체 중앙 사본 없음 |

- 검증: 위 49개 규칙과 일곱 시험 파일에 promtool 2.53.1의 `check rules`와 `test rules` 모두 통과했다. 컨테이너의 정본 경로만 로컬 메모리 파일로 연결했다. 원격 CI·운영 수집은 NOT_RUN(오프라인 검토).
- Common #286 추가분은 수동 텍스트 라벨 이스케이프, 기본·전용 레지스트리 응답, 단일 Bearer 비교, 선택 신선도 묶음의 실패 격리와 경보 시험 연속 실행이다. 기존 의존성도 중복 인증 헤더를 거부한다. 새 함수의 앱 전환은 별도 인계다. 풀 관측은 기존 `read_pool_status`를 유지하며 관측 실패·음수 처리와 신선도 기준은 앱에 둔다.
- Manager의 `config/docker-targets.yml`에는 세 신규 대상이 `metrics_enabled: false`로 등록됐다. `services/prometheus_stage.py`의 `enable_scrape`로 승인한 앱만 한 곳씩 활성화한다. 먼저 Concierge 접근 정책, Map C6c 설정과 전용 토큰, Transport의 기존 backend 환경 보존 및 전용 토큰을 각각 확인한다. Transport는 설정 파일을 바꿔도 기존 실행 환경이 보존될 수 있다.
- 다음 단계는 실제 인증 성공·거절과 수집기에서 연속 `up == 1` 및 필수 계열 확인이다. 이후 `rule_copy`로 실제 배포 SHA의 정본만 반입한다. Geo·Weather도 기존 사본의 SHA와 본문을 다시 대조한다. 중앙 설정·규칙 검사와 반영 뒤 평가 오류 및 알림 경로까지 확인한다. 현재 소스만으로 운영 활성화나 최신 사본 일치를 확정할 수 없다.

## 최초 설계와 인계 기록

이하 본문에서 ‘오늘’, ‘이 PR’, 미구현 표기와 YAML 예시는 #269 당시의 조사·제안이다. 현재 규칙을 복사할 때는 위 표의 앱별 정본 경로와 실제 배포 커밋을 사용한다.

## 고정 사실(2026-12-18, Manager `origin/main` 98327187 = #730)

- **경보 경로**: Alertmanager 없음. Manager `config/plane-watchdog.yml` `prometheus_alerts`가 firing 경보를 읽어 `severity: critical`(`critical_severities`)이거나 이름이 `critical_alertnames`면 **바로**, 나머지는 **매일 요약**으로 Telegram에 보낸다(Manager `docs/plane-watchdog.md` §3.4). **제목은 `경보 이름: summary`, 본문은 `description`(600자)** 이라 규칙마다 두 annotation이 필수다. severity는 곧 "바로 vs 요약"이다.
- **규칙 사본 둘**: `config/prometheus/rules/kor-travel-weather.yml`, `config/prometheus/rules/kor-travel-geo.yml`(머리 `# source: <repo>@<sha> deploy/prometheus/alerts.yml`). Manager `backend/tests/test_prometheus_rules.py`가 규칙의 `job`을 파생 job과, 사본 머리를 `<repo>.yml` 이름과 대조한다. Manager `critical_alertnames`는 `[KorTravelWeatherScrapeDown, KorTravelWeatherSyncStateUnknown]`뿐이다 — geo `GeoUiScrapeDown`은 거기 없다(앱이 `severity`를 스스로 정하는 선례, PA-7).
- **promtool 이미지**: Manager `PROMETHEUS_IMAGE=prom/prometheus:v2.53.1`(compose 기본값·CI가 같은 이미지로 `check config`). weather CI는 `v3.5.0`을 쓴다 — 운영과 다른 평가기다(PA-27).
- **수집 job은 손으로 쓰지 않는다**: `config/docker-targets.yml` 컨테이너의 `metrics_path`(+`metrics_port`·`metrics_job`·`metrics_bearer_secret`·`metrics_interval`)에서 `services/prometheus_targets.py`가 파생한다. 인증은 **Bearer 하나**(`metrics_bearer_secret` → compose secret → `authorization.credentials_file`). 모든 대상에 `labels: {host: <호스트>}`가 붙는다. Prometheus는 host network로 n150에서 돌며 n150 대상은 `127.0.0.1:<port>`, odroid 대상은 `<odroid 주소>:<port>`다.
- **오늘 job**: `kor-travel-docker-manager`(두 호스트), `kor-travel-geo-api`·`kor-travel-geo-ui`(odroid), `pinvi-api`(n150), `prometheus`, `cadvisor`·`kor-travel-node-exporter`(두 호스트), `kor-travel-weather-api`(Bearer)·`kor-travel-weather-dagster`(odroid). **Map·transport·concierge job은 없다.**
- **Dagster 실패는 이미 두 경로가 있다**(PA-10): (1) 앱 안 Telegram(공용 `ops.alert_delivery`), (2) Manager plane watchdog(`location_tick_stall`·`schedule_no_success`·`tick_failures` critical, `consecutive_failures` warning, `launch_failure_*` critical, transport `analytics_refresh_lag`). Prometheus 규칙으로 run 실패를 다시 만들지 않는다. Prometheus는 이 둘이 못 보는 것 — HTTP 표면, DB pool, 수집 대상 자체의 다운, run이 성공해도 데이터가 낡는 것, API 경로의 비밀 키 문제, AC-17 역할 형식 — 만 맡는다.
- **PinVi**도 같은 처지다: job `pinvi-api`는 있지만 규칙 사본·정본이 `origin/main`에 없다(PinVi #919 진행). 범위 밖이고 같은 계약을 따른다.

## common 산출물

이 PR(#269)이 A~E·G를 구현한다. F는 보류다. 앱 PR이 이 중 무엇을 쓰는지는 §앱별 인계에 적었다.

| ID | 산출물 | 위치 | 상태 | 쓰는 앱 |
|---|---|---|---|---|
| A | 규칙 파일 검사기 + 재사용 workflow | `tools/prometheus_rules_lint.py`, `.github/workflows/prometheus-rules-check.yml`, 시험 `tests/test_prometheus_rules_lint.py`, fixture `tests/fixtures/prometheus/` | 구현 | 셋 모두, 이어서 weather·geo 소급 |
| B | 지표 노출·pre-init 대조 시험 helper | `kortravelcommon.testing.prometheus` — `assert_rules_metrics_exposed`·`assert_counter_preinitialized` | 구현 | 셋 모두 |
| C | promtool harness(운영 이미지 고정, 없으면 skip) | 같은 모듈 `PROMTOOL_IMAGE`·`run_promtool_check`·`run_promtool_test` | 구현 | 셋 모두(앱 pytest) |
| D | 수집 신선도·실패 상태 노출 조각 | `kortravelcommon.sync_freshness_metrics` — weather `ktw_`와 **바이트 동일**한 노출 + 접두 인자 | 구현 | Map·transport(P2), weather 교체 |
| E | 지표 Bearer 의존성(P2) | `kortravelcommon.web.metrics_auth.bearer_metrics_dependency`(extra `web`) | 구현 | transport(필수), Map·concierge(선택) |
| G | pre-init·5xx 분류 | `kortravelcommon.prometheus_http.initialize_closed_labels`·`status_class` | 구현 | 셋 모두 |
| F | 표준 `ScrapeDown`·5xx 규칙 **생성기**(P3) | — | **보류** — 소유자가 코드 생성을 원하는지 먼저 정한다. 규칙 문구·임계는 앱 데이터이고 생성물은 사본(PA-2) diff 규율을 어렵게 한다. 앱 인계의 규칙 조각을 복사해 시작하는 것으로 충분하다 | — |

첫 판의 (가) `kortravelcommon.secrets` Prometheus hook은 **공통 산출물에서 뺐다**: 앱당 약 다섯 줄이고, 상태 gauge(PA-25)는 앱이 자기 설정 상태 조회에서 계산한다(리뷰 기록 R2-6). (나)는 D, (다) 규칙 조각·시험 템플릿은 이 문서와 A의 fixture다.

배포 단위: Python 1.9.0 후보(추가형) — 버전·카탈로그·핀은 이 PR이 올리지 않는다(릴리스는 유지자 단계). 소비 문서는 [consumers §19](../architecture/consumers.md#19-prometheus-경보-도구-채택python-190-후보).

## 앱별 인계

세 앱의 일은 같은 4단계다(weather·geo 선례, Manager `docs/weather-alerting.md` §3~5): ① 수집 job → ② 지표 → ③ 앱 규칙 정본+시험 → ④ Manager 사본. 권고 순서는 **concierge → Map → transport**(앱 코드가 가장 적은 순)이다.

**순서의 근거를 고쳤다**: 첫 판은 "각 앱의 1단계는 2단계 PR(Map #1685·transport #422·concierge #346) 머지 뒤"라고 했으나 Map·concierge의 두 PR은 `/metrics` 코드·토큰을 바꾸지 않고(#1685 지표 코드 변경 없음, #346 `security.py` 불변), #422도 지표 코드를 건드리지 않는다. **선행이 아니다.** 실제로 새 인증 코드를 요구하는 앱은 transport뿐이다(Bearer 전용 토큰). 같은 이유로 세 앱의 1단계·3단계는 병렬로 시작할 수 있다. 단 ④는 사본 sha가 **배포된 commit**이어야 하므로 ②가 배포된 뒤다(PA-2·PA-20).

공통 사전 확인(앱마다, 착수 때 한 번): **미확인(NOT_VERIFIED)** 으로 남긴 값 — Map·transport `OPS_BRIDGE_ENABLED` 운영 값, transport `PROMETHEUS_METRICS_ENABLED` 운영 값, odroid 방화벽 상태, concierge 기본 CIDR이 Prometheus 출발 주소를 받는지, Map·concierge가 `workers=1`인지(`/metrics`가 multiprocess가 아니므로 worker가 둘 이상이면 scrape마다 다른 worker 값이 나온다). 확인한 값은 앱 PR evidence에 적는다.

### H-C. concierge(kor-travel-concierge, n150) — 작업량 S~M

| 항목 | `origin/main`(23bd567) | #346 머지 뒤 |
|---|---|---|
| ① 지표 경로·인증 | API `GET /metrics`(`backend/main.py`, 기본 registry), `PROMETHEUS_METRICS_ENABLED=true` 기본. `require_prometheus_access`(`backend/ktc/core/security.py`): `PROMETHEUS_METRICS_API_KEY`가 있으면 `X-API-Key` 일치, 없으면 `X-Forwarded-For`·`X-Real-IP`가 있을 때 403, peer가 `PROMETHEUS_METRICS_ALLOWED_CIDRS`(기본 loopback·사설 대역) 안. 컨테이너 8000 → 호스트 `12601`(`network_mode: host`, docker-proxy 아님 — 출발 주소 판정은 같다). mcp·code-server·frontend·legacy scheduler에는 경로 없음 | 같음 |
| ① 지표 계열 | `ktc_` 접두(기본 수집기 제거): `ktc_http_requests_total{method,path,status}`, `ktc_http_request_duration_seconds`, `ktc_run_actions_total`, `ktc_crawl_runs{job_type,state}`(**DB에서 30초마다 `clear()` 후 0이 아닌 상태만 씀 — 0인 state series가 없다**, 나이 조건 없이 전 행을 센다), `ktc_crawl_run_errors{job_type,kind}`, `ktc_geocode_provider_errors_total{provider,kind}`, `ktc_crawl_run_metrics_refresh_success`, `ktc_crawl_run_metrics_refresh_last_success_timestamp_seconds`(**기본 0**), `ktc_ops_telemetry_records_total{sink,outcome}`. geocode·ops telemetry counter는 Dagster run 프로세스에서 올라 API `/metrics`에 안 보일 수 있다. 없는 것: DB pool, LLM 오류·지연·quota, 신선도, 비밀 복호화, AC-17 | 같음(`secrets` 모듈 채택·503 handler 추가) |
| ① **자기 계측** | **`/metrics`와 `/health`도 `ktc_http_requests_total`에 센다**(`main.py` `collect_http_metrics`는 설정만 보고 경로를 거르지 않는다). map·transport와 다르다 — 15초 scrape(0.067 rps)가 분모에 들어가 요율 하한 0.05 rps가 항상 충족되고 5xx 비율이 묽어진다 | 같음 |
| ② 수집 상태 | job 없음 | 같음 |
| ② Manager가 할 일 | registry `kor-travel-concierge-api`에 `metrics_path: /metrics` 한 줄 → job `kor-travel-concierge-api`, target `127.0.0.1:12601`, `host: n150`. 기본 CIDR이 Prometheus를 받는지 `up` 실측. API 키를 쓰려면 `X-API-Key`를 파생기가 못 보내므로 concierge가 Bearer를 받게(E) 바꾸고 `metrics_bearer_secret`으로 | 같음 |
| ③ 기존 비-Prometheus 경보 | `backend/ktc/api/ops.py` — 공용 `ops.alert_delivery`로 Dagster run 실패 Telegram(`KTC_OPS_DAGSTER_BRIDGE_ENABLED` 운영 기본 **true**), plane watchdog가 concierge location을 본다 | 같음. 새 `SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED` 503 handler·기동 경고는 로그·응답뿐 |
| ④ 공용 모듈 | `prometheus_http`·`ops.alert_delivery` | 핀 `ca529b50`, `secrets`·`provider_errors` 등 추가. `sync_freshness`·`failure_cause` 미채택 |

**앱 PR 몫(지표)**:

1. `collect_http_metrics`가 `/metrics`·`/health`를 세지 않게 한다(PA-14). 규칙의 `path!~` 제외는 이중 안전이다.
2. 상태 gauge `ktc_secret_unreadable{code}`(PA-25): 설정 상태 조회와 같은 읽기로 scrape 때 계산한다(1=읽지 못함). 두 `code`(`SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED`)를 시작 시 0으로 만든다(`initialize_closed_labels`). **counter가 아니다** — API 프로세스 counter는 Dagster 프로세스의 실패를 못 보고, 읽지 못하는 상태가 이어져도 15분 뒤 풀린다.
3. (P2) 가장 오래된 pending run의 나이 gauge — `ktc_crawl_runs`가 나이 조건 없이 세므로 `QueueStuck`은 "pending이 있고 running이 없다"까지만 말한다.

**규칙 정본** `deploy/prometheus/alerts.yml`(job `kor-travel-concierge-api`, 접두 `KorTravelConcierge`):

```yaml
groups:
  - name: kor-travel-concierge
    rules:
      - alert: KorTravelConciergeScrapeDown
        expr: |
          up{job="kor-travel-concierge-api"} == 0
          unless on(host) up{job="kor-travel-node-exporter"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Concierge API metrics scrape target is down"
          description: "{{ $labels.job }} on {{ $labels.host }} has not been scraped for 5 minutes (API down, network, or metrics access refused). Every other concierge alert is silent while this fires."

      # 5xx 비율. 세 조건: 비율 > 5%, 요청률 > 0.05/s, 10분 오류 5건 이상(PA-13). /health·/metrics 제외(PA-14).
      - alert: KorTravelConciergeApi5xxRatio
        expr: |
          (
            sum(rate(ktc_http_requests_total{path!~"/health|/metrics",status=~"5.."}[5m]))
            / sum(rate(ktc_http_requests_total{path!~"/health|/metrics"}[5m]))
          ) > 0.05
          and on()
          sum(rate(ktc_http_requests_total{path!~"/health|/metrics"}[5m])) > 0.05
          and on()
          sum(increase(ktc_http_requests_total{path!~"/health|/metrics",status=~"5.."}[10m])) >= 5
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Concierge API is returning many server errors"
          description: "More than 5% of non-health requests ended 5xx over 5 minutes, with at least 5 errors in 10 minutes."

      - alert: KorTravelConciergeApi5xxPresent
        expr: |
          sum(rate(ktc_http_requests_total{path!~"/health|/metrics",status=~"5.."}[5m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Concierge API has been returning server errors"
          description: "5xx responses have been observed for at least 10 minutes."

      # 작업 DB 지표 갱신 정지(API→DB 연결 문제의 대리 신호). 시각 gauge 기본값 0은 갱신 꺼짐이라 제외한다(PA-19).
      - alert: KorTravelConciergeRunMetricsStale
        expr: |
          (time() - ktc_crawl_run_metrics_refresh_last_success_timestamp_seconds > 300)
          and on()
          (ktc_crawl_run_metrics_refresh_last_success_timestamp_seconds > 0)
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Concierge crawl run metrics have not refreshed"
          description: "The API has not refreshed ktc_crawl_runs from the database for over 5 minutes (database unreachable or refresh loop stuck). 5xx responses, if any, are reported by KorTravelConciergeApi5xxRatio."

      # 대기열 정체: pending은 있는데 running이 30분째 없다. ktc_crawl_runs는 비어 있는 state series를 쓰지 않으므로
      # `sum(...) == 0`은 빈 벡터라 영원히 울리지 않는다 — `or vector(0)`(PA-21). run 실패는 Telegram이 본다(PA-10).
      - alert: KorTravelConciergeQueueStuck
        expr: |
          (sum(ktc_crawl_runs{state="pending"}) or vector(0)) > 0
          and on()
          (sum(ktc_crawl_runs{state="running"}) or vector(0)) == 0
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Concierge has pending crawl runs but none running"
          description: "Pending crawl runs exist and no run has been claimed for 30 minutes (claim path stopped). The gauge counts every pending row with no age filter, so an old stuck row also fires this."

      - alert: KorTravelConciergeSecretUnreadable
        expr: |
          max by (code) (ktc_secret_unreadable) == 1
        for: 5m
        keep_firing_for: 15m
        labels:
          severity: critical
        annotations:
          summary: "Concierge cannot read a stored provider secret"
          description: "Stored secrets are unreadable with code {{ $labels.code }} (SECRET_KEY_MISSING: encryption key not configured; SECRET_DECRYPT_FAILED: key list cannot decrypt a stored value). Provider calls that need the key fail until the key is restored."
```

**시험(필수, PA-27·28)**: `QueueStuck`(pending 있음·running series 없음 → 30분 뒤 firing — **빈 벡터 회귀를 고정**), `RunMetricsStale`(타임스탬프 0은 안 울림), 5xx 비율(요청 2건 중 2건 실패 → 안 울림, 100건 중 10건 → 울림), `SecretUnreadable` 0→1.
**P2**: 지연 p95(`histogram_quantile(0.95, sum by (le) (rate(ktc_http_request_duration_seconds_bucket{path!~"/health|/metrics"}[10m]))) > 3` for 15m, warning), LLM provider quota(DB 파생 gauge로 내야 보인다), `ktc_geocode_provider_errors_total`을 API에서 보이게 하거나 지우기, AC-17(아래). `ktc_crawl_run_errors`로 실패 run 경보를 만들지 않는다(Telegram 중복).

### H-M. Map(kor-travel-map, n150) — 작업량 **M~L**

| 항목 | `origin/main`(d64b5827) | #1685 머지 뒤 |
|---|---|---|
| ① 지표 경로·인증 | API `GET /metrics`(12701, `packages/kor-travel-map-api/src/kortravelmap/api/app.py`, OpenAPI 밖). `Authorization: Bearer <KOR_TRAVEL_MAP_API_METRICS_TOKEN>`(`auth.py` `require_metrics_token`, 상수 시간). 운영에서는 켜져 있으면 32자 이상 토큰 필수(없으면 기동 거부). admin UI·Dagster는 Prometheus 경로 없음 | 같음 |
| ① 지표 계열 | `kor_travel_map_http_requests_total`·`_http_request_duration_seconds`·`_http_response_size_bytes`(`method,path,surface,status_code`), `_http_requests_in_progress`, `_http_request_exceptions_total`, `_db_queries_total`·`_db_query_duration_seconds`, `_db_pool_wait_seconds`(버킷 0.0005~30, `le="1.0"`·`le="10.0"` 있음), `_db_pool_checked_out`·`_db_pool_overflow`(scrape 시 읽음), `_ops_records_dropped{sink}`(누적 gauge), 기본 process·GC. `surface`: `system`(health·version)·`admin`·`ops`·공개. 없는 것: pool timeout counter, 신선도, import·feature update 대기열, 비밀 복호화, AC-17 | 같음(지표 코드 변경 없음) |
| ① **pool 대기 상한** | **공개 읽기는 pool 대기를 `public_read_pool_wait_ms=2000`에서 끊고 503 `POOL_BUSY`로 답한다**(`db.py`·`app.py`). `pool_timeout`(30초)까지 기다리는 것은 admin·ops·쓰기뿐이다. 그래서 공개 표면의 pool 고갈은 **대기 분포의 10초 꼬리가 아니라 5xx(POOL_BUSY)와 1초 초과 대기**로 나타난다 | 같음 |
| ② 수집 상태 | job 없음. 더해 **Manager compose가 `KOR_TRAVEL_MAP_API_PROMETHEUS_METRICS_ENABLED: 'false'`를 literal로 고정**(C6c 계약 — 보류 중, 토큰을 C6c 보호 비밀로 들이는 계약 변경 PR·소유자 확인 필요) | 같음 |
| ② Manager가 할 일 | C6c literal 계약 변경 + 토큰 보호 비밀 전달 → registry `kor-travel-map-api`에 `metrics_path: /metrics`, `metrics_bearer_secret`(값 `kor-travel-map-metrics-token`) → job `kor-travel-map-api`, target `127.0.0.1:12701`, `host: n150`. 토큰 원천은 root `.env` 한 값 | 같음 |
| ③ 기존 비-Prometheus 경보 | API `ops_failures.py`가 공용 `ops.alert_delivery`로 Dagster run 실패 Telegram. 단 Manager compose 기본값이 `KOR_TRAVEL_MAP_API_OPS_BRIDGE_ENABLED=false`라 운영 활성 여부는 root `.env`에 달렸다 — **NOT_VERIFIED**. Dagster sensor(`feature_update_request_failure_sensor` 등)는 로그·red run뿐. plane watchdog가 Map location과 `map_valkey_state`를 본다 | 같음 |
| ④ 공용 모듈 | `ops.alert_delivery`·`prometheus_http` 채택. `sync_freshness`·`failure_cause` 미채택 | 핀 `ca529b50`(py 1.8.1). 둘은 여전히 미채택 |
| ⑤ AC-17 | 미채택 | **채택**(`useMapAdminRoles`·`AdminRolesNotice`). `onIssue`·지표 없음 |

**왜 M이 아니라 M~L인가**: Manager 쪽 C6c 런타임 격리 검사가 토큰을 세 곳에서 고정한다 — `c6c_deployment._MAP_METRICS_TOKEN_ENV`가 raw-secret 격리 목록에 있고, 고정 지문 fixture `tests/fixtures/pinned_runtime_own_fingerprint.json`, `test_docker_service_config.py`, 그리고 `test_bearer_jobs_read_a_prometheus_compose_secret`가 허용 집합을 `{"kor-travel-weather-api": …}` 하나로 고정한다. 토큰을 더하면 이 시험과 fixture가 함께 바뀐다. 게다가 literal `'false'`를 `true`로 바꾸는 것은 **소유자 결정**이다(운영에서 지표 endpoint를 켠다). 앱 코드는 P1에 충분하다.

**규칙 정본** `deploy/prometheus/alerts.yml`(job `kor-travel-map-api`, 접두 `KorTravelMap`):

```yaml
groups:
  - name: kor-travel-map
    rules:
      - alert: KorTravelMapApiScrapeDown
        expr: |
          up{job="kor-travel-map-api"} == 0
          unless on(host) up{job="kor-travel-node-exporter"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Map API metrics scrape target is down"
          description: "{{ $labels.job }} on {{ $labels.host }} has not been scraped for 5 minutes (API down, token mismatch 401, or network). Every other map alert is silent while this fires."

      # 5xx 비율(PA-13). `surface="system"`(health·version)을 뺀다. 공개 읽기의 503 POOL_BUSY(pool 대기 2초 초과 load shedding)도 5xx로 센다.
      - alert: KorTravelMapApi5xxRatio
        expr: |
          (
            sum(rate(kor_travel_map_http_requests_total{surface!="system",status_code=~"5.."}[5m]))
            / sum(rate(kor_travel_map_http_requests_total{surface!="system"}[5m]))
          ) > 0.05
          and on()
          sum(rate(kor_travel_map_http_requests_total{surface!="system"}[5m])) > 0.05
          and on()
          sum(increase(kor_travel_map_http_requests_total{surface!="system",status_code=~"5.."}[10m])) >= 5
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Map API is returning many server errors"
          description: "More than 5% of non-system requests ended 5xx over 5 minutes, with at least 5 errors in 10 minutes. 503 POOL_BUSY (public read pool wait over 2 seconds) counts here, so database pool exhaustion shows up as this alert."

      - alert: KorTravelMapApi5xxPresent
        expr: |
          sum(rate(kor_travel_map_http_requests_total{surface!="system",status_code=~"5.."}[5m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Map API has been returning server errors"
          description: "5xx responses have been observed for at least 10 minutes."

      # pool 대기 1초 초과 비율. 공개 읽기는 2초에서 POOL_BUSY로 끊으므로 공개 포화는 이 규칙과 5xx 비율이 말한다.
      - alert: KorTravelMapDbPoolWaitSlow
        expr: |
          (
            (
              sum(rate(kor_travel_map_db_pool_wait_seconds_count[5m]))
              - sum(rate(kor_travel_map_db_pool_wait_seconds_bucket{le="1.0"}[5m]))
            ) / clamp_min(sum(rate(kor_travel_map_db_pool_wait_seconds_count[5m])), 1e-9) > 0.01
          )
          and on()
          (
            sum(increase(kor_travel_map_db_pool_wait_seconds_count[10m]))
            - sum(increase(kor_travel_map_db_pool_wait_seconds_bucket{le="1.0"}[10m]))
          ) >= 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Map database pool checkouts are waiting over a second"
          description: "More than 1% of connection checkouts waited over 1 second (at least 5 in 10 minutes). Check long-running queries and kor_travel_map_db_pool_checked_out."

      # 10초 넘는 대기는 admin·ops·쓰기 경로에서만 생긴다(공개 읽기는 2초에서 끊는다). 공개 포화는 위 두 규칙이 맡는다.
      - alert: KorTravelMapDbPoolNearTimeout
        expr: |
          sum(increase(kor_travel_map_db_pool_wait_seconds_count[10m]))
          - sum(increase(kor_travel_map_db_pool_wait_seconds_bucket{le="10.0"}[10m])) > 0
        labels:
          severity: warning
        annotations:
          summary: "A Map admin or write request waited over 10 seconds for a database connection"
          description: "Admin, ops or write paths wait up to the 30 second pool timeout. Check what holds the pool (long transactions, bulk jobs)."

      - alert: KorTravelMapDbPoolOverflow
        expr: |
          max(kor_travel_map_db_pool_overflow) > 0
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Map database pool has been running on overflow connections"
          description: "The pool has used overflow connections for 15 minutes, so steady load exceeds pool_size."
```

`le="1.0"`·`le="10.0"`은 버킷 경계와 **글자까지 같아야** 한다 — 경계가 바뀌면 규칙이 조용히 0을 센다. 앱 시험이 `assert_rules_metrics_exposed`(B)로 고정한다.

**시험**: 5xx 비율 세 조건 각각, `le` 경계, `NearTimeout`의 `for` 없음, ScrapeDown 호스트 가드. **P2**(지표 추가가 먼저): 공개 표면 p95 지연(`histogram_quantile(0.95, sum by (le) (rate(kor_travel_map_http_request_duration_seconds_bucket{surface!~"system|admin|ops"}[10m]))) > 2` for 15m, warning), ops 손실(`_ops_records_dropped`를 `_total` counter로 바꾼 뒤 `increase(…[1h]) > 0`), import·feature update 대기열 gauge, 공급원별 신선도(D 채택 시 `sync_freshness_metrics`), AC-17. 비밀 복호화 경보는 해당 없음(`kortravelcommon.secrets` 미사용).

### H-T. transport(kor-travel-transport, odroid) — 작업량 L

| 항목 | `origin/main`(1b66a859) | #422 머지 뒤 |
|---|---|---|
| ① 지표 경로·인증 | backend `GET /v1/ops/metrics`(`backend/app/core/http_metrics.py`, `PROMETHEUS_METRICS_ENABLED=true`일 때만 등록 — 기본 False, `docker-compose.shared.yml`·`.env.prod.example`에 없어 **운영은 꺼져 있을 가능성이 크다 — NOT_VERIFIED**). 인증: header `x-transport-admin-token` + `ops:read` scope + 운영에선 `x-transport-admin-roles: viewer`. backend는 `network_mode: host`, `0.0.0.0:12302`. 자기 경로는 계측에서 뺀다 | 같음 |
| ① 지표 계열 | `transport_http_requests_total`(`method,route,status`), `transport_http_request_duration_seconds`(**summary — `_count`·`_sum`만, 분위수 불가**). 프로세스 메모리, 재시작 시 0. 없는 것: DB pool, 수집 run·신선도, `ops_event` backlog, 비밀 복호화, AC-17 | 같음 |
| ② 수집 상태 | job 없음. registry `kor-travel-transport-backend`(external_project, `connection: http://{host}:12302`, odroid)는 있으나 `metrics_path` 없음. odroid 방화벽은 아직 적용 전(transport ADR-014 미결)이라 n150→12302는 LAN으로 닿을 것으로 본다 — NOT_VERIFIED | 같음 |
| ② Manager가 할 일 | **현 인증 모델은 파생기(Bearer만)와 맞지 않는다.** transport가 지표 전용 Bearer 토큰(`TRANSPORT_METRICS_TOKEN`, 쓰기 토큰·역할 header와 분리, 없으면 fail-closed)을 받게 한 뒤(E) → registry에 `metrics_path: /v1/ops/metrics`, `metrics_bearer_secret`(값 `kor-travel-transport-metrics-token`) → job `kor-travel-transport-backend`, target `<odroid 주소>:12302`, `host: odroid`. 방화벽을 켤 때 n150→12302를 exporter 집합에 넣는다. external_project 컨테이너에 `metrics_path`가 파생되는지 착수 때 시험으로 확인 | 같음 |
| ③ 기존 비-Prometheus 경보 | `backend/app/core/ops_bridge.py`가 공용 `queue_group_alert`로 Dagster run FAILURE Telegram(`OPS_BRIDGE_ENABLED` compose 기본 `false` — 운영 값 NOT_VERIFIED). **로그 전용**: `transport_worker_recovery` 정지, **`transport_fuel_freshness` warning·critical**(Opinet 8h·휴게소 4h 주기, 3600초 재경보), `transport_field_completeness_degraded` — Telegram 없음. plane watchdog가 transport location과 `analytics_refresh_lag`를 본다 | Dagster op가 `ProviderKeysUnavailable`로 실패 → run 실패 Telegram으로 닿음. API 쪽 `SECRET_*` 오류는 로그·설정 상태 API·503뿐 |
| ④ 공용 모듈 | `prometheus_http`·`ops.alert_delivery` | `sync_freshness.freshness_state`(관리 dataset 상태), `kortravelcommon.secrets`. `failure_cause` 의도적 미채택 |
| ⑤ AC-17 | 미채택 | **채택**(`useAdminRoles`·`AdminRolesNotice`). `onIssue`·지표 없음 |

**일반 `SyncStalled`를 P1에서 뺐다**: 첫 판은 공용 `sync_freshness`로 `transport_sync_last_alive_age_seconds`를 만들었으나 그 판정은 **run 기반**(성공 run 시작 뒤 지난 시간)이다. transport의 정지는 이미 plane watchdog(`location_tick_stall`·`schedule_no_success`)가 잡고, 로그에만 있는 **실제 공백은 연료 데이터가 낡는 것**이다. 그래서 P1은 `backend/app/dagster/recovery.py`의 `fuel_freshness_snapshot`/`evaluate_fuel_freshness`(DB만 읽음, API에서 import 가능)에서 파생한 `FuelDataStale`이고, 일반 `SyncStalled`는 P2다. `StallClock`·`FuelFreshnessAlerts`의 상태는 Dagster sensor 프로세스 메모리라 노출하지 않는다.

**앱 PR 몫(지표)**:

1. 지표 켜기와 지표 전용 Bearer(E `bearer_metrics_dependency`, 32자 이상, 없으면 fail-closed). 관리 토큰·역할 header 경로는 그대로 두되 Prometheus가 쓰지 않는다.
2. 연료 신선도 gauge — **scrape 때 `fuel_freshness_snapshot`으로 계산**한다(갱신 루프가 값을 보존해 나이가 오르지 않는 일을 피한다, PA-18): `transport_fuel_last_success_age_seconds{source}`, `transport_fuel_warning_threshold_seconds{source}`, `transport_fuel_critical_threshold_seconds{source}`(= 0.8 × `REFERENCE_STALE_AFTER`), `transport_fuel_last_attempt_failed{source}`, 짝 `transport_fuel_state_pairs`(읽은 source 수, PA-17), 읽기 오류 `transport_metrics_errors_total{operation}`. 성공 이력이 없는 source는 판단하지 않는다(export가 이미 503) — 두 gauge가 없다.
3. 상태 gauge `transport_secret_unreadable{code}`(PA-25) — API가 scrape 때 provider key 저장 상태(`SecretStatus.unreadable` 조회)에서 계산, 두 code를 시작 시 0으로.
4. `route` 라벨은 템플릿이다. 5xx 규칙의 제외 route(`/v1/ops/live` 등)는 실제 건강 확인 route 템플릿으로 착수 때 확인한다(**NOT_VERIFIED**).

**규칙 정본** `deploy/prometheus/alerts.yml`(job `kor-travel-transport-backend`, 접두 `KorTravelTransport`):

```yaml
groups:
  - name: kor-travel-transport
    rules:
      - alert: KorTravelTransportScrapeDown
        expr: |
          up{job="kor-travel-transport-backend"} == 0
          unless on(host) up{job="kor-travel-node-exporter"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Transport backend metrics scrape target is down"
          description: "{{ $labels.job }} on {{ $labels.host }} has not been scraped for 5 minutes (backend down, LAN or firewall, or metrics token mismatch). Every other transport alert is silent while this fires."

      - alert: KorTravelTransportApi5xxRatio
        expr: |
          (
            sum(rate(transport_http_requests_total{route!~"/v1/ops/live|/health",status=~"5.."}[5m]))
            / sum(rate(transport_http_requests_total{route!~"/v1/ops/live|/health"}[5m]))
          ) > 0.05
          and on()
          sum(rate(transport_http_requests_total{route!~"/v1/ops/live|/health"}[5m])) > 0.05
          and on()
          sum(increase(transport_http_requests_total{route!~"/v1/ops/live|/health",status=~"5.."}[10m])) >= 5
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Transport backend is returning many server errors"
          description: "More than 5% of non-health requests ended 5xx over 5 minutes, with at least 5 errors in 10 minutes."

      - alert: KorTravelTransportApi5xxPresent
        expr: |
          sum(rate(transport_http_requests_total{route!~"/v1/ops/live|/health",status=~"5.."}[5m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Transport backend has been returning server errors"
          description: "5xx responses have been observed for at least 10 minutes."

      # 연료 데이터가 낡았다 — 마지막 성공 나이가 위험 기준(export stale 기준의 80%)을 넘었다. 실패 여부와 무관하다(수집이 멈춰도 잡는다).
      # 기준 숫자는 앱이 gauge로 낸다(정본: backend/app/dagster/recovery.py) — 규칙은 비교만 한다.
      - alert: KorTravelTransportFuelDataStale
        expr: |
          max by (source) (transport_fuel_last_success_age_seconds{job="kor-travel-transport-backend"})
          > on (source)
          max by (source) (transport_fuel_critical_threshold_seconds{job="kor-travel-transport-backend"})
        for: 5m
        keep_firing_for: 15m
        labels:
          severity: critical
        annotations:
          summary: "Transport fuel data is nearly stale"
          description: "{{ $labels.source }} was last collected successfully {{ $value | humanizeDuration }} ago, past its critical threshold (80% of the export stale limit); exports return 503 at the limit. Check the Dagster fuel schedule and the provider."

      # 경고: 위험 기준 전이라도 마지막 시도가 실패했고 나이가 경고 기준(2주기)을 넘었다.
      - alert: KorTravelTransportFuelDataAging
        expr: |
          max by (source) (transport_fuel_last_success_age_seconds{job="kor-travel-transport-backend"})
          > on (source)
          max by (source) (transport_fuel_warning_threshold_seconds{job="kor-travel-transport-backend"})
          and on (source)
          max by (source) (transport_fuel_last_attempt_failed{job="kor-travel-transport-backend"}) == 1
        for: 5m
        keep_firing_for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Transport fuel collection is failing and the data is ageing"
          description: "{{ $labels.source }} has had no successful collection for over two schedule cycles and its latest attempt failed."

      - alert: KorTravelTransportFuelStateUnknown
        expr: |
          absent(transport_fuel_state_pairs{job="kor-travel-transport-backend"})
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Transport has not reported fuel freshness"
          description: "The backend omits the fuel freshness gauges when its database read fails (see transport_metrics_errors_total{operation=\"fuel_freshness\"}), which would silence KorTravelTransportFuelDataStale and KorTravelTransportFuelDataAging."

      - alert: KorTravelTransportSecretUnreadable
        expr: |
          max by (code) (transport_secret_unreadable{job="kor-travel-transport-backend"}) == 1
        for: 5m
        keep_firing_for: 15m
        labels:
          severity: critical
        annotations:
          summary: "Transport cannot read a stored provider key"
          description: "Stored provider keys are unreadable with code {{ $labels.code }} (SECRET_KEY_MISSING: encryption key not configured; SECRET_DECRYPT_FAILED: key list cannot decrypt a stored value). Collection that needs the key fails until it is restored."
```

**시험**: 호스트 가드(odroid node-exporter down이면 ScrapeDown 안 울림), `FuelDataStale` 경계·`keep_firing_for` 꼬리, `FuelStateUnknown`(gauge 없음 → 30분 뒤), 5xx 세 조건. **P2**: 일반 `SyncStalled`(D 채택, `{prefix}_sync_last_alive_timestamp_seconds`로 `time() - ts`), 지연(summary라 평균만: `sum(rate(…_sum[10m])) / sum(rate(…_count[10m])) > 1`; histogram으로 바꾸면 p95), DB pool gauge, `ops_event` backlog 나이, `field_completeness_degraded`, AC-17. run 실패·`analytics_refresh_lag`는 만들지 않는다.

### H-K. Manager(kor-travel-docker-manager) — 작업량 앱당 S, Map만 M~L

Manager 저장소 PR(앱 3 × 사본·registry; 순서는 ② 배포 뒤):

1. registry `config/docker-targets.yml`에 `metrics_path`(+`metrics_bearer_secret`)를 더한다 — concierge `/metrics`, Map `/metrics`(토큰·C6c 계약 변경, 소유자 확인), transport `/v1/ops/metrics`(토큰). 파생 `prometheus.yml` 재생성은 Manager 정본 절차(`docs/weather-alerting.md` §3~5)를 따른다. 첫 `up{job=…} == 1`을 n150에서 실측한다.
2. 규칙 사본 `config/prometheus/rules/<repo>.yml`(머리 `# source: <repo>@<배포된 40자 sha> deploy/prometheus/alerts.yml`). `test_prometheus_rules.py`가 job·머리를 대조한다. **`critical_alertnames`에 앱 규칙을 더하지 않는다**(PA-7) — 앱이 `ScrapeDown`에 `severity: critical`을 직접 둔다.
3. compose `prometheus` secrets에 새 Bearer 두 개(`kor-travel-map-metrics-token`·`kor-travel-transport-metrics-token`)를 더하고 `test_bearer_jobs_read_a_prometheus_compose_secret`의 고정 집합·C6c fixture를 함께 바꾼다(H-M).
4. **`ScrapeDown` 가드 확인**: 파생 대상 모두에 `host` 라벨이 있고 `kor-travel-node-exporter` job이 두 호스트 모두에 있다(2026-12-18 `prometheus_targets.py` 코드로 확인 — 착수 때 `up`으로 실측). 규칙의 `unless on(host) up{job="kor-travel-node-exporter"} == 0`가 odroid 전체 다운 때 앱마다 울리는 폭풍을 막는다.
5. promtool 이미지 정렬: Manager `PROMETHEUS_IMAGE`가 오르면 common `PROMTOOL_IMAGE`·재사용 workflow 기본값·앱 CI를 함께 올린다. weather CI(`v3.5.0`)는 앱 PR로 정렬한다(PA-27).

## AC-17 역할 형식 오류 지표(PR #268 T-225) 적용성

[#268](https://github.com/digitie/kor-travel-common/pull/268)의 앱별 표는 Map·transport·concierge를 "미채택 · L · 보류(AC-17 채택 뒤)"로 적었다. **2단계 PR(#1685·#422·#346)이 머지되면 세 앱 모두 `useAdminRoles`·`AdminRolesNotice`를 채택하므로 그 행은 낡는다**(`onIssue`는 셋 다 아직 미연결). 세 앱 모두 BFF + 지표는 Python API에만 있는 꼴이라 T-225의 (나)형 — Python 조각(`{prefix}_admin_roles_issues_total{issue}`)을 API에 두고 BFF가 프록시 — 이 맞다. 접두어는 `kor_travel_map_`·`transport_`·`ktc_`. 경보는 `increase(<prefix>_admin_roles_issues_total[1h]) > 0`(`for` 없음, warning)이고 **다섯 issue 값을 시작 시 0으로 만들어야** 첫 사건에 울린다(PA-11·PA-26). 수집 job이 먼저라 세 앱 모두 **P2**, 작업량은 T-225 공용 조각이 나온 뒤 앱당 S이며, 내부 시험 단계라 우선순위는 P3에 가깝다.

## 앱 간 요약

| 앱 | 지표 노출(오늘) | 수집 job | 막는 점 | P1 규칙 | 앱 지표 신설(P1) | 작업량 |
|---|---|---|---|---|---|---|
| concierge | API `/metrics` 12601(기본 켜짐), CIDR 허용 | 없음 | 없음(registry 한 줄) + 자기 계측 `/metrics`·`/health` 제외 | ScrapeDown·5xx 비율·5xxPresent·RunMetricsStale·QueueStuck·SecretUnreadable | 상태 gauge 1 | S~M |
| Map | API `/metrics` 12701, Bearer(운영 fail-closed), HTTP·DB·pool 풍부 | 없음 + 운영 literal `METRICS_ENABLED=false` | Manager C6c 계약 변경·토큰 보호 비밀·소유자 결정 | ScrapeDown·5xx 비율·5xxPresent·PoolWaitSlow·NearTimeout·Overflow | 없음 | M~L |
| transport | backend `/v1/ops/metrics` 12302(운영 꺼짐 추정), 관리 토큰+역할 header, summary | 없음 | Bearer 전용 인증 신설, n150→odroid 경로, external 컨테이너 파생 확인 | ScrapeDown·5xx 비율·5xxPresent·FuelDataStale·FuelDataAging·FuelStateUnknown·SecretUnreadable | 연료 gauge 6, 상태 gauge 1 | L |
| (PinVi) | API `/metrics` 12801 | `pinvi-api` 있음 | 규칙 정본·사본 없음(#919 진행) | 범위 밖 | — | — |

## 도입 순서

1. **common**(이 PR): 계약·검사기·시험 helper·harness·신선도 조각. 릴리스는 유지자 단계.
2. **앱 병렬**(concierge → Map → transport 순으로 사람이 하나씩, 또는 한꺼번에): ① job·인증, ② 지표(pre-init 포함)와 **배포**, ③ 규칙 정본+시험(`prometheus-rules-check.yml` 호출).
3. **Manager**: ④ 사본·registry·secret.

## 구현 범위(이 PR)

common A~E·G와 문서(이 문서, [prometheus-alerting](../standards/prometheus-alerting.md), [consumers §19](../architecture/consumers.md#19-prometheus-경보-도구-채택python-190-후보), [repo-tooling](../runbooks/repo-tooling.md)·[ci-deploy](../standards/ci-deploy.md)·[tools README](../../tools/README.md) 갱신). 앱·Manager 저장소는 건드리지 않는다.

## 범위 밖

PinVi 규칙(#919), Alertmanager 도입, Grafana 대시보드, Dagster run 실패의 Prometheus 재구현, odroid 자체 Prometheus, 표준 규칙 생성기(F, 위 표).

## 예상 변경 파일

common: `tools/prometheus_rules_lint.py`, `.github/workflows/prometheus-rules-check.yml`, `.github/workflows/workflows-selftest.yml`(fixture job), `packages/py/kor-travel-common/src/kortravelcommon/{prometheus_http.py,sync_freshness_metrics.py,testing/,web/metrics_auth.py}`와 시험, `tests/test_prometheus_rules_lint.py`·`tests/fixtures/prometheus/`, 문서, `CHANGELOG.md`. 앱·Manager 파일은 각 저장소 PR.

## 수용 기준

common(이 PR):

- 검사기가 fixture의 옳은 규칙 파일을 통과시키고, 결함 종류마다 하나씩 만든 나쁜 fixture를 코드별로 실패시킨다. 저장소 시험이 표준 라이브러리만으로 돈다(Python 3.11).
- 재사용 workflow가 selftest fixture에서 검사기와 운영 이미지 `promtool check rules`·`test rules`를 실행해 통과한다.
- `sync_freshness_metrics` 노출이 weather 원본 코드를 oracle로 둔 고정 텍스트와 바이트 동일하다.
- `assert_rules_metrics_exposed`가 없는 지표 이름·어긋난 `le` 리터럴을 잡고, pre-init 누락을 잡는다.

앱(각 저장소 PR): 수집 job `up == 1`(n150 실측), 규칙이 앱 정본과 Manager 사본에 같은 sha로 있고 `prometheus-rules-check` 통과·Manager 규칙 시험 통과, **어느 규칙도 Dagster run 실패를 다시 세지 않는다**, `ScrapeDown` 세 개가 `severity: critical`이고 호스트 가드가 있다.

## 검증 명령

이 PR: `python3 -B -X utf8 tools/validate_plan.py`, `python3 -B -X utf8 tools/validate_document_links.py`, `python3 -B -X utf8 -m unittest discover -s tests -p 'test_*.py'`, `python3 -B -X utf8 tools/prometheus_rules_lint.py --root tests/fixtures/prometheus/good --config prometheus-rules-lint.toml`, `packages/py/kor-travel-common`에서 `ruff check .`·`pytest`(새 시험·`tests/web`·`tests/ops`). 앱: `python tools/prometheus_rules_lint.py`(또는 재사용 workflow), `promtool check rules`·`promtool test rules`(운영 이미지), Manager `pytest backend/tests/test_prometheus_rules.py backend/tests/test_prometheus_targets_are_derived.py`.

## 리뷰 기록

첫 판(2026-12-18, 조사 기록만)에 독립 검토 두 번을 했다. 둘 다 "문서만이라 위험은 낮으나 **규칙 조각이 그대로 복사되므로 변경 요청**"이었고, 분리(Prometheus = HTTP 5xx·DB pool·수집 대상 다운·데이터 낡음 / Dagster run 실패 = 앱 Telegram + plane watchdog)는 옳다고 봤다.

| # | 지적(라운드) | 처분 |
|---|---|---|
| R1-1 | 신선도 gauge 이름 오류 — weather 실제 이름은 `ktw_sync_last_success_age_seconds`·`ktw_sync_stall_threshold_seconds`(`metrics.py`·`alerts.yml` `KorTravelWeatherCollectionStalled`). `last_alive_age_seconds`는 Python 함수 이름이다 | **수정**: D가 weather 실제 이름과 바이트 동일, transport P1은 연료 gauge로 교체 |
| R1-2 | Manager 사실이 낡음(d8429602 → 98327187/#730), 규칙 사본 둘(weather·geo), geo `GeoUiScrapeDown`은 `critical_alertnames`에 없음 | **수정**: 고정 사실 갱신, PA-7(앱이 severity를 직접) |
| R1-3 | concierge `/metrics`·`/health`가 자기 계측에 포함 — map·transport와 다름. 요율 하한이 항상 충족되고 scrape가 비율을 묽힘. `network_mode: host`(docker-proxy 아님) | **수정**: H-C ① 자기 계측 행, PA-14, 앱 PR 몫 1 |
| R1-4 | 1단계 순서 근거 없음 — #1685·#346은 metrics 코드를 안 바꾸고 #422도 지표 코드를 안 건드림. 새 인증 코드가 필요한 것은 transport뿐 | **수정**: §앱별 인계 "순서의 근거를 고쳤다" |
| R1-5 | Map 작업량 M이 아니라 M~L — C6c 런타임 격리 검사(`_MAP_METRICS_TOKEN_ENV`·고정 지문 fixture·`test_docker_service_config`·`test_bearer_jobs_read_a_prometheus_compose_secret`의 고정 집합) + literal `'false'` 소유자 결정 | **수정**: H-M 작업량·근거 |
| R1-6 | 미확인 값이 확정처럼 읽힘 | **수정**: 공통 사전 확인 절에 NOT_VERIFIED 목록(OPS_BRIDGE_ENABLED·metrics flag·방화벽·CIDR·workers=1) |
| R1-7 | concierge `QueueStuck`이 영원히 안 울림(`clear()` 후 0이 아닌 state만 씀 → `sum(...)==0`이 빈 벡터) | **수정**: `or vector(0)`, PA-21, 빈 벡터 회귀 시험 필수 |
| R1-8 | annotations 없음 — Telegram 제목·본문이 비어 감 | **수정**: 모든 조각에 summary·description, PA-8, 검사기 PRL |
| R1-9 | 느리게 만들어지는 counter가 첫 사건을 잃음(`increase`/`rate`) — weather `initialize_schema_drift`·geo `GeoUiAdminRolesIssue` 선례. Map `5xxPresent`(`increase[15m]>0` for 15m)는 경계에 약함 | **수정**: PA-11·12, G `initialize_closed_labels`, B `assert_counter_preinitialized`, `5xxPresent`를 weather형 `rate(...[5m]) > 0` for 10m으로 |
| R1-10 | 5xx 비율 하한 0.05 rps만으로는 오류 둘로 page. health·metrics 제외 없음. Map POOL_BUSY 503도 5xx | **수정**: PA-13(오류 수 하한 `>= 5`)·14·15 |
| R1-11 | 계산 gauge 경보에 "상태 불명" 짝·`keep_firing_for` 없음. 갱신 루프(`gauge_refresh_loop`)는 실패 때 값을 보존해 나이 gauge가 오르지 않음 | **수정**: PA-17·18, D의 `state_pairs`·`metrics_errors_total{operation}`·절대 시각 gauge, transport 연료는 scrape 때 계산 |
| R1-12 | transport 일반 `SyncStalled`가 틀림(run 기반, plane watchdog가 이미 정지를 잡음). 실제 공백은 `fuel_freshness_snapshot`/`evaluate_fuel_freshness`(경고 2주기·위험 0.8×`REFERENCE_STALE_AFTER`·만료 시 export 503, DB만 읽음) | **수정**: P1 `FuelDataStale`·`FuelDataAging`·`FuelStateUnknown`, 일반 `SyncStalled`는 P2, `StallClock` 메모리 상태 비노출 |
| R1-13 | ScrapeDown 폭풍(odroid 다운 시 앱마다) | **수정**: PA-22 호스트 가드 `unless on(host) up{job="kor-travel-node-exporter"} == 0`, PA-7 앱이 severity 직접 |
| R1-14 | Map pool 규칙: 공개 읽기는 2초(`public_read_pool_wait_ms`)에서 끊어 503 `POOL_BUSY`, 30초 대기는 admin·ops·쓰기뿐 → `NearTimeout`(>10s)은 공개 포화를 못 잡고 `WaitSlow`(>1s)가 잡음. `le` 리터럴이 버킷과 같지만 어긋남을 막는 것이 없음. `pool_overflow>0 15m`은 warning 유지 | **수정**: H-M 규칙·주석, `NearTimeout`을 warning으로, B `assert_rules_metrics_exposed`의 `le` 대조 |
| R1-15 | 비밀 경보는 counter가 아니라 **상태 gauge** — counter는 Dagster 프로세스 실패를 못 보고 읽을 수 없는 동안에도 풀림. 닫힌 코드 `SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED` | **수정**: PA-25, 두 앱 모두 `{prefix}_secret_unreadable{code}` |
| R1-16 | concierge `RunMetricsStale`: 시각 gauge 기본 0 → `run_metrics_lifespan(enabled=False)`에서 항상 울림 | **수정**: `and on() ts > 0`, PA-19 |
| R1-17 | promtool 버전 차이 — weather CI `v3.5.0`, Manager `v2.53.1`(CI가 같은 이미지) | **수정**: PA-27, C `PROMTOOL_IMAGE`·workflow 기본값 고정 + 대조 시험, weather 정렬은 앱 PR |
| R1-18 | AC-17 `increase[1h]>0`은 다섯 issue 값 pre-init 필요, 내부 시험 단계라 P3 | **수정**: AC-17 절 |
| R1-19 | `promtool test rules`를 "가능하면"으로 둠 | **수정**: PA-27·28 필수, 검사기가 규칙마다 `alertname:` 시험을 요구 |
| R2-1 | 공통 후보 (가) `secrets` hook은 앱당 5줄 — 공용화 이득 없음 | **수용**: 산출물에서 뺌 |
| R2-2 | 표준 규칙 생성기(F)는 소유자가 코드 생성을 원하는지 불명, 사본 규율과 충돌 | **보류**: P3, 위 표 |
| R2-3 | 지표 Bearer 의존성(E)은 transport가 필요, 나머지는 선택 | **수용**: P2로 구현(작음) |
| R2-4 | 검사기는 정규식 수준으로 충분(전체 PromQL 파서 불필요) | **수용**: 표준 라이브러리 정규식·작은 YAML 부분집합 파서, 모르는 구문은 실패(fail-closed) |
| R2-5 | `by()` 라벨 폭주(경로·사용자 값) | **수정**: PA-24 닫힌 목록, 검사기 PRL |
| R2-6 | 비밀 gauge를 common이 계산해 주지 않는다 — 읽는 곳(설정 상태 조회)이 앱마다 다름 | **수용**: 앱이 자기 설정 상태 조회에서 계산(H-C·H-T) |

2차 확인: 이 PR의 규칙 조각 전부를 검사기·운영 이미지 `promtool check rules`에 통과시켰다(§Evidence).

## Evidence

- 사실 조사: NOT_RUN(코드 읽기 — 각 저장소 `origin/main`, 2026-12-18). 운영 값 미확인 항목: Map `OPS_BRIDGE_ENABLED`, transport `PROMETHEUS_METRICS_ENABLED`·`OPS_BRIDGE_ENABLED`, odroid 방화벽, concierge 기본 CIDR이 Prometheus 출발 주소를 받는지, Map·concierge `workers=1`, transport 건강 확인 route 템플릿.
- common 구현·시험: 이 PR의 CI와 `docs/journal.md`.
- 규칙 조각의 의미(`promtool test rules`)는 각 앱 PR의 몫이다 — 이 문서의 조각은 `promtool check rules`와 검사기만 통과했다.

## Rollback

이 PR은 추가형이다(새 도구·모듈·문서). 되돌리면 앱은 영향이 없다(앱이 채택하기 전). 앱 쪽은 Manager registry의 `metrics_path`·규칙 사본을 지우면 수집·경보가 원래대로 돌아간다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 세 대상과 나머지 다섯 서비스의 실제 수집과 현재 경보 평가, 원본과 운영 사본의 일치를 확인했다. 위의 미확인 표시는 초기 인계 시점의 기록이다. 인증 거절 시험과 실제 통지는 하지 않았다.

## 종료 (2026-12-30)

수집 대상 8개의 30분 구간에서 관측한 up 최솟값은 모두 1이다. 세 앱의 정본과 중앙 사본, 운영 중인 규칙을 대조했다. [수집·규칙 근거](../evidence/releases/common-117-consumers.md)를 참조한다. NOT_RUN(강제 장애 발생, 실제 경보 발송). 규칙 생성기 F는 원래 수용 범위 밖이다.
