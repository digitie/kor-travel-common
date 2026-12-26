// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator, type Page } from "@playwright/test";
import { doubleText } from "./text-size";

/** 가운데에서 상하좌우로 실제 눌리는 만큼 센다. 정수 좌표라 1px 모자랄 수 있다. */
async function hit(target: Locator) {
  return target.evaluate((element) => {
    const box = element.getBoundingClientRect();
    const x = Math.round(box.left + box.width / 2), y = Math.round(box.top + box.height / 2);
    const reach = (dx: number, dy: number) => { let n = 0; while (n < 200 && element.contains(document.elementFromPoint(x + dx * n, y + dy * n))) n += 1; return n; };
    return { width: reach(-1, 0) + reach(1, 0) - 1, height: reach(0, -1) + reach(0, 1) - 1 };
  });
}
async function expect44(target: Locator, where: string) {
  const { width, height } = await hit(target);
  expect(width, `${where} 폭`).toBeGreaterThanOrEqual(44);
  expect(height, `${where} 높이`).toBeGreaterThanOrEqual(44);
}
const credit = (page: Page) => page.getByRole("button", { name: "지도 출처", exact: true });
/** 펼친 출처 글의 양 끝을 눌러도 여닫는 단추가 아니라 글이 잡힌다. */
async function expectCreditText(page: Page, where: string) {
  const ends = await page.locator(".maplibregl-ctrl-attrib-inner").evaluate((inner) => {
    const box = (inner.querySelector("a") ?? inner).getBoundingClientRect(), y = box.top + box.height / 2;
    return [box.left + 2, box.right - 2].map((x) => inner.contains(document.elementFromPoint(x, y)));
  });
  expect(ends, `${where} 글의 양 끝`).toEqual([true, true]);
}
const settle = (page: Page) => page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished.catch(() => undefined))));
const SCREENS = [[390, 844], [844, 390], [1100, 800]] as const;

test.describe("손가락으로 쓰는 화면", () => {
  test.use({ hasTouch: true, isMobile: true });
  for (const [width, height] of SCREENS) {
    test(`지도 출처와 종류 칩은 44px 이상 눌린다 — ${width}x${height}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      for (const path of ["/map-workspace?map", "/map-workspace?map=left", "/map-shell-contracts?attribution", "/map-shell-contracts?scale&chips"]) {
        await page.goto(path);
        await expect(page.locator(".maplibregl-ctrl-attrib-inner")).toBeVisible();
        await settle(page);
        await expect44(credit(page), `${path} 펼침`);
        const link = page.locator(".maplibregl-ctrl-attrib-inner");
        const [text, button] = [(await link.boundingBox())!, (await credit(page).boundingBox())!];
        const apart = Math.max(button.x - text.x - text.width, text.x - button.x - button.width);
        expect(apart, `${path} 글과 단추`).toBeGreaterThanOrEqual(height < width ? 10 : 0);
        await expectCreditText(page, path);
        await credit(page).tap();
        await expect(link).toHaveCount(0);
        await expect44(credit(page), `${path} 접힘`);
        if (path.startsWith("/map-shell")) await expect44(page.locator(".kt-map-shell-locate"), `${path} 내 위치`);
      }
      const rows = new Set<number>();
      for (const chip of await page.locator(".kt-map-shell-chip").all()) {
        // 한 줄로 옆으로 미는 폭에서는 화면 안에 다 든 것만 잰다.
        const box = (await chip.boundingBox())!;
        rows.add(box.y);
        const right = await page.locator(".kt-map-shell-chips").evaluate((list) => list.getBoundingClientRect().right);
        if (box.x + box.width <= right) await expect44(chip, await chip.innerText());
      }
      expect(rows.size > 1).toBe(width === 1100);
    });

    test(`숫자 요약의 링크는 44px 이상 눌린다 — ${width}x${height}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.goto("/stat-strip-contracts");
      for (const link of await page.locator("[data-slot=stat-strip] dt a").all()) {
        await link.evaluate((element) => element.scrollIntoView({ block: "center", behavior: "instant" }));
        await expect44(link, await link.innerText());
      }
    });
  }
});

test("마우스 화면에서 펼친 지도 출처의 단추가 글을 덮지 않는다", async ({ page }) => {
  for (const [width, height] of [...SCREENS, [1440, 900]] as const) {
    await page.setViewportSize({ width, height });
    for (const path of ["/map-workspace?map", "/map-workspace?map=left", "/map-shell-contracts?attribution", "/map-shell-contracts?scale"]) {
      await page.goto(path);
      await expect(page.locator(".maplibregl-ctrl-attrib-inner")).toBeVisible();
      await settle(page);
      await expectCreditText(page, `${width}x${height} ${path}`);
    }
  }
});

for (const [width, height] of [...SCREENS, [1440, 900]] as const) {
  test(`폭을 다 쓰는 지도 요약이 바탕지도 단추를 덮지 않는다 — ${width}x${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/map-workspace?map");
    const picker = page.locator("[data-slot=basemap-picker]");
    await expect(picker).toBeVisible();
    for (const size of ["100%", "200%"]) {
      await page.addStyleTag({ content: `:root { font-size: ${size}; }` });
      const [summary, button] = await Promise.all([".kt-map-stage-summary", "[data-slot=basemap-picker]"].map(async (part) => (await page.locator(part).boundingBox())!));
      const apart = Math.max(button!.x - summary!.x - summary!.width, summary!.y - button!.y - button!.height);
      expect(apart, `글자 ${size}`).toBeGreaterThanOrEqual(8);
      await expect44(page.getByLabel("바탕지도"), `글자 ${size} 바탕지도`);
    }
  });
}

/** 고른 이름의 글자가 다 들어가고 남는 폭. */
const roomForName = (select: Locator) => select.evaluate((element: HTMLSelectElement) => {
  const style = getComputedStyle(element), pen = document.createElement("canvas").getContext("2d")!;
  pen.font = style.font;
  return element.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) - pen.measureText(element.selectedOptions[0]!.text).width;
});
for (const width of [320, 390]) test(`글자를 키워도 바탕지도 단추가 지도 안에 있고 이름이 보인다 — ${width}px`, async ({ page }) => {
  await page.setViewportSize({ width, height: 844 });
  await page.goto("/map-workspace?map");
  for (const size of ["100%", "150%", "200%", "글자만 200%"]) {
    const only = size.startsWith("글자만");
    await page.addStyleTag({ content: `:root { font-size: ${only ? "100%" : size}; }` });
    if (only) await doubleText(page);
    const [button, map] = await Promise.all(["[data-slot=basemap-picker]", ".kt-map-stage-content"].map(async (part) => (await page.locator(part).boundingBox())!));
    expect(button!.x - map!.x, size).toBeGreaterThanOrEqual(8);
    // 확대 단추는 글자 크기와 상관없이 오른쪽 54px(44px과 여백 10px)을 쓴다.
    expect(map!.x + map!.width - button!.x - button!.width, size).toBeGreaterThanOrEqual(54);
    for (const layer of ["Base", "Hybrid"]) {
      await page.getByLabel("바탕지도").selectOption(layer);
      expect(await roomForName(page.getByLabel("바탕지도")), `${size} ${layer}`).toBeGreaterThanOrEqual(-1);
    }
    await page.getByLabel("바탕지도").selectOption("Base");
  }
});

for (const width of [320, 390]) test(`글자를 200%로 키우고 요약이 길어도 지도 상세의 이름과 본문이 보인다 — ${width}px`, async ({ page }) => {
  await page.setViewportSize({ width, height: 844 });
  await page.goto("/map-workspace?map&labeled");
  await page.addStyleTag({ content: ":root { font-size: 200%; }" });
  const [detail, body] = await Promise.all(["[data-slot=map-detail-overlay]", "[data-slot=map-detail-body]"].map(async (part) => (await page.locator(part).boundingBox())!));
  expect(Math.min(detail!.y + detail!.height, body!.y + body!.height) - Math.max(detail!.y, body!.y)).toBeGreaterThanOrEqual(44);
  // 줄어든 요약은 안에서 끝까지 스크롤한다.
  expect(await page.locator(".kt-map-stage-summary").evaluate((element) => { element.scrollTop = 1e4; return element.clientHeight > 44 && element.scrollTop + element.clientHeight >= element.scrollHeight - 1; })).toBe(true);
});

test("축척이 없어도 지도 출처는 노치와 손잡이 자리를 비운다", async ({ page }) => {
  const device = await page.context().newCDPSession(page);
  for (const [width, height, insets] of [[844, 390, { top: 0, right: 47, bottom: 21, left: 47 }], [390, 844, { top: 47, right: 0, bottom: 34, left: 0 }]] as const) {
    await page.setViewportSize({ width, height });
    await device.send("Emulation.setSafeAreaInsetsOverride", { insets });
    for (const query of ["attribution", "scale"]) {
      await page.goto(`/map-shell-contracts?${query}&notice`);
      await expect(page.locator(".maplibregl-ctrl-attrib-inner")).toBeVisible();
      await settle(page);
      const parts = await Promise.all([".maplibregl-ctrl-attrib", ".kt-map-shell-locate", "[data-slot=basemap-notice]"].map(async (part) => (await page.locator(part).boundingBox())!));
      for (const [index, box] of parts.entries()) {
        expect(box.x, `${query} ${index}`).toBeGreaterThanOrEqual(insets.left);
        expect(box.x + box.width, `${query} ${index}`).toBeLessThanOrEqual(width - insets.right);
        expect(box.y + box.height, `${query} ${index}`).toBeLessThanOrEqual(height - insets.bottom);
        for (const other of parts.slice(index + 1))
          expect(Math.max(box.x - other.x - other.width, other.x - box.x - box.width, box.y - other.y - other.height, other.y - box.y - box.height), `${query} ${index} 겹침`).toBeGreaterThanOrEqual(0);
      }
    }
  }
});

test("숫자 차원을 상태 뒤에 두면 390px에서 상태가 옆으로 밀지 않아도 보인다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/table-wrap-contracts");
  const part = page.locator('[data-slot="dataset-freshness-table"]').filter({ hasText: "저장한 수" });
  // 화면이 준비되면서 표를 다시 그리는 순간에는 잰 요소가 사라질 수 있어 다시 잰다.
  await expect(async () => {
    const badge = (await part.locator('[data-domain="freshness"]').first().boundingBox({ timeout: 1000 }))!;
    const table = (await part.boundingBox({ timeout: 1000 }))!;
    expect(badge.x + badge.width).toBeLessThanOrEqual(Math.min(390, table.x + table.width));
  }).toPass({ timeout: 10_000 });
});
