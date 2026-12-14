// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

export function sourceFiles(root) {
  const result = [];
  for (const entry of readdirSync(root, { withFileTypes: true })) {
    const file = join(root, entry.name);
    if (entry.isDirectory()) result.push(...sourceFiles(file));
    else if (entry.isFile() && /\.tsx?$/.test(file) && !/\.test\./.test(file)) result.push(file);
  }
  return result;
}

export function checkAdminSources({ roots, font, requireShell = false, disallowFloating = false }) {
  const errors = [];
  const required = [/useForm/, /zustand/, /@kor-travel\/ui(?:\/login-form)?["']/, /@kor-travel\/ui\/virtual-table/];
  if (requireShell) required.push(/@kor-travel\/ui\/admin-shell/);
  const missing = new Set(required);
  for (const file of roots.flatMap(sourceFiles)) {
    const code = readFileSync(file, "utf8");
    for (const check of missing) if (check.test(code)) missing.delete(check);
    if (/from\s*["']@base-ui\//.test(code) || (disallowFloating && /from\s*["']@floating-ui\//.test(code)))
      errors.push(file + ": Base UI 직접 구현 금지");
    if (/<table(?:\s|>)/.test(code)) errors.push(file + ": 공통 VirtualTable 사용 필요");
    if (/from\s*["']@tanstack\/react-(?:table|virtual)/.test(code))
      errors.push(file + ": 공통 table 계약 사용 필요");
  }
  for (const check of missing) errors.push("필수 공통 소비 또는 폼/상태 사용 누락: " + check);
  if (!readFileSync(font, "utf8").includes("@kor-travel/tokens/font.css"))
    errors.push("공통 Pretendard CSS 사용 필요");
  return errors;
}
