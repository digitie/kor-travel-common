// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

// 앱의 html에 `overflow-x: clip`이 있으면 창이 body에 거는 `overflow: hidden`이 화면으로 넘어가지 않아, 내린 화면에서 창을
// 열 때 sticky인 메뉴와 상단 바가 함께 밀려났다. 창이 떠 있는 동안과 닫은 뒤의 자리를 잰다.
const state = (page: Page) => page.evaluate(() => {
  const top = (id: string) => Math.round(document.querySelector(`[data-testid=${id}]`)!.getBoundingClientRect().top);
  return { menu: top("menu"), bar: top("bar"), y: Math.round(scrollY), x: Math.round(scrollX), left: Math.round(document.querySelector("[data-testid=menu]")!.getBoundingClientRect().left), width: document.documentElement.clientWidth };
});

for (const root of ["html", "both", "body"]) for (const width of [390, 1440]) for (const kind of ["확인 창", "옆 창", "겹친 창"]) {
  test(`화면을 내리고 ${kind}을 열어도 메뉴와 상단 바가 제자리에 있다 (${root}, ${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/scroll-lock-contracts?root=" + root);
    await page.getByTestId("menu").waitFor();
    await page.evaluate(() => scrollTo(0, 1000));
    const before = await state(page);
    expect(before).toMatchObject({ menu: 0, bar: 0, y: 1000, x: 0, left: 0 });
    await page.getByRole("button", { name: kind }).click();
    await expect(page.locator("body[data-scroll-locked]")).toHaveCount(1);
    expect(await state(page)).toEqual(before);
    if (kind === "겹친 창") {
      await page.getByRole("button", { name: "위 창" }).click();
      await expect(page.getByRole("alertdialog")).toBeVisible();
      expect(await state(page)).toEqual(before);
      // Radix는 위 창이 뜨고 수십 ms 안에 누른 Esc를 아래 창에 넘기기도 한다. 다 뜬 뒤에 누른다.
      await page.waitForTimeout(300);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("alertdialog")).toHaveCount(0);
      await expect(page.getByRole("dialog", { name: "아래 창" })).toBeVisible();
      expect(await state(page)).toEqual(before);
    }
    // 창 밖을 굴려도 뒤의 화면은 세로로도 가로로도 움직이지 않는다.
    await page.mouse.move(5, 780);
    await page.mouse.wheel(400, 400);
    await page.waitForTimeout(200);
    expect(await state(page)).toEqual(before);
    await page.keyboard.press("Escape");
    await expect(page.locator("body[data-scroll-locked]")).toHaveCount(0);
    expect(await state(page)).toEqual(before);
    await page.mouse.wheel(400, 0);
    await page.waitForTimeout(200);
    expect(await state(page)).toEqual(before);
  });
}
