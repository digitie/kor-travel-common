// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// KT_BASELINE_URL은 시험용 앱 주소, KT_BASELINE_ROUTES는 쉼표로 나눈 경로(기본 /).
// KT_BASELINE_STORAGE_STATE는 필요할 때만 주는 시험 계정 상태 파일 경로다.
// KT_BASELINE_DIR(기본 .kt-baseline/)와 상태 파일은 .gitignore에 넣는다.
// KT_BASELINE_MODE는 capture(기본) 또는 compare다. 두 모드에서 같은 출력 경로를 쓴다.
import { expect, test } from "@playwright/test";

// docs/standards/responsive-web.md RW-3
const WIDTHS = [320, 375, 414, 768, 1024, 1440];
const routes = (process.env.KT_BASELINE_ROUTES ?? "/").split(",").map(route => route.trim());
const mode = process.env.KT_BASELINE_MODE ?? "capture";
if (mode !== "capture" && mode !== "compare") throw new Error("KT_BASELINE_MODE는 capture 또는 compare여야 합니다.");

const slugs = new Set<string>();
for (const route of routes) {
  if (!route.startsWith("/") || route.startsWith("//") || route.includes("\\")) {
    throw new Error("시험 경로는 /로 시작하는 앱 내부 경로여야 합니다.");
  }
  const slug = route.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "").toLowerCase() || "root";
  if (slugs.has(slug)) throw new Error("기준선 파일 이름이 겹칩니다. 경로를 나누어 실행하세요.");
  slugs.add(slug);
  for (const width of WIDTHS) {
    test(slug + " " + width, async ({ page }, info) => {
      await page.setViewportSize({ width, height: 900 });
      const response = await page.goto(route);
      expect(response?.ok(), "화면을 불러오지 못했습니다.").toBe(true);
      await page.evaluate(async () => { await document.fonts.ready; });
      const name = slug + "-" + width + ".png";
      const options = { fullPage: true, animations: "disabled" } as const;
      if (mode === "compare") {
        await expect(page).toHaveScreenshot(name, { ...options, maxDiffPixels: 0, threshold: 0 });
      } else {
        await page.screenshot({ ...options, path: info.snapshotPath(name) });
      }
    });
  }
}
