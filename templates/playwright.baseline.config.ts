// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { resolve } from "node:path";
import { defineConfig } from "@playwright/test";

const baseURL = process.env.KT_BASELINE_URL;
if (!baseURL || !/^https?:$/.test(new URL(baseURL).protocol)) {
  throw new Error("KT_BASELINE_URL에 시험용 앱의 HTTP(S) 주소를 지정하세요.");
}

export default defineConfig({
  testMatch: "**/playwright.baseline.ts",
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
  use: { baseURL, contextOptions: { reducedMotion: "reduce" }, storageState: process.env.KT_BASELINE_STORAGE_STATE },
  retries: 0,
  reporter: "list",
  workers: 1,
  outputDir: resolve("test-results/kt-baseline"),
  snapshotDir: resolve(process.env.KT_BASELINE_DIR || ".kt-baseline"),
  snapshotPathTemplate: "{snapshotDir}/{arg}{ext}",
  // 비교할 기준선이 없으면 새 그림을 정답으로 쓰지 않고 실패한다.
  updateSnapshots: "none",
});
