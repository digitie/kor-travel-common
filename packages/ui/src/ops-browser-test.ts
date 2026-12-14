// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Playwright 시험 전용 진입점. 앱의 경로·세션·응답 대기 방식은 호출자가 결정한다.
import { expect, type Page } from "@playwright/test";

export async function expectLogControls(page: Page) {
  const buttons = page.getByRole("group", { name: "로그 원천" }).getByRole("button");
  const search = page.getByRole("textbox", { name: "로그 검색" });
  await expect(buttons).toHaveCount(5);
  for (const control of [...await buttons.all(), search]) {
    const box = await control.boundingBox();
    expect(box?.width, "로그 조작 영역 너비").toBeGreaterThanOrEqual(24);
    expect(box?.height, "로그 조작 영역 높이").toBeGreaterThanOrEqual(24);
  }
}

export async function captureLogSearchPosition(page: Page, scrollY: number) {
  const field = page.getByRole("textbox", { name: "로그 검색" });
  await page.evaluate(y => window.scrollTo({ top: y, behavior: "instant" }), scrollY);
  expect(await page.evaluate(() => window.scrollY)).toBe(scrollY);
  const before = await field.boundingBox();
  if (!before) throw new Error("검색 입력이 보이지 않습니다.");
  expect(before.y).toBeGreaterThanOrEqual(0);
  return async function expectStableSearch(position?: { x: number; y: number }) {
    expect(await page.evaluate(() => window.scrollY)).toBe(scrollY);
    expect(await field.boundingBox(), "검색 입력 위치").toEqual(before);
    await field.blur();
    await page.touchscreen.tap(before.x + (position?.x ?? before.width / 2), before.y + (position?.y ?? before.height / 2));
    await expect(field).toBeFocused();
  };
}

export async function expectMobileLogDetail(page: Page) {
  const detail = page.getByRole("dialog", { name: "선택 로그 상세" });
  await expect(detail).toBeVisible();
  expect(await detail.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
  return detail;
}

/** 호출 목록 또는 JSON 대화상자가 현재 화면을 벗어나지 않는지 검사한다. */
export async function expectCallLayout(root: import("@playwright/test").Locator) {
  await expect(root).toBeVisible();
  await expect.poll(() => root.evaluate(element => {
    const rect = element.getBoundingClientRect();
    return rect.left >= -1 && rect.right <= innerWidth + 1 && element.scrollWidth <= element.clientWidth + 1
      && Array.from(element.querySelectorAll('[data-slot="table-container"]')).every(
        el => el.scrollWidth <= el.clientWidth + 1);
  })).toBe(true);
}

export async function expectCallJson(page: Page, button: import("@playwright/test").Locator,
  expected: string, forbidden: RegExp) {
  await button.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText(expected);
  await expectCallLayout(dialog);
  await expect(dialog).not.toContainText(forbidden);
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(button).toBeFocused();
}
