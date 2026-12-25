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
    // Playwright의 click은 단추가 잠깐 가려지면 화면을 직접 굴린다. 재려는 것은 창이 바꾼 자리라서 단추에서 바로 누른다.
    await page.getByRole("button", { name: kind }).evaluate((button: HTMLElement) => button.click());
    await expect(page.locator("body[data-scroll-locked]")).toHaveCount(1);
    expect(await state(page)).toEqual(before);
    if (kind === "겹친 창") {
      await page.getByRole("button", { name: "위 창" }).click();
      await expect(page.getByRole("alertdialog")).toBeVisible();
      expect(await state(page)).toEqual(before);
      // 뜨는 순간의 Esc는 아무 창도 닫지 않을 수 있다. 그때만 한 번 더 누른다.
      await expect(async () => {
        await page.keyboard.press("Escape");
        await expect(page.getByRole("alertdialog")).toHaveCount(0, { timeout: 1000 });
      }).toPass();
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

for (const width of [390, 1440]) test(`위 창이 뜨는 순간 누른 Esc가 아래 창을 닫지 않는다 (${width}px)`, async ({ page }) => {
  await page.setViewportSize({ width, height: 800 });
  await page.goto("/scroll-lock-contracts");
  await page.getByRole("button", { name: "겹친 창" }).click();
  const lower = page.getByRole("dialog", { name: "아래 창", includeHidden: true });
  await expect(lower).toBeVisible();
  // 위 창이 문서에 붙은 바로 그 순간에 누른다. 이용자가 단추를 누르고 곧바로 Esc를 누르거나 기기가 느릴 때와 같다.
  await page.evaluate(() => new MutationObserver((_, observer) => {
    if (!document.querySelector('[role="alertdialog"]')) return;
    observer.disconnect();
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  }).observe(document.body, { childList: true }));
  await page.getByRole("button", { name: "위 창" }).evaluate((button: HTMLElement) => button.click());
  await expect(page.getByRole("alertdialog")).toBeVisible();
  await page.waitForTimeout(300);
  await expect(lower).toBeVisible();
  // 그 뒤로는 하나씩 닫힌다.
  await page.keyboard.press("Escape");
  await expect(page.getByRole("alertdialog")).toHaveCount(0);
  await expect(lower).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(lower).toHaveCount(0);
});
