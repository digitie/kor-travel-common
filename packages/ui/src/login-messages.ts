// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/** 인증 실패와 서비스 장애를 구분하고 서버의 원문을 노출하지 않는다. */
export function getLoginErrorMessage(status?: number): string {
  switch (status) {
    case 401: return "아이디 또는 비밀번호가 올바르지 않습니다.";
    case 403: return "허용되지 않은 요청입니다. 로그인 화면을 새로고침하세요.";
    case 429: return "로그인 시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.";
    case 503: return "로그인 서비스를 사용할 수 없습니다. 잠시 후 다시 시도해 주세요.";
    default: return "로그인하지 못했습니다. 잠시 후 다시 시도해 주세요.";
  }
}
