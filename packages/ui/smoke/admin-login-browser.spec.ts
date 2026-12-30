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

for (const width of [320, 1280]) {
  test(`관리자 로그인 — 메뉴 색을 넘기지 않으면 ${width}px 화면 가운데에 폼만 둔다`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/admin-login/plain");
    const main = page.getByRole("main", { name: "관리자 로그인" });
    await expect(main.getByRole("button", { name: "로그인" })).toBeEnabled();
    await expect(page.locator('[data-kt-surface="rail"]')).toHaveCount(0);
    const box = (await main.getByRole("form", { name: "로그인" }).boundingBox())!;
    expect(Math.abs(box.x + box.width / 2 - width / 2)).toBeLessThan(2);
    expect(Math.abs(box.y + box.height / 2 - 450)).toBeLessThan(2);
    // 감싼 div가 배치에 끼어들면 폼이 main의 바로 아래 자리를 잃는다.
    expect(await main.locator("[data-slot=login-form]").evaluate(form =>
      getComputedStyle(form.parentElement!).display)).toBe("contents");
  });

  test(`첫 비밀번호 화면 — ${width}px에서 로그인과 같은 메뉴 자리를 쓰고 글자 200%에서 넘치지 않는다`, async ({ page }) => {
    await page.route("**/api/auth/password", route => route.fulfill({ json: { version: 1 } }));
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/admin-login/password");
    const submit = page.getByRole("button", { name: "비밀번호 변경" });
    await expect(submit).toBeVisible();
    const rail = page.locator("[data-slot=admin-login-rail]");
    expect((await rail.boundingBox())!.width).toBe(width >= 1024 ? 256 : width);
    await expect(submit).toHaveCSS("background-color",
      await rail.evaluate(element => getComputedStyle(element).backgroundColor));
    expect((await submit.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    await page.evaluate(() => { document.documentElement.style.fontSize = "32px"; });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}

test("강제 색상 모드에서 메뉴 자리의 경계와 로그인 단추의 테두리가 보인다", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/admin-login");
  await expect(page.locator("[data-slot=admin-login-rail]")).toHaveCSS("border-right-width", "1px");
  const submit = page.locator("[data-slot=login-submit]");
  await expect(submit).toHaveCSS("border-top-width", "1px");
  await expect(submit).not.toHaveCSS("border-top-color", "rgba(0, 0, 0, 0)");
});

test("메뉴 색을 생략한 로그인도 401 뒤에 아이디와 기본 배치를 유지하고 키보드로 재시도한다", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 900 });
  let attempts = 0;
  await page.route("**/api/auth/login", route => {
    attempts++;
    return route.fulfill({ status: 401, json: {} });
  });
  await page.goto("/admin-login/plain");
  const form = page.getByRole("form", { name: "로그인" });
  const user = form.getByLabel("아이디");
  const secretInput = form.getByLabel("비밀번호");
  await expect(form.getByRole("button", { name: "로그인" })).toBeEnabled();
  await user.fill("mock-admin");
  for (const width of [320, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    await secretInput.fill("sample");
    await expect(form.getByRole("alert")).toBeEmpty();
    await secretInput.press("Enter");
    await expect(form.getByRole("alert")).toHaveText("아이디 또는 비밀번호가 올바르지 않습니다.");
    await expect(user).toHaveValue("mock-admin");
    await expect(secretInput).toHaveValue("");
    await expect(secretInput).toBeFocused();
    await expect(secretInput).toHaveAttribute("aria-invalid", "true");
    await expect(form.locator("[data-slot=login-brand]")).toHaveText("Geocoder Admin UI");
    await expect(page.locator('[data-kt-surface="rail"]')).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  expect(attempts).toBe(2);
});
