// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

for (const width of [320, 390, 1280]) {
  test(`관리자 로그인 — ${width}px에서 키보드 제출과 필드 오류 복구`, async ({ page }) => {
    await page.setViewportSize({ width, height: width === 320 ? 480 : 800 });
    await page.goto("/admin-login");
    const main = page.getByRole("main", { name: "관리자 로그인" });
    const form = main.getByRole("form", { name: "로그인" });
    const user = form.getByLabel("아이디");
    const secretInput = form.getByLabel("비밀번호");
    const submit = form.getByRole("button", { name: "로그인" });
    await expect(submit).toBeEnabled();
    await page.evaluate(() => document.fonts.ready);
    await expect(user).toHaveValue("admin");
    await expect(main.getByRole("combobox")).toHaveCount(0);
    // PC는 왼쪽 메뉴 자리, 좁은 화면은 위쪽 띠가 메뉴 색이다. 입력 칸은 남은 자리의 가운데에 온다.
    const rail = main.locator("[data-slot=admin-login-rail]");
    const railBox = (await rail.boundingBox())!;
    const railWidth = width >= 1024 ? 256 : 0;
    expect(railBox.x).toBe(0);
    expect(railBox.y).toBe(0);
    expect(railBox.width).toBe(railWidth || width);
    if (railWidth) expect(railBox.height).toBe(800);
    const railColor = await rail.evaluate((element) => getComputedStyle(element).backgroundColor);
    expect(railColor).not.toBe("rgba(0, 0, 0, 0)");
    await expect(submit).toHaveCSS("background-color", railColor);
    const box = (await form.boundingBox())!;
    expect(Math.abs(box.x + box.width / 2 - (railWidth + width) / 2)).toBeLessThan(2);
    for (const control of [user, secretInput, submit]) {
      expect((await control.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    }
    await secretInput.fill("sample");
    await submit.focus();
    await submit.press("Enter");
    await expect(form.getByRole("alert")).toHaveText("아이디 또는 비밀번호가 올바르지 않습니다.");
    await expect(secretInput).toHaveValue("");
    await expect(secretInput).toHaveAttribute("aria-invalid", "true");
    await expect(secretInput).toBeFocused();
    await secretInput.fill("retry");
    await expect(form.getByRole("alert")).toBeEmpty();
    await expect(secretInput).not.toHaveAttribute("aria-invalid", "true");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
