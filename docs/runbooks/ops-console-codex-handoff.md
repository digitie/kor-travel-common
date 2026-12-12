# 통합 운영 콘솔 — Codex 인계 가이드 (2026-12-12)

Claude 세션 한도 때문에 통합 운영 콘솔(ops console) 작업 전체를 Codex에 넘긴다. 이 문서 하나로 이어받을 수
있게, 저장소별 현재 상태·열린 PR·남은 일·배포 절차·지금까지 발견한 후속 과제를 모두 적는다. 설계 정본은
`docs/architecture/ops-console.md`, 결정은 ADR-022(WS 프로토콜·분배)·ADR-023(텔레메트리 공통화)이다.

## 0. 가장 급한 것 (먼저 처리)

1. **Prometheus 외부 노출 — 소유자가 2026-12-12 `prometheus.digitie.mywire.org` 도메인 연결을 삭제했다(외부 경로 차단 완료).**
   남은 일: 이미 머지된 Manager #697(`bed3286e`, `12102` loopback 전용·lifecycle 끔)을 n150에 배포(§4 표의 절차)해 LAN 노출도 닫는다.
   Grafana compose 관리자 비밀번호 기본값 `admin`, cAdvisor 공개 host 무인증도 함께 본다.
2. **odroid geo UI가 재시작 반복 중**(12-12 07:20 UTC부터). `kor-travel-geo-ui-latest`가 exit 243,
   `EACCES open '/app/package.json'` — 이미지 안 `package.json`·`package-lock.json`·`next.config.mjs`가 root 0600인데
   `USER node`로 돈다. geo Dockerfile runner 단계 `COPY`에 `--chmod=0644`를 넣거나 0644 체크아웃에서 재빌드·재배포.
3. **HAProxy WS 설정(소유자)**: 앱 API backend 전부 WS upgrade 허용 + `timeout tunnel` ≥ 60초. 앱이 `{ops}/live`를
   채택하기 전에 필요.

## 1. 원칙·작업 규칙 (모든 저장소 공통)

- 설계 우선(정확성 → 단일 정본 → 단순성 → 보안 → 확장성 → 실측 성능 → 호환). 서비스 전이라 파괴적 변경 허용.
- 코드 PR은 CI green + **렌즈가 다른 적대 리뷰 2인 승인** 뒤 머지. 문서·기계적 변경은 예외(바로 머지).
- 머지 방식: common·map·transport·weather·geo = merge commit, PinVi·Manager·concierge·python-*-api = squash.
  항상 `--match-head-commit`.
- main 직접 push 금지. 착수 즉시 draft PR. push 전 origin/main 반영.
- **journal·CHANGELOG 조각 규칙**: Map(`docs/tasks-rule.md` §9)과 PinVi(`docs/tasks-rule.md` §11)는 PR에서
  `docs/journal.md`·`CHANGELOG.md`·`docs/resume.md`를 직접 고치지 않고 `docs/journal.d/`·`changelog.d/` 조각을
  더한다(필수 검사 `doc-fragments`). 다른 저장소는 각자 규칙.
- **PostgreSQL 18만 지원**(PG16은 고려 대상 아님). weather CI 시험 이미지는 아직 PG16 — PG18로 바꾼다.
- 개발 PC(Windows + WSL Ubuntu): CI 확인은 **Windows `gh`**로(`wsl.exe ... gh pr checks` 반복 금지 — WSL을 계속 깨워
  VHDX compact를 막았다). Docker 시험은 `--rm`. 메모리가 적어 전체 스위트 대신 대상 시험, 판정은 CI.
  WSL 재시작 뒤 `docker0`가 사라지면 데몬 재시작 대신 `sudo ip link add docker0 type bridge; sudo ip addr add
  <docker 기본 bridge gateway>/16 dev docker0; sudo ip link set docker0 up`(다른 세션 컨테이너 보호). gateway 주소는
  `/etc/docker/daemon.json`의 `bip` 또는 Docker 기본값을 쓴다 — 저장소에 사설 주소를 적지 않는다.
- `uv.lock`은 uv 0.11.21로 만든다(0.13은 lock revision 5라 common 정책 검사가 거부).
- `git worktree prune` 금지(WSL/Windows 공유 저장소). PinVi는 `F:\dev\pinvi` 작업 트리를 건드리지 말고 worktree만.
- Map에서 `ruff format` 금지. 비밀값은 어디에도 출력하지 않는다(길이만).

## 2. 배포 담당 (소유자 결정)

| 대상 | 개발 | 배포 |
|---|---|---|
| common | Claude → **이 문서로 Codex 인계** | 릴리스(태그·Release·catalog) |
| Map·PinVi·Manager(n150) | Claude → **Codex 인계** | 원래 Claude(n150 rot·설치) → **Codex 인계** |
| geo·transport·weather·concierge | Codex | Codex |

n150 규칙: 변경 전 `sudo bash ~digitie/preflight.sh chain` PASS(`/` < 90%), `~digitie/io-guard.sh` 0(실패하면 멈춤),
KST 05:45–07:00 창 회피, `--restart` 금지, 다른 rot/chain/manager unit 없음·global mutation lock 비어 있음.

## 3. common (kor-travel-common)

### 3.1 머지된 것

| PR | 내용 |
|---|---|
| #112 | 설계 `docs/architecture/ops-console.md` + ADR-022·023 accepted(소유자 Q1–Q14 결정 §15) |
| #114 | P0: py `kortravelcommon.ops`(원장 DDL·tailer·WS 라우터·ticket·폴링·브리지·가림·서명·조작 계약·calllog·purge) + ui `@kor-travel/ui/ops` 기본 부품 |
| #116 | P0b: `ActionStore`(멱등·lease·시도 토큰), `ops_action`·`ops_log`·`ops_request_log`·`ops_call_log`, `OpsLogHandler`, `RequestLogMiddleware`, `RequestIdMiddleware` |
| #119 | 릴리스 기록: **py 0.1.0.dev8**(태그 `py-v0.1.0.dev8`, 커밋 `060ee844…`) + ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog(common-ref `02d08af8…`, CI artifact 16603492602 — 2027-01-11 만료, 소비자는 vendor) |
| #120 | 화면 부품: LogExplorer·CallExplorer·DependencyHealthList·RequestExplorer·RequestTimeline 등(T-324) |
| #121 | concierge를 P1 채택 앱으로 추가(문서) |
| #122 | 화면 부품: 파이프라인 7종(개요·카탈로그·job·run 상세·실패 알림·스케줄 보드·데이터셋 신선도), `AllowedAction.dry_run`, ActionButton 스냅샷 잠금(T-323) |

### 3.2 열린 PR — 이어서 할 일 (순서대로)

1. **#123 dev9 묶음** (`claude/ops-redaction-url-host`): 호출 로그 hook·`bounded_request(sink=)` 예외 격리(기록 실패가
   실제 HTTP 호출을 깨뜨리지 않음 — PinVi #873에서 IP 호스트 URL이 `[REDACTED:pii]`로 바뀌어 파싱 실패 → 실제
   호출 실패한 버그가 계기), URL 호스트 가림이 URL 구조를 유지(사설·loopback·link-local IP는 가리지 않음, 공인
   IP는 `redacted.invalid` 같은 파싱 가능한 호스트로), LiveHub가 `ledger_id` 교체 감지 시 연결 종료(1012+jitter),
   `useOpsLive`가 1012/1006을 서버 재시작처럼 jitter 재연결 + `since` 재개, `PageMeta`→`OpsPageMeta` 등 `Ops*`
   schema 이름, RequestLogMiddleware가 mount prefix(`/v1`) 포함 경로 기록.
   → CI green → 적대 리뷰 2인 → 머지.
2. **통합 릴리스**: main에서 py **0.1.0.dev9**(태그·wheel/sdist·SHA256SUMS, 두 번 빌드 바이트 동일 확인) + ui
   **0.2.11**(tokens·toast는 바이트가 바뀐 경우만) catalog 동결(main CI artifact), `versions.json`·
   `docs/evidence/releases/*`·CHANGELOG·consumers. 절차는 `docs/runbooks/release.md`와 #119를 그대로 따른다.
   소비자 메모: 서버는 자기 UI가 이 릴리스를 채택한 뒤에만 `dry_run` 항목을 내보낸다(dev8 + `extra=forbid`는
   거부). 공용 상태 라벨이 도메인 간 공유(Breaking). ActionButton은 `meta.generated_at`을 넘기고 accepted 뒤
   스냅샷을 다시 읽어야 잠금이 풀린다.
3. **#124** (T-320a 종료 문서): 릴리스 뒤 정리·머지(문서).
4. **후속 PR (아직 없음 — 새로 연다)**, 끝나면 다음 릴리스(dev10/ui patch):
   - 정상 취소 `run.cancel`(Dagster SAFE_TERMINATE, tier 2) — 강제 종료 `run.force_terminate`(tier 3) 옆.
   - `ActionStore`에 `unknown` 재조회 확정 전용 메서드(감사 모양이 recover와 구분).
   - #122 잔여: run-strip 링크 히트 영역 ≥24px(패딩), job 키·code location 없는 센서의 조작 상태 공유 방지
     (repository/location id로 범위, 없으면 사유와 함께 비활성), 개요·job 상세·run 이벤트의 TS 임시 타입을
     Python 계약 모델로 옮기고 gen.ts 재생성.
   - 실패 서명 상세 컴포넌트, `RunEventLog` 서버 step 필터, `RunDetail`·`JobDetail` heading level prop(기본 h2,
     h1 고정 금지), `useOpsLive` 폴링 전용 모드.
   - 가림: scheme 없는 상대 URL query(`/v1/x?key=…`), 키 이름 `authKey`·`certKey`·`accessKey`·`appKey` 추가
     (`redaction.json` + TS 생성본 + 동등성 벡터).
   - calllog: `wait_for` 타임아웃·run 종료로 취소된 호출도 기록, 본문 읽기 중 끊긴 다운로드가 200 성공으로 남지
     않게(본문 완료 시점에 확정, 다운로드 시간 포함).
   - purge 가드: 보존 기간을 넘겨 `in_progress`로 남은 `ops_action` 행이 그 표 purge 전체를 실패시키지 않게(먼저
     `unknown`으로 확정 후 삭제).
   - 문서: `ops-console.md`·§13.1 채택 체크리스트·CHANGELOG·`docs/architecture/consumers.md`를 앱 팀이 묻지 않고
     채택할 수 있게 보완(아래 §5의 반복 리뷰 지적을 체크리스트 항목으로).

### 3.3 설계상 남은 단계

- P3 지표: run별 procstat 수집기(Unix socket, worker별 `<pid>.json`은 프로세스 starttime 대조), Prometheus 조회
  도우미(Manager query gateway `:12107` 경유), 자원 화면. Manager 쪽 node-exporter·gateway는 n150 배포 완료.
- 원장 잠금 비용을 n150·odroid에서 실측(개발 PC: 생산자 8개 동시 p99 200ms, CI 7ms; weather 개발 PC 실측 commit
  +1.8ms p50). 기준을 넘으면 ADR-022 재검토.

## 4. Manager (kor-travel-docker-manager)

| PR | 상태 | 내용 / 남은 일 |
|---|---|---|
| #691 | 머지·n150 배포 | node-exporter, Prometheus query gateway `:12107`, `ktdctl ops-monitor provision\|verify`(`ops_monitor` 스키마·SECURITY DEFINER 함수, 모니터 역할 구성원 0), `KT_OPS_TELEGRAM_*`, registry `ops_console` 블록 파생 env(`KT_OPS_APP`·`KT_OPS_LIVE_ALLOWED_ORIGINS`·`KT_OPS_PROMETHEUS_URL`), ADR-73 |
| #692 | 머지 | pinvi runtime 역할 이름 수정(`pinvi_application_runtime`), installer `--wheelhouse` 필수 |
| #693 | 머지 | concierge `ops_console` 블록 |
| #694 | **draft** | 앱별 ticket 비밀: root `.env` `KT_OPS_LIVE_TICKET_SECRET_{MAP,PINVI,CONCIERGE,GEO,WEATHER,TRANSPORT}` → 컨테이너 `KT_OPS_LIVE_TICKET_SECRET`(발급자·검증자만), concierge 이행 별칭 `KTC_OPS_LIVE_TICKET_SECRET`, validate 규칙, 교체 3단계(`old,new`→`new,old`→`new`). CI green(0172c4b3) — 운영·compose 리뷰어의 최신 head 재확인 받고 squash |
| #697 | 머지 `bed3286e`, **n150 미배포** | Prometheus `12102` loopback 전용·lifecycle 제거. 배포: §3 블록 설치·rebind·verify → `sudo docker compose --project-directory /opt/kor-travel-docker-manager up -d --no-deps --force-recreate prometheus` → `ss -ltn` 에 `127.0.0.1:12102`만, `/api/v1/status/flags` lifecycle false, `POST /-/reload` 403(`/-/quit` 절대 금지), gateway·targets·Grafana 정상 → root `.env`의 `KTDM_PROD_URL_PROMETHEUS` 삭제. odroid 할 일 없음 |
| #698 | 머지 | 옛 `KTDM_ALERT_TELEGRAM_CHAT_ID` 퇴역 경고, 설치 경로를 `docs/prod-deployment.md` §3 하나로 |
| #699 | 머지 | PG 연결 예산(두 호스트 `max_connections` 100, pool 상한 합이 이미 초과, 권장: 운영 콘솔 프로세스당 5, API 5+5, geo code-server 2+2), instance 전체 연결 수 경보는 후속 |
| #700 | **draft** | runtime DB 역할 분리(ADR-74, `docs/runtime-db-roles.md`): Manager가 `kor_travel_<app>_runtime` 로그인 역할 생성(소유 없음·구성원 없음, 비밀번호 stdin, 그동안 pg_stat_statements·로그 끔). 최신 head CI + 리뷰어 2인 재승인 → 머지 → 각 앱이 migration으로 권한 부여 → runtime DSN smoke → DSN 전환 |

n150 Manager 배포 상태: `bc569771`(#691) 설치 완료. 재설치(#692 이후) 뒤 `sudo ktdctl ops-monitor provision --target
pinvi` → `verify` rc=0 남음. 설치는 반드시 `umask 022` + `--wheelhouse /var/lib/kor-travel-docker-manager/manager627-offline-db78d1a869c6-<host>/wheelhouse`,
설치 뒤 `.venv` 0755·`.ktdm-source-revision` 0644 확인, `ktdctl pin verify`(root, `KTDM_HOST=n150`)가 manager_drift면
`pin rebind-execution --expected-manager-revision <rev> --reason ... --confirm`. 지난 설치(12-04)에서 umask 077로
권한이 깨져 PinVi 백업·pin 검증이 실패한 적이 있다.

Manager 후속: n150 `pinvi` DB의 PUBLIC CONNECT 회수, 기존 db-init 비밀번호 설정 문장도 pg_stat_statements·로그
끄기, instance 연결 수 경보, odroid 앱 env를 Manager compose 밖(호스트 compose·transport 형제 compose)에 손으로
넣어야 하는 점의 자동화 검토.

## 5. 앱별 상태와 남은 일

공통 env(Manager 주입): `KT_OPS_APP`, `KT_OPS_LIVE_ALLOWED_ORIGINS`, `KT_OPS_PROMETHEUS_URL`,
`KT_OPS_TELEGRAM_BOT_TOKEN`, `KT_OPS_TELEGRAM_CHAT_ID`(공용 운영 그룹), `KT_OPS_LIVE_TICKET_SECRET`(#694 이후).
odroid 앱은 `sudo ktdctl ops-console env <target>` 출력 줄을 호스트 compose(geo·weather) / 형제 compose(transport)에
발급자·검증자 **두 서비스 모두** 손으로 넣는다(토큰은 출력되지 않으니 root `.env`에서 직접).

runtime DB 사용자(확인됨): map `ktm_feature_service`(SET ROLE로 소유자 가능), pinvi `pinvi_application_runtime`(실제 소유자),
geo `kor_travel_geo_app`, weather `kor_travel_weather_app`, transport `kor_travel_transport_app`, concierge
`kor_travel_concierge_app` — 모두 사실상 소유자라 §5.7 권한 제한은 #700 전환 전까지 grep 시험으로만 지킨다.

### 5.1 Map (n150) — 열린 PR 4개, 순서 의존

| PR | 브랜치 / head | 내용 | 남은 일 |
|---|---|---|---|
| #1649 PR1 | `claude/ops-console-p1-ledger` / `e6631410` | 원장 migration 475, `/v1/ops/live` 교체(API origin 직결·Origin 허용 목록·30초 ticket), alembic 458 퇴역·ADR-065 receipt 원장 seq 재설계, ticket 서명은 `KT_OPS_LIVE_TICKET_SECRET`만(관리자 proxy 비밀 재사용 금지, 없으면 `live_disabled` 폴링) | PostGIS 통합 CI green 확인(직전 실패 10건 원인 2개 수정됨) → `gh pr ready` → 머지. `test_pipeline_cancellation_task_pool`은 CI로만 확인 |
| #1651 PR2 | `claude/ops-console-p1-bridge` / `175c5702` | 476 실패 서명, Dagster 브리지(`record_dagster_run_failure` sensor 대체), Telegram 경보, ActionStore 조작(schedule reset·run에 5자 이상 사유) | PR1 머지 후 base main으로 → CI → 머지. 공용 Dagster webserver에 멱등 launch가 없어 "태그로 찾고 없으면 launch" 대체 — 짧은 중복 run 창 |
| #1650 PR3 | `claude/ops-console-p1-telemetry` / `31815114` | 477 텔레메트리(`ops.system_log`·`api_call_log` 삭제, 15곳 `record_ops_log`), `/v1/ops/logs`(서버 request_id 필터·q는 message/event/logger), `/timeline`, `/calls/*`, 옛 `/system-logs`·`/api-call-logs`는 deprecated 별칭 | PR2 머지 후 **477을 476 뒤로 재연결**(receipt CHECK·graph·forward-only·head-schema) → CI → 머지. **이미지만 되돌리는 롤백 불가**(옛 이미지가 지운 표에 씀) — 롤백은 forward migration 또는 `KOR_TRAVEL_MAP_API_OPS_TELEMETRY_ENABLED=false` |
| #1654 | `claude/provider-http-transport-calllog` / `a3a2a15` (base #1650) | provider 라이브러리 8개 `http_transport` 주입(30곳), `outbound_provider_transport` helper | 마지막 리뷰 반영 뒤 못 돌린 것: Dagster 전체·root unit/lint·mypy --strict·lint-imports·새 integration(`ThreadedCallSink`→`ops.ops_call_log`). #1650 머지 후 base main → CI → 머지 |

Map 이후 할 일: 관리 UI를 공용 화면으로 전환(common dev9/ui 0.2.11 재핀 후), 앱 확장 칸(오프라인 업로드·POI 캐시·
캐시 스트림·geo 릴리스), OpenAPI 두 곳(admin frontend·user-client) gen:types, 유지보수 창 등. 추가 후속:
T-OPS-CONSOLE-MAINT-LOGIN(유지보수 로그인 분리), 아무도 읽지 않는 `ops.import_job_event_clock_slots` 삭제, clone
acceptance 스크립트를 원장 seq로, 공용 `PageMeta` 이름 충돌 우회 제거(dev9 뒤), request-log prefix 서브클래스 제거.
Map 배포: PR1→PR2→PR3 같은 rot 가능, Dagster code-server 이미지도 같은 rot, env `KT_OPS_LIVE_TICKET_SECRET`(API·admin UI)·
`KT_OPS_LIVE_ALLOWED_ORIGINS`(API), migration 475 중 7개 표 최대 5초 읽기 지연. rot 스크립트는 Map
`docs/runbooks/handoff/rot-pair.sh`(새 tag, `GEO_READY_URL` env) — pair 계약 preflight가 PinVi의 vendored Map
OpenAPI digest 일치를 요구하므로 Map OpenAPI가 바뀌면 PinVi 재vendor PR을 먼저(12-05 #864 선례).

### 5.2 PinVi (n150)

| PR | head | 내용 / 남은 일 |
|---|---|---|
| #873 P1-1 | `d0ec60ff` | 원장·저장 레코드·관측 기록(migration 0112 재실행 안전), 요청 ID 단일화, 종료 3초 상한. 리뷰 2인 PASS. IP 호스트 가림 우회 수정 포함 → CI green이면 squash. dev9 뒤 PinVi 쪽 우회 제거 |
| #874 P1-2 | `811efcd6` | `{ops}` 로그·호출·타임라인 REST + WS live. #873 위로 옮긴 뒤 Map 로그 경로 이전(`/v1/ops/logs?source=system`·`/calls/inbound`, Map 미배포 시 deprecated 별칭으로 폴백) → 리뷰 2인 → squash. env `PINVI_KOR_TRAVEL_MAP_OPS_LOGS_TOKEN`(= Map `KOR_TRAVEL_MAP_API_OPS_LOGS_TOKEN`)은 Map #1650 배포 뒤 |
| #875 P1-3 | `312f9200` | Dagster 브리지·실패 서명·파이프라인 REST·조작. **`docs/journal.md` 직접 수정을 조각으로 옮기고 되돌릴 것**(doc-fragments) → 리뷰 2인 → squash |

이후: ETL·debug logs·API 호출·요청 타임라인 화면을 공용 컴포넌트로(재핀 후), trip WS는 범위 밖(Q11).

### 5.3 geo (odroid, Codex) — `docs/ops-console-adoption-guide.md` (geo #678)

머지: #669 원장 0033, #670 텔레메트리, #671 WS live, #672 브리지·실패 서명·Telegram 0034, #673 `{ops}` REST·조작
(기존 경로 `/v1/ops/legacy-dagster/*`로 이동 — api·ui 이미지 함께 배포). draft: #676(재실행 `unchanged`, unknown 재조회,
DB 연결 15→9) CI 확인 후 머지, #677 PR⑥b(관리 UI 전환·옛 경로/실패 sensor/`ops.run_failure_alerts` 삭제 0035,
BFF `Idempotency-Key`·Origin 전달, `KTG_ADMIN_SESSION_ROLES` 역할 분리 — 기본값에 `destructive_admin` 없음, 소유자는
env에 넣어야 함) — 임시 tarball이라 **릴리스 catalog 재핀 전 머지 금지**, e2e·계약 시험 미실행. 그 밖에 §0-2 UI 권한 버그.

### 5.4 concierge (n150, 개발·배포 Codex) — `docs/ops-console-adoption-guide.md` (concierge #304)

머지 #298–#303(데이터 평면 0033, live·브리지 0034, 화면 ui 0.2.10, ticket 정본 이름 우선 읽기). 남은: 로그·호출·
타임라인·Dagster REST와 공용 화면(재핀 후), 실패 서명, Telegram 경보, 라이브 e2e, Manager #694 배포 뒤 `KTC_` 별칭 제거,
runtime 역할 전환(#700). n150 배포: 비밀 → Manager 설치 + `ops-monitor provision` → 이미지 → drain → migration 0033·0034 →
`activate-concierge` → 확인(로그인 200+Set-Cookie, `ops_console` 행, 배지 live, 작업 시작 시 즉시 갱신).

### 5.5 transport (odroid, Codex) — `docs/ops-console-adoption-guide.md` (transport #382)

draft #380(`ba8613ff`, 원장 0064·텔레메트리; 로컬 21 통과 3 실패 — 리뷰 반영 동작 변경을 시험이 못 따라감),
#381(`87a1cf80`, #380 위 live·브리지 착수분 — 본체·WS 옵션·OpenAPI·시험 없음, import 확인도 안 함). 리뷰 미해결:
본문 읽기 중 시간 초과가 200 성공으로 기록(KRIC 다운로드), 처리 안 된 500의 `ops_log` request_id 공백.
`raw_api_responses`는 원천 응답 보관용으로 유지, `ops_call_log`가 run_id·시각으로 참조.

### 5.6 weather (odroid, Codex) — `docs/ops-console-adoption-guide.md` (weather #361)

draft #360(`a43ae08`, 원장 0059, `ktwctl ops-console-reset`, grep 시험). 남은: 전체 pytest·mypy·리뷰 2인·CI, odroid(ARM)
원장 잠금 재측정, PR②–⑥. 핵심 제약: 대량 쓰기 경로(weather_values COPY 등)에 원장 부하 금지 — run/batch 단위 이벤트만,
#337 보존 정리 잠금 동작 유지, Valkey는 분배에 쓰지 않음(Q9). CI PG16 → PG18.

### 5.7 provider 라이브러리 (머지 완료)

`http_transport` keyword-only 주입: datagokr #29 `1684772`, khoa #17 `54ab501`, visitkorea #27 `548bd51`, knps #25
`157c9f7`, krforest #17 `afdfab3`, krheritage #15 `eec6589`, mois #15 `5bbb9dc`, mcst #22 `d3a6021`. 라이브러리는
주입 transport를 닫지 않는다(앱 몫). datagokr·khoa·krheritage는 리뷰가 머지 뒤. 후속: mois `MoisClient` 기본 URL이 평문
`http://`(data.go.kr 평문 http 사멸 이력 — 확인·수정), mois RustFS 업로드·khoa VWorld 보조 호출은 transport를 안 거침.

## 6. 반복된 리뷰 지적 (채택 PR마다 미리 점검)

1. URL·SQL 파라미터·예외 메시지·run tag의 비밀·주소 가림(공용 `redaction.json`, 앱 규칙은 추가만).
2. `X-Request-ID`는 BFF·서비스 토큰만 신뢰, 브라우저 요청은 서버 발급. 감사 행·응답·로그가 같은 ID.
3. DB 복원·원장 재생성 → `ledger_id` 재발급, 열린 WS 종료.
4. 서버 재시작 1012/1006 → jitter 재연결 + `since` 재개.
5. 호출 기록 실패가 실제 호출을 깨뜨리지 않음(예외 격리, 종료 시 큐 flush 상한).
6. ticket 비밀은 전용·32바이트 이상·자리표시자/다른 비밀과 같은 값 거부. 관리자 proxy 비밀 재사용 금지.
7. 조작은 `Idempotency-Key`/`action_id`, 결과 5종, 확인 단계는 서버 `allowed_actions`(tier·disabled_reason).
   Dagster 거부(UnauthorizedError 등)는 `blocked`로.
8. Dagster 프록시는 이름 붙은 operation만·code location 범위 고정·응답 크기/시간 상한.
9. Origin 실패는 accept 전 403, 인증 전 연결 상한, GeoIP 등 기존 경계 우회 금지.
10. 원장 직접 쓰기·`SET CONSTRAINTS ALL` 금지(grep 시험), 원장 잠금은 transaction의 마지막 잠금.
11. migration은 common DDL을 파일 안에 얼리고 sha256 시험으로 고정(핀 올림이 과거 migration을 바꾸지 않게).

## 7. 그 밖에 이번 세션에서 미뤄 둔 운영 과제 (운영 콘솔 밖)

- Map 주유소: `ops.dagster_schedule_overrides`에 `feature_place_transport_fuel_stations_weekly_schedule` 행이 있으면
  삭제(매일 cron 무시됨), 첫 전량 적재(약 75분)는 낮에 수동, 다음 적재 changed_ratio ≈1% 확인. PinVi 주유소 카드 재vendor.
- weather `daily_summaries` 퇴역: 1단계(PinVi #862) 완료, 2단계 Map job·schedule 제거 → Valkey 정리 → section·OpenAPI,
  3단계 weather W5 route 제거, 4단계 보존 31→15일(마지막, 되돌릴 수 없음). 정본: weather `docs/design/weather-detail-state-cache.md` §9.
- transport 고속도로: 04:20 보존 job 결과, 24h WAL 비교(기준값 기록됨), 12-08 일별 분할 효과, 2027-01-12 무렵 legacy 표 삭제(약 35GB).
  #353(0058 반복 관측 무쓰기) 배포 여부 확인.
- MOIS: `feature_place_mois_licenses_job` 재실행 결정, MCST↔MOIS 중복 68건 검토.
- Manager #680(Map logger 공용 등록) 뒤 dagster instance prepare·공용 daemon 재생성 확인.
