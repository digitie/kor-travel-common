// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// `@kor-travel/ui/ops` — 운영 콘솔 공용 프리미티브(설계 docs/architecture/ops-console.md).
// 클라이언트 컴포넌트는 각 파일이 "use client"를 갖는다. 이 barrel에는 지시문을 두지 않아
// 레지스트리·가림·시각 표기 같은 순수 함수를 서버 컴포넌트에서도 쓸 수 있다.
// ticket 발급기는 서버 전용이라 `@kor-travel/ui/ops-ticket`으로 따로 둔다.

export * from "./ops-contract.js";
export * from "./ops-status.js";
export * from "./admin-status.js";
export * from "./admin-logout.js";
export { OPS_REDACTION_RULES, isSensitiveKey, pyStrip, redactText, redactUrl, redactValue, toJsonValue } from "./ops-redaction.js";
export type { OpsRedactionPattern, OpsRedactionRules } from "./ops-redaction.gen.js";
export * from "./ops-time-format.js";
export * from "./ops-time.js";
export * from "./ops-badges.js";
export * from "./ops-filter-bar.js";
export * from "./ops-cursor-pager.js";
export { JsonModal, JsonViewer, toRedactedJson, type RedactedJson } from "./ops-json.js";
export * from "./ops-confirm.js";
export * from "./ops-action-button.js";
export * from "./ops-live-client.js";
export * from "./ops-live.js";
export * from "./ops-explorer-model.js";
export * from "./ops-explorer-parts.js";
export * from "./ops-log-viewer.js";
export * from "./ops-static-log.js";
export * from "./ops-log-console.js";
export * from "./ops-log-adapter.js";
export type { OpsLogQuery, OpsConsoleLogs, OpsConsoleTimeline, OpsLogConsoleProps } from "./ops-log-console-model.js";
export * from "./ops-call-tables.js";
export * from "./ops-dependency-health.js";
export * from "./ops-request-explorer.js";
export * from "./ops-request-timeline.js";
// 파이프라인 쪽 화면 부품(설계 §3.2 화면 1~7, §12).
export * from "./ops-contract-pipeline.js";
export * from "./ops-screen-parts.js";
export * from "./ops-overview.js";
export * from "./ops-dagster-catalog.js";
export * from "./ops-job-detail.js";
export * from "./ops-run-detail.js";
export * from "./ops-failure-inbox.js";
export * from "./ops-schedule-board.js";
export * from "./ops-dataset-freshness.js";
export * from "./ops-action-state.js";
export * from "./ops-resource-board.js";
export * from "./ops-resource-screen.js";
export * from "./ops-navigation.js";
export * from "./ops-dashboard.js";
export * from "./ops-session.js";
export * from "./ops-call-adapter.js";
export * from "./ops-query.js";
export * from "./ops-log-workspace.js";
export * from "./ops-readers.js";
export * from "./ops-run-events.js";
export * from "./ops-action-adapter.js";
export * from "./ops-sample-reader.js";
// 화면 동등성 보강(docs/architecture/ops-console-parity.md).
export * from "./ops-action-params.js";
export * from "./ops-params-form.js";
export * from "./ops-action-history.js";
export * from "./ops-action-resolve.js";
export * from "./ops-work-items.js";
export * from "./ops-status-panels.js";
export * from "./ops-dataset-detail.js";
export * from "./ops-policy-editor.js";
