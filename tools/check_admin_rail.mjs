// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 소비자 셸 파일에서 서비스 프로필 누락·오지정·명시적 surface를 찾는다.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import ts from "typescript";

const [service, ...files] = process.argv.slice(2);
const css = readFileSync(new URL("../packages/tokens/tokens.css", import.meta.url), "utf8");
const services = Array.from(css.matchAll(/\[data-kt-service="([a-z-]+)"\]/g), match => match[1]);
if (!services.includes(service) || !files.length) {
  console.error(`사용법: node tools/check_admin_rail.mjs <${services.join("|")}> <셸.tsx> ...`);
  process.exit(2);
}

// 앱마다 가장 가까운 tsconfig의 extends와 paths를 따른다. 셸에서 도달하는
// 소스만 읽고 외부 패키지의 선언 타입을 실행 시 값의 근거로 삼지 않는다.
function shellProgram(file) {
  const config = ts.findConfigFile(dirname(file), ts.sys.fileExists);
  let options = {};
  if (config) {
    const result = ts.readConfigFile(config, ts.sys.readFile);
    if (result.error) return;
    const parsed = ts.parseJsonConfigFileContent(
      { ...result.config, files: [file], include: [] }, ts.sys, dirname(config), {}, config,
    );
    if (parsed.errors.length) return;
    options = parsed.options;
  }
  options = { ...options, noEmit: true, noLib: true, types: [], jsx: ts.JsxEmit.Preserve };
  const host = ts.createCompilerHost(options, true);
  const read = host.getSourceFile;
  host.getSourceFile = (name, ...args) =>
    name.includes("/node_modules/") || name.endsWith(".d.ts") ? undefined : read(name, ...args);
  return ts.createProgram([file], options, host);
}

function constant(decl) {
  return decl && ts.isVariableDeclaration(decl) && ts.isIdentifier(decl.name)
    && ts.isVariableDeclarationList(decl.parent) && (decl.parent.flags & ts.NodeFlags.Const)
    && !(ts.getCombinedModifierFlags(decl) & ts.ModifierFlags.Ambient)
    && !decl.getSourceFile().isDeclarationFile && !decl.getSourceFile().parseDiagnostics.length;
}

function unwrap(expr) {
  while (expr && (ts.isParenthesizedExpression(expr) || ts.isAsExpression(expr)
    || ts.isSatisfiesExpression(expr) || ts.isTypeAssertionExpression(expr))) expr = expr.expression;
  return expr;
}

// 별칭과 지역 변수 가림을 구분한다. import 없는 기존 단독 AdminShell 예제도 지원한다.
function isShell(tag, checker, seen = new Set()) {
  if (!tag || seen.has(tag)) return false;
  seen.add(tag);
  const qualified = ts.isPropertyAccessExpression(tag) && tag.name.text === "AdminShell";
  const name = qualified ? tag.expression : tag;
  if (!ts.isIdentifier(name)) return false;
  const symbol = checker.getSymbolAtLocation(name);
  if (!symbol) return !qualified && name.text === "AdminShell";
  const decl = symbol.declarations?.[0];
  if (!qualified && constant(decl)) return isShell(unwrap(decl.initializer), checker, seen);
  if (!decl || ts.isTypeOnlyImportOrExportDeclaration(decl)) return false;
  if (qualified ? !ts.isNamespaceImport(decl)
    : !ts.isImportSpecifier(decl) || (decl.propertyName ?? decl.name).text !== "AdminShell") return false;
  const path = ts.findAncestor(decl, ts.isImportDeclaration).moduleSpecifier.text;
  return path === "@kor-travel/ui" || path === "@kor-travel/ui/admin-shell";
}

function railValueReader(program, checker) {
  function binding(id) {
    let symbol = ts.isShorthandPropertyAssignment(id.parent)
      ? checker.getShorthandAssignmentValueSymbol(id.parent)
      : checker.getSymbolAtLocation(id);
    const aliases = new Set();
    while (symbol && (symbol.flags & ts.SymbolFlags.Alias)) {
      if (aliases.has(symbol) || symbol.declarations?.some(ts.isTypeOnlyImportOrExportDeclaration)) return;
      aliases.add(symbol);
      symbol = checker.getImmediateAliasedSymbol(symbol);
    }
    return symbol?.declarations?.length === 1 ? symbol.declarations[0] : undefined;
  }

  // as const는 런타임 동결이 아니다. 객체를 넘기거나 수정하면 초기값을 신뢰할 수 없다.
  function onlyFieldReads(decl) {
    function unsafe(node) {
      if (ts.isIdentifier(node) && node !== decl.name && !ts.isImportSpecifier(node.parent)
          && binding(node) === decl) {
        const access = node.parent;
        if (!ts.isPropertyAccessExpression(access) || access.expression !== node) return true;
        const use = access.parent;
        return !(ts.isJsxExpression(use) || (ts.isVariableDeclaration(use) && use.initializer === access));
      }
      return ts.forEachChild(node, unsafe);
    }
    return !program.getSourceFiles().some(unsafe);
  }

  // 단언·타입 주석의 문자열이 아니라 실제 초기식만 따라간다.
  function read(expr, seen = new Set()) {
    expr = unwrap(expr);
    if (!expr || seen.has(expr)) return;
    seen.add(expr);
    if (ts.isStringLiteralLike(expr)) return expr.text;
    if (ts.isIdentifier(expr)) {
      const decl = binding(expr);
      if (!constant(decl)) return;
      if (expr.getSourceFile() === decl.getSourceFile() && expr.pos < decl.end
          && ts.findAncestor(expr, ts.isFunctionLike) === ts.findAncestor(decl, ts.isFunctionLike)) return;
      const value = read(decl.initializer, seen);
      if (value && typeof value !== "string" && !onlyFieldReads(decl)) return;
      return value;
    }
    if (ts.isObjectLiteralExpression(expr)) return expr;
    if (ts.isPropertyAccessExpression(expr)) {
      const object = read(expr.expression, seen);
      if (!object || typeof object === "string") return;
      let field;
      for (const prop of object.properties) {
        if (!ts.isPropertyAssignment(prop)
            || !(ts.isIdentifier(prop.name) || ts.isStringLiteral(prop.name))) return;
        if (prop.name.text !== expr.name.text) continue;
        if (field) return;
        field = prop.initializer;
      }
      return read(field, seen);
    }
  }
  return read;
}

for (const file of files) {
  const path = resolve(file);
  const program = shellProgram(path);
  const source = program?.getSourceFile(path);
  if (!source || source.parseDiagnostics.length) {
    console.error(`${file}에서 관리자 셸을 확인하지 못했습니다`);
    process.exitCode = 1;
    continue;
  }
  const checker = program.getTypeChecker();
  const read = railValueReader(program, checker);
  let count = 0;
  function visit(node) {
    if ((ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) && isShell(node.tagName, checker)) {
      count++;
      const props = new Map();
      let ambiguous = false;
      for (const attr of node.attributes.properties) {
        if (ts.isJsxSpreadAttribute(attr)) {
          ambiguous = true;
          continue;
        }
        const key = attr.name.getText(source);
        if (key !== "railService" && key !== "railTone") continue;
        if (props.has(key)) ambiguous = true;
        const init = attr.initializer;
        props.set(key, read(init && ts.isJsxExpression(init) ? init.expression : init));
      }
      if (ambiguous || props.get("railService") !== service || (props.has("railTone") && props.get("railTone") !== "brand")) {
        const { line } = source.getLineAndCharacterOfPosition(node.getStart(source));
        console.error(`${file}:${line + 1} railService="${service}" 및 brand 색조가 필요합니다`);
        process.exitCode = 1;
      }
    }
    ts.forEachChild(node, visit);
  }
  visit(source);
  if (!count) {
    console.error(`${file}에서 관리자 셸을 확인하지 못했습니다`);
    process.exitCode = 1;
  }
}
