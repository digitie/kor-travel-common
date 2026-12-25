// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 파이프라인 쪽 운영 화면(개요·카탈로그·job·실행·실패 알림·스케줄·데이터셋)의 payload 타입.
// 정본은 Python `kortravelcommon.ops.models`이고 모양은 ops-contract.gen.ts(JSON Schema 생성)에 있다.
// 이 파일은 화면 코드가 쓰는 이름(값 집합 alias·합집합)만 둔다 — 모양을 여기서 따로 정의하지 않는다.
import type {
  OpsFailureChainException,
  OpsFailureChainRun,
  OpsFailureChainStep,
  OpsFailureChainUpstream,
  OpsDependencyStatus,
  OpsStallLastEventEvidence,
  OpsStallPgActivityEvidence,
  OpsStallEstimate,
} from "./ops-contract.gen.js";

export type {
  OpsAlertDelivery,
  OpsCatalogJob,
  OpsCodeLocation,
  OpsDagsterCatalog,
  OpsDatasetActual,
  OpsDatasetCompleteness,
  OpsDatasetFlags,
  OpsDatasetItem,
  OpsDatasetList,
  OpsDatasetPolicy,
  OpsFailureAck,
  OpsFailureChainException,
  OpsFailureChainRun,
  OpsFailureChainStep,
  OpsFailureChainUpstream,
  OpsFailureList,
  OpsFailureSignature,
  OpsJobAsset,
  OpsJobDetail,
  OpsJobDurationPoint,
  OpsJobFailureCause,
  OpsJobPolicy,
  OpsJobResourcePoint,
  OpsJobRetryPolicy,
  OpsJobScheduleRef,
  OpsJobStats7d,
  OpsOverviewAction,
  OpsOverviewData,
  OpsOverviewDataset,
  OpsOverviewDatasets,
  OpsOverviewHost,
  OpsOverviewRun,
  OpsOverviewRuns,
  OpsOverviewSignature,
  OpsOverviewSignatures,
  OpsRun,
  OpsRunDetail,
  OpsRunEvent,
  OpsRunFailure,
  OpsRunListItem,
  OpsRunProcess,
  OpsRunStallSummary,
  OpsRunStripItem,
  OpsRunTrigger,
  OpsScheduleFlags,
  OpsScheduleHold,
  OpsScheduleItem,
  OpsScheduleList,
  OpsStallEstimate,
  OpsStallLastEventEvidence,
  OpsStallPgActivityEvidence,
  OpsStep,
  OpsStepAttempt,
  OpsTickSummary,
  OpsTriggerCount,
} from "./ops-contract.gen.js";

/** ISO 8601, `+09:00` offset(M7). */
export type OpsInstant = string;
/** 정수 밀리초. */
export type OpsDurationMs = number;
/** `<code_location>:<job_name>`(앱 안에서 유일). */
export type OpsJobKey = string;

export type OpsRunStatus =
  | "QUEUED" | "NOT_STARTED" | "STARTING" | "STARTED" | "SUSPENDED" | "CANCELING" | "SUCCESS" | "FAILURE" | "CANCELED";
export type OpsStepStatus = "PENDING" | "RUNNING" | "RETRYING" | "SUCCEEDED" | "FAILED" | "SKIPPED";
export type OpsScheduleStatus = "RUNNING" | "STOPPED";
export type OpsFreshnessState = "fresh" | "due" | "stale" | "failing" | "unknown" | "never_run" | "disabled";
export type OpsAlertState = "open" | "acked" | "muted" | "resolved";
/** §2.3 `delivery` domain(+ §8 전달 기록 값 `pending`). */
export type OpsDeliveryStatus = "sent" | "failed" | "suppressed" | "disabled" | "pending";
/** 로그 수준 5단계(§2.2). */
export type OpsRunEventLevel = "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";

/** 원인 사슬 고리. 바깥(run) → 안(upstream) 순서. */
export type OpsFailureChainLink =
  | OpsFailureChainRun | OpsFailureChainStep | OpsFailureChainException | OpsFailureChainUpstream;
export type OpsStallEvidence = OpsStallPgActivityEvidence | OpsStallLastEventEvidence;
export type OpsStallEstimateCode = NonNullable<OpsStallEstimate["estimate"]>;
/** 의존 서비스 상태(`dependency.health` topic과 같은 모양) — `OpsDependencyStatus`. */
export type OpsDependencyHealth = OpsDependencyStatus;
/** 개요 카드 key. */
export type OpsOverviewCardKey =
  | "open_signatures" | "running_runs" | "stalled_runs" | "sla_exceeded_datasets" | "dependencies" | "host_pressure" | "recent_actions";
