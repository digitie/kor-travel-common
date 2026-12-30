// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { defineConfig } from "@playwright/test";
const app = process.env.SMOKE_APP;
if (!app) throw new Error("SMOKE_APP 격리 설치 경로 필요");
export default defineConfig({
  testDir: ".",
  testMatch: ["marker-browser.spec.ts", "timeline-browser.spec.ts", "ai-search-browser.spec.ts", "admin-login-browser.spec.ts", "radix-browser.spec.ts", "dialog-browser.spec.ts", "virtual-table-browser.spec.ts", "admin-shell-browser.spec.ts", "touch-focus-browser.spec.ts", "dialog-overflow-browser.spec.ts", "map-chip-browser.spec.ts", "pressed-browser.spec.ts", "admin-roles-issues-browser.spec.ts", "back-dismiss-browser.spec.ts", "back-dismiss-mixed-browser.spec.ts", "back-button-browser.spec.ts", "provider-keys-browser.spec.ts", "external-keys-browser.spec.ts", "touch-target-browser.spec.ts", "ops-collections-browser.spec.ts", "table-wrap-browser.spec.ts", "stat-strip-browser.spec.ts", "focus-return-browser.spec.ts", "sheet-swipe-browser.spec.ts", "map-shell-browser.spec.ts", "map-touch-browser.spec.ts", "basemap-notice-browser.spec.ts", "detail-heading-browser.spec.ts", "typed-before-ready-browser.spec.ts", "scroll-lock-browser.spec.ts", "pending-browser.spec.ts", "request-id-browser.spec.ts", "text-size-browser.spec.ts"],
  workers: 1,
  use: { baseURL: "http://127.0.0.1:13010" },
  projects: [
    { name: "chromium", use: { browserName: "chromium" } },
    // 손짓, 먼저 적은 글자, 창의 스크롤 잠금, 진행 중 단추, 글자 크기는 WebKit에서도 본다. 방문 기록은 세 엔진에서 확인한다.
    { name: "firefox", use: { browserName: "firefox" }, testMatch: ["marker-browser.spec.ts", "back-dismiss-browser.spec.ts", "back-dismiss-mixed-browser.spec.ts"] },
    { name: "webkit", use: { browserName: "webkit" }, testMatch: ["marker-browser.spec.ts", "back-dismiss-browser.spec.ts", "back-dismiss-mixed-browser.spec.ts", "sheet-swipe-browser.spec.ts", "typed-before-ready-browser.spec.ts", "scroll-lock-browser.spec.ts", "pending-browser.spec.ts", "request-id-browser.spec.ts", "text-size-browser.spec.ts"] },
  ],
  webServer: {
    command: "npm exec -- next start --hostname 127.0.0.1 --port 13010",
    cwd: app,
    url: "http://127.0.0.1:13010/radix-contracts",
    reuseExistingServer: false,
  },
});
