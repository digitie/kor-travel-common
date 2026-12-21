// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import ts from "typescript";
import { expect, test } from "vitest";

const options: ts.CompilerOptions = {
  strict: true, skipLibCheck: true, types: [],
  target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext,
  moduleResolution: ts.ModuleResolutionKind.Bundler,
};

// Map처럼 루트 UI에서는 @playwright/test가 안 보이고 예전 playwright-core만 보인다.
// 시험 파일은 실제 설치된 @playwright/test의 Page와 expect를 사용한다.
test("분리 설치에서도 호출자의 Locator로 로그 상세와 인바운드 링크를 검증한다", () => {
  const path = (name: string) => ts.sys.resolvePath("test/" + name);
  const source = path("../src/ops-browser-test.ts");
  const build = ts.createProgram([source], { ...options, declaration: true, emitDeclarationOnly: true });
  const helper = path("./helper.d.ts");
  const oldCore = path("./old-core.d.ts");
  const spec = path("./admin-ops.spec.ts");
  const files = new Map([
    [oldCore, "export interface Locator { getByText(text: string): Locator }"],
    [spec, [
      'import { expect, type Page, type Locator } from "@playwright/test";',
      'import { expectMobileLogDetail, expectInboundCall } from "./helper";',
      'declare const page: Page;',
      'const detail = await expectMobileLogDetail(page);',
      'await expect(detail.getByText("mocked timeline log")).toBeVisible();',
      'const link = await expectInboundCall(page, { requestId: "a", href: "/", expected: "", forbidden: /x/, root: detail });',
      'await expect(link).toBeVisible();',
      'const locators: Locator[] = [detail, link];',
      '// @ts-expect-error 반환형이 any로 사라지면 안 된다.',
      'detail.notALocatorMethod();',
      '// @ts-expect-error 링크도 같은 계약을 지킨다.',
      'link.notALocatorMethod();',
    ].join("\n")],
  ]);
  build.emit(undefined, (name, text) => {
    if (name.endsWith("ops-browser-test.d.ts")) files.set(helper, text);
  });
  expect(files.has(helper)).toBe(true);
  const host = ts.createCompilerHost(options);
  const read = host.readFile;
  host.readFile = name => files.get(name) ?? read(name);
  host.resolveModuleNames = (names, from) => names.map(name => {
    if (name === "./helper") return { resolvedFileName: helper };
    if (from === helper) return name === "playwright-core" ? { resolvedFileName: oldCore } : undefined;
    return ts.resolveModuleName(name, from, options, host).resolvedModule;
  });
  const consumer = ts.createProgram([spec], options, host);
  expect(consumer.getSourceFile(helper)).toBeDefined();
  expect(ts.getPreEmitDiagnostics(consumer).map(d => ts.flattenDiagnosticMessageText(d.messageText, "\n"))).toEqual([]);
}, 15_000);
