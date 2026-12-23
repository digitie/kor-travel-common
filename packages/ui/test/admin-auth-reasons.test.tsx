// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { AUTH_AUDIT_REASONS } from "../src/admin-auth-audit.js";
import { AuthEventTable, authAuditReasonLabel } from "../src/settings.js";

it("공용 로그인의 사유마다 서로 다른 한국어 이름이 있다", () => {
  const labels = AUTH_AUDIT_REASONS.map(authAuditReasonLabel);
  for (const label of labels) expect(label).toMatch(/^[가-힣 ]+$/);
  expect(new Set(labels).size).toBe(AUTH_AUDIT_REASONS.length);
});

it("생략한 건수는 살리고 모르는 사유는 코드를 그대로 보인다", () => {
  expect(["records_dropped.37", "records_dropped.1200"].map(authAuditReasonLabel)).toEqual(["기록 37건 생략", "기록 1,200건 생략"]);
  const unknown = ["app_reason", "records_dropped", "records_dropped.", "records_dropped.x", "records_dropped.3.4", "toString", "__proto__"];
  expect(unknown.map(authAuditReasonLabel)).toEqual(unknown);
});

it("로그인 기록 표가 사유를 이름으로 보인다", () => {
  const row = (id: string, reason: string | null) => ({ id, at: "2026-12-23T10:00:00+09:00", type: "login" as const, outcome: "failure" as const, reason });
  render(<AuthEventTable rows={[row("1", "rate_limit_unavailable"), row("2", "records_dropped.37"), row("3", "app_reason"), row("4", null)]} />);
  for (const text of ["시도 횟수를 확인하지 못함", "기록 37건 생략", "app_reason"]) expect(screen.getByText(text)).toBeInTheDocument();
  expect(screen.queryByText(/rate_limit_unavailable|records_dropped/)).toBeNull();
});
