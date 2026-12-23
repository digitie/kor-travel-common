// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

for (const width of [320, 390, 1280]) {
  test(`외부 API 키 설정 — ${width}px에서 저장, 지우기, 풀 수 없는 상태`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/provider-keys-contracts");
    const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    const field = (label: string) => page.locator('[data-slot="secret-field"]').filter({ has: page.getByText(label, { exact: true }) });
    const status = page.getByRole("status");
    await expect(field("지도 타일")).toContainText("관리 화면에서 저장 · 2026-12-23 10:02:03 · admin");
    await expect(field("주소 검색")).toContainText("환경 설정의 값 사용");
    await expect(field("수집 전용 자료")).toContainText("저장 안 함");
    await expect(field("날씨")).toContainText("미설정");
    await expect(field("대중교통")).toContainText("읽을 수 없음");
    await fits();

    const weather = page.getByLabel("날씨", { exact: true });
    await weather.fill("short");
    await page.getByRole("button", { name: "저장", exact: true }).click();
    await expect(page.locator('[data-slot="settings-notice"][data-tone="error"]')).toContainText("8~1024자");
    await weather.fill("fake-weather-key-0004");
    await weather.press("Enter");
    await expect(status).toHaveText("저장했습니다.");
    await expect(field("날씨")).toContainText("····0004");
    await expect(weather).toHaveValue("");

    // 풀 수 없는 값은 입력이 막혀 있고, 지우면 다시 넣을 수 있다.
    const transit = page.getByLabel("대중교통", { exact: true });
    await expect(transit).toBeDisabled();
    const clear = page.getByRole("button", { name: "대중교통 저장한 값 지우기" });
    await clear.click();
    await page.getByRole("button", { name: "취소" }).click();
    await expect(clear).toBeFocused();
    await clear.click();
    await fits();
    await page.getByRole("button", { name: "지우기", exact: true }).click();
    await expect(status).toHaveText("저장한 값을 지웠습니다.");
    await expect(status).toBeFocused();
    await expect(clear).toHaveCount(0);
    await expect(transit).toBeEnabled();

    // 암호화 키가 없으면 저장은 막히고 지우기는 된다.
    await page.getByLabel("암호화 키 없음").check();
    await expect(page.locator('input[type="password"]')).toHaveCount(0);
    await expect(field("지도 타일")).toContainText("환경 변수 EXAMPLE_MAP_TILE_API_KEY");
    await page.getByRole("button", { name: "지도 타일 저장한 값 지우기" }).click();
    await page.getByRole("button", { name: "지우기", exact: true }).click();
    await expect(field("지도 타일")).toContainText("미설정");
    await fits();
  });
}
