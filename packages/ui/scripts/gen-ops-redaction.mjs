// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 가림 규칙 정본(kortravelcommon/ops/redaction.json)을 src/ops-redaction.gen.ts 상수로 옮긴다.
// 실행: node packages/ui/scripts/gen-ops-redaction.mjs (drift 시험이 같은 함수를 다시 부른다)
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const rulesUrl = new URL("../../py/kor-travel-common/src/kortravelcommon/ops/redaction.json", import.meta.url);
const outUrl = new URL("../src/ops-redaction.gen.ts", import.meta.url);

/** 규칙 객체 → 생성 파일 본문(결정적). */
export function renderOpsRedaction(rules) {
  return [
    "// SPDX-License-Identifier: GPL-3.0-or-later",
    "// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)",
    "// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-redaction.mjs가",
    "// packages/py/kor-travel-common/src/kortravelcommon/ops/redaction.json에서 만든다.",
    "",
    "export type OpsRedactionPattern = { name: string; pattern: string; flags: string; replace?: string; requires?: readonly string[]; skip_infra_ipv4?: boolean; pre_url?: boolean };",
    "",
    "export type OpsRedactionRules = {",
    "  schema: string;",
    "  comment?: string;",
    "  replacement: string;",
    "  pii_replacement: string;",
    "  key_substrings: readonly string[];",
    "  key_exact: readonly string[];",
    "  contract_allow_keys: readonly string[];",
    "  query_param_exact: readonly string[];",
    "  query_param_suffixes: readonly string[];",
    "  query_value_min_opaque_length: number;",
    "  url_host_placeholder: string;",
    "  url_userinfo_placeholder: string;",
    "  infra_ipv4_cidrs: readonly string[];",
    "  url_pattern: string;",
    "  relative_url_pattern: string;",
    "  value_patterns: readonly OpsRedactionPattern[];",
    "  pii_patterns: readonly OpsRedactionPattern[];",
    "};",
    "",
    `export const OPS_REDACTION_RULES: OpsRedactionRules = ${JSON.stringify(rules, null, 2)};`,
    "",
  ].join("\n");
}

export function readOpsRedactionRules() {
  return JSON.parse(readFileSync(rulesUrl, "utf8"));
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  writeFileSync(outUrl, renderOpsRedaction(readOpsRedactionRules()));
  console.log("ops-redaction.gen.ts 생성");
}
