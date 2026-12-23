// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

for (const width of [320, 390, 1280]) {
  test(`외부 키 — ${width}px에서 발급, 바꾸기, 사용량, 폐기`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/external-keys-contracts");
    const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    const button = (name: string) => page.getByRole("button", { name, exact: true });
    const dialog = page.getByRole("dialog");
    const status = page.getByRole("status");
    await fits();

    await button("키 발급").click();
    await expect(dialog.getByLabel("이름", { exact: true })).toBeFocused();
    await dialog.getByLabel("이름", { exact: true }).fill("새 지도");
    await dialog.getByLabel("브라우저 지도").check();
    await expect(dialog.getByLabel("하루 한도(회)")).toHaveValue("20,000");
    await expect(button("발급")).toBeDisabled();
    await dialog.getByLabel("쓸 수 있는 사이트").fill("https://new.example");
    await dialog.getByLabel("쓸 수 있는 사이트").press("Enter");
    // 원문은 바깥을 눌러도 닫히지 않고, 닫으면 다시 볼 수 없다.
    await expect(page.locator('[data-slot="external-key-value"]')).toHaveText("Example-Only-aaaa09");
    await expect(button("키 복사")).toBeFocused();
    await page.mouse.click(2, 2);
    await expect(dialog).toBeVisible();
    await fits();
    await dialog.getByRole("button", { name: "닫기" }).first().click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByText("Example-Only-aaaa09")).toHaveCount(0);
    await expect(status).toHaveText("‘새 지도’ 키를 발급했습니다.");
    await expect(status).toBeFocused();

    await button("여행 지도 키 바꾸기").click();
    await expect(button("저장")).toBeDisabled();
    await dialog.getByLabel("하루 한도(회)").fill("5");
    await expect(dialog.getByRole("status")).toContainText("오늘 이미 12회");
    await dialog.getByLabel("하루 한도(회)").fill("30,000");
    await fits();
    await button("저장").click();
    await expect(status).toHaveText("‘여행 지도’ 키를 바꿨습니다. 몇 초 안에 적용됩니다.");
    await expect(page.getByText("/ 30,000회").filter({ visible: true })).toHaveCount(1);
    await expect(button("여행 지도 키 바꾸기")).toBeFocused();

    await button("일정 앱 키 사용량").click();
    await page.getByText("날짜별 숫자 보기").click();
    await expect(page.getByRole("table", { name: /날짜별 호출 수/ }).getByRole("row")).toHaveCount(31);
    await fits();
    await button("일정 앱 키 폐기").click();
    await page.getByRole("alertdialog").getByRole("button", { name: "폐기" }).click();
    await expect(status).toHaveText("‘일정 앱’ 키를 폐기했습니다.");
    await expect(status).toBeFocused();
    await expect(button("일정 앱 키 바꾸기")).toHaveCount(0);
  });
}
