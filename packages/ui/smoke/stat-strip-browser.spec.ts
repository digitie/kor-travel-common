// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

/** 줄마다 글이 시작하는 자리(바깥 틀의 안쪽 기준)와, 글에서 1rem과 1px 왼쪽의 선이 실제로 보이는지. */
function rows(page: Page, name: string) {
  return page.locator(`[data-case="${name}"]`).evaluate((section) => {
    section.scrollIntoView({ block: "center" });
    const edge = section.querySelector<HTMLElement>("[data-edge]")!;
    const start = edge.getBoundingClientRect().left + Number.parseFloat(getComputedStyle(edge).paddingLeft);
    const rem = Number.parseFloat(getComputedStyle(document.documentElement).fontSize);
    const found = new Map<number, { text: number; line: boolean }[]>();
    for (const cell of section.querySelectorAll<HTMLElement>("dl > div")) {
      const box = cell.getBoundingClientRect();
      const text = cell.querySelector("dt")!.getBoundingClientRect().left;
      const drawn = getComputedStyle(cell, "::before");
      const strip = cell.parentElement!;
      const x = box.left + Number.parseFloat(drawn.left);
      // 테두리가 있으면 안쪽만 보인다. 없으면 잘린 자리가 눌리지 않는 것으로 안다.
      const visible = getComputedStyle(strip).overflowX === "clip"
        ? x >= strip.getBoundingClientRect().left + strip.clientLeft
        : document.elementFromPoint(x + 0.5, box.top + box.height / 2) === cell;
      const line = drawn.borderLeftWidth === "1px" && Math.abs(text - x - rem - 1) < 0.2 && visible;
      const row = Math.round(box.top);
      found.set(row, [...(found.get(row) ?? []), { text: Math.round((text - start) * 10) / 10, line }]);
    }
    return [...found.values()];
  });
}

// 열의 수는 폭마다 한 줄, 여러 줄, 한 칸씩 쌓이는 때가 모두 나오는지 보려고 적는다.
const COLUMNS: Record<number, Record<string, number>> = {
  390: { "세 칸": 2, "네 칸, 폭마다 정한 열": 1, "일곱 칸": 2, "테두리": 2 },
  768: { "세 칸": 3, "네 칸, 폭마다 정한 열": 2, "일곱 칸": 5, "테두리": 5 },
  1100: { "세 칸": 3, "네 칸, 폭마다 정한 열": 2, "일곱 칸": 7, "테두리": 7 },
  1440: { "세 칸": 3, "네 칸, 폭마다 정한 열": 4, "일곱 칸": 7, "테두리": 7 },
};

for (const [width, columns] of Object.entries(COLUMNS)) {
  test(`숫자 요약 — ${width}px, 글자 200%에서도 줄 맨 앞이 바깥 글과 맞는다`, async ({ page }) => {
    await page.setViewportSize({ width: Number(width), height: 900 });
    await page.goto("/stat-strip-contracts");
    await page.addStyleTag({ content: ":root { font-size: 200%; }" });
    for (const name of Object.keys(columns)) {
      for (const [first, ...rest] of await rows(page, name)) {
        expect(first, name).toMatchObject({ text: name === "테두리" ? 33 : 0, line: false });
        for (const cell of rest) expect(cell, name).toMatchObject({ line: true });
      }
    }
  });

  test(`숫자 요약 — ${width}px에서 줄마다 여백과 선이 같다`, async ({ page }) => {
    await page.setViewportSize({ width: Number(width), height: 900 });
    await page.goto("/stat-strip-contracts");
    await expect(page.getByRole("heading", { name: "숫자 요약" })).toBeVisible();
    for (const [name, count] of Object.entries(columns)) {
      const found = await rows(page, name);
      expect(found[0], name).toHaveLength(count);
      for (const row of found) {
        // 줄 맨 앞: 바깥 글과 같은 자리(테두리가 있으면 테두리 1px과 여백 16px 안쪽), 선 없음.
        expect(row[0], name).toMatchObject({ text: name === "테두리" ? 17 : 0, line: false });
        for (const cell of row.slice(1)) expect(cell, name).toMatchObject({ line: true });
        // 위아래 칸의 글이 세로로 맞는다.
        row.forEach((cell, index) => expect(Math.abs(cell.text - found[0]![index]!.text), name).toBeLessThanOrEqual(0.2));
      }
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(Number(width));
  });
}

test("앱 CSS가 칸의 왼쪽 여백과 테두리를 지워도 그대로다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  await page.goto("/stat-strip-contracts");
  const before = await rows(page, "일곱 칸");
  await page.addStyleTag({ content: '[data-slot="stat-strip"] > :nth-child(odd) { border-left: 0; padding-left: 0; }' });
  expect(await rows(page, "일곱 칸")).toEqual(before);
  expect(before.every(([first]) => first!.text === 0)).toBe(true);
});

test("앱이 격자를 넘기면 여백과 선은 앱의 것이다", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/stat-strip-contracts");
  const cells = page.locator("[data-app-grid] dl > div");
  expect(await cells.evaluateAll((all) => all.map((cell) => [getComputedStyle(cell).paddingLeft, getComputedStyle(cell).borderLeftWidth]))).toEqual([["0px", "0px"], ["16px", "1px"], ["16px", "1px"]]);
});

test("링크의 초점 테두리가 잘리지 않는다", async ({ page }) => {
  await page.goto("/stat-strip-contracts");
  const link = page.locator('[data-case="세 칸"] a').first();
  await link.focus();
  // 테두리를 자르는 조상이 없어야 한다. 왼쪽을 자르는 숫자 요약 자신은 글에서 1rem 떨어져 있다.
  expect(await link.evaluate((element) => {
    const found: string[] = [];
    for (let node = element.parentElement; node && node.dataset.slot !== "stat-strip"; node = node.parentElement) if (getComputedStyle(node).overflowX !== "visible") found.push(node.tagName);
    return found;
  })).toEqual([]);
});
