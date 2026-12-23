// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// 소스에서 바로 확인할 수 있는 약속. 어기면 앱의 빌드나 화면에서야 드러난다.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import { expect, it } from "vitest";

const root = fileURLToPath(new URL("../", import.meta.url));
const pkg = JSON.parse(readFileSync(join(root, "package.json"), "utf8")) as {
  exports: Record<string, string | { import?: string; default?: string }>;
  peerDependencies: Record<string, string>; peerDependenciesMeta: Record<string, { optional?: boolean }>;
};
const OPTIONAL = Object.keys(pkg.peerDependenciesMeta).filter(name => pkg.peerDependenciesMeta[name]?.optional).sort();
const sourceOf = (path: string) => [".tsx", ".ts"].map(end => path.replace(/\.js$/, end)).find(file => existsSync(file));

/** 실행할 때 읽는 모듈. 형식만 가져오는 import는 빠진다. */
const read = new Map<string, string[]>();
function imports(file: string): string[] {
  const known = read.get(file);
  if (known) return known;
  const { outputText } = ts.transpileModule(readFileSync(file, "utf8"), {
    fileName: file, compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, verbatimModuleSyntax: true },
  });
  const names = ts.preProcessFile(outputText, true, true).importedFiles.map(item => item.fileName);
  read.set(file, names);
  return names;
}

function optionalPeers(entry: string, seen = new Set<string>(), found = new Set<string>()): Set<string> {
  if (seen.has(entry)) return found;
  seen.add(entry);
  for (const name of imports(entry)) {
    const next = name.startsWith(".") ? sourceOf(join(dirname(entry), name)) : undefined;
    if (next) optionalPeers(next, seen, found);
    else OPTIONAL.filter(peer => name === peer || name.startsWith(`${peer}/`)).forEach(peer => found.add(peer));
  }
  return found;
}

it("README의 선택 peer 표가 진입점의 실제 import와 같다", () => {
  const actual: Record<string, string[]> = {};
  for (const [name, target] of Object.entries(pkg.exports)) {
    const file = typeof target === "string" ? target : target.import ?? target.default;
    if (!file?.startsWith("./dist/") || !file.endsWith(".js")) continue;
    const source = sourceOf(join(root, file.replace("./dist/", "src/")));
    expect(source, name).toBeDefined();
    const peers = [...optionalPeers(source!)].sort().map(peer => `${peer} ${pkg.peerDependencies[peer]}`);
    if (peers.length) actual[name.replace(/^\./, "@kor-travel/ui")] = peers;
  }
  const section = readFileSync(join(root, "README.md"), "utf8").split("\n## 선택 peer\n")[1]?.split("\n## ")[0] ?? "";
  const documented = Object.fromEntries([...section.matchAll(/^\| `(@kor-travel\/ui[^`]*)` \| (.+) \|$/gm)]
    .map(([, name, peers]) => [name, [...peers!.matchAll(/`([^`]+)`/g)].map(([, peer]) => peer).sort()]));
  expect(actual).not.toEqual({});
  expect(documented).toEqual(actual);
}, 30_000);

/** 색을 같은 `cn()`의 조건부 class가 정하는 곳. */
const COLORED_BY_CONDITION = [
  "json-viewer.tsx", "ops-collection-detail.tsx", "ops-collection-timeline.tsx", "public-api-key-dialogs.tsx", "wizard-steps.tsx",
];
const WIDTH = /^border(?:-[trblxyse])?(?:-(?:[1-9]\d*|\[[\d.]+(?:px|rem)\]))?$/;
const NOT_COLOR = /^border-(?:(?:[trblxyse]-)?(?:\d+|\[[\d.]+(?:px|rem)\])|[trblxyse]|solid|dashed|dotted|double|hidden|none|collapse|separate)$/;
/** `sm:[&_li]:border-t` → [`sm:[&_li]`, `border-t`]. 대괄호 안의 `:`는 나누지 않는다. */
const split = (token: string) => {
  const at = token.replace(/\[[^\]]*\]+/g, text => "_".repeat(text.length)).lastIndexOf(":");
  return [token.slice(0, Math.max(at, 0)), token.slice(at + 1)] as const;
};

it("테두리를 그리는 class에는 색이 함께 있다", () => {
  // Tailwind 4의 기본 테두리 색은 글자색이다. 전역 색이 없는 앱에서는 검은 줄이 된다.
  const missing: string[] = [];
  for (const file of readdirSync(join(root, "src")).filter(name => name.endsWith(".tsx") || name === "button-variants.ts")) {
    const source = ts.createSourceFile(file, readFileSync(join(root, "src", file), "utf8"), ts.ScriptTarget.ES2022, true, ts.ScriptKind.TSX);
    const visit = (node: ts.Node): void => {
      if (ts.isStringLiteralLike(node) && /[\s:]/.test(node.text)) {
        const classes = node.text.split(/\s+/).map(split);
        const colors = classes.filter(([, name]) => name.startsWith("border-") && !NOT_COLOR.test(name)).map(([variant]) => variant);
        for (const [variant, name] of classes) {
          // 자식에 주는 테두리(`[&_li]:`)는 자식에 준 색이 있으면 된다. 표 머리글의 줄은 `TableRow`가 색을 정한다.
          const child = variant.includes("[&");
          const colored = child ? file === "table.tsx" || colors.some(item => item.includes("[&")) : colors.some(item => item === "" || item === variant);
          if (WIDTH.test(name) && !colored && !COLORED_BY_CONDITION.includes(file)) missing.push(`${file}: ${variant}:${name}`);
        }
      }
      ts.forEachChild(node, visit);
    };
    visit(source);
  }
  expect(missing).toEqual([]);
});

const TOUCHED = /^(?:a|button|summary|select|input|textarea|label|AdminButton|Button|OpsLink|SelectTrigger|NativeSelect|Input)$/;
/** 44px보다 작은 최소 높이. `min-h-0`과 막대의 `min-h-px`는 높이를 주는 것이 아니다. */
const SHORT = /^min-h-(?:[1-9]|10|fit|auto|kt-control(?:-sm)?|control(?:-sm)?)$/;

it("누르는 부품의 최소 높이는 휴대전화에서 44px보다 작지 않다", () => {
  // 앱의 768px 미만 규칙은 특이도가 0이라 더 작은 `min-h-*`가 이긴다. 실제 높이는 `smoke/touch-target-browser.spec.ts`가 잰다.
  const short: string[] = [];
  for (const file of readdirSync(join(root, "src")).filter(name => name.endsWith(".tsx"))) {
    const source = ts.createSourceFile(file, readFileSync(join(root, "src", file), "utf8"), ts.ScriptTarget.ES2022, true, ts.ScriptKind.TSX);
    const check = (text: string, touched: boolean) => {
      const classes = text.split(/\s+/).map(split);
      const raised = classes.some(([variant, name]) => /^max-(?:md|lg)(?::|$)/.test(variant) && /^min-h-(?:11|\[44px\])$/.test(name));
      for (const [variant, name] of classes) {
        const inside = /\[&.*\b(?:button|a|summary)\b/.test(variant);
        if ((touched ? !variant : inside) && SHORT.test(name) && !raised) short.push(`${file}: ${variant && `${variant}:`}${name}`);
      }
    };
    const visit = (node: ts.Node, touched: boolean): void => {
      if (ts.isJsxAttribute(node) && ts.isJsxOpeningLikeElement(node.parent.parent)) touched = node.name.getText() === "className" && TOUCHED.test(node.parent.parent.tagName.getText());
      if (ts.isStringLiteralLike(node)) check(node.text, touched);
      ts.forEachChild(node, child => visit(child, touched));
    };
    visit(source, false);
  }
  expect(short).toEqual([]);
});
