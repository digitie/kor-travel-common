// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// `@kor-travel/ui/ops` — 운영 콘솔 공용 프리미티브(설계 docs/architecture/ops-console.md).
// 클라이언트 컴포넌트는 각 파일이 "use client"를 갖는다. 이 barrel에는 지시문을 두지 않아
// 레지스트리·가림·시각 표기 같은 순수 함수를 서버 컴포넌트에서도 쓸 수 있다.
// ticket 발급기는 서버 전용이라 `@kor-travel/ui/ops-ticket`으로 따로 둔다.

export * from "./ops-contract.js";
export * from "./ops-status.js";
export { OPS_REDACTION_RULES, isSensitiveKey, pyStrip, redactText, redactUrl, redactValue, toJsonValue } from "./ops-redaction.js";
export type { OpsRedactionPattern, OpsRedactionRules } from "./ops-redaction.gen.js";
export * from "./ops-time-format.js";
export * from "./ops-time.js";
export * from "./ops-badges.js";
export * from "./ops-filter-bar.js";
export * from "./ops-cursor-pager.js";
export * from "./ops-json.js";
export * from "./ops-confirm.js";
export * from "./ops-action-button.js";
export * from "./ops-live-client.js";
export * from "./ops-live.js";
export * from "./ops-explorer-model.js";
export * from "./ops-explorer-parts.js";
export * from "./ops-log-viewer.js";
export * from "./ops-call-tables.js";
export * from "./ops-dependency-health.js";
export * from "./ops-request-explorer.js";
export * from "./ops-request-timeline.js";
