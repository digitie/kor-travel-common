// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 로그인 기록의 사유와 화면에 보일 이름. 서버(기록)와 화면(표)이 함께 읽으므로 다른 모듈을 import하지 않는다.

/**
 * 공용 로그인이 남기는 사유. 수집 API가 `^[a-z0-9_.-]+$`만 받는 앱이 있어 이 글자로만 짓는다. 다른 글자를 쓰면 기록이
 * 거절된다.
 */
export const AUTH_AUDIT_REASONS = [
  "authenticated", "invalid_credentials", "rate_limited", "misconfigured", "rate_limit_unavailable",
  "password_state_unavailable", "session_state_unavailable", "invalid_origin", "invalid_json", "body_too_large",
  "user_logout",
] as const;
export type AuthAuditReason = (typeof AUTH_AUDIT_REASONS)[number];

/** 상한 때문에 남기지 않은 건수를 알리는 기록의 사유. 뒤에 건수가 붙는다(예: `records_dropped.37`). */
export const DROPPED_REASON = "records_dropped";

const LABELS: Readonly<Record<AuthAuditReason, string>> = {
  authenticated: "로그인함",
  invalid_credentials: "아이디나 비밀번호가 틀림",
  rate_limited: "시도가 많아 잠시 막음",
  misconfigured: "로그인 설정 오류",
  rate_limit_unavailable: "시도 횟수를 확인하지 못함",
  password_state_unavailable: "비밀번호를 확인하지 못함",
  session_state_unavailable: "로그인 상태를 확인하지 못함",
  invalid_origin: "다른 사이트에서 온 요청",
  invalid_json: "읽을 수 없는 요청",
  body_too_large: "너무 큰 요청",
  user_logout: "직접 로그아웃함",
};

/** 화면에 보일 사유. 모르는 값(앱 고유 사유)은 그대로 돌려준다. 저장하거나 응답에 싣는 값은 바꾸지 않는다. */
export function authAuditReasonLabel(reason: string): string {
  if (Object.hasOwn(LABELS, reason)) return LABELS[reason as AuthAuditReason];
  const [name, count = "", ...rest] = reason.split(".");
  if (name === DROPPED_REASON && !rest.length && /^\d{1,15}$/.test(count)) return `기록 ${Number(count).toLocaleString("ko-KR")}건 생략`;
  return reason;
}
