// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

for (const width of [320, 390, 1440]) test(`요청 번호는 화면을 밀지 않고 복사된다 (${width}px)`, async ({ page, context, browserName }) => {
  // WebKit에는 이 권한이 없다. 복사된 글은 Chromium에서만 읽는다.
  if (browserName === "chromium") await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.setViewportSize({ width, height: 900 });
  await page.goto("/request-id-contracts");
  const copies = page.getByRole("button", { name: "요청 번호 복사" });
  // 관리 화면 셋과 공개 화면의 서버 오류. 입력이 틀린 오류에는 없다.
  await expect(copies).toHaveCount(4);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/request-id-${width}.png`, fullPage: true });
  for (const note of await page.locator("[data-slot$=request-id-note], [data-slot=inline-error-request-id]").all()) expect(await note.evaluate(el => getComputedStyle(el).fontSize)).toBe("12px");
  if (browserName === "chromium") {
    await copies.first().click();
    await expect(page.getByText("복사했습니다")).toBeAttached();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toMatch(/^[0-9a-f-]{36}$/);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0);
});

test("제목에 빈칸이 이어져도 head가 바뀔 때 탭이 멈추지 않는다", async ({ page }) => {
  await page.goto("/request-id-contracts?spaces");
  await expect(page).toHaveTitle("날씨 - 시청 앞 광장");
  const writes = await page.evaluate(async () => {
    let count = 0;
    new MutationObserver((list) => { count += list.length; }).observe(document.head, { childList: true, characterData: true, subtree: true });
    document.head.append(document.createElement("meta"));
    await new Promise((done) => setTimeout(done, 300));
    return count;
  });
  expect(writes).toBeLessThan(6);
});

test("탭 제목은 상단 바와 같고, 다른 화면으로 옮기면 그 화면의 제목이 된다", async ({ page }) => {
  await page.goto("/request-id-contracts");
  await expect(page).toHaveTitle("날씨 - 수집 상태");
  await page.evaluate(() => { document.title = "늦게 온 제목"; });
  await expect(page).toHaveTitle("날씨 - 수집 상태");
});
