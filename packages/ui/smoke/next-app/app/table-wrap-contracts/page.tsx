// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import type { ReactNode } from "react";
import "@kor-travel/ui/dagster.css";
import {
  ActionHistory, DagsterCatalog, DatasetDetail, DatasetFreshness, FailureInbox, InboundRequestTable, JobDetail, LogExplorer, OutboundCallTable,
  OutboundTargetTable, RunDetail, ScheduleBoard, WorkItemDetail, WorkItemList,
  type OpsActionHandlers, type OpsActionRecord, type OpsCallRecord, type OpsDagsterCatalog, type OpsDatasetDetail, type OpsDatasetItem, type OpsFailureSignature,
  type OpsJobDetail, type OpsLogRecord, type OpsMeta, type OpsRunDetail, type OpsRunEvent, type OpsScheduleItem, type OpsWorkItem, type OpsWorkItemDetail,
} from "@kor-travel/ui/ops";
import { AddressRefreshPanel } from "@kor-travel/ui/address-refresh";
import { BackupHistoryTable } from "@kor-travel/ui/backup-restore";
import type { BackupHistoryRow } from "@kor-travel/ui/backup-restore-model";
import { DagsterOperations } from "@kor-travel/ui/dagster-operations";
import { AuthEventTable, PublicApiKeyPanel } from "@kor-travel/ui/settings";
import { VirtualTable, type ColumnDef } from "@kor-travel/ui/virtual-table";

// 휴대폰 폭에서 공용 표의 칸이 글자마다 꺾이는지 보는 자료다. 이름과 숫자는 모두 가짜다.
const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
const none = () => undefined;
const done = async () => undefined;
const meta: OpsMeta = { request_id: "r1", duration_ms: 5, generated_at: ago(0), sources: [] };
const actions: OpsActionHandlers = { run: async () => ({ result: "accepted" }), checkStatus: async () => ({ result: "unknown" }) };
const pager = { hasPrev: false, nextCursor: null, onFirst: none, onNext: none };
const RUN = "5f0c1a2b-1111-4222-8333-444455556666";
const LONG = "원천이 요청을 거절해서 다음 회차에 다시 받기로 했습니다";

const failure: OpsFailureSignature = {
  signature: "v1:9c2e51d0a4b7", state: "open", job_keys: ["places:hours_sync", "places:photo_sync"], reason: "STEP_FAILURE", step_key: "fetch_hours",
  error_class: "httpx.HTTPStatusError", sqlstate: null, upstream: "places-api:4xx", first_seen_at: ago(60 * 24 * 12), last_seen_at: ago(0), count_24h: 4,
  count_total: 1217, last_run_id: RUN, ack: { by: "admin", at: ago(90), memo: LONG }, mute_until: ago(-600), sample_message: LONG,
  delivery: { channel: "telegram", status: "sent", at: ago(3), error_code: null },
  allowed_actions: [{ action: "failure.ack", tier: 0, disabled_reason: null }, { action: "failure.mute", tier: 2, disabled_reason: null }],
};

const schedule: OpsScheduleItem = {
  name: "place_hours_hourly", kind: "schedule", job_key: "places:hours_sync", status: "RUNNING", default_status: "STOPPED", cron: "20 4 * * *", timezone: "Asia/Seoul",
  flags: { override: true, overdue: true }, holds: [{ kind: "freeze", reason_code: "PROD_FREEZE", since: ago(120), until: null, source: "example.freeze" }],
  last_tick: { status: "SKIPPED", at: ago(80), run_id: null, error_code: null }, next_tick_at: ago(-45), src_ver: "1",
  allowed_actions: [{ action: "schedule.stop", tier: 1, disabled_reason: null }, { action: "schedule.reset", tier: 2, disabled_reason: null }],
};

const dataset: OpsDatasetItem = {
  dataset_key: "places.hours|all", label: "장소 영업시간", state: "stale", flags: { quarantined: true, cooldown: true, quota_exhausted: false },
  policy: { revision: 7, expected_interval_ms: 10_800_000, sla_ms: 14_400_000, enabled: false, summary: "대상을 고른 갱신은 막음" },
  actual: { last_success_at: ago(400), last_attempt_at: ago(30), observed_interval_p50_ms: 10_900_000 },
  consecutive_failures: 2, cooldown_until: ago(-30), quota: { used: 9800, limit: 10_000, resets_at: ago(-300) }, completeness: { ratio: 0.97, quarantined_rows: 12 },
  allowed_actions: [{ action: "dataset.refresh", tier: 1, disabled_reason: null }, { action: "dataset.refresh", dry_run: true, tier: 0, disabled_reason: null }],
  dimensions: [{ key: "provider", label: "제공자", value: "장소 원천" }, { key: "sync_scope", label: "범위", value: "전국" }],
  next_run_at: ago(-60), schedule_names: ["place_hours_hourly"], issues: { open_count: 2, severity_counts: { high: 1, low: 1 } },
  active_work_item: { kind: "update_request", item_id: "0f3c9a1b-0000-4000-8000-000000000001", status: "running" },
};

const datasetDetail: OpsDatasetDetail = {
  item: dataset, recent_work_items: [], recent_events: [{ log_id: "e1", at: ago(4), level: "ERROR", step_key: null, event: "fetch.failed", message: LONG }],
  scopes: [{ key: "seoul", label: "서울특별시 종로구", state: "stale", last_success_at: ago(400), last_failure_at: ago(20), consecutive_failures: 3, eligible_after: ago(-30), cursor: { page: 4 } }],
  policy_document: { revision: "5", fields: [], values: {}, editable: false },
};

const work: OpsWorkItem = {
  kind: "update_request", item_id: "11111111-aaaa-4000-8000-000000000001", label: "장소 영업시간 다시 받기", status: "running", created_at: ago(20), priority: 50, actor: "operator",
  progress: { ratio: 0.5, stage: "저장" }, dimensions: [{ key: "provider", label: "제공자", value: "장소 원천" }], run: { run_id: RUN, status: "STARTED" },
  error: { code: "UPSTREAM_TIMEOUT", message: LONG }, cancellation: { state: "requested" }, allowed_actions: [{ action: "request.cancel", tier: 2 }],
};
// 띄어쓰기 없는 긴 범위. 칩은 칸 안에서 줄을 바꾼다.
const LONG_SCOPE = [{ key: "provider", label: "제공자", value: "sample" }, { key: "dataset", label: "데이터셋", value: "sample_regional_opening_hours_incremental_backfill" }];
const events: OpsRunEvent[] = [{ log_id: "l1", at: ago(9), level: "ERROR", step_key: "fetch_hours", event: "fetch.failed", message: LONG }];
const workDetail: OpsWorkItemDetail = {
  item: work, related: [], payload: {},
  members: [{ key: "m1", label: "서울특별시 종로구 장소", status: "failed", run_id: RUN, error: { code: "E1", message: LONG } }],
  events,
};

const history: OpsActionRecord = {
  action: "failure.mute", action_id: "0f3c9a1b-0000-4000-8000-000000000002", actor: "operator", attempt: 2, created_at: ago(50), updated_at: ago(49), dry_run: true,
  reason: LONG, reason_code: "COOLDOWN", resolution_actor: "admin", resolution_reason: LONG, resolved_by: "operator", result: "unknown", state: "done",
  target: { kind: "failure_signature", id: failure.signature }, tier: 2,
};

const catalog: OpsDagsterCatalog = { locations: [{
  name: "places", load_status: "LOADED", error_code: null, updated_at: ago(5), asset_count: 118, schedule_count: 9, sensor_count: 6, assets_stale: 3,
  jobs: [{ job_key: "places:hours_sync", name: "hours_sync", label: "장소 영업시간 받기", last_runs: [{ run_id: RUN, status: "FAILURE", started_at: ago(70), duration_ms: 1000 }],
    stats_7d: { runs: 42, success_rate: 0.952, avg_ms: 790_000, p95_ms: 1_210_000 }, next_run_at: ago(-60), schedule_names: ["place_hours_hourly"], open_signatures: 1 }],
}] };

// 최근 20회를 모두 채운 줄. 실행 링크가 있으면 막대마다 누르는 자리가 있어 가장 넓다.
const busy: OpsDagsterCatalog = { locations: [{ ...catalog.locations[0]!, jobs: [{ ...catalog.locations[0]!.jobs[0]!,
  last_runs: Array.from({ length: 20 }, (_, index) => ({ run_id: `${RUN.slice(0, -2)}${index + 10}`, status: index % 7 ? "SUCCESS" : "FAILURE", started_at: ago(1500 - index * 70), duration_ms: 790_000 })) }] }] };

const job: OpsJobDetail = {
  job_key: "places:hours_sync", name: "hours_sync", label: "장소 영업시간 받기", location: "places",
  policy: { concurrency_key: "places_api", tags: { team: "places" }, max_runtime_ms: 21_600_000, retry: { max_retries: 3, delay_ms: 30_000 },
    schedules: [{ name: "place_hours_hourly", cron: "20 4 * * *", timezone: "Asia/Seoul", status: "RUNNING" }] },
  stats_7d: { runs: 10, success_rate: 0.9, avg_ms: 60_000, p95_ms: 120_000 }, duration_trend: [], failure_causes: [], failure_total: 0, trigger_distribution: [],
  resource_usage_provided: true, resource_usage: [{ run_id: RUN, started_at: ago(70), max_cpu_pct_per_core: 120, max_rss_bytes: 512_000_000 }], assets: [], allowed_actions: [],
};

const run: OpsRunDetail = {
  run: { run_id: RUN, job_key: "places:hours_sync", status: "FAILURE", created_at: ago(70), started_at: ago(69), ended_at: ago(60), elapsed_ms: 540_000, max_runtime_ms: 21_600_000,
    trigger: { kind: "schedule", name: "place_hours_hourly" }, parent_run_id: null, root_run_id: null, attempt: 1, tags: {}, process: { container: "code-server", pid: 41, host: "example" } },
  steps: [], stall: { suspected: false, basis: "max_runtime", threshold_ms: 21_600_000 }, failure: null, signature: null, same_signature_count_30d: 0, event_cursor: null, allowed_actions: [],
};

const call: OpsCallRecord = {
  call_id: "c1", direction: "outbound", target: "places-api", operation: "getPlaceOpeningHours", method: "GET", url: "https://api.example/places", status: 200, result_code: "00",
  duration_ms: 812, attempt: 1, started_at: ago(4), ended_at: ago(4), request_id: "0f3c9a1b-0000-4000-8000-000000000003", run_id: RUN,
};
const log: OpsLogRecord = { log_id: "g1", at: ago(4), level: "WARNING", source: "system", message: LONG, app: "places", event: "fetch.failed", logger: "places.fetch", request_id: null, run_id: RUN };

const backups: BackupHistoryRow[] = [
  { role: "app", backup_id: "20261224-0300", state: "verified", retention: "pinned", display_name: "places-20261224-0300", profile: "serving-ready", expires_at: ago(-60 * 24 * 30),
    created_at: ago(400), size_bytes: 5_120_000_000, sha256: "0123456789abcdef".repeat(4), schema_revision: "0123_place_hours", dump_format: "directory", file_count: 1204, reason: null, pinned: true },
  { role: "dagster", backup_id: "20261223-0300", state: "unreadable", reason: "manifest를 읽지 못했습니다", created_at: ago(1800), size_bytes: null, sha256: null, schema_revision: null },
];

// 띄어쓰기 없는 이름은 폭이 고정된 칸보다 길 수 있다.
const places = [{ name: "국립아시아문화전당어린이문화원", theme: "비 오는 날 아이와 함께 가기 좋은 실내 전시" }];
const placeColumns: ColumnDef<(typeof places)[number]>[] = [
  { id: "name", header: "이름", meta: { wrap: true, rowHeader: true }, cell: ({ row }) => row.original.name },
  { id: "link", header: "링크", meta: { wrap: true }, cell: ({ row }) => <span className="font-medium">{row.original.name}</span> },
  { id: "theme", header: "주제", meta: { wrap: true }, cell: ({ row }) => row.original.theme },
];

const seconds = (minutes: number) => Math.floor(Date.now() / 1000) - minutes * 60;

function Part({ name, children }: { name: string; children: ReactNode }) {
  return <section data-part={name} className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2"><h2 className="font-semibold">{name}</h2>{children}</section>;
}

export default function Page() {
  return (
    // 옆 메뉴를 펼친 관리 화면처럼 넓은 화면의 폭을 줄인다.
    <div className="lg:pl-64"><main className="mx-auto grid w-full max-w-6xl grid-cols-[minmax(0,1fr)] gap-8 p-4">
      <h1 className="text-lg font-semibold">공용 표의 줄바꿈</h1>
      <Part name="실패"><FailureInbox items={[failure]} meta={meta} filters={{}} onFiltersChange={none} {...pager} actions={actions} links={{ run: () => "#", signature: () => "#", job: () => "#" }} /></Part>
      <Part name="실패(높이 고정)"><FailureInbox items={[failure]} meta={meta} filters={{}} onFiltersChange={none} {...pager} height={320} actions={actions} links={{ run: () => "#" }} /></Part>
      <Part name="실패(긴 job)"><FailureInbox items={[{ ...failure, job_keys: ["places:regional_opening_hours_incremental_backfill_with_photos", "places:photo_sync"] }]} meta={meta} filters={{}} onFiltersChange={none} {...pager} actions={actions} links={{ run: () => "#", job: () => "#" }} /></Part>
      <Part name="긴 이름"><VirtualTable data={places} columns={placeColumns} getRowId={(row) => row.name} ariaLabel="긴 이름" /></Part>
      <Part name="긴 이름(높이 고정)"><VirtualTable data={places} columns={placeColumns} getRowId={(row) => row.name} ariaLabel="긴 이름" virtualized height={240} /></Part>
      <Part name="스케줄"><ScheduleBoard items={[schedule]} meta={meta} actions={actions} holdReasonLabels={{ PROD_FREEZE: "운영 배포 중이라 멈춤" }} /></Part>
      <Part name="스케줄(높이 고정)"><ScheduleBoard items={[schedule]} meta={meta} actions={actions} holdReasonLabels={{ PROD_FREEZE: "운영 배포 중이라 멈춤" }} height={320} /></Part>
      <Part name="데이터셋"><DatasetFreshness items={[dataset]} meta={meta} actions={actions} links={{ workItem: () => "#", issues: () => "#" }} /></Part>
      <Part name="데이터셋(숫자 차원은 상태 뒤)"><DatasetFreshness items={[{ ...dataset, dimensions: [...(dataset.dimensions ?? []), { key: "rows", label: "저장한 수", value: "1,234,567" }, { key: "files", label: "파일", value: "89" }] }]} dimensionsAfterState={["rows", "files"]} meta={meta} /></Part>
      <Part name="데이터셋(높이 고정)"><DatasetFreshness items={[dataset]} meta={meta} actions={actions} height={320} links={{ workItem: () => "#", issues: () => "#" }} /></Part>
      <Part name="데이터셋 상세"><DatasetDetail data={datasetDetail} meta={meta} /></Part>
      <Part name="작업"><WorkItemList items={[work]} meta={meta} actions={actions} kindLabels={{ update_request: "갱신 요청" }} links={{ run: () => "#", workItem: () => "#" }} chips={[{ key: "state", label: "상태: 진행 중", onRemove: none }]} /></Part>
      <Part name="작업(높이 고정)"><WorkItemList items={[{ ...work, label: places[0]!.name }]} meta={meta} actions={actions} height={320} links={{ workItem: () => "#" }} /></Part>
      <Part name="긴 범위"><WorkItemList items={[{ ...work, dimensions: LONG_SCOPE }]} meta={meta} actions={actions} /></Part>
      <Part name="긴 범위(높이 고정)"><WorkItemList items={[{ ...work, dimensions: LONG_SCOPE }]} meta={meta} actions={actions} height={320} /></Part>
      <Part name="긴 범위(상세)"><div className="grid max-w-88 grid-cols-[minmax(0,1fr)] gap-4">
        <WorkItemDetail data={{ ...workDetail, item: { ...work, dimensions: LONG_SCOPE } }} meta={meta} />
        <DatasetDetail data={{ ...datasetDetail, item: { ...dataset, dimensions: LONG_SCOPE } }} meta={meta} />
      </div></Part>
      <Part name="작업 상세"><WorkItemDetail data={workDetail} meta={meta} actions={actions} links={{ run: () => "#" }} /></Part>
      <Part name="같은 동작의 다른 이력"><ActionHistory items={[history]} meta={meta} resolve={async () => ({ result: "accepted" })} /></Part>
      <Part name="동작 이력"><ActionHistory items={[history, { ...history, actor: "another-operator", action: "schedule.reset", resolved_by: null, attempt: 1 },
        { ...history, action_id: "place_hours_hourly_refresh_requested_by_operator_20261225_0001", action: "work_item.cancel_and_restart_with_long_action_name", actor_name: "김운영 (야간 당직)", dry_run: false, resolved_by: null }]} meta={meta} resolve={async () => {
          // 시험에서 폭과 초점을 확인한 뒤에만 응답한다.
          await new Promise<void>((done) => window.addEventListener("finish-resolve", () => done(), { once: true }));
          return { result: "accepted" };
        }} /></Part>
      <Part name="job 목록"><DagsterCatalog data={catalog} meta={meta} links={{ job: () => "#", failures: () => "#" }} /></Part>
      <Part name="job 목록(높이 고정)"><DagsterCatalog data={busy} meta={meta} height={320} links={{ job: () => "#", failures: () => "#" }} /></Part>
      <Part name="job 목록(높이 고정, 실행 링크)"><DagsterCatalog data={busy} meta={meta} height={320} links={{ job: () => "#", failures: () => "#", run: () => "#" }} /></Part>
      <Part name="job 상세"><JobDetail data={job} meta={meta} runs={{ ...pager, items: [{ run_id: RUN, job_key: job.job_key, status: "FAILURE", started_at: ago(70), ended_at: ago(60), duration_ms: 600_000, trigger: { kind: "manual" }, signature: failure.signature }] }} /></Part>
      <Part name="실행 이벤트"><RunDetail data={run} meta={meta} events={{ ...pager, items: events, errorsOnly: false, onErrorsOnlyChange: none }} /></Part>
      <Part name="나가는 호출 집계"><OutboundTargetTable targets={[{ target: "places-api", calls: 4821, errors: 31, p95_ms: 812, last_call_at: ago(2), quota: { used: 9800, limit: 10_000 } }]} onSelectTarget={none} /></Part>
      <Part name="나가는 호출"><OutboundCallTable calls={[call, { ...call, call_id: "c2", status: null, result_code: null, error_class: "ConnectTimeout" }]} onOpenCall={none} /></Part>
      <Part name="나가는 호출(상세 링크)"><OutboundCallTable calls={[call]} callHref={() => "#"} /></Part>
      <Part name="들어온 요청"><InboundRequestTable requests={[{ request_log_id: "q1", at: ago(1), route: "/v1/places/{place_id}/nearby", method: "GET", status: 503, duration_ms: 40, actor: "operator", error_code: "UPSTREAM_TIMEOUT", request_id: RUN }]} /></Part>
      <Part name="로그"><LogExplorer sources={["system"]} fetchPage={async () => ({ items: [log], nextCursor: null }) as never} /></Part>
      <Part name="Dagster"><DagsterOperations onRefresh={none} runUrl={() => "#"} scheduleUrl={() => "#"} jobLabel={() => "장소 영업시간 받기"} snapshot={{
        checkedAt: ago(0), runs: [{ runId: RUN, status: "FAILURE", jobName: "hours_sync", startTime: seconds(70), endTime: seconds(60), errorMessage: LONG }],
        repositories: [{ name: "repo", locationName: "places", jobs: ["hours_sync"], assets: [], schedules: [{ name: "place_hours_hourly", status: "RUNNING", cron: "20 4 * * *", jobName: "hours_sync" }],
          sensors: [{ name: "address_refresh_sensor", status: "RUNNING", lastTick: { status: "SKIPPED", timestamp: seconds(5) } }] }],
      }} /></Part>
      <Part name="주소 갱신"><AddressRefreshPanel runHref={() => "#"} /></Part>
      <Part name="백업"><BackupHistoryTable items={backups} caption="백업 목록" columns={["created_at", "role", "name", "size", "revision", "sha256", "state", "profile", "retention", "expires_at", "dump_format"]} /></Part>
      <Part name="로그인 기록"><AuthEventTable rows={[{ id: "1", at: ago(3), type: "login", outcome: "failure", username: "operator", reason: "invalid_credentials", client: "192.0.2.10" }]} /></Part>
      <Part name="공개 키"><PublicApiKeyPanel keys={[{ id: "1", label: "여행 일정 만들기 앱", keyHint: "aaaa01", state: "active", createdAt: ago(9000), scope: "public" }]} onCreate={async () => ({ key: "" })} onRevoke={done} scopeOptions={[{ value: "public", label: "공개 자료 읽기" }]} /></Part>
    </main></div>
  );
}
