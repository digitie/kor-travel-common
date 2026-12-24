# 공용 운영 콘솔(ops console) 설계

- 정본 지위: 설계 정본(accepted, 소유자 2026-12-12). 구현 전이다 — 구현은 §13의 단계별 task로 연다.
- 날짜: 2026-12-12
- 결정 근거: [ADR-022](../adr/022-ops-live-websocket-protocol-and-fanout.md)(WS 실시간 채널·이벤트 원장·fan-out), [ADR-023](../adr/023-ops-telemetry-commonization-reopens-adr-020.md)(요청 ID·로그 레코드·호출 로그 공통화, ADR-020 #7 재개방)
- 관련 정본: [openapi](../standards/openapi.md)(S1~S3·M3·M4·M7), [ux-guide](../standards/ux-guide.md)(UX-G5 tone·UX-G6 위험 작업·UX-G8.3 JSON), [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)(관리자 셸), [ADR-015](../adr/015-common-shared-systems-scope.md)(공용 시스템 범위)

이 문서는 geo·map·transport·weather·pinvi 다섯 앱이 함께 쓰는 운영 콘솔의 화면 구조, 백엔드 계약, WebSocket 실시간 채널, common과 앱의 책임 경계, 단계별 채택 순서를 정한다. 2026-12-12 소유자 결정으로 **kor-travel-concierge가 여섯 번째 채택 앱(P1)**으로 더해졌다 — 다섯 앱을 전제로 쓴 문장(공용 Telegram bot 등)은 concierge를 포함해 읽는다(§13 "P1 Concierge", §13.2). 소유자가 검토한 목업(운영 개요·Dagster 카탈로그·job 상세·실행 상세·실패 알림·스케줄·센서·데이터셋 신선도·자원·실시간 지표·API 호출·로그)이 화면 범위의 입력이고, 소유자 결정은 "WS 만들자"다. 서비스가 공개 전이라 호환보다 설계를 우선한다(정확성 → 단일 정본 → 단순성 → 보안 → 확장성 → 실측 성능 → 호환성). 이 문서는 "무엇을 만드는가"의 정본이고, "왜 그 방식인가"는 ADR-022·ADR-023이 답한다.

## 목차

1. 현재 자산(조사 요약)
2. 원칙과 불변 조건
3. 정보 구조(IA)와 화면 → 데이터 대응
4. 백엔드 계약(REST)
5. WebSocket 실시간 채널
6. 이벤트 생산자
7. 지표 원천과 run ↔ 프로세스 대응
8. 실패 서명 알고리즘
9. 로그·요청 타임라인·호출 로그
10. 보안·가림(redaction)
11. 보존 기간
12. common과 앱의 책임 경계
13. 단계별 채택과 앱 채택 체크리스트
14. 실패 모드
15. 열린 질문

## 1. 현재 자산(조사 요약)

2026-12-12 각 저장소 `origin/main`에서 읽은 사실이다. 경로는 저장소 상대 경로이며 근거일 뿐 규범이 아니다.

### 1.1 common

| 자산 | 위치 | 이 설계에서의 쓰임 |
|---|---|---|
| `DagsterOperations`(실행 목록·스케줄·센서·코드 위치·요약 카드) | `packages/ui/src/dagster-operations.tsx` | 카탈로그·실행 목록 화면의 출발점. 스냅샷을 앱이 주입하는 구조를 유지하되 §4 계약 타입으로 바꾼다 |
| `DagsterRunControls`(강제 종료·재실행 확인 대화) | `packages/ui/src/dagster-workbench.tsx` | §4.9 `allowed_actions`·확인 단계가 대체한다 |
| `dagster-model.ts`(`runStatusLabel`·`isStalledRun`·`describeCron`·`formatElapsed`) | `packages/ui/src/dagster-model.ts` | 상태 라벨은 §2.3 단일 레지스트리로 옮긴다. 정체 판정·cron 설명은 유지 |
| `collection-pipeline.ts`(Map 운영 메뉴 순서·오류 이벤트 판정) | `packages/ui/src/collection-pipeline.ts` | "앱 확장 칸" 메뉴의 선례 |
| `VirtualTable` | `packages/ui/src/virtual-table.tsx` | 모든 목록 표 |
| `execute_run_action`·`run_actions`(코드 위치·저장소 확인 뒤 강제 종료·멱등 재실행) | `packages/py/.../dagster_ops.py` | §4.9 동작 실행의 Dagster 쪽 몸체. `uuid5` 고정 제출 키가 멱등성의 선례 |
| `failure_fingerprint`(`사유|첫 실패 step|예외 형식`, 원문 message 제외)·`FailureStreak`·`failure_breaker` | `packages/py/.../dagster.py` | §8 실패 서명의 출발점 |
| `bounded_request`(응답 상한·전체 deadline) | `packages/py/.../http.py` | Dagster 프록시·Manager 호출의 전송 몸체 |
| `stall.py`(정체 시계) | `packages/py/.../stall.py` | 센서 정체 경보 |

### 1.2 Map — 가장 완성된 선례

- **WS `/v1/ops/live`**(`packages/kor-travel-map-api/src/kortravelmap/api/routers/ops_live.py`). Next BFF `POST /api/auth/live-ticket`이 HMAC-SHA256 무상태 ticket(`ktm.ops-live.v1.<payload>.<sig>`, TTL 60초, `aud`·`sub`·`nonce`)을 발급하고, 브라우저는 그것을 `Sec-WebSocket-Protocol`로 보낸다. API는 `ops.ops_live_ticket_claims`(nonce 해시 PK, `ON CONFLICT DO NOTHING`)로 1회 사용을 강제한다. 연결 수명은 ticket 수명(60초)에 묶여 1분마다 재연결하며 재개(resume)가 없다.
- **생산 방식은 연결별 DB 폴링**이다. 연결마다 세션을 쥐고 2초(1~30초)마다 구독 topic별 SQL 스냅샷을 읽어 canonical JSON 비교로 바뀐 topic만 보낸다. 비용은 O(연결 × topic). 프레임은 TanStack Query 무효화 신호로만 쓰고 payload를 데이터로 쓰지 않는다. `dagster_runs` topic은 Dagster를 조회하지 않아 순수 Dagster 실패는 WS로 오지 않는다.
- **commit 시점 표식**: `alembic/versions/458_live_topic_commit_bump.py`는 긴 적재 transaction이 topic 행 잠금을 수십 분 쥐어 다른 쓰기가 lock timeout으로 실패한 사고(#1548)를 고쳤다. statement trigger는 `(pg_current_xact_id(), topic)` 표식만 남기고 `DEFERRABLE INITIALLY DEFERRED` constraint trigger가 commit 직전에 반영한다. **이 교훈이 §5.7 이벤트 원장 설계를 결정한다.**
- 클라이언트 `src/api/live.ts`: 재연결 1·2·5·10·30초, 3회 실패 뒤 polling 상태, 첫 정상 프레임 전 15초·이후 40초 무활동 감시, 순서 위반 시 재연결. 브라우저는 `NEXT_PUBLIC_KOR_TRAVEL_MAP_API` origin에 직접 붙는다(동일 origin 경유가 아니다). API 쪽 `Origin` 검사는 없다.
- `/v1/ops/pipeline/*`: 명명된 GraphQL operation(`KorTravelMapPipelineOverview` 등)을 `bounded_request`로 보낸다. 실행 목록은 keyset cursor. `allowed_actions` 필드는 없다. 인증은 BFF 공유 비밀 + actor 헤더, 서비스 토큰 `ops:read`·`ops:cancel` scope.
- 로그: `ops.system_log`·`ops.api_call_log`(인바운드, 기본 꺼짐), cursor는 `{"v":1,"kind","at","key"}` base64url(서명 없음 — S3 미준수). 보존·삭제 job이 없다. 아웃바운드 호출 로그 표가 없다.
- 실패 경보: `record_dagster_run_failure`가 run별로 `system_log` 한 행. 서명 묶음·ack·mute가 없고 Telegram 경보도 없다.
- 프로세스: API는 uvicorn 단일 프로세스(`--workers` 없음).

### 1.3 다른 앱

기준 커밋: pinvi `68806db0`, transport `bd46e0fd`, weather `2db11dad`, geo `e49590b`, concierge `612c1cb`(2026-12-12 추가).

| 앱 | 운영 자산 | 이 설계와의 관계 |
|---|---|---|
| PinVi | **요청 타임라인** `GET /admin/debug/request/{request_id}`(`apps/api/app/services/admin_request_timeline.py`): 로컬 4원천(`api_call_log`·`admin_audit_log`·위치 감사·메일 큐)과 Map `system-logs`·`api-call-logs`를 `request_id`로 합치고 원천별 `ok`·`degraded`, 전체 `ok`·`partial`. 페이지 없음 | §9.3 앱 간 타임라인의 선례. 원천별 상태 → `meta.sources` |
| PinVi | **아웃바운드 호출 로그** `api_call_logging`(이름과 달리 인바운드가 아니라 httpx hook): 호출 지점 약 20곳, 프로세스별 메모리 큐(1024·배치 100·0.25초)로 손실 허용 기록, 넘치면 버리고 Prometheus로 셈. URL은 `sanitize_url`로 가림. 표 `app.api_call_log`(BRIN). 보존 없음 | §9.4 common 호출 로그 훅의 출발점(이식 원천) |
| PinVi | debug logs `GET /admin/debug/logs/{system,api-calls}`: Map 로그를 cursor 그대로 중계, `stream/status`는 polling 5초 고정(SSE·WS 없음) | `log.tail`이 대체 |
| PinVi | **자체 Dagster instance**(`pinvi_dagster`, 공용 instance 아님). `GET /admin/etl/summary` 읽기 전용, 화면은 common `DagsterOperations`를 30초 polling | 브리지는 PinVi instance를 읽는다 |
| PinVi | 기존 **trip WS** `WS /ws/trips/{trip_id}`(ADR-035): 프로세스 내 broker라 `PINVI_API_WORKERS=1` 고정, envelope `{type, trip_id, actor_user_id, ts, version, payload}`, 4400·4401·4403·4408·4429, 초당 5·분당 60 메시지, 연결 200/프로세스 | 사용자 기능이라 이 채널과 분리한다. 운영 채널은 같은 close code 어휘를 쓴다 |
| PinVi | 인증: HS256 JWT 쿠키(`pinvi_access`)·`token_version`, 역할 `user·admin·operator·cpo`, 권한 없으면 404로 숨김. Telegram은 사용자 알림 outbox뿐(운영 경보 아님) | ticket은 API가 발급(세션이 API에 있음) |
| Transport·Weather | Next `/api/dagster/graphql`(명명 operation만, 서버 상수 문서, 여분 키 400, scope = 저장소 selector + `dagster/code_location` tag) | §4.10 명명 operation 레지스트리의 선례 |
| Transport·Weather | Next `/api/dagster/console`: `catalog`·`detail`·`requestStatus`·`action`, 동작 `launch·retry·cancel·startSchedule·stopSchedule·startSensor·stopSensor`, **결과 `accepted·unchanged·blocked·unknown·rejected`**, 클라이언트 UUID `requestId` → `sha256(location+"\n"+id)` 파생 제출 키로 `launchIdempotentRun`, run tag `kortravel/admin-request`·`admin-retry-of`·`admin-actor`. 감사는 stdout JSON 한 줄 | §4.9 동작 계약의 선례(결과 5종·상태 확인 그대로 채택, 감사는 표로) |
| Transport | `raw_api_responses`: 원천 응답 본문 전체를 수집 run에 묶어 보관(파싱 재처리용), 요청 매개변수 가림, 고속도로 원천만 35·100일 삭제 | 데이터 원천 보관이라 호출 로그와 목적이 다르다. `ops_call_log`가 참조만 한다 |
| Transport·Weather | 실행 상세는 진행 중·탭 보임일 때 5초 polling, 나머지 30~60초. WS·SSE 없음. Weather는 Valkey를 상세 상태 캐시로 씀 | |
| Geo | `/v1/ops/dagster/{summary, runs/{id}, run-failures, runs/{id}/ack, runs/{id}/action}`. `allowed_actions: ["force-cancel","reexecute"]`(문자열 목록, `destructive_admin` 역할일 때만, common `run_actions` 판정), 확인 1단계, 클라이언트 request id 없음(서버 `uuid5` 고정 키). 실패 원장 `ops.run_failure_alerts`(run별, ack는 시각만·actor 없음) | `allowed_actions`를 객체 목록(tier·disabled_reason)으로 바꾸고 ack를 서명 단위로 옮긴다 |
| Geo | 유일한 **SSE**: 작업·업로드 진행(`text/event-stream`, DB 2초 polling, 바뀔 때만) | 앱 확장 topic(`x.geo.*`)으로 옮길 수 있다(필수 아님) |
| Concierge | **공용 Dagster plane**(Manager ADR-54)에 code location 하나(`ktc.dagster.definitions`, 저장소 `__repository__`). job 5개(`concierge_interactive`·`concierge_batch` — 도메인 큐 `crawl_runs` 행 하나를 claim해 run 하나, `concierge_source_scan`·`concierge_feature_exports`·`concierge_admin_region_refresh` — 유지보수), sensor 3개(`concierge_dispatch`·`concierge_recovery`·`concierge_maintenance`), schedule 없음. API는 Dagster SDK를 import하지 않고 `GET /admin/dagster/summary`가 GraphQL 한 문서를 `bounded_request`로 읽는다(화면 `/dagster`, common `DagsterOperations`) | 브리지는 공용 webserver에서 concierge code location만 읽는다. 업무 진행은 Dagster run이 아니라 `crawl_runs`(상태·단계 로그 JSON)가 정본이라 그 화면은 앱 확장 칸 |
| Concierge | 관리자 화면: Next.js BFF가 세션(비밀번호 해시 로그인)을 쥐고 `/api/v1/[...path]`를 API로 중계(`KTC_ADMIN_PROXY_SECRET` + actor 헤더). API의 `/admin/*`는 BFF 전용, 공급 GET은 `X-API-Key` `read|admin` scope | ticket은 BFF가 발급(Map과 같은 모양) |
| Concierge | 로그·호출: system 로그 표·요청 ID 미들웨어 없음(작업별 `crawl_runs` 단계 로그, `audit_logs`, 로그인 이벤트만). Prometheus `/metrics`(`ktc_*`). 아웃바운드: Gemini·DeepSeek는 **동기 `requests`**, YouTube Data API·geo REST·Dagster는 `httpx`, 장소·지오코딩은 `python-places-api`·`python-vworld-api` 클라이언트, RustFS는 `boto3`. ETL 호출 대부분은 API가 아니라 **Dagster run worker 프로세스**에서 난다 | `ops_call_log`는 run worker에도 sink가 있어야 한다. `requests` 호출은 hook이 없어 `build_call_record` + sink로 직접 기록 |
| 모두 | API는 uvicorn **단일 프로세스**(gunicorn 없음). **LISTEN/NOTIFY 사용처 없음**. 요청 ID는 PinVi·Geo·Map이 `X-Request-ID`, Transport·Weather 콘솔은 자체 `requestId` | 지금은 프로세스당 tailer = 앱당 tailer 하나 |

### 1.4 플랫폼(Manager·공유 인프라)

- **Manager API**(두 호스트 모두, 포트·주소는 Manager `docs/ports.md`가 정본): `/api/v1/containers`·`/containers/{id}/metrics?hours=N`(CPU·메모리·block IO, SQLite `metrics` 표 10초 수집·30일 보존)·`/system/disk-usage`·WS `/api/v1/ws/status`. **모두 관리자 세션 쿠키 전용이고 서비스 간 토큰이 없다.** 호스트 CPU·메모리·PSI API는 없다(plane watchdog가 statvfs·`/proc/pressure/io`를 읽지만 경보로만 낸다).
- **Prometheus 스택**: Prometheus·Grafana는 n150만, cAdvisor는 두 호스트, node-exporter는 **odroid만**(n150은 Manager 결정에 따라 없음). scrape 15초. 배치·포트는 Manager `docs/ports.md`·`docs/platform-topology.md`가 정본이다.
- **Dagster run launcher는 `DefaultRunLauncher`**다. run worker는 code-server 컨테이너 안의 자식 프로세스(multiprocessing spawn)이며 **run마다 컨테이너가 없다**. run은 `dagster/code_location` tag로 code-server 컨테이너까지만 대응된다.
- **Valkey**: 공유 Valkey는 없다. Map(API·code-server 전용)과 Weather(상세 상태 캐시)가 각자 자기 Valkey를 쓴다.
- **공유 Postgres**: `kor-travel-shared-postgres` 한 instance(호스트별)에 앱마다 DATABASE가 따로 있다(geo·map·pinvi·transport·weather·각 dagster DB·`dagster_shared`). 같은 instance라는 사실이 §7.1의 권한 설계를 정한다.
- **서비스 origin 레지스트리**: Manager `config/docker-targets.yml`(ADR-58)이 정본이다. YAML 파일이며 HTTP로는 관리자 전용 `GET /api/v1/targets`뿐이다.
- 이 문서의 `host` 값(`n150`·`odroid`)은 표시용 불투명 라벨이다. 주소는 계약·문서에 두지 않는다(AGENTS §6-2).

## 2. 원칙과 불변 조건

### 2.1 설계 원칙

1. **앱마다 하나의 콘솔, 공용 셸과 공용 계약.** 각 앱의 관리자 화면 안에 공용 화면(§3)을 두고 앱 고유 화면은 같은 셸의 "앱 확장 칸"에 둔다. 브라우저는 자기 앱 origin에만 붙는다(§5.11). 앱 간 데이터가 필요한 화면(요청 타임라인)은 서버 간 조회로 합친다.
2. **서버가 판정하고 UI는 표시한다.** 가능한 동작·확인 단계·비활성 이유(`allowed_actions`), 정체 추정, 실패 서명, 가림은 서버가 계산한다. UI 숨김은 방어선이 아니다(UX-G6.6).
3. **모르는 값은 모른다고 표시한다.** 원천 하나가 실패하면 그 원천의 값만 `unavailable`·`stale`로 내리고 화면 전체를 실패시키지 않는다(`meta.sources`, §4.2). 마지막 값을 정상값처럼 보이지 않는다(AGENTS §6-10).
4. **실시간은 원장에서 나온다.** WS 이벤트는 앱 DB의 이벤트 원장(`ops_event`)에 commit된 행만 보낸다. 원장에 없는 것은 보내지 않는다(§5.7). 이 하나의 원장이 WS·polling 대체·재개의 공통 원천이다.
5. **비싼 원천은 한 번만 읽는다.** Dagster·Manager·`pg_stat_activity` 조회는 프로세스(또는 앱 전체의 leader) 하나가 읽고 여러 연결에 나눈다. 연결 수에 비례하는 조회를 두지 않는다(Map 현행 O(연결 × topic)을 대체).

### 2.2 화면 공통 규칙

| 규칙 | 내용 |
|---|---|
| 시각 | 모든 시각은 KST로 표시한다. API는 `+09:00` offset이 붙은 ISO 8601(M7), 지속 시간은 정수 `*_ms`. 상대 시각("3분 전")은 절대 시각을 `title`로 함께 둔다 |
| 상태 라벨·tone | §2.3 단일 레지스트리만 쓴다. enum 원문 렌더 금지(UX-G5.2) |
| 로그 수준 | 5단계 `DEBUG`·`INFO`·`WARNING`·`ERROR`·`CRITICAL`(Python logging과 같은 이름). Dagster 수준도 이 다섯으로 정규화한다 |
| 목록 | keyset cursor(S2·S3). 서버가 서명한 opaque cursor, `page_size` 기본 50·최대 200, `include_total`은 opt-in. offset 변형은 쓰지 않는다 |
| JSON 보기 | 모든 상세에는 "JSON 보기" 모달이 있다(UX-G8.3). 서버가 가린 값을 그대로 보여 주고, 클라이언트는 같은 규칙으로 한 번 더 가린다(§10, 이중 방어) |
| 교차 링크 | run ↔ job ↔ 실패 서명 ↔ 로그 ↔ 요청 타임라인 ↔ 호출 ↔ 데이터셋은 모두 링크로 잇는다. 링크 대상 식별자는 §4의 안정 키(`run_id`·`job_key`·`signature`·`request_id`·`call_id`·`dataset_key`) |
| 실시간 표시 | 연결 상태 배지(`live`·`reconnecting`·`polling`·`offline`)를 상단 바 오른쪽에 둔다. `polling`·`offline`에서는 마지막 갱신 시각을 함께 보인다 |
| 확인 단계 | §4.9의 0~3단계. 서버가 내려 준 단계만 쓴다 |

### 2.3 상태 레지스트리(단일 정본)

`@kor-travel/ui`의 `ops-status.ts` 하나가 `(domain, status) → {label, tone}`을 갖는다. tone은 UX-G5.1 다섯 가지다. 같은 한글 라벨은 같은 tone이다(테스트로 잠근다 — 아래 표가 그 조건을 지킨다). 동시에 성립할 수 있는 성질(override·tick 지연·격리·cooldown)은 상태 값이 아니라 **플래그**로 따로 표시한다. 처음 보는 값은 `{label: 원문, tone: "neutral"}`과 개발 경고로 처리한다.

| domain | 값 → 라벨(tone) |
|---|---|
| `run` | `QUEUED` 대기 중(info) · `NOT_STARTED` 시작 전(info) · `STARTING` 시작 중(info) · `STARTED` 진행 중(info) · `CANCELING` 취소 중(warning) · `SUCCESS` 성공(success) · `FAILURE` 실패(destructive) · `CANCELED` 취소됨(neutral) |
| `run` 파생 | `STALLED` 정체 의심(warning) — 서버 판정(§4.5 `stall`) |
| `step` | `PENDING` 차례 대기(neutral) · `RUNNING` 진행 중(info) · `RETRYING` 재시도 대기(warning) · `SUCCEEDED` 성공(success) · `FAILED` 실패(destructive) · `SKIPPED` 건너뜀(neutral) |
| `schedule`·`sensor` | `RUNNING` 사용(success) · `STOPPED` 중지(neutral) |
| `freshness` | `fresh` 신선(success) · `due` 갱신 임박(info) · `stale` SLA 초과(warning) · `failing` 연속 실패(destructive) · `unknown` 확인 불가(warning) |
| `flag`(배지, 여러 개 가능) | `override` 코드 기본값과 다름(warning) · `overdue` tick 지연(warning) · `held` 동결·순환 중(info) · `quarantined` 격리(warning) · `cooldown` 대기 시간(info) · `quota_exhausted` 한도 소진(warning) |
| `source` | `ok` 정상(success) · `stale` 오래됨(warning) · `unavailable` 확인 불가(warning) |
| `action_result` | `accepted` 접수됨(success) · `unchanged` 변경 없음(neutral) · `blocked` 막힘(warning) · `unknown` 결과 미확정(warning) · `rejected` 거부됨(destructive) |
| `alert` | `open` 열림(destructive) · `acked` 확인함(warning) · `muted` 음소거(neutral) · `resolved` 해소(success) |
| `delivery` | `sent` 보냄(success) · `failed` 실패(destructive) · `suppressed` 억제(neutral) · `disabled` 꺼짐(neutral) · `pending` 전송 대기(info) |
| `tick` | `STARTED` 진행 중(info) · `SUCCESS` 성공(success) · `FAILURE` 실패(destructive) · `SKIPPED` 건너뜀(neutral) |
| `location` | `LOADING` 불러오는 중(info) · `LOADED` 정상(success) |
| `location` 파생 | `LOAD_ERROR` 로드 오류(destructive) — 서버 값이 아니라 `error_code`가 있을 때의 UI 판정(`STALLED`와 같은 파생) |
| `log_level` | `DEBUG`(neutral) · `INFO`(info) · `WARNING`(warning) · `ERROR`(destructive) · `CRITICAL`(destructive) |
| `http` | UX-G5.4: 2xx neutral · 3xx info · 4xx warning · 5xx destructive |

geo의 `CANCELLED → warn`은 UX-G5 C9가 보류한 값이라 바꾸지 않는다. geo는 채택 PR이 도메인 의미를 판정할 때까지 `run` domain의 앱 덮어쓰기(`CANCELED` warning)를 쓴다. 덮어쓰기는 레지스트리의 명시적 앱 확장 표로만 허용한다.

## 3. 정보 구조(IA)와 화면 → 데이터 대응

### 3.1 메뉴

공용 셸([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md))에서 1~8은 **수집 파이프라인**, 9~10은 **모니터링**, 앱 전용 링크는 **앱 확장 칸**(그룹 id `ops-extensions`) 순으로 둔다. "앱 확장 칸"은 설계 용어이고 메뉴에 보이는 이름은 앱이 `extensionsLabel`로 정한다(기본 `운영 도구`). job·실행 상세는 메뉴를 추가하지 않고 Dagster 카탈로그를 선택한다. 앱이 제공하지 않는 화면은 메뉴에서 빠진다(`collectionPipelineItems`와 같은 capability 방식).

| # | 화면 | 경로(앱 관리자 기준, 권장) | capability |
|---|---|---|---|
| 1 | 운영 개요 | `/ops` | `overview` |
| 2 | Dagster 카탈로그 | `/ops/dagster` | `dagster` |
| 3 | job 상세 | `/ops/dagster/jobs/[jobKey]` | `dagster` |
| 4 | 실행 상세 | `/ops/dagster/runs/[runId]` | `dagster` |
| 5 | 실패 알림 | `/ops/failures` | `failures` |
| 6 | 스케줄·센서 | `/ops/schedules` | `dagster` |
| 7 | 데이터셋 신선도 | `/ops/datasets` | `datasets` |
| 8 | 자원·실시간 지표 | `/ops/resources` | `resources` |
| 9 | API 호출 | `/ops/calls` | `calls` |
| 10 | 로그·요청 타임라인 | `/ops/logs` | `logs` |
| — | 앱 확장 칸(메뉴 이름은 앱이 정함, 기본 `운영 도구`) | `/ops/x/<app-section>` | 앱 소유 |

[수집 화면](schedule-settings.md)은 6 다음에 "수집 일정"으로 둔다. 권장 경로는 `/ops/collections`이고 `opsMenuGroups({ collections })`에 경로를 넘긴 앱에만 보인다.

### 3.2 화면 → 데이터 대응

각 행의 "REST"는 첫 화면 스냅샷, "WS topic"은 그 뒤 갱신이다. 스냅샷 응답의 `meta.live_cursor`로 구독하면 스냅샷과 실시간 사이에 빈틈이 없다(§5.6).

| 화면 | 구성 요소 | REST(§4) | WS topic(§5.4) | 원천 |
|---|---|---|---|---|
| 운영 개요 | 열린 실패 서명 수·진행 중 run·정체 run·SLA 초과 데이터셋·의존성 상태·호스트 압력 요약·최근 동작 | `GET {ops}/overview` | `dagster.run`·`failure.signature`·`dataset.freshness`·`dependency.health`·`action` | 원장·Dagster 브리지·Manager |
| Dagster 카탈로그 | 코드 위치(로드 상태), job·asset·schedule·sensor 수, job별 최근 20회 띠, 성공률, 평균·p95 소요, 다음 실행, asset 신선도 | `GET {ops}/dagster/catalog` | `dagster.run`·`dagster.schedule`·`dagster.location` | Dagster GraphQL(브리지 캐시)·원장 집계 |
| job 상세 | 정책(동시성 키·tag·max runtime·재시도 정책·스케줄), op 그래프, 소요 추이, 실패 원인 분포(서명별), 트리거 분포(schedule·sensor·수동·재실행), 자원 사용(실행별 최대 CPU·RSS), 연결 asset, 실행 이력 | `GET {ops}/dagster/jobs/{job_key}`·`GET {ops}/dagster/runs?job_key=` | `dagster.run`(`job_key` 필터) | GraphQL `pipelineOrError`·`ops_run_summary`(소요·트리거·최대 CPU·RSS, §6.1) |
| 실행 상세 | 실시간 경과, step 간트, 실시간 CPU·메모리·DB lock 대기·네트워크, 정체 원인 추정, 실패 원인 사슬(run → step → 예외 → 상위 응답), 재시도 시각, 같은 서명 횟수, 동작(단계별 확인), 이벤트 로그(오류만 보기·step 묶음·cursor), JSON 창 | `GET {ops}/dagster/runs/{run_id}`·`.../events`·`.../stall` | `dagster.run`·`dagster.step`·`dagster.run_log`(`run_id`)·`metrics.run`(`run_id`, 휘발) | GraphQL `runOrError`·`logsForRun`·`pg_stat_activity`·프로세스 표본(§7) |
| 실패 알림 | 서명별 묶음(첫·마지막 발생, 횟수, 영향 job), ack 메모, 24시간 음소거, CANCELED 포함 토글, Telegram 전달 상태 | `GET {ops}/failures?include_canceled=`·`POST {ops}/actions`(`failure.ack`·`failure.mute`) | `failure.signature` | 원장 `ops_failure_signature`(§8) |
| 스케줄·센서 | 행별 켜기·끄기, 코드 기본값 vs 운영 override 불일치, tick 지연 경보, 동결·순환(freeze·rotation) 상태 | `GET {ops}/dagster/schedules` | `dagster.schedule`·`dagster.sensor` | GraphQL `schedulesOrError`·`sensorsOrError`(`defaultStatus`·`scheduleState`)·앱 hold 원천 |
| 데이터셋 신선도 | 설정 주기 vs 실제, SLA, 연속 실패, cooldown·quota, 격리·완결성, 정책 revision, dry-run 갱신 | `GET {ops}/datasets`·`POST {ops}/actions`(`dataset.refresh`, `dry_run`) | `dataset.freshness` | 앱 데이터셋 레지스트리(앱 소유) |
| 자원·실시간 지표 | 호스트(n150·odroid) CPU·메모리·디스크·IO PSI, Dagster 컨테이너, 동시성 slot·pool, DB 긴 transaction·lock·vacuum, Valkey(있는 앱만), 디스크 | `GET {ops}/resources` | `metrics.host`·`metrics.container`(휘발)·`db.pressure` | Manager/Prometheus(§7)·Dagster `instance.concurrencyLimits`·`pg_stat_*` |
| API 호출 | 아웃바운드(상위 API별 quota 막대·오류율·지연), 인바운드 요청, 요청 탐색기, 의존성 상태 | `GET {ops}/calls/outbound`·`/calls/inbound`·`/calls/{call_id}`·`/dependencies` | `call.outbound`(분 단위 집계)·`dependency.health` | `ops_call_log`(§9)·앱 quota 원천 |
| 로그 | system·run·audit·request 탭, 앱을 가로지르는 요청 타임라인, 실시간 tail(일시정지) | `GET {ops}/logs?source=`·`GET {ops}/timeline/{request_id}` | `log.tail`(`source`·`min_level` 필터) | `ops_log`·Dagster event log·`ops_action`·`ops_call_log` |

## 4. 백엔드 계약(REST)

### 4.1 경로

`{ops}`는 앱이 정하는 운영 접두다. 권장은 `/v1/ops`(map·geo·transport·weather)이고 PinVi는 자기 관리자 접두 아래에 둔다. 아래 접미사는 모든 앱이 같다. 앱이 제공하지 않는 capability의 경로는 두지 않는다(404). `GET {ops}/capabilities`는 제공 capability 목록과 계약 버전을 돌려준다.

| 메서드·경로 | 용도 | capability |
|---|---|---|
| `GET {ops}/capabilities` | 제공 화면·topic·동작 목록, 계약 버전(`ops_contract: 1`) | 필수 |
| `GET {ops}/overview` | 개요 카드 | `overview` |
| `GET {ops}/dagster/catalog` | 코드 위치·job·asset·schedule·sensor 요약과 job별 통계 | `dagster` |
| `GET {ops}/dagster/jobs/{job_key}` | job 상세 | `dagster` |
| `GET {ops}/dagster/runs` | 실행 목록(`job_key`·`status`·`signature`·`started_from`·`started_to`·cursor, S4) | `dagster` |
| `GET {ops}/dagster/runs/{run_id}` | 실행 상세 | `dagster` |
| `GET {ops}/dagster/runs/{run_id}/events` | 이벤트 로그(`min_level`·`step_key`·`errors_only`·cursor) | `dagster` |
| `GET {ops}/dagster/runs/{run_id}/stall` | 정체 원인 추정(요청 시점 계산) | `dagster` |
| `GET {ops}/dagster/runs/{run_id}/metrics` | 실행 중 표본(최근 N분, 휘발 ring) | `resources` |
| `GET {ops}/dagster/schedules` | 스케줄·센서·override·hold | `dagster` |
| `GET {ops}/failures` | 실패 서명 묶음(`include_canceled`·`state`·cursor) | `failures` |
| `GET {ops}/failures/{signature}` | 서명 상세(발생 run 목록 포함) | `failures` |
| `GET {ops}/datasets` | 데이터셋 신선도 | `datasets` |
| `GET {ops}/resources` | 호스트·컨테이너·slot·DB·Valkey·디스크 | `resources` |
| `GET {ops}/calls/outbound` | 상위 API별 집계·quota | `calls` |
| `GET {ops}/calls/inbound` | 인바운드 요청 목록 | `calls` |
| `GET {ops}/calls/{call_id}` | 호출 한 건(가린 요청·응답 요약) | `calls` |
| `GET {ops}/dependencies` | 의존 서비스 상태 | `calls` |
| `GET {ops}/logs` | 로그(`source=system|run|audit|request`, `min_level`, `q`, cursor) | `logs` |
| `GET {ops}/timeline/{request_id}` | 요청 타임라인(앱 간 병합, §9.3) | `logs` |
| `POST {ops}/actions` | 동작 실행(§4.9) | 동작별 |
| `GET {ops}/actions/{action_id}` | 동작 상태 확인 | 동작별 |
| `POST {ops}/actions/{action_id}/recover` | `unknown` 결과의 재확인·복구 | 동작별 |
| `POST {ops}/live/ticket` | WS ticket 발급(BFF가 대신 발급할 수 있다, §5.2) | `live` |
| `WS {ops}/live` | 실시간 채널(§5) | `live` |
| `GET {ops}/live/events` | polling 대체(같은 envelope, §5.10) | `live` |

2026-12-17 화면 동등성 보강으로 `GET {ops}/actions`(대상별 감사 이력)·`POST {ops}/actions/{action_id}/resolve`(운영자 확정)·`GET {ops}/datasets/{dataset_key}`·`GET {ops}/work-items`·`GET {ops}/work-items/{kind}/{item_id}`(`/events`)·`GET {ops}/panels`가 더해졌다. 모양과 이유는 [ops console parity](ops-console-parity.md) §3이 정본이다.

ack·mute는 별도 경로가 아니라 `POST {ops}/actions`의 `failure.ack`·`failure.mute`·`failure.unmute` 동작이다. 모든 쓰기는 한 경로·한 멱등 규칙·한 감사 기록을 탄다.

### 4.2 envelope

성공은 S1 `{data, meta}`, 오류는 M3 `application/problem+json`이다. 운영 표면은 다음을 더한다.

```json
{
  "data": { "items": [] },
  "meta": {
    "request_id": "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77",
    "duration_ms": 41,
    "generated_at": "2026-12-12T10:15:02.114+09:00",
    "page": { "page_size": 50, "next_cursor": null },
    "live_cursor": "8812734",
    "sources": [
      { "name": "dagster", "status": "ok", "checked_at": "2026-12-12T10:15:01.900+09:00" },
      { "name": "prometheus", "status": "unavailable", "checked_at": "2026-12-12T10:14:31.000+09:00", "reason": "TIMEOUT" }
    ]
  }
}
```

- `live_cursor`: 이 스냅샷을 읽은 시점의 원장 high-water(`ops_event.seq`, 10진 문자열). 이 값으로 구독하면 빈틈이 없다(§5.6). 원장과 무관한 응답에는 없다.
- `generated_at`·`live_cursor`·`sources`는 S1 `meta`에 대한 additive 확장이다. common [openapi](../standards/openapi.md) S1 예시·설명에 운영 표면 확장으로 등록하는 일을 P0 task에 둔다(이 PR은 표준 문서를 고치지 않는다).
- `sources[]`: 응답에 섞인 원천별 상태(§2.1-3). `status`는 §2.3 `source` domain. `reason`은 오류 분류 코드(UPPER_SNAKE)이고 원문 예외 message는 싣지 않는다.
- cursor는 S3: `{v, kind, fingerprint(정렬·필터), key(keyset 값), kid}`를 HMAC-SHA256으로 서명한 opaque 문자열. 위조·다른 질의 재사용은 422 `CURSOR_TAMPERED`. 서명 키는 앱 비밀이며 `kid`로 교체를 지원한다(새 키로 서명, 옛 키는 검증만 한 주기 유지). 코덱은 common `ops.cursor` 하나다(ADR-020이 C6 pagination을 T-508로 미뤘지만 운영 표면 한정으로 이 설계가 먼저 쓴다). Map 로그 cursor(서명 없음)는 채택 때 바꾼다.

### 4.3 공통 타입

계약 모델(Pydantic 정본·JSON Schema·TS 생성 타입)의 이름은 모두 `Ops`로 시작한다(2026-12-12). 앱이 자기 `PageMeta`·`Problem`과 함께 ops 모델을 OpenAPI에 넣어도 schema 이름이 부딪히지 않게 하는 규칙이다.

```text
Instant      = string  # ISO 8601, +09:00 offset (M7)
DurationMs   = integer
Seq          = string  # 10진 bigint (JS 2^53 안전)
JobKey       = "<code_location>:<job_name>"           # 앱 안에서 유일
OpsSourceStatus = { name, status: ok|stale|unavailable, checked_at: Instant, reason?: CODE }
OpsAllowedAction = { action: string, tier: 0|1|2|3, disabled_reason: CODE|null,
                  confirm_phrase?: string, label_key?: string, dry_run?: bool }
```

`disabled_reason`이 null이 아니면 버튼은 보이되 비활성이고 이유를 레지스트리 문구로 보인다. 목록에 없는 동작은 표시하지 않는다.

### 4.4 Dagster 카탈로그

```json
{
  "data": {
    "locations": [
      { "name": "kor_travel_map", "load_status": "LOADED", "error_code": null,
        "updated_at": "2026-12-12T09:58:00+09:00",
        "jobs": [
          { "job_key": "kor_travel_map:feature_sync", "name": "feature_sync", "label": "Feature 동기화",
            "last_runs": [ { "run_id": "…", "status": "SUCCESS", "started_at": "…", "duration_ms": 812000 } ],
            "stats_7d": { "runs": 42, "success_rate": 0.952, "avg_ms": 790000, "p95_ms": 1210000 },
            "next_run_at": "2026-12-12T11:00:00+09:00", "schedule_names": ["feature_sync_hourly"],
            "open_signatures": 1 }
        ],
        "asset_count": 118, "schedule_count": 9, "sensor_count": 6,
        "assets_stale": 3 }
    ]
  },
  "meta": { "...": "…" }
}
```

- `last_runs`는 최근 20회(오래된 → 최신). `stats_7d`는 원장 run 요약 표(`ops_run_summary`, §6.2)에서 계산한다. Dagster를 job마다 조회하지 않는다.
- 다른 앱 코드 위치는 보이지 않는다(공용 Dagster instance, §4.10 scope).

### 4.5 실행 상세

```json
{
  "data": {
    "run": {
      "run_id": "5f0c…", "job_key": "kor_travel_map:feature_sync", "status": "STARTED",
      "created_at": "…", "started_at": "…", "ended_at": null, "elapsed_ms": 1840000,
      "max_runtime_ms": 21600000, "trigger": { "kind": "schedule", "name": "feature_sync_hourly" },
      "parent_run_id": null, "root_run_id": null, "attempt": 1,
      "tags": { "dagster/partition": "2026-12-12" },
      "process": { "container": "kor-travel-map-dagster-code-server-latest", "pid": 4123, "host": "n150" }
    },
    "steps": [
      { "step_key": "fetch", "status": "SUCCEEDED", "started_at": "…", "ended_at": "…",
        "attempts": [ { "n": 1, "started_at": "…", "ended_at": "…", "status": "FAILED", "error_class": "ReadTimeout" },
                      { "n": 2, "started_at": "…", "ended_at": "…", "status": "SUCCEEDED" } ] }
    ],
    "stall": { "suspected": false, "basis": "max_runtime", "threshold_ms": 21600000 },
    "failure": null,
    "signature": null,
    "same_signature_count_30d": null,
    "event_cursor": "…",
    "allowed_actions": [
      { "action": "run.cancel", "tier": 2, "disabled_reason": null },
      { "action": "run.force_terminate", "tier": 3, "disabled_reason": null, "confirm_phrase": "5f0c1a2b" },
      { "action": "run.reexecute", "tier": 1, "disabled_reason": "RUN_NOT_FINISHED" }
    ]
  },
  "meta": { "live_cursor": "8812734", "sources": [ "…" ] }
}
```

실패한 run의 `failure`는 원인 사슬이다. 바깥에서 안으로 쌓는다.

```json
{
  "reason": "STEP_FAILURE",
  "chain": [
    { "level": "run",       "code": "STEP_FAILURE", "at": "…" },
    { "level": "step",      "step_key": "fetch", "attempt": 3, "at": "…" },
    { "level": "exception", "class": "httpx.HTTPStatusError", "message": "<가린 원문 1줄, 300자 상한>",
      "app_frame": "kortravelmap.providers.kma:fetch_forecast", "sqlstate": null },
    { "level": "upstream",  "call_id": "c_01…", "target": "data-go-kr", "operation": "getVilageFcst",
      "status": 429, "result_code": "22", "quota_state": "exhausted" }
  ]
}
```

- `upstream` 고리는 그 step 실행 중 마지막 실패 아웃바운드 호출(§9.2 `ops_call_log`, `run_id`·`step_key`로 연결)이다. 호출 로그가 없는 앱은 이 고리를 생략한다.
- `message`는 서버가 §10 규칙으로 가린 뒤 한 줄·300자로 자른다. 전체 traceback은 JSON 창에서만, 가린 상태로 보인다.

정체 추정(`GET .../stall`)은 요청 시점에 계산한다.

```json
{
  "data": {
    "suspected": true,
    "estimate": "LOCK_WAIT",
    "confidence": "high",
    "evidence": [
      { "kind": "pg_activity", "pid": 81234, "state": "active", "wait_event_type": "Lock",
        "wait_event": "transactionid", "blocked_by": [80011], "xact_age_ms": 1520000,
        "query_fingerprint": "UPDATE ops.import_jobs SET … WHERE id = $1" },
      { "kind": "last_event", "at": "…", "age_ms": 1490000, "step_key": "load" }
    ]
  }
}
```

`estimate` 어휘: `LOCK_WAIT`(DB lock 대기) · `IDLE_IN_TX`(transaction을 연 채 앱이 멈춤) · `DB_ACTIVE`(긴 쿼리 실행 중) · `UPSTREAM_WAIT`(진행 중 아웃바운드 호출이 오래됨) · `CPU_BOUND`(DB 세션 없음 + 프로세스 CPU 높음) · `NO_PROCESS`(worker 프로세스를 찾지 못함 — 좀비 run) · `SLOT_WAIT`(동시성 slot 대기) · `UNKNOWN`. 판정 규칙은 §7.3.

### 4.6 실패 서명

```json
{
  "signature": "v1:9c2e51d0a4b7",
  "state": "open",
  "job_keys": ["kor_travel_map:feature_sync"],
  "reason": "STEP_FAILURE", "step_key": "fetch", "error_class": "httpx.HTTPStatusError",
  "sqlstate": null, "upstream": "data-go-kr:4xx",
  "first_seen_at": "…", "last_seen_at": "…", "count_24h": 4, "count_total": 17,
  "last_run_id": "…", "sample_message": "<가린 대표 message>",
  "ack": { "by": "admin", "at": "…", "memo": "공공데이터포털 일 한도 — 내일 0시 재개" },
  "mute_until": null,
  "delivery": { "channel": "telegram", "status": "sent", "at": "…", "error_code": null },
  "allowed_actions": [ { "action": "failure.ack", "tier": 0, "disabled_reason": null },
                       { "action": "failure.mute", "tier": 2, "disabled_reason": null } ]
}
```

### 4.7 지표

```json
{
  "data": {
    "hosts": [
      { "host": "n150", "cpu_pct": 71.2, "load1": 3.1, "mem_used_bytes": 6.1e9, "mem_total_bytes": 8.0e9,
        "psi": { "cpu_some_avg10": 12.4, "mem_some_avg10": 0.8, "io_some_avg10": 31.0, "io_full_avg10": 9.2 },
        "disks": [ { "mount": "/", "used_bytes": 1.9e11, "total_bytes": 2.5e11 } ],
        "sampled_at": "…", "source": "prometheus" }
    ],
    "containers": [ { "name": "kor-travel-map-dagster-code-server-latest", "host": "n150", "cpu_pct": 140.0,
                      "mem_bytes": 2.1e9, "mem_limit_bytes": 3.0e9, "net_rx_bps": 12000, "net_tx_bps": 3000,
                      "state": "running", "health": "healthy" } ],
    "concurrency": [ { "key": "kma_api", "slots": 2, "active": 2, "pending_steps": 5 } ],
    "run_queue": { "queued": 3, "in_progress": 4, "max_concurrent": 4 },
    "db": { "long_transactions": [ { "pid": 80011, "xact_age_ms": 1600000, "state": "idle in transaction",
                                     "application_name": "dagster-run:5f0c1a2b", "query_fingerprint": "…" } ],
            "lock_waits": 1, "dead_tuple_top": [ { "table": "ops.import_jobs", "n_dead_tup": 120000, "last_autovacuum": "…" } ],
            "size_bytes": 4.2e10 },
    "valkey": null
  },
  "meta": { "sources": [ { "name": "prometheus", "status": "ok", "checked_at": "…" },
                         { "name": "dagster", "status": "ok", "checked_at": "…" },
                         { "name": "postgres", "status": "ok", "checked_at": "…" } ] }
}
```

`valkey`는 쓰는 앱(Map·Weather)만 채운다. 없는 원천은 `null`이고 `sources`에 넣지 않는다(없음 ≠ 확인 불가).

### 4.8 호출·로그·타임라인

```json
{ "call_id": "c_01J…", "direction": "outbound", "request_id": "…", "run_id": "…", "step_key": "fetch",
  "target": "data-go-kr", "operation": "getVilageFcst", "method": "GET",
  "url": "https://<provider-host>/VilageFcstInfoService_2.0/getVilageFcst?serviceKey=[REDACTED]&nx=60&ny=127",
  "status": 200, "result_code": "00", "duration_ms": 812, "bytes_in": 18234, "attempt": 1,
  "error_class": null, "started_at": "…" }
```

```json
{ "log_id": "l_…", "source": "system", "level": "ERROR", "at": "…", "app": "map",
  "logger": "kortravelmap.providers.kma", "event": "provider.fetch_failed", "message": "<가린 원문>",
  "request_id": "…", "run_id": null, "actor": null, "detail": { } }
```

타임라인은 `request_id` 하나에 묶인 항목을 시각순으로 합친다. 항목은 `{at, app, kind: request|call|log|action|run_event, ref, summary, level}`이고 `meta.sources`에 앱별 조회 결과를 둔다(§9.3).

### 4.8a 스케줄·센서와 데이터셋

```json
{ "name": "feature_sync_hourly", "kind": "schedule", "job_key": "kor_travel_map:feature_sync",
  "status": "RUNNING", "default_status": "STOPPED", "cron": "0 * * * *", "timezone": "Asia/Seoul",
  "flags": { "override": true, "overdue": false },
  "holds": [ { "kind": "freeze", "reason_code": "PROD_FREEZE", "since": "…", "until": null, "source": "x.map.freeze" } ],
  "last_tick": { "status": "SUCCESS", "at": "…", "run_id": "…", "error_code": null },
  "next_tick_at": "…", "src_ver": "…",
  "allowed_actions": [ { "action": "schedule.stop", "tier": 1, "disabled_reason": null },
                       { "action": "schedule.reset", "tier": 2, "disabled_reason": null } ] }
```

- `default_status`는 코드 정의의 기본값(GraphQL `defaultStatus` — Dagster 버전별 필드 이름은 P0에서 확인), `flags.override`는 운영 상태가 그와 다를 때 참이다. `holds`는 동결·순환처럼 앱이 정의한 실행 보류이며 원천은 앱이 주입한다(Map freeze 등).

```json
{ "dataset_key": "kma.vilage_fcst", "label": "단기예보", "state": "stale",
  "flags": { "quarantined": false, "cooldown": true, "quota_exhausted": false },
  "policy": { "revision": 7, "expected_interval_ms": 10800000, "sla_ms": 14400000 },
  "actual": { "last_success_at": "…", "last_attempt_at": "…", "observed_interval_p50_ms": 10900000 },
  "consecutive_failures": 2, "cooldown_until": "…",
  "quota": { "used": 9800, "limit": 10000, "resets_at": "…" },
  "completeness": { "ratio": 0.97, "quarantined_rows": 12 },
  "allowed_actions": [ { "action": "dataset.refresh", "tier": 1, "disabled_reason": "COOLDOWN" },
                       { "action": "dataset.refresh", "dry_run": true, "tier": 0, "disabled_reason": null } ] }
```

데이터셋 레지스트리·신선도 판정·quota 원천은 앱 소유다. common은 이 모양과 상태 어휘만 정한다.

- 미리보기(dry-run)는 실제 실행과 **별도 `allowed_actions` 항목**(`dry_run: true`)으로 오고 각자 tier·`disabled_reason`을 갖는다(대기 시간 중에도 미리보기는 열려 있을 수 있다). 미리보기 항목이 없으면 UI는 미리보기를 그리지 않는다. UI는 실제 실행 항목의 tier를 낮춰 미리보기에 쓰지 않는다.
- 개요(`GET {ops}/overview`)·job 상세의 "앱이 제공하지 않는 카드·구역"은 null이나 키 없음으로 표현하지 않는다. Pydantic 기본 직렬화는 미설정 값을 null로, `exclude_none`은 키를 지우므로 "미제공"과 "확인 불가"를 가를 수 없다. 개요는 `provided`(카드 key 목록), job 상세 자원 구역은 `resource_usage_provided`(기본 false)로 명시한다. 제공하는데 값이 null이면 그 카드만 확인 불가다. 모양은 UI 임시 정본 `ops-contract-pipeline.ts`이고 `ops.models` 정본화 때 옮긴다.

### 4.9 동작(actions)

Transport·Weather `/api/dagster/console`의 결과 5종·클라이언트 `requestId`·`requestStatus` 모델(§1.3)을 서버 계약으로 올리고, Geo `allowed_actions` 문자열 목록을 tier가 있는 객체 목록으로 바꾼다.

요청(`POST {ops}/actions`, 헤더 `Idempotency-Key: <action_id>`):

```json
{
  "action": "run.reexecute",
  "target": { "kind": "run", "id": "5f0c…" },
  "reason": "상위 API 복구 확인 뒤 재실행",
  "confirm_text": null,
  "params": {},
  "dry_run": false
}
```

- **확인 단계(tier)**: 0 = 확인 없음, 1 = 확인 대화, 2 = 사유 입력(5자 이상, 감사 기록), 3 = 정확 문구 입력(`confirm_phrase`, 복사 버튼 없음, UX-G6.1). 서버는 요청의 `reason`·`confirm_text`가 그 단계 조건을 채우지 않으면 `rejected`로 거부한다. 단계는 서버가 정하고 동작 목록과 함께 내려 준다. `reason`·`memo`는 저장 전에 가린다(§10).
- **멱등 키(소유자 요구의 "request_id")**: [openapi](../standards/openapi.md) S6을 따른다. 클라이언트가 버튼을 누를 때 UUID v4/v7을 한 번 만들어 `Idempotency-Key` 헤더로 보낸다. 응답·경로·감사에서는 이 값을 `action_id`라 부른다. HTTP 상관 키 `X-Request-ID`(M4, 요청마다 다름)·`meta.request_id`와는 다른 값이다 — 재시도한 HTTP 요청은 `X-Request-ID`가 달라도 같은 `Idempotency-Key`를 싣는다.
  - 저장: `ops_action(actor, action_id)` UNIQUE. 처리 시작 전에 `in_progress` 행을 먼저 넣는다(lease 60초). 같은 키의 동시 요청은 409 `IDEMPOTENCY_IN_PROGRESS`. 프로세스가 죽어 lease를 넘긴 `in_progress`는 조회·재시도 때 `unknown`으로 바뀌고 `recover`로 확정한다(영구 409 방지).
  - 재생: 같은 actor·같은 키·같은 본문이면 저장된 결과를 **같은 HTTP 상태**로 돌려주고 `Idempotency-Replayed: true`를 단다. 본문이 다르면 409 `IDEMPOTENCY_KEY_MISMATCH`. 다른 actor의 키는 보이지 않는다(조회·재생 모두 404).
  - `rejected`는 저장하지 않는다(입력을 고친 재시도가 같은 키를 쓸 수 있다). `accepted`·`unchanged`·`blocked`·`unknown`은 저장한다.
  - Dagster 제출 키는 `uuid5(NAMESPACE_URL, "kortravel:ops:<code_location>:<actor>:" + action_id)`로 파생해 `launchIdempotentRun`에 넘기고 run tag `kortravel/action_id`·`kortravel/actor`·`kortravel/request_id`(HTTP 상관 키)를 단다(Transport·Weather 위치별 파생 키와 같은 성질, 형식은 common 하나로). 기존 "원본 run당 재실행 1회" 고정 키(`execute_run_action`)는 별도 불변으로 유지한다 — 다른 `action_id`로 같은 실패 run을 두 번 재실행하려 해도 두 번째는 `unchanged`(이미 대체 run 있음)다.
- **결과 5종**과 HTTP 상태:

| result | 의미 | HTTP | 다음 동작 |
|---|---|---|---|
| `accepted` | 실행됐거나 접수됨 | 효과가 비동기면 202, 동기로 끝났으면 200 | `data.effect`에 생성된 run_id 등. 진행은 WS `action` topic |
| `unchanged` | 이미 원하는 상태라 할 일이 없음(예: 이미 중지된 스케줄 중지) | 200 | 없음 |
| `blocked` | 상태·정책 때문에 지금 할 수 없음 | 409 problem+json, `code` = `disabled_reason`과 같은 코드 | 이유 표시 |
| `unknown` | 상위(Dagster 등) 응답을 받지 못해 결과를 모름 | 202 | `GET {ops}/actions/{action_id}`로 확인, 필요하면 `.../recover` |
| `rejected` | 입력·확인 조건 불충족(422, M3.1 기본) 또는 권한 없음(403, 존재를 숨기는 앱은 404) | 422·403(404) problem+json | 고쳐서 다시 |

  응답 본문(성공·problem 모두)에 `result`와 `action_id`를 둔다. problem+json은 확장 멤버 `result`·`action_id`를 더한다. 409의 세 경우는 `code`로 구별한다(`ACTION_BLOCKED` 계열 이유 코드 · `IDEMPOTENCY_IN_PROGRESS` · `IDEMPOTENCY_KEY_MISMATCH`).
- **상태 확인·복구**: `GET {ops}/actions/{action_id}`는 저장된 결과와, `unknown`이면 상위를 다시 조회한 현재 판정을 돌려준다. `POST .../recover`는 `unknown`을 상위 상태로 확정한다(파생 제출 키로 run을 찾으면 `accepted`, 없고 재시도가 안전하면 같은 제출 키로 다시 보냄). recover는 쓰기를 다시 할 수 있으므로 **그 시점에 역할·tier를 다시 확인**한다. 재시도가 안전하지 않은 동작은 `blocked`(`RECOVERY_NEEDS_OPERATOR`).
- **감사**: 모든 동작은 `ops_action`(actor·action·target·tier·reason·result·effect·action_id·request_id·at)과 원장 이벤트 `action`을 남긴다. audit 로그 탭의 원천이다.

공용 동작 목록(앱은 일부만 제공할 수 있다):

| action | 기본 tier | 비고 |
|---|---|---|
| `run.cancel` | 2 | Dagster `terminateRun(SAFE_TERMINATE)` — worker에 종료 신호, `CANCELING`을 거쳐 `CANCELED`. 대기·실행 중이고 `canTerminate`일 때만. common `dagster_ops.RunAction.CANCEL` |
| `run.force_terminate` | 3 | 끝나지 않은 run(`MARK_AS_CANCELED_IMMEDIATELY` — 기록만 바꾸므로 worker가 살아 있을 수 있다). 정상 취소가 멈췄거나(`CANCELING`) launcher가 거절한 좀비 run용. 문구 = run_id 앞 8자. `RunAction.FORCE_CANCEL` |
| `run.reexecute` | 1 | 실패 run 전체 재실행(`execute_run_action`의 제약 유지) |
| `run.reexecute_from_failure` | 1 | 앱이 안전을 보증할 때만 |
| `job.launch` | 2 | 앱이 허용한 job만, 설정은 앱 기본값 |
| `schedule.start`·`schedule.stop` | 1 | |
| `schedule.reset` | 2 | override를 코드 기본값으로 |
| `sensor.start`·`sensor.stop` | 1 | |
| `location.reload` | 2 | |
| `failure.ack` | 0 | `params.memo`(선택, 500자 이하 — 서버도 검사, 가린 뒤 저장) |
| `failure.mute` | 2 | `params.hours` 기본 24, 최대 168 |
| `failure.unmute` | 0 | |
| `dataset.refresh` | 1(dry-run 0) | `dry_run=true`면 효과 없이 계획만(`data.effect`). 미리보기는 `dry_run: true` 항목이 따로 오며 서버는 `dry_run=true` 요청을 **그 항목의 tier·`disabled_reason`으로** 판정한다(§4.8a) |

### 4.10 Dagster 명명 operation 프록시

브라우저는 GraphQL을 보내지 않는다. 앱 API가 §4.1의 REST를 제공하고, 안에서 **명명된 operation 레지스트리**만 Dagster에 보낸다.

- 레지스트리: `{operation_name: (document, variables_schema, scope_injector)}`. 문서는 서버 코드 상수이며 런타임에 조립하지 않는다. operation 이름은 `KtOps<Name>`으로 통일한다.
- scope: 모든 operation에 앱의 `(code_location, repository)` 목록을 서버가 주입한다(Transport·Weather 현행: 저장소 selector + `dagster/code_location` tag). 자체 instance를 쓰는 PinVi도 같은 주입을 한다(instance가 나뉘어도 계약은 하나). 응답의 `repositoryOrigin`이 목록 밖이면 결과에서 지우고(조회) 동작은 `run_not_found`로 거부한다(common `execute_run_action` 방식). 공용 instance에서 다른 앱 run이 보이거나 바뀌지 않는다.
- 전송: `bounded_request`(응답 상한 4 MiB, 전체 deadline 10초, redirect 금지). 연결은 프로세스 수명의 `httpx.AsyncClient` 하나(keep-alive)로 바꾼다(Map 현행: 요청마다 client 생성).
- Next `/api/dagster/{graphql,console}` 프록시는 이 REST로 대체하고 지운다(§13 체크리스트). Dagster UI 직접 링크(`dagster_url`)는 앱 설정이 있으면 "Dagster에서 열기"로 남긴다.

## 5. WebSocket 실시간 채널

결정 근거는 [ADR-022](../adr/022-ops-live-websocket-protocol-and-fanout.md)다.

### 5.1 전송

- `WS {ops}/live`를 **앱 API(FastAPI)**가 제공한다. Next route handler는 WebSocket upgrade를 처리하지 못하므로 BFF는 WS를 중계하지 않는다.
- **브라우저는 앱 API origin의 `wss://<API origin>{ops}/live`에 직접 붙는다**(소유자 결정 Q1, 2026-12-12 — Map 현행 방식). BFF·앞단 proxy 중계는 표준으로 두지 않는다. 교차 origin WS라 CORS가 적용되지 않으므로, 서버 `Origin` 허용 목록(그 앱 관리자 화면 origin만)과 30초 1회용 ticket의 `aud`·`origin` 결박이 연결을 그 관리자 화면에 묶는다(§5.2). API 앞의 proxy가 있다면 upgrade 허용·idle timeout ≥ 60초만 확인한다.
- 하위 프로토콜 `kt-ops-live.v1`. JSON text frame만 쓴다(binary 금지). UTF-8.

### 5.2 인증

1. **ticket 발급**: 관리자 세션을 가진 쪽이 발급한다. 세션이 Next BFF에 있으면 BFF(`POST /api/ops/live-ticket`), API에 있으면 `POST {ops}/live/ticket`. 발급은 `Origin` 존재·`Sec-Fetch-Site: same-origin`·CSRF 규칙을 지킨다(Map 현행 검사 유지). 분당 10회/주체로 제한한다.
2. **형식**: `kt1.<b64url(payload)>.<b64url(HMAC-SHA256)>`(b64url은 padding 없음 — `Sec-WebSocket-Protocol` token 문자 규칙), payload `{v:1, aud:"<app>-ops-live", sub, scopes:[…], iat, exp, nonce, origin}`. TTL 30초, 시계 오차 5초. 키는 BFF와 API가 공유하는 앱 비밀(32바이트 이상). common이 TS 발급기와 Python 검증기를 함께 제공해 형식이 하나다.
3. **전달**: 브라우저 `new WebSocket(url, ["kt-ops-live.v1", "kt1.<ticket>"])`. 서버는 **`kt-ops-live.v1`만 선택해 되돌린다**(ticket을 응답 헤더에 되싣지 않는다 — Map 현행은 ticket을 되돌린다). URL query에 ticket을 두지 않는다(접근 로그 유출).
4. **검증 순서**(accept 전): `Origin` ∈ 앱 허용 목록이 아니면 **accept하지 않고 HTTP 403으로 거절**한다(인증 전 자원 소모 방지) → ticket 서명·`aud`·`exp`·`origin` 일치 → nonce 1회 사용(`ops_live_ticket_claim(nonce_sha256 PK, expires_at)` INSERT `ON CONFLICT DO NOTHING`, 프로세스 간 공유) → scope 확인. ticket 실패는 accept 뒤 즉시 close(브라우저가 1006 대신 실제 코드를 보게, Map 현행 0.25초 settle 유지). 인증 전 연결은 별도 상한(프로세스당 20, handshake 5초 timeout)을 두고, REPEATABLE READ 재전송 동시 실행은 프로세스 semaphore(기본 4)로 제한한다.
5. **연결 수명**: ticket은 연결 시점에만 쓴다. 연결은 최대 15분(`lease`)이며 끝나면 서버가 `bye{reason:"reauth"}` 뒤 4000으로 닫는다. 클라이언트는 새 ticket으로 즉시 재연결하고 `since`로 이어 받는다(§5.6). 세션 철회는 늦어도 lease 안에 반영된다 — **철회된 세션이 최대 15분 동안 이미 연 연결로 `ops:logs` 이벤트를 더 받을 수 있다는 위험을 받아들인다**(가린 데이터뿐이고, 앱이 철회 즉시 그 주체의 연결을 끊는 훅을 두면 줄어든다). Map 현행(60초마다 재연결·재개 없음)을 대체한다.
6. **scope**: §10.1 표 하나가 REST·polling·WS에 함께 적용된다. 동작 권한은 WS와 무관하다(REST가 판정). 서비스 토큰(PinVi → Map `ops:read`)은 WS를 쓰지 않는다.
7. ticket 발급기·검증기는 [ADR-015](../adr/015-common-shared-systems-scope.md) 3·6항의 인증 프리미티브다. 별도 구현 task·공개 API 계약 시험·CHANGELOG breaking 판정·2인 리뷰를 거치고 [T-312](../tasks/T-312-auth-core-primitives.md)와 맞춘다. **2026-12-12 예외(조정자 범위 결정)**: 별도 task 대신 [T-320](../tasks/T-320-ops-console-p0-primitives.md)에 포함해 구현했다 — 공개 계약 시험은 Python·TS 공용 벡터, Breaking 판정은 CHANGELOG py 0.1.0.dev7 절(없음 — 새 extra), 2인 리뷰는 [T-320 기록](../reviews/adversarial/2026-12-12-ops-console-p0.md)이 맡는다. T-312는 착수 때 이 형식을 입력으로 삼는다.

### 5.3 메시지

클라이언트 → 서버:

| type | 필드 | 설명 |
|---|---|---|
| `subscribe` | `id`, `subs:[{sub_id, topic, filter?, since?}]` | 구독 추가. `sub_id`는 클라이언트가 정하는 연결 안 유일 문자열이며 **한 연결에서 재사용하지 않는다**(reset·unsubscribe된 `sub_id`를 다시 쓰면 `error{SUB_ID_REUSED}`). 클라이언트는 `<이름>#<세대>` 형식으로 새로 만든다. 원장 topic의 `since`는 그 구독의 `delivered_through` 또는 REST 스냅샷 `live_cursor`(필수). 휘발 topic은 `since`가 없다 |
| `unsubscribe` | `id`, `sub_ids:[…]` | 구독 해제 |
| `disconnect` | `id` | 현재 연결 전체의 정상 종료 요청. 서버가 첫 `hello`에서 `disconnect_supported: true`를 알린 연결에만 보낸다 |
| `ping` | `id` | 응용 계층 ping(선택) |

서버 → 클라이언트:

| type | 필드 | 설명 |
|---|---|---|
| `hello` | `conn_id`, `ledger_id`, `server_time`, `lease_expires_at`, `hb_interval_ms`, `max_frame_bytes`, `replay`{`purged_through`, `max_events`}, `topics_allowed`, `disconnect_supported?` | 연결 직후 한 번. `ledger_id`는 원장 생성 때 정한 UUID(watermark 행에 저장)다. 클라이언트가 기억한 값과 다르면(DB 복원·원장 재생성) 모든 구독을 reset으로 취급하고 스냅샷부터 다시 읽는다. `live_cursor`·`delivered_through`도 `ledger_id`와 짝으로 보관한다 |
| `subscribed` | `id`, `subs:[{sub_id, topic, filter, from_seq, replayed}]` | 구독 확인. `replayed`는 재전송한 이벤트 수 |
| `event` | §5.5 envelope + `sub_ids` | 이벤트. 여러 구독에 걸리면 한 번만 보내고 `sub_ids`에 모두 적는다 |
| `reset` | `sub_id`, `reason`(`window_exceeded`·`backpressure`) | **그 구독은 끝난다.** reset이 큐의 이벤트를 앞지를 수 있으므로 클라이언트는 reset을 받은 `sub_id`로 오는 이후 이벤트를 버린다. 클라이언트는 REST 스냅샷을 다시 읽고 그 응답의 `meta.live_cursor`로 새로 구독한다. `reset`은 송신 큐 상한과 무관한 제어 칸으로 보낸다(큐가 차도 반드시 간다) |
| `hb` | `server_time`, `delivered_through:{<sub_id>: seq}` | 15초마다. **송신 큐를 거쳐 순서대로** 보낸다(제어 칸이 아니다). `delivered_through`는 "이 hb 프레임보다 앞서 이 구독에 대해 소켓에 쓴 마지막 seq, 또는 평가했으나 필터로 걸러진 마지막 seq"다. 큐에 남은 이벤트를 앞질러 말하지 않으며, 재전송 중인 구독은 H가 아니라 재전송 진행 위치를 보고한다. 조용한 topic도 `since`가 앞으로 간다 |
| `pong` | `id` | |
| `error` | `id?`, `code` | 요청 단위 오류(`UNKNOWN_TOPIC`·`SCOPE_DENIED`·`BAD_FILTER`·`TOO_MANY_SUBSCRIPTIONS`·`RATE_LIMITED`·`SINCE_REQUIRED`·`SUB_ID_REUSED`·`BAD_MESSAGE`). 한 `subscribe`의 구독 중 하나라도 실패하면 그 메시지 전체를 거절한다. 연결은 유지 |
| `bye` | `code`, `reason`, `reconnect_after_ms?` | 서버가 닫기 직전. `1001`(배포)에는 0~5초 jitter 힌트 `reconnect_after_ms`를 싣는다 |

**정상 종료**. 사용자가 실시간 보기를 끝내면 UI는 곧바로 해당 연결의 이벤트 전달과 재연결을 중단한다. 재개 커서는 종료를 시작한 시점에 고정하고 뒤늦게 도착한 해당 소켓의 이벤트와 하트비트는 무시한다. 종료 요청을 지원하는 서버는 `disconnect`를 수신한 연결에만 `bye`(코드 1000, 사유 `client`)와 WebSocket Close(1000)를 순서대로 보낸다. 브라우저가 Close에 응답한다. HTTP/2 터널에서 브라우저가 먼저 스트림 쓰기를 끝내 서버의 종료 응답을 받지 못하는 상황을 피한다.

서버가 지원을 알리지 않았거나 전송이 실패하면 기존처럼 클라이언트가 닫는다. 응답이 없을 때도 대기 시간을 제한하고 기존 소켓만 닫는다. 종료를 기다리는 동안 새로 열린 연결의 구독과 커서는 건드리지 않는다. 필터 변경은 같은 연결의 구독만 교체한다. 운영 시험에서는 구독 확인과 하트비트 이후에 사용자가 화면을 떠나는 동작을 재현하고 실제 브라우저의 종료 코드 1000과 `wasClean`을 모두 확인한다. `bye` 수신만으로 성공 처리하지 않는다.

### 5.4 topic

이름은 `<domain>.<entity>` 소문자 점 표기다. 앱 고유 topic은 `x.<app>.<name>`(예: Map의 `x.map.import_job`)이다. filter는 topic마다 허용 키가 정해져 있고 나머지 키는 `BAD_FILTER`다. scope는 §10.1 표 하나가 REST·polling·WS에 함께 적용된다.

| topic | 내구성 | filter | data 요약 | scope |
|---|---|---|---|---|
| `dagster.run` | 원장 | `job_key?`, `run_id?`, `status?` | `{run_id, job_key, status, prev_status, started_at, ended_at, signature?, src_ver}` | `ops:read` |
| `dagster.step` | 원장 | `run_id`(필수) | `{run_id, step_key, status, attempt, at, error_class?, src_ver}` | `ops:read` |
| `dagster.schedule`·`dagster.sensor` | 원장 | `name?` | `{name, status, flags:{override, overdue}, holds, last_tick, next_tick_at, src_ver}` | `ops:read` |
| `dagster.location` | 원장 | — | `{name, load_status, error_code}` | `ops:read` |
| `failure.signature` | 원장 | `state?` | §4.6 요약(전달 상태 포함) | `ops:read` |
| `dataset.freshness` | 원장 | `dataset_key?` | `{dataset_key, state, flags, last_success_at, next_due_at, consecutive_failures}` | `ops:read` |
| `action` | 원장 | `target_kind?` | `{action_id, action, target, result, actor}` | `ops:read` + `ops:logs`. 이벤트는 `ops:audit`가 있어야 온다 |
| `dependency.health` | 원장 | — | `{name, status, checked_at, reason?}` | `ops:read` |
| `call.outbound` | 원장(분 집계) | `target?` | `{target, minute, calls, errors, p95_ms, quota_used, quota_limit}` | `ops:read` |
| `log.tail` | 원장 | `source?`, `min_level?` | §4.8 로그 한 줄(`ops_log`에 저장된 수준만 — 기본 `WARNING` 이상) | `ops:logs` |
| `dagster.run_log` | **휘발** | `run_id`(필수), `min_level?`, `step_key?` | 로그 한 줄(가림, 2 KiB 상한). 구독 중에만 브리지가 `logsForRun`을 읽어 보낸다. 이력은 REST `.../events` | `ops:logs` |
| `metrics.host`·`metrics.container` | **휘발** | `host?` | §4.7 한 표본 | `ops:metrics` |
| `metrics.run` | **휘발** | `run_id`(필수) | `{cpu_pct_per_core, rss_bytes, db_lock_wait_ms, net_rx_bps, net_tx_bps, at}` | `ops:metrics` |
| `db.pressure` | **휘발** | — | `{long_tx, lock_waits, oldest_xact_age_ms}` | `ops:metrics` |
| `x.<app>.<name>` | 앱 선언 | 앱 선언 | 앱 선언 | 앱 선언 |

- **원장 topic**은 `seq`가 있고 재개된다. **휘발 topic**은 `seq`가 없고(`"seq": null`) 재개·polling 대체가 없다. 최신 값만 의미가 있어 밀리면 오래된 표본을 버린다(§5.8). 휘발 topic은 구독자가 있을 때만 만든다. Dagster run 로그는 Dagster 저장소가 정본이라 원장에 복제하지 않는다.
- 연결당 구독 32개.

### 5.5 이벤트 envelope

```json
{
  "type": "event",
  "sub_ids": ["runs-list"],
  "topic": "dagster.run",
  "key": "5f0c1a2b-…",
  "seq": "8812735",
  "ts": "2026-12-12T10:15:03.402+09:00",
  "kind": "run.status_changed",
  "v": 1,
  "data": { "run_id": "5f0c1a2b-…", "job_key": "kor_travel_map:feature_sync", "status": "FAILURE",
            "prev_status": "STARTED", "src_ver": "1765502103.402" },
  "data_ref": null
}
```

- `seq`: 앱 원장의 전역 단조 증가 번호(10진 문자열). **commit 순서와 같다**(§5.7). 번호 사이 빈칸은 누락이 아니다 — 누락 판정은 서버가 한다(§5.6).
- `key`: 같은 topic 안에서 같은 개체(run·schedule·signature…). 클라이언트는 `(topic, key)`별로 이미 받은 `seq` **이하**의 이벤트를 버린다(재전송·handoff 중복 제거).
- `src_ver`: 앱 DB 밖 원천(Dagster)에서 온 이벤트에만 있다. 원천 쪽 단조 값(run `updateTime`, step은 event `storage_id`)이다. 외부 원천 스냅샷도 같은 값을 싣고, 클라이언트는 스냅샷보다 오래된 `src_ver`의 이벤트를 버린다(늦게 도착한 옛 상태가 화면을 되돌리지 않게, §5.6).
- `kind`: topic 안의 세부 종류(`run.created`·`run.status_changed`·`step.retry_scheduled`…). 클라이언트는 모르는 `kind`를 무시한다(additive 확장).
- `data`는 64 KiB 상한(가림 뒤). 넘으면 `emit_event`가 요약으로 줄이고 `data_ref`(REST 경로)를 둔다. 화면이 `data`를 반영하든 해당 query를 다시 읽든 결과가 같아야 한다(무효화 신호로 쓰는 Map 현행 방식과 호환).
- `ts`는 원장 반영 시각(`clock_timestamp()`, commit 직전, KST 표기). transaction 시작 시각이 아니다.

### 5.6 순서·재개·빈틈

- **순서 보장**: 한 연결 안에서 한 구독의 이벤트는 `seq` 오름차순으로 온다. 구독 사이 상대 순서는 보장하지 않는다.
- **스냅샷과 이어 붙이기**: 화면은 REST 스냅샷을 읽고 그 `meta.live_cursor`를 `since`로 구독한다. 스냅샷과 `live_cursor`는 같은 DB snapshot(REPEATABLE READ 또는 한 문장)에서 읽는다. `live_cursor = COALESCE(max(ops_event.seq), ops_event_watermark.purged_through)`이며 **sequence·counter 값을 직접 읽지 않는다**(할당됐지만 commit 안 된 번호를 가리킬 수 있다). 원장이 비어도 cursor는 `purged_through`라서 reset 무한 반복이 없다.
- **외부 원천 스냅샷**(Dagster GraphQL·Prometheus)은 같은 DB snapshot에 넣을 수 없다. **`live_cursor`를 먼저 읽고 그다음 외부 원천을 읽는다.** cursor 이전 변화는 외부 원천 응답에 이미 들어 있고, 브리지 지연으로 cursor 뒤에 늦게 오는 같은 변화나 더 옛 상태는 `src_ver` 비교로 버린다. 순서를 거꾸로 하면 그 사이 변화를 잃는다.
- **재전송 → 실시간 handoff**: 서버는 구독을 받으면 ① 먼저 구독 색인에 등록하고 그 구독으로 들어오는 실시간 이벤트를 버퍼에 모은다 ② 등록 시점의 tailer high-water `H`를 기록한다 ③ 한 REPEATABLE READ transaction에서 `purged_through`를 읽고, `since < purged_through`이면 `reset{window_exceeded}`, 아니면 `since < seq ≤ H`를 재전송한다(구독당 상한 1,000 — 넘으면 `reset{window_exceeded}`) ④ 버퍼에서 `seq ≤ 마지막 보낸 seq`(재전송이 0건이면 `since`)를 버리고 나머지를 보낸 뒤 실시간으로 넘어간다. 등록이 재전송보다 먼저라 `(재전송 끝, H]` 구간이 빠지지 않는다.
- **재개**: 재연결 때 클라이언트는 구독별로 `max(마지막 받은 seq, hb.delivered_through)`를 `since`로 다시 구독한다. 창은 `purged_through`가 정한다(§5.7 삭제 규칙). 같은 snapshot에서 watermark와 행을 함께 읽으므로 삭제가 재전송 도중에 끼어들어도 조용한 누락이 없다.
- **빈틈 판정은 서버 책임**이다. 서버가 그 구독에 보내지 못한 이벤트가 생기면(§5.8 밀림) 반드시 `reset`을 보낸다. 클라이언트는 `seq` 연속성을 검사하지 않는다(rollback 빈칸 때문에 할 수 없다). liveness는 `hb` 수신 여부로만 본다.
- **필터 변경**은 unsubscribe → 새 스냅샷 → subscribe(`since`)다.

### 5.7 이벤트 원장(transactional outbox)과 fan-out

**원장 표**(앱 DB마다 하나, 스키마는 앱이 정함 — 예 `ops`). DDL은 common 생성기가 만든다. 대상은 **PostgreSQL 18만**이다(운영 공용 instance가 PG18, 소유자 결정 2026-12-12 — 다른 major 호환 분기를 두지 않는다).

```sql
CREATE TABLE ops.ops_event (                 -- 원장(commit 순서)
  seq        bigint PRIMARY KEY,
  topic      text   NOT NULL,
  key        text   NOT NULL,
  kind       text   NOT NULL,
  data       jsonb  NOT NULL,                -- 가린 뒤, 64 KiB 상한(CHECK)
  dedupe_key text   NULL UNIQUE,             -- 재처리 멱등(예: 'dagster-step:<storage_id>')
  created_at timestamptz NOT NULL            -- 반영 시각 = clock_timestamp()
);
CREATE INDEX ON ops.ops_event (topic, seq);
CREATE SEQUENCE ops.ops_event_seq CACHE 1;     -- 반드시 CACHE 1(생성기가 고정, ALTER 금지)
CREATE TABLE ops.ops_event_watermark (        -- 삭제 경계(행 1개, 단조 증가)·원장 식별
  id smallint PRIMARY KEY CHECK (id = 1), purged_through bigint NOT NULL,
  ledger_id uuid NOT NULL);
CREATE TABLE ops.ops_event_pending (          -- transaction 중 이벤트(trigger 없음, 잠금 없음)
  txid bigint NOT NULL, ord bigint GENERATED ALWAYS AS IDENTITY,
  topic text NOT NULL, key text NOT NULL, kind text NOT NULL,
  data jsonb NOT NULL, dedupe_key text NULL, PRIMARY KEY (txid, ord));
CREATE TABLE ops.ops_event_txmark (           -- transaction당 1행, deferred trigger 운반자
  txid bigint PRIMARY KEY, requeue_count smallint NOT NULL DEFAULT 0);
-- ops_event_txmark에 DEFERRABLE INITIALLY DEFERRED constraint trigger(AFTER INSERT/UPDATE)
```

- **쓰기**: 앱은 도메인 변경과 **같은 transaction**에서 `ops.emit_event(topic, key, kind, data, dedupe_key)`를 부른다. 함수는 `ops_event_pending`에 행을 넣고 `ops_event_txmark`에 `(pg_current_xact_id())`를 `ON CONFLICT DO NOTHING`으로 넣는다. 공유 행 잠금을 잡지 않으므로 긴 적재 transaction 중간에 불러도 다른 쓰기를 막지 않는다(Map 458의 교훈). deferred 발화는 이벤트 수와 무관하게 transaction당 하나다.
- **commit 시점 반영**: txmark의 deferred trigger는 **두 번** 자신을 deferred 줄 맨 뒤로 미룬다(`requeue_count` 0→1→2). 그래서 한 번만 미루는 다른 deferred trigger(Map 458 `trg_ops_live_topic_pending_apply` 등)와 일반 deferred 검사가 모두 먼저 끝난 뒤 세 번째 발화가 반영을 한다. 세 번째 발화가 `set_config('lock_timeout', '<원장 잠금 timeout>', true)`·`set_config('synchronous_commit', 'on', true)` 뒤 `pg_advisory_xact_lock(<앱 네임스페이스 int>, <원장 int>)`(두 정수 형식)를 잡고, 이 transaction의 pending 행을 `ord` 순서로 `nextval('ops.ops_event_seq')`와 `clock_timestamp()`를 매겨 `ops_event`로 옮긴 뒤 pending·txmark 행을 지운다. 삽입 방식은 격리 수준에 따라 다르다(아래 "중복 제거와 격리 수준"). 잠금은 commit까지 유지된다.
- **불변 조건 — 원장 잠금은 transaction이 마지막으로 잡는 잠금이다(교착 방지)**. 원장 잠금을 잡은 뒤 다른 행·advisory 잠금을 잡는 코드가 있으면 `A: topic 행 → 원장`과 `B: 원장 → topic 행`이 엇갈려 40P01 교착이 나고, 긴 적재 commit이 희생자가 될 수 있다. 지키는 방법: ① 원장 trigger의 2회 미루기 ② 다른 deferred trigger **와 그 본문이 만드는 deferred 이벤트(예: `DEFERRABLE` FK 검사)**는 깊이 1까지만 허용한다(앱 규칙, 더 깊어야 하면 원장 반영 함수 안으로 합친다) ③ 반영 함수는 원장 잠금 뒤 원장 표 외의 행을 잠그지 않는다 ④ Map ADR-065 receipt처럼 transaction 중간에 `SET CONSTRAINTS <458 trigger> IMMEDIATE`로 topic 행을 먼저 잡는 경로는 순서가 `topic → 원장`이라 안전하다. Map은 원장 채택 때 458 topic revision을 원장 이벤트로 대체하고 458을 퇴역한다(§13 P1). P0 통합 시험에 교착 재현(458형 once-deferred 잠금 + 원장, IMMEDIATE 경로 포함)을 둔다.
- **왜 advisory 잠금 + `CACHE 1`인가(정확성)**: sequence 번호는 할당 순서이지 commit 순서가 아니다(`CACHE`가 1보다 크면 세션이 번호 묶음을 잠금 밖에서 미리 가져가 더 어긋난다). 번호 할당부터 commit까지를 원장 advisory 잠금 하나로 직렬화하면 "`seq = n`이 보이면 `n` 미만의 commit된 행도 모두 보인다"가 성립한다(PostgreSQL은 commit을 visible로 만든 뒤 잠금을 푼다). 공유 행을 UPDATE하는 counter 방식은 쓰지 않는다 — REPEATABLE READ·SERIALIZABLE 생산 transaction이 다른 생산자의 commit 뒤 COMMIT에서 40001로 실패하기 때문이다. advisory 잠금과 `nextval`은 snapshot 충돌을 만들지 않는다.
- **중복 제거와 격리 수준(`dedupe_key`)**: 반영 함수는 `current_setting('transaction_isolation')`을 보고 고른다.
  - **READ COMMITTED**(브리지·대부분의 API 쓰기): 한 문장 `INSERT … ON CONFLICT (dedupe_key) DO NOTHING`. RC에서는 40001이 나지 않고 subtransaction도 만들지 않는다.
  - **REPEATABLE READ·SERIALIZABLE**(긴 적재 등): `ON CONFLICT`는 충돌 행이 내 snapshot 뒤에 commit됐으면 40001을 낸다(원장 직렬화 아래에서는 거의 항상 그렇다). 그래서 먼저 `NOT EXISTS`로 거른 한 문장 INSERT를 시도하고, 그것이 23505(`unique_violation`, 내 snapshot에 안 보이는 commit된 충돌)로 실패할 때만 행 단위 예외 블록으로 다시 넣는다. 예외 블록은 `GET STACKED DIAGNOSTICS`의 `CONSTRAINT_NAME`이 `dedupe_key` 제약일 때만 건너뛰고 다른 제약 위반은 다시 던진다. SERIALIZABLE은 그 transaction이 같은 key 범위를 읽었으면 SSI가 40001로 바꿀 수 있다 — 이 경우는 실패로 받아들인다(dedupe_key를 쓰는 생산자는 사실상 RC 브리지뿐이다).
  - 이유: 행마다 예외 블록을 두면 행마다 subtransaction(subxid)이 생기고, 한 transaction에서 64개를 넘으면 suboverflow로 **공유 instance의 모든 backend가 `pg_subtrans`를 읽게 되는** 전역 성능 절벽이 생기며 원장 잠금 보유도 길어진다. 예외 블록은 드문 fallback으로만 쓴다.
  - P0 시험: "RR 생산자 + 같은 `dedupe_key`", 측정: "브리지 catch-up 500 이벤트의 subtransaction 수와 원장 잠금 보유 시간".
- **비용과 실패 정책**: 이벤트를 내는 transaction의 commit 꼬리(번호 매기기·행 이동·WAL flush, `synchronous_commit=on`이라 flush와 동기 standby 대기가 직렬 구간 안에 든다)만 직렬화된다. 운영 이벤트는 초당 수 건으로 추정하지만 **측정 전**이다. P0 수용 기준: 잠금 보유 시간 p99·대기 p99·WAL fsync p99·이벤트를 내는 commit의 지연 증가를 n150급 장비에서 실측해 기록한다(Map 긴 적재 transaction 포함). 원장 잠금 대기는 앱의 짧은 `lock_timeout`(Map API 5초)이 아니라 반영 단계가 설정한 값(기본 30초)을 따른다. 다만 `statement_timeout` 타이머는 COMMIT 문 시작부터 돌므로 **실제 상한은 min(앱 `statement_timeout`, 30초)**이다. 넘으면 그 commit은 실패한다 — 도메인 쓰기와 이벤트의 원자성을 지키는 대가이며(Q13), 실측이 기준을 넘으면 ADR-022를 다시 연다.
- **rollback**: pending·txmark와 deferred 발화가 함께 사라진다. savepoint rollback은 그 안에서 넣은 pending 행만 지운다(subtransaction 안의 `emit`도 최상위 `pg_current_xact_id()`로 묶인다).
- **금지와 권한 강제**: ① `SET CONSTRAINTS ALL IMMEDIATE`(원장 잠금을 transaction 중간에 잡는다) — 특정 제약만 즉시 검사할 때도 원장 trigger 이름은 넣지 않는다. CI에서 앱 코드의 `SET CONSTRAINTS ALL`을 grep으로 막는다 ② 원장을 쓰는 transaction의 2PC ③ 원장 우회. 우회는 문서가 아니라 **권한으로** 막는다: `emit_event`·반영·삭제 함수는 모두 원장 소유 역할의 `SECURITY DEFINER`(`SET search_path = pg_catalog, pg_temp`, 객체 스키마 한정)이고, 앱 runtime 역할은 원장에 대해 `emit_event` EXECUTE와 `ops_event`·watermark SELECT(tailer·`live_cursor`)만 갖는다. pending·txmark·`ops_event` 직접 INSERT, `ops_event_seq` USAGE, watermark 쓰기 권한은 없다. 보존 삭제 함수(watermark 전진·seq 삭제, 보존 하한 1시간)는 별도 정비 역할만 EXECUTE한다(T-320 구현: `LedgerConfig.maintenance_roles`).
- **표식 표 bloat**: `ops_event_pending`·`ops_event_txmark`는 행이 commit마다 생기고 지워지는 고회전 표다. 표별 autovacuum 설정(`autovacuum_vacuum_scale_factor` 낮춤·`autovacuum_vacuum_cost_limit` 상향)을 DDL 생성기가 함께 내고, dead tuple 수를 지표(`ops_event_pending_dead_tuples`)로 감시한다.
- **삭제는 seq 기준**: 정비 job이 `W = max(seq) WHERE created_at < now() - 보존`을 구하고, **먼저** `purged_through = greatest(purged_through, W)`를 갱신해 commit한 **뒤에** `DELETE … WHERE seq <= W`를 5,000행 단위 transaction으로 나눠 지운다. 그 사이에 오는 재전송은 `since < purged_through`라 불필요한 `reset`을 받을 뿐(안전) 빈 구간을 조용히 받지 않는다. 경계는 시각이 아니라 seq다(중간 구멍 없음).

**프로세스 fan-out(tail polling)**:

```text
            앱 DB (ops_event, commit 순서 seq)
                 ▲ 반영(commit 시점)            ▲ SELECT seq > hw ORDER BY seq LIMIT 500 (짧은 batch까지 반복)
   ┌─────────────┴──────────┐        ┌──────────┴──────────┐
   │ API 요청 / Dagster op / │        │ API 프로세스          │
   │ Dagster 브리지(leader)   │        │  tailer(1초, 구독자   │
   └────────────────────────┘        │  있을 때만) → 구독 색인 │
                                     │  → 연결별 송신 큐      │
                                     └──────────────────────┘
```

- 프로세스마다 tailer 하나가 **1초마다, 그 프로세스에 원장 topic 구독자가 하나라도 있을 때만** `seq > hw`를 500행씩 읽고, 짧은 batch가 나올 때까지 반복한다. 구독자가 없으면 조회 0회다. 결과를 구독 색인(topic → filter → 구독)으로 나눈다. 조회 수는 프로세스 수에 비례하고 연결·topic 수와 무관하다. 지금은 모든 API가 단일 프로세스라 앱당 tailer 하나다.
- **LISTEN/NOTIFY는 쓰지 않는다**(P0). 1초 polling은 프로세스당 PK 범위 조회 1회/초이고 지연 목표(이벤트 반영 → 화면 ≤2초)를 채운다. NOTIFY를 더해도 내구성·재개는 원장이 맡아야 하므로 얻는 것은 지연 1초뿐이다. 필요해지면 원장은 그대로 두고 "깨우기 신호"로만 더한다. Valkey pub/sub는 쓰지 않는다(ADR-022 대안 검토).
- 휘발 topic은 원장을 거치지 않고 생산자(§6.1 leader·§7)가 프로세스 안 구독 색인에 바로 넣는다. API를 여러 프로세스로 늘릴 때의 휘발 표본 공유는 그때 설계한다(P0 범위 밖 — 지금은 단일 프로세스).

### 5.8 heartbeat·backpressure·크기·속도 제한

| 항목 | 값 | 동작 |
|---|---|---|
| 서버 `hb` | 15초 | 구독별 `delivered_through` 포함 |
| 클라이언트 liveness | 첫 프레임 전 10초, 이후 45초 무수신 | 클라이언트가 4000으로 닫고 재연결 |
| WS ping frame | uvicorn `ws_ping_interval=20`, `ws_ping_timeout=20` | 중간 proxy idle 끊김 방지·죽은 TCP 감지 |
| 서버 → 클라이언트 프레임 | 64 KiB(`hello.max_frame_bytes`) | 넘는 데이터는 `data_ref` |
| 클라이언트 → 서버 프레임 | 4 KiB, uvicorn `ws_max_size=16384` | 넘으면 1009로 닫음 |
| 연결별 송신 큐 | 원장 이벤트 500개 또는 1 MiB | 넘으면 영향 구독의 대기 이벤트를 버리고 제어 칸으로 `reset{backpressure}`(그 구독 종료). 60초 안에 3회면 1013으로 닫음 |
| 휘발 topic | 키별 최신 1개로 합침 | 밀리면 옛 표본을 버림(reset 없음) |
| 클라이언트 메시지 | 초당 10, 순간 20 | 넘으면 `error{RATE_LIMITED}`, 지속되면 4429 |
| 연결 수 | 주체당 5, 프로세스당 200 | 넘으면 4429 / 1013 |
| 구독 수 | 연결당 32 | `TOO_MANY_SUBSCRIPTIONS` |
| ticket 발급 | 주체당 분당 10 | 429 |

close code: `4000` 재인증(lease)·클라이언트 stale · `4401` 인증 실패·ticket 재사용 · `4403` origin·scope 거부 · `4408` ticket 만료 · `4429` 속도 제한 · `1001` 서버 종료(배포) · `1012` 서버 재시작(uvicorn이 lifespan 전에 닫는 경우)·원장 `ledger_id` 변경 · `1009` 프레임 과대 · `1013` 과부하·일시 오류. 클라이언트는 1001·1012와 연결 뒤 1006을 서버 재시작으로 보고 jitter 뒤 `since`로 재개한다.

### 5.9 클라이언트(`useOpsLive`)

- 재연결 지수 backoff 1초 → 30초, full jitter(Map 현행 계단 1·2·5·10·30초를 jitter로 바꾼다). `4401`·`4408`은 **새 ticket으로 한 번만** 즉시 재시도하고(StrictMode 이중 연결·handshake 재시도로 인한 재사용 오판 방지), 또 실패하면 `unauthorized`로 멈춘다. `4403`은 재시도하지 않는다. `4000`은 즉시, `1001`(배포)은 0~5초 jitter 뒤 재연결(동시 재연결 폭주 방지).
- 연속 3회 실패하면 `polling` 상태로 §5.10을 쓰고, 30초마다 WS를 다시 시도한다.
- 상태: `idle`·`connecting`·`live`·`reconnecting`·`polling`·`unauthorized`·`offline`.
- 탭이 숨겨지면(`visibilitychange`) 5분 뒤 연결을 닫고, 다시 보이면 `since`로 재개한다.
- API: `useOpsLive({ subs, onEvent, onReset })`와 TanStack Query 어댑터 `useOpsLiveQuery(queryKey, { topic, filter, apply })`. `apply`가 없으면 무효화(refetch)로 동작한다. `reset`을 받으면 어댑터가 스냅샷 query를 다시 읽고 새 `live_cursor`로 다시 구독한다.

### 5.10 polling 대체

`GET {ops}/live/events?subs=<b64url JSON [{sub_id,topic,filter,since}]>&max_events=500` 응답(`limit`은 S2 예약 이름이라 쓰지 않는다):

```json
{ "data": { "events": [ { "type": "event", "sub_ids": ["…"], "topic": "…", "seq": "…", "…": "…" } ],
            "resets": [ { "sub_id": "…", "reason": "window_exceeded" } ],
            "delivered_through": { "runs-list": "8812790" } },
  "meta": { "request_id": "…", "duration_ms": 3 } }
```

- WS를 열 수 없는 앱·환경은 처음부터 polling만 쓴다(`useOpsLive({ transport: "polling", poll })` — `url`·ticket 불필요, 원장 구독만, WS 재시도 없음).
- envelope·재전송 규칙(§5.6 ③)은 WS와 같다. `max_events`에서 잘리면 `delivered_through`는 실제로 응답에 담은(또는 평가해 걸러낸) 마지막 seq이며, 클라이언트는 그 값으로 바로 다시 부른다. 인증은 일반 관리자 REST 인증이고 scope는 §10.1 표를 그대로 적용한다(`log.tail`·`action`은 `ops:read`와 `ops:logs` 모두 필요). 권장 주기 5초. 휘발 topic은 대상이 아니며 화면은 REST 조회로 대신한다.

### 5.11 여러 앱의 묶음

- **브라우저는 자기 앱에만 붙는다.** Map 관리자 화면은 Map WS, PinVi 관리자 화면은 PinVi WS. 다른 앱 WS에 붙지 않는다(교차 origin 인증·ticket 비밀 공유를 만들지 않는다).
- PinVi 화면이 Map 데이터를 실시간으로 보지 않는다. PinVi는 Map run을 자기 콘솔에 섞지 않고, Map 콘솔로 가는 링크(서비스 origin 레지스트리)를 둔다. 서버 간 요청은 REST뿐이다(Map 현행 `service:pinvi` `ops:read`).
- 앱을 가로지르는 화면은 두 개다. ① **요청 타임라인**: 서버 간 조회로 합친다(§9.3, 실시간 아님). ② **호스트 지표**: 모든 앱이 같은 원천(§7)을 읽으므로 각 앱 콘솔이 같은 값을 보인다.
- 다섯 앱을 한 화면에서 보는 "포트폴리오 개요"는 이 설계 범위 밖이다. 필요해지면 같은 REST 계약을 읽는 Manager 화면으로 만든다(§15 Q5).

## 6. 이벤트 생산자

### 6.1 Dagster 브리지(앱마다 leader 하나)

앱 코드 위치의 run·step·schedule·sensor 변화를 원장 이벤트로 바꾼다.

- **leader 선출**: API 프로세스들이 5초마다 **pooler를 거치지 않는 전용 DB 세션**(TCP keepalive 짧게, 예 10초·3회)에서 `pg_try_advisory_lock(<앱 네임스페이스 int>, <브리지 int>)`(두 정수 형식 — 다른 advisory 키와 충돌 방지)를 시도한다. 잡은 프로세스는 `ops_bridge_state.epoch`를 1 올리고 자기 epoch를 기억한다. 매 주기 시작에 자기 backend pid가 그 잠금을 아직 쥐었는지(`pg_locks`) 확인하고, 아니면 즉시 leader를 내려놓는다.
- **fencing**: 브리지의 모든 쓰기(이벤트 `emit`·`ops_run_summary`·서명·cursor 전진)는 **한 transaction**이며 그 안에서 `UPDATE ops_bridge_state SET … WHERE epoch = $mine`가 1행을 갱신하지 못하면 rollback한다. 그래서 잠금을 잃은 옛 leader는 상태를 되돌리거나 이벤트를 쓰지 못한다. cursor 전진과 이벤트가 같은 transaction이라 중간에 죽어도 이벤트를 잃지 않는다.
- **겹쳐 읽기(정확성)**: Dagster event log의 `storage_id`와 run `updateTime`도 할당 순서이지 commit 순서가 아니다(§5.7과 같은 문제). 그래서 `afterCursor = 마지막 cursor − 겹침`(최근 200개 id) · `updatedAfter = 마지막 값 − 30초`로 겹쳐 읽고 `dedupe_key`(`dagster-step:<run_id>:<step_key>:<event_type>:<timestamp>`·`dagster-run:<run_id>:<status>`)로 중복을 흡수한다. GraphQL 이벤트에는 storage id가 없어 step 키는 이벤트 성질의 조합이고, `afterCursor`의 storage id는 Dagster cursor(base64 JSON `STORAGE_ID`)에서 읽는다(T-320 구현). run 이벤트는 `ops_bridge_state`의 마지막 상태와 status가 다를 때만 낸다(tag만 바뀐 갱신은 내지 않는다).
- **조회(적응형 주기)**: 진행 중 run이 있으면 2초, 없으면 5초마다 `KtOpsRunsUpdatedSince`(`runsOrError(filter:{updatedAfter, tags:[dagster/code_location]})`). **이번 주기에 상태가 바뀐 run(이미 끝난 run 포함)과 진행 중 run 모두**에 대해 `KtOpsRunEvents`(`logsForRun(afterCursor)`)를 `hasMore`가 거짓이 될 때까지 읽어 step 전이를 낸다. 그래서 두 주기 사이에 시작·종료한 짧은 run과 마지막 step도 빠지지 않는다. run별 `afterCursor`는 `ops_bridge_state`에 같은 fenced transaction으로 저장한다. 로그 줄은 `dagster.run_log` 구독이 있을 때만 휘발로 보낸다(leader 프로세스에서만 나오므로 API를 여러 프로세스로 늘릴 때 휘발 표본 공유와 함께 설계한다). schedule·sensor·location은 60초. 진행 중 run의 자원 표본(procstat, §7.2)은 30초마다 읽어 최대 CPU·RSS를 `ops_run_summary`에 둔다(job 상세 "자원 사용"의 원천).
- **산출**: run 상태 전이 → `dagster.run`, step 전이·재시도 → `dagster.step`, run 종료 → `ops_run_summary` upsert(카탈로그 통계 원천), 실패 종료 → §8 서명·`failure.signature`. 경보는 §8의 `ops_alert_delivery`에 `pending` 행을 서명 갱신과 **같은 fenced transaction**에서 넣고, commit 뒤 전송해 `sent`·`failed`로 바꾼다. 정비 sweeper(leader)가 TTL(5분)을 넘긴 `pending`과 `failed`를 지수 backoff(5분 → 최대 1시간)로 다시 보내고, 5회 실패하면 `failed`로 멈춰 화면에 보인다. 전송과 상태 갱신 사이에 죽으면 한 번 더 갈 수 있다(at-least-once, 받아들임). 재시도가 다 실패한 경보는 보내지지 않은 채 `failed`로 화면에 남는다.
- **의존성 상태**: leader가 앱 설정의 의존 서비스 목록(Dagster·Prometheus·형제 API health)을 60초마다 확인하고 상태가 바뀔 때만 `dependency.health`를 낸다.
- **비용 상한**: 앱당 진행 중일 때 2초에 GraphQL 1 + 진행 중 run 수만큼. Map·Transport·Weather·Geo는 공용 Dagster webserver(Manager ADR-54)를, PinVi는 자체 instance를 읽는다. 네 앱이 같은 webserver를 쓰므로 P0에서 webserver CPU·응답 시간을 실측하고(n150 4코어), 상한을 넘으면 주기를 늘린다. 이 수치는 수용 기준이다.
- **대안 기각**: run status sensor(daemon tick·code server gRPC 부하를 늘리고 step을 못 본다, n150 daemon은 이미 압박 — common `daemon_pool`의 존재 이유), Dagster storage DB의 내부 NOTIFY(`run_events`) 직접 구독(공개 API가 아니라 버전마다 깨질 수 있다), 연결별 조회(Map 현행, O(연결)).
- Map 현행 `record_dagster_run_failure` sensor와 Geo `ops.run_failure_alerts` sensor는 브리지 채택 뒤 지운다(같은 사실 두 곳 금지).

### 6.2 앱 쓰기

- 도메인 상태 변화(Map import job·update request·offline upload, 데이터셋 신선도, 동작 결과)는 그 변경을 commit하는 코드가 같은 transaction에서 `emit_event`를 부른다. 원본 표 statement trigger로 부르는 방식(Map 현행 topic revision trigger)도 허용한다. 어느 쪽이든 한 사실은 한 생산 지점에서만 낸다.
- Map의 ADR-065 causal receipt(POI target 쓰기가 topic revision을 즉시 반영해 읽는 방식)는 원장 trigger를 `IMMEDIATE`로 만들지 않는다. Map 채택 PR이 receipt를 원장 `seq`로 옮기는 방법(예: receipt는 commit 뒤 `live_cursor`로 돌려줌)을 따로 설계한다(§13 P1).
- `log.tail`은 `ops_log`에 저장되는 행(기본 `WARNING` 이상)이 같은 transaction에서 원장에 낸다. `INFO` tail이 필요하면 앱이 `OpsLogHandler` 수준을 낮춘다(부피는 앱 책임).
- 호출 집계(`call.outbound`)는 분 단위 집계를 쓰는 작업이 1분에 한 번 낸다.

## 7. 지표 원천과 run ↔ 프로세스 대응

### 7.1 원천 선택

| 지표 | 원천 | 이유 |
|---|---|---|
| 호스트 CPU·메모리·디스크·PSI | **Prometheus**(소유자 결정 Q3)(n150: Manager가 띄운 Prometheus, 두 호스트 scrape) | 이미 수집 중이고 표준 질의(PromQL)로 얻는다. n150은 node-exporter가 없으므로 **Manager에 n150 node-exporter 추가를 요청**한다(외부 선행, Q3). 그 전에는 cAdvisor root cgroup 값으로 CPU·메모리만 보이고 PSI·디스크는 `unavailable` |
| 컨테이너 CPU·메모리·네트워크·상태 | Prometheus의 cAdvisor 지표 | Manager API는 세션 쿠키 전용이라 서비스가 부를 수 없다 |
| Dagster 동시성·run queue | Dagster GraphQL `instance.concurrencyLimits`·run queue 설정 | |
| DB 긴 transaction·lock·vacuum | 앱 DB의 `SECURITY DEFINER` 함수 `ops_monitor.db_activity()`·`ops_monitor.db_locks()`·`pg_stat_user_tables` | 공유 instance에서 `pg_read_all_stats`를 앱 역할에 주면 **다른 앱 DB의 쿼리 원문까지 보인다**(`datname` 거름은 앱 코드일 뿐 경계가 아니다). 그래서 **DB 관리자(Manager)가 DB마다** 모니터 역할 소유의 함수를 앱이 소유하지 않는 스키마(`ops_monitor`)에 만들고(`datname = current_database()` 고정, `pg_stat_statements`는 `dbid` = 현재 DB로 거름, `pg_blocking_pids` 결과에서 다른 DB의 pid 제거, `SET search_path = pg_catalog, pg_temp`, 객체 스키마 한정), 앱 역할은 `ops_monitor`에 CREATE 권한이 없다, 앱 runtime 역할에는 EXECUTE만 준다. **앱 역할(migration 역할 포함)은 모니터 역할의 구성원이 되지 않는다** — 구성원이면 `INHERIT FALSE`여도 `SET ROLE`로 `pg_read_all_stats`를 얻고, Map처럼 API 컨테이너가 alembic을 돌리면 그 자격이 runtime에 있다. 앱 migration은 함수 존재만 확인하고 없으면 자원 화면 DB 항목을 `unavailable`로 둔다. `pg_stat_statements`도 앱이 소유하지 않는 스키마에 둔다. 쿼리 원문은 돌려주지 않고 `query_id`와 정규화 문(가능하면 `pg_stat_statements`, 아니면 300자 자름 + §10 가림)만 준다 |
| Valkey | 앱이 가진 연결의 `INFO`(Map·Weather) | |
| run 실시간 CPU·RSS·네트워크 | code-server 컨테이너 안 worker 프로세스의 `/proc/<pid>/{stat,status,io}` | §7.2 |

- 호출 경로: 앱 API(leader) → Prometheus HTTP API(`/api/v1/query`, 고정 PromQL 목록만, `bounded_request`). Prometheus는 n150 내부 포트에만 있으므로 odroid로 옮긴 앱(geo·weather·transport)은 Manager가 마련할 n150 Prometheus 질의 경로를 쓴다(Q3).
- Manager API에 서비스 토큰을 더하는 안은 **소유자 결정(Q3)으로 채택하지 않는다.** 외부 선행은 Manager에 두 가지다: ① n150 node-exporter 추가 ② odroid로 옮긴 앱(geo·weather·transport)이 n150 Prometheus에 질의할 경로. Manager의 10초 컨테이너 지표·30일 이력은 Manager 화면용으로 남고 콘솔은 읽지 않는다.

### 7.2 run ↔ 프로세스 대응

`DefaultRunLauncher`라 run은 code-server 컨테이너의 자식 프로세스다. 컨테이너 단위 지표로는 run을 구별하지 못한다.

**2026-12-23:** 정기 수집의 부하는 아래의 Unix socket 수집기 대신 [수집 화면](schedule-settings.md#7-겹침-부하-기록-실시간)의 방식으로 잰다. 코드 위치 안의 스레드가 재서 앱 DB에 적는다. in-flight 호출은 아직 다루지 않는다.

- **대응 키**: run worker 시작 시(앱 Dagster 자원 초기화 훅) 프로세스 제목·환경에 `run_id`를 두고, DB 연결 `application_name`을 `dagster-run:<run_id 앞 8자>`로 둔다(앱 채택 체크리스트). 이것으로 `pg_stat_activity`의 세션을 run에 대응한다.
- **프로세스 표본**: code-server 컨테이너 안의 작은 수집기(`kortravelcommon.ops.procstat`)가 `/proc`에서 run worker(`DAGSTER_RUN_JOB_NAME`·argv의 run_id)를 찾아 CPU 시간·RSS·read/write bytes를 돌려준다. 앱 API leader가 `metrics.run` 구독자가 있을 때만 5초마다 부른다. 네트워크는 프로세스 단위 계수가 없으므로 `/proc/<pid>/net/dev`(컨테이너 네임스페이스 전체)를 쓰고 "컨테이너 전체" 라벨을 붙인다(정확하지 않은 값을 run 값처럼 보이지 않는다).
  - 노출: TCP 포트가 아니라 **컨테이너와 API가 함께 마운트한 Unix socket**(파일 권한으로 API 사용자만) 또는 그것이 불가능하면 앱 비밀 헤더가 필요한 내부 포트. 출력은 허용 목록 필드(`pid`·`run_id`·CPU 시간·RSS·read/write bytes·in-flight 호출 수와 가장 오래된 호출의 target·경과)뿐이며 `/proc/<pid>/environ`·argv 원문은 읽어서 내보내지 않는다(비밀 유출).
  - **in-flight 호출**: run worker는 spawn된 별도 프로세스라 수집기가 그 메모리를 읽을 수 없다. 그래서 각 worker의 calllog 훅이 진행 중 호출 요약(target·시작 시각, 최대 20건)을 worker별 파일(`<공유 tmpfs>/kt-ops/<pid>.json`, 1초마다 원자적 교체, 종료 시 삭제)로 내보내고 수집기가 그것을 읽는다. 파일에는 프로세스 시작 시각(`/proc/<pid>/stat`의 starttime)을 싣고, 수집기는 현재 `/proc/<pid>/stat`과 비교해 다르면(pid 재사용·`kill -9` 잔재) 파일을 버리고 지운다. 호출 로그 표는 끝난 호출만 담는다.
  - **권한 가정**: `/proc/<pid>/io`·`status`는 같은 uid이거나 `CAP_SYS_PTRACE`가 있어야 읽힌다. 수집기는 code-server와 같은 uid로 같은 컨테이너에서 돈다(추가 capability 없음). 이 가정이 깨지는 앱은 해당 필드를 `unavailable`로 둔다.
- **DB lock 대기**: 대응된 세션의 `wait_event_type = 'Lock'` 지속 시간 합.
- 수집기를 두지 않는 앱은 `metrics.run`을 `unavailable`로 둔다(필수 아님).

### 7.3 정체 추정 규칙(§4.5 `stall`)

입력: run 상태·마지막 이벤트 시각, 대응 DB 세션들(`ops_monitor.db_activity()`), procstat의 in-flight 호출, 프로세스 표본, 동시성 slot. CPU는 코어당 비율(`cpu_pct_per_core`, 100 = 한 코어 포화)로 본다.

1. worker 프로세스가 없고 run이 `STARTED` → `NO_PROCESS`(high).
2. 세션 중 `wait_event_type='Lock'`이 30초 이상 → `LOCK_WAIT`(high), `blocked_by` = `pg_blocking_pids`.
3. 세션 중 `idle in transaction` 60초 이상 → `IDLE_IN_TX`(high).
4. 세션 `active` 쿼리 60초 이상 → `DB_ACTIVE`(medium).
5. 진행 중 아웃바운드 호출 30초 이상 → `UPSTREAM_WAIT`(medium).
6. step이 slot을 기다림(`pending_steps`에 포함) → `SLOT_WAIT`(high).
7. DB 세션 없음 + 프로세스 CPU 코어당 80% 이상 → `CPU_BOUND`(medium).
8. 그 밖 → `UNKNOWN`(low).

`suspected`는 경과 > job `max_runtime`의 기준(없으면 common `STALLED_RUN_THRESHOLD_SECONDS` 600초)이거나, 마지막 이벤트 뒤 10분 무이벤트이면서 활동 증거(active DB 쿼리·in-flight 호출·CPU 코어당 20% 이상)가 없을 때 참이다(긴 단일 문장 step의 오탐 방지). 추정은 표시용이며 자동 동작을 일으키지 않는다.

## 8. 실패 서명 알고리즘

목표: 같은 원인의 실패를 하나로 묶고, 다른 원인은 섞지 않는다. 원문 message는 id·시각·숫자가 섞여 묶음을 깨므로 넣지 않는다(common `failure_fingerprint`의 기존 원칙).

```text
components(v1) =
  code_location
  job_name
  failure_reason            # RUN_FAILURE의 failure_reason 또는 STEP_FAILURE·CANCELED(옵션)
  step_key_normalized       # 동적 mapping 접미사 [.*] 제거, 숫자 index 제거
  root_error_class          # Dagster wrapper(DagsterExecutionStepExecutionError 등)를 cause로 최대 8단계 벗긴 형식 이름(모듈 포함)
  sqlstate                  # PG 오류면 SQLSTATE(common pg_error_info), 아니면 ""
  upstream                  # 실패한 step 시도의 원인 사슬(예외 cause)에 붙은 아웃바운드 호출 하나의 "target:status_class"(예 `data-go-kr:4xx`), 공공 API result_code가 있으면 "target:rc=<code>", 원인 사슬에 호출이 없으면 "" — 재시도로 성공한 호출·다른 step의 호출은 넣지 않는다(한 원인이 여러 서명으로 쪼개지지 않게)
  app_frame                 # traceback에서 앱 패키지(설정한 접두) 안의 가장 깊은 frame "module:function", 없으면 ""
signature = "v1:" + hex(sha256("\x1f".join(components)))[:12]
```

- **제외**: worker·launch 장애(`START_TIMEOUT`·`UNEXPECTED_TERMINATION`·`RUN_WORKER_RESTART`)는 결정적 오류가 아니므로 서명 대신 `infra:<reason>` 고정 서명으로 묶고 경보 등급을 낮춘다(common `_TRANSIENT_RUN_REASONS`와 같은 집합).
- **CANCELED**: 상한 초과 자동 취소는 실패로 세며(common 기존 판정) **기본으로 보인다**(`CANCELED:max_runtime:<job>`). 사람이 한 취소(`CANCELED:manual:<job>`)만 기본 제외이고 `include_canceled=true`일 때 보인다.
- **버전**: 구성 요소를 바꾸면 `v2:`로 올린다. 옛 서명 행은 보존하고 새 실패부터 새 서명으로 묶는다(조용한 재묶음 금지).
- **표**: `ops_failure_signature(signature PK, components jsonb, first_seen_at, last_seen_at, count_total, last_run_id, sample_message, state, ack_by, ack_at, ack_memo, mute_until)`, `ops_failure_occurrence(signature, run_id PK, at)`. `count_24h`는 occurrence에서 계산한다.
- **경보**: 새 서명이거나, `resolved`(같은 job이 이후 성공) 뒤 재발이거나, 음소거가 끝난 뒤 재발하면 Telegram으로 한 번 보낸다. `acked`는 경보를 보내지 않되 횟수는 센다. 같은 서명 재발은 1시간에 1회로 묶는다(묶인 재발은 행을 만들지 않고 횟수만 센다). 전달 기록은 `ops_alert_delivery(signature, run_id, channel, status: pending|sent|failed|suppressed, attempts, error_code, created_at, sent_at)`, UNIQUE(signature, run_id, channel)이고 §4.6 `delivery`로 보인다. 쓰기 순서는 §6.1(pending 선기록 → commit → 전송 → 상태 갱신, sweeper 재전송). **경보 채널은 다섯 앱 공용 Telegram bot 하나·운영 그룹 하나다**(소유자 결정 Q4). 메시지 첫 줄에 앱 이름(`[map]` 등)·job·서명을 둔다. common은 메시지 형식과 전달기 인터페이스를 제공하고, bot token·chat id는 비밀로 각 앱 배포 설정에 주입한다(값은 같고 보관은 앱 소유).
- common `failure_fingerprint`·`FailureStreak`(차단기)는 그대로 둔다. 차단기는 "같은 실패 연속"을 위한 짧은 지문을, 콘솔은 사람이 묶어 보는 긴 서명을 쓴다. 두 값을 같은 함수의 두 출력으로 두어 구성 요소 추출 코드를 하나로 한다(`failure_components(instance, run_id)`).

## 9. 로그·요청 타임라인·호출 로그

결정 근거는 [ADR-023](../adr/023-ops-telemetry-commonization-reopens-adr-020.md)이다. 로깅 **설정**(handler·format·structlog 구성)은 계속 앱 소유다. 공통으로 하는 것은 저장 레코드의 모양과 그 레코드를 만드는 훅이다.

### 9.1 요청 ID

- common `RequestIdMiddleware`(순수 ASGI, M4·M4.1, `trust_incoming` 옵션, contextvar, logging Filter)를 T-307 분할분으로 구현한다.
- Dagster run 안에서는 `request_id` 대신 `run_id`가 상관 키다. run을 시작한 동작의 `request_id`는 run tag `kortravel/request_id`로 남겨 타임라인이 run을 요청에 잇는다.
- 앱 → 앱 호출은 자기 `X-Request-ID`를 전달한다(openapi §4.4 흐름 그대로).
- **타임라인 오염 방지**: 브라우저가 고른 `X-Request-ID`를 그대로 믿으면 남의 기록과 같은 값을 만들어 타임라인을 섞을 수 있다. 수신 값은 BFF·서비스 호출자(신뢰 peer)에게서 온 것만 믿고(`trust_incoming`을 peer 단위로), 브라우저 직접 요청은 서버가 발급한다.

### 9.2 저장 레코드

| 표 | 내용 | 생산 |
|---|---|---|
| `ops_log` | system 로그: `log_id, at, level(5단계), logger, event, message(가림), request_id, run_id, actor, detail jsonb(가림)` | common logging Handler(`OpsLogHandler`, `WARNING` 이상 기본, 비동기 배치 INSERT, 큐 상한 초과 시 버리고 버린 수를 지표로) |
| `ops_request_log` | 인바운드 요청: `request_id, at, method, route(템플릿), status, duration_ms, actor, client(해시), bytes_out, error_code` | common ASGI 미들웨어. 기본 표본: 오류·느린 요청(≥1초)·쓰기는 전부, 나머지 GET은 비율(기본 10%) |
| `ops_call_log` | 아웃바운드 호출: `call_id, request_id, run_id, step_key, target, operation, method, url(가림), status, result_code, duration_ms, bytes_in, attempt, error_class, started_at, ended_at` | common httpx 훅(§9.4) |
| `ops_action` | 동작 감사(§4.9) | 동작 처리기 |
| Dagster event log | run 로그 | Dagster 저장소(콘솔은 GraphQL로 읽음, 복제하지 않음) |

PinVi `api_call_logging`·`admin_request_timeline`, Map `system_log`·`api_call_log`, Transport `raw_api_responses`는 채택 때 이 표로 옮기거나(같은 사실 두 곳 금지) 원천 보관 표로 남기고 `ops_call_log`가 참조한다(Transport의 원문 응답 보관은 데이터 원천 목적이라 별개다 — §1.3).

### 9.3 요청 타임라인(앱 간 병합)

1. 받은 앱이 자기 표(`ops_request_log`·`ops_call_log`·`ops_log`·`ops_action`)에서 `request_id`로 항목을 모은다.
2. 자기 `ops_call_log`에 다른 kor-travel 앱으로 간 호출이 있으면, 그 앱의 `GET {ops}/timeline/{request_id}?local_only=true`를 서비스 토큰(`ops:logs`, §10.1)으로 부른다. 깊이 1(되부르지 않음), 앱당 2초, 전체 4초.
3. 시각순으로 합치고, 부른 앱마다 `meta.sources`에 결과(`ok`·`unavailable`)를 둔다. 시계 차이는 표시만 하고 보정하지 않는다.
4. 대상 앱 주소는 서비스 origin 레지스트리(Manager ADR-58)에서 파생한 앱 설정으로 얻는다. 임의 URL을 받지 않는다(SSRF 방지).

### 9.4 아웃바운드 호출 로그 훅

`kortravelcommon.ops.calllog.instrument(client, *, target, operation_of, sink)`가 `httpx.AsyncClient`·`Client`에 event hook을 단다. PinVi `api_call_logging`(호출 지점 약 20곳에서 검증된 손실 허용 큐)을 이식 원천으로 삼는다(출처 표기, [licensing](../standards/licensing.md)).

- 쓰기 경로: 프로세스별 메모리 큐(상한 1024, 배치 100, 0.25초 flush, 일시 오류 1회 재시도). 넘치거나 DB가 실패하면 버리고 버린 수를 지표로 센다. 호출 로그 때문에 업무 호출이 느려지거나 실패하지 않는다.
- 큐 종료의 제한 시간(기본 5초)은 작업자 종료와 마지막 저장을 함께 포함한다. 제한 시간 안에 저장하지 못한 기록은 버린 수에 더한다.

- 기록: 시작·끝·상태·바이트·예외 형식·시도 번호. 본문은 저장하지 않는다(공공 API 결과 코드처럼 앱이 추출기를 주면 `result_code`만).
- 상관: contextvar의 `request_id`·`run_id`·`step_key`(Dagster op 실행 중이면 앱 Dagster 자원이 설정).
- quota: 앱이 target별 quota 원천(일 한도·사용량)을 주입하면 `call.outbound` 집계에 싣는다.
- 재시도·circuit 정책은 넣지 않는다(ADR-020 #11 그대로 — 호출 자리의 결정).
- common `bounded_request`는 HTTPX hook 금지를 유지하고 `sink` 인자로 같은 모양의 기록을 낸다. 일반 httpx client는 `instrument()` hook을 쓴다(소유자 결정 Q7, A안).

## 10. 보안·가림(redaction)

- **가림 규칙 정본**은 common Python 패키지의 데이터 파일 `kortravelcommon/ops/redaction.json` 하나다. UI 패키지는 빌드 때 생성한 `ops-redaction.gen.ts`를 쓰고 동등성 시험으로 drift를 막는다. 앱은 규칙을 더할 수 있으나 뺄 수 없다.
- 규칙(초안):
  - **키 이름**: 소문자로 바꾸고 `-`·`_`를 지운 뒤 **부분 문자열**로 맞춘다 — `password`·`passwd`·`secret`·`token`·`apikey`·`servicekey`·`authorization`·`cookie`·`privatekey`·`dsn`·`session`·`ticket`·`credential`·`signature`, 그리고 openapi M8.1 Purpose 어휘(`servicetoken`·`adminproxysecret`·`opstoken`)는 이 규칙으로 잡힌다. 정확 일치 키: `crtfc_key`·`confmkey`·`code`(OAuth 문맥).
  - **URL query 매개변수 이름**: 위 규칙 + `key`(VWorld)·`serviceKey`(data.go.kr)·`apiKey`. scheme 없는 경로+query(`GET /v1/x?key=…`, `relative_url_pattern`)도 같은 매개변수 규칙으로 가린다(2026-12-13). 키 부분 문자열에 `authkey`·`certkey`·`accesskey`·`appkey`를 더했다. 경로+query 토큰(앞에 RFC 3986 경로 글자가 아닌 글자, `?` 앞에 `/`가 하나 이상)이면 host·`word:` 접두가 붙어도(`api.example.com/v1?key=…`·`endpoint:/v1?key=…`) 가린다. `/`가 없는 맨 query(`?key=…`·`a?key=…`)도 이름 규칙으로 가리고(문장 속 `?`일 수 있어 40자 불투명 값 규칙은 쓰지 않는다), 첫 `?` 앞에 `/`가 없고 뒤에 경로가 붙은 토큰(`what?/v1/x?key=…`)은 첫 `?` 뒤를 경로+query로 다시 읽는다(2026-12-17). 비밀이 아닌 매개변수 값 안의 중첩 query(`next=https://y/q?key=…`·`a=1?key=…`)도 깊이 8까지 다시 읽고 넘으면 값 전체를 가리며, `;` 구분 매개변수(`a=1;code=…`)와 URL 밖·escape된 구분자 뒤 매개변수(`q=a b&key=…`·`&amp;code=`·JSON `\u0026key=`)도 가린다. query 이름은 영숫자만 비교한다(`key%20`·`key[]`·`X-Amz-Credential`). 정확 일치에 `sig`·`licensekey`·`clientkey`·`consumerkey`·`subscriptionkey`·`masterkey`·`signingkey`·`encryptionkey`를 더했다. 이름 끝말(`*key`) 규칙은 공용에 두지 않는다 — `target_key`·`job_key`·`sortKey`·`Idempotency-Key`·`monkey` 같은 비밀 아닌 이름을 가리기 때문이다(Python `Redactor(extra_query_suffixes=…)`로 앱이 더한다). 이미 가린 `[REDACTED]`는 다시 가리지 않는다. 상대 URL 값은 공백·따옴표·`<>`·backtick에서 끝난다(`)]}`에서 끊으면 `key=ab)TAIL`의 꼬리가 새므로 2026-12-17부터 끊지 않는다). `serviceKey=`·`*key=`·`token=` 꼴은 값 패턴이 잡는다. 맨 `key=`·`sig=`는 2026-12-18부터 따옴표 값이거나 16자 이상 불투명 토큰일 때만 잡고(아래 2차 후속), `code=`는 잡지 않는다. 남은 한계: 퍼센트 인코딩된 callback 경로 안의 `state`, callback query의 두 번째 `state`, 전각 콜론(`：`) Telegram token. 앱이 이런 문자열을 남기면 `extra_value_patterns`로 더한다.
  - **자유 텍스트**(예외 message·로그 message·`reason`·`memo`): 텍스트 안의 URL을 찾아 query를 위 규칙으로 가리고, 아래 값 패턴을 적용한다. httpx 오류 message는 URL 전체를 담는다.
  - **값 패턴**: `Bearer \S+`·`KakaoAK \S+`·JWT(`eyJ[\w-]+\.[\w-]+\.[\w-]+`)·URL userinfo(`://user:pass@`)·PostgreSQL DSN 비밀번호·Telegram bot token 경로(`/bot<digits>:<token>/`)·40자 이상 hex/base64 덩어리(query 값 한정). 2026-12-17 PinVi·Geo 자체 규칙과 리뷰 누출 꼴을 옮겼다: `(Proxy-)Authorization:` 값 전체(알려진 스킴 단어만 남기고 줄 끝 또는 닫는 따옴표까지 — Digest `response=`·SigV4 `Credential`/`Signature`·NTLM·Negotiate 포함, 상태 단어 `missing`·`required`·`invalid`…·`null`·객체는 그대로), `authorization=` 할당, 스킴 값의 따옴표·유니코드 공백·`Basic:`, `(Set-)Cookie:` 값 전체, 이름이 `session`·`sessionid`·`session_id`·`sessid`·`.sid`로 끝나는 쿠키·할당(이름 앞이 이름 글자가 아닐 때, 값이 상태 단어 `closed`·`rollback`·`expired`·`none` 등이면 그대로), `/`·`?`·`&` 뒤 덩어리 안의 `;sid=`·`;key=`(맨 텍스트 `a=1;key=nightly`는 제외), 실제 모양의 Telegram bot token(8~10자리 id + 35자 — 2026-12-18부터 6~12자리 id + 30자 이상, 맨 꼴은 `AA`로 시작하거나 `bot` 접두, `%3A`·`%253A`), OAuth `state` — `callback`·`authorize`·`oauth2/code`·`oauth2/…/auth`·`(oauth|sso|auth|login)/redirect` 경로의 query·fragment이거나 같은 query·fragment에 `code`·`id_token`·`access_token`·`error`·`session_state`가 있을 때만(`&amp;` 포함, `/api/redirect?state=FAILED`·`#state=running`은 그대로, `code`는 원래 query 정확 일치 — URL 밖 맨 `&code=`의 1~10자리 숫자 값만 행정 코드로 남긴다), escape된 JSON 할당(`{\"password\": \"x\"}`)과 `passphrase`·`crtfckey`·`confmkey`·`subscription-key` 할당.
  - **2차 후속(2026-12-18)**: 따옴표로 감싼 비밀 값(JSON 문자열·작은따옴표, `\"`·`\'` escape, JSON-in-JSON 안쪽 escape 따옴표 포함)은 따옴표를 남기고 안만 가린다(JSON 줄이 깨지지 않는다). 빈 따옴표 바로 뒤에 붙은 값도 가린다. 따옴표 없는 값은 JSON escape의 `\`를 먹지 않는다(`\\`는 escape 한 쌍으로 본다). `token` 뒤 공백과 `=`가 오면 스킴 규칙이 아니라 할당 규칙이 잡는다. 맨 `key=`·`sig=`는 줄 머리·공백·`,[({:"'` 뒤이고 값이 따옴표 값이거나 16자 이상 불투명 토큰(`[A-Za-z0-9_+/=.%~-]`)일 때만 가린다 — 파티션 키·S3 key·캐시 key(`2026-12-01`·`backups/x.dump`·`feature:123`)와 `a=1;key=nightly`·`obj.key=`·`monkey=`는 그대로다. 따옴표 없는 짧은 값(16자 미만)·불투명 글자 밖 글자(`:`·`@`·`!`)가 섞인 값·4096자를 넘는 값은 맨 `key=`로는 잡지 않는다(한계 — 그런 비밀은 앱 `extra_value_patterns`). 반대로 16자 이상 경로형 값(`key=backups/2026/x.dump`)은 base64 비밀과 구분하지 않고 가린다(`/`를 빼면 base64 비밀이 샌다 — 과잉 가림 쪽을 고른다). Telegram token은 id 6~12자리(맨 꼴은 `AA` 시작, `bot` 접두는 30자 이상). percent-encoding된 중첩 query 이름(`%3F`·`%26`·`%3B`와 이중 인코딩 뒤 비밀 이름 + `%3D`/`%253D`)의 값은 다음 `&`까지 가린다 — 이름 목록은 정본 키 목록을 모두 덮는지 시험이 본다(앱 `extra_query_suffixes`는 적용되지 않는다, 삼중 인코딩·인코딩된 이름 글자는 한계). `post_text` 패턴 `query_value_tab_tail`은 URL·조각으로 나눠 가린 뒤 합친 텍스트에서 `?key=[REDACTED]<TAB>꼬리` 바로 뒤에 `&이름=`이 이어질 때만 꼬리까지 지운다(꼬리 조각에 `:`·`?`·`#`가 있으면 다른 열로 본다). 끝·공백·줄바꿈으로 끝나는 TAB 꼬리, 16개를 넘는 TAB 조각은 TAB 구분 로그 열과 구분할 수 없어 남는다(한계). IPv4는 대역 표기(`203.0.113.0/24`)만 남기고 맨 `x.y.z.0`은 실제 host일 수 있어 계속 가린다 — `pii_masking.mask_ip` 결과를 다시 가리지 않으려면 앱이 직접 처리한다.
  - **DB 오류**(2026-12-25): SQLAlchemy의 `[parameters: …]`, PostgreSQL의 `Key (열)=(값)`과 `Failing row contains (…)`(한국어 문구 포함)는 줄 끝까지 가린다. `Failing row contains`의 값이 여러 줄이면 닫는 괄호로 끝나는 줄까지 가린다. 괄호 뒤에 같은 줄로 글이 이어지면 뒤의 줄까지 가릴 수 있다. 열 이름, 제약 이름, SQL은 남는다.
  - **개인정보**: 이메일·전화번호·공인 IP 주소 패턴은 `[REDACTED:pii]`(사설·loopback·link-local·CGNAT IP는 제외). 클라이언트 식별은 IP 해시가 아니라 앱 비밀 키의 HMAC(키 교체 가능)이다. `actor`는 이메일이 아니라 앱의 불투명 사용자 id다.
  - 치환 문자열 `[REDACTED]`. 길이·접두사를 남기지 않는다.
  - **URL은 파싱 가능하게 유지한다**(2026-12-12, PinVi #873): userinfo는 `redacted@`, 공인 IPv4 host는 `redacted.invalid`로 바꾼다(괄호 텍스트를 host에 넣지 않는다). 사설·loopback·link-local·CGNAT(Tailscale `100.64/10` 포함) IPv4는 기반 시설 주소라 개인정보로 가리지 않는다. 공인 IPv6·IPv4-mapped 공인 주소·비정규 숫자 host(0으로 시작하는 octet, 10진/16진 정수)·개인정보/앱 추가 패턴에 걸리는 host 이름도 `redacted.invalid`다. host 이름 자체(`nip.io`류 포함)는 가리지 않는다. 알려진 한계: 인코딩 안 된 `/`가 든 비밀번호(`u:pa/ss@`)는 `/` 앞까지만 userinfo로 보지 못한다, `:` 없는 토큰 userinfo에 `?`·`#`가 섞이면(`tok#en@`) userinfo로 판정하지 못한다, `:` 뒤 숫자 5자리 이하 + `?` + 뒤에 `=`가 오는 비밀번호(`u:1234?a=b@`)는 `host:port?k=v`와 구분되지 않아 query로 본다, 경로 조각에 든 키(VWorld WMTS `/1.0.0/<KEY>/`)는 앱 `extra_value_patterns`로 가린다. 비밀번호의 인코딩 안 된 `?`·`#`도 userinfo로 보고, 값이 URL인 할당(`token=https://…`)은 URL을 나누기 전에 가린다. 호출 기록 생성·가림의 예외는 호출 경로로 올리지 않는다(세고 버린다).
  - **계약 허용 키**: 부분 문자열 규칙에 걸리지만 비밀이 아닌 계약 필드(`signature`·`open_signatures`·`same_signature_count_30d` — 실패 서명 식별자·건수)는 정확 일치 허용 목록(`contract_allow_keys`)으로 키 단위 치환에서 뺀다. 값의 자유 텍스트 가림은 그대로 적용한다.
- **적용 지점**: 원장 `emit_event` 직전, `ops_log`·`ops_call_log`·`ops_action`(reason·memo) 저장 직전, Telegram 등 외부로 나가는 경보 본문, REST 응답 직렬화 직전(이미 가린 값 재검사), UI JSON 창(이중 방어). 저장 전에 가리므로 DB에도 원문이 없다.
- **이벤트에 비밀 없음·자유 텍스트 없음**: `ops:read` topic의 원장 `data`에는 식별자·상태·분류 코드만 둔다. `sample_message`·`ack.memo`·예외 message 같은 자유 텍스트는 원장에 넣지 않고 `data_ref`로 REST에서 scope를 다시 판정해 읽게 한다. 로그 원문은 가린 뒤 2 KiB로 잘라 `ops:logs` topic(`log.tail`)에서만 보낸다.
- **CSWSH**: WS `Origin` 허용 목록 + 1회용 ticket. 쿠키만으로 WS를 인증하지 않는다.
- **SSRF**: 타임라인 병합·Prometheus·Dagster·procstat 대상은 설정 고정 목록만.
- **로그 주입**: 로그 message는 React text로만 렌더한다(HTML 해석 금지).
- **동작 권한**: 동작마다 필요한 역할을 서버가 확인한다. `allowed_actions`의 `disabled_reason: "FORBIDDEN"`은 표시용이며 실행·recover 시 다시 확인한다.
- **DB 권한**: 공유 instance라 `pg_read_all_stats`를 앱 역할에 주지 않는다(§7.1 `SECURITY DEFINER` 함수).

### 10.1 scope 표(REST·polling·WS 공통)

| scope | 허용 | 비고 |
|---|---|---|
| `ops:read` | 개요·카탈로그·job·실행·실패 서명·스케줄·데이터셋·호출 집계·의존성 REST, 원장 topic(`log.tail`·`action` 제외) | 서비스 토큰(PinVi → Map)은 이것만. 가린 자유 텍스트(`failure.chain[].message`·`sample_message`·`ack.memo`)는 `ops:logs`가 없으면 응답에서 뺀다 |
| `ops:logs` | `ops:read`에 추가해 `action` 구독, 최근 동작과 실패 확인자, `GET {ops}/logs`·`.../events`·`GET {ops}/timeline/*`·`GET {ops}/calls/{call_id}`, `log.tail`·`dagster.run_log` | 타임라인 서버 간 조회(§9.3)는 서비스 토큰에 `ops:logs`를 따로 준다 |
| `ops:audit` | 다른 계정의 동작까지 담긴 `action` 이벤트. 없어도 구독은 거절하지 않고 이벤트만 보내지 않는다 | 관리자에게만 준다 |
| `ops:metrics` | `GET {ops}/resources`·`.../metrics`·`.../stall`, 휘발 지표 topic | |
| 동작 | `POST {ops}/actions` — scope가 아니라 동작별 역할 | §4.9 |

어느 경로(REST·`GET {ops}/live/events`·WS)로 오든 같은 표로 판정한다. 관리자 세션은 앱 역할 정책이 scope 집합으로 바꾼다(앱 소유).

## 11. 보존 기간

| 표 | 기본 보존 | 방식 |
|---|---|---|
| `ops_event`(원장) | 24시간(재개 창) | **seq 기준** 삭제와 `purged_through` 갱신(§5.7) |
| `ops_event_pending`·`ops_event_txmark` | commit 시 비움(남은 행은 비정상 — 지표로 감시) | — |
| `ops_live_ticket_claim` | 만료 + 60초 | 발급·claim 때 함께 삭제(Map 현행) |
| `ops_log` | 14일 | 일 단위 partition 또는 일괄 삭제(앱 부피로 선택) |
| `ops_request_log` | 7일 | 동일 |
| `ops_call_log` | 30일(quota·원인 분석) | 동일 |
| `ops_action` | 400일(감사) | 일괄 삭제 |
| `ops_failure_signature` | 마지막 발생 뒤 180일 | 일괄 삭제 |
| `ops_failure_occurrence`·`ops_alert_delivery` | 90일 | 일괄 삭제 |
| `ops_run_summary` | 90일 | 일괄 삭제 |
| Dagster event log | Dagster 설정(콘솔 범위 밖) | — |

- 삭제는 common `purge_older_than(conn, table, ts_column, keep, batch=5000, budget_seconds)`를 앱의 기존 정비 Dagster job이 부른다. 짧은 transaction으로 나눠 긴 잠금을 만들지 않는다.
- `ops_event`는 위 표의 시간 방식이 아니라 §5.7의 seq 기준 삭제만 쓴다. 보존 값은 앱 설정으로 바꿀 수 있고 클라이언트는 `hello.replay.purged_through`로 창을 안다.

## 12. common과 앱의 책임 경계

| 위치 | 담는 것 |
|---|---|
| `@kor-travel/ui`(TS) | 계약 타입(`ops-contract.ts`, 아래 Python 모델의 JSON Schema에서 생성), `ops-status.ts` 레지스트리, `useOpsLive`·`useOpsLiveQuery`, `OpsLiveBadge`, 화면 부품(`OpsOverview`·`DagsterCatalog`·`JobDetail`·`RunDetail`(간트·원인 사슬·이벤트 로그)·`FailureInbox`·`ScheduleBoard`·`DatasetFreshness`·`ResourceBoard`·`CallExplorer`·`LogExplorer`·`RequestTimeline`), `ActionButton`(tier 0~3 확인 흐름·`action_id`(`Idempotency-Key`) 생성·5결과 표시·`unknown` 상태 확인), `JsonModal`(가림 이중 적용), `ops-redaction.gen.ts`. 데이터 조회 함수는 앱이 주입한다(기존 `DagsterOperations` 방식) |
| `kortravelcommon`(Python, extra `ops`) | `ops.models`: 운영 계약의 Pydantic 모델(정본 — 앱 OpenAPI export에 그대로 포함되고 앱 `gen:types`가 생성, common UI 타입은 같은 모델의 JSON Schema 스냅샷에서 생성해 drift 시험) / `ops.cursor`: S3 cursor 코덱(kid 교체) / `ops.live`: FastAPI WS 라우터 생성기(`build_live_router(auth, topics, tailer)`), 구독 색인·송신 큐·backpressure·heartbeat, polling 대체 라우트 / `ops.ticket`: 검증기(+ TS 발급기와 같은 형식의 Python 발급기) / `ops.events`: 원장 DDL 생성기(alembic에서 부르는 SQL 문자열), `emit_event` 호출 도우미, tailer, leader 선출 / `ops.dagster_bridge`: 명명 operation 레지스트리·scope 주입·브리지 루프(앱이 매핑 콜백 주입) / `ops.actions`: 멱등 동작 처리기 골격(`ops_action` 저장·5결과·recover) / `ops.signature`: `failure_components`·`signature_v1` / `ops.redaction`: 규칙 데이터와 적용 함수 / `ops.calllog`: httpx 훅 / `ops.request_log`·`ops.log_handler` / `ops.procstat`: run worker 표본 수집기(Unix socket, 허용 필드만) / `ops.purge` / 기존 `RequestIdMiddleware`(T-307) |
| 각 앱 | 운영 접두·인증·역할 정책·세션, 원장·로그 표 migration(common DDL 생성기 사용), 어떤 도메인 변화가 이벤트인가, 앱 확장 topic(`x.<app>.*`)·화면, 데이터셋 레지스트리와 신선도 규칙, quota 원천, Telegram 전달기와 비밀, 동작별 허용 판정(`allowed_actions` 계산의 앱 몫), 보존 값, 배포 |
| Manager(외부 선행) | n150 node-exporter 추가, odroid 앱 → n150 Prometheus 질의 경로, 공용 운영 Telegram bot·그룹, 모니터 DB 역할, 서비스 origin 레지스트리 파생 설정 |

의존 방향은 그대로다: 앱 → ui → tokens, 앱 → py. common은 앱 DB·비밀·도메인을 갖지 않는다.

## 13. 단계별 채택과 앱 채택 체크리스트

| 단계 | 범위 | 담당 | 수용 기준(요지) |
|---|---|---|---|
| P0 공용 프리미티브 | common py `ops` extra(모델·cursor 코덱·원장 DDL·tailer·WS 라우터·ticket(ADR-015 프리미티브 — T-320에 포함, §5.2-7 예외)·signature·redaction·actions 골격·calllog·purge), ui 계약 타입·레지스트리·`useOpsLive`·`ActionButton`·`JsonModal` | 이 저장소 | 단위 시험(순서·재개·handoff·reset·backpressure·삭제 경계·가림·서명 고정 벡터), 동시 commit 역전·긴 transaction·savepoint rollback·REPEATABLE READ 생산자·RR 생산자 + 같은 `dedupe_key`·458형 deferred 잠금과의 교착·삭제 중 재전송을 실제 PostgreSQL로 재현하는 통합 시험, **원장 잠금 보유·대기 p99·WAL fsync p99·브리지 catch-up 500 이벤트의 subtransaction 수·tail 조회 비용·브리지 GraphQL 비용 실측 기록**, 2인 리뷰 |
| P1 Map | 기존 `/v1/ops/live` 교체(연결별 폴링 → 원장 tail, 재개·lease), 458 topic revision을 원장 이벤트로 대체하고 458 퇴역(ADR-065 receipt 재설계 포함), Dagster 브리지(`record_dagster_run_failure` sensor 대체), 실행 상세·실패 알림·로그 화면, 로그 cursor S3 | Map | 기존 topic 기능 회귀 없음, Dagster 실패가 WS로 온다, 라이브 e2e |
| P1 PinVi | request timeline·debug logs·api_call_logging을 §9 레코드로, 공용 화면 채택 | PinVi | 타임라인이 PinVi → Map 호출을 잇는다 |
| P1 Concierge | 데이터 평면(원장·로그·호출·요청 ID), `{ops}` REST·WS·브리지(공용 plane의 concierge code location), 공용 화면 채택 + `crawl_runs` 앱 확장 칸 (§13.2) | Concierge | Dagster 실패가 WS로 온다, LLM·YouTube 호출이 `ops_call_log`에 가려진 채 남는다, 라이브 e2e |
| P2 Geo·Transport·Weather | 각 저장소의 Dagster 운영 화면·프록시를 공용 계약으로 | 다른 에이전트 | 아래 체크리스트 |
| P3 지표 | n150 호스트 지표(외부 선행), procstat, 자원 화면 | Manager·앱 | PSI·디스크가 `unavailable` 아님 |

### 13.1 앱 채택 체크리스트

1. common py 핀을 `ops` extra 포함 버전으로 올리고 ui·tokens tarball을 그 catalog로 바꾼다.
2. migration(runtime 역할 권한은 §5.7 "권한 강제"대로 `emit_event` EXECUTE만, CI에 `SET CONSTRAINTS ALL` grep): `ops_event`·`ops_event_pending`·`ops_event_txmark`·`ops_event_seq`(CACHE 1)·`ops_event_watermark`·deferred trigger·`ops_live_ticket_claim`·`ops_bridge_state`·`ops_run_summary`·`ops_failure_*`·`ops_alert_delivery`·`ops_action`·`ops_log`·`ops_request_log`·`ops_call_log`(common DDL 생성기). 앱 runtime 역할에 권한 부여를 같은 migration에서(Map 458의 42501 교훈).
3. `{ops}` 접두와 인증 의존성 결정, `GET {ops}/capabilities` 구현.
4. ticket 발급 위치 결정(BFF 또는 API), 비밀 1개(32바이트 이상) 추가, `Origin` 허용 목록 설정.
5. 브라우저가 API origin `{ops}/live`에 직접 붙도록 공개 API URL 설정, 서버 `Origin` 허용 목록(관리자 화면 origin), API 앞 proxy가 있으면 upgrade 허용·idle timeout ≥ 60초 확인(Q1).
6. Dagster 명명 operation 레지스트리에 앱 코드 위치·저장소 등록, Next `/api/dagster/*` 프록시 삭제.
7. 도메인 이벤트 생산 지점에 `emit_event`(한 사실 한 지점), 앱 확장 topic 선언.
8. Dagster 자원에서 `application_name = dagster-run:<id8>`, run tag `kortravel/action_id`·`kortravel/request_id`, contextvar `run_id`·`step_key` 설정.
9. httpx client에 `calllog.instrument`, quota 원천 주입.
10. `RequestIdMiddleware`·`OpsLogHandler`·요청 로그 미들웨어 등록, 기존 앱 로컬 구현 삭제.
11. (외부 선행: DB 관리자) Manager가 앱 DB마다 `ops_monitor` 스키마·모니터 역할 소유 `SECURITY DEFINER` 함수(`SET search_path = pg_catalog, pg_temp`)를 만들고 앱 runtime 역할에 EXECUTE만 준다. 앱 역할은 모니터 역할 구성원이 아니며 앱 migration은 존재만 확인한다(§7.1). 브리지 leader 전용 DB 세션은 pooler를 거치지 않는다.
12. 공용 운영 Telegram bot token·chat id(Q4)를 비밀로 주입하고 실패 서명 경보 켜기.
13. 보존 job에 `purge_older_than` 등록(정비 역할 엔진). `ops_action`은 lease가 끝난 오래된 `in_progress`를 먼저 `unknown`으로 확정하고(원장 이벤트 없음) 완료 행만 지운다 — dev8·dev9 DDL로 만든 스키마는 **앱 배포 전** `store_patch_sql(cfg)`를 migration에 더해 열·권한·감사 trigger를 맞춘다. 정비 역할은 runtime 역할과 겹치면 안 되고 trigger가 만료 확정만 허락한다.
14. 공용 화면 연결, 앱 확장 칸 링크 등록(`opsMenuGroups({ extensions, extensionsLabel })`), `ops-status` 레지스트리 밖 enum 렌더가 없는지 시험. 목록 화면의 `listSources`(그 목록을 채우는 `meta.sources` 이름)를 넘긴다 — `DatasetFreshness`·`FailureInbox`는 기본이 빈 목록(앱 원장·레지스트리)이라 넘기지 않으면 원천 확인 불가 때도 빈 목록이 "없음"으로 보인다. 동작 `onResult`에서 `accepted`면 스냅샷을 다시 읽는다(반영 대기 해제 — `meta.generated_at`이 바뀌어야 풀린다).
15. 라이브 e2e: 연결·재연결(서버 재시작 1012 포함)·since 재개·reset·polling 대체·tier 3 동작·`unknown` 복구·재조회 확정.
16. 계약 모델은 `kortravelcommon.ops.models`의 `Ops*`만 쓴다(앱 OpenAPI에 그대로 넣어도 schema 이름이 부딪히지 않는다 — 내보내기 개명 금지). UI 타입은 `@kor-travel/ui/ops`(생성 타입)에서 가져오고 앱이 같은 모양을 다시 정의하지 않는다.
17. run 상세의 `allowed_actions`는 `dagster_ops.run_allowed_actions(status, run_id=…, can_terminate=…, has_app_state=…)`로 만들고 역할로 거른다(정상 취소 tier 2 / 강제 종료는 끝나지 않은 run, tier 3 / 재실행). 동작 처리는 `execute_run_action`(`RunAction.CANCEL`·`FORCE_CANCEL`·`REEXECUTE`).
18. `unknown` 동작은 두 길이 있다: 대상을 다시 조회해 결과를 알 수 있으면 `ActionStore.resolve_unknown`(재실행 없음, 감사 `resolved_by = requery`), 아니면 운영자 recover(`reopen_for_recover` → 재전송). 화면의 "결과 확인"은 앞의 길이다.
19. 스케줄·센서 항목에 `repository`·`code_location`을 채운다 — 둘 다 없고 `job_key`도 없는 센서는 UI가 `SCOPE_UNKNOWN`으로 조작을 막는다.
20. 화면을 앱 페이지에 넣을 때 페이지 h1은 앱이 갖고 `RunDetail`·`JobDetail`·`FailureSignatureDetail`은 `headingLevel`(기본 2)로 맞춘다. 이벤트 로그 서버 step 필터는 `events.onStepKeyChange` + `GET .../events?step_key=`.
21. 호출 기록 의미: `instrument()`·transport는 응답 **본문이 끝난 시점**에 기록한다(다운로드 시간·실제 바이트). 본문을 끝까지 읽지 않거나 읽다 끊기면 `result_code = BODY_INCOMPLETE`, 취소(`wait_for` 타임아웃·run 종료)는 `CANCELLED`(transport·`bounded_request`). 응답 없는 실패까지 남기려면 transport 래퍼를 쓴다.

### 13.2 Concierge 채택 메모(2026-12-12 조사, concierge `origin/main` `612c1cb`)

체크리스트(§13.1)를 concierge에 적용할 때 다른 앱과 다른 점만 적는다. 작업은 concierge `docs/tasks.md` T-221.

- **DB 역할이 하나다.** 공용 instance의 `kor_travel_concierge` DATABASE를 앱 역할 `kor_travel_concierge_app` 하나가 소유·실행한다(migration 역할 = runtime 역할). §5.7 "권한 강제"(runtime은 `emit_event` EXECUTE만)는 역할이 갈리지 않아 DB 경계로는 강제되지 않는다 — 원장 표 직접 쓰기 금지는 코드 규칙 + CI grep으로만 지킨다. 역할 분리는 Manager db-init 변경이 필요한 별도 결정이며 채택을 막지 않는다. `ops_monitor`(§7.1)는 이 역할에 EXECUTE만 준다(모니터 역할 구성원 아님).
- **원장 스키마는 `ops_console`**로 둔다(PinVi와 같은 이름 — 앱 업무 표와 섞지 않고 백업·보존을 따로 다룬다).
- **호출 로그는 두 프로세스 종류에서 난다.** API 프로세스와 Dagster run worker(code-server 자식, op 하나 = 프로세스 하나) 각각에 `QueueCallSink`를 둔다. run worker의 sink는 run의 DB 연결 수명 안에서 시작·종료(flush)한다. Gemini·DeepSeek는 동기 `requests`라 `instrument()`가 걸리지 않으므로 호출 지점에서 `build_call_record`로 같은 모양을 낸다. 키는 URL query(`key=`)·헤더(`x-goog-api-key`·`Authorization`)에 있으므로 §10 가림이 그대로 잡는다 — 본문(프롬프트·자막)은 저장하지 않는다.
- **`datasets` capability는 처음에 두지 않는다.** concierge에는 주기·SLA를 가진 데이터셋 레지스트리가 없다(`source_targets`의 스캔 주기는 사용자 입력 대상이지 데이터셋 신선도가 아니다). 필요해지면 앱 확장 칸으로 먼저 보인다.
- **앱 확장 칸**: `crawl_runs` 작업 큐(상태·단계 로그·재시도·취소)는 기존 `/jobs` 화면을 `/ops/x/jobs`로 두고, 도메인 상태 변화는 앱 확장 topic `x.concierge.crawl_run`(같은 transaction `emit_event`)으로 낸다.
- **ticket은 BFF가 발급**한다(세션이 Next BFF에 있다). API는 `KTC_ADMIN_PROXY_SECRET`과 별개의 ops live 비밀(32바이트 이상)을 BFF와 공유한다.
- **Manager 몫**: registry `conc` target에 `ops_console` 블록(`app: concierge`, `api_service: kor-travel-concierge-api`, `admin_origin_env: KTDM_PROD_URL_CONCIERGE`, `database: kor_travel_concierge`, `runtime_roles: [kor_travel_concierge_app]`)과 그 DB의 `ops-monitor provision`. Manager 외부 선행 PR(#691) 병합 뒤 별도 작은 PR로 연다.
- **배포**는 Manager `conc` target(n150)이며 Claude가 맡는다(소유자 결정 2026-12-12). PR마다 배포 메모를 남긴다.

## 14. 실패 모드

| 상황 | 동작 |
|---|---|
| DB 일시 장애 | tailer 조회 실패 → 연결 유지, `hb` 계속(`delivered_through`는 멈춤), 복구 뒤 `seq > hw`로 이어 감. 원장 보존 안이면 손실·reset 없음 |
| 원장 보존 창을 넘는 끊김 | 재구독 시 `reset{window_exceeded}` → 스냅샷 재조회 |
| API 프로세스 재시작·배포 | `bye{1001}` → 클라이언트 즉시 재연결·`since` 재개 |
| 브리지 leader 사망·세션 유실 | 잠금 해제 → 5초 안에 다른 프로세스가 epoch를 올리고 `ops_bridge_state`부터 이어 감. 옛 leader의 쓰기는 epoch 검사로 rollback, 겹쳐 읽은 중복은 `dedupe_key`로 흡수 |
| 원장 잠금 대기 초과 | 그 commit 실패(도메인 쓰기와 이벤트 원자성). 지표로 감시, 실측 기준 초과 시 ADR-022 재검토 |
| Dagster webserver 불통 | 브리지 backoff, `dependency.health`·`meta.sources.dagster = unavailable`, 카탈로그는 마지막 원장 요약을 `stale`로 표시 |
| Prometheus 불통 | 지표만 `unavailable`, 다른 화면 정상 |
| 느린 클라이언트 | 송신 큐 상한 → `reset{backpressure}`, 반복 시 1013 |
| 앱 버그로 큰 이벤트 | `ops_event.data` 64 KiB CHECK가 commit을 실패시키는 대신 `emit_event`가 요약 + `data_ref`로 줄인다(commit 실패를 만들지 않는다) |
| `ops_event_pending` 잔류 | deferred trigger가 돌지 못한 비정상 — 정비 job이 경보(지표 `ops_event_pending_rows`) |
| ticket 비밀 불일치(BFF ↔ API) | 4401 반복 → 클라이언트 `unauthorized`, 서버 로그 `LIVE_AUTH_MISCONFIGURED` |
| 동작 중 Dagster 무응답 | `unknown` → 상태 확인·`recover` |

## 15. 열린 질문과 소유자 결정

2026-12-12 소유자 결정(조정 에이전트 경유). 모든 질문이 판정됐다.

| # | 질문 | 결정 |
|---|---|---|
| Q1 | WS 경로: 관리자 origin 같은 경로(앞단 proxy) vs API origin 직접 | **API origin 직접**(Map 방식: 브라우저 → 앱 API `{ops}/live`, `Origin` 허용 목록 + 30초 1회용 ticket, BFF 중계 없음). §5.1 반영 |
| Q2 | 원장 보존(재개 창) | **24시간**(설계대로) |
| Q3 | 호스트·컨테이너 지표 원천 | **Prometheus**. n150 node-exporter 추가와 odroid 앱 → n150 Prometheus 질의 경로는 Manager 외부 선행. Manager 서비스 토큰 안은 채택하지 않음. §7.1 반영 |
| Q4 | Telegram 경보 채널 | **다섯 앱 공용 bot 하나·운영 그룹 하나**, 메시지에 앱 이름. §8 반영 |
| Q5 | 포트폴리오 개요 | **범위 밖**(설계대로) |
| Q6 | tier 기본값 | **§4.9 표대로** |
| Q7 | `bounded_request` hook 금지 유지 + 호출 로그 `sink` 인자 | **A안**(소유자 결정 2026-12-12): `bounded_request`는 hook 금지를 유지하고 `sink` 인자를 더한다. 일반 httpx client는 `instrument()` hook을 쓴다. 두 경로의 기록 모양은 같다. §9.4 반영 |
| Q8 | 요청 로그 표본 GET 10%·보존 7일 | **설계대로** |
| Q9 | Valkey를 fan-out에 쓸지 | **Valkey 미사용**(소유자 결정 2026-12-12). API 다중 프로세스 부하나 1초 미만 지연이 필요해질 때만 다시 보고, 그때도 깨우기 신호로만 쓰며 원장이 정본이다 |
| Q10 | 멱등 키 `Idempotency-Key` 헤더 + 응답 `action_id` | **설계대로** |
| Q11 | PinVi trip WS 이전 | **범위 밖**(설계대로) |
| Q12 | Geo SSE 이전 | **옮기지 않음**(설계대로) |
| Q13 | 원장 잠금 대기 초과 시 commit 실패(원자성 우선) | **설계대로**, 원장 잠금 비용 실측을 P0 수용 기준에 둔다(Map 긴 적재 transaction 포함) |
| Q14 | 철회 세션의 lease(15분) 동안 수신 위험 | **설계대로**(받아들임 + 철회 시 연결 끊기 훅 권장) |
