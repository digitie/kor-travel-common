// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// 운영 계약 TS 타입은 Pydantic JSON Schema 스냅샷에서 생성한다. 다시 생성한 결과가 커밋본과 같아야 한다.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { readOpsContractSchema, renderOpsContract } from "../scripts/gen-ops-contract.mjs";
import { OPS_CONTRACT_VERSION } from "../src/ops-contract";

describe("운영 계약 생성 drift", () => {
  it("생성기를 다시 돌리면 커밋된 파일과 바이트 단위로 같다", () => {
    const committed = readFileSync(new URL("../src/ops-contract.gen.ts", import.meta.url), "utf8");
    expect(renderOpsContract(readOpsContractSchema())).toBe(committed);
  });
  it("스키마의 모든 $defs가 타입으로 나온다", () => {
    const schema = readOpsContractSchema() as { $defs: Record<string, unknown>; "x-ops-contract": number };
    const generated = renderOpsContract(schema) as string;
    for (const name of Object.keys(schema.$defs)) expect(generated).toContain(`export type ${name} = `);
    expect(OPS_CONTRACT_VERSION).toBe(schema["x-ops-contract"]);
  });
  it("선택 필드는 `?:`, 필수 필드는 그대로, null 허용은 합집합으로 옮긴다", () => {
    const out = renderOpsContract({
      $defs: { Sample: { type: "object", required: ["a"], properties: {
        a: { type: "string" },
        b: { anyOf: [{ type: "integer" }, { type: "null" }] },
        c: { type: "object", additionalProperties: { type: "string" } },
        d: { type: "array", items: { $ref: "#/$defs/Other" } },
        e: { enum: ["x", "y"] },
        f: { const: "k" },
        g: { type: "object", additionalProperties: true },
      } } },
    }) as string;
    expect(out).toContain("  a: string;\n");
    expect(out).toContain("  b?: number | null;\n");
    expect(out).toContain("  c?: Record<string, string>;\n");
    expect(out).toContain("  d?: Array<Other>;\n");
    expect(out).toContain('  e?: "x" | "y";\n');
    expect(out).toContain('  f?: "k";\n');
    expect(out).toContain("  g?: Record<string, unknown>;\n");
  });
});
