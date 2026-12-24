# 운영 콘솔 화면 동등성 — Map·PinVi 옛 화면 대비 공용 공백과 보강

- 정본 지위: 공백 기록과 보강 설계(초안). 상위 설계는 [ops console](ops-console.md)이고 이 문서는 그 위에 더한 계약·부품만 다룬다. 마지막 갱신: 2026-12-17.
- 근거(조사 기준 origin/main): Map `900b70131`(Map PR #1682 공백 기록 `docs/architecture/common-admin-ui-adoption.md` 「공용화 1단계 점검」, `ops/pipeline/{schedule-panel,request-dialog,execution-detail-panel,execution-timeline,events-panel}.tsx`, `ops/datasets/datasets-client.tsx`, API `routers/ops_pipeline.py`·`ops_datasets.py`·`ops_dagster_reads.py`·`dagster_graphql.py`·`dagster_query_service.py`·`dagster_schedule_service.py`), PinVi `d64c3fe1`(`apps/web/app/(admin)/admin/{etl,etl/runs/[runId],system}/page.tsx`, `components/admin/{MapLogs,DagsterConsole,OpsPipeline}.tsx`, API `services/admin_etl.py`·`admin_request_timeline.py`·`ops_dagster.py`·`ops_console_read.py`, `api/v1/admin/{etl,system,debug_logs,ops,ops_proxy}.py`).
- 목적: Map·PinVi가 옛 운영 화면을 지우고 공용 화면으로 옮길 때 **능력을 잃지 않게** 한다. 공용 화면이 능력을 다 덮기 전에는 앱 화면·route를 지우지 않는다(Map #1682와 같은 규칙).

## 1. 원칙

1. 앱 고유 개념은 공용 계약의 **일반 모양**으로 옮긴다. Map의 "갱신 요청·import job", Concierge의 `crawl_runs`, Transport·Weather의 콘솔 요청은 모두 "Dagster run 위에 앱이 묶는 작업 단위"라 공용 `OpsWorkItem` 하나로 표현한다. scope 6종·MOIS precheck·fixture 미리보기 같은 Map 도메인은 공용이 모양(매개변수 명세·비활성 이유·확장 동작)만 주고 값과 판정은 앱이 정한다.
2. 쓰기는 모두 `POST {ops}/actions` 한 경로를 탄다. 옛 화면의 PATCH·전용 command·cancel·run-now·refresh-policy PUT·claim resolve는 공용 동작 이름(§3.1)이나 앱 확장 동작(`x.<app>.<name>`)으로 옮긴다. 멱등 키·tier 확인·감사·`unknown` 복구 규칙이 하나가 된다.
3. 입력이 필요한 동작은 서버가 **매개변수 명세**(`OpsAllowedAction.params`)를 내려 주고 UI는 명세대로 그린다. 서버 router가 같은 명세로 다시 검사한다(`build_action_router(param_specs=)`, UI 검사는 편의).
4. 화면 선택·deep link는 앱 라우터가 쥔다. 공용 화면은 `selectedKey`·`onSelect`·`panel` 같은 제어 prop만 받는다.

## 2. 능력 대조표

열 "공백 ID"가 비어 있으면 이미 공용이 덮는다. "보강"은 이 PR에서 공용에 더한 것, "앱"은 이관 때 앱이 채울 값(공용은 슬롯만 준다)이다.

### 2.1 Map `/ops/pipeline` 스케줄 탭(`schedule-panel.tsx`)

| Map 능력 | 공용 대응 | 공백 ID | 처리 |
|---|---|---|---|
| 스케줄·센서 목록, 상태 배지, cron 설명, 마지막·다음 tick | `ScheduleBoard` | — | 이미 공용 |
| 센서 마지막 tick 오류 문구 | `OpsTickSummary.error_code`만 | G5 | 보강: `error_message`(가린 1줄) |
| cron override 편집·해제(기본 cron·저장된 override·실제 반영 여부·불일치 표시, 분 단위 제한 검증) | `flags.override`만 | G5 | 보강: `default_cron`·`override_cron`·`override_effective`·`note` 필드, 동작 `schedule.set_cron`(params `cron`, `kind: "cron"` 명세)·`schedule.clear_cron`. cron 검증기 `validate_cron(min_minute_step=)`. 저장·location reload는 앱 |
| 즉시 실행(run now, 사유 5자) | `job.launch` 라벨만 | G1·G6 | 보강: 동작 항목의 `target` 재정의(스케줄 행에서 job 대상 `job.launch`), `DagsterActions` `job.launch` 실행기(앱이 run config·tag 공급, `kortravel/action_id` tag로 중복 방지·관찰) |
| 시작·중지·상태 reset | `schedule.start/stop` 실행기, `schedule.reset` 라벨만 | G6 | 보강: `schedule.reset`·`sensor.reset`·`location.reload` 실행기 |
| 명령 사유 입력 | tier 2 사유 대화 | — | 이미 공용(서버 tier가 결정) |
| audit 상태·command id 표시, command id로 확인 | 결과 배지만 | G2 | 보강: `GET {ops}/actions?target_kind=&target_id=`(대상별 감사 이력)·`ActionHistory` |
| 결과 미상(uncertain) 고정·같은 요청 재확인 | 의도 고정(메모리) + `unknown` 결과 확인 | G3 | 보강: 동작 상태 저장소 `sessionStorage` 지속(`createOpsActionStateStore({ storage })`) — 새로고침 뒤에도 같은 키·본문만 다시 보낸다 |
| claim 결과 운영자 해소(반영/미반영 확인 + 사유) | `recover`(재조회·저위험 재전송만) | G2 | 보강: `POST {ops}/actions/{id}/resolve`(`applied`·`not_applied`, 사유 5자) — `unknown`을 운영자 확인으로 확정, 해소자·사유를 감사 행에 남긴다. 동작 버튼이 결과 확인 필요 상태에서 같은 대화를 바로 연다(`OpsActionHandlers.resolve`) |
| 결과 미상 claim이 있으면 다른 운영자·탭의 같은 스케줄 명령도 막기(서버 claim) | 탭 안 버튼별 잠금만 | G2 | 보강: router가 같은 대상에 **충돌하는** 결과 미상 동작이 있으면 새 실제 동작을 409 `TARGET_UNRESOLVED`(problem에 막는 `blocking_actor`·`blocking_action_id`)로 막는다(`unresolved_conflicts`, opt-in — Map은 `UNRESOLVED_SAME_SCHEDULE`). 막는 동작이 호출자가 볼 수 없는 계정의 것이면 두 값을 뺀다. 호출자가 실행할 수 없는 동작은 세지 않고, 같은 키 재전송·dry-run·비상 동작(취소·강제 종료)은 막지 않는다. 운영자 확정이 잠금을 푼다 |
| `?schedule=` 행 강조·스크롤 | 없음 | G4 | 보강: `ScheduleBoard` `selectedKey`·`onSelect` |
| 큐 센서 꺼짐 경보·생성 버튼 막기 | 없음 | G1 | 앱: `request.create`의 `disabled_reason`(`QUEUE_SENSOR_STOPPED` 등) + 상태 패널(G9) |

### 2.2 Map 갱신 요청 생성(`request-dialog.tsx`)

| Map 능력 | 공용 대응 | 공백 ID | 처리 |
|---|---|---|---|
| scope 유형 6종과 유형별 입력(좌표·반경·bbox·id 목록·cache key), 값 범위 검사 | 없음 | G1 | 보강: 매개변수 명세 `OpsActionParam`(text·textarea·integer·number·select·boolean·cron·list, 범위·길이·개수, 조건부 표시 `when`), `OpsParamsForm`, 서버 `validate_action_params`. scope 정의는 앱 |
| catalog(dataset → sync_scope → operation) 연쇄 선택 | 없음 | G1 | 보강: select 항목별 `when`(다른 매개변수 값에 따라 보이는 선택지). 선택지 값은 앱 catalog |
| 실행 방식·우선순위(0~1000)·사유 | 없음 | G1 | 보강: 명세(select·integer 범위)·tier 1 확인 |
| dry-run 미리보기(영향 membership 목록), 미리본 입력과 생성 입력 일치 | `dataset.refresh` dry-run만 | G1 | 보강: `request.create`도 dry-run 지원 동작(`DRY_RUN_ACTIONS`). 입력 명세가 있는 동작의 미리보기 항목은 실행 대화 안으로 합쳐 **같은 입력**으로 미리 보고, 입력이 바뀌면 앞 계획을 숨긴다. 계획은 `effect`로 그린다(`renderOutcome`) |
| MOIS precheck(준비 안 됐으면 막기) | 없음 | — | 앱: `request.create` `disabled_reason`(`SOURCE_NOT_READY`) + 실행 시 서버 재검사 |
| 같은 scope 활성 요청 재사용·충돌 안내·기존 요청 열기 | 결과 5종 | G1 | 앱: `unchanged` + `effect.work_item_id`, 화면은 effect 링크(`links.workItem`) |
| 생성 뒤 추적·"타임라인에서 보기" | 없음 | G7 | 보강: `effect.work_item_id` → `OpsWorkItem` 링크 |

### 2.3 Map 실행 타임라인·상세(`execution-timeline.tsx`, `execution-detail-panel.tsx`, `events-panel.tsx`)

| Map 능력 | 공용 대응 | 공백 ID | 처리 |
|---|---|---|---|
| execution root 목록(kind·상태·dataset·기간·batch·부모 필터, cursor stack, 행 선택) | `OpsCursorPager`·`OpsFilterBar` 부품만 | G7 | 보강: `OpsWorkItem` 계약, `WorkItemList`(필터 슬롯·cursor 쪽 이동·선택 강조) |
| 뒤쪽 쪽에서 "새 실행 N건"(50+) 배지 | 없음 | G7 | 보강: `WorkItemList` `newerCount`·`onJumpToFirst`. 세는 질의는 앱 |
| deep link chip(batch·부모 job) | 없음 | G7 | 보강: `WorkItemList` `chips` 슬롯(제거 버튼) |
| 상세 요약(상태·진행률·단계·dataset 쌍·scope·우선순위·실행 방식·operator·시각) | `RunDetail`(Dagster run만) | G7 | 보강: `WorkItemDetail` 요약·`dimensions`·`progress` |
| 연결 entity(projected job·부모·batch·Dagster run) | 없음 | G7 | 보강: `related[]`(관계·kind·id·label) + `links` |
| 요청·job payload JSON | `JsonModal` | — | 보강: `WorkItemDetail` `payload`(가린 JSON) |
| 취소(사유)·취소 재시도·취소 요약(미해결 member, 실패 run, 오류·경고) | 없음 | G7 | 보강: 동작 `request.cancel`(tier 2), `cancellation{state, reason, unresolved, retryable, error, warnings, failed_members, failed_runs}` |
| run-now(대기 요청 즉시 재큐잉) | 없음 | G7 | 보강: 동작 `request.dispatch`(tier 1) |
| member별 상태·실패(MCST dataset 결과 포함) | 없음 | G7 | 보강: `members[]`(키·라벨·상태·run·오류) |
| 이벤트 로그(level 필터·cursor·실패 상세) | `RunDetail` 이벤트 로그(Dagster) | G7 | 보강: `WorkItemDetail` `events`(`RunEventLog` 모양 재사용, `min_level`) |
| Dagster run 상세·오류만 보기 | `RunDetail` | — | 이미 공용 |
| 상태 스트립(활성·대기·진행·24h 실패·Dagster 상태·센서) | `OpsOverview`(카드 7종) | G9 | 보강: `OpsStatusPanel`(앱 정의 지표 묶음). 카드 값은 앱 |

### 2.4 Map `/ops/datasets`(`datasets-client.tsx`)

| Map 능력 | 공용 대응 | 공백 ID | 처리 |
|---|---|---|---|
| provider×dataset×sync_scope×operation 행 | `dataset_key`·`label`만 | G8 | 보강: `dimensions[]`(키·라벨·값) 열 |
| 신선도 상태·SLA 초과 문구·연속 실패·마지막 성공/실패 | `DatasetFreshness` | — | 이미 공용(SLA·마지막 시도) |
| 다음 Dagster 스케줄·확인 불가 | 없음 | G8 | 보강: `next_run_at`·`schedule_names`, 스케줄 원천 확인 불가는 `meta.sources` |
| 정책 요약(활성·targeted 정책) | `policy.revision`만 | G8 | 보강: `policy.enabled`·`policy.summary` |
| 무결성 이슈 수·심각도 | 없음 | G8 | 보강: `issues{open_count, severity_counts}` + `links.issues` |
| 진행 중·최근 실행 | 없음 | G8 | 보강: `active_work_item`·`latest_work_item`(참조) |
| 검색·상태 필터·요약 수(실패·오래됨·미실행·이슈), 미실행·비활성 상태 | 없음 | G8 | 보강: freshness 상태 `never_run`(미실행)·`disabled`(비활성), `DatasetFreshness` 검색·상태 필터·요약 줄(`filters`로 켠다) |
| 행 선택·상세 drawer·URL `panel` | 없음 | G8 | 보강: `selectedKey`·`onSelect`, `DatasetDetail`(`panel` 제어) |
| 상세: 범위별 상태(재호출 가능 시각·cursor JSON) | 없음 | G8 | 보강: `OpsDatasetDetail.scopes[]` |
| 상세: 최근 실행·최근 이벤트 | 없음 | G8 | 보강: `recent_work_items`·`recent_events` |
| 갱신 정책 편집(revision 낙관적 동시성, 서버 변경 시 초안 유지·rebase·다시 불러오기, 소진) | 없음 | G8 | 보강: `OpsPolicyDocument`(서버가 낸 필드 명세 + 값 + revision) + `PolicyEditor` + 동작 `dataset.policy_update`(tier 2, params `expected_revision`·`values`). 충돌은 `blocked`(`REVISION_CONFLICT`) |
| fixture ETL 미리보기 | 없음 | — | 앱: 확장 동작 `x.map.dataset_preview`(dry-run 지원 등록) + `DatasetDetail` `extraPanels` 슬롯 |
| 지금 갱신(비활성 이유 10종, 활성 실행 있으면 대신 링크, 생성 뒤 추적) | `dataset.refresh` | G8 | 앱: 비활성 이유 코드, `active_work_item` 링크. 추적은 G7 |

### 2.5 PinVi `/admin/etl`·실행 상세·`/admin/system`·`MapLogs`

| PinVi 능력 | 공용 대응 | 공백 ID | 처리 |
|---|---|---|---|
| Dagster 카탈로그·스케줄·개요·실행 상세·동작 | `DagsterCatalog`·`ScheduleBoard`·`OpsOverview`·`RunDetail` | — | 이미 공용(PinVi가 이미 씀) |
| 정적 job·스케줄 등록부 vs live 비교(`live`·`registry` 배지, 빠진 job) | 없음 | G9 | 보강: `OpsCatalogJob.registered`, `OpsCodeLocation.missing[]` |
| Dagster 버전 | 없음 | G9 | 보강: `OpsCodeLocation.dagster_version` |
| outbox(Email·Telegram)·PII·감사 보존·위치 로그 archive dry-run 요약 카드 | 없음 | G9 | 보강: `OpsStatusPanel`(지표·임계 tone·메모) + `OpsStatusPanels`. 값 계산은 앱 |
| Map ETL 요약(두 plane) | Map `{ops}/overview` | — | 앱: PinVi BFF가 Map `{ops}` 응답을 중계해 공용 화면을 한 번 더 그린다(새 공용 계약 불필요) |
| provider import job 표(상태 필터·진행률·stage) | 없음 | G7 | 보강: `WorkItemList`(Map work item 중계) |
| 의존 API 카드(상태·지연 ms·메시지) | `DependencyHealthList`(상태만) | G9 | 보강: `OpsDependencyStatus.label`·`latency_ms`·`detail`(가린 한 줄) |
| Docker 수집 상태 카드 | 없음 | G9 | 앱: `OpsStatusPanel` 하나(상태·지연·수집 수) |
| Docker 컨테이너 표(id·이름·서비스·이미지·상태·health) | `ResourceBoard` 컨테이너 | G9 | 보강: `OpsContainer.container_id`·`image`·`service`·`status_text` |
| Map 로그·인바운드 요청 중계(logger·method·path·최소 상태 필터) | `LogExplorer`·`InboundRequestTable`·`useOpsCursorList` | — | 이미 공용. logger는 `q` 검색으로 덮는다 |
| 요청 타임라인(원천별 degraded → partial) | `RequestTimeline` + `log_query` 병합 | — | 이미 공용(`meta.sources`) |

### 2.6 백엔드

| 옛 구현 | 공용 대응 | 공백 ID | 처리 |
|---|---|---|---|
| Map `ops_dagster_reads.py`(계약 두 개, 경로 `/run-details/{id}`), PinVi `ops.py` 읽기 route 16개 | 없음(모델만) | G10 | 보강: `build_ops_read_router(readers=…)` — 설계 §4.1 경로표·envelope·cursor 오류·권한을 공용으로, 조회 몸체는 앱 reader |
| 앱 고유 동작(cron override·request·policy·preview) | `build_action_router`는 표준 tier만 | G1 | 보강: `extra_tiers`(확장 동작 `x.<app>.<name>`), 표준 동작 추가(§3.1), dry-run 지원 동작 판정 수정 |
| `dataset.refresh` dry-run이 router에서 늘 `DRY_RUN_UNSUPPORTED` | — | G1 | 수정: router가 `dry_run_actions`로 지원 여부를 넘긴다 |

## 3. 보강 설계

### 3.1 동작(G1·G2·G6)

표준 동작에 다음을 더한다(기본 tier).

| action | tier | params | 비고 |
|---|---|---|---|
| `sensor.reset` | 2 | — | UI 라벨만 있던 것을 표준으로. Dagster `resetSensor` |
| `schedule.set_cron` | 2 | `cron` | 운영 override 저장. 저장·reload는 앱 |
| `schedule.clear_cron` | 2 | — | override 제거 |
| `request.create` | 1 | 앱 명세 | dry-run 지원(`DRY_RUN_ACTIONS`). 대상 kind `work_item`, id는 앱 범주(`update_request` 등) |
| `request.cancel` | 2 | — | best-effort 취소. 같은 대상의 재시도는 새 키 |
| `request.dispatch` | 1 | — | 대기 작업 즉시 실행 |
| `dataset.policy_update` | 2 | `expected_revision`, `values` | 낙관적 동시성. 충돌 `blocked`(`REVISION_CONFLICT`), 소진 `blocked`(`REVISION_EXHAUSTED`) |

- **확장 동작**: 이름 `x.<app>.<name>`(소문자·숫자·`_`), 앱이 `build_action_router(extra_tiers={...})`로 tier를 선언한다. 표준 이름을 다른 tier로 덮을 수 없다. `ActionAccess.tiers`가 같은 표를 쥔다.
- **대상 재정의**: `OpsAllowedAction.target`이 있으면 UI는 행 대상 대신 그 대상으로 보낸다(스케줄 행의 `job.launch` → job, 데이터셋 행의 `request.create` → work item 범주).
- **매개변수 명세**: `OpsAllowedAction.params: list[OpsActionParam] | None`. 필드 `name`·`label`·`kind`·`required`·`min`·`max`·`max_length`·`max_items`·`options[{value,label,when}]`·`default`·`help`·`when`. `when`은 `{앞선 매개변수 이름: [허용 값…]}`이고 모두 맞을 때만 보이고 보낸다(명세에서 뒤에 오는 매개변수를 가리키면 명세 오류). router는 앱이 준 `param_specs(caller, req)`(그 대상에 내려 준 명세)로 `validate_action_params`를 부르고 어기면 `rejected`(`BAD_PARAMS`·`PARAM_*`)로 거절한다 — **명세를 내려 주는 앱은 `param_specs`를 반드시 준다.** 동작 명세가 있으면 UI 확인 대화 안에 입력 칸을 그리고 멱등 키 하나당 처음 보낸 값을 고정한다. 화면 `params`(행 문맥)와 대화 입력은 합쳐 보낸다(대화 입력이 우선).
- **대상별 감사 이력**: `GET {ops}/actions?target_kind=&target_id=&page_size=&cursor=` → `OpsActionHistory{items: OpsActionRecord[]}`. 현재 주체가 읽을 수 있는 동작만(다른 actor 행은 동작 권한이 있으면 보이되 재생·복구는 불가). cursor는 `ops.cursor`.
- **미리보기 tier**: dry-run은 효과가 없어 확인 단계 없이 받고 감사 행에 tier 0으로 남긴다. 실행기는 `dry_run`을 반드시 지킨다.
- **권한 숨김**: `build_action_router(denied_status=404)`·`build_ops_read_router(denied_status=404)`는 거절과 없음을 같은 `NOT_FOUND`로 답한다(PinVi).
- **운영자 해소**: `POST {ops}/actions/{action_id}/resolve` 본문 `{resolution: "applied"|"not_applied", reason, actor?}`(사유 5~500자, `actor`는 원래 요청자 — 감사 행은 actor·동작 ID로 유일, 없으면 호출자 자신). 미리보기 행은 대상이 아니다(`ACTION_NOT_RESOLVABLE`). `unknown`만 대상이고, 결과는 `applied` → `accepted`(효과는 모름이라 `effect` 없음), `not_applied` → `blocked`(`OPERATOR_CONFIRMED_NOT_APPLIED`). 해소자는 그 동작 권한이 필요하고, 다른 계정의 동작은 모든 기록을 보는 계정(`ActionAccess.all_actors`)만 확정한다. 나머지에게는 없는 동작과 같은 404로 답한다. 감사 행에 `resolved_by = 'operator'`·`resolution_actor`·`resolution_reason`(가림)을 남기고 원장 `action` 이벤트를 낸다. DDL은 `store_patch_sql`이 더한다(**앱은 배포 전 patch migration 필요**).
- **Dagster 실행기**: `DagsterActions`가 `schedule.reset`·`sensor.reset`·`location.reload`·`job.launch`를 더 실행한다. `job.launch`는 앱이 준 `launchable: Mapping[job_name, LaunchSpec]`(run config·tags) 안의 job만 `launchIdempotentRun`(제출 키 = `dagster_submission_key(위치, actor, action_id)`)으로 보내고 run tag `kortravel/action_id`·`kortravel/actor`를 단다. 같은 키 재전송은 Dagster가 같은 run을 돌려준다. `observe`는 두 tag로 run을 찾아 확정한다. Dagster가 확정적으로 거절한 형식만 `blocked`, 그 밖의 오류 형식은 `unknown`이다. `location.reload`는 다시 읽은 위치가 로드 오류면 `blocked`(`LOCATION_LOAD_FAILED`).

### 3.2 작업 단위 `OpsWorkItem`(G7)

`GET {ops}/work-items`(필터는 앱: `kind`·`status`·차원·기간 등, cursor) · `GET {ops}/work-items/{kind}/{id}` · `GET {ops}/work-items/{kind}/{id}/events`(`min_level`·cursor). capability `work_items`.

- `OpsWorkItem`: `kind`·`item_id`·`label`·`status`(`queued`·`running`·`done`·`failed`·`cancelled`·`canceling`, 레지스트리 `work_item` domain)·`created_at`·`started_at`·`finished_at`·`actor`·`priority`·`progress{ratio, stage}`·`dimensions[]`·`summary`·`run{run_id, status}`·`parent`·`error{code, message}`·`cancellation{state, reason, unresolved, retryable}`·`allowed_actions`.
- `OpsWorkItemDetail`: `item` + `members[]`(키·라벨·상태·run·오류 코드·문구) + `related[]`(관계 `parent`·`child`·`projected`·`batch`·`run`·`request` 등, kind·id·label) + `payload`(가린 JSON) + `events`/`events_next_cursor`.

### 3.3 데이터셋(G8)

- `OpsDatasetItem` 추가: `dimensions[]`, `next_run_at`, `schedule_names`, `issues`, `active_work_item`·`latest_work_item`(`OpsWorkItemRef{kind,item_id,status}`), `policy.enabled`·`policy.summary`.
- `GET {ops}/datasets/{dataset_key}` → `OpsDatasetDetail{item, scopes[], recent_work_items[], recent_events[], policy_document}`.
- `OpsPolicyDocument{revision: Seq|null, fields: OpsActionParam[], values, editable, disabled_reason}`. `values`는 보이는 필드 전체 문서이고 비운 선택 필드는 `null`(지움), 조건으로 숨은 필드는 보내지 않는다(서버가 지운다). `PolicyEditor`는 기준 revision의 초안을 쥐고, 서버 revision이 바뀌면 초안을 지우지 않고 "서버 값 기준으로 rebase(내가 바꾼 필드만 유지)"·"서버 값 다시 불러오기"를 고르게 한다. 저장은 `dataset.policy_update`(params `expected_revision`·`values`).

### 3.4 상태 패널·카탈로그·의존성(G9)

- `OpsStatusPanel{key, label, state(ok·warning·error·unknown), checked_at, metrics[{key,label,value,unit,tone}], notes[], details}`; `GET {ops}/panels` → `OpsStatusPanelList`. capability `panels`.
- `OpsCodeLocation.dagster_version`·`missing[{kind,name}]`, `OpsCatalogJob.registered`.
- `OpsDependencyStatus.label`·`latency_ms`, `OpsContainer.image`·`service`·`status_text`.

### 3.5 읽기 router(G10)

`build_ops_read_router(readers: OpsReaders, *, authenticate, request_id)`는 설계 §4.1 읽기 경로 중 앱이 reader를 준 것만 등록한다. reader는 `async (request, principal, query) -> OpsReadResult(data, page, sources, live_cursor, ledger_id)`이고 router가 envelope·`duration_ms`·`generated_at`·`Cache-Control: no-store`·problem+json(`NOT_FOUND`·`CURSOR_TAMPERED`·`SOURCE_UNAVAILABLE`)을 맞춘다. 조회 몸체(Dagster GraphQL·앱 DB)는 앱 소유로 남는다 — Map의 `dagster_query_service`·PinVi의 `ops_dagster`가 reader가 된다.

## 4. 이관 때 앱이 할 일

### Map

1. migration: `store_patch_sql(cfg)`(운영자 해소 열·대상 색인). 앱 배포 전에 실행.
2. 읽기: `ops_dagster_reads.py`·`ops_pipeline.py` 읽기를 reader로 감싸 `build_ops_read_router`에 넣는다. `/run-details/{id}`는 계약 경로 `/dagster/runs/{id}`로.
3. 쓰기: 스케줄 PATCH·command → `schedule.set_cron`·`schedule.clear_cron`·`job.launch`(target 재정의)·`schedule.reset`. claim resolve → `actions/{id}/resolve`. 옛 `dagster_schedule_active_claims`·`claim_resolutions` 표는 공용 감사 행으로 대체(데이터 이전 불필요 — 진행 중 claim이 없을 때 전환).
4. 갱신 요청: `request.create`(scope 6종을 `OpsActionParam` 명세로, catalog 선택지는 `options[].when`), preview는 dry-run, MOIS precheck는 `disabled_reason` + 서버 재검사. cancel·run-now → `request.cancel`·`request.dispatch`.
5. 실행 목록·상세 → `work-items` reader(import_job·update_request를 kind로). "새 N건"은 앱 질의.
6. 데이터셋: 행에 `dimensions`(provider·dataset·sync_scope·operation)·`issues`·`next_run_at`·`active_work_item`, 상세 reader, 정책 PUT → `dataset.policy_update`, fixture 미리보기 → `x.map.dataset_preview` + `DatasetDetail` `extraPanels`.
7. 화면: `ScheduleBoard`(selectedKey), `WorkItemList`·`WorkItemDetail`, `DatasetFreshness`·`DatasetDetail`·`PolicyEditor`, `ActionHistory`, `createOpsActionStateStore({ storage: sessionStorage, owner })`. 스케줄 행에서 `TARGET_UNRESOLVED`를 받으면 problem의 `blocking_action_id`로 그 스케줄의 `ActionHistory`(대상 감사 이력)를 열어 관리자가 다른 계정의 동작도 확정할 수 있게 잇는다(버튼 옆 확정은 자기 요청만). `blocking_action_id`가 없으면 관리자가 처리해야 한다는 문구만 보인다. `build_action_router(unresolved_conflicts=UNRESOLVED_SAME_SCHEDULE, param_specs=…)`. 옮긴 뒤 옛 `ops/pipeline`·`ops/datasets` 파일과 route를 지운다.

### PinVi

1. migration: `store_patch_sql(cfg)`.
2. `/admin/etl`: 정적 등록부 비교를 `registered`·`missing`으로, outbox·보존·archive 요약을 `GET {ops}/panels` + `OpsStatusPanels`로, import job 표를 Map work item 중계 + `WorkItemList`로.
3. `/admin/system`: 의존 API를 `{ops}/dependencies`(`label`·`latency_ms`) + `DependencyHealthList`로, 컨테이너 표를 `{ops}/resources` 컨테이너(`image`·`service`·`status_text`) + `ResourceBoard`로.
4. 이미 안 쓰는 `services/admin_request_timeline.py`를 지운다(공용 `log_query` 병합이 대체).
5. 옛 `admin_etl.py` probe는 카탈로그 reader로 줄인다.

## 5. 이 PR 밖에 남는 것

- Dagster GraphQL 읽기 몸체(카탈로그·실행 상세·이벤트·스케줄)의 공용 구현. Map·PinVi 구현이 서로 다르고 정체·실패 사슬 계산이 앱 원장에 묶여 있어 reader 경계까지만 공용화했다. 두 앱이 reader를 채택한 뒤 같은 몸체를 비교해 다음 단계에서 올린다.
- Map 스케줄 탭의 "페이지 전체 잠금"은 서버 대상 잠금(`TARGET_UNRESOLVED`)과 탭 안 동작별 잠금으로 대체했다. 다른 스케줄까지 함께 막지는 않는다(대상이 다르면 독립).
- select 선택지·조건 비교는 문자열 값 기준이다. number 매개변수를 조건으로 쓰면 JS·Python의 숫자 표기가 다를 수 있어(`1.0`·`1e-7`) 조건에는 select·boolean·text만 쓴다.
