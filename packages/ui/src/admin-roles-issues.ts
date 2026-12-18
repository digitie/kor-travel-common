// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/**
 * 역할 응답 형식 오류 종류의 닫힌 어휘(단일 정본). React·아이콘을 import하지 않는 말단 모듈이라 서버 처리기와
 * 브라우저 보고기가 같은 목록을 가볍게 읽는다. Python `kortravelcommon.admin_roles.ADMIN_ROLES_ISSUES`와 같다 —
 * 양쪽 시험이 서로의 원문을 읽어 일치를 고정한다. 목록을 늘릴 때는 서버(수신) 쪽을 먼저 배포한다
 * (수신기는 형식이 맞는 모르는 값을 그 항목만 버린다).
 */
export const ADMIN_ROLES_ISSUES = ["missing", "not-array", "invalid-entry", "unknown-role", "too-many"] as const;

export type AdminRolesIssue = (typeof ADMIN_ROLES_ISSUES)[number];

const KNOWN: ReadonlySet<string> = new Set(ADMIN_ROLES_ISSUES);

/** 닫힌 어휘에 있는 값인지. */
export function isAdminRolesIssue(value: unknown): value is AdminRolesIssue {
  return typeof value === "string" && KNOWN.has(value);
}
