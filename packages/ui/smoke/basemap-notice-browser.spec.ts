// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

// 좁은 화면에서 바탕지도 안내가 지도를 절반 가까이 가리던 것을 줄였다. 480px부터는 예전 모양이다.
for (const [width, tallest] of [[320, 152], [390, 133], [479, 133], [480, 123], [768, 123]] as const) {
  test(`바탕지도 안내는 낮고 단추는 한 줄이다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 700 });
    await page.goto("/basemap-notice-contracts");
    const notice = page.locator('[data-slot="basemap-notice"]');
    const retry = page.getByRole("button", { name: "바탕지도 다시 불러오기" });
    const close = page.getByRole("button", { name: "바탕지도 안내 닫기" });
    await expect(notice).toBeVisible();
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    const box = (await notice.boundingBox())!;
    expect(box.height).toBeLessThanOrEqual(tallest);
    expect(await notice.evaluate(el => getComputedStyle(el).display)).toBe(width < 480 ? "block" : "grid");
    const lines = (el: Element) => { const range = document.createRange(); range.selectNodeContents(el); return new Set([...range.getClientRects()].map(rect => Math.round(rect.top))).size; };
    expect(await retry.evaluate(lines)).toBe(1);
    for (const control of [retry, close]) {
      // Firefox의 좌표 차분은 44px을 43.9999847로 반환할 수 있어 DOMRect의 크기를 직접 읽는다.
      const { x, y, width: w, height } = await control.evaluate(el => {
        const { x, y, width, height } = el.getBoundingClientRect();
        return { x, y, width, height };
      });
      expect(Math.min(w, height)).toBeGreaterThanOrEqual(44);
      expect(x >= box.x && x + w <= box.x + box.width + 1 && y >= box.y && y + height <= box.y + box.height + 1).toBe(true);
    }
    // 제목이 아이콘이나 닫기 단추와 겹치지 않는다.
    const [title, icon, x] = await Promise.all([
      notice.locator("strong").evaluate(el => { const range = document.createRange(); range.selectNodeContents(el); const rect = range.getBoundingClientRect(); return { left: rect.left, right: rect.right }; }),
      notice.locator("> svg").boundingBox(), close.boundingBox()]);
    expect(title.left).toBeGreaterThanOrEqual(icon!.x + icon!.width);
    expect(title.right).toBeLessThanOrEqual(x!.x);
    // 넘친 것을 자르는 안내 안에서도 초점 테두리가 다 보인다.
    for (const control of [retry, close]) {
      await page.keyboard.press("Tab");
      await expect(control).toBeFocused();
      expect(await control.evaluate(el => {
        const style = getComputedStyle(el), notice = el.closest<HTMLElement>('[data-slot="basemap-notice"]')!;
        const reach = parseFloat(style.outlineOffset) + parseFloat(style.outlineWidth);
        const [at, edge] = [el.getBoundingClientRect(), notice.getBoundingClientRect()];
        const cut = getComputedStyle(notice).overflowY !== "visible" && (at.top - reach < edge.top || at.right + reach > edge.right || at.bottom + reach > edge.bottom);
        return { style: style.outlineStyle, cut };
      })).toEqual({ style: "solid", cut: false });
    }
    await retry.click();
    await expect(page.getByText("다시 시도 1번")).toBeVisible();
    await close.click();
    await expect(notice).toHaveCount(0);
  });
}

test("320px에서 글자를 200%로 키워도 안내가 옆으로 넘치지 않고 단추가 눌린다", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 900 });
  await page.goto("/basemap-notice-contracts");
  await page.addStyleTag({ content: "html { font-size: 200% }" });
  const notice = page.locator('[data-slot="basemap-notice"]');
  expect(await notice.evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(0);
  // 지도 위로 솟으면 닫기 단추가 잘린다.
  const map = (await page.getByRole("region", { name: "지도" }).boundingBox())!;
  expect((await notice.boundingBox())!.y).toBeGreaterThanOrEqual(map.y);
  await page.getByRole("button", { name: "바탕지도 다시 불러오기" }).click();
  await expect(page.getByText("다시 시도 1번")).toBeVisible();
  await page.getByRole("button", { name: "바탕지도 안내 닫기" }).click();
  await expect(notice).toHaveCount(0);
});
