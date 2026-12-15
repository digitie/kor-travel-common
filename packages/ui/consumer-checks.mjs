// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join, resolve } from "node:path";

const fromWorkspace = createRequire(resolve("package.json"));
const ts = fromWorkspace("typescript");
const fontPath = "@kor-travel/tokens/font.css";

export function sourceFiles(root) {
  const result = [];
  for (const entry of readdirSync(root, { withFileTypes: true })) {
    const file = join(root, entry.name);
    if (entry.isDirectory()) result.push(...sourceFiles(file));
    else if (entry.isFile() && /\.tsx?$/.test(file) && !/\.test\./.test(file)) result.push(file);
  }
  return result;
}

function parseSource(file) {
  return ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest);
}

function hasFontImport(file) {
  if (file.endsWith(".css")) {
    const css = fromWorkspace("postcss").parse(readFileSync(file, "utf8"), { from: file });
    return css.nodes.some(node => {
      if (node.type !== "atrule" || node.name !== "import") return false;
      const match = /^(?:(['"])(.*?)\1|url\(\s*(['"]?)(.*?)\3\s*\))(?:\s|$)/i.exec(node.params);
      return (match?.[2] ?? match?.[4]) === fontPath;
    });
  }
  return parseSource(file).statements.some(node => ts.isImportDeclaration(node)
    && node.moduleSpecifier.text === fontPath && (!node.importClause || valueImports(node).length > 0));
}

function valueImports({ importClause: clause }) {
  if (!clause || clause.isTypeOnly) return [];
  const names = clause.name ? ["default"] : [];
  const bindings = clause.namedBindings;
  if (bindings && ts.isNamespaceImport(bindings)) names.push("*");
  else if (bindings) {
    for (const item of bindings.elements) if (!item.isTypeOnly) names.push((item.propertyName ?? item.name).text);
  }
  return names;
}

// 필수 소비는 최상위 값 import로만 확인한다. 금지 경로는 재내보내기와 지연 로딩까지 검사한다.
function recordImport(node, missing) {
  const names = valueImports(node);
  if (!names.length || !ts.isStringLiteral(node.moduleSpecifier)) return;
  const path = node.moduleSpecifier.text;
  if (path === "react-hook-form" && names.includes("useForm")) missing.delete("useForm");
  if (path === "zustand" || path.startsWith("zustand/")) missing.delete("zustand");
  if ((path === "@kor-travel/ui" || path === "@kor-travel/ui/login-form")
    && (names.includes("LoginForm") || names.includes("AdminLoginPage")))
    missing.delete("@kor-travel/ui/login-form");
  if (path === "@kor-travel/ui/virtual-table" && names.includes("VirtualTable")) missing.delete(path);
  if (path === "@kor-travel/ui/admin-shell" && names.includes("AdminShell")) missing.delete(path);
}

function modulePath(node) {
  let specifier;
  if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) specifier = node.moduleSpecifier;
  else if (ts.isImportEqualsDeclaration(node) && ts.isExternalModuleReference(node.moduleReference))
    specifier = node.moduleReference.expression;
  else if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument)) specifier = node.argument.literal;
  else if (ts.isCallExpression(node) && (node.expression.kind === ts.SyntaxKind.ImportKeyword
    || (ts.isIdentifier(node.expression) && node.expression.text === "require"))) specifier = node.arguments[0];
  return specifier && ts.isStringLiteralLike(specifier) ? specifier.text : undefined;
}

export function checkAdminSources({ roots, font, requireShell = false, disallowFloating = false }) {
  const errors = [];
  const missing = new Set(["useForm", "zustand", "@kor-travel/ui/login-form", "@kor-travel/ui/virtual-table"]);
  if (requireShell) missing.add("@kor-travel/ui/admin-shell");
  for (const file of roots.flatMap(sourceFiles)) {
    const source = parseSource(file);
    if (!source.isDeclarationFile) {
      for (const node of source.statements) if (ts.isImportDeclaration(node)) recordImport(node, missing);
    }
    const violations = new Set();
    function visit(node) {
      const path = modulePath(node);
      if (path?.startsWith("@base-ui/") || (disallowFloating && path?.startsWith("@floating-ui/")))
        violations.add("Base UI 직접 구현 금지");
      if (path && /^@tanstack\/react-(?:table|virtual)(?:\/|$)/.test(path))
        violations.add("공통 table 계약 사용 필요");
      if ((ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node))
        && ts.isIdentifier(node.tagName) && node.tagName.text === "table")
        violations.add("공통 VirtualTable 사용 필요");
      ts.forEachChild(node, visit);
    }
    visit(source);
    for (const message of violations) errors.push(file + ": " + message);
  }
  for (const check of missing) errors.push("필수 공통 소비 또는 폼/상태 사용 누락: " + check);
  if (!hasFontImport(font)) errors.push("공통 Pretendard CSS 사용 필요");
  return errors;
}
