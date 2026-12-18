// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { createAdminRolesIssueMetrics } from "@kor-travel/ui/admin-metrics";
import { isSameOriginRequest } from "@kor-travel/ui/admin-request";

// 설치 산출물(tarball)에서 서버 처리기가 번들되고 두 route가 같은 카운터를 공유하는지 본다.
// 실제 앱은 세션 값을 해시한 키를 넘긴다(여기서는 검증용 쿠키 값을 그대로 쓴다).
export const rolesIssues = createAdminRolesIssueMetrics({
  prefix: "smoke_ui",
  isAllowedOrigin: (request) => isSameOriginRequest(request, { trustForwardedHeaders: false }),
  getSessionKey: (request) => /(?:^|;\s*)smoke_session=([A-Za-z0-9_-]{1,64})/.exec(request.headers.get("cookie") ?? "")?.[1] ?? null,
});
