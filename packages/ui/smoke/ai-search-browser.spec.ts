// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

for (const width of [320, 390, 1360]) {
  test(`AI 검색 설정과 출처 없는 결과 즉시 표시 · ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto("/ai-search");
    const model = page.getByRole("combobox", { name: "AI 검색 모델" });
    await expect(model).toHaveValue("gpt-6-luna");
    await model.selectOption("claude-haiku-5-5");
    await page.getByRole("button", { name: "저장", exact: true }).click();
    await expect(page.getByText("검색 모델을 저장했습니다.")).toBeVisible();
    await expect(model).toHaveValue("claude-haiku-5-5");
    const sources = page.locator('[data-slot="ai-search-sources"]');
    await expect(sources.getByRole("link")).toHaveCount(1);
    await page.getByRole("button", { name: "심층 조사" }).click();
    await expect(page.locator('[data-slot="ai-search-result"]')).toContainText("방화수류정");
    await expect(sources).toHaveCount(0);
    await expect(page.getByText("심층 조사를 요청했습니다.")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
