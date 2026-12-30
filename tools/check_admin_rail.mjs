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
  // 설치된 패키지 없이도 export *와 이름 변경을 TS가 같은 출처로 연결하도록
  // 두 공개 모듈의 셸 심벌만 메모리에 제공한다. 타입으로 속성값을 추론하지 않는다.
  const marker = ts.createSourceFile(file + "/rail.d.ts", [
    'declare module "@kor-travel/ui" { export const AdminShell: unique symbol; }',
    'declare module "@kor-travel/ui/admin-shell" { export const AdminShell: unique symbol; }',
  ].join("\n"), ts.ScriptTarget.Latest, true);
  const read = host.getSourceFile;
  host.getSourceFile = (name, ...args) => {
    if (name === marker.fileName) return marker;
    if (!name.includes("/node_modules/") && !name.endsWith(".d.ts")) return read(name, ...args);
  };
  return { program: ts.createProgram([file, marker.fileName], options, host), marker };
}

function constant(decl) {
  return decl && ts.isVariableDeclaration(decl) && ts.isIdentifier(decl.name)
    && ts.isVariableDeclarationList(decl.parent) && (decl.parent.flags & ts.NodeFlags.Const)
    && !(ts.getCombinedModifierFlags(decl) & ts.ModifierFlags.Ambient)
    && !decl.getSourceFile().isDeclarationFile && !decl.getSourceFile().parseDiagnostics.length;
}

function unwrap(expr) {
  while (expr && (ts.isParenthesizedExpression(expr) || ts.isAsExpression(expr)
    || ts.isSatisfiesExpression(expr) || ts.isTypeAssertionExpression(expr)
    || ts.isNonNullExpression(expr))) expr = expr.expression;
  return expr;
}

// 타입 전용 경로, 순환 별칭, 중복 선언은 실행 시 값의 근거가 될 수 없다.
function runtimeSymbol(checker, symbol) {
  const aliases = new Set();
  while (symbol && (symbol.flags & ts.SymbolFlags.Alias)) {
    if (aliases.has(symbol) || symbol.declarations?.some(ts.isTypeOnlyImportOrExportDeclaration)) return;
    aliases.add(symbol);
    symbol = checker.getImmediateAliasedSymbol(symbol);
  }
  return symbol?.declarations?.length === 1 ? symbol : undefined;
}

function binding(checker, id) {
  const symbol = ts.isShorthandPropertyAssignment(id.parent)
    ? checker.getShorthandAssignmentValueSymbol(id.parent)
    : checker.getSymbolAtLocation(id);
  return runtimeSymbol(checker, symbol);
}

function propertyName(name) {
  if (ts.isIdentifier(name) || ts.isStringLiteral(name)) return name.text;
  if (ts.isComputedPropertyName(name) && ts.isStringLiteralLike(name.expression)) return name.expression.text;
}

const logicalChoices = new Set([
  ts.SyntaxKind.QuestionQuestionToken, ts.SyntaxKind.BarBarToken, ts.SyntaxKind.AmpersandAmpersandToken,
]);

// 태그에서 모듈까지 거꾸로 따라간다. 타입 단언이나 동명의 다른 컴포넌트는
// 셸의 근거가 아니다. 분기 등으로 셸일 가능성만 확인되면 별도로 거부한다.
function shellOrigin(tag, checker, marker) {
  const active = new Set();
  function member(object, key, excluded = []) {
    if (!object || isCandidate(object) || active.has(object)) return;
    if (key !== undefined && excluded.includes(key)) return;
    active.add(object);
    try {
      // 나머지 객체에서는 구조 분해로 꺼낸 원래 키를 제외한다.
      if (object.omitted) {
        const value = member(object.source, key, [...excluded, ...object.omitted]);
        return object.omitted.includes(undefined) && isCandidate(value) ? "uncertain" : value;
      }
      if (object.tuple) {
        const fixed = !object.tuple.some(ts.isSpreadElement);
        if (fixed && key !== undefined) {
          if (/^(0|[1-9][0-9]*)$/.test(key)) return trace(object.tuple[Number(key)]);
          return;
        }
        if (object.tuple.some(item => isCandidate(trace(item)))) return "uncertain";
        return;
      }
      // 계산한 키는 가능한 셸을 놓치지 않되 특정 필드로 확정하지 않는다.
      if (object.declarations) {
        for (const item of checker.getExportsOfModule(object)) {
          if (excluded.includes(item.name) || (key !== undefined && item.name !== key)) continue;
          const value = origin(runtimeSymbol(checker, item));
          if (key !== undefined) return value;
          if (isCandidate(value)) return "uncertain";
        }
        return;
      }
      let result;
      let ambiguous = key === undefined;
      for (const prop of object.properties) {
        if (ts.isSpreadAssignment(prop)) {
          if (isCandidate(member(trace(prop.expression), key, excluded))) return "uncertain";
          ambiguous = true;
          continue;
        }
        const name = propertyName(prop.name);
        if (name !== undefined && excluded.includes(name)) continue;
        if (key !== undefined && name !== undefined && name !== key) continue;
        if (name === undefined || result) ambiguous = true;
        const value = ts.isShorthandPropertyAssignment(prop) ? trace(prop.name) : trace(prop.initializer);
        if (isCandidate(value) && ambiguous) return "uncertain";
        if (!isCandidate(result)) result = value;
      }
      return ambiguous && isCandidate(result) ? "uncertain" : result;
    } finally {
      active.delete(object);
    }
  }
  function destructured(decl) {
    const pattern = decl.parent;
    const owner = pattern.parent;
    const object = ts.isBindingElement(owner) ? destructured(owner)
      : ts.isVariableDeclaration(owner) ? trace(owner.initializer) : undefined;
    if (isCandidate(trace(decl.initializer))) return "uncertain";
    if (ts.isArrayBindingPattern(pattern)) {
      const index = pattern.elements.indexOf(decl);
      if (!decl.dotDotDotToken) return member(object, String(index));
      if (object?.tuple && !object.tuple.some(ts.isSpreadElement)) return { tuple: object.tuple.slice(index) };
      return;
    }
    if (decl.dotDotDotToken) {
      const omitted = pattern.elements.slice(0, -1).map(item => propertyName(item.propertyName ?? item.name));
      return { source: object, omitted };
    }
    return member(object, propertyName(decl.propertyName ?? decl.name));
  }
  function origin(symbol) {
    if (!symbol) return;
    if (symbol.flags & ts.SymbolFlags.Module) return symbol;
    const decl = symbol.declarations[0];
    if (decl.getSourceFile() === marker) return "shell";
    if (ts.isVariableDeclaration(decl)) {
      const value = trace(decl.initializer);
      return !constant(decl) && value === "shell" ? "uncertain" : value;
    }
    if (ts.isBindingElement(decl)) {
      const value = destructured(decl);
      const list = ts.findAncestor(decl, ts.isVariableDeclarationList);
      return isCandidate(value) && !(list?.flags & ts.NodeFlags.Const) ? "uncertain" : value;
    }
    if (ts.isExportAssignment(decl)) return trace(decl.expression);
  }
  function trace(node) {
    const expr = unwrap(node);
    if (!expr || active.has(expr)) return;
    active.add(expr);
    try {
      if (ts.isIdentifier(expr)) {
        if (expr.text === "AdminShell" && !checker.getSymbolAtLocation(expr)) return "shell";
        return origin(binding(checker, expr));
      }
      if (ts.isObjectLiteralExpression(expr)) return expr;
      if (ts.isArrayLiteralExpression(expr)) return { tuple: expr.elements };
      if (ts.isPropertyAccessExpression(expr)) return member(trace(expr.expression), expr.name.text);
      if (ts.isElementAccessExpression(expr)) {
        const arg = unwrap(expr.argumentExpression);
        return member(trace(expr.expression), ts.isStringLiteralLike(arg) || ts.isNumericLiteral(arg) ? arg.text : undefined);
      }
      if (ts.isConditionalExpression(expr)
          && [expr.whenTrue, expr.whenFalse].some(branch => isCandidate(trace(branch)))) return "uncertain";
      if (ts.isBinaryExpression(expr) && logicalChoices.has(expr.operatorToken.kind)
          && [expr.left, expr.right].some(branch => isCandidate(trace(branch)))) return "uncertain";
      if (ts.isCallExpression(expr)) {
        const callee = expr.expression;
        // 지역 변수로 가린 Object와 임의의 함수 호출은 동결된 목록으로 보지 않는다.
        if (ts.isPropertyAccessExpression(callee) && callee.name.text === "freeze"
            && ts.isIdentifier(callee.expression) && callee.expression.text === "Object"
            && !checker.getSymbolAtLocation(callee.expression) && expr.arguments.length === 1) {
          return trace(expr.arguments[0]);
        }
        if (expr.arguments.some(arg => isCandidate(trace(arg)))) return "uncertain";
      }
    } finally {
      active.delete(expr);
    }
  }
  function isCandidate(value) {
    return value === "shell" || value === "uncertain";
  }
  const value = trace(tag);
  if (isCandidate(value)) return value;
}

function field(object, key) {
  let found;
  for (const prop of object.properties) {
    if (!ts.isPropertyAssignment(prop)) return;
    const name = propertyName(prop.name);
    if (name === undefined) return;
    if (name !== key) continue;
    if (found) return;
    found = prop.initializer;
  }
  return found;
}

function railValueReader(program, checker) {
  // as const는 런타임 동결이 아니다. 객체를 넘기거나 수정하면 초기값을 신뢰할 수 없다.
  function onlyFieldReads(decl, object, checked = new Set()) {
    if (checked.has(decl)) return false;
    checked.add(decl);
    function unsafe(node) {
      if (ts.isIdentifier(node) && node !== decl.name && !ts.isImportSpecifier(node.parent)
          && binding(checker, node)?.declarations[0] === decl) {
        const access = node.parent;
        if (!ts.isPropertyAccessExpression(access) || access.expression !== node) return true;
        const use = access.parent;
        const child = unwrap(field(object, access.name.text));
        // 하위 객체를 공유하는 다른 변수도 검사해야 한쪽을 통한 쓰기를 놓치지 않는다.
        if (child && ts.isObjectLiteralExpression(child)) {
          return !constant(use) || use.initializer !== access || !onlyFieldReads(use, child, checked);
        }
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
      const decl = binding(checker, expr)?.declarations[0];
      if (!constant(decl)) return;
      if (expr.getSourceFile() === decl.getSourceFile() && expr.pos < decl.end
          && ts.findAncestor(expr, ts.isFunctionLike) === ts.findAncestor(decl, ts.isFunctionLike)) return;
      const value = read(decl.initializer, seen);
      if (value && typeof value !== "string" && !onlyFieldReads(decl, value)) return;
      return value;
    }
    if (ts.isObjectLiteralExpression(expr)) return expr;
    if (ts.isPropertyAccessExpression(expr)) {
      const object = read(expr.expression, seen);
      if (!object || typeof object === "string") return;
      return read(field(object, expr.name.text), seen);
    }
  }
  return read;
}

for (const file of files) {
  const path = resolve(file);
  const { program, marker } = shellProgram(path) ?? {};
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
    const origin = (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node))
      && shellOrigin(node.tagName, checker, marker);
    if (origin === "uncertain") {
      const { line } = source.getLineAndCharacterOfPosition(node.getStart(source));
      console.error(`${file}:${line + 1} 동적으로 선택한 관리자 셸을 확인할 수 없습니다`);
      process.exitCode = 1;
    } else if (origin === "shell") {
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
