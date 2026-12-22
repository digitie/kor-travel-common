// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

const path = "/back-dismiss-contracts";
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const sheet = (page: Page) => page.locator('[data-slot="detail-sheet"]');

/** 이전 페이지를 하나 두고 지도 화면을 연다. 스크롤을 내려 되돌아가는지도 함께 본다. */
async function open(page: Page) {
  await page.goto("/radix-contracts");
  await page.goto(path);
  await button(page, "첫 장소").click();
  await expect(sheet(page)).toBeVisible();
  // 지도에서 고르면 초점이 상세로 온다.
  await expect(sheet(page)).toBeFocused();
}
/** 열린 창이 없고 뒤로 한 번이면 이전 페이지다. */
async function expectNoTrace(page: Page) {
  await expect(sheet(page)).toHaveCount(0);
  await expect(page).toHaveURL(new RegExp(path));
  await page.goBack();
  await expect(page).toHaveURL(/radix-contracts/);
}

for (const { name, viewport, docked } of [
  { name: "좁은 화면", viewport: { width: 390, height: 844 }, docked: false },
  { name: "넓은 화면", viewport: { width: 1440, height: 900 }, docked: true },
]) {
  test.describe(name, () => {
    test.use({ viewport });

    test("뒤로 가기가 한 단계씩 닫고 스크롤을 유지한다", async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", error => errors.push(error.message));
      await open(page);
      await expect(sheet(page)).toHaveAttribute("data-docked", String(docked));
      if (!docked) {
        await button(page, "상세 크게 보기").click();
        await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
      }
      await button(page, "날씨 보기").click();
      await page.evaluate(() => window.scrollTo(0, 400));
      await page.goBack();
      await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeVisible();
      if (!docked) {
        await page.goBack();
        await expect(sheet(page)).toHaveAttribute("data-expanded", "false");
      }
      await page.goBack();
      await expect(sheet(page)).toHaveCount(0);
      expect(await page.evaluate(() => window.scrollY)).toBe(400);
      await expectNoTrace(page);
      expect(errors).toEqual([]);
    });

    test("닫기 버튼과 Escape 뒤에도 기록이 남지 않고 연 곳으로 초점이 돌아간다", async ({ page }) => {
      await open(page);
      await page.goBack();
      await expect(sheet(page)).toHaveCount(0);
      // Safari는 마우스로 누른 버튼에 초점을 주지 않으므로 키보드로 연다.
      await button(page, "첫 장소").press("Enter");
      await expect(sheet(page)).toBeFocused();
      await button(page, "날씨 보기").click();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(sheet(page)).toHaveCount(0);
      await expect(button(page, "첫 장소")).toBeFocused();
      await button(page, "둘째 장소").press("Enter");
      await page.evaluate(() => window.scrollTo(0, 300));
      await page.getByRole("button", { name: "닫기", exact: true }).click();
      await expect(sheet(page)).toHaveCount(0);
      await expect(button(page, "둘째 장소")).toBeFocused();
      await expectNoTrace(page);
    });

    test("지도를 막지 않고 다른 장소를 누르면 내용만 바뀐다", async ({ page }) => {
      await open(page);
      await page.getByRole("button", { name: /^지도 \d/ }).click();
      await expect(page.getByRole("button", { name: "지도 1" })).toBeVisible();
      await button(page, "둘째 장소").click();
      await expect(page.getByRole("dialog", { name: "둘째 장소" })).toBeFocused();
      const search = page.getByRole("textbox", { name: "지도 검색" });
      await search.focus();
      await page.keyboard.press("Escape");
      await expect(sheet(page)).toBeVisible();
      await page.goBack();
      await expectNoTrace(page);
    });
  });
}

test("빠르게 두 번 눌러도 두 단계만 닫는다", async ({ page, browserName }) => {
  await open(page);
  await button(page, "날씨 보기").click();
  // WebKit은 같은 차례에 부른 back()을 하나로 합치므로 짧은 간격을 둔다.
  await page.evaluate(gap => { history.back(); if (gap) setTimeout(() => history.back(), gap); else history.back(); }, browserName === "webkit" ? 30 : 0);
  await expectNoTrace(page);
});

test("닫자마자 이동해도 취소되지 않고, 돌아온 뒤 뒤로 한 번이면 나간다", async ({ page }) => {
  await open(page);
  await button(page, "닫고 이동").click();
  await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
  await page.waitForTimeout(300);
  await expect(page).toHaveURL(/\/next$/);
  await page.goBack();
  await expectNoTrace(page);
});

test("창을 연 채 링크로 이동하면 돌아올 때 닫힌 창의 기록을 건너뛴다", async ({ page }) => {
  await open(page);
  await page.getByRole("link", { name: "다음 페이지로" }).click();
  await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
  await page.goForward();
  await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
  await expectNoTrace(page);
});

for (const name of ["닫고 새 문서로", "닫고 조금 뒤 새 문서로"]) test(`${name} 가도 취소되지 않는다`, async ({ page }) => {
  // 서버가 늦게 답해도 그 사이의 기록 정리가 이동을 끊지 않는다.
  await page.route(/full=1/, async route => { await new Promise(resolve => setTimeout(resolve, 400)); await route.continue(); });
  await open(page);
  await button(page, name).click();
  await expect(page).toHaveURL(/full=1/);
  await page.goBack();
  await expectNoTrace(page);
});

test("새로 고침 뒤 남은 기록이 헛돌지 않는다", async ({ page }) => {
  await open(page);
  await page.reload();
  await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
  await page.waitForTimeout(300);
  await expectNoTrace(page);
});

test("앞으로 가기는 닫은 창을 다시 열지 않고, 창이 열린 동안 바뀐 주소는 닫아도 유지한다", async ({ page }) => {
  await open(page);
  await button(page, "확대 9").click();
  await expect(page.getByTestId("zoom")).toHaveText("9");
  await page.goBack();
  await expect(sheet(page)).toHaveCount(0);
  await expect(page).toHaveURL(/zoom=9/);
  await page.evaluate(() => history.forward());
  await page.waitForTimeout(300);
  await expect(sheet(page)).toHaveCount(0);
  await expect(page.getByTestId("zoom")).toHaveText("9");
  await expectNoTrace(page);
});

test("저장하지 않은 내용은 먼저 묻고, 계속 쓰면 기록이 원래대로다", async ({ page }) => {
  await page.goto("/radix-contracts");
  await page.goto(path);
  await button(page, "입력 창 열기").click();
  await page.getByRole("textbox", { name: "이름" }).fill("부산");
  await page.goBack();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  // 사람이 다시 누르는 간격. 되돌리는 이동(수 ms)과 겹친 뒤로 가기는 브라우저가 버린다.
  await page.waitForTimeout(100);
  await page.goBack();
  await expect(page.getByRole("alertdialog")).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "이름" })).toHaveValue("부산");
  await page.goBack();
  await button(page, "계속 쓰기").click();
  await expect(page.getByRole("alertdialog")).toHaveCount(0);
  await page.goBack();
  await button(page, "버리기").click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.waitForTimeout(300);
  await expectNoTrace(page);
});

test("바깥을 눌러 닫아도 기록이 남지 않는다", async ({ page }) => {
  await page.goto("/radix-contracts");
  await page.goto(path);
  await button(page, "입력 창 열기").click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.mouse.click(5, 5);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expectNoTrace(page);
});

test.describe("끌기", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
  async function drag(page: Page, distance: number) {
    const box = (await page.locator('[data-slot="detail-sheet-title"]').boundingBox())!;
    const x = box.x + 20;
    const y = box.y + box.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x, y + distance / 2, { steps: 5 });
    await page.mouse.move(x, y + distance, { steps: 5 });
    await page.waitForTimeout(150);
    await page.mouse.up();
  }
  test("한 번에 한 단계만 바뀌고 조금 끌면 그대로다", async ({ page }) => {
    await open(page);
    const height = async () => (await sheet(page).boundingBox())!.height;
    const peek = Math.round(844 * 0.45);
    await expect.poll(height).toBeCloseTo(peek, 0);
    await drag(page, -30);
    await expect.poll(height).toBeCloseTo(peek, 0);
    await drag(page, -200);
    await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
    await expect.poll(height).toBe(844 - 56);
    await drag(page, 400);
    await expect(sheet(page)).toHaveAttribute("data-expanded", "false");
    await expect.poll(height).toBeCloseTo(peek, 0);
    await drag(page, 120);
    await expectNoTrace(page);
  });
});
