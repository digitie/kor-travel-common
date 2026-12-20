// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 소비자 셸 파일에서 서비스 프로필 누락·오지정·명시적 surface를 찾는다.
import { readFileSync } from "node:fs";
import ts from "typescript";

const [service, ...files] = process.argv.slice(2);
const css = readFileSync(new URL("../packages/tokens/tokens.css", import.meta.url), "utf8");
const services = Array.from(css.matchAll(/\[data-kt-service="([a-z-]+)"\]/g), match => match[1]);
if (!services.includes(service) || !files.length) {
  console.error(`사용법: node tools/check_admin_rail.mjs <${services.join("|")}> <셸.tsx> ...`);
  process.exit(2);
}

for (const file of files) {
  const source = ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  let count = 0;
  function visit(node) {
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      const props = new Map();
      for (const attr of node.attributes.properties) {
        if (!ts.isJsxAttribute(attr)) continue;
        const init = attr.initializer;
        const value = init && ts.isJsxExpression(init) ? init.expression : init;
        props.set(attr.name.getText(source), value && ts.isStringLiteralLike(value) ? value.text : undefined);
      }
      if (props.has("railTone") || props.has("railService") || node.tagName.getText(source) === "AdminShell") {
        count++;
        if (props.get("railService") !== service || (props.has("railTone") && props.get("railTone") !== "brand")) {
          const { line } = source.getLineAndCharacterOfPosition(node.getStart(source));
          console.error(`${file}:${line + 1} railService="${service}" 및 brand 색조가 필요합니다`);
          process.exitCode = 1;
        }
      }
    }
    ts.forEachChild(node, visit);
  }
  visit(source);
  if (!count || source.parseDiagnostics.length) {
    console.error(`${file}에서 관리자 셸을 확인하지 못했습니다`);
    process.exitCode = 1;
  }
}
