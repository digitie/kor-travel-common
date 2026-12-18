# T-509 Map·transport·concierge Prometheus 경보 앱별 조사·도입 순서([향후])

- 상태: READY
- 우선순위: P2
- Gate: 문서 검증·2인 리뷰(착수 시), 앱·Manager PR별 promtool·규칙 시험
- 선행: 없음
- 외부 선행: 각 앱 저장소(지표·규칙 정본 파일) PR, kor-travel-docker-manager(수집 job·규칙 사본·`critical_alertnames`) PR

> 이 문서는 **할 일 기록**이다. 2026-12-18 현재 어느 저장소에도 구현하지 않았다. 착수는 소유자 지시 뒤.
> 조사는 각 저장소 `origin/main`을 코드로만 읽었다(실행하지 않음 — NOT_RUN(코드 읽기 조사)). 곧 머지될 2단계 PR
> (Map [#1685](https://github.com/digitie/kor-travel-map/pull/1685), transport [#422](https://github.com/digitie/kor-travel-transport/pull/422),
> concierge [#346](https://github.com/digitie/kor-travel-concierge/pull/346))의 브랜치도 읽고 머지 뒤 바뀌는 사실을 따로 적었다.

## 목표

중앙 경보(n150 Prometheus가 `/etc/prometheus/rules/*.yml`을 평가 → Manager 수집 경보 `prometheus_alerts`가 Telegram으로 보냄,
Manager ADR-70)에 아직 들어오지 않은 세 앱(Map·transport·concierge)이 **어떤 경보를 가져야 하는지** 앱별로 정하고, 수집 job →
지표 → 앱 저장소 규칙 정본 → Manager 사본의 순서와 작업량을 고정한다. common 쪽 산출물은 이 기록과(필요하면) 규칙 조각·
지표 helper 후보뿐이다 — 경보 규칙 자체는 공용화하지 않는다(규칙 정본은 앱 저장소, 사본은 Manager `config/prometheus/rules/`).

## 고정 사실(2026-12-18, Manager `origin/main` d8429602)

- **경보 경로**: Alertmanager 없음. Manager `config/plane-watchdog.yml` `prometheus_alerts`가 firing 경보를 읽어 `severity: critical`
  또는 `critical_alertnames`(Manager 쪽 승격 — 사본은 고치지 않는다)면 **바로**, 나머지는 **매일 요약**으로 Telegram에 보낸다
  (Manager `docs/plane-watchdog.md` §3.4). 그래서 이 문서의 severity는 곧 "바로 vs 요약"이다.
- **규칙 사본**: 오늘 `config/prometheus/rules/kor-travel-weather.yml` 하나(머리 `# source: kor-travel-weather@<sha> deploy/prometheus/alerts.yml`).
  geo 사본(`kor-travel-geo.yml`, geo [#708](https://github.com/digitie/kor-travel-geo/pull/708) `deploy/prometheus/alerts.yml`)은
  Manager 브랜치 `claude/prom-rules-sync-geo-weather`에서 동기화 중이다. 규칙이 고르는 job은 `backend/tests/test_prometheus_rules.py`가 파생 job과 대조한다.
- **수집 job은 손으로 쓰지 않는다**: `config/docker-targets.yml` 컨테이너의 `metrics_path`(+ `metrics_port`·`metrics_job`·
  `metrics_bearer_secret`·`metrics_interval`)에서 `services/prometheus_targets.py`가 파생한다. 인증은 **Bearer 하나**(`metrics_bearer_secret`
  → compose secret → `authorization.credentials_file`)만 만든다 — 임의 header(`X-API-Key`, `x-transport-admin-token`)는 싣지 못한다.
  Prometheus는 host network로 n150에서 돌며 n150 대상은 `127.0.0.1:<port>`, odroid 대상은 `192.168.1.13:<port>`다.
- **오늘 job**: `kor-travel-docker-manager`(두 호스트), `kor-travel-geo-api`·`kor-travel-geo-ui`(odroid), `pinvi-api`(n150), `prometheus`,
  `cadvisor`·`kor-travel-node-exporter`(두 호스트), `kor-travel-weather-api`(Bearer)·`kor-travel-weather-dagster`(odroid).
  **Map·transport·concierge job은 없다.**
- **Dagster 실패는 이미 두 경로가 있다**: (1) 앱 안 Telegram(공용 `ops.alert_delivery` — Dagster run FAILURE를 실패 서명으로 묶어
  서명당 1시간 합침, ack·mute 억제, 재발 시 다시 울림), (2) Manager plane watchdog(모든 location: `location_tick_stall` critical,
  `schedule_no_success` critical, `tick_failures` critical, `consecutive_failures` warning 5회, `launch_failure_streak`·`launch_failure_rate`
  critical, transport `analytics_refresh_lag`). **그래서 Prometheus 규칙으로 run 실패·연속 실패를 다시 만들지 않는다**(세 번째 중복).
  Prometheus 규칙은 이 둘이 못 보는 것 — HTTP 표면, DB pool, 수집 대상 자체의 다운, run이 성공해도 데이터가 낡는 것, API 경로의
  비밀 키 문제, AC-17 역할 형식 — 만 맡는다.
- **PinVi**도 같은 처지다: job `pinvi-api`는 있지만 Manager 규칙 사본·PinVi 규칙 파일이 `origin/main`에 없다(PinVi #919가
  `infra/prometheus/alerts.yml`을 추가 중). 이 task의 범위 밖이고 같은 4단계 순서를 따른다.

## 앱별 조사

### 1. Map(kor-travel-map, n150)

| 항목 | `origin/main`(d64b5827) | #1685 머지 뒤 |
|---|---|---|
| ① 지표 경로·인증 | API `GET /metrics`(12701, `packages/kor-travel-map-api/src/kortravelmap/api/app.py`, OpenAPI 밖). `Authorization: Bearer <KOR_TRAVEL_MAP_API_METRICS_TOKEN>`(`auth.py` `require_metrics_token`, 상수 시간 비교). 운영에서는 켜져 있으면 32자 이상 토큰 필수(없으면 기동 거부, 방어선 403). admin UI(12705)·Dagster(12702)는 Prometheus 경로 없음(`/v1/ops/metrics`는 JSON 요약) | 같음 |
| ① 지표 계열 | `kor_travel_map_http_requests_total`·`_http_request_duration_seconds`·`_http_response_size_bytes`(`method,path,surface,status_code`), `_http_requests_in_progress`(`method,surface`), `_http_request_exceptions_total`(`…,exception_type`), `_db_queries_total`·`_db_query_duration_seconds`(`path,surface,operation,status`), `_db_pool_wait_seconds`(버킷 0.5ms~30s, `pool_timeout` 30초), `_db_pool_checked_out`·`_db_pool_overflow`(scrape 시 읽음), `_ops_records_dropped{sink}`(프로세스 시작 이후 누적 gauge), `_app_info`, 기본 process·GC. HTTP 시간 측정은 공용 `kortravelcommon.prometheus_http`. **없는 것**: pool timeout counter, sync 신선도, import·feature update 대기열, backup 나이, 비밀 복호화 실패, provider quota, AC-17 역할 형식 오류 | 같음(지표 코드 변경 없음) |
| ② 수집 상태 | job 없음. 더해 **Manager compose가 `KOR_TRAVEL_MAP_API_PROMETHEUS_METRICS_ENABLED: 'false'`를 literal로 고정**(C6c 계약, Manager tasks `T-READ-MGR-03 ②·02(Map)` 보류 — "metrics token을 C6c 보호 비밀로 들이는 계약 변경 PR·소유자 확인 필요"). Map `docs/deploy.md`도 "job 없음, `credentials_file`로 추가"라고 적는다 | 같음 |
| ② Manager가 할 일 | C6c literal을 `true`로 바꾸고 토큰을 보호 비밀로 전달 → registry `kor-travel-map-api`에 `metrics_path: /metrics`, `metrics_bearer_secret: kor-travel-map-metrics-token` → 파생 job `kor-travel-map-api`, target `127.0.0.1:12701`, `host: n150`. 토큰 원천은 root `.env` 한 값(API 컨테이너 env와 Prometheus secret이 같은 값) | 같음 |
| ③ 기존 비-Prometheus 경보 | API `ops_failures.py`가 공용 `ops.alert_delivery`로 Dagster run 실패 Telegram(ops bridge leader가 run-finished 이벤트를 서명으로, 서명당 1시간 합침, `infra:*`는 24시간, 수동 취소 제외, 5분~1시간 backoff 5회). **단 Manager compose 기본값이 `KOR_TRAVEL_MAP_API_OPS_BRIDGE_ENABLED=false`라 운영 활성 여부는 root `.env`에 달렸다 — NOT_VERIFIED**. Dagster sensor(`feature_update_request_failure_sensor`, `failed_transport_state_run_sensor`, feature operation stall — `kortravelcommon.stall`, 1시간 재경보)는 로그·red run뿐(외부 통지 없음). Manager plane watchdog가 Map location과 `map_valkey_state`를 본다 | 같음 |
| ④ 공용 모듈 | `ops.alert_delivery`·`prometheus_http` 채택. `sync_freshness`·`failure_cause` 미채택 | 핀 `ca529b50`(py 1.8.1), `provider_errors`·`dagster_retry`·`stall_watchdog`·`db_backup`·`pg_advisory` 등 새로 씀. `sync_freshness`·`failure_cause`는 여전히 미채택 |
| ⑤ AC-17 | 미채택(셸이 `adminIdentityRoles`만, 역할은 BFF env) | **채택**: `api/adminSettings.ts` `useMapAdminRoles`(공용 `useAdminRoles` 감쌈), `components/admin-shell.tsx`가 `AdminRolesNotice`(`map-admin-roles-notice`). `onIssue`·지표 없음 |
| ⑥ 규칙 파일 | 없음 | 없음 |

**제안 규칙**(정본 `deploy/prometheus/alerts.yml` 신설 — weather·geo와 같은 경로, job `kor-travel-map-api`):

```yaml
groups:
  - name: kor-travel-map
    rules:
      # P1 — 수집 대상 다운(토큰 불일치 401도 up=0). Manager critical_alertnames에 올린다(다른 Map 경보를 모두 침묵시키므로).
      - alert: KorTravelMapApiScrapeDown
        expr: up{job="kor-travel-map-api"} == 0
        for: 5m
        labels: {severity: warning}
      # P1 — 공개·관리 표면 5xx 비율. 저트래픽 오탐을 막는 하한(0.05 rps)을 둔다.
      - alert: KorTravelMapApi5xxRatio
        expr: |
          (sum(rate(kor_travel_map_http_requests_total{surface!="system",status_code=~"5.."}[5m]))
            / sum(rate(kor_travel_map_http_requests_total{surface!="system"}[5m])) > 0.05)
          and on() sum(rate(kor_travel_map_http_requests_total{surface!="system"}[5m])) > 0.05
        for: 10m
        labels: {severity: critical}
      - alert: KorTravelMapApi5xxPresent
        expr: sum(increase(kor_travel_map_http_requests_total{status_code=~"5.."}[15m])) > 0
        for: 15m
        labels: {severity: warning}
      # P1 — DB pool 고갈: 대기 1초 초과 비율(30초에서 pool_timeout). 10초 초과가 하나라도 있으면 critical.
      - alert: KorTravelMapDbPoolWaitSlow
        expr: |
          (sum(rate(kor_travel_map_db_pool_wait_seconds_count[5m]))
            - sum(rate(kor_travel_map_db_pool_wait_seconds_bucket{le="1.0"}[5m])))
          / clamp_min(sum(rate(kor_travel_map_db_pool_wait_seconds_count[5m])), 1e-9) > 0.01
        for: 10m
        labels: {severity: warning}
      - alert: KorTravelMapDbPoolNearTimeout
        expr: |
          sum(increase(kor_travel_map_db_pool_wait_seconds_count[10m]))
            - sum(increase(kor_travel_map_db_pool_wait_seconds_bucket{le="10.0"}[10m])) > 0
        labels: {severity: critical}
      - alert: KorTravelMapDbPoolOverflow
        expr: max(kor_travel_map_db_pool_overflow) > 0
        for: 15m
        labels: {severity: warning}
```

P2(지표 추가가 먼저): 공개 표면 p95 지연(`histogram_quantile(0.95, sum by (le) (rate(kor_travel_map_http_request_duration_seconds_bucket{surface!~"system|admin|ops"}[10m]))) > 2` for 15m, warning),
ops 손실(`_ops_records_dropped`를 `_total` counter로 바꾼 뒤 `increase(...[1h]) > 0`, warning), import job·feature update 대기열 gauge
(가장 오래된 대기 나이 > 1h, warning — run 실패는 plane watchdog가 보므로 "생겼는데 안 집힘"만), 공급원별 신선도(공용 `sync_freshness`
채택 시 `kor_travel_map_sync_last_alive_age_seconds{provider,dataset} > on(provider,dataset) kor_travel_map_sync_stall_threshold_seconds`,
warning — `schedule_no_success`는 run 단위라 "성공했지만 0건"을 못 본다), AC-17 역할 형식 오류(⑤). 비밀 복호화 경보는 **해당 없음**
(두 ref 모두 `kortravelcommon.secrets`를 쓰지 않는다 — 채택하면 transport와 같은 gauge를 더한다).

**작업량 M**: 지표 코드는 P1에 충분하다. 막는 것은 Manager C6c 계약 변경(literal `false` → 토큰 보호 비밀 전달)과 소유자 확인.

### 2. transport(kor-travel-transport, odroid 192.168.1.13)

| 항목 | `origin/main`(1b66a859) | #422 머지 뒤 |
|---|---|---|
| ① 지표 경로·인증 | backend `GET /v1/ops/metrics`(`backend/app/core/http_metrics.py`, `main.py`에서 `PROMETHEUS_METRICS_ENABLED=true`일 때만 등록 — 기본 False, `docker-compose.shared.yml`·`.env.prod.example`에 없어 **운영은 꺼져 있을 가능성이 크다 — NOT_VERIFIED**). 인증: header `x-transport-admin-token` = `TRANSPORT_ADMIN_WRITE_TOKEN`(없으면 404) + `ops:read` scope, 운영 `TRANSPORT_ADMIN_ROLES_REQUIRED=true`라 `x-transport-admin-roles: viewer`도 필요(없으면 403). backend는 `network_mode: host`, uvicorn `0.0.0.0:12302`. gateway 12301은 `/v1/ops/*`를 `= /v1/ops/live` 말고 넘기지 않는다. fuel gateway·웹·admin·code-server에는 경로 없음 | 같음(`main.py` 줄만 이동) |
| ① 지표 계열 | `transport_http_requests_total`(counter), `transport_http_request_duration_seconds`(**summary — `_count`·`_sum`만, 버킷 없음 → 분위수 불가**), 라벨 `method,route,status`. 프로세스 메모리, 재시작 시 0. **없는 것**: DB pool, 수집 run·신선도·마지막 성공, `ops_event` backlog, scheduler·Dagster, 비밀 복호화, provider quota, AC-17 | 같음 |
| ② 수집 상태 | job 없음. registry에 컨테이너 `kor-travel-transport-backend`(external_project, `connection: http://{host}:12302`, odroid)는 있으나 `metrics_path` 없음. odroid 방화벽은 아직 적용 전(transport ADR-014 미결 항목)이라 n150→12302는 LAN으로 닿을 것으로 본다 | 같음 |
| ② Manager가 할 일 | **현 인증 모델은 파생기(Bearer만)와 맞지 않는다.** transport가 지표 전용 Bearer 토큰(예: `TRANSPORT_METRICS_TOKEN`, 관리 쓰기 토큰·역할 header와 분리, 없으면 fail-closed)을 받게 한 뒤 → registry에 `metrics_path: /v1/ops/metrics`, `metrics_bearer_secret: kor-travel-transport-metrics-token` → job `kor-travel-transport-backend`, target `192.168.1.13:12302`, `host: odroid`. odroid 방화벽을 켤 때 n150→12302를 exporter 집합(weather 12201·12203과 같은 취급)에 넣는다. external_project 컨테이너에 `metrics_path`가 파생되는지 착수 때 시험으로 확인 | 같음(#422의 자격증명 키 이름 정렬 — 공용 `.env` 한 줄 — 과 같은 방식으로 토큰을 둔다) |
| ③ 기존 비-Prometheus 경보 | `backend/app/core/ops_bridge.py`가 공용 `queue_group_alert`로 Dagster run FAILURE(max-runtime 취소 포함) Telegram — 1시간 합침, 뒤이은 SUCCESS가 해소, `OPS_BRIDGE_ENABLED`(compose 기본 `false` — 운영 값 NOT_VERIFIED). **로그 전용**: `transport_worker_recovery` 정지 경보(5분 trigger 20분), `transport_fuel_freshness` warning·critical(Opinet 8h·휴게소 4h 주기, 3600초 재경보, 프로세스 메모리), `transport_field_completeness_degraded` — **Telegram 없음**. Manager plane watchdog가 transport location과 `analytics_refresh_lag`를 본다 | Dagster op가 `ProviderKeysUnavailable`로 실패 → run 실패 Telegram으로 닿음. API 쪽 `SECRET_DECRYPT_FAILED`·`SECRET_KEY_MISSING`은 로그(`provider_key_unreadable key=CODE`, `provider_key_refresh_failed`)·설정 상태 API·503 응답뿐 |
| ④ 공용 모듈 | `prometheus_http`·`ops.alert_delivery` | `sync_freshness.freshness_state` 채택(`ops_rest.py`, 관리 dataset 상태), `kortravelcommon.secrets`. `failure_cause`는 의도적 미채택(`docs/journal.d/claude-common-181-adoption.md`) |
| ⑤ AC-17 | 미채택(`lib/admin-roles.ts`는 BFF header 전달용) | **채택**: `components/admin-identity-query.ts` `useAdminRoles(body, {pending})`, `admin-shell.tsx` `AdminRolesNotice`. `onIssue`·지표 없음 |
| ⑥ 규칙 파일 | 없음 | 없음 |

**제안 규칙**(정본 `deploy/prometheus/alerts.yml` 신설, job `kor-travel-transport-backend`):

```yaml
groups:
  - name: kor-travel-transport
    rules:
      # P1 — 수집 대상 다운(odroid 다운·LAN·토큰 불일치). critical_alertnames에 올린다.
      - alert: KorTravelTransportScrapeDown
        expr: up{job="kor-travel-transport-backend"} == 0
        for: 5m
        labels: {severity: warning}
      # P1 — 5xx 비율(하한 0.05 rps).
      - alert: KorTravelTransportApi5xxRatio
        expr: |
          (sum(rate(transport_http_requests_total{status=~"5.."}[5m]))
            / sum(rate(transport_http_requests_total[5m])) > 0.05)
          and on() sum(rate(transport_http_requests_total[5m])) > 0.05
        for: 10m
        labels: {severity: critical}
      # P1(지표 신설) — 데이터 신선도. 지금 로그로만 나가는 fuel freshness·수집 정지 경보를 경보 경로에 올린다.
      # 공용 sync_freshness(#422가 이미 freshness_state를 씀)의 last_alive_age_seconds·stall_threshold_seconds로 gauge 두 개.
      - alert: KorTravelTransportSyncStalled
        expr: |
          transport_sync_last_alive_age_seconds
            > on(provider, dataset) transport_sync_stall_threshold_seconds
        keep_firing_for: 15m
        labels: {severity: critical}
      # P1(지표 신설) — API 경로 provider 키 읽기 실패(SECRET_DECRYPT_FAILED·SECRET_KEY_MISSING, #422 뒤).
      - alert: KorTravelTransportProviderKeysUnreadable
        expr: max by (code) (transport_provider_keys_unreadable) == 1
        for: 5m
        labels: {severity: critical}
```

P2: 지연(summary라 평균만 — `sum(rate(transport_http_request_duration_seconds_sum[10m])) / sum(rate(..._count[10m])) > 1` for 15m;
histogram으로 바꾸면 p95), DB pool gauge, `ops_event` backlog 나이, `field_completeness_degraded` gauge(warning), AC-17(⑤).
run 실패·`analytics_refresh_lag`는 Telegram·plane watchdog가 이미 보므로 만들지 않는다.

**작업량 L**: 운영에서 지표 켜기, 지표 전용 Bearer 인증 신설, 신선도·키 gauge 신설, odroid 대상 수집 경로(방화벽 포함), 규칙·사본.

### 3. concierge(kor-travel-concierge, n150)

| 항목 | `origin/main`(23bd567) | #346 머지 뒤 |
|---|---|---|
| ① 지표 경로·인증 | API `GET /metrics`(`backend/main.py`, 기본 registry). `PROMETHEUS_METRICS_ENABLED=true` 기본. `require_prometheus_access`(`backend/ktc/core/security.py`): `PROMETHEUS_METRICS_API_KEY`가 있으면 `X-API-Key` 일치 필요, 없으면 `X-Forwarded-For`·`X-Real-IP`가 있으면 403, peer가 `PROMETHEUS_METRICS_ALLOWED_CIDRS`(기본 loopback·사설 대역) 안이어야 함. 컨테이너 8000 → 호스트 `12601`. mcp(12602)·code-server(127.0.0.1:12603)·frontend(12605)·legacy scheduler에는 경로 없음(`/api/v1/metrics`는 JSON) | 같음 |
| ① 지표 계열 | `ktc_` 접두어(기본 수집기 제거, `ProcessCollector(namespace="ktc")`만): `ktc_http_requests_total`(`method,path,status`), `ktc_http_request_duration_seconds`(histogram), `ktc_run_actions_total`(`action,result`), `ktc_crawl_runs{job_type,state}`(DB에서 30초마다, state `pending·running·done·failed·cancelled`), `ktc_crawl_run_errors{job_type,kind}`(failed run만, kind `network·youtube_quota·youtube_api·validation·unknown`), `ktc_geocode_provider_errors_total{provider,kind}`, `ktc_crawl_run_metrics_refresh_success`, `ktc_crawl_run_metrics_refresh_last_success_timestamp_seconds`, `ktc_ops_telemetry_records_total{sink,outcome}`. **주의**: geocode·ops telemetry counter는 Dagster run 프로세스에서 올라갈 가능성이 커 API `/metrics`에 보이지 않는다. **없는 것**: DB pool, LLM 호출 오류·지연·비용·quota, 공급원별 신선도, outbox, 비밀 복호화, AC-17 | 같음(지표 코드 변경 없음). legacy `scheduler/` 삭제 |
| ② 수집 상태 | job 없음(2026-09 옛 구성에서 target `up` 확인 기록이 concierge `docs/tasks.md`에 있으나 현 Manager 파생 설정에는 없다) | 같음 |
| ② Manager가 할 일 | registry `kor-travel-concierge-api`에 `metrics_path: /metrics` 한 줄 → job `kor-travel-concierge-api`, target `127.0.0.1:12601`, `host: n150`. 기본 CIDR 허용이 Prometheus(host network, docker-proxy 경유)를 받는다 — 착수 때 `up` 실측. 키를 쓰려면 `X-API-Key`는 파생기가 못 보내므로 concierge가 Bearer를 받게 바꾸고 `metrics_bearer_secret`로 | 같음 |
| ③ 기존 비-Prometheus 경보 | `backend/ktc/api/ops.py`가 공용 `ops.alert_delivery`·`failure_processor`로 Dagster run 실패 Telegram(location `KTC_DAGSTER_LOCATION`, `KTC_OPS_DAGSTER_BRIDGE_ENABLED` 운영 기본 **true**). plane watchdog가 concierge location을 본다 | 같음. 새로 `SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED` 503 handler, 키 미설정 기동 경고, 고르지 않은 LLM provider 키 읽기 실패 경고 — 모두 로그·응답뿐 |
| ④ 공용 모듈 | `prometheus_http`(`instrument_http`·`metric_route`·`gauge_refresh_loop`)·`ops.alert_delivery` | 핀 `ca529b50`, `secrets`·`provider_errors`·`outbound_rate`·`process_guard`·`retrying`·`pg_advisory` 추가. `sync_freshness`·`failure_cause` 미채택 |
| ⑤ AC-17 | 미채택(자체 `admin-identity.ts`가 모르는 역할을 조용히 버림) | **채택**: `admin-identity.ts`가 `useAdminRoles`, `AppShell.tsx`가 `AdminRolesNotice`. `onIssue`·지표 없음 |
| ⑥ 규칙 파일 | 없음 | 없음 |

**제안 규칙**(정본 `deploy/prometheus/alerts.yml` 신설, job `kor-travel-concierge-api`):

```yaml
groups:
  - name: kor-travel-concierge
    rules:
      # P1 — 수집 대상 다운. critical_alertnames에 올린다.
      - alert: KorTravelConciergeScrapeDown
        expr: up{job="kor-travel-concierge-api"} == 0
        for: 5m
        labels: {severity: warning}
      # P1 — 5xx 비율(하한 0.05 rps).
      - alert: KorTravelConciergeApi5xxRatio
        expr: |
          (sum(rate(ktc_http_requests_total{status=~"5.."}[5m]))
            / sum(rate(ktc_http_requests_total[5m])) > 0.05)
          and on() sum(rate(ktc_http_requests_total[5m])) > 0.05
        for: 10m
        labels: {severity: critical}
      # P1 — 작업 DB 지표 갱신 실패(API→DB 연결 문제의 대리 신호).
      - alert: KorTravelConciergeRunMetricsStale
        expr: time() - ktc_crawl_run_metrics_refresh_last_success_timestamp_seconds > 300
        for: 5m
        labels: {severity: critical}
      # P1 — 대기열 정체: pending은 있는데 running이 30분째 0(claim 경로 정지). run 실패는 Telegram이 본다.
      - alert: KorTravelConciergeQueueStuck
        expr: |
          sum(ktc_crawl_runs{state="pending"}) > 0
          and on() sum(ktc_crawl_runs{state="running"}) == 0
        for: 30m
        labels: {severity: warning}
      # P1(지표 신설, #346 뒤) — 비밀 키 문제로 503(SECRET_KEY_MISSING·SECRET_DECRYPT_FAILED).
      - alert: KorTravelConciergeSecretUnavailable
        expr: sum by (code) (increase(ktc_secret_unavailable_total[15m])) > 0
        labels: {severity: critical}
```

P2: 지연 p95(`histogram_quantile(0.95, sum by (le) (rate(ktc_http_request_duration_seconds_bucket[10m]))) > 3` for 15m, warning), LLM provider
오류·quota(run 프로세스 값이라 `ktc_crawl_run_errors`처럼 DB 파생 gauge로 내야 보인다; quota 소진만 경보 — 일반 실패는 Telegram),
`ktc_geocode_provider_errors_total`을 API에서 보이게 하거나 지우기, AC-17(⑤). `ktc_crawl_run_errors`로 실패 run 경보를 만들지 않는다(Telegram 중복).

**작업량 S**(P1 중 앞 넷은 registry 한 줄 + 규칙만, 비밀 counter 하나만 앱 코드).

## AC-17 역할 형식 오류 지표(PR #268 T-225) 적용성

[#268](https://github.com/digitie/kor-travel-common/pull/268)의 앱별 표는 Map·transport·concierge를 "미채택 · L · 보류(AC-17 채택 뒤)"로
적었다. **2단계 PR(#1685·#422·#346)이 머지되면 세 앱 모두 `useAdminRoles`·`AdminRolesNotice`를 채택하므로 그 행은 낡는다**
(`onIssue`는 셋 다 아직 미연결). 세 앱 모두 BFF + 지표는 Python API에만 있는 꼴이라 T-225의 (나)형 — Python 조각
(`{prefix}_admin_roles_issues_total{issue}`)을 API에 두고 BFF가 프록시 — 이 맞다. 접두어는 `kor_travel_map_`·`transport_`·`ktc_`.
경보는 T-225 계약 그대로 `increase(<prefix>_admin_roles_issues_total[1h]) > 0`(`for:` 없음, warning). 수집 job이 먼저라 세 앱 모두 **P2**,
작업량은 T-225 공용 조각이 나온 뒤 앱당 S.

## 앱 간 요약

| 앱 | 지표 노출(오늘) | 수집 job | 막는 점 | 기존 비-Prometheus 경보 | P1 경보 | 지표 신설 필요(P1) | 작업량 |
|---|---|---|---|---|---|---|---|
| Map | API `/metrics` 12701, Bearer 토큰(운영 fail-closed), HTTP·DB·pool 지표 풍부 | 없음 + 운영 literal `METRICS_ENABLED=false` | Manager C6c 계약 변경·토큰 보호 비밀 | run 실패 Telegram(브리지 운영 값 NOT_VERIFIED), sensor는 로그, plane watchdog | ScrapeDown·5xx·pool 대기·pool 임박·overflow | 없음 | M |
| transport | backend `/v1/ops/metrics` 12302(운영 꺼짐 추정), 관리 토큰+역할 header, HTTP 2계열(summary) | 없음 | Bearer 전용 인증 신설, n150→odroid 경로·방화벽, external 컨테이너 파생 확인 | run 실패 Telegram(브리지 운영 값 NOT_VERIFIED), **신선도·정지는 로그뿐**, plane watchdog | ScrapeDown·5xx·SyncStalled·KeysUnreadable | 신선도 gauge 2, 키 gauge 1 | L |
| concierge | API `/metrics` 12601(기본 켜짐), CIDR 허용, HTTP·run 상태·갱신 시각 | 없음 | 없음(registry 한 줄) | run 실패 Telegram(운영 기본 켜짐), plane watchdog | ScrapeDown·5xx·RunMetricsStale·QueueStuck·SecretUnavailable | 비밀 counter 1 | S |
| (PinVi) | API `/metrics` 12801 | `pinvi-api` 있음 | 규칙 정본·사본 없음(#919 진행) | — | 범위 밖 | — | — |

## 도입 순서

앱마다 같은 4단계다(weather·geo 선례, Manager `docs/weather-alerting.md` §3~5):

1. **수집 job**: (필요하면 앱 인증을 Bearer로 맞춘 뒤) Manager registry에 `metrics_path`(+`metrics_bearer_secret`·`metrics_interval`) →
   파생 `prometheus.yml` 재생성 → n150 적용 → `up{job=…} == 1` 실측.
2. **지표**: P1에 필요한 지표만 앱 PR로 추가하고 **배포까지** 마친다.
3. **규칙 정본**: 앱 저장소 `deploy/prometheus/alerts.yml` + promtool 시험(`promtool check rules`, 가능하면 `promtool test rules`).
   배포되지 않은 지표를 고르는 규칙(특히 `absent()`)은 넣지 않는다 — 거짓 경보.
4. **Manager 사본**: `config/prometheus/rules/<app>.yml`(머리 `# source: <repo>@<배포된 40자 sha> deploy/prometheus/alerts.yml`), job 이름 시험,
   `critical_alertnames`에 `<App>ScrapeDown` 추가, `prometheus` 재생성(`--force-recreate`).

권고 순서: **concierge → Map → transport**. concierge는 앱 코드 없이 P1 넷이 바로 된다(가장 싸다). Map은 지표가 이미 충분하고
Manager 계약 변경 하나가 남는다. transport는 일이 가장 크지만 **신선도·정지 경보가 로그에만 있는 공백이 가장 크므로**, 2단계
(신선도·키 gauge, Bearer 인증) 앱 PR은 concierge·Map과 나란히 먼저 시작한다. 각 앱의 1단계는 2단계 PR 머지(#1685·#422·#346)
뒤에 하는 것이 맞다 — 토큰·키 이름이 그 PR들에서 정렬된다.

## 구현 범위(착수 시)

- 앱별 지표 PR(위 "지표 신설 필요"), 규칙 정본 파일, Manager registry·사본·`critical_alertnames` PR.
- common 후보(소비자 2곳 이상일 때만): (가) `kortravelcommon.secrets` 읽기 실패를 세는 선택적 Prometheus hook(transport·concierge 둘이
  같은 gauge를 각자 만들지 않게), (나) `sync_freshness` 결과를 `{prefix}_sync_last_alive_age_seconds`·`_stall_threshold_seconds`로 내는
  collector helper(weather 형식, transport·Map), (다) runbook에 규칙 조각(ScrapeDown·5xx 비율 하한 포함)·promtool 시험 템플릿.
  경보 규칙 자체는 공용화하지 않는다.

## 범위 밖

PinVi 규칙(#919), Alertmanager 도입, Grafana 대시보드, Dagster run 실패의 Prometheus 재구현, odroid 자체 Prometheus.

## 예상 변경 파일

common: `docs/tasks/T-509-prometheus-alerts-map-transport-concierge.md`, `docs/tasks.md`(이 PR). 착수 시 (가)·(나)를 고르면
`packages/py/kor-travel-common/src/kortravelcommon/`의 해당 모듈·시험, `docs/architecture/failure-cause-labels.md`(신선도 지표 절), `CHANGELOG.md`.
앱·Manager 파일은 각 저장소 PR.

## 수용 기준

- 세 앱 각각 수집 job `up == 1`(n150 실측), P1 규칙이 앱 정본과 Manager 사본에 같은 sha로 있고 promtool·Manager 규칙 시험 통과.
- P1 규칙 어느 것도 Dagster run 실패·연속 실패를 다시 세지 않는다(Telegram·plane watchdog와 중복 없음).
- `ScrapeDown` 세 개가 Manager `critical_alertnames`에 있다.

## 검증 명령

`python3 -B -X utf8 tools/validate_plan.py`, `python3 -B -X utf8 tools/validate_document_links.py`(이 PR). 착수 시 각 저장소
`promtool check rules deploy/prometheus/alerts.yml`, Manager `pytest backend/tests/test_prometheus_rules.py backend/tests/test_prometheus_targets_are_derived.py`.

## Evidence

NOT_RUN(할 일 기록만 — 코드 읽기 조사, 실행·운영 실측 없음). 운영 값 미확인 항목: Map `OPS_BRIDGE_ENABLED`, transport
`PROMETHEUS_METRICS_ENABLED`·`OPS_BRIDGE_ENABLED`, odroid 방화벽 상태, concierge 기본 CIDR이 Prometheus 출발 주소를 받는지.

## Rollback

이 PR은 문서만 더한다. 착수 뒤에는 Manager registry의 `metrics_path`·규칙 사본을 지우면 수집·경보가 원래대로 돌아간다(앱 지표 추가는 additive).
