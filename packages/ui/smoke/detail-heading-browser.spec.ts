// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

// 상세 머리글의 높이를 글 한두 줄로 묶어 두어, 앱이 설명 줄과 단추를 함께 넣으면 제목이 잘리고 단추가 사라졌다.

/** 머리글 안의 제목과 단추 가운데 다 보이지 않는 것(잘라 내는 조상까지 본다). */
const clipped = (page: Page) => page.locator(".kt-map-detail-header").evaluate((header) =>
  [...header.querySelectorAll<HTMLElement>("h2, button")].filter((element) => {
    const box = element.getBoundingClientRect();
    for (let parent = element.parentElement; parent && parent !== document.body; parent = parent.parentElement) {
      if (getComputedStyle(parent).overflowY === "visible") continue;
      const edge = parent.getBoundingClientRect();
      if (box.top < edge.top - 1 || box.bottom > edge.bottom + 1 || box.left < edge.left - 1 || box.right > edge.right + 1) return true;
    }
    return false;
  }).map((element) => element.getAttribute("aria-label") ?? element.textContent));

for (const { width, hasTouch } of [{ width: 320, hasTouch: true }, { width: 390, hasTouch: true }, { width: 768, hasTouch: true }, { width: 1440, hasTouch: false }]) {
  test.describe(`${width}px ${hasTouch ? "터치" : "마우스"}`, () => {
    test.use({ viewport: { width, height: 800 }, hasTouch });
    for (const query of ["", "?long"]) test(`상세 머리글의 제목과 단추가 잘리지 않는다${query && " (긴 이름)"}`, async ({ page }) => {
      await page.goto(`/detail-heading-contracts${query}`);
      expect(await clipped(page)).toEqual([]);
      for (const name of ["도움말", "새로고침", "위치로 이동", "닫기"]) {
        await page.getByRole("button", { name: name === "닫기" ? "상세 닫기" : name, exact: true }).click();
        await expect(page.getByTestId("pressed")).toHaveText(name);
      }
      expect((await page.locator('[data-slot="map-detail-body"]').boundingBox())!.height).toBeGreaterThanOrEqual(150);
    });
  });
}

test.describe("낮은 지도", () => {
  test.use({ viewport: { width: 390, height: 800 }, hasTouch: true });
  for (const height of [240, 160]) test(`${height}px에서도 본문과 닫기가 남고 머리글 단추까지 갈 수 있다`, async ({ page }) => {
    await page.goto("/detail-heading-contracts?long");
    await page.getByTestId("frame").evaluate((frame, value) => { frame.style.height = `${value}px`; }, height);
    expect((await page.locator('[data-slot="map-detail-body"]').boundingBox())!.height).toBeGreaterThanOrEqual(63);
    const close = (await page.getByRole("button", { name: "상세 닫기" }).boundingBox())!;
    const frame = (await page.getByTestId("frame").boundingBox())!;
    expect(close.y).toBeGreaterThanOrEqual(frame.y);
    expect(close.y + close.height).toBeLessThanOrEqual(frame.y + frame.height);
    await page.getByRole("button", { name: "위치로 이동" }).click();
    await expect(page.getByTestId("pressed")).toHaveText("위치로 이동");
  });
});
