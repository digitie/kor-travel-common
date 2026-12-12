# 공용 운영 콘솔(ops console) 설계

- 정본 지위: 설계 정본 초안(proposed). 구현 전이다. 소유자 승인과 2인 적대적 리뷰 뒤 `accepted`로 바꾸고, 그때 구현 task(§13)를 연다.
- 날짜: 2026-12-12
- 결정 근거: [ADR-022](../adr/022-ops-live-websocket-protocol-and-fanout.md)(WS 실시간 채널·이벤트 원장·fan-out), [ADR-023](../adr/023-ops-telemetry-commonization-reopens-adr-020.md)(요청 ID·로그 레코드·호출 로그 공통화, ADR-020 #7 재개방)
- 관련 정본: [openapi](../standards/openapi.md)(S1~S3·M3·M4·M7), [ux-guide](../standards/ux-guide.md)(UX-G5 tone·UX-G6 위험 작업·UX-G8.3 JSON), [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)(관리자 셸), [ADR-015](../adr/015-common-shared-systems-scope.md)(공용 시스템 범위)

이 문서는 geo·map·transport·weather·pinvi 다섯 앱이 함께 쓰는 운영 콘솔의 화면 구조, 백엔드 계약, WebSocket 실시간 채널, common과 앱의 책임 경계, 단계별 채택 순서를 정한다. 소유자가 검토한 목업(운영 개요·Dagster 카탈로그·job 상세·실행 상세·실패 알림·스케줄·센서·데이터셋 신선도·자원·실시간 지표·API 호출·로그)이 화면 범위의 입력이고, 소유자 결정은 "WS 만들자"다. 서비스가 공개 전이라 호환보다 설계를 우선한다(정확성 → 단일 정본 → 단순성 → 보안 → 확장성 → 실측 성능 → 호환성). 이 문서는 "무엇을 만드는가"의 정본이고, "왜 그 방식인가"는 ADR-022·ADR-023이 답한다.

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

기준 커밋: pinvi `68806db0`, transport `bd46e0fd`, weather `2db11dad`, geo `e49590b`.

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
| 모두 | API는 uvicorn **단일 프로세스**(gunicorn 없음). **LISTEN/NOTIFY 사용처 없음**. 요청 ID는 PinVi·Geo·Map이 `X-Request-ID`, Transport·Weather 콘솔은 자체 `requestId` | 지금은 프로세스당 tailer = 앱당 tailer 하나 |

### 1.4 플랫폼(Manager·공유 인프라)

- **Manager API**(포트 12901, 두 호스트 모두): `/api/v1/containers`·`/containers/{id}/metrics?hours=N`(CPU·메모리·block IO, SQLite `metrics` 표 10초 수집·30일 보존)·`/system/disk-usage`·WS `/api/v1/ws/status`. **모두 관리자 세션 쿠키 전용이고 서비스 간 토큰이 없다.** 호스트 CPU·메모리·PSI API는 없다(plane watchdog가 statvfs·`/proc/pressure/io`를 읽지만 경보로만 낸다).
- **Prometheus 스택**: Prometheus(12102)·Grafana(12104)는 n150만, cAdvisor(12103)는 두 호스트, node-exporter(12106)는 **odroid만**(n150은 결정에 따라 없음). scrape 15초.
- **Dagster run launcher는 `DefaultRunLauncher`**다. run worker는 code-server 컨테이너 안의 자식 프로세스(multiprocessing spawn)이며 **run마다 컨테이너가 없다**. run은 `dagster/code_location` tag로 code-server 컨테이너까지만 대응된다.
- **Valkey**: 공유 Valkey는 없다. `kor-travel-map-valkey`(Map API·Map code-server 전용) 하나뿐이다.
- **공유 Postgres**: `kor-travel-shared-postgres`(11000)에 앱마다 DATABASE가 따로 있다(geo·map·pinvi·transport·weather·각 dagster DB·`dagster_shared`).
- **서비스 origin 레지스트리**: Manager `config/docker-targets.yml`(ADR-58)이 정본이다. YAML 파일이며 HTTP로는 관리자 전용 `GET /api/v1/targets`뿐이다.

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

`@kor-travel/ui`의 `ops-status.ts` 하나가 `(domain, status) → {label, tone}`을 갖는다. tone은 UX-G5.1 다섯 가지다. 같은 한글 라벨은 같은 tone이다(테스트로 잠근다). 처음 보는 값은 `{label: 원문, tone: "neutral"}`과 개발 경고로 처리한다.

| domain | 값 → 라벨(tone) |
|---|---|
| `run` | `QUEUED` 대기 중(info) · `NOT_STARTED` 대기(info) · `STARTING` 시작 중(info) · `STARTED` 진행 중(info) · `CANCELING` 취소 중(warning) · `SUCCESS` 성공(success) · `FAILURE` 실패(destructive) · `CANCELED` 취소됨(neutral) |
| `run` 파생 | `STALLED` 정체 의심(warning) — 서버 판정(§4.5 `stall`) |
| `step` | `PENDING` 대기(neutral) · `RUNNING` 진행 중(info) · `RETRYING` 재시도 대기(warning) · `SUCCEEDED` 성공(success) · `FAILED` 실패(destructive) · `SKIPPED` 건너뜀(neutral) |
| `schedule`·`sensor` | `RUNNING` 사용(success) · `STOPPED` 중지(neutral) · `OVERRIDDEN` 코드 기본값과 다름(warning) · `OVERDUE` tick 지연(warning) |
| `freshness` | `fresh` 신선(success) · `due` 갱신 임박(info) · `stale` SLA 초과(warning) · `failing` 연속 실패(destructive) · `quarantined` 격리(warning) · `cooldown` 대기(info) · `unknown` 확인 불가(neutral) |
| `source` | `ok` 정상(success) · `stale` 오래됨(warning) · `unavailable` 확인 불가(destructive) |
| `action_result` | `accepted` 접수됨(success) · `unchanged` 변경 없음(neutral) · `blocked` 막힘(warning) · `unknown` 결과 확인 필요(warning) · `rejected` 거부됨(destructive) |
| `alert` | `open` 열림(destructive) · `acked` 확인함(warning) · `muted` 음소거(neutral) · `resolved` 해소(success) |
| `delivery` | `sent` 보냄(success) · `failed` 실패(destructive) · `suppressed` 억제(neutral) · `disabled` 꺼짐(neutral) |
| `log_level` | `DEBUG`(neutral) · `INFO`(info) · `WARNING`(warning) · `ERROR`(destructive) · `CRITICAL`(destructive) |
| `http` | UX-G5.4: 2xx neutral · 3xx info · 4xx warning · 5xx destructive |

geo의 `CANCELLED → warn` 보류(UX-G5 C9)는 이 레지스트리 채택 때 geo 채택 PR이 판정한다. 기본은 위 표(정상 취소 = neutral)다.

## 3. 정보 구조(IA)와 화면 → 데이터 대응

### 3.1 메뉴

공용 셸([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md))의 "운영" 묶음 아래 다음 순서로 둔다. 앱이 제공하지 않는 화면은 메뉴에서 빠진다(`collectionPipelineItems`와 같은 capability 방식).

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
| 10 | 로그 | `/ops/logs` | `logs` |
| — | 앱 확장 칸 | `/ops/x/<app-section>` | 앱 소유 |

### 3.2 화면 → 데이터 대응

각 행의 "REST"는 첫 화면 스냅샷, "WS topic"은 그 뒤 갱신이다. 스냅샷 응답의 `meta.live_cursor`로 구독하면 스냅샷과 실시간 사이에 빈틈이 없다(§5.6).

| 화면 | 구성 요소 | REST(§4) | WS topic(§5.4) | 원천 |
|---|---|---|---|---|
| 운영 개요 | 열린 실패 서명 수·진행 중 run·정체 run·SLA 초과 데이터셋·의존성 상태·호스트 압력 요약·최근 동작 | `GET {ops}/overview` | `dagster.run`·`failure.signature`·`dataset.freshness`·`dependency.health`·`action` | 원장·Dagster 브리지·Manager |
| Dagster 카탈로그 | 코드 위치(로드 상태), job·asset·schedule·sensor 수, job별 최근 20회 띠, 성공률, 평균·p95 소요, 다음 실행, asset 신선도 | `GET {ops}/dagster/catalog` | `dagster.run`·`dagster.schedule`·`dagster.location` | Dagster GraphQL(브리지 캐시)·원장 집계 |
| job 상세 | 정책(동시성 키·tag·max runtime·재시도 정책·스케줄), op 그래프, 소요 추이, 실패 원인 분포(서명별), 트리거 분포(schedule·sensor·수동·재실행), 자원 사용(실행별 최대 CPU·RSS), 연결 asset, 실행 이력 | `GET {ops}/dagster/jobs/{job_key}`·`GET {ops}/dagster/runs?job_key=` | `dagster.run`(`job_key` 필터) | GraphQL `pipelineOrError`·원장 run 요약 |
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
| `GET {ops}/dagster/runs` | 실행 목록(`job_key`·`status`·`signature`·`from`·`to`·cursor) | `dagster` |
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
| `GET {ops}/actions/{request_id}` | 동작 상태 확인 | 동작별 |
| `POST {ops}/actions/{request_id}/recover` | `unknown` 결과의 재확인·복구 | 동작별 |
| `POST {ops}/live/ticket` | WS ticket 발급(BFF가 대신 발급할 수 있다, §5.2) | `live` |
| `WS {ops}/live` | 실시간 채널(§5) | `live` |
| `GET {ops}/live/events` | polling 대체(같은 envelope, §5.10) | `live` |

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
      { "name": "manager", "status": "unavailable", "checked_at": "2026-12-12T10:14:31.000+09:00", "reason": "TIMEOUT" }
    ]
  }
}
```

- `live_cursor`: 이 스냅샷을 읽은 시점의 원장 high-water(`ops_event.seq`, 10진 문자열). 이 값으로 구독하면 빈틈이 없다(§5.6). 원장과 무관한 응답에는 없다.
- `sources[]`: 응답에 섞인 원천별 상태(§2.1-3). `status`는 §2.3 `source` domain. `reason`은 오류 분류 코드(UPPER_SNAKE)이고 원문 예외 message는 싣지 않는다.
- cursor는 S3: `{v, kind, fingerprint(정렬·필터), key(keyset 값)}`를 HMAC-SHA256으로 서명한 opaque 문자열. 위조·다른 질의 재사용은 422 `CURSOR_TAMPERED`. 서명 키는 앱 비밀이다. Map 로그 cursor(서명 없음)는 채택 때 바꾼다.

### 4.3 공통 타입

```text
Instant      = string  # ISO 8601, +09:00 offset (M7)
DurationMs   = integer
Seq          = string  # 10진 bigint (JS 2^53 안전)
JobKey       = "<code_location>:<job_name>"           # 앱 안에서 유일
SourceStatus = { name, status: ok|stale|unavailable, checked_at: Instant, reason?: CODE }
AllowedAction = { action: string, tier: 0|1|2|3, disabled_reason: CODE|null,
                  confirm_phrase?: string, label_key?: string }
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
      { "action": "run.force_terminate", "tier": 3, "disabled_reason": "NOT_CANCELING", "confirm_phrase": "5f0c1a2b" },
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
    { "level": "upstream",  "call_id": "c_01…", "target": "apis.data.go.kr", "operation": "getVilageFcst",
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
  "sqlstate": null, "upstream": "apis.data.go.kr:429",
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

`valkey`는 쓰는 앱(Map)만 채운다. 없는 원천은 `null`이고 `sources`에 넣지 않는다(없음 ≠ 확인 불가).

### 4.8 호출·로그·타임라인

```json
{ "call_id": "c_01J…", "direction": "outbound", "request_id": "…", "run_id": "…", "step_key": "fetch",
  "target": "apis.data.go.kr", "operation": "getVilageFcst", "method": "GET",
  "url": "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst?serviceKey=[REDACTED]&nx=60&ny=127",
  "status": 200, "result_code": "00", "duration_ms": 812, "bytes_in": 18234, "attempt": 1,
  "error_class": null, "started_at": "…" }
```

```json
{ "log_id": "l_…", "source": "system", "level": "ERROR", "at": "…", "app": "map",
  "logger": "kortravelmap.providers.kma", "event": "provider.fetch_failed", "message": "<가린 원문>",
  "request_id": "…", "run_id": null, "actor": null, "detail": { } }
```

타임라인은 `request_id` 하나에 묶인 항목을 시각순으로 합친다. 항목은 `{at, app, kind: request|call|log|action|run_event, ref, summary, level}`이고 `meta.sources`에 앱별 조회 결과를 둔다(§9.3).

### 4.9 동작(actions)

Transport·Weather `/api/dagster/console`의 결과 5종·클라이언트 `requestId`·`requestStatus` 모델(§1.3)을 서버 계약으로 올리고, Geo `allowed_actions` 문자열 목록을 tier가 있는 객체 목록으로 바꾼다.

요청:

```json
{
  "action": "run.reexecute",
  "target": { "kind": "run", "id": "5f0c…" },
  "request_id": "0193a1c2-…",
  "reason": "상위 API 복구 확인 뒤 재실행",
  "confirm_text": null,
  "params": {},
  "dry_run": false
}
```

- **확인 단계(tier)**: 0 = 확인 없음, 1 = 확인 대화, 2 = 사유 입력(5자 이상, 감사 기록), 3 = 정확 문구 입력(`confirm_phrase`, 복사 버튼 없음, UX-G6.1). 서버는 요청의 `reason`·`confirm_text`가 그 단계 조건을 채우지 않으면 `rejected`로 거부한다. 단계는 서버가 정하고 동작 목록과 함께 내려 준다.
- **멱등성**: `request_id`(클라이언트 UUID v4/v7, 버튼을 누를 때 한 번 생성)가 멱등 키다. `ops_action(request_id PK)`에 기록하고 같은 키의 재요청은 저장된 결과를 그대로 돌려준다. 같은 키에 다른 본문이면 422 `IDEMPOTENCY_KEY_REUSED`. Dagster 쪽 제출 키는 `uuid5(NAMESPACE_URL, "kortravel:ops:<code_location>:" + request_id)`로 파생해 `launchIdempotentRun`에 넘기고 run tag `kortravel/request_id`·`kortravel/actor`를 단다(Transport·Weather의 위치별 파생 키와 같은 성질, 형식은 common 하나로). 기존 "원본 run당 재실행 1회" 고정 키(`execute_run_action`)는 별도 불변으로 유지한다 — 서로 다른 `request_id`로 같은 실패 run을 두 번 재실행하려 해도 두 번째는 `unchanged`(이미 대체 run 있음)다.
- 이 `request_id`는 HTTP `X-Request-ID`(M4, 요청 하나의 상관 키)와 다르다. 재시도한 HTTP 요청은 `X-Request-ID`가 달라도 같은 동작 `request_id`를 싣는다. 필드 이름 충돌을 피하려 본문 필드는 `request_id`, 헤더는 `X-Request-ID`로 두고 문서에 둘의 차이를 적는다(§15 Q10).
- **결과 5종**과 HTTP 상태:

| result | 의미 | HTTP | 다음 동작 |
|---|---|---|---|
| `accepted` | 실행됐거나 접수됨 | 202(비동기) 또는 200 | `data.effect`에 생성된 run_id 등. 진행은 WS `action` topic |
| `unchanged` | 이미 원하는 상태라 할 일이 없음(예: 이미 중지된 스케줄 중지) | 200 | 없음 |
| `blocked` | 상태·정책 때문에 지금 할 수 없음(`disabled_reason`과 같은 코드) | 409 problem+json | 이유 표시 |
| `unknown` | 상위(Dagster 등) 응답을 받지 못해 결과를 모름 | 202 | `GET {ops}/actions/{request_id}`로 확인, 필요하면 `.../recover` |
| `rejected` | 입력·권한·확인 조건 불충족 | 400·403·422 problem+json | 수정 후 새 `request_id`로 |

  응답 본문(성공·problem 모두)에 `result`와 `request_id`를 둔다. problem+json은 확장 멤버 `result`를 더한다.
- **상태 확인·복구**: `GET {ops}/actions/{request_id}`는 저장된 결과와, `unknown`이면 상위를 다시 조회한 현재 판정을 돌려준다. `POST .../recover`는 `unknown`을 상위 상태로 확정한다(예: 파생 제출 키로 run을 찾으면 `accepted`, 없고 재시도 안전하면 같은 제출 키로 다시 보냄). 재시도가 안전하지 않은 동작은 `recover`가 `blocked`(`RECOVERY_NEEDS_OPERATOR`)를 돌려준다.
- **감사**: 모든 동작은 `ops_action`(actor·action·target·tier·reason·result·effect·request_id·at)과 원장 이벤트 `action`을 남긴다. audit 로그 탭의 원천이다.

공용 동작 목록(앱은 일부만 제공할 수 있다):

| action | 기본 tier | 비고 |
|---|---|---|
| `run.cancel` | 2 | Dagster `terminateRun`(정상 취소) |
| `run.force_terminate` | 3 | `CANCELING`에 머문 run. 문구 = run_id 앞 8자 |
| `run.reexecute` | 1 | 실패 run 전체 재실행(`execute_run_action`의 제약 유지) |
| `run.reexecute_from_failure` | 1 | 앱이 안전을 보증할 때만 |
| `job.launch` | 2 | 앱이 허용한 job만, 설정은 앱 기본값 |
| `schedule.start`·`schedule.stop` | 1 | |
| `schedule.reset` | 2 | override를 코드 기본값으로 |
| `sensor.start`·`sensor.stop` | 1 | |
| `location.reload` | 2 | |
| `failure.ack` | 0 | `params.memo` |
| `failure.mute` | 2 | `params.hours` 기본 24, 최대 168 |
| `failure.unmute` | 0 | |
| `dataset.refresh` | 1(dry-run 0) | `dry_run=true`면 효과 없이 계획만 |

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
- 브라우저는 `wss://<관리자 origin>{ops}/live`(앞단 reverse proxy가 같은 origin 경로를 API로 보내는 경우, 권장) 또는 API origin(Map 현행)에 붙는다. 어느 쪽이든 ticket의 `aud`와 서버 `Origin` 허용 목록이 연결을 그 관리자 화면에 묶는다(§5.2).
- 하위 프로토콜 `kt-ops-live.v1`. JSON text frame만 쓴다(binary 금지). UTF-8.

### 5.2 인증

1. **ticket 발급**: 관리자 세션을 가진 쪽이 발급한다. 세션이 Next BFF에 있으면 BFF(`POST /api/ops/live-ticket`), API에 있으면 `POST {ops}/live/ticket`. 발급은 `Origin` 존재·`Sec-Fetch-Site: same-origin`·CSRF 규칙을 지킨다(Map 현행 검사 유지). 분당 10회/주체로 제한한다.
2. **형식**: `kt1.<b64url(payload)>.<b64url(HMAC-SHA256)>`, payload `{v:1, aud:"<app>-ops-live", sub, scopes:[…], iat, exp, nonce, origin}`. TTL 30초, 시계 오차 5초. 키는 BFF와 API가 공유하는 앱 비밀(32바이트 이상). common이 TS 발급기와 Python 검증기를 함께 제공해 형식이 하나다.
3. **전달**: 브라우저 `new WebSocket(url, ["kt-ops-live.v1", "kt1.<ticket>"])`. 서버는 **`kt-ops-live.v1`만 선택해 되돌린다**(ticket을 응답 헤더에 되싣지 않는다 — Map 현행은 ticket을 되돌린다). URL query에 ticket을 두지 않는다(접근 로그 유출).
4. **검증 순서**(accept 전): `Origin` ∈ 앱 허용 목록 → ticket 서명·`aud`·`exp`·`origin` 일치 → nonce 1회 사용(`ops_live_ticket_claim(nonce_sha256 PK, expires_at)` INSERT `ON CONFLICT DO NOTHING`, 프로세스 간 공유) → scope 확인. 실패는 accept 뒤 즉시 close(브라우저가 1006 대신 실제 코드를 보게, Map 현행 0.25초 settle 유지).
5. **연결 수명**: ticket은 연결 시점에만 쓴다. 연결은 최대 15분(`lease`)이며 끝나면 서버가 `bye{reason:"reauth"}` 뒤 4000으로 닫는다. 클라이언트는 새 ticket으로 즉시 재연결하고 `since`로 이어 받는다(§5.6). 세션 철회는 늦어도 lease 안에 반영된다. Map 현행(60초마다 재연결·재개 없음)을 대체한다.
6. **scope**: `ops:read`(기본 topic), `ops:logs`(`log.tail`·`dagster.run_log`), `ops:metrics`(휘발 지표). 동작 권한은 WS와 무관하다(REST가 판정). 서비스 토큰(PinVi → Map `ops:read`)은 WS를 쓰지 않는다.

### 5.3 메시지

클라이언트 → 서버:

| type | 필드 | 설명 |
|---|---|---|
| `subscribe` | `id`, `subs:[{topic, filter?, since?}]` | 구독 추가. `since`는 그 topic의 마지막 받은 `seq` 또는 스냅샷 `live_cursor` |
| `unsubscribe` | `id`, `topics:[…]` | 구독 해제 |
| `ping` | `id` | 응용 계층 ping(선택) |

서버 → 클라이언트:

| type | 필드 | 설명 |
|---|---|---|
| `hello` | `conn_id`, `server_time`, `lease_expires_at`, `hb_interval_ms`, `max_frame_bytes`, `replay_window`{`oldest_seq`, `max_events`}, `topics_allowed` | 연결 직후 한 번 |
| `subscribed` | `id`, `subs:[{topic, filter, from_seq, replayed}]` | 구독 확인. `replayed`는 재전송한 이벤트 수 |
| `event` | §5.5 envelope | 이벤트 |
| `reset` | `topic`, `filter`, `reason`(`window_exceeded`·`backpressure`·`server_restart`·`filter_changed`) , `live_cursor` | 클라이언트는 그 topic의 REST 스냅샷을 다시 읽고 `since=새 live_cursor`로 다시 구독한다 |
| `hb` | `high_water`, `server_time` | 15초마다. 클라이언트 liveness와 "내가 뒤처졌는가" 판단에 쓴다 |
| `pong` | `id` | |
| `error` | `id?`, `code` | 요청 단위 오류(`UNKNOWN_TOPIC`·`SCOPE_DENIED`·`BAD_FILTER`·`TOO_MANY_SUBSCRIPTIONS`·`RATE_LIMITED`). 연결은 유지 |
| `bye` | `code`, `reason` | 서버가 닫기 직전 |

### 5.4 topic

이름은 `<domain>.<entity>` 소문자 점 표기다. 앱 고유 topic은 `x.<app>.<name>`(예: Map의 `x.map.import_job`)이다. filter는 topic마다 허용 키가 정해져 있고 나머지 키는 `BAD_FILTER`다.

| topic | 내구성 | filter | data 요약 | scope |
|---|---|---|---|---|
| `dagster.run` | 원장 | `job_key?`, `run_id?`, `status?` | `{run_id, job_key, status, prev_status, started_at, ended_at, signature?}` | `ops:read` |
| `dagster.step` | 원장 | `run_id`(필수) | `{run_id, step_key, status, attempt, at, error_class?}` | `ops:read` |
| `dagster.run_log` | 원장 | `run_id`(필수), `min_level?`, `step_key?` | 로그 한 줄(가림, 2 KiB 상한) | `ops:logs` |
| `dagster.schedule`·`dagster.sensor` | 원장 | `name?` | `{name, status, override, last_tick, next_tick_at, overdue}` | `ops:read` |
| `dagster.location` | 원장 | — | `{name, load_status, error_code}` | `ops:read` |
| `failure.signature` | 원장 | `state?` | §4.6 요약(전달 상태 포함) | `ops:read` |
| `dataset.freshness` | 원장 | `dataset_key?` | `{dataset_key, state, last_success_at, next_due_at, consecutive_failures}` | `ops:read` |
| `action` | 원장 | `target_kind?` | `{request_id, action, target, result, actor}` | `ops:read` |
| `dependency.health` | 원장 | — | `{name, status, checked_at, reason?}` | `ops:read` |
| `call.outbound` | 원장(분 집계) | `target?` | `{target, minute, calls, errors, p95_ms, quota_used, quota_limit}` | `ops:read` |
| `log.tail` | 원장 | `source?`, `min_level?`(기본 `WARNING`) | §4.8 로그 한 줄 | `ops:logs` |
| `metrics.host`·`metrics.container` | **휘발** | `host?` | §4.7 한 표본 | `ops:metrics` |
| `metrics.run` | **휘발** | `run_id`(필수) | `{cpu_pct, rss_bytes, db_lock_wait_ms, net_rx_bps, net_tx_bps, at}` | `ops:metrics` |
| `db.pressure` | **휘발** | — | `{long_tx, lock_waits, oldest_xact_age_ms}` | `ops:metrics` |
| `x.<app>.<name>` | 앱 선언 | 앱 선언 | 앱 선언 | 앱 선언 |

- **원장 topic**은 `seq`가 있고 재개된다. **휘발 topic**은 `seq`가 없고(`"seq": null`) 재개·polling 대체가 없다. 최신 값만 의미가 있어 밀리면 오래된 표본을 버린다(§5.8). 휘발 topic은 구독자가 있을 때만 표본을 만든다.
- 연결당 구독 32개, filter 조합당 하나.

### 5.5 이벤트 envelope

```json
{
  "type": "event",
  "topic": "dagster.run",
  "key": "5f0c1a2b-…",
  "seq": "8812735",
  "ts": "2026-12-12T10:15:03.402+09:00",
  "kind": "run.status_changed",
  "v": 1,
  "data": { "run_id": "5f0c1a2b-…", "job_key": "kor_travel_map:feature_sync", "status": "FAILURE", "prev_status": "STARTED" },
  "data_ref": null
}
```

- `seq`: 앱 원장의 전역 단조 증가 번호(10진 문자열). **commit 순서와 같다**(§5.7). 번호 사이 빈칸(rollback)은 누락이 아니다 — 누락 판정은 서버가 한다(§5.6).
- `key`: 같은 topic 안에서 같은 개체(run·schedule·signature…)를 가리킨다. 클라이언트는 `(topic, key)`별 마지막 `seq`보다 작은 이벤트를 버린다(재전송 중복 제거).
- `kind`: topic 안의 세부 종류(`run.created`·`run.status_changed`·`step.retry_scheduled`…). 클라이언트는 모르는 `kind`를 무시한다(additive 확장).
- `data`는 64 KiB 상한(가림 뒤). 넘으면 `data`를 요약으로 줄이고 `data_ref`(REST 경로)를 둔다. **이벤트는 데이터를 담지만 클라이언트는 무효화 신호로도 쓸 수 있다**(Map 현행 방식과 호환): 화면이 `data`를 반영하든 해당 query를 다시 읽든 결과가 같아야 한다.
- 시각 `ts`는 원장 commit 시각(KST).

### 5.6 순서·재개·빈틈

- **순서 보장**: 한 연결 안에서 같은 topic의 이벤트는 `seq` 오름차순으로 온다. topic 사이 상대 순서는 보장하지 않는다(재생 중인 topic과 실시간 topic이 섞일 수 있다).
- **스냅샷과 이어 붙이기**: 화면은 REST 스냅샷을 읽고 그 `meta.live_cursor`를 `since`로 구독한다. 서버는 원장에서 `seq > since`를 재전송한 뒤 실시간으로 넘어간다. 스냅샷 읽기와 `live_cursor` 읽기는 같은 DB snapshot(REPEATABLE READ 또는 한 문장)에서 한다. 그래서 스냅샷에 반영되지 않은 변경은 반드시 `since` 뒤의 이벤트로 온다.
- **외부 원천 스냅샷**(Dagster GraphQL·Prometheus처럼 앱 DB 밖에서 읽는 값)은 같은 DB snapshot에 넣을 수 없다. 이때는 **`live_cursor`를 먼저 읽고 그다음 외부 원천을 읽는다.** cursor 이전 변화는 외부 원천 응답에 이미 반영돼 있고, 브리지 지연으로 cursor 뒤에 늦게 도착하는 같은 변화는 `(topic, key)` 상태가 같아 중복으로만 보인다. 순서를 거꾸로 하면 그 사이 변화를 잃는다.
- **재개**: 재연결 때 클라이언트는 topic별 마지막 `seq`를 `since`로 다시 구독한다. 재전송 창은 원장 보존(§11, 기본 24시간)과 재전송 상한(구독당 1,000개) 중 작은 쪽이다. `since < oldest_seq`이거나 상한을 넘으면 서버는 재전송 대신 `reset{reason:"window_exceeded", live_cursor}`를 보낸다.
- **빈틈 판정은 서버 책임**이다. 서버가 그 연결에 보내지 못한 이벤트가 생기면(§5.8 밀림) 반드시 `reset`을 보낸다. 클라이언트는 `seq` 연속성을 검사하지 않는다(rollback 빈칸 때문에 할 수 없다). 대신 `hb.high_water`가 자신이 받은 마지막 `seq`보다 30초 넘게 앞서면서 그 사이 구독 topic의 이벤트가 없으면 이상으로 보고 재연결한다(방어용).
- **필터 변경**은 unsubscribe → 새 스냅샷 → subscribe(`since`)다.

### 5.7 이벤트 원장(transactional outbox)과 fan-out

**원장 표**(앱 DB마다 하나, 스키마는 앱이 정함 — 예 `ops.ops_event`):

```sql
CREATE TABLE ops.ops_event (
  seq        bigint PRIMARY KEY,               -- commit 순서 번호(아래 규칙으로만 채움)
  topic      text   NOT NULL,
  key        text   NOT NULL,
  kind       text   NOT NULL,
  data       jsonb  NOT NULL,                   -- 가린 뒤, 64 KiB 상한(CHECK)
  dedupe_key text   NULL UNIQUE,                -- 브리지 재처리 멱등(예: 'dagster:<storage_id>')
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE ops.ops_event_pending (            -- transaction 중 표식(잠금 없음)
  txid bigint NOT NULL, ord bigserial, topic text NOT NULL, key text NOT NULL,
  kind text NOT NULL, data jsonb NOT NULL, dedupe_key text NULL,
  PRIMARY KEY (txid, ord)
);
CREATE SEQUENCE ops.ops_event_seq;
```

- **쓰기**: 앱은 도메인 변경과 **같은 transaction**에서 `ops.emit_event(topic, key, kind, data, dedupe_key)`를 부른다. 함수는 `(pg_current_xact_id(), …)` 표식만 `ops_event_pending`에 넣는다. 잠금을 잡지 않으므로 긴 적재 transaction 중간에 불러도 다른 쓰기를 막지 않는다(Map 458의 교훈).
- **commit 시점 반영**: `ops_event_pending`의 `DEFERRABLE INITIALLY DEFERRED` constraint trigger가 commit 직전에 `pg_advisory_xact_lock(<원장 상수 키>)`를 잡고, 이 transaction의 표식을 `ord` 순서로 `nextval('ops.ops_event_seq')`를 매겨 `ops_event`로 옮긴 뒤 표식을 지운다(첫 발화가 전부 처리). 잠금은 commit 직전부터 commit까지만 잡힌다. Map 458처럼 첫 발화는 표식을 줄 맨 뒤로 한 번 미뤄 다른 deferred 검사가 먼저 돌게 한다.
- **왜 잠금인가(정확성)**: sequence 번호는 할당 순서이지 commit 순서가 아니다. 잠금 없이 두면 번호 101을 받은 transaction이 102보다 늦게 commit하는 순간, `seq > 100`을 읽던 reader가 102를 먼저 보고 cursor를 102로 올려 101을 영영 놓친다. 번호 할당부터 commit까지를 원장 잠금 하나로 직렬화하면 "`seq = n`이 보이면 `n` 미만의 모든 commit된 행도 보인다"가 성립한다(PostgreSQL은 commit을 visible로 만든 뒤 잠금을 푼다). 이것이 재개·polling·fan-out 정확성의 바닥이다.
- **비용**: 이벤트를 내는 transaction의 commit 꼬리만 직렬화된다. 운영 이벤트는 초당 수 건 규모로 추정한다(측정 전 — P0 수용 기준에 실측을 둔다). 이벤트를 내지 않는 transaction은 영향이 없다. 원장 쓰기를 commit 꼬리에서만 하므로 잠금 보유는 행 이동 시간(밀리초)이다.
- **rollback**: 표식과 deferred 발화가 함께 사라진다. 이벤트는 commit된 변경에만 존재한다.
- **금지**: 앱 코드는 `SET CONSTRAINTS ALL IMMEDIATE`를 쓰지 않는다(원장 잠금을 transaction 중간에 잡아 긴 transaction 동안 쥐게 된다). 특정 제약만 즉시 검사해야 하면 이름으로 지정한다(Map ADR-065 receipt 방식).
- **Dagster 브리지 쓰기**: §6.1의 브리지도 같은 함수를 쓴다. `dedupe_key`(`dagster:<event storage_id>`·`dagster-run:<run_id>:<status>`)로 leader 교체·재시도 때 중복을 막는다(`ON CONFLICT (dedupe_key) DO NOTHING`).

**프로세스 fan-out(tail polling)**:

```text
            앱 DB (ops_event, commit 순서 seq)
                 ▲ INSERT(commit 시점)          ▲ SELECT seq > hw ORDER BY seq LIMIT 500
   ┌─────────────┴──────────┐        ┌──────────┴──────────┐   ┌─────────────────────┐
   │ API 요청 / Dagster op / │        │ API 프로세스 A        │   │ API 프로세스 B        │
   │ Dagster 브리지(leader)   │        │  tailer(1초, 구독자   │   │  tailer              │
   └────────────────────────┘        │  있을 때만) → 연결별   │   │  → 연결별 send queue  │
                                     │  필터 → send queue    │   └─────────────────────┘
                                     └──────────────────────┘
```

- 프로세스마다 tailer 하나가 `SELECT … FROM ops_event WHERE seq > $hw ORDER BY seq LIMIT 500`을 **1초마다, 그 프로세스에 원장 topic 구독자가 하나라도 있을 때만** 실행한다. 구독자가 없으면 조회 0회다. 결과를 프로세스 안의 구독 색인(topic → filter → 연결)으로 나눈다. 조회 수는 프로세스 수에 비례하고 연결·topic 수와 무관하다.
- 재전송(`since`)은 연결별로 같은 표를 `seq > since AND topic = ANY(...)`로 한 번 읽는다(`(topic, seq)` 색인).
- **LISTEN/NOTIFY는 쓰지 않는다**(P0). 1초 polling은 프로세스당 PK 범위 조회 1회/초이고 운영 콘솔 지연 목표(≤2초)를 채운다. NOTIFY는 전용 연결·재연결 처리·pgbouncer transaction 모드 비호환·commit 시 전역 잠금이라는 비용이 있다. 지연 목표가 바뀌면 원장은 그대로 두고 "깨우기 신호"로만 더한다(payload에 데이터를 싣지 않는다). Valkey pub/sub는 쓰지 않는다(ADR-022 대안 검토).
- 휘발 topic은 원장을 거치지 않는다. 표본 생산자(§7)가 프로세스 안에서 직접 구독 색인에 넣는다. 여러 프로세스가 각자 표본을 만들지 않도록 표본 생산은 §6.1과 같은 leader가 하고, 결과는 **원장이 아닌** `ops_metric_sample`(무로그 `UNLOGGED` 표, 키별 최신 1행 upsert)에 쓰며 다른 프로세스 tailer가 읽는다. 단일 프로세스 앱(현재 Map)은 이 표를 건너뛴다.

### 5.8 heartbeat·backpressure·크기·속도 제한

| 항목 | 값 | 동작 |
|---|---|---|
| 서버 `hb` | 15초 | `high_water` 포함 |
| 클라이언트 liveness | 첫 프레임 전 10초, 이후 45초 무수신 | 클라이언트가 4000으로 닫고 재연결 |
| WS ping frame | uvicorn `ws_ping_interval=20`, `ws_ping_timeout=20` | 중간 proxy idle 끊김 방지·죽은 TCP 감지 |
| 서버 → 클라이언트 프레임 | 64 KiB(`hello.max_frame_bytes`) | 넘는 데이터는 `data_ref` |
| 클라이언트 → 서버 프레임 | 4 KiB, uvicorn `ws_max_size=16384` | 넘으면 1009로 닫음 |
| 연결별 송신 큐 | 원장 이벤트 500개 또는 1 MiB | 넘으면 그 연결의 대기 이벤트를 버리고 영향 topic마다 `reset{reason:"backpressure"}`. 60초 안에 3회면 1013으로 닫음 |
| 휘발 topic | 키별 최신 1개로 합침 | 밀리면 옛 표본을 버림(reset 없음) |
| 클라이언트 메시지 | 초당 10, 순간 20 | 넘으면 `error{RATE_LIMITED}`, 지속되면 4429 |
| 연결 수 | 주체당 5, 프로세스당 200 | 넘으면 4429 / 1013 |
| 구독 수 | 연결당 32 | `TOO_MANY_SUBSCRIPTIONS` |
| ticket 발급 | 주체당 분당 10 | 429 |

close code: `4000` 재인증·클라이언트 stale · `4401` 인증 실패·ticket 재사용 · `4403` origin·scope 거부 · `4408` ticket 만료 · `4429` 속도 제한 · `1001` 서버 종료(배포) · `1009` 프레임 과대 · `1013` 과부하·일시 오류.

### 5.9 클라이언트(`useOpsLive`)

- 재연결 지수 backoff 1초 → 30초, full jitter(Map 현행 계단 1·2·5·10·30초를 jitter로 바꾼다). `4401`·`4403`은 재시도하지 않고 `unauthorized`. `4000`(lease)·`1001`은 즉시 재연결.
- 연속 3회 실패하면 `polling` 상태로 §5.10을 쓰고, 30초마다 WS를 다시 시도한다.
- 상태: `idle`·`connecting`·`live`·`reconnecting`·`polling`·`unauthorized`·`offline`.
- 탭이 숨겨지면(`visibilitychange`) 5분 뒤 연결을 닫고, 다시 보이면 `since`로 재개한다.
- API: `useOpsLive({ subs, onEvent, onReset })`와 TanStack Query 어댑터 `useOpsLiveQuery(queryKey, { topic, filter, apply })`. `apply`가 없으면 무효화(refetch)로 동작한다.

### 5.10 polling 대체

`GET {ops}/live/events?subs=<b64url JSON [{topic,filter,since}]>&limit=500` 응답:

```json
{ "data": { "events": [ { "type": "event", "topic": "…", "seq": "…", "…": "…" } ],
            "resets": [ { "topic": "…", "filter": {}, "reason": "window_exceeded", "live_cursor": "…" } ],
            "high_water": "8812790" },
  "meta": { "request_id": "…", "duration_ms": 3 } }
```

- envelope는 WS와 같다. 인증은 일반 관리자 REST 인증이다(ticket 불필요). 권장 주기 5초. 휘발 topic은 대상이 아니며 화면은 REST 지표 조회로 대신한다.

### 5.11 여러 앱의 묶음

- **브라우저는 자기 앱에만 붙는다.** Map 관리자 화면은 Map WS, PinVi 관리자 화면은 PinVi WS. 다른 앱 WS에 붙지 않는다(교차 origin 인증·ticket 비밀 공유를 만들지 않는다).
- PinVi 화면이 Map 데이터를 실시간으로 보지 않는다. PinVi는 Map run을 자기 콘솔에 섞지 않고, Map 콘솔로 가는 링크(서비스 origin 레지스트리)를 둔다. 서버 간 요청은 REST뿐이다(Map 현행 `service:pinvi` `ops:read`).
- 앱을 가로지르는 화면은 두 개다. ① **요청 타임라인**: 서버 간 조회로 합친다(§9.3, 실시간 아님). ② **호스트 지표**: 모든 앱이 같은 원천(§7)을 읽으므로 각 앱 콘솔이 같은 값을 보인다.
- 다섯 앱을 한 화면에서 보는 "포트폴리오 개요"는 이 설계 범위 밖이다. 필요해지면 같은 REST 계약을 읽는 Manager 화면으로 만든다(§15 Q5).

## 6. 이벤트 생산자

### 6.1 Dagster 브리지(앱마다 leader 하나)

공용 Dagster instance의 run·step·schedule·sensor 변화를 원장 이벤트로 바꾼다.

- **leader 선출**: API 프로세스들이 5초마다 전용 DB 세션에서 `pg_try_advisory_lock(<브리지 키>)`를 시도한다. 잡은 프로세스가 브리지를 돌리고, 죽으면 세션과 함께 잠금이 풀려 다음 시도에서 다른 프로세스가 넘겨받는다. 상태(`updatedAfter` 기준 시각, 진행 중 run별 event cursor)는 `ops_bridge_state` 표에 commit해 넘겨받은 leader가 이어 간다.
- **조회(적응형 주기)**: 진행 중 run이 있으면 2초, 없으면 15초마다 `KtOpsRunsUpdatedSince`(`runsOrError(filter:{updatedAfter, tags:[code_location]})`). 진행 중 run마다 `KtOpsRunEvents`(`logsForRun(afterCursor)`)로 step 상태·로그를 읽는다(구독자가 없는 run은 step·상태 이벤트만, 로그 줄은 `dagster.run_log` 구독자가 있을 때만 원장에 쓴다). schedule·sensor·location은 60초.
- **산출**: run 상태 전이 → `dagster.run`, step 전이·재시도 → `dagster.step`, 로그 줄 → `dagster.run_log`, run 종료 → `ops_run_summary` upsert(카탈로그 통계 원천), 실패·취소 종료 → §8 서명 계산·`failure.signature`·경보.
- **비용 상한**: 앱당 진행 중일 때 2초에 GraphQL 1 + 진행 중 run 수만큼. Map·Transport·Weather·Geo는 공용 Dagster webserver(Manager ADR-54)를, PinVi는 자체 instance를 읽는다. 네 앱이 같은 webserver를 쓰므로 P0에서 webserver CPU·응답 시간을 실측하고(n150 4코어), 상한을 넘으면 주기를 늘린다. 이 수치는 수용 기준이다.
- **대안 기각**: run status sensor(daemon tick·code server gRPC 부하를 늘리고 step·로그를 못 본다, n150 daemon은 이미 압박 — common `daemon_pool`의 존재 이유), Dagster storage DB의 내부 NOTIFY(`run_events`) 직접 구독(공개 API가 아니라 버전마다 깨질 수 있다), 연결별 조회(Map 현행, O(연결)).
- Map 현행 `record_dagster_run_failure` sensor는 브리지 채택 뒤 지운다(같은 사실 두 곳 금지).

### 6.2 앱 쓰기

- 도메인 상태 변화(Map import job·update request·offline upload, 데이터셋 신선도, 동작 결과)는 그 변경을 commit하는 코드가 같은 transaction에서 `emit_event`를 부른다. 원본 표 statement trigger로 부르는 방식(Map 현행 topic revision trigger)도 허용한다. 어느 쪽이든 한 사실은 한 생산 지점에서만 낸다.
- 로그(`log.tail`)는 `ops_log` INSERT trigger가 `WARNING` 이상만 원장에 낸다(`DEBUG`·`INFO` tail은 구독자가 있을 때 `ops_log`를 직접 tail한다 — 원장 부피 방지).
- 호출 집계(`call.outbound`)는 분 단위 집계를 쓰는 작업이 1분에 한 번 낸다.

## 7. 지표 원천과 run ↔ 프로세스 대응

### 7.1 원천 선택

| 지표 | 원천 | 이유 |
|---|---|---|
| 호스트 CPU·메모리·디스크·PSI | **Prometheus**(n150: Manager가 띄운 Prometheus, 두 호스트 scrape) | 이미 수집 중이고 표준 질의(PromQL)로 얻는다. n150은 node-exporter가 없으므로 **Manager에 n150 node-exporter(또는 PSI·meminfo만 읽는 경량 수집) 추가를 요청**한다(외부 선행). 그 전에는 cAdvisor root cgroup 값으로 CPU·메모리만 보이고 PSI·디스크는 `unavailable` |
| 컨테이너 CPU·메모리·네트워크·상태 | Prometheus의 cAdvisor 지표 | Manager API는 세션 쿠키 전용이라 서비스가 부를 수 없다 |
| Dagster 동시성·run queue | Dagster GraphQL `instance.concurrencyLimits`·run queue 설정 | |
| DB 긴 transaction·lock·vacuum | 앱 DB `pg_stat_activity`(`datname = current_database()`)·`pg_locks`·`pg_blocking_pids`·`pg_stat_user_tables` | 앱 역할에 `pg_read_all_stats`(또는 `pg_monitor`) 권한이 필요하다(외부 선행·앱 migration) |
| Valkey | 앱이 가진 연결의 `INFO`(Map만) | |
| run 실시간 CPU·RSS·네트워크 | code-server 컨테이너 안 worker 프로세스의 `/proc/<pid>/{stat,status,io}` | §7.2 |

- 호출 경로: 앱 API(leader) → Prometheus HTTP API(`/api/v1/query`, 고정 PromQL 목록만, `bounded_request`). Prometheus는 n150 내부 포트에만 있으므로 odroid로 옮긴 앱(geo·weather·transport)은 n150 Prometheus에 닿는 경로가 필요하다(§15 Q3).
- Manager API를 서비스가 부를 수 있게 서비스 토큰을 더하는 안은 **기각하지 않고 보류**한다. Manager에 이미 있는 10초 컨테이너 지표·30일 이력이 Prometheus와 같은 사실을 중복 보유하므로, 하나를 고르는 결정은 Manager 소유자 몫이다(§15 Q3).

### 7.2 run ↔ 프로세스 대응

`DefaultRunLauncher`라 run은 code-server 컨테이너의 자식 프로세스다. 컨테이너 단위 지표로는 run을 구별하지 못한다.

- **대응 키**: run worker 시작 시(앱 Dagster 자원 초기화 훅) 프로세스 제목·환경에 `run_id`를 두고, DB 연결 `application_name`을 `dagster-run:<run_id 앞 8자>`로 둔다(앱 채택 체크리스트). 이것으로 `pg_stat_activity`의 세션을 run에 대응한다.
- **프로세스 표본**: code-server 컨테이너 안의 작은 HTTP 수집기(`kortravelcommon.ops.procstat`, code-server와 같은 프로세스 그룹에서 실행, 내부 포트만)가 `/proc`에서 run worker(`DAGSTER_RUN_JOB_NAME`·argv의 run_id)를 찾아 CPU 시간·RSS·read/write bytes를 돌려준다. 앱 API leader가 `metrics.run` 구독자가 있을 때만 5초마다 부른다. 네트워크는 프로세스 단위 계수가 없으므로 `/proc/<pid>/net/dev`(컨테이너 네임스페이스 전체)를 쓰고 "컨테이너 전체" 라벨을 붙인다(정확하지 않은 값을 run 값처럼 보이지 않는다).
- **DB lock 대기**: 대응된 세션의 `wait_event_type = 'Lock'` 지속 시간 합.
- 수집기를 두지 않는 앱은 `metrics.run`을 `unavailable`로 둔다(필수 아님).

### 7.3 정체 추정 규칙(§4.5 `stall`)

입력: run 상태·마지막 이벤트 시각, 대응 DB 세션들, 진행 중 아웃바운드 호출(`ops_call_log`의 `ended_at IS NULL`), 프로세스 표본, 동시성 slot.

1. worker 프로세스가 없고 run이 `STARTED` → `NO_PROCESS`(high).
2. 세션 중 `wait_event_type='Lock'`이 30초 이상 → `LOCK_WAIT`(high), `blocked_by` = `pg_blocking_pids`.
3. 세션 중 `idle in transaction` 60초 이상 → `IDLE_IN_TX`(high).
4. 세션 `active` 쿼리 60초 이상 → `DB_ACTIVE`(medium).
5. 진행 중 아웃바운드 호출 30초 이상 → `UPSTREAM_WAIT`(medium).
6. step이 slot을 기다림(`pending_steps`에 포함) → `SLOT_WAIT`(high).
7. DB 세션 없음 + 프로세스 CPU 80% 이상 → `CPU_BOUND`(medium).
8. 그 밖 → `UNKNOWN`(low).

`suspected`는 경과 > job `max_runtime`의 기준(없으면 common `STALLED_RUN_THRESHOLD_SECONDS` 600초)이거나 마지막 이벤트 뒤 10분 무이벤트일 때 참이다. 추정은 표시용이며 자동 동작을 일으키지 않는다.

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
  upstream                  # 마지막 실패 아웃바운드 호출의 "target:status_class"(예 apis.data.go.kr:4xx) 또는 공공 API result_code가 있으면 "target:rc=<code>", 없으면 ""
  app_frame                 # traceback에서 앱 패키지(설정한 접두) 안의 가장 깊은 frame "module:function", 없으면 ""
signature = "v1:" + hex(sha256("\x1f".join(components)))[:12]
```

- **제외**: worker·launch 장애(`START_TIMEOUT`·`UNEXPECTED_TERMINATION`·`RUN_WORKER_RESTART`)는 결정적 오류가 아니므로 서명 대신 `infra:<reason>` 고정 서명으로 묶고 경보 등급을 낮춘다(common `_TRANSIENT_RUN_REASONS`와 같은 집합).
- **CANCELED**: 기본 제외. `include_canceled=true`일 때만 `CANCELED:<job>`(사람 취소)·`CANCELED:max_runtime`(상한 초과 자동 취소)로 보인다. 상한 초과는 실패로 센다(common 기존 판정).
- **버전**: 구성 요소를 바꾸면 `v2:`로 올린다. 옛 서명 행은 보존하고 새 실패부터 새 서명으로 묶는다(조용한 재묶음 금지).
- **표**: `ops_failure_signature(signature PK, components jsonb, first_seen_at, last_seen_at, count_total, last_run_id, sample_message, state, ack_by, ack_at, ack_memo, mute_until)`, `ops_failure_occurrence(signature, run_id PK, at)`. `count_24h`는 occurrence에서 계산한다.
- **경보**: 새 서명이거나, `resolved`(같은 job이 이후 성공) 뒤 재발이거나, 음소거가 끝난 뒤 재발하면 Telegram으로 한 번 보낸다. `acked`는 경보를 보내지 않되 횟수는 센다. 같은 서명 재발은 1시간에 1회로 묶는다. 전달 결과는 `ops_alert_delivery(signature, at, channel, status, error_code)`에 남기고 §4.6 `delivery`로 보인다. 전달기(Telegram bot 호출)는 앱이 주입한다(비밀은 앱 소유).
- common `failure_fingerprint`·`FailureStreak`(차단기)는 그대로 둔다. 차단기는 "같은 실패 연속"을 위한 짧은 지문을, 콘솔은 사람이 묶어 보는 긴 서명을 쓴다. 두 값을 같은 함수의 두 출력으로 두어 구성 요소 추출 코드를 하나로 한다(`failure_components(instance, run_id)`).

## 9. 로그·요청 타임라인·호출 로그

결정 근거는 [ADR-023](../adr/023-ops-telemetry-commonization-reopens-adr-020.md)이다. 로깅 **설정**(handler·format·structlog 구성)은 계속 앱 소유다. 공통으로 하는 것은 저장 레코드의 모양과 그 레코드를 만드는 훅이다.

### 9.1 요청 ID

- common `RequestIdMiddleware`(순수 ASGI, M4·M4.1, `trust_incoming` 옵션, contextvar, logging Filter)를 T-307 분할분으로 구현한다.
- Dagster run 안에서는 `request_id` 대신 `run_id`가 상관 키다. run을 시작한 동작의 `request_id`는 run tag `kortravel/request_id`로 남겨 타임라인이 run을 요청에 잇는다.
- 앱 → 앱 호출은 자기 `X-Request-ID`를 전달한다(openapi §4.4 흐름 그대로).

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
2. 자기 `ops_call_log`에 다른 kor-travel 앱으로 간 호출이 있으면, 그 앱의 `GET {ops}/timeline/{request_id}?local_only=true`를 서비스 토큰(`ops:read`)으로 부른다. 깊이 1(되부르지 않음), 앱당 2초, 전체 4초.
3. 시각순으로 합치고, 부른 앱마다 `meta.sources`에 결과(`ok`·`unavailable`)를 둔다. 시계 차이는 표시만 하고 보정하지 않는다.
4. 대상 앱 주소는 서비스 origin 레지스트리(Manager ADR-58)에서 파생한 앱 설정으로 얻는다. 임의 URL을 받지 않는다(SSRF 방지).

### 9.4 아웃바운드 호출 로그 훅

`kortravelcommon.ops.calllog.instrument(client, *, target, operation_of, sink)`가 `httpx.AsyncClient`·`Client`에 event hook을 단다. PinVi `api_call_logging`(호출 지점 약 20곳에서 검증된 손실 허용 큐)을 이식 원천으로 삼는다(출처 표기, [licensing](../standards/licensing.md)).

- 쓰기 경로: 프로세스별 메모리 큐(상한 1024, 배치 100, 0.25초 flush, 일시 오류 1회 재시도). 넘치거나 DB가 실패하면 버리고 버린 수를 지표로 센다. 호출 로그 때문에 업무 호출이 느려지거나 실패하지 않는다.

- 기록: 시작·끝·상태·바이트·예외 형식·시도 번호. 본문은 저장하지 않는다(공공 API 결과 코드처럼 앱이 추출기를 주면 `result_code`만).
- 상관: contextvar의 `request_id`·`run_id`·`step_key`(Dagster op 실행 중이면 앱 Dagster 자원이 설정).
- quota: 앱이 target별 quota 원천(일 한도·사용량)을 주입하면 `call.outbound` 집계에 싣는다.
- 재시도·circuit 정책은 넣지 않는다(ADR-020 #11 그대로 — 호출 자리의 결정).
- common `bounded_request`는 HTTPX hook을 금지한다. 그래서 `bounded_request`는 hook 대신 `sink`를 인자로 받는 경로를 별도로 둔다(구현 task에서 결정, §15 Q7).

## 10. 보안·가림(redaction)

- **가림 규칙 정본**은 common Python 패키지의 데이터 파일 `kortravelcommon/ops/redaction.json` 하나다. UI 패키지는 빌드 때 생성한 `ops-redaction.gen.ts`를 쓰고 동등성 시험으로 drift를 막는다.
- 규칙(초안):
  - 키 이름(대소문자·`-`·`_` 무시): `password`·`passwd`·`secret`·`token`·`access_token`·`refresh_token`·`id_token`·`api_key`·`apikey`·`servicekey`·`authorization`·`proxy-authorization`·`cookie`·`set-cookie`·`x-api-key`·`client_secret`·`private_key`·`dsn`·`session`·`ticket`·`crtfc_key`·`confmkey`, 앱이 더하는 키.
  - URL query 매개변수 이름: 위 목록 + `key`(VWorld)·`serviceKey`(data.go.kr)·`apiKey`·`code`(OAuth).
  - 값 패턴: `Bearer \S+`·`KakaoAK \S+`·JWT(`eyJ[\w-]+\.[\w-]+\.[\w-]+`)·URL userinfo(`://user:pass@`)·PostgreSQL DSN 비밀번호·40자 이상 hex/base64 덩어리(query 값 한정).
  - 치환 문자열 `[REDACTED]`. 길이·접두사를 남기지 않는다.
- **적용 지점**: 원장 `emit_event` 직전, `ops_log`·`ops_call_log` 저장 직전, REST 응답 직렬화 직전(이미 가린 값 재검사), UI JSON 창(이중 방어). 저장 전에 가리므로 DB에도 원문이 없다.
- **이벤트에 비밀 없음**: 이벤트 `data`에는 식별자·상태·분류 코드만 둔다. 예외 message·로그 원문은 가린 뒤 2 KiB로 자르고 `ops:logs` scope topic에서만 보낸다.
- **scope별 거름**: 서버가 구독 시점과 송신 시점 모두 scope를 확인한다. 휘발 지표는 `ops:metrics`.
- **CSWSH**: WS `Origin` 허용 목록 + 1회용 ticket. 쿠키만으로 WS를 인증하지 않는다.
- **SSRF**: 타임라인 병합·Prometheus·Dagster·procstat 대상은 설정 고정 목록만.
- **로그 주입**: 로그 message는 React text로만 렌더한다(HTML 해석 금지).
- **동작 권한**: 동작마다 필요한 역할을 서버가 확인한다. `allowed_actions`의 `disabled_reason: "FORBIDDEN"`은 표시용이며 실행 시 다시 확인한다.

## 11. 보존 기간

| 표 | 기본 보존 | 방식 |
|---|---|---|
| `ops_event`(원장) | 24시간(재개 창) | 시간 기준 일괄 삭제 5,000행씩 |
| `ops_event_pending` | commit 시 비움(남은 행은 비정상 — 지표로 감시) | — |
| `ops_live_ticket_claim` | 만료 + 60초 | 발급·claim 때 함께 삭제(Map 현행) |
| `ops_metric_sample` | 키별 최신 1행 | upsert |
| `ops_log` | 14일 | 일 단위 partition 또는 일괄 삭제(앱 부피로 선택) |
| `ops_request_log` | 7일 | 동일 |
| `ops_call_log` | 30일(quota·원인 분석) | 동일 |
| `ops_action` | 400일(감사) | 일괄 삭제 |
| `ops_failure_signature` | 마지막 발생 뒤 180일 | 일괄 삭제 |
| `ops_failure_occurrence`·`ops_alert_delivery` | 90일 | 일괄 삭제 |
| `ops_run_summary` | 90일 | 일괄 삭제 |
| Dagster event log | Dagster 설정(콘솔 범위 밖) | — |

- 삭제는 common `purge_older_than(conn, table, ts_column, keep, batch=5000, budget_seconds)`를 앱의 기존 정비 Dagster job이 부른다. 짧은 transaction으로 나눠 긴 잠금을 만들지 않는다.
- 보존 값은 앱 설정으로 줄이거나 늘릴 수 있되 `ops_event`는 재개 창 정의이므로 `hello.replay_window`로 클라이언트에 알린다.

## 12. common과 앱의 책임 경계

| 위치 | 담는 것 |
|---|---|
| `@kor-travel/ui`(TS) | 계약 타입(`ops-contract.ts`, OpenAPI에서 생성한 공용 스키마), `ops-status.ts` 레지스트리, `useOpsLive`·`useOpsLiveQuery`, `OpsLiveBadge`, 화면 부품(`OpsOverview`·`DagsterCatalog`·`JobDetail`·`RunDetail`(간트·원인 사슬·이벤트 로그)·`FailureInbox`·`ScheduleBoard`·`DatasetFreshness`·`ResourceBoard`·`CallExplorer`·`LogExplorer`·`RequestTimeline`), `ActionButton`(tier 0~3 확인 흐름·`request_id` 생성·5결과 표시·`unknown` 상태 확인), `JsonModal`(가림 이중 적용), `ops-redaction.gen.ts`. 데이터 조회 함수는 앱이 주입한다(기존 `DagsterOperations` 방식) |
| `kortravelcommon`(Python, extra `ops`) | `ops.live`: FastAPI WS 라우터 생성기(`build_live_router(auth, topics, tailer)`), 구독 색인·송신 큐·backpressure·heartbeat, polling 대체 라우트 / `ops.ticket`: 검증기(+ TS 발급기와 같은 형식의 Python 발급기) / `ops.events`: 원장 DDL 생성기(alembic에서 부르는 SQL 문자열), `emit_event` 호출 도우미, tailer, leader 선출 / `ops.dagster_bridge`: 명명 operation 레지스트리·scope 주입·브리지 루프(앱이 매핑 콜백 주입) / `ops.actions`: 멱등 동작 처리기 골격(`ops_action` 저장·5결과·recover) / `ops.signature`: `failure_components`·`signature_v1` / `ops.redaction`: 규칙 데이터와 적용 함수 / `ops.calllog`: httpx 훅 / `ops.request_log`·`ops.log_handler` / `ops.procstat`: run worker 표본 수집기 / `ops.purge` / 기존 `RequestIdMiddleware`(T-307) |
| 각 앱 | 운영 접두·인증·역할 정책·세션, 원장·로그 표 migration(common DDL 생성기 사용), 어떤 도메인 변화가 이벤트인가, 앱 확장 topic(`x.<app>.*`)·화면, 데이터셋 레지스트리와 신선도 규칙, quota 원천, Telegram 전달기와 비밀, 동작별 허용 판정(`allowed_actions` 계산의 앱 몫), 보존 값, 배포 |
| Manager(외부 선행) | n150 호스트 지표 수집(node-exporter 또는 경량 수집), 앱이 Prometheus에 닿는 경로, 서비스 origin 레지스트리 파생 설정 |

의존 방향은 그대로다: 앱 → ui → tokens, 앱 → py. common은 앱 DB·비밀·도메인을 갖지 않는다.

## 13. 단계별 채택과 앱 채택 체크리스트

| 단계 | 범위 | 담당 | 수용 기준(요지) |
|---|---|---|---|
| P0 공용 프리미티브 | common py `ops` extra(원장 DDL·tailer·WS 라우터·ticket·signature·redaction·actions 골격·calllog·purge), ui 계약 타입·레지스트리·`useOpsLive`·`ActionButton`·`JsonModal` | 이 저장소 | 단위 시험(순서·재개·reset·backpressure·가림·서명 고정 벡터), **원장 잠금 비용·tail 조회 비용·브리지 GraphQL 비용 실측 기록**, 2인 리뷰 |
| P1 Map | 기존 `/v1/ops/live` 교체(연결별 폴링 → 원장 tail, 재개·lease), Dagster 브리지(`record_dagster_run_failure` sensor 대체), 실행 상세·실패 알림·로그 화면, 로그 cursor S3 | Map | 기존 topic 기능 회귀 없음, Dagster 실패가 WS로 온다, 라이브 e2e |
| P1 PinVi | request timeline·debug logs·api_call_logging을 §9 레코드로, 공용 화면 채택 | PinVi | 타임라인이 PinVi → Map 호출을 잇는다 |
| P2 Geo·Transport·Weather | 각 저장소의 Dagster 운영 화면·프록시를 공용 계약으로 | 다른 에이전트 | 아래 체크리스트 |
| P3 지표 | n150 호스트 지표(외부 선행), procstat, 자원 화면 | Manager·앱 | PSI·디스크가 `unavailable` 아님 |

### 13.1 앱 채택 체크리스트

1. common py 핀을 `ops` extra 포함 버전으로 올리고 ui·tokens tarball을 그 catalog로 바꾼다.
2. migration: `ops_event`·`ops_event_pending`·sequence·deferred trigger·`ops_live_ticket_claim`·`ops_bridge_state`·`ops_run_summary`·`ops_failure_*`·`ops_alert_delivery`·`ops_action`·`ops_log`·`ops_request_log`·`ops_call_log`(common DDL 생성기). 앱 runtime 역할에 권한 부여를 같은 migration에서(Map 458의 42501 교훈).
3. `{ops}` 접두와 인증 의존성 결정, `GET {ops}/capabilities` 구현.
4. ticket 발급 위치 결정(BFF 또는 API), 비밀 1개(32바이트 이상) 추가, `Origin` 허용 목록 설정.
5. WS가 같은 origin 경로로 API에 닿는지(앞단 proxy upgrade 허용·idle timeout ≥ 60초) 확인. 아니면 API origin 직접 연결과 `Origin` 허용 목록.
6. Dagster 명명 operation 레지스트리에 앱 코드 위치·저장소 등록, Next `/api/dagster/*` 프록시 삭제.
7. 도메인 이벤트 생산 지점에 `emit_event`(한 사실 한 지점), 앱 확장 topic 선언.
8. Dagster 자원에서 `application_name = dagster-run:<id8>`, run tag `kortravel/request_id`, contextvar `run_id`·`step_key` 설정.
9. httpx client에 `calllog.instrument`, quota 원천 주입.
10. `RequestIdMiddleware`·`OpsLogHandler`·요청 로그 미들웨어 등록, 기존 앱 로컬 구현 삭제.
11. 앱 DB 역할에 `pg_read_all_stats`(정체 추정·DB 압력 화면용).
12. Telegram 전달기 주입(있는 앱), 실패 서명 경보 켜기.
13. 보존 job에 `purge_older_than` 등록.
14. 공용 화면 연결, 앱 확장 칸 메뉴 등록, `ops-status` 레지스트리 밖 enum 렌더가 없는지 시험.
15. 라이브 e2e: 연결·재연결·since 재개·reset·polling 대체·tier 3 동작·`unknown` 복구.

## 14. 실패 모드

| 상황 | 동작 |
|---|---|
| DB 일시 장애 | tailer 조회 실패 → 연결 유지, `hb` 계속, 복구 뒤 `seq > hw`로 이어 감. 30초 넘으면 구독 topic마다 `reset{server_restart}` 없이 이어 받음(원장 보존 안이면 손실 없음) |
| 원장 보존 창을 넘는 끊김 | 재구독 시 `reset{window_exceeded}` → 스냅샷 재조회 |
| API 프로세스 재시작·배포 | `bye{1001}` → 클라이언트 즉시 재연결·`since` 재개 |
| 브리지 leader 사망 | 잠금 해제 → 5초 안에 다른 프로세스가 넘겨받아 `ops_bridge_state`부터 이어 감, `dedupe_key`로 중복 없음 |
| Dagster webserver 불통 | 브리지 backoff, `dependency.health`·`meta.sources.dagster = unavailable`, 카탈로그는 마지막 원장 요약을 `stale`로 표시 |
| Prometheus 불통 | 지표만 `unavailable`, 다른 화면 정상 |
| 느린 클라이언트 | 송신 큐 상한 → `reset{backpressure}`, 반복 시 1013 |
| 앱 버그로 큰 이벤트 | `ops_event.data` 64 KiB CHECK가 commit을 실패시키는 대신 `emit_event`가 요약 + `data_ref`로 줄인다(commit 실패를 만들지 않는다) |
| `ops_event_pending` 잔류 | deferred trigger가 돌지 못한 비정상 — 정비 job이 경보(지표 `ops_event_pending_rows`) |
| ticket 비밀 불일치(BFF ↔ API) | 4401 반복 → 클라이언트 `unauthorized`, 서버 로그 `LIVE_AUTH_MISCONFIGURED` |
| 동작 중 Dagster 무응답 | `unknown` → 상태 확인·`recover` |

## 15. 열린 질문(소유자 결정 필요)

| # | 질문 | 기본값(답이 없으면) |
|---|---|---|
| Q1 | WS를 관리자 origin 같은 경로로 보낼 앞단 reverse proxy가 각 앱에 있는가? 없으면 API origin 직접 연결(Map 현행) + `Origin` 허용 목록을 표준으로 해도 되는가? | 둘 다 허용, ticket `aud`·`origin` 결박 필수 |
| Q2 | 원장 기본 보존(재개 창) 24시간이 적절한가? 길면 재연결이 싸지고 DB가 커진다 | 24시간 |
| Q3 | 호스트·컨테이너 지표 원천을 Prometheus로 할지 Manager API(서비스 토큰 신설)로 할지. n150 node-exporter 추가와 odroid 앱의 n150 Prometheus 접근 경로 | Prometheus, n150 수집 추가는 Manager에 요청 |
| Q4 | Telegram 경보를 앱마다 보낼지(앱별 bot·chat) 한 곳(공용 bot)으로 모을지 | 앱별 전달기 주입, chat은 공용 그룹 |
| Q5 | 다섯 앱을 한 화면에서 보는 포트폴리오 개요가 필요한가? 필요하면 Manager에 둘지 | 범위 밖 |
| Q6 | tier 기본값(§4.9 표) — 특히 `run.cancel` 2·`job.launch` 2·`schedule.stop` 1 | 표 그대로 |
| Q7 | `bounded_request`의 hook 금지를 유지하고 호출 로그를 `sink` 인자로 받을지 | `sink` 인자 |
| Q8 | `ops_request_log` 표본 비율(GET 10%)과 보존 7일 | 표 그대로 |
| Q9 | Map의 Valkey를 콘솔에 쓸지(현재 결정: 쓰지 않음, 화면에 상태만) | 쓰지 않음 |
| Q10 | 동작 멱등 키 필드 이름: 요청대로 `request_id`로 두면 HTTP `X-Request-ID`와 이름이 겹친다. `action_id`로 바꿀지 | `request_id` 유지 + 차이를 계약 문서에 명시 |
| Q11 | PinVi trip WS(사용자 기능, 프로세스 내 broker·워커 1 고정)를 나중에 같은 원장·tailer 프리미티브로 옮길지 | 이 설계 범위 밖, PinVi가 v2 때 판단 |
| Q12 | Geo SSE(작업·업로드 진행)를 WS 앱 확장 topic으로 옮길지 | 옮기지 않음(필수 아님) |
