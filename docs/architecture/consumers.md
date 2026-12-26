# 소비자

## 0. 현재 프론트 공통화 승인 범위 — 2026-11-12

[ADR-017](../adr/017-shadcn-radix-shared-components.md)과 [T-218](../tasks/T-218-radix-library-unification.md)의 사용자 지시로 Geo·Map·Weather·Concierge·Docker Manager·Pinvi·Transport를 실제 공통 라이브러리 소비 대상으로 승인했다. 웹8개 표면은 UI/tokens, Pinvi 모바일은 tokens·NativeWind5 RC·대응 네이티브 라이브러리를 사용한다. 필요한 목록은 [라이브러리 규약](../standards/frontend-libraries.md), 버전 정본은 [versions.json](../../versions.json), 배포물 bytes는 [중앙 원장](../../frontend-artifacts.json)이다. 실제 검증·머지·배포 수용은 T-218에서 별도 정산한다.

[kor-travel-forest](https://github.com/digitie/kor-travel-forest)는 2026-12-22에 여덟 번째 소비자로 등록했다. Transport를 복사해 시작했고 관리 화면과 MCP 화면이 UI·tokens 1.7.3을, 백엔드가 Python 1.10.0을 쓴다. 아직 배포 전이며 숲·산 데이터 수집은 예정이다. 이름 전환 순서는 [T-515](../tasks/T-515-forest-consumer.md)에 있다.

아래 §1~7의 표·선행 조건은 2026-09 조사와 단계 계획의 이력이다. 당시 Pinvi 사용자 표면·모바일과 Transport 이전 이름의 범위를 현재 프론트 승인·배포 상태와 구분해서 읽는다.


> airport의 WIP·Admin 범위는 조사 이후 변경됐다. [인계 시점 재확인](../plan/handoff-verification.md)과 T-430의 현재 SHA·잔여 gate 대조를 먼저 적용한다. 아래 조사 기준 표를 최신 배포 상태로 해석하지 않는다.

- 2026-09 조사 시점 정본 지위: 소비자 7(+pinvi 표면 3)의 당시 상태·채택 순서·선행 조건의 정본(초안). §5 채택 버전 표는 T-012부터 [통합 지도](../integration-map.md)(생성물)가 정본이 되고 여기서는 링크만 남긴다. 확정 task: T-008(설계 초기판)·T-011·T-012. 라이선스 선행 상태 갱신: 2026-09-08.
- 근거: [브리프](../plan/design-brief.md) §0·D-16·D-19·D-20·D-23·D-28·D-29, `docs/survey/README.md` §2.1(기준 커밋)·§6.2(정정값), `docs/survey/commonality-matrix.md` §1.5·§3.2·§3.3·§4.1, `docs/survey/cross/licensing.md` §3.6, `docs/survey/cross/version-matrix.md` §1.1·§2.1·§3.2, `docs/survey/cross/ci-deploy.md` §1.1·§1.2, `docs/survey/cross/backend.md` §5.1.

이 문서는 [아키텍처 개요](README.md) §1의 소비자를 저장소 단위로 펼친다. gate 판정은 [채택 준비 기준](adoption-readiness.md), 이관 절차는 [consumer adoption runbook](../runbooks/consumer-adoption.md), 앱별 task는 [tasks](../tasks.md) T-4xx가 정본이다. 아래 사실은 조사 기준 커밋에 고정된 관찰이며 저장소가 바뀌어도 본문을 고치지 않고 분기 감사(T-506)에서 기준 커밋을 갱신한 절로만 확장한다.

## 관리 UI 서버 세션

Map·Geo·Weather·Transport·Concierge 관리 UI의 세션 쿠키, 로그인 실패 제한, 감사 기록,
Origin 검사, BFF 프록시는 `@kor-travel/ui`의 서버 전용 subpath로 제공한다. 앱별로 바꿀
로컬 파일과 유지할 정책은 [관리 UI 서버 세션](admin-server-session.md#이관-노트)에 있다(2026-12-17 기준 커밋은 그 절에 적었다).

## DB 백업·복원 공용 엔진(Unreleased)

| 소비자 | 대상 | 근거 |
|---|---|---|
| Manager | `db_backup.py`·`db_restore_swap.py`를 `services/_common/`에 SHA 고정 사본으로 두고 `ktdctl db-backup`을 교체, `restore-swap`·`rollback`·`resolve`·`drop-previous` 추가, `DockerExecPgTools`·명령형 hook 구현 | [설계 §9](backup-restore.md#9-채택-경로) |
| Map | 410 복원 경로를 공용 이력 표 + 읽기 전용 계획으로. 백업은 Manager가 역할 둘(`map_app`·`map_dagster`)로 | 같음 |
| Geo | 공용 instance 복원은 Manager로, standalone은 `LocalPgTools`(선택) | 같음 |
| PinVi | manifest v1·`toc` 검증·보존 정리·이력 표. 스키마 교체는 유지 | 같음 |

## 수집 파이프라인 공용 기능

Map 관리자 메뉴의 수집 파이프라인을 기준으로 메뉴 이름과 순서를
@kor-travel/ui/collection-pipeline에서 제공한다. Geo, Map, Weather,
Transport, Concierge, PinVi는 제공할 기능의 경로만 연결한다. 데이터셋,
오프라인 업로드, POI 캐시, 캐시 전파, 릴리스에 필요한 데이터와 갱신 정책은
해당 앱이 공급한다.

@kor-travel/ui/dagster-workbench에는 실행 및 서비스 제어 확인창,
데몬 하트비트, 로그 필터와 페이지 이동이 있다. 앱은 서버가 허용한 작업과
로그 및 페이지 상태를 전달한다. Docker Manager는 서비스 대상과 영향을 받는
앱을 확인하고, 서비스 로그와 컨테이너 제어를 담당한다. Python Common의
Dagster 실행 제어에는 앱별 코드 위치와 저장소를 전달한다. 각 앱 서버가
사용자 권한과 적용 범위를 검증한다.

### Dagster 운영 패턴·진단·수집 품질 승격 후보

소유자 공용화 지시(2026-12-17, "공용화 안 된 것 모두 공용화") 제안 9(Dagster 운영 패턴)·10(수집 품질 게이트). 소비자가 하나인 모듈도 이 지시로 승격한다(AGENTS §1 단일 소비자 원칙의 명시적 예외). Python Unreleased이며 소비자 교체는 각 저장소 PR이 한다(아래 "교체 대상"은 사실 기록이지 완료가 아니다).

| common 모듈 | 원천 | 교체 대상(소비자 PR 필요) |
|---|---|---|
| `dagster_catch_up` | Weather `schedule_catch_up.py` | Weather `schedule_catch_up.py` 삭제. 운영 코드의 `catch_up_schedule` 호출은 그대로 호환. 시험의 `missed_tick_gate` 직접 호출에는 `project=`가 필요하고, 가짜 run 기록에 `remote_job_origin` 또는 `kortravelcommon/project` tag가 있어야 덮은 run으로 센다(소유권). 지역 원천의 SUCCESS 기준 보충(`definitions._regional_catch_up_gate`)은 정규·보충 시각이 한 schedule이라 그대로 둔다 |
| `dagster_overlap` | Weather `overlap.py` | asset 경계 → `overlap_skip(SyncRunAlreadyActive, describe=..., on_skip=lambda e: observe_sync_overlap_skipped(e.provider, e.dataset_key))`. 외부 provider 루프의 dataset별 skip → `overlap_skip_result`·`log_overlap_skip`. Weather의 decorator 이름 `skips_live_overlap`은 common에서 표식 검사 함수 `has_overlap_skip`이다(표식 속성 이름은 같다) |
| `dagster_capacity` | Weather `capacity.py` | Weather `capacity_tags` → `CapacityClasses(CAPACITY_TAG, RESERVED_JOBS).tags`. instance 상한은 기존처럼 Manager registry·`deploy/dagster.yaml` |
| `process_slots` | Concierge `etl/process_slots.py` | whisper: `memory_units(mb, unit_mb=256) <= 4` 확인 뒤(원본의 1024MiB 거절 유지) `reserve(pool="whisper", pool_slots=1, units=4, total_units=4)` — 모델 bootstrap은 캡션과 겹치지 않는다. caption: `reserve(pool="caption", pool_slots=min(3, max(1, caption_limit)), units=memory_units(mb, unit_mb=256), total_units=4)` |
| `dagster_run_scope` 확장 | Map `dagster/run_scope.py` | Map `map_runs_filter`·`map_owned_runs_filter` → `code_location_runs_filter`·`owned_runs_filter` 위임(이름·결박 시험 유지), `MapRunScopeMismatch = CodeLocationMismatch` 별칭(`feature_operation_sensors`가 잡는다). 빈 `statuses` 목록은 이제 거절된다 |
| `dagster_compute_log_retention` | Transport `backend/app/dagster/compute_log_retention.py` | Transport 모듈을 `RetentionPolicy` + `run_cli` 위임으로 축소(Manager 등록 `module` 이름 유지). 다른 앱은 `dagster.yaml`에 상태 mount 아래 `compute_logs`(LocalComputeLogManager)를 선언하고 Manager 등록을 더한 뒤 채택(Weather는 아직 `compute_logs` 선언 없음) |
| `stall_watchdog` | Map `dagster/stall_watchdog.py`·`core/activity.py` | Map 두 모듈 → `stall_watchdog(..., label="적재 step")`·`activity`·`track_sqlalchemy_statements()` |
| `dagster_run_completion` | Map `scripts/dagster_run_completion_gate.py`·`dagster/run_heartbeat.py` | Map 스크립트 → `python -m kortravelcommon.dagster_run_completion` 인자 고정, 탐침 → `dagster_probe_job.heartbeat_probe_job("map_run_heartbeat", tags=...)`. lint 결박 시험은 탐침 이름·location을 argparse 기본값 대신 Map의 고정 실행 인자에서 읽게 고친다. 차이: tolerance env 미지원(인자), `epoch_utc` 없음, op 이름 `<job>_emit`, gate run 제외가 tag key 기준 + 탐침 job 이름 |
| `dagster_tick_watch` | Manager `services/plane_watchdog.py`(`active_instigators`·`evaluate_location_stalls`·`schedules_needing_backfill`) | Manager backend는 common 의존 금지(`test_application_stack_install.py`) → `services/_common/` SHA 고정 사본 |
| `field_completeness` | Transport `backend/app/services/field_completeness.py` | Transport는 `evaluate`·`FieldDegradation`·`Evaluation`을 common에 위임하고 SQL 측정(`measure_batch`)·`collection_runs` 저장·설정·`CompletenessReport.blocking`·고정 event·오류 코드(`DEGRADED_*`·`BLOCKED_ERROR_CODE`)·`FieldCompletenessDegradedError`는 앱에 둔다. 보고서 JSON key는 같다. 이전 상태 형식 오류는 이제 `ValueError`다 |
| `schema_drift` | Transport `backend/app/services/schema_drift.py` | Transport `run_error_message`는 `own_message_errors=OWN_MESSAGE_ERRORS`·`secrets=provider_secrets(settings)`·`sanitize=lambda t: sanitize_upstream_error(t, None)`로 위임해야 기존 `serviceKey=<redacted>` 표기가 유지된다(기본 가림은 `[REDACTED]`). `check_schema_drift`·`is_schema_drift_error`·`drift_label`·`mentions_schema_drift`는 그대로 교체 |
| `region_gate` | Concierge `backend/ktc/etl/region_gate.py` | Concierge `region_gate` 삭제·import 교체. 판정 알고리즘·별칭표는 원본과 같다 |

### 운영 콘솔 화면 동등성 — 2026-12-17(Unreleased)

Map `/ops/pipeline`·`/ops/datasets`와 PinVi `/admin/etl`·`/admin/system`이 공용 화면으로 옮길 때 잃지 않아야 할 능력과
공용 대응은 [ops console parity](ops-console-parity.md)가 정본이다. Map·PinVi 채택 PR은 배포 전 `store_patch_sql(cfg)`
migration을 먼저 넣고, 같은 문서 §4의 이관 순서를 따른다. 옛 화면·route는 공용 화면이 능력을 다 덮은 뒤에만 지운다.

### 채택 예정 — 범용 outbox(Unreleased)

| 소비자 | 대상 | 근거 |
|---|---|---|
| PinVi | `telegram_system_notification_outbox`와 drain worker를 `ops.outbox`로 교체. 운영 경보와 같은 봇이면 `share_alert_budget=True` | [outbox 설계 §6](ops-outbox.md#6-채택pinvi) |

### 작은 Python 프리미티브 — 2026-12-17(Unreleased)

`yaml_strict`·`secure_state_file`·`cron_period`(Manager 원천), `pg_partitions`·`pg_guc`(Weather 원천),
`hash_chain`·`pii_masking`(PinVi 원천)을 승격했다. 소비자 변경은 아직 없다. Manager는 backend가 common에
의존하지 않으므로 `services/_common/` SHA 고정 사본으로, Weather·PinVi는 패키지 의존으로 옮긴다.
앱별 할 일과 주의는 [이관 기준](../evidence/ops-followup/py-primitives.md)이 정본이다.

### 채택 예정 — provider 비밀값 암호화(Unreleased)

`kortravelcommon.secrets`(extra `secrets`, [AC-16](../standards/admin-console.md#3-provider-비밀값-저장))를 다음 통합 릴리스로 올린 뒤 채택한다.

| 소비자 | 할 일 |
|---|---|
| Weather | `repository.py`의 `_credential_fernet`·`read_secret_override` 복호화와 `settings.require_credential_encryption_key`를 `SecretCipher.from_value(settings.credential_encryption_key.get_secret_value() if settings.credential_encryption_key else None, required=False, env_name=credential_key_env_name("KOR_TRAVEL_WEATHER_"))`로 바꾼다 — Weather 설정은 `.env`를 대소문자 무시로 읽으므로 `from_env`(프로세스 환경만, 대소문자 구분)로 바꾸면 `.env`에만 key를 둔 개발 환경이 key 없음이 된다. 변수 이름 `KOR_TRAVEL_WEATHER_CREDENTIAL_ENCRYPTION_KEY`와 저장된 Fernet token은 그대로 읽힌다(단일 key = 목록 한 항목). key 없음 쓰기는 503 `SECRET_KEY_MISSING`으로 맞춘다(지금은 `RuntimeError`). |
| Transport | 관리 화면 provider key 쓰기를 `SecretCipher`로 암호화해 저장한다. 변수는 `<접두>CREDENTIAL_ENCRYPTION_KEY`. 저장한 값을 읽을 수 없을 때 #422가 임시로 둔 앱 고유 `error` 필드는 1.8.0 / ui 1.6.0의 `SecretStatus.error`(`SecretStatus.unreadable`, `SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED`)와 UI `SecretStatus.error`로 바꾸고 지운다. |
| Concierge | 같음. 평문 저장 경로가 있으면 `rotate` 없이 한 번 암호화해 옮기는 이관이 필요하다. |

### 반영 현황 — 2026-12-17(Unreleased — 가림 규칙 보강)

| 소비자 | 대상 | 근거 |
|---|---|---|
| PinVi | `apps/api/app/core/redaction.py`의 Telegram bot 경로·경로 밖 token, OAuth callback `code`·`state`, URL userinfo, `Authorization` 값, 비밀 query 이름 목록은 common 규칙이 덮는다. 다음 common 릴리스로 올린 뒤 `redact_secrets`·`sanitize_url`을 `kortravelcommon.ops.redaction.redact_text`·`redact_url`로 바꾼다. PinVi가 일부러 남기는 이름(`monkey`·`hotkey`·`sig_cd`·`sido_code`·`Idempotency-Key`·`cache-key`·`obj.key`)은 common도 가리지 않는다(공용 벡터로 고정). 공유 링크·저장소 path token(`/trips/{id}/shared/{token}`·`/storage/uploads/…`·`/shared/{trip}/{token}`, `%2F` 인코딩 포함)은 PinVi 고유라 `Redactor(extra_value_patterns=…)`로 더한다. 치환 문자열이 `***`에서 `[REDACTED]`로, `Authorization:` 값은 줄 끝까지로 바뀌므로 로그 검색·`test_log_redaction.py` 기대값을 함께 고친다 | [CHANGELOG Unreleased](../../CHANGELOG.md), [설계 §10](ops-console.md#10-보안가림redaction) |
| Geo | `api/log_redaction.py`의 비밀 query 이름 판정 중 끝말 `key` 규칙은 공용에 없다(비밀 아닌 `job_key` 등 보호). Geo는 `Redactor(extra_query_suffixes=["key"])`로 지금 동작을 유지한다(`token`·`secret`·`password`·`passwd`는 공용 부분 문자열 규칙이 이미 덮는다). `;` 구분 두 번째 단계는 common이 덮는다. `SecretQueryParamFilter`의 본문을 그 `Redactor`의 `redact_text`로 바꾸고 filter 설치(`install_log_redaction`)는 Geo에 남긴다. 운영 조작 UUID(`/ops/actions/<uuid>`·`idempotency-key`) 가림은 Geo 고유라 `extra_value_patterns`로 더한다(common은 `Idempotency-Key`를 가리지 않는다). `core/redaction.py`(감사 payload 키 가림·주소 해시)는 별개 기능이라 그대로 둔다 | 같음 |
| PinVi(행정 코드) | URL query의 `code`는 OAuth 인가 코드와 이름이 같아 값과 무관하게 가린다 — `?code=11110`·`&code=11` 같은 행정구역 코드도 `[REDACTED]`가 되어 로그·호출 목록에서 뜻을 잃는다. 공용 규칙은 뺄 수 없으므로(opt-out 없음) 앱이 행정 코드를 `sig_cd`·`sido_code`처럼 다른 이름으로 보내거나 경로에 둔다. URL 밖 맨 `&code=`(`region=seoul&code=11`)는 값이 1~10자리 숫자일 때만 남긴다 — 폼 본문의 숫자 일회용 인증번호(`phone=…&code=482913`)도 함께 남는다(수명이 짧아 수용) | [CHANGELOG Unreleased](../../CHANGELOG.md) |
| 가림을 쓰는 앱 전체 | Python `kor-travel-common`과 UI `@kor-travel/ui`(`redactText`)를 **함께** 올린다 — 같은 `redaction.json`을 읽으므로 한쪽만 올리면 서버·화면 가림이 갈린다. 가림 출력이 넓어졌다(`Authorization:`·`Cookie:` 값 전체, 세션 쿠키 이름, 맨 `?key=`, 중첩·`;`·`&amp;` query). 결과 문자열을 고정한 시험이 있으면 갱신한다 | 같음 |

### 반영 현황 — 2026-12-13(py 0.1.0.dev10 · ui 0.2.12)

| 소비자 | 대상 | 근거 |
|---|---|---|
| Map·PinVi·Concierge | 운영 콘솔 P1 핀을 dev10·ui 0.2.12로 올린다. 먼저 migration으로 `store_patch_sql(cfg)`를 실행한다(배포 전). 이어서 `run_allowed_actions`·`resolve_unknown`을 쓰고, 파이프라인 응답을 `Ops*` 모델로 바꾸고, 화면의 `headingLevel`을 맞춘다 | [CHANGELOG dev10 이관](../../CHANGELOG.md), [설계 §13.1](ops-console.md#131-앱-채택-체크리스트) 16~21 |
| Geo | `force-cancel`(확인 1단계)를 정상 취소 `RunAction.CANCEL`(tier 2)로 바꾸고, 강제 종료는 tier 3로 둔다(P2 채택 때) | 같음 |
| 호출 로그 사용 앱 전체 | 기록 시점이 응답 본문 끝으로 옮겨졌다. `send(stream=True)`로 받은 응답은 닫아야 기록된다. 가림 출력이 넓어졌다 | 같음 |

dev10은 dev9 다음의 운영 콘솔 후속이다. 자산과 digest는 [py 0.1.0.dev10 릴리스 기록](../evidence/releases/py-0.1.0.dev10.md), UI는 [catalog 동결 기록](../evidence/releases/ops-console-ui-0.2.12-catalog.md)에 있다.

### 반영 현황 — 2026-12-12(py 0.1.0.dev9 · ui 0.2.11)

| 소비자 | 대상 | 근거 |
|---|---|---|
| Map | 운영 콘솔 P1 채택 핀을 dev9·ui 0.2.11로 올린다. 이때 `Ops*` 이름을 치환하고, OpenAPI schema 개명과 `MapRequestLogMiddleware` 우회를 지운다 | [CHANGELOG dev9 이관](../../CHANGELOG.md) |
| PinVi | P1(#873) 핀을 dev9·ui 0.2.11로 올리고 calllog hook 우회를 지운다 | 같음 |
| Geo·Concierge·Transport·Weather | 호출 로그·가림을 쓰면 dev9로 올린다. 원장 변경 감시 task가 있으면 지운다(LiveHub가 1012로 닫는다) | 같음 |

dev9는 호출 로그 예외 격리, URL 가림 구조 유지, 원장 변경 1012, `Ops*` 계약 이름, request-log route prefix를 담는다. T-323·T-324 화면도 함께 실린다. 가림 출력과 계약 이름이 바뀌므로 Breaking이다. 서버는 자기 UI가 ui 0.2.11을 채택한 뒤에만 `dry_run` 항목을 내려 준다. 자산과 digest는 [py 0.1.0.dev9 릴리스 기록](../evidence/releases/py-0.1.0.dev9.md)에, UI는 [catalog 동결 기록](../evidence/releases/ops-console-ui-0.2.11-catalog.md)에 있다.

### 반영 현황 — 2026-12-12(py 0.1.0.dev8 · ui 0.2.10)

| 소비자 | 대상 | 근거 |
|---|---|---|
| Map | 운영 콘솔 P1 채택 예정(py 0.1.0.dev8 `ops` extra, ui 0.2.10 `ops`) | [설계 §13](ops-console.md#13-단계별-채택과-앱-채택-체크리스트) |
| PinVi | 운영 콘솔 P1 채택 예정(같은 핀) | [설계 §13](ops-console.md#13-단계별-채택과-앱-채택-체크리스트) |

dev8은 운영 콘솔 P0b(동작 멱등 저장소·로그/요청 로그·`RequestIdMiddleware`)다. heartbeat는 dev7과 같아 H1 소비자는 dev7 재핀을 유지해도 된다. 자산·digest는 [py 0.1.0.dev8 릴리스 기록](../evidence/releases/py-0.1.0.dev8.md), UI는 [catalog 동결 기록](../evidence/releases/ops-console-ui-0.2.10-catalog.md)에 있다.

### 반영 현황 — 2026-12-12(py 0.1.0.dev7)

| 소비자 | Python Common | 근거 |
|---|---|---|
| Transport | 0.1.0.dev7 채택 중(dev6에서 재핀) | [kor-travel-transport#373](https://github.com/digitie/kor-travel-transport/pull/373) |
| Weather | 0.1.0.dev7 채택 중(dev6에서 재핀) | [kor-travel-weather#350](https://github.com/digitie/kor-travel-weather/pull/350) |
| Geo | 0.1.0.dev7 채택 중(dev6에서 재핀) | [kor-travel-geo#666](https://github.com/digitie/kor-travel-geo/pull/666) |
| Map | 0.1.0.dev7 채택 중(dev6에서 재핀) | [kor-travel-map#1643](https://github.com/digitie/kor-travel-map/pull/1643) |
| PinVi | 0.1.0.dev7 채택 중(dev6에서 재핀) | [pinvi#865](https://github.com/digitie/pinvi/pull/865) |
| Concierge | 0.1.0.dev7 채택 중(dev6에서 재핀) | [kor-travel-concierge#295](https://github.com/digitie/kor-travel-concierge/pull/295) |
| 공용 Dagster 호스트 이미지(Manager vendored wheel) | 0.1.0.dev7 채택 중(dev6에서 재핀) | [kor-travel-docker-manager#687](https://github.com/digitie/kor-travel-docker-manager/pull/687) |

dev7은 heartbeat check가 앞 컨테이너 실행·앞 부팅의 파일로 새 writer를 죽이지 않게 고친 것(H1 소비자가 모두 쓴다)과 운영 콘솔 P0 공용 프리미티브(`ops` extra — Map·PinVi P1 채택 예정)다. 발행 자산과 digest는 [py 0.1.0.dev7 릴리스 기록](../evidence/releases/py-0.1.0.dev7.md)에 있다.

### 반영 현황 — 2026-12-12(py 0.1.0.dev6)

| 소비자 | Python Common | 근거 |
|---|---|---|
| Transport | 0.1.0.dev6 채택 중 | [kor-travel-transport#373](https://github.com/digitie/kor-travel-transport/pull/373) |
| Weather | 0.1.0.dev6 채택 중 | [kor-travel-weather#350](https://github.com/digitie/kor-travel-weather/pull/350) |
| Geo | 0.1.0.dev6 채택 중 | [kor-travel-geo#666](https://github.com/digitie/kor-travel-geo/pull/666) |
| Map | 0.1.0.dev6 채택 중 | [kor-travel-map#1643](https://github.com/digitie/kor-travel-map/pull/1643) |
| PinVi | 0.1.0.dev6 채택 중 | [pinvi#865](https://github.com/digitie/pinvi/pull/865) |
| Concierge | 0.1.0.dev6 채택 중 | [kor-travel-concierge#295](https://github.com/digitie/kor-travel-concierge/pull/295) |
| 공용 Dagster 호스트 이미지(Manager vendored wheel) | 0.1.0.dev6 채택 중 | [kor-travel-docker-manager#687](https://github.com/digitie/kor-travel-docker-manager/pull/687) |

dev6은 heartbeat 파일 healthcheck(`heartbeat`·`dagster_heartbeat`)다. 발행 자산과 digest는 [py 0.1.0.dev6 릴리스 기록](../evidence/releases/py-0.1.0.dev6.md)에 있다.

### 반영 현황 — 2026-12-12(py 0.1.0.dev5)

| 소비자 | Python Common | 근거 |
|---|---|---|
| Weather | 0.1.0.dev5 채택 중 | [kor-travel-weather#347](https://github.com/digitie/kor-travel-weather/pull/347) |
| Transport | 0.1.0.dev5 채택 중 | [kor-travel-transport#371](https://github.com/digitie/kor-travel-transport/pull/371) |
| Geo | 0.1.0.dev5 채택 중 | [kor-travel-geo#663](https://github.com/digitie/kor-travel-geo/pull/663) |

dev5는 Dagster run 런타임(`dagster_runtime`·`dagster_retry`·`process_role`·`prometheus_multiprocess`·`build_bytecode --source`) 소비자만 해당한다. 발행 자산과 digest는 [py 0.1.0.dev5 릴리스 기록](../evidence/releases/py-0.1.0.dev5.md)에 있다.

### 반영 현황 — 2026-12-04(py 0.1.0.dev4)

| 소비자 | Python Common | 근거 |
|---|---|---|
| Transport | 0.1.0.dev4 채택 중 | [kor-travel-transport#352](https://github.com/digitie/kor-travel-transport/pull/352) |
| Weather | 0.1.0.dev4 채택 중 | [kor-travel-weather#340](https://github.com/digitie/kor-travel-weather/pull/340) |

dev4는 `DatabaseAddressSource`(주소 갱신) 소비자만 해당한다. 발행 자산과 digest는 [py 0.1.0.dev4 릴리스 기록](../evidence/releases/py-0.1.0.dev4.md)에 있다.

### 반영 현황 — 2026-11-29

| 소비자 | Python Common | UI·tokens | 근거 |
|---|---|---|---|
| Map | 0.1.0.dev3 | ui 0.2.8·tokens 0.1.9 | [kor-travel-map#1572](https://github.com/digitie/kor-travel-map/pull/1572), 머지 `6ddb0eba2e4452a67c26467a9619ea1f314cccf3` |
| PinVi | 0.1.0.dev3 | ui 0.2.8·tokens 0.1.9 | [pinvi#817](https://github.com/digitie/pinvi/pull/817), 머지 `ca0002ba87f5c1840291d5532c1a7a186f42ea90` |
| 공용 Dagster 호스트 이미지(Manager vendored wheel) | 0.1.0.dev2 | — | Manager가 vendored wheel을 갱신하기 전까지 dev2. dev3 추가분(`dagster_ops`)은 앱 서버가 import하므로 daemon·webserver 동작에는 차이가 없다 |

발행 자산과 digest는 [py 0.1.0.dev3 릴리스 기록](../evidence/releases/py-0.1.0.dev3.md)에 있다.

## 1. 소비자 목록과 현재 상태(조사 기준 커밋, 사실)

| 약칭 | 저장소 | 기준 커밋 | 라이선스 | Admin 표면 | 프론트(설치 기준) | 백엔드 | 근거 |
|---|---|---|---|---|---|---|---|
| kta | kor-travel-airport | `2bb1111`(main); WIP `99b3f98` `codex/shadcn-ui-foundation` | GPL-3.0 원문 674행(버전 미지정) | 백업·collector-status 패널 + `/v1/admin/*`(D-20) | main: 순수 CSS 1,844행, Next 16.3.2, React 19, TS 7.0.2, ESLint 없음; WIP: Tailwind 4.3.3 + shadcn `base-nova` + base-ui 1.8 | FastAPI, RFC7807(`code`·`request_id` 없음, 스펙 422 불일치), export만·CI drift 없음, `uv.lock` CI만(Docker pip) | [kor-travel-airport §8](../survey/inventory/kor-travel-airport.md#8-공통화-후보)·[§9](../survey/inventory/kor-travel-airport.md#9-이-저장소-고유-차이주의점) §1·§3.2·§9, `vm` §6 |
| ktc | kor-travel-concierge(TripMate) | `7945305` | MIT(정렬 대상 L8) | admin | Next 16.2.7, base-ui 1.5 `base-nova` 18종(map 계보 부분집합), `--ktc-*` 125회, `@config`, maplibre-gl 6.0 | FastAPI, `/api/v1`, `{detail}`, `requirements.txt` 4벌 하한만(`mcp<2` 사고 2026-09-04), CI 없음, 라우터 단일 파일 3,759줄 | [kor-travel-concierge §8](../survey/inventory/kor-travel-concierge.md#8-공통화-후보)·[§9](../survey/inventory/kor-travel-concierge.md#9-이-저장소-고유-차이주의점), `vm` §5.2 |
| ktdm | kor-travel-docker-manager(ktdctl) | `862562d` | MIT(L8) | admin | Next 14.2.35, React 18.3.1, ESLint 8, Tailwind 4.3.1 `@theme` OKLCH, `ops-*` CSS, shadcn 미도입, Node 20 CI | FastAPI, `/api/v1`, `{detail}`, SQLite, Poetry(lock 미커밋), systemd+venv(컨테이너 아님), 포트 정본 `docs/ports.md` | [kor-travel-docker-manager §8](../survey/inventory/kor-travel-docker-manager.md#8-공통화-후보)·[§9](../survey/inventory/kor-travel-docker-manager.md#9-이-저장소-고유-차이주의점) §2·§6 |
| geo | kor-travel-geo(+kor-travel-geo-ui) | `1d9d74d` | GPL-3.0-only(O-20) | admin ui | Next 16.2.12, React 18.3.1(ADR-019), radix-ui 1.6 `radix-nova`, `@config` 잔존, Tailwind 4.3.1, openapi-typescript 7.13, Node 20 CI | FastAPI, `/v1/healthz`·`/v1/readyz`, envelope 3종(VWorld/v2/legacy), 검증 400, ruff+mypy strict+import-linter, Python lock 없음 | [kor-travel-geo §8](../survey/inventory/kor-travel-geo.md#8-공통화-후보)·[§9](../survey/inventory/kor-travel-geo.md#9-이-저장소-고유-차이주의점) §3.1·§9 |
| map | kor-travel-map(npm workspaces) | `c494e227` | GPL(25행 요약본, L9 전문 복원) | admin(UI 정본) + api + dagster | Next 16.2.12 exact, base-ui 1.6 `base-nova`(CLI 미설치), npm 12.0.1 exact + `verify-*.mjs`, Playwright 1.60 exact, e2e 30·vitest 42 | FastAPI 원형(`ProblemDetail`·`{data,meta}`·profile export `--check`), `starlette<1.0`·`alembic<1.20`, Python lock 없음 | [kor-travel-map §8](../survey/inventory/kor-travel-map.md#8-공통화-후보)·[§9](../survey/inventory/kor-travel-map.md#9-이-저장소-고유-차이주의점) §9, `oa` §3 |
| wx | kor-travel-weather | `6003da9` | GPL-3.0 | admin | Tailwind 없음, 2,495행 CSS(map 값 복사, hue navy, map 어휘 294회, `--rail` 17rem), Next 15.5.24, Vitest 3.2, Node 20 CI, react-query 선언만 | FastAPI, `Problem` 동형, `/health`·`/version`, `uv.lock` CI·Docker `--locked`, `python-airkorea-api` 벤더링 | [kor-travel-weather §8](../survey/inventory/kor-travel-weather.md#8-공통화-후보)·[§9](../survey/inventory/kor-travel-weather.md#9-이-저장소-고유-차이주의점) §3.1·§8·§9.1 |
| pinvi | PinVi(apps/web·mobile·api·etl) | `9af25e5`(shallow clone) | 루트 `LICENSE` 없음(README "비공개" vs AGENTS "공개", `apps/api` MIT) → L6 | admin(web) | admin: KTM 이식 28 primitive + base-ui 1.8 overlay만, `--color-admin-*`, `@config` v3 preset, webpack 강제(ADR-066), `AdminTable` 어댑터 35~36쪽, e2e 56·vitest 27 | FastAPI, `{error:{}}`, argon2id+JWT(10분)+RBAC, `uv.lock` 미소비(`pip install -e`), etl `python-kasi-api@main` | [pinvi §8](../survey/inventory/pinvi.md#8-공통화-후보)·[§9](../survey/inventory/pinvi.md#9-이-저장소-고유-차이주의점) §3.1·§3.2, `lic` §3.6 |

## 2. 채택 순서(D-16)

| 배포 단위 | 1차 | 2차 | 3차 | common 선행 |
|---|---|---|---|---|
| tokens | map(T-410)·weather(T-461, `tokens.css` 교체 + shim) | pinvi admin(T-421, L6 완료 조건)·airport(T-431, WIP 병합 후) | geo(T-441)·concierge(T-453)·ktdm(T-472) | T-109 `tokens-v0.1.0` |
| ui | map(T-411·T-412)·pinvi admin(T-422, L6); L6가 T-2xx 착수까지 미결이면 airport 소형 부품(Alert·StatStrip·SectionCard·EmptyState, T-432; Button은 0.2 별도 검증) | geo(T-444, React 19 후) | concierge(T-454, L8)·ktdm(T-473, L8; StatStrip·AppErrorPanel·SectionCard 부분) | T-212 `ui-v0.1.0`·T-213 `ui-v0.2.0` |
| py | map-api(T-480)·weather-api(T-481)·airport(T-482) | geo(T-483) | pinvi(T-484)·concierge(T-485, L8)·ktdm(T-486, L8; breaking 묶음) | T-310 `py-v0.1.0`·T-311 `py-v0.2.0` |
| 규칙 문서·`tokens.json` 의미 이름 | 전 소비자 즉시(코드 링크 없음; ktc·ktdm은 외부 L8 evidence 전 이것까지만) | — | — | Phase 0 |
| CI 재사용 워크플로·매니페스트 | 7 저장소 T-403(Node 22·SHA 핀·`check_versions` report·매니페스트 커밋) | 만들지 않음([ci-deploy](../standards/ci-deploy.md) §3.4) | `policy-check`와 `gate`([절차](../runbooks/ci-gate.md)) | T-010·T-011·T-309·T-401 |

## 3. 소비자별 선행 조건

| 소비자 | 외부 선행(사용자·타 저장소) | 앱 자체 선행(Phase 4) | common 선행 | 현재 판정 |
|---|---|---|---|---|
| kta | WIP `codex/shadcn-ui-foundation` 병합(O-9, T-430; 값 16/10·alpha line 유지, `cn`→clsx+tailwind-merge, shadcn/postcss devDependencies); L11 `license` 필드 | TS 7.0.2 예외 등록(O-6)·ESLint 도입 판정·`engines`·절대 링크 상대화(T-433); Docker `uv sync --locked`(T-482); AdminPageHeader·셸 소비는 T-035 라우트 분리 후(O-9) | T-109·T-212·T-310 | tokens 대기(WIP 병합 후) |
| ktc | L8 GPL 정렬(O-2, T-021) | `pyproject.toml`·`uv.lock`(`mcp<2` blocked)·ruff/mypy baseline(T-450); CI 신설 + production `frontend/Dockerfile`(T-451); hex fallback·`@config` 제거·`--ktc-*`→`--kt-*` 오버라이드(T-453) | T-401·T-305·T-109·T-213 | 규칙 참조만(외부 L8 evidence 전) |
| ktdm | L8(O-2); 포트 `-latest`·sibling 등록 질의(T-014, O-24) | Next 16·React 19·ESLint 9·Node 22 별도 PR(T-470, 재포맷 금지); Poetry→`uv.lock`(T-471) | T-305·T-109·T-213·T-307 | 규칙 참조만(T-021 license-only evidence 전) |
| geo | React 19 승인(O-25, ADR-019 갱신, T-443); `-only` 재선언 여부(O-20) | Node 22 CI·`uv.lock`·pre-commit rev 정렬(T-440); `@config` 실효값 빌드 검증 → `@theme` 단일화(T-441) | T-109·T-213·T-308 | tokens 가능(T-109 후, React 19와 독립) |
| map | 없음(L9 LICENSE 전문 복원·`license` 필드는 T-410 채택 PR 동반) | Next 16.3·base-ui 1.8·Playwright 1.63 상향 별도 PR(T-413); OpenAPI 산출물 변경 시 pinvi·ktdm sha256 pin 갱신 PR 동반(T-480) | T-109·T-212·T-213·T-310 | 1차 대상 |
| wx | 없음 | Next 16·Vitest 4·Node 22·`moduleResolution: bundler`·CI vitest/mypy 추가(T-460); Python 3.11/3.12/3.13 정합·airkorea 스냅샷 정본(L15, T-481) | T-109·T-102(shim)·T-213·T-310 | 1차 대상(`tokens.css` 교체는 Next 버전과 독립) |
| pinvi | L6 라이선스 결정 완료·외부 반영(O-1, T-020·T-420); admin 44px 예외 2쪽(O-21); mobile Tailwind 3(O-8) | `uv.lock` CI·Docker 소비·etl `@main` 제거·export 파이프라인(T-484) | T-109·T-213·T-310 | 규칙 참조만(T-420 LICENSE evidence 전); evidence 후 tokens·ui 1차 |

## 4. pinvi 세 표면(D-29)

| 표면 | 코드 소비 | 규칙 소비 | 비고 |
|---|---|---|---|
| admin(`apps/web` `[data-pv-surface='admin']`) | tokens: 스코프 안에서만 `--color-admin-*`→`--kt-*` 매핑 + `base.scoped.css`; ui v0.1/v0.2: `AdminTable` 어댑터 유지(`manualSorting=false` 명시)·`cn` 재수출·webpack 빌드 | admin 장 전부 | 44px 2쪽 영구 예외(O-21), 사용자 표면 무변경 e2e가 gate |
| 사용자 웹 | 없음 | consumer 프로필 규칙(8/14/20/32·44px·16px·하단 탭바·안전영역)·`tokens.json` 의미 이름 | 값·밀도는 pinvi 소유, 사용자 preset 유지 |
| 모바일(Expo, NativeWind 4) | `tailwind-preset.cjs` 생성물(O-8 승인 후) | consumer 프로필(48px) | Tailwind 3.4.19·RN 정확 핀 예외는 O-8 사용자 승인 전 `exceptions` 미등록(지시 (1) 축소이므로 "사용자 승인 대기") |

## 5. 채택 버전 표

정본은 T-012 이후 [통합 지도](../integration-map.md)다. 초기값은 모든 셀 "미채택"이며, 소비자 매니페스트(`kor-travel-common.lock.json`, T-011)가 커밋되면 `tools/collect_manifests.py`가 갱신한다. 여기서는 복제하지 않는다.

## 6. 공유 라이브러리와 범위 밖(D-23)

- `maplibre-vworld-react`(`95b49d3`)·`maplibre-vworld-js`(`2a13ce0`)·`digitie/python-*-api` 13종·`python-kraddr-base`는 common 범위 밖이며 의존만 한다. `versions.json` `providers` 절은 보고만 하고 정렬 주체는 각 저장소다(O-16).
- 사실로 확인된 불일치: `python-kma-api` map `a75d1e1` vs weather `0868b76`; `python-kasi-api` airport `51c39c1` vs pinvi etl `@main`; `python-airkorea-api` weather 저장소 내 path vs map SHA; `vworld-style.ts` map·weather 중복(`be` §5.1, `vm` §2.7). 정리 요청 문서는 T-505(`maplibre-vworld-react` npm 게시·`license` 필드, 마커 팔레트 P-01~16 hex 정본 포함).
- 인증 서버·사용자/세션 저장소·운영 비밀·앱별 역할/접근 정책과 앱 도메인은 소비자 소유다. 공용 로그인 위젯과 저장소·키를 주입받는 인증 프리미티브는 common이 제공한다([ADR-015](../adr/015-common-shared-systems-scope.md)).

## 7. 회수 측정(D-28)

분기마다 `docs/reports/adoption-YYYY-QN.md`에 원본 수정 시간·타 앱 반영 시간·검증 시간·회귀 수·로컬 복사본 수 + drift·`EXEMPT`·`enforce` 전환 수를 기록한다(첫 회 T-503). 순절감 ≤0이 2분기 이어지면 범위를 축소하고, npm 소비자 우회 패치가 2회 이상이면 배포 방식을 재검토한다.

## 8. 저장소 공용 도구 채택 대상(2026-12-17)

절차·설정 키는 [저장소 공용 도구](../runbooks/repo-tooling.md)가 정본이다. 아래는 각 저장소 origin/main에서 확인한 대체 대상이다.

| 저장소 | 문서 조각 | 운영 정보 가림 | common 사본 |
|---|---|---|---|
| map | `scripts/assemble_fragments.py`·`check_fragment_policy.py` + unit 시험 → `fragments-check.yml`([map.toml](../../templates/fragments/map.toml)) | `scripts/check_prod_redaction.py` → `redaction-check.yml` + 저장소 정책 파일 | 없음 |
| pinvi | 같은 두 스크립트 + `scripts/tests/` → [pinvi.toml](../../templates/fragments/pinvi.toml) | 없음 | 없음 |
| transport | 같은 두 스크립트 → [transport.toml](../../templates/fragments/transport.toml) | 없음 | `scripts/_common/` 2개 → [transport.json](../../templates/vendored/transport.json) |
| wx | 같은 두 스크립트 → [weather.toml](../../templates/fragments/weather.toml) | 없음 | `scripts/_common/build_inputs.py` → [weather.json](../../templates/vendored/weather.json) |
| geo | 같은 두 스크립트 → [geo.toml](../../templates/fragments/geo.toml) | 없음 | 없음 |
| ktdm | 같은 두 스크립트 → [docker-manager.toml](../../templates/fragments/docker-manager.toml) | 없음 | `backend/.../services/_common/` 2개 → [docker-manager.json](../../templates/vendored/docker-manager.json) |
| ktc | `scripts/assemble_fragments.py` + 시험 → [concierge.toml](../../templates/fragments/concierge.toml) | 없음 | 없음 |

Map 고유였던 원장·migration 검사도 일반화했다: `scripts/task_ledger_lint.py`·`check_task_ledger_deletions.py`·`archive_task_ledger_section.py` → `task-ledger-check.yml`([map.toml](../../templates/task-ledger/map.toml)), `tests/lint/test_migration_revision_ids_fit_the_version_column.py`·`test_alembic_path_literals.py` → `alembic-check.yml`([map.toml](../../templates/alembic-lint/map.toml)), `scripts/check_journal_update.py` → `tools/check_journal_update.py` pre-commit. 다른 저장소의 채택 여부는 ID 형식·alembic 사용을 실측한 뒤 각 이관 task에서 정한다.

## 9. 공용화 2차 후속 채택(Python 1.8.0, 2026-12-18)

| 소비자 | 할 일 |
|---|---|
| Geo | `infra/concurrency.cross_process_lock(shared=True)`의 자체 공유 잠금을 `pg_advisory.exclusive(engine, key, shared=True)`로 바꾼다(키 정수 같음). access log 가림 시험의 TAB 꼬리 strict xfail을 푼다. |
| PinVi | `app/core/redaction.py` 잔여 규칙 중 common이 덮게 된 것(따옴표 `sig`/`key` 값·16자 이상 불투명 맨 `key=`, percent-encoding된 중첩 이름, id 6~12자리 `AA` Telegram token)을 걷어낸다. 이미 대역으로 가린 접근 기록 IP(`203.0.113.0`)를 다시 가리지 않는 PinVi 처리(`is_masked_address`)는 남긴다 — common은 맨 `x.y.z.0`이 실제 host일 수 있어 대역 표기(`/24`)만 남긴다. 남는 것: 대문자만 있는 비-`AA` Telegram 꼴, `password=p)…`의 `)` 꼬리. JSON 한 줄을 값 단위로 다시 쓰는 경로는 남겨도 된다(따옴표는 이제 보존된다). |
| Manager | `services/secret_scrub.py`를 `kortravelcommon.secret_scrub.SecretScrubber`(사본) + 앱 key 조각(`PLANNER_KEY`·`BROWSER_KEY`)·파생 토큰 `extra_values`로 바꿀 수 있다. 수집 경보 Telegram은 `TelegramAlerter.send_text`(DB 없음)를 쓸 수 있다. `yaml_strict` 사본을 새 SHA로 갱신하면 파일 객체 시험 제외를 푼다. 조각 도구 채택 시 필수 검사 이름을 확인한다([채택 절차](../runbooks/repo-tooling.md#2-문서-조각--toolsfragmentspy)). |
| Concierge | `ops_dagster` 목록 cursor의 2048 자체 검사를 `CursorCodec(max_lengths={…})`·`codec.max_length(kind)`로 바꾼다. `db_retry.is_transient_database_error`는 그대로 `pg_verdict`를 쓴다(53300이 일시로 바뀐다). |
| Transport·Weather | 고아 run 정산은 Python 1.8.0으로 올리면 heartbeat reaper와 recovery sensor가 같은 run을 한 번만 닫는다([결정](dagster-orphan-runs.md)). task 원장 채택은 [transport](../../templates/task-ledger/transport.toml)·[weather](../../templates/task-ledger/weather.toml) 템플릿으로 한다. |
| 모두 | 가림 출력이 바뀐다 — 따옴표 값은 `"[REDACTED]"`로 따옴표를 남긴다. 기대값을 고정한 시험을 갱신한다. |

## 10. 지도 표시 불가 오버레이 채택(ui 1.6.0, 2단계)

common ui 1.6.0의 `MapStatusOverlay`·`mapStatusFallback`(`@kor-travel/ui/map-engine`)을 각 앱 지도에 연결한다. 엔진 쪽 `errorFallback`·`loadTimeoutMs`는 `vworld-map-web` 1.1.0([maplibre-vworld-react #35](https://github.com/digitie/maplibre-vworld-react/pull/35))부터 있으므로 **먼저 각 앱의 `vworld-map-web` 고정을 1.1.0 이상으로 올리고**(core도 1.1.0), 같은 PR에서 ui 1.6.0으로 올린다. 사용법은 [VWorld 지도 엔진 연결부](vworld-map-engine.md#지도를-표시할-수-없을-때--errorfallbackvworld-map-web-110-이상).

```tsx
<VWorldMapView apiKey={apiKey} loadTimeoutMs={15_000}
  loadingSkeleton={<MapStatusOverlay state="loading" />}
  errorFallback={mapStatusFallback} />
```

| 소비자 | 연결할 지도 | 걷어낼 수 있는 것 |
|---|---|---|
| Map admin | `vworld-map-view.tsx`를 쓰는 지도 화면 전부 | 자체 `fallback`·로딩 표시. 키 없는 배경을 쓰는 화면에는 `missing-api-key`가 오지 않는다 |
| PinVi web | `apps/web`의 탐색·여행 지도(`TripMapView` 등). `apps/mobile`은 RN 엔진이라 대상 밖 | 자체 지도 실패 표시 |
| Transport admin | `transport-map.tsx` | 자체 실패·로딩 표시 |
| Weather admin | `weather-map.tsx`·`vworld-map-view.tsx` | 자체 실패·로딩 표시(타일 복구 판정 `MapTileNotice`는 그대로) |
| Geo UI | `CoordinateMap` | 자체 실패 표시. 키 확인 중·미설정 안내는 `MapEngineState`로 남긴다 |
| Concierge | `VWorldMap.tsx` | `MapLoadingSkeleton`·`MapFallback`·`MapRetryButton`, `errorFallback`으로 옮긴 뒤 `MapWebGLGuard` |

- 로딩 판은 `slowAfterMs`(기본 20초) 뒤 지연 안내를 보인다. 엔진 `loadTimeoutMs`는 스타일까지만 재므로 타일 정지는 이 안내가 맡는다 — 자체 지연 안내를 걷어낼 때 `onRetry`(지도 재마운트)를 넘긴다.
- 기록이 필요하면 `createMapStatusFallback({ onFailure })`로 바꾼다. 키가 URL **경로**에 있어 `redactText`로는 가려지지 않으므로 알려진 키 값을 바꾸고 URL을 걷어낸 뒤 남기거나 `code`만 남긴다. 앱 e2e가 옛 문구·선택자를 보면 `data-slot="map-status-overlay"`·`data-code`로 바꾼다.
- `createMapStatusFallback(...)`은 지도를 감싼 client component에서 호출한다(Server Component에서 만든 함수는 넘기지 못한다).
- 검증 범위: common 단위 시험만 실행했다. 실제 WebGL 브라우저·앱 e2e는 각 채택 PR에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 11. 앱 전용 메뉴 그룹 이름(ui 1.6.1, 2단계)

ui 1.6.1부터 `opsMenuGroups()`의 앱 전용 링크 그룹(id `ops-extensions`) 기본 이름이 설계 용어 "앱 확장 칸"에서 `운영 도구`로 바뀐다. 각 앱은 2단계 채택 때 자기 화면 성격에 맞는 이름을 `extensionsLabel`로 넘길 수 있다. 그룹 id·순서·빈 그룹 생략은 그대로다([AC-2](../standards/admin-console.md)).

```ts
opsMenuGroups({ capabilities, routes, extensions, extensionsLabel: "지도 데이터" });
```

| 소비자 | 할 일 |
|---|---|
| Map·PinVi·Transport·Geo·Weather·Concierge | 가능하면(SHOULD) 화면 성격에 맞는 `extensionsLabel`을 넘긴다(넘기지 않으면 `운영 도구`). 다른 그룹 이름과 겹치면 `buildAdminMenu`가 개발·시험에서 던진다(운영 빌드는 `console.error` 한 번과 함께 그룹 id를 덧붙여 그린다). 메뉴 라벨 `앱 확장 칸`을 기대하는 단위 시험·e2e 선택자를 고친다. 그룹을 찾을 때는 라벨 대신 id `ops-extensions`를 쓴다. |

## 12. identity 응답 형식 오류 fail-closed 채택(UI 1.6.1 후보)

`/v1/admin/me`에 `roles`가 없거나 틀리면 셸 전체가 깨지던 것을([AC-17](../standards/admin-console.md)) common UI가 막는다. `adminIdentityRoles`·`AdminIdentity`·`opsMenuGroups`·`OpsNavigation`·`useOpsRoleSession`·`opsCapabilitiesKey`는 이제 배열이 아닌 값에도 던지지 않으므로 올리기만 해도 크래시는 사라진다. `adminIdentityRoles`는 앞뒤 공백이 있는 역할 이름을 더는 고쳐 표시하지 않는다(정상 응답에는 영향 없음). 다만 권한 판단을 공용 parser로 옮기고 안내를 붙이는 일은 앱이 한다([사용법](shared-admin-settings.md#3-관리자-rail계정메뉴ui)).

| 소비자 | 할 일 |
|---|---|
| Map admin | `admin-shell.tsx`의 로딩 중 `[ADMIN_ROLE]` 표시를 없애고 봉투를 벗긴 `useAdminRoles(me.data?.data, {pending: me.isPending})` + `AdminRolesNotice`로 바꾼다(`me.data`를 그대로 넘기면 모든 응답이 형식 오류가 된다). `settings-client.tsx`의 `identity.data.data.roles.includes("admin")`을 `hasAdminRole(roles, "admin")`으로 바꾼다(이 줄이 `roles` 없는 응답에서 던졌다). mocked e2e에 `roles` 없는 `/v1/admin/me` 경우를 더한다. |
| PinVi·Geo·Weather·Transport·Concierge·Manager | identity 응답에서 역할을 직접 읽는 곳(메뉴 필터·쓰기 버튼·설정 `canEdit`)을 `useAdminRoles`/`parseAdminRoles` + `hasAdminRole`로 바꾸고, 앱 고유 역할은 `implies` 키까지 모두 `appRoles`로 넘긴다(예: PinVi `cpo`, Geo `source_file_*`). 응답 본문을 `hasAdminRole`에 그대로 넘기면 권한 없음이다. 응답 대기 중 관리자 표시를 쓰는 앱은 걷어낸다. |
| 모두(서버) | identity 응답 모델의 `roles`를 필수 필드로 둔다(없으면 응답 직렬화 단계에서 실패하게). 형식 오류 `onIssue`를 앱 지표로 보낸다. |

- 검증 범위: common 단위 시험만 실행했다. 앱 e2e는 각 채택 PR에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 13. 백업 이력 표로 앱 목록 대체(UI 1.6.1 후보)

`BackupHistoryTable`의 열 순서(`columns`)·표준 선택 열·앱 전용 열(`extraColumns`)·행 선택으로 각 앱의 지역 백업 목록 표를 지운다([설계 §8.1](backup-restore.md#81-앱-목록을-대체하는-열-구성ui-161-후보)). 조사 기준(2026-12-18, 모두 `origin/main`): Geo `kor-travel-geo-ui/components/admin/BackupsPanel.tsx`(PR #705 `claude/commonize-phase2`는 이 열들 때문에 채택을 미뤘다), PinVi `apps/web/app/(admin)/admin/backup/page.tsx`, Map `packages/kor-travel-map-admin/frontend/src/app/admin/backups/backups-client.tsx`, Manager `frontend/src/components/BackupHistoryPanel.tsx`. 이 저장소들의 현재 표는 아무도 `BackupHistoryTable`을 쓰지 않는다.

| 소비자 | 지금 열(표시 순서) | 표준 열로 | `extraColumns`로 | 그 밖의 연결 |
|---|---|---|---|---|
| Geo | file·state·백업 시점 토큰·profile·size·retention·expires·인벤토리·action | `name`(`display_name ?? artifact_id`)·`state`(`creating`·`available`·`failed`·`deleted`·`expired` — 지금처럼 영어 그대로 보이려면 `stateLabels`에 같은 값과 `StatusBadge` tone)·`profile`(`manifest.backup.profile`을 문자열로 좁혀서, 표기는 값 그대로)·`size`(`sizeBase={1000}`)·`retention`(`retention_class ?? "default"`, e2e가 `scheduled`를 찾으므로 `retentionLabels={{ default: "default", scheduled: "scheduled", pinned: "pinned" }}`)·`expires_at`(`formatDate={(iso) => iso.slice(0, 10)}`)·`inventory`(`{ ok: source_inventory_ok }`, 대조 객체가 있으면 `total`·`present`·`missing`) | `token`(`version_token`, 칸은 `shortHash(v, 16)`, `className="font-mono text-xs"`, 정렬 없음) | `role`은 고정값(`"geo"`, 열은 보이지 않음). `pinned`은 넣지 않는다(보존 열과 상태 열에 `고정`이 두 번 보인다). `columns={["name","state","token","profile","size","retention","expires_at","inventory"]}`, `headerLabels={{ name: "file", state: "state", profile: "profile", size: "size", retention: "retention", expires_at: "expires", actions: "action" }}`(인벤토리는 기본 머리글 그대로), `placeholder="-"`, `caption="백업 artifact 목록"`, `sortable`. 동작(manifest 보기·다운로드·삭제)은 `renderActions`. 파일명 검색 칸(`목록 검색`)과 `n / total` 개수는 지금 Geo `VirtualTable`이 그리므로 앱이 같은 이름표로 다시 만들고 거른 목록을 `items`로 넘긴다(e2e·단위 시험이 그 이름표를 찾는다). 엔진 채택(directory 형식·manifest v2)과 무관하게 표만 먼저 옮길 수 있다 |
| PinVi | 파일·생성·크기·상태·sha256·restore | `created_at`(`formatTime`=서울 `dateStyle: medium, timeStyle: short`)·`size`(`formatSize`로 지금 표기 B·KB·MB·GB 소수 한 자리 유지)·`state`(`available`·`verified`, 필터가 영어 값을 보이므로 `stateLabels`에 같은 값)·`sha256` | `filename`(칸 안 `<span data-testid="admin-backup-filename">`, `sortValue`=파일 이름 — e2e가 이 testid를 여러 번 찾으므로 표준 `name` 대신 extra 열) | `role`은 고정값(`"pinvi"`, 열은 보이지 않음), `backup_id`=`snapshot_id`. `columns={["filename","created_at","size","state","sha256"]}`, `headerLabels={{ created_at: "생성", sha256: "sha256", actions: "restore" }}`, `placeholder="없음"`, `getRowTestId={(s) => "admin-backup-row-" + s.filename}`, `containerTestId="admin-table-scroll"`, `sortButtonTestId={(k) => "admin-table-sort-" + (k === "state" ? "status" : k)}`, `sortable`(처음 정렬이 생성 시각 내림차순 — 서버가 `created_at` 내림차순으로 준다고 보고 미확인, 만든 직후 앞에 넣는 행은 어느 쪽이든 맨 위), 검색·상태 필터는 앱이 거른 `items`, 빈 문구는 거른 결과에 따라 `emptyText`. restore 버튼은 `renderActions` |
| Map | 백업 ID·생성·상태·크기 | `backup_id`·`created_at`(`created_at_utc`)·`state`(`manifest_status` `ok`·`missing`·`invalid`, mock `complete` — 기본 표기가 없으므로 `stateLabels`가 **필수**: 문구는 지금 `adminStatusLabel` 값, tone은 `OpsTone`을 옮겨 적는다 — `success`→`ok`, `warning`→`warn`, `destructive`→`error`, `info`·`neutral`은 그대로)·`size`(`byte_size`, 지금 정수 B·KB·MB 표기는 `formatSize`) | 없음 | `role`은 고정값(행에 역할이 없다 — artifact 하나에 `databases` 여러 개, 열은 보이지 않음). `columns={["backup_id","created_at","state","size"]}`, `headerLabels={{ created_at: "생성" }}`, `sortable`(지금 생성·상태·크기 정렬; 백업 ID도 정렬 가능해진다), 상세 rail은 `onRowClick`·`isRowActive`(첫 행 기본 선택은 앱 상태). `getRowLabel`을 주면 행 이름을 덮어쓰므로 `backup_id`를 넣는다(e2e `admin-ops.spec.ts`가 `getByRole("row", { name: /<backup_id 앞 12자>/ })`로 찾는다). 백업 ID는 줄이지 않고 다 보인다(지금 `shortId(…, 20)`). Manager가 역할 둘(`map_app`·`map_dagster`)로 백업하게 되면 `role` 열을 더한다 |
| Manager | 생성 시각·역할·크기·alembic·SHA-256·파일명 | `created_at`(`created_at_unix` → ISO, `formatTime={(iso) => formatKst(iso) ?? "—"}`)·`role`·`size`(`formatSize`로 지금 `formatBytes` 감싸기)·`revision`(`alembic_head`)·`sha256`·`name`(`backup_filename`) | 없음 | 읽은 행은 엔진 상태가 없으므로 `state: "recorded"` + `stateLabels={{ recorded: { label: "기록됨", tone: "neutral" } }}`(복원 가능 여부를 알지 못하므로 `사용 가능`으로 보이지 않는다). 읽을 수 없는 항목은 `role: ""`(`—`)·`backup_id`=`filename`·`state: "unreadable"`·`reason` — 상태 열에 배지와 코드로 보인다(지금은 행 전체 `role="alert"` 문구 — 알림이 사라지는 것이 보이는 변화, 필요하면 표 위에 앱이 요약 알림). `columns={["created_at","role","size","revision","sha256","name","state"]}`, `headerLabels={{ revision: "alembic", name: "파일명" }}`, `caption="백업 이력"`(e2e `getByRole("table", { name: "백업 이력" })`), `loadingText="백업 이력을 불러오는 중입니다."`, `emptyText="저장된 백업이 없습니다."`, 역할 필터는 `items`, 신선도는 `freshnessItems`(전체 질의)·`expectedIntervalHours`(백엔드 `roles`에 있는 역할로 줄여서)·`freshnessDisplay="all"`. 순서는 `sortable` 없이 서버 순서 그대로 |
| Transport | 목록 화면 없음(ADR-012로 백업 UI 제거, `/backup` 404 시험) | — | — | 대상 아님. API `BackupFile{filename,size_bytes,created_at}`만 있다 |
| Weather·Concierge | 백업 UI·API 없음(공용 instance 백업은 Manager) | — | — | 대상 아님 |

- 남는 표시 차이(의도, 채택 PR에서 시험 기대값을 고친다): sha256은 앞 12자에 `…`를 붙이지 않고 전체 값을 화면 낭독기 전용으로 둔다(Manager·PinVi). 기본 크기 표기는 2진 `KiB`·소수 한 자리·천 단위 쉼표 — PinVi·Manager(`KB` 이름의 1024 단위)와 Map(정수)은 지금 표기를 지키려면 `formatSize`를 준다. 첫 정렬 방향은 생성 시각·크기가 내림차순이고 나머지는 오름차순이다. 상태는 보이는 이름으로 정렬한다. 값 없는 칸은 방향과 무관하게 끝에 온다. Manager 신선도 문구는 `역할: 마지막 백업 N시간 전`이고 오래된 역할은 경고색(지금 빨강)이며, 표 위에 놓여 거른 목록을 읽는 중·실패면 숨는다. Geo·Map의 빈 칸 안내 설명(두 번째 줄)은 없다 — `emptyText` 한 줄.
- 앱 행 형식은 `T = BackupHistoryRow & { raw: 원본 }`처럼 원본을 실어 `renderActions`·`onRowClick`이 원본을 받게 한다. `columns`·`extraColumns`는 컴포넌트 밖 상수나 `useMemo`로 둔다(렌더마다 새 배열이면 정렬을 다시 계산한다).
- 검증 범위: common 단위 시험만 실행했다. 앱 e2e는 각 채택 PR에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 14. 실패 원인 라벨·수집 정지 판정 채택(Python 1.8.1 후보)

`kortravelcommon.failure_cause`(닫힌 어휘의 원인 라벨)와 `kortravelcommon.sync_freshness`(수집 정지·신선도 판정)를 더했다. 해시 서명(`ops.signature`)은 그대로다. 설계·어휘·앱별 대응은 [실패 원인 라벨과 수집 정지·신선도 판정](failure-cause-labels.md)이 정본이다.

| 소비자 | 할 일 |
|---|---|
| Weather | `sync_failure.py`·`sync_freshness.py`를 지운다 — 함수별 대응과 절차는 [§7](failure-cause-labels.md#7-weather-이관정확한-대응). 권장 판정기(krex 클래스·`UpstreamBlocked`·`DustPageEmpty` 선언)와 옛 행 해석(`legacy_prefix`)은 [§7.1·7.2](failure-cause-labels.md#71-weather-판정기권장-선언). 같은 배포에서 경보 `KorTravelWeatherProviderSchemaDrift`의 `cause=~".*SchemaDriftError.*"`를 `cause="schema_drift"`로 바꾼다. `ktw_sync_failing`의 cause 값이 한 번 바뀌어 실패 중인 pair는 한 번 다시 울린다. |
| Map·Transport·Geo·Concierge | 원인 이름을 metric label·저장 태그로 쓰는 곳(Geo `ktg_api_db_errors_total{error_type}`, Transport `database_failure_reason`, Concierge `ktc_geocode_provider_errors{kind}`·`classify_error`)은 `CauseLabeler`(+ `sqlstate_labels`·`type_labels`)로 옮길 수 있다(MAY). 데이터셋 신선도는 `freshness_state`로 옮길 수 있다 — Transport `failing_after_failures=1`, Geo 백업 `failing_after_failures=2`·`sla_seconds=2×간격`, Map은 `stale`을 자기 계약 `overdue`로 옮겨 적는다. 남는 것과 이유는 [§6](failure-cause-labels.md#6-앱별-대체-가능성2026-12-18-조사). |
| Manager | 정지 임계 식을 `StallPolicy`·`ScheduledDataset.from_cron(gap="min")`으로 바꿀 수 있다(값 같음). tick 기반 판정 자체는 그대로다. |

- 검증 범위: common 단위·속성 시험과 Weather 원래 코드를 oracle로 둔 대응 시험만 실행했다. 앱 채택 PR의 시험·경보 규칙 확인은 각 앱에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 15. URL 비밀번호 가림 보강 채택(Python 1.8.2 후보)

`secret_scrub.redact_url_password`가 scheme 앞에 글자가 붙은 URL(`${DB_URL:-postgres://u:<pw>@h}`·`-dpostgresql://…`·`1postgres://…`·32자 넘는 scheme 꼴 줄)의 비밀번호도 가린다. 출력 모양은 1.8.x와 같다(비밀번호 구간만 치환).

| 소비자 | 할 일 |
|---|---|
| Manager | `services/_common/secret_scrub.py` 사본을 이 버전으로 갱신하고(Origin·Modified 머리 갱신), `services/secret_scrub.py`의 보조 규칙 `_LEGACY_URL_USERINFO`·`_redact_legacy_url_password`·`_ManagerScrubber`를 지운다(`redact_value_credentials`는 `redact_url_password`만 부른다). 회귀 시험 `test_url_password_is_redacted_even_when_glued_to_the_scheme`는 그대로 통과해야 한다. 차이: 예전 보조 규칙은 비밀번호에 `#`·`@`가 있으면 그 앞까지만 가렸고 common은 authority 안 마지막 `@`까지 가린다(더 넓다). |
| 그 밖 | `ops.redaction`·UI `redactText` 출력은 바뀌지 않는다. |

- 검증 범위: common 단위 시험(Python secret_scrub·공용 가림 벡터, UI 벡터)만 실행했다. Manager 채택 시험은 Manager PR에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 16. 결과 캐시 적재 SQL 귀속 채택(Python 1.8.2 후보)

`web.result_cache.ResultCache`의 합쳐진 적재가 쓴 SQL·pool 계수를 적재를 맡은 요청 하나에 넘기고, 합쳐진 나머지 요청에는 `cache_waits`·`cache_wait_seconds`(기다린 시간)만 남긴다. 계수 문맥은 Starlette 없는 `web.timing_context`로 옮겼고 `web.timing`이 같은 객체를 다시 내보낸다. 규칙은 [웹 계층 채택 §3](../runbooks/web-layer-adoption.md#3-조건부-응답-직렬화-offload-요청-관측-결과-캐시-warmup).

| 소비자 | 할 일 |
|---|---|
| Geo | (1) `infra/result_cache.py`의 `DETACHED_LOAD_COUNTER = "result_cache_load"`와 `_record` 안의 지연 import `from kortravelcommon.web.timing import count`·`count(DETACHED_LOAD_COUNTER)`를 지운다(`_record`는 지표만 남는다). (2) `api/app.py` `_record_slow_request_sample`의 `if timing.counters.get(DETACHED_LOAD_COUNTER): cost["result_cache_load"] = 1`을 `cost["cache_loads"] = timing.cache_loads`·`cost["cache_load_ms"] = round(timing.cache_load_seconds * 1_000, 3)`·`cost["cache_waits"] = timing.cache_waits`·`cost["cache_wait_ms"] = round(timing.cache_wait_seconds * 1_000, 3)`(0이면 빼도 된다)로 바꾼다 — miss 표본의 `sql_count`·`sql_ms`·`pool_wait_ms`가 이제 적재 SQL을 담고, 합쳐진 표본은 `sql_count=0`과 `cache_waits=1`이 함께 온다. (3) 운영 콘솔·runbook에서 `result_cache_load`를 읽는 곳(표본 context 설명)을 `cache_waits`로 바꾼다. 옛 표본 행의 `result_cache_load`는 남겨 둔 채 읽는 쪽이 둘 다 인식하게 한 배포 동안 둔다. (4) 라이브러리 경로(Dagster resource·script)에서 계수 API가 필요하면 `kortravelcommon.web.timing_context`를 import한다(Starlette 불필요). `client._memory_response`의 `adopt_request_observability_context`(PG 표본 route)는 Geo 자체 문맥이라 그대로 둔다. |
| Transport·Weather·Map | `ResultCache`를 쓰지 않으면 할 일 없음. 로그 줄 파서가 끝의 `이름=값`을 고정 목록으로 읽으면 `cache_*` 네 키를 허용한다. 직접 만든 single-flight가 있으면 `detached_context()`로 적재 task 문맥을 만들고 끝에서 `credit_load`/`record_load_wait`를 부른다. |

- 검증 범위: common 단위 시험(owner 귀속·예외·owner 이탈·전원 이탈·대기 50개·관측 없음·요청 간 누수·미들웨어+SQLite 표본)만 실행했다. Geo 채택 PR의 표본·대시보드 확인은 Geo에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 17. 백업 엔진 v2 — manifest v2·directory 형식 채택(Python 1.9.0 · UI 1.7.0 후보)

manifest v2·directory(`pg_dump --format=directory --jobs N`)가 **유일한 형식이자 기본값**이다([설계 §12](backup-restore.md#12-manifest-v2와-directory-형식python-190-후보)). 소유자 결정(2026-12-18): 개발 중이고 만든 백업이 없어 v1 호환·읽기 우선 롤아웃을 두지 않는다. `create_backup`의 `dump_format` 기본은 `directory`이고 `manifest_version` 인자는 없다. custom 한 파일은 `dump_format="custom"`으로 고르는 명시 선택(v2 manifest에 `db.dump` 한 파일)이다. `schema_version`이 2가 아닌 artifact(옛 1·모르는 판)는 `unreadable`이고 보존 정리가 지우지 않는다.

| 소비자 | 할 일 |
|---|---|
| Manager | `services/_common/`의 `db_backup.py`·`db_restore_swap.py` 사본을 1.9.0 커밋으로 올린다(**두 파일은 같은 commit의 한 묶음**, `check_vendored_copies`가 한쪽만 있거나 디렉터리가 다르면 실패). `create_backup(..., dump_format="custom")`을 **명시**한다(기본은 directory) — 공용 instance 백업은 `docker exec` 어댑터라 directory 출력이 컨테이너 postgres uid 소유이고, `prepare_output`·`adopt_output`을 구현하기 전에는 directory를 쓰지 않는다. 호출하는 쪽이 `dump_format`을 빼면 `FORMAT_UNSUPPORTED`(`dump_directory_to` 없음)나 `OUTPUT_HOOK_MISSING`으로 시작 전에 멈춘다. `manifest_version` 인자를 넘기던 코드는 지운다. `gc_backups`는 이제 지울 때 `tools=`가 필요하다(advisory 역할 잠금). 계획 token 구성이 바뀌어 배포 중 열린 복원 대화는 `PLAN_CHANGED`로 다시 계획한다. `offbox_backup_sync`가 `db.dir/` 하위 디렉터리를 옮기는지 확인(directory를 쓸 때). 복원 UI는 `RestoreSwapDialog`·`RestorePlanView`(계획의 "덤프" 줄)와 이력 표 `dump_format` 열 |
| Map | 백업은 Manager가 만들고, Map은 패키지의 `list_backups`·`load_manifest`·`verify_backup`으로 이력과 상세를 읽기만 한다. 앱 관리 화면이 엔진 JSON을 그대로 그리면 UI 1.7.0의 `dump_format` 열을 `columns`에 넣을 수 있다(선택). 할 일 없음 |
| PinVi | 스키마 교체는 그대로(비목표). manifest·검증을 채택할 때 1.9.0 사본부터 쓴다(1.8.x의 v1 reader는 v2를 `unreadable`로 본다) |
| Geo | 자체 directory 형식(tar.zst)·`ops.artifacts` 카탈로그는 그대로 둘 수 있다. standalone instance에서 `LocalPgTools`로 엔진을 쓰면 `dump_format="directory", jobs=4`로 Geo `-j4` 경로를 엔진으로 옮길 수 있다. 카탈로그 대응표는 v2 `files`로 1:1 |
| 모두 | `RestorePlan`·`BackupRecord` JSON에 선택 필드가 붙는다(`manifest_version`·`dump_format`·`dump_file_count`·`restore_jobs`, `schema_version`·`dump_format`·`file_count`·`sha256_kind`). 엄격한 응답 모델(모르는 키 거부)을 쓰는 앱 API는 필드를 더하거나 무시하도록 바꾼다. 이력의 `sha256` 뜻은 `sha256_kind`(`file`·`content_digest`)를 본다. UI에서 `BackupHistoryRow`를 확장하는 앱 행 타입은 `schema_version`·`dump_format`·`file_count`를 다른 형으로 쓰지 않는다(예약 이름). 새 blocking 코드 `RESTORE_INCOMPLETE`, 백업·읽기 실패 코드 `FORMAT_UNSUPPORTED`·`ARTIFACT_MODE`·`OUTPUT_HOOK_MISSING`·`OUTPUT_HOOK_FAILED`·`TOO_MANY_FILES`·`ARTIFACT_UNREADABLE` |

- 검증 범위: common 단위 시험과 PostgreSQL 18 왕복 시험(directory·custom 출력의 교체·drill·보존 정리, 파티션·따옴표 이름·extension이 있는 복원 확인). 소비자 채택은 각 PR에서 한다.

## 18. 역할 형식 오류 보고기 채택(UI 1.7.0·Python 1.9.0 후보)

`useAdminRoles`의 `onIssue`([AC-17](../standards/admin-console.md))를 운영 지표로 보내는 보고기를 공용으로 올린다. 설계·위협 모델·검사 순서는 [T-225](../tasks/T-225-ui-admin-roles-issue-reporter.md)가 정본이고, 사용법과 경보 규칙 조각은 [웹 계층 채택 가이드](../runbooks/web-layer-adoption.md#4-관리-셸-역할-형식-오류-보고)에 있다. 추가만 있는 minor다(새 하위 경로·새 모듈·새 상수, 기존 API 변화 없음). 소비자 저장소는 common 릴리스 **뒤에** 바꾼다(이 저장소에서 수정하지 않는다).

| 소비자 | 할 일 |
|---|---|
| Geo | `lib/admin-roles-issue-metrics.ts`(createAdminRolesIssueMetrics 사본)와 `lib/admin-roles-issue-report.ts`를 지우고 `@kor-travel/ui/admin-metrics`의 `createAdminRolesIssueMetrics({ prefix: "ktg_ui", isAllowedOrigin, getSessionKey, recordRequest: uiMetrics.recordRequest })`와 `@kor-travel/ui/admin-roles-issue-report`의 `createAdminRolesIssueReporter({ endpoint: "/api/metrics/admin-roles-issues" })`로 바꾼다. `isAllowedOrigin`은 `isSameOriginRequest`에 지금 코드에 박힌 `trustForwardedHeaders`·`publicOrigins`(`KTG_UI_PUBLIC_ORIGINS`)를 **앱이 직접** 넘겨 만든다. `getSessionKey`는 세션 쿠키 값의 해시 앞부분(지금 `sessionKey`)을 돌려주고 쿠키가 없거나 관리 가능 세션이 아니면 `null`을 돌려준다. 지표 이름·라벨·경보 식은 그대로다. `lib/rate-limited-log.ts`는 이 task 범위가 아니라 남긴다. 서버 응답이 달라지는 한 가지: 모르는 형식의 `issue` 값은 400이 아니라 204(+dropped)다. |
| PinVi | #919가 main에 병합되기 전이면 사본을 거치지 않고 common을 직접 채택한다. `apps/api/app/core/admin_roles_issue_metrics.py`는 `admin_roles_issue_counters("pinvi_web")`로, `apps/api/app/api/v1/admin_roles_issues.py`는 `make_admin_roles_issue_router(path="/auth/me/roles-issues", operation_id=…, subject_guard=…, allowed_origins=lambda: settings.pinvi_cors_allowed_origins, on_report=counters.report, on_dropped=counters.dropped, render_error=<build_error 어댑터>)`로 바꾼다. **`subject_guard`가 핵심이다**: 웹 쿠키 세션 + 서버에 `user` 밖의 역할이 있는 계정만 통과시키고(지금 `_counts_as_staff`) 아니면 401·403을 던진다 — 공개 가입 일반 사용자가 Origin을 직접 써서 경보를 울리지 못해야 한다. 브라우저 쪽 `lib/admin-roles-issue-report.ts`는 `createAdminRolesIssueReporter({ endpoint: API_BASE_URL + "/auth/me/roles-issues" })`로 바꾼다(다른 origin이라 `credentials: include`와 `text/plain`은 보고기가 알아서 정한다). 지표 이름·경보 식은 그대로다. 같은 변경에서 `useAdminIdentity`는 성공 응답일 때만 `onIssue`를 연결한다(`pending: !query.isSuccess`). |
| Weather·Manager | **지금은 채택 대상이 아니다.** Weather는 BFF가 API 카운터로 넘기는 신뢰 채널(BFF가 주체를 증명하는 방식), Manager는 관리 가능 주체 guard를 먼저 정해야 한다. Manager의 `require_frontend_origin`은 이 변경에서 공용 Origin 검사와 합치지 않는다. 결정이 서면 이 표에 행을 더한다. |
| Map·Transport·Concierge | AC-17 채택([§12](#12-identity-응답-형식-오류-fail-closed-채택ui-161-후보))이 먼저다. |

- 검증 범위: common 단위·smoke 시험만 실행했다. 소비자 e2e·경보 규칙 확인은 각 교체 PR에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 19. Prometheus 경보 도구 채택(Python 1.9.0 후보)

[T-509](../tasks/T-509-prometheus-alerts-map-transport-concierge.md)가 규칙 계약([prometheus-alerting](../standards/prometheus-alerting.md))과 도구를 더했다. 모두 추가형이다 — 채택 전 앱은 영향이 없다. 앱별 규칙 조각·지표 신설·Manager 쪽 일은 T-509의 인계 절이 정본이고 이 절에는 두지 않는다.

| 소비자 | 할 일 |
|---|---|
| concierge·Map·transport | 규칙 정본 `deploy/prometheus/alerts.yml`·시험 `tests/prometheus/alerts_test.yml`을 만들고 `prometheus-rules-check.yml`을 호출한다(`prometheus-rules-lint.toml`). 앱 pytest에서 `testing.prometheus.assert_rules_metrics_exposed`·`assert_counter_preinitialized`를 부른다. 닫힌 라벨 counter는 `prometheus_http.initialize_closed_labels`로 시작 시 0으로 만든다. transport는 `web.metrics_auth.bearer_metrics_dependency`로 지표 전용 Bearer를 받는다 |
| Weather | `metrics.py`의 `sync_freshness_exposition`·`sync_failing_exposition`을 `sync_freshness_metrics`(`prefix="ktw"`)로 바꿀 수 있다 — 출력은 바이트 동일하다(oracle 시험). `status_class`는 같은 정의다. `deploy/prometheus/alerts.yml`에 검사기를 소급하고 CI `promtool` job의 이미지를 `v3.5.0`에서 운영 Manager 이미지로 맞춘다 |
| Geo | `deploy/prometheus/alerts.yml`에 검사기를 소급한다 |
| Manager | 앱별 registry·사본·secret(T-509 H-K). `PROMETHEUS_IMAGE`가 오르면 common `PROMTOOL_IMAGE`와 재사용 workflow 기본값을 함께 올리도록 common에 알린다 |

- 검증 범위: common 단위 시험·selftest fixture(`workflows-selftest`)만 실행했다. 앱 채택 PR의 시험·사본 sha·`up` 실측은 각 앱·Manager에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

## 20. 관리자 로그인 색과 첫 메뉴 "홈" 채택(UI 1.12.0 후보)

[T-530](../tasks/T-530-admin-login-rail-tone.md)이 정본이다. 버전만 올리면 색, 메뉴 이름, 아이콘은 그대로다. 아래는 앱이 직접 바꾼다.

| 소비자 | 할 일 |
|---|---|
| 여덟 앱 모두 | `AdminLoginPage`에 `AdminShell`에 넘기는 `railService`를 그대로 넘긴다. `AdminFirstPasswordPage`를 쓰는 앱은 `brand`와 `railService`를 로그인과 같은 값으로 함께 넘긴다. 넘기지 않으면 전과 같은 화면이다 |
| 여덟 앱 모두 | 첫 메뉴를 `adminHomeItem()`으로 만들고, 메뉴 이름, 화면 제목, 시험의 기대값을 함께 "홈"으로 고친다 |
| 여덟 앱 모두 | 앱이 정한 표준 항목의 아이콘은 지워도 된다. 지우면 공용 기본 아이콘이 보인다. 아이콘을 두지 않으려면 `null`을 넘긴다 |
| Map | `mapAdminMenu`가 `opsMenuGroups()`의 항목을 `href`와 `label`만으로 다시 만들어 공용 아이콘을 버린다. 앱 아이콘만 지우면 그 자리가 빈다. 먼저 공용 항목의 `icon`을 그대로 넘기게 고친다 |
| Map | `globals.css`의 `[data-kt-surface="rail"]` 규칙이 로그인과 첫 비밀번호 화면의 단추에도 적용된다. 두 단추에서 키보드 초점 테두리가 보이는지 확인한다 |

- 확인: 390px와 1440px에서 로그인, 첫 비밀번호 화면, 메뉴를 본다. 노치가 있는 휴대폰에서는 위쪽 띠의 이름이 가려지지 않아야 한다.
- 검증 범위: common 단위 시험과 브라우저 시험만 실행했다. 앱의 확인은 각 채택 PR에서 한다(NOT_RUN(common에서 소비자 저장소 미실행)).

### UI 1.12.1에서 더할 것

- `AdminLoginPage`에 `surfaceClassName`을 넘기는 앱은 `AdminFirstPasswordPage`에도 같은 값을 넘긴다. 넘기지 않는 앱은 두 화면의 바탕이 이미 같다.
- 터치 화면에서 공용 단추, 입력 칸, 선택 상자, 표의 링크가 44px로 커진다. 채택할 때 터치 화면의 390px과 1100px 이상에서 표와 도구 줄을 한 번씩 본다. 아이콘 단추가 나란한 표의 칸, 입력 칸 안의 단추, 글 사이의 `variant="link"` 단추를 먼저 본다.
- `StatStrip`: 어긋난 여백과 선을 고치려고 앱에 둔 CSS와 class를 지운다. 첫 칸이나 홀수 칸의 `padding-left`를 0으로 만드는 규칙은 반드시 지운다. 새 배치에서는 글이 왼쪽에서 잘린다. `Card`에는 `CardContent` 안에 넣는다. `classes.grid`를 선의 색 때문에만 넘기던 앱은 `classes.divider`로 바꾼다.
- 터치 화면의 높이를 맞추려고 앱에 둔 CSS는 그대로 두어도 된다. 작게 두어야 하는 곳은 [RW-4](../standards/responsive-web.md)의 방법을 따른다.

### UI 1.13.0에서 더할 것

- Python 1.15.0의 `ActionStore.begin`은 `ops_action`에 새 줄을 넣을 때 `effect` 열도 적는다. `actor_name`을 넘기지 않아도 같다. 앱의 DB 역할에 INSERT를 열마다 준 앱은 migration에서 `effect`를 더하고, 새 코드보다 먼저 적용한다. 표 전체에 INSERT를 준 앱은 할 일이 없다. 확인: 앱이 실제로 쓰는 역할로 동작을 한 번 보내 본다.
- PinVi: `apps/web/lib/useSheetSwipe.ts`를 지우고 `@kor-travel/ui/sheet-swipe`를 쓴다. `onDown`은 `onClose`로 바꾸고 `ignore: "[data-poi-drag-handle]"`를 넘긴다. 손짓 시험은 그대로 통과해야 한다.
- 시트에 처음 붙이는 앱은 [사용법](../../packages/ui/README.md#시트를-손가락으로-밀기)을 따른다. 펼치기와 닫기 단추가 함께 있어야 한다.
- 실기기 확인: 시트를 미는 화면을 아이폰 Safari에서 한 번 본다. 자동 시험은 아이폰의 스크롤을 흉내 내지 못한다.
  - 내용 위에서 위로 길게 밀면 시트가 펼쳐지고, 손을 떼지 않아도 이어서 내용이 스크롤된다.
  - 머리글과 맨 위 내용에서 아래로 밀면 한 번에 닫힌다. 펼친 상태에서도 같다. 페이지가 끌려 오거나 새로고침이 걸리지 않는다.
  - 스크롤한 내용 위에서 아래로 밀면 시트는 그대로이고 내용만 스크롤된다.
  - 입력 칸에 자판이 열린 채 밀어도 시트가 움직이지 않는다.
  - 줄을 끄는 손잡이와 가로로 미는 줄이 전처럼 움직인다.
  - 지도 틀(`map-shell`)을 쓰는 화면은 눕혀서도 본다. 왼쪽 패널의 글과 단추가 노치에 가려지지 않는다.
- 앱이 직접 그린 `<input>` 가운데 `value`를 상태로 넘기는 검색 칸에는 `useTypedBeforeReady`를 붙인다. 공용 `Input`과 `Textarea`는 버전만 올리면 된다. [설명](../../packages/ui/README.md#화면이-준비되기-전에-적은-글자)
- `StatStrip`에 선을 그리려고 앱이 칸에 넣은 `border-left`는 지운다. 남기면 선이 두 겹이 된다.
- transport의 유가 화면
  - 차트 둘은 `useChartColors`와 `useChartTimeKeys`, 길찾기와 공유는 `map-directions`와 `share-text`, 묶음 확대는 `useClusterZoom`을 쓴다. 위치는 `requestUserPosition({ limitMs: Infinity })`로 지금처럼 늦은 답도 받는다.
  - 주유소 상세에 `useBackDismiss`를, 가격 분포·지역 창과 안내·거르기 풍선에 `backDismiss`를 켠다. 뒤로 한 번에 맨 위 하나만 닫혀야 한다.
  - 상세에 `useSheetSwipe`를 닫기만 붙인다. 주유소 상세 코드는 PinVi와 합치지 않는다.
- transport의 전기차 화면: 공개 화면을 `map-shell`로 새로 만든다. 유가와 관리 화면은 전후 캡처가 같아야 한다.
- forest: `globals.css`의 배치 규칙을 `map-shell`로 바꾸고 전후 캡처가 같은지 본다. `requestUserPosition`, `useMediaQuery`, `map-directions`, `share-text`를 쓰고 장소 상세에 `useSheetSwipe`를 붙인다. "이 화면" 목록의 동작은 바꾸지 않는다.
- PinVi의 공개 화면
  - `useChartColors`, `useChartTimeKeys`, `useMediaQuery`, `map-directions`, `share-text`를 쓴다. `BackPopover`는 `Popover backDismiss={mobile}`로, 묶음 안내는 `useClusterZoom`(`isCluster`에 PinVi의 묶음 표시)으로 바꾼다.
  - 공용 색(`--kt-*`)을 PinVi 색에 잇는다. 그 전에 로그인해서 쓰는 여행 화면을 전후로 비교한다. 지도 안내 화면 세 곳 말고 달라지면 멈추고 소유자에게 묻는다.
  - `@kor-travel/toast`를 쓰지 않으면 의존성에서 뺀다.
- 되돌리기: 앱마다 공용 부품을 붙인 커밋만 되돌린다. 저장하는 값과 주소는 바뀌지 않는다.

### UI 1.14.0에서 더할 것

바뀐 점 전체는 [변경 기록](../../CHANGELOG.md)의 1.14.0 절에 있다. 아래는 앱이 고치는 것이다.

- UI·tokens·toast와 Python 1.16.0을 한 PR에서 함께 올리고 함께 배포한다. 되돌릴 때도 함께 되돌린다.
- `@kor-travel/ui/empty`가 없어졌다. forest와 transport의 관리 화면은 `components/ui/empty.tsx`를 지우고 `@kor-travel/ui/empty-filter`의 `EmptyState`를 쓴다. 같은 PR에서 바꾸지 않으면 빌드가 실패한다.
- 주기 바꾸기 창의 API를 직접 부르는 앱과 시험은 `overlap`의 `pending`과 `failed`를 다룬다. 공용 화면은 스스로 다시 묻는다.
- 화면의 "요청 ID"가 "요청 번호"로 바뀌었다. 앱 시험에서 이 글을 찾는 곳을 고친다. API의 `request_id`는 그대로다.
- 탭 제목은 `AdminShell`이 정한다. 앱에서 `document.title`을 맞추던 코드를 지운다.
- 진행 중에 native `disabled`로 막던 단추는 `loading`이나 `@kor-travel/ui/pending`의 `pendingProps`로 바꾼다.
- 마커 색은 `@kor-travel/ui/map-markers`의 `MARKER_PALETTE`를 쓴다. Map, forest, transport는 마커의 색이 달라지므로 전후 그림을 먼저 보인다([T-505](../tasks/T-505-shared-library-marker-palette-request.md)).
- 고속도로 돌발의 색 번호가 `P-01`로 바뀌었다. transport는 관리 화면에 따로 적은 색 번호와 시험을, PinVi는 시험 자료를 고친다.
- 배포한 migration이 있는 앱은 `policy.toml`에 `[[deployed]]`를 적는다([절차](../runbooks/repo-tooling.md#9-배포한-migration--toolsdeployed_migrationspy)).

### UI 1.16.0에서 더할 것

바뀐 점 전체는 [변경 기록](../../CHANGELOG.md)의 1.16.0 절에 있다. 아래는 앱이 고치는 것이다.

- 글자를 키웠을 때를 위해 공용 입력 부품의 높이를 덮어쓴 규칙은 지운다. 앱이 `h-8`처럼 높이를 정한 부품은 그대로 잘리므로 높이를 빼거나 최소 높이로 바꾼다.
- 낮은 화면에서 상세의 이름과 닫기를 위에 붙이던 앱의 규칙은 지운다.
- 바탕지도 단추의 자리나 최대 폭을 앱에서 정했으면 지운다. 오른쪽 여백은 `--kt-basemap-end`로만 바꾼다.
- 복사 결과(`role="status"`)를 오류 안내 안에서 찾는 시험은 화면 전체에서 찾게 고친다.

### UI 1.15.1에서 더할 것

바뀐 점 전체는 [변경 기록](../../CHANGELOG.md)의 1.15.1과 1.15.0 절에 있다. 아래는 앱이 고치는 것이다.

- UI·tokens·toast와 Python 1.17.0을 한 PR에서 함께 올린다. DB와 저장하는 값은 바뀌지 않는다.
- OpenAPI 사본과 TypeScript 타입을 저장소에 둔 앱은 둘을 다시 만든다. 수집 화면의 503과 409가 늘었고 서버의 답은 같다.
- `RestoreRejectedError`에 넘긴 문구가 화면에 보인다. 서버의 원문 대신 화면에 보일 글을 넘기고 `withRequestId`로 번호를 붙인다.
- 문구 끝의 "(요청 번호 …)"를 한 덩어리로 찾는 시험을 고친다. 번호는 이제 따로 보이고 단추로 복사한다.
- 상세의 닫기에 글자를 적으려면 `DetailSheetClose`의 `labeled`나 `MapDetailOverlay`의 `labeledClose`를 쓴다. 앱이 `.kt-map-detail-header > button`의 폭이나 `flex`를 정했으면 글자를 켠 상세에서는 그 규칙을 뺀다. 남기면 글자가 단추 밖으로 나간다.
- 단추에서 시작한 끌기 때문에 닫기를 머리글 밖에 두거나 `useSheetSwipe`의 `ignore`에 단추를 넣은 앱은 되돌린다.
- `BasemapPicker`를 피하려고 `.kt-map-stage-summary`에 둔 여백은 지운다. 지도를 못 그릴 때 단추를 숨기는 규칙은 남기고, 그때 요약의 여백도 0으로 돌린다.
- 숫자 차원 때문에 휴대폰에서 상태가 밀리는 `DatasetFreshness`에는 `dimensionsAfterState`를 넘긴다.
