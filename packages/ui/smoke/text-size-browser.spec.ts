// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";
import { doubleText } from "./text-size";

/** 글자 한 줄이 들어가지 않는 부품. 선택 칸은 안쪽 여백에서, 입력 칸과 단추는 테두리에서 글자를 자른다. */
const cut = (page: Page, selector: string) => page.locator(selector).evaluateAll((elements) => elements.map((element) => {
  const style = getComputedStyle(element), select = element.localName === "select";
  const room = element.clientHeight - (select ? parseFloat(style.paddingTop) + parseFloat(style.paddingBottom) : 0);
  const line = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.2;
  const need = select || element.localName === "input" ? line : element.scrollHeight;
  return { name: `${element.localName} ${element.getAttribute("aria-label") ?? element.textContent}`, short: Math.round((need - room) * 10) / 10 };
}).filter(({ short }) => short > 0.5));
const MAP = ".kt-map-kinds > button, .kt-map-filter-field select, .kt-map-filter-field input, .kt-map-view-tabs, .kt-map-view-tabs > button";

test("보통 글자에서 입력 부품의 높이는 그대로이고, 글자만 두 배로 키워도 잘리지 않는다", async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 1200 });
  await page.goto("/text-size-contracts");
  const heights = await page.locator("[data-h]").evaluateAll((elements) => elements.map((element) => [element.outerHTML.slice(0, 80), element.getBoundingClientRect().height, Number(element.getAttribute("data-h"))]));
  expect(heights.length).toBe(16);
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
