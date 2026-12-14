// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { test } from "node:test";
import { strict as assert } from "node:assert";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { checkAdminSources } from "../packages/ui/consumer-checks.mjs";

test("관리 UI 소비 범위와 프로젝트 선택 규칙을 유지한다", t => {
  const root = mkdtempSync(join(tmpdir(), "common-admin-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const font = join(root, "layout.css");
  writeFileSync(font, '@import "@kor-travel/tokens/font.css";');
  const options = { roots: [root], font };
  writeFileSync(join(root, "skip.test.tsx"), "<table>");
  assert.equal(checkAdminSources(options).length, 4);
  writeFileSync(join(root, "admin.tsx"), 'useForm zustand "@kor-travel/ui/login-form" "@kor-travel/ui/virtual-table"');
  assert.deepEqual(checkAdminSources(options), []);
  writeFileSync(join(root, "bad.ts"), 'import x from "@floating-ui/dom"; import y from "@tanstack/react-table"; <table>');
  assert.equal(checkAdminSources(options).length, 2);
  assert.equal(checkAdminSources({ ...options, disallowFloating: true, requireShell: true }).length, 4);
});
