// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

// 창과 상세 패널을 닫으면 초점이 연 자리로 돌아간다. 여는 방법과 닫는 방법을 모두 짝지어 본다.
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const outside = (page: Page) => page.getByText("빈 자리").click();
const escape = (page: Page) => page.keyboard.press("Escape");

for (const keyboard of [false, true]) {
  const press = async (page: Page, name: string) => { if (keyboard) { await button(page, name).focus(); await page.keyboard.press("Enter"); } else await button(page, name).click(); };
  const by = keyboard ? "키보드로 열기" : "눌러 열기";
  test.describe(by, () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto("/focus-return-contracts");
    });

    for (const [how, close] of [["Escape", escape], ["바깥 누르기", outside]] as const) {
      test(`Popover — ${how}`, async ({ page }) => {
        await press(page, "필터");
        await expect(page.getByLabel("필터 값")).toBeFocused();
        await close(page);
        await expect(page.getByLabel("필터 값")).toHaveCount(0);
        await expect(button(page, "필터")).toBeFocused();
      });
    }

    test("Popover를 열어 둔 채 다른 입력 칸을 누르면 그 칸에 머문다", async ({ page }) => {
      await press(page, "필터");
      const other = page.getByLabel("다른 입력 칸");
      await other.click();
      await expect(page.getByLabel("필터 값")).toHaveCount(0);
      await page.waitForTimeout(300);
      await expect(other).toBeFocused();
    });

    for (const [how, close] of [["Escape", escape], ["바깥 누르기", outside], ["닫기 단추", (page: Page) => button(page, "창 닫기").click()]] as const) {
      test(`트리거 없이 연 Popover — ${how}`, async ({ page }) => {
        await press(page, "트리거 없이 열기");
        await expect(page.getByLabel("창 값")).toBeFocused();
        await close(page);
        await expect(page.getByLabel("창 값")).toHaveCount(0);
        await expect(button(page, "트리거 없이 열기")).toBeFocused();
      });
    }

    for (const [how, close] of [["Escape", escape], ["뒤로 가기", (page: Page) => page.goBack()], ["닫기 단추", (page: Page) => button(page, "닫기").click()]] as const) {
      test(`DetailSheet — ${how}`, async ({ page }) => {
        await press(page, "상세 열기");
        const sheet = page.getByRole("dialog", { name: "첫 장소" });
        await expect(sheet).toBeFocused();
        await close(page);
        await expect(sheet).toHaveCount(0);
        await expect(button(page, "상세 열기")).toBeFocused();
      });

      test(`지도 마커로 연 DetailSheet — ${how}`, async ({ page }) => {
        await page.getByTestId("marker").click();
        const sheet = page.getByRole("dialog", { name: "마커 장소" });
        await expect(sheet).toBeFocused();
        await close(page);
        await expect(sheet).toHaveCount(0);
        await expect(page.getByTestId("map")).toBeFocused();
      });

      test(`Popover 안에서 연 DetailSheet는 그 Popover의 단추로 — ${how}`, async ({ page }) => {
        await press(page, "더 보기");
        await press(page, "메뉴에서 상세 열기");
        const sheet = page.getByRole("dialog", { name: "메뉴에서 연 장소" });
        await expect(sheet).toBeFocused();
        await page.waitForTimeout(300);
        await expect(sheet).toBeFocused();
        await close(page);
        await expect(sheet).toHaveCount(0);
        await expect(button(page, "더 보기")).toBeFocused();
      });
    }

    for (const [how, close] of [["Escape", escape], ["바깥 누르기", outside], ["뒤로 가기", (page: Page) => page.goBack()]] as const) {
      test(`뒤로 가기를 켠 Popover — ${how}`, async ({ page }) => {
        await press(page, "안내");
        await expect(page.getByLabel("안내 값")).toBeFocused();
        await close(page);
        await expect(page.getByLabel("안내 값")).toHaveCount(0);
        await expect(button(page, "안내")).toBeFocused();
        expect(new URL(page.url()).pathname).toBe("/focus-return-contracts");
      });
    }

    test("열어 둔 채 끄면 창은 남고 뒤로 가기는 이전 페이지로 간다", async ({ page }) => {
      await press(page, "안내");
      await button(page, "뒤로 가기 끄기").click();
      await expect(page.getByLabel("안내 값")).toBeVisible();
      // 창은 뒤로 가기를 받지 않는다. 이전 페이지로 간다.
      await page.goBack();
      await expect(page).not.toHaveURL(/focus-return-contracts/);
    });

    test("DetailSheet 안의 Popover는 뒤로 가기로 그것만 닫힌다", async ({ page }) => {
      await press(page, "상세 열기");
      await press(page, "영업시간");
      await expect(page.getByText("매일 9시")).toBeVisible();
      await page.goBack();
      await expect(page.getByText("매일 9시")).toHaveCount(0);
      await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeVisible();
      await expect(button(page, "영업시간")).toBeFocused();
      await page.goBack();
      await expect(button(page, "상세 열기")).toBeFocused();
    });

    test("DetailSheet 안의 Popover는 Escape로 그것만 닫힌다", async ({ page }) => {
      await press(page, "상세 열기");
      await press(page, "영업시간");
      await expect(page.getByText("매일 9시")).toBeVisible();
      await escape(page);
      await expect(page.getByText("매일 9시")).toHaveCount(0);
      await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeVisible();
      await expect(button(page, "영업시간")).toBeFocused();
      await escape(page);
      await expect(button(page, "상세 열기")).toBeFocused();
    });
  });
}

// Safari는 누른 단추에 초점을 주지 않고, 초점을 받을 수 있는 가까운 바깥 요소(상세 패널)에 준다.
for (const [how, close] of [["Escape", escape], ["단추를 다시 누르기", (page: Page) => button(page, "영업시간").evaluate((el: HTMLElement) => { el.closest<HTMLElement>("[role=dialog]")!.focus(); el.click(); })]] as const) {
  test(`단추가 초점을 받지 않아도 Popover를 닫으면 그 단추로 간다 — ${how}`, async ({ page }) => {
    await page.goto("/focus-return-contracts");
    await button(page, "상세 열기").click();
    await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeFocused();
    await button(page, "영업시간").evaluate((el: HTMLElement) => el.click());
    const hours = page.getByRole("dialog", { name: "영업시간 창" });
    await expect(hours).toBeVisible();
    await expect(hours).toBeFocused();
    await close(page);
    await expect(hours).toHaveCount(0);
    await expect(page.getByRole("button", { name: "영업시간" })).toBeFocused();
  });
}
