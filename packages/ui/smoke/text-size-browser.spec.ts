// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";
import { doubleText } from "./text-size";

/** 글자 한 줄이 들어가지 않는 부품. 선택 칸은 안쪽 여백에서 글자를 자르고, 나머지는 테두리를 넘는지 본다. */
const cut = (page: Page, selector: string) => page.locator(selector).evaluateAll((elements) => elements.map((element) => {
  const style = getComputedStyle(element), select = element.localName === "select";
  const room = element.clientHeight - (select ? parseFloat(style.paddingTop) + parseFloat(style.paddingBottom) : 0);
  const line = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.2;
  return { name: `${element.localName} ${element.getAttribute("aria-label") ?? element.textContent}`, short: Math.round((line - room) * 10) / 10 };
}).filter(({ short }) => short > 0.5));
const MAP = ".kt-map-kinds > button, .kt-map-filter-field select, .kt-map-filter-field input, .kt-map-view-tabs, .kt-map-view-tabs > button";

test("보통 글자에서 입력 부품의 높이는 그대로이고, 글자만 두 배로 키워도 잘리지 않는다", async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 1200 });
  await page.goto("/text-size-contracts");
  const heights = await page.locator("[data-h]").evaluateAll((elements) => elements.map((element) => [element.outerHTML.slice(0, 80), element.getBoundingClientRect().height, Number(element.getAttribute("data-h"))]));
  expect(heights.length).toBe(18);
  for (const [name, now, then] of heights) expect(now, String(name)).toBe(then);
  expect(await cut(page, "[data-h]")).toEqual([]);
  await doubleText(page);
  expect(await cut(page, "[data-h]")).toEqual([]);
});

test("지도 필터의 입력 부품도 같다", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/map-workspace?map");
  const heights = await page.locator(MAP).evaluateAll((elements) => elements.map((element) => [element.className || element.localName, element.getBoundingClientRect().height]));
  expect(heights).toEqual([["button", 30], ["button", 30], ["select", 30], ["kt-map-view-tabs", 36], ["button", 32], ["button", 32]]);
  await doubleText(page);
  expect(await cut(page, MAP)).toEqual([]);
});

/** 한 줄의 칸끼리 글자가 겹친 것. */
const overlaps = (page: Page) => page.locator('[data-slot="ops-log-console"] .cols:visible').evaluateAll((rows) => rows.flatMap((row) => {
  const boxes = [...row.children].map((cell) => { const range = document.createRange(); range.selectNodeContents(cell); return cell.matches(".message, svg") ? cell.getBoundingClientRect() : range.getBoundingClientRect(); }).filter(({ width }) => width > 0);
  return boxes.flatMap((a, i) => boxes.slice(i + 1).filter((b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1).map(() => row.textContent));
}));

for (const width of [1440, 1100, 390, 320]) test(`로그 목록은 폭 ${width}에서 글자만 두 배로 키워도 칸이 겹치지 않는다`, async ({ page }) => {
  await page.setViewportSize({ width, height: 900 });
  await page.goto("/ops-dashboard?view=logs");
  await expect(page.locator('[data-slot="ops-log-row"]').first()).toBeVisible();
  if (width === 1440) expect(await page.locator('[data-slot="ops-log-row"]').first().evaluate((row) => getComputedStyle(row).gridTemplateColumns)).toMatch(/^93px 92px \S+ 72px 14px$/);
  expect(await overlaps(page)).toEqual([]);
  await doubleText(page);
  expect(await overlaps(page)).toEqual([]);
  const message = await page.locator('[data-slot="ops-log-row"] .message').first().boundingBox();
  expect(message!.width, "메시지의 폭").toBeGreaterThan(150);
});

for (const width of [1440, 1000, 660, 390]) test(`지도 요약은 폭 ${width}에서 글자만 두 배로 키워도 바탕지도 단추를 덮지 않는다`, async ({ page }) => {
  await page.setViewportSize({ width, height: 900 });
  await page.goto("/map-workspace?map");
  // 단추가 붙어야 요약의 여백도 생긴다. 두 위치 모두 그 뒤에 잰다.
  await expect(page.locator("[data-slot=basemap-picker]")).toBeVisible();
  const boxes = () => Promise.all([".kt-map-stage-summary", "[data-slot=basemap-picker]"].map(async (part) => (await page.locator(part).boundingBox())!));
  for (const big of [false, true]) {
    if (big) await doubleText(page);
    const [summary, button] = await boxes();
    expect(summary.width, "요약의 폭").toBeGreaterThan(150);
    expect(summary.x + summary.width <= button.x || summary.y >= button.y + button.height, `${big ? "두 배" : "보통"} ${JSON.stringify([summary, button])}`).toBe(true);
  }
});
