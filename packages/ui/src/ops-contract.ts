// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 계약 타입 진입점. 개별 타입은 Pydantic 정본에서 생성한 ops-contract.gen.ts가 갖는다.
import type { OpsMeta } from "./ops-contract.gen.js";

export * from "./ops-contract.gen.js";

/** 운영 표면 성공 응답(S1 `{data, meta}` + 운영 확장 meta, 설계 §4.2). */
export type OpsEnvelope<T> = { data: T; meta: OpsMeta };
