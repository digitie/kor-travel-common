// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 계약 JSON Schema 스냅샷(src/ops-contract.schema.json, Pydantic 생성 정본)의 `$defs`를
// TypeScript 타입(src/ops-contract.gen.ts)으로 옮긴다. 스냅샷에 실제로 있는 구문만 다룬다.
// 실행: node packages/ui/scripts/gen-ops-contract.mjs (drift 시험이 같은 함수를 다시 부른다)
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const schemaUrl = new URL("../src/ops-contract.schema.json", import.meta.url);
const outUrl = new URL("../src/ops-contract.gen.ts", import.meta.url);

const identifier = /^[A-Za-z_$][A-Za-z0-9_$]*$/;

function comment(text, indent) {
  if (!text) return "";
  const body = String(text).replaceAll("*/", "*\\/").split("\n");
  if (body.length === 1) return `${indent}/** ${body[0]} */\n`;
  return `${indent}/**\n${body.map((line) => `${indent} * ${line}`.trimEnd()).join("\n")}\n${indent} */\n`;
}

function refName(ref) {
  const prefix = "#/$defs/";
  if (!ref.startsWith(prefix)) throw new Error(`지원하지 않는 $ref: ${ref}`);
  return ref.slice(prefix.length);
}

function typeOf(schema, indent) {
  if (schema.$ref) return refName(schema.$ref);
  if (schema.anyOf) return schema.anyOf.map((item) => typeOf(item, indent)).join(" | ");
  if ("const" in schema) return JSON.stringify(schema.const);
  if (schema.enum) return schema.enum.map((item) => JSON.stringify(item)).join(" | ");
  switch (schema.type) {
    case "string": return "string";
    case "integer":
    case "number": return "number";
    case "boolean": return "boolean";
    case "null": return "null";
    case "array": return `Array<${schema.items ? typeOf(schema.items, indent) : "unknown"}>`;
    case "object": return objectType(schema, indent);
    default: throw new Error(`지원하지 않는 schema: ${JSON.stringify(schema)}`);
  }
}

function objectType(schema, indent) {
  if (schema.properties) {
    const required = new Set(schema.required ?? []);
    const inner = `${indent}  `;
    const lines = Object.entries(schema.properties).map(([name, prop]) => {
      const key = identifier.test(name) ? name : JSON.stringify(name);
      const optional = required.has(name) ? "" : "?";
      return `${comment(prop.description, inner)}${inner}${key}${optional}: ${typeOf(prop, inner)};\n`;
    });
    return `{\n${lines.join("")}${indent}}`;
  }
  const extra = schema.additionalProperties;
  if (extra && typeof extra === "object") return `Record<string, ${typeOf(extra, indent)}>`;
  return "Record<string, unknown>";
}

/** 스키마 객체 → 생성 파일 본문(결정적). */
export function renderOpsContract(schema) {
  const version = schema["x-ops-contract"];
  let out = "// SPDX-License-Identifier: GPL-3.0-or-later\n";
  out += "// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)\n";
  out += "// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-contract.mjs가 ops-contract.schema.json에서 만든다.\n\n";
  if (version !== undefined) out += `/** 운영 계약 버전(\`ops_contract\`). */\nexport const OPS_CONTRACT_VERSION = ${JSON.stringify(version)} as const;\n\n`;
  for (const [name, def] of Object.entries(schema.$defs)) {
    out += `${comment(def.description, "")}export type ${name} = ${typeOf(def, "")};\n\n`;
  }
  return out.replace(/\n+$/, "\n");
}

export function readOpsContractSchema() {
  return JSON.parse(readFileSync(schemaUrl, "utf8"));
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  writeFileSync(outUrl, renderOpsContract(readOpsContractSchema()));
  console.log("ops-contract.gen.ts 생성");
}
