// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@dc034937 kor-travel-geo-ui/lib/admin-roles-issue-report.ts (GPL-3.0-only)
// Derived-From: pinvi@claude/followups-after-915 apps/web/lib/admin-roles-issue-report.ts (GPL-3.0-or-later, PR #919)
// Modified: 2026-12-18 — endpoint를 주입받고 credentials·본문 형식을 URL 비교로 정하며, 문서당 1회 상태를 globalThis(endpoint별)에 두고 reset 함수를 없앴다. 알려진 값만 보낸다.
"use client";

import { isAdminRolesIssue } from "./admin-roles-issues.js";
import type { AdminRolesIssueEvent } from "./admin-identity.js";

export type AdminRolesIssueReporterOptions = {
  /**
   * 보고를 받는 경로. `/`로 시작하는 경로(`//` 제외) 또는 `http(s)` URL만 받는다. 같은 origin이면 쿠키를 `same-origin`으로,
   * 다른 origin(예: 별도 API 서버)이면 `include`로 보낸다. 자격 증명·fragment가 든 URL은 거절한다. 틀리면 만들 때 던진다.
   */
  endpoint: string;
};

/** 문서(페이지 적재) 하나의 상태를 모든 번들·HMR·StrictMode가 공유하게 `globalThis`에 둔다. */
const STATE_KEY = Symbol.for("@kor-travel/ui/admin-roles-issue-report");

function sentBundles(): Map<string, Set<string>> {
  const holder = globalThis as Record<symbol, unknown>;
  let state = holder[STATE_KEY] as Map<string, Set<string>> | undefined;
  if (!(state instanceof Map)) {
    state = new Map();
    holder[STATE_KEY] = state;
  }
  return state;
}

function assertEndpoint(endpoint: string): void {
  const bad = (): never => {
    throw new Error(`createAdminRolesIssueReporter: endpoint는 '/'로 시작하는 경로 또는 http(s) URL이어야 합니다.`);
  };
  if (typeof endpoint !== "string" || endpoint !== endpoint.trim() || endpoint === "") bad();
  // 탭·CR·LF 등 ASCII 제어·공백 문자는 URL 파서가 조용히 지워(`/\t/evil` → `//evil`) 검사를 우회한다.
  for (const char of endpoint) {
    const code = char.charCodeAt(0);
    if (code <= 32 || code === 127) bad();
  }
  if (endpoint.startsWith("/")) {
    if (endpoint.startsWith("//") || endpoint.includes("\\") || endpoint.includes("#")) bad();
    return;
  }
  let parsed: URL;
  try {
    parsed = new URL(endpoint);
  } catch {
    return bad();
  }
  if ((parsed.protocol !== "http:" && parsed.protocol !== "https:") || parsed.username || parsed.password || parsed.hash) bad();
}

/**
 * `useAdminRoles({ onIssue })`에 넘길 보고기를 만든다. **셸(layout) 한 곳**에서 모듈 최상위로 한 번 만든다.
 *
 * - 오류 종류(`issues`)만 보낸다 — 상태·버린 개수·역할 값·응답 본문·URL은 싣지 않는다. 닫힌 어휘 밖 값은 거른다.
 * - 같은 문서에서는 같은 (endpoint, 묶음)을 한 번만 보낸다. 보낸 뒤에는 실패해도 다시 보내지 않는다(401·403·400 거절 포함).
 * - beacon을 먼저 쓰고, 없거나 거절·예외면 `fetch({ keepalive })`로 보낸다. 응답은 읽지 않는다. 앱의 API client(401 → 로그인 이동)를 거치지 않는다.
 * - 다른 origin이면 본문을 `text/plain`으로 보내 CORS 사전 요청 없이 쿠키와 함께 나가게 한다(서버는 content-type과 무관하게 JSON으로
 *   읽고 Origin 허용 목록으로 위조를 막는다). 같은 origin이면 `application/json`이다.
 * - 던지지 않는다(관측 실패가 화면을 깨뜨리지 않는다). 서버 렌더에서는 아무것도 하지 않는다.
 *
 * `2xx` 응답일 때만 세려면 `useAdminRoles(body, { pending: !query.isSuccess, onIssue })`처럼 성공 본문만 넘긴다.
 */
export function createAdminRolesIssueReporter({ endpoint }: AdminRolesIssueReporterOptions): (event: AdminRolesIssueEvent) => void {
  assertEndpoint(endpoint);
  return function reportAdminRolesIssues(event: AdminRolesIssueEvent): void {
    try {
      if (typeof window === "undefined" || !event || !Array.isArray(event.issues)) return;
      const issues = Array.from(new Set(event.issues.filter(isAdminRolesIssue))).sort();
      if (issues.length === 0) return;
      const url = new URL(endpoint, window.location.href);
      const sent = sentBundles();
      const bundles = sent.get(url.href) ?? new Set<string>();
      const key = issues.join(",");
      if (bundles.has(key)) return;
      bundles.add(key);
      sent.set(url.href, bundles);
      const crossOrigin = url.origin !== window.location.origin;
      const contentType = crossOrigin ? "text/plain;charset=UTF-8" : "application/json";
      const payload = JSON.stringify({ issues });
      try {
        if (typeof navigator.sendBeacon === "function"
          && navigator.sendBeacon(url.href, new Blob([payload], { type: contentType }))) return;
      } catch {
        // 일부 브라우저는 안전 목록 밖 Blob 형식의 beacon을 예외로 거절한다. 아래 fetch로 넘어간다.
      }
      void fetch(url.href, {
        method: "POST",
        body: payload,
        headers: { "content-type": contentType },
        keepalive: true,
        credentials: crossOrigin ? "include" : "same-origin",
      }).catch(() => undefined);
    } catch {
      // 관측 실패가 화면 동작을 바꾸지 않게 한다.
    }
  };
}
