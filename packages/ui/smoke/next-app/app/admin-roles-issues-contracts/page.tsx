// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { parseAdminRoles, reportAdminRolesIssue } from "@kor-travel/ui/admin-identity";
import { createAdminRolesIssueReporter } from "@kor-travel/ui/admin-roles-issue-report";

const onIssue = createAdminRolesIssueReporter({ endpoint: "/api/roles-issues" });

export default function AdminRolesIssuesContracts() {
  return <main style={{ padding: 8 }}>
    <h1 style={{ fontSize: 16, margin: 0 }}>역할 형식 오류 보고</h1>
    <button type="button" onClick={() => reportAdminRolesIssue(parseAdminRoles(["not-a-role"]), onIssue)}>알 수 없는 역할 보고</button>
  </main>;
}
