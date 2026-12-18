// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { ADMIN_ROLES_ISSUES as FROM_IDENTITY, parseAdminRoles } from "../src/admin-identity.js";
import { ADMIN_ROLES_ISSUES, isAdminRolesIssue } from "../src/admin-roles-issues.js";

const PYTHON_SOURCE = new URL("../../py/kor-travel-common/src/kortravelcommon/admin_roles.py", import.meta.url);

function pythonIssues(): string[] {
  const text = readFileSync(PYTHON_SOURCE, "utf8");
  const block = /^ADMIN_ROLES_ISSUES\b[^=]*=\s*\(([^)]*)\)/m.exec(text);
  if (!block) throw new Error("Python ADMIN_ROLES_ISSUES 튜플을 찾지 못했습니다");
  return [...block[1]!.matchAll(/"([^"]+)"/g)].map((match) => match[1]!);
}

describe("admin-roles-issues 닫힌 어휘", () => {
  it("TS 말단 모듈과 Python 튜플이 같은 목록·같은 순서다", () => {
    expect(pythonIssues()).toEqual([...ADMIN_ROLES_ISSUES]);
    expect(ADMIN_ROLES_ISSUES).toHaveLength(5);
  });

  it("admin-identity는 같은 상수를 다시 내보낸다", () => {
    expect(FROM_IDENTITY).toBe(ADMIN_ROLES_ISSUES);
  });

  it("parseAdminRoles가 낼 수 있는 모든 종류가 어휘 안에 있다", () => {
    const seen = new Set<string>();
    const inputs: unknown[] = [undefined, "x", [1], ["nope"], new Array(65).fill("admin"), ["admin", "nope"]];
    for (const input of inputs) for (const issue of parseAdminRoles(input).issues) seen.add(issue);
    expect([...seen].sort()).toEqual([...ADMIN_ROLES_ISSUES].sort());
  });

  it("isAdminRolesIssue는 어휘 안의 문자열만 받는다", () => {
    for (const issue of ADMIN_ROLES_ISSUES) expect(isAdminRolesIssue(issue)).toBe(true);
    for (const value of ["", "Missing", "unknown-role ", "__proto__", "constructor", 1, null, undefined, {}, ["missing"]]) {
      expect(isAdminRolesIssue(value)).toBe(false);
    }
  });
});
