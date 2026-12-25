// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const box = async (page: Page, selector: string) => (await page.locator(selector).boundingBox())!;
const open = async (page: Page, width: number, height: number) => {
  await page.setViewportSize({ width, height });
  await page.goto("/map-shell-contracts");
  await expect(page.locator("[data-slot=map-row]")).toHaveCount(30);
  // 목록은 서버가 보낸 HTML에도 있다. React가 붙기 전에 적은 글자는 지워진다.
  await expect(page.locator(".kt-map-shell-map")).toHaveAttribute("data-ready", "true");
};

test("휴대폰은 지도가 화면을 채우고 목록이 아래 시트에 놓인다", async ({ page }) => {
  await open(page, 390, 844);
  expect(await box(page, ".kt-map-shell-map")).toMatchObject({ x: 0, y: 0, width: 390, height: 844 });
  await expect.poll(async () => (await box(page, ".kt-map-shell-list")).height).toBe(264);
  const locate = await box(page, ".kt-map-shell-locate");
  expect(locate.y + locate.height).toBe(844 - 264 - 12);
  await button(page, "목록 크게 보기").click();
  await expect.poll(async () => (await box(page, ".kt-map-shell-list")).height).toBe(844 - 116);
  await page.goBack();
  await expect.poll(async () => (await box(page, ".kt-map-shell-list")).height).toBe(264);
  // 종류를 모두 끄면 머리글과 아래 줄만 남는다.
  await button(page, "장소").click();
  await expect.poll(async () => (await box(page, ".kt-map-shell-list")).height).toBeLessThan(200);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});

test("손잡이를 밀면 목록이 한 단계만 바뀐다", async ({ page }) => {
  await open(page, 390, 844);
  const handle = await box(page, ".kt-map-shell-handle");
  await page.mouse.move(195, handle.y + 14);
  await page.mouse.down();
  await page.mouse.move(195, handle.y - 100);
  await page.mouse.up();
  await expect(button(page, "목록 줄이기")).toBeVisible();
  // 보이는 높이는 28px이고 그 아래 16px까지 눌린다.
  await expect.poll(async () => (await box(page, ".kt-map-shell-list")).height).toBe(844 - 116);
  await page.mouse.click(195, (await box(page, ".kt-map-shell-handle")).y + 42);
  await expect(button(page, "목록 크게 보기")).toBeVisible();
});

test("종류 칩은 위아래로 44px까지 눌린다", async ({ page }) => {
  await open(page, 390, 844);
  const pressed = await page.locator(".kt-map-shell-chip").first().evaluate((chip) => {
    const at = chip.getBoundingClientRect();
    let height = 0;
    for (let y = Math.floor(at.top) - 20; y < at.bottom + 20; y += 1) if (chip.contains(document.elementFromPoint(at.left + 8, y + .5))) height += 1;
    return height;
  });
  expect(pressed).toBeGreaterThanOrEqual(44);
});

test("손잡이가 넓힌 자리는 머리글 단추의 위쪽 끝을 가져가지 않는다", async ({ page }) => {
  await open(page, 390, 844);
  const map = page.locator(".kt-map-shell-map");
  const pressTop = async (id: string) => {
    const at = await box(page, `[data-testid=${id}]`);
    expect(at.height).toBeCloseTo(44, 0);
    await page.mouse.click(at.x + at.width / 2, at.y + 2);
  };
  await pressTop("head-button");
  await expect(map).toHaveAttribute("data-pressed", "목록");
  await expect(button(page, "목록 크게 보기")).toBeVisible();
  await page.getByRole("button", { name: /^장소 1 / }).click();
  await expect(page.getByRole("dialog")).toBeFocused();
  // 시트가 올라오는 움직임이 끝난 뒤의 자리를 누른다.
  await page.locator(".kt-map-shell-detail").evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
  await pressTop("detail-button");
  await expect(map).toHaveAttribute("data-pressed", "상세");
  await expect(button(page, "상세 크게 보기")).toBeVisible();
});

test("상세, 검색, 목록의 차례로 뒤로 가기에 닫히고 초점이 돌아간다", async ({ page }) => {
  await open(page, 390, 844);
  await page.getByRole("searchbox", { name: "장소 찾기" }).fill("시청");
  const row = page.getByRole("button", { name: /시청 결과/ });
  await expect(page.getByRole("status")).toHaveText("1곳");
  // 결과에 가린 지도에는 초점이 가지 않는다.
  await expect(button(page, "내 위치로")).toBeHidden();
  await row.click();
  const detail = page.getByRole("dialog", { name: "시청 결과" });
  await expect(detail).toBeFocused();
  expect((await detail.boundingBox())!.height).toBeCloseTo(844 * .58, 0);
  await expect(button(page, "내 위치로")).toBeHidden();
  await page.goBack();
  await expect(detail).toHaveCount(0);
  await expect(row).toBeFocused();
  await page.goBack();
  await expect(page.getByRole("region", { name: "검색 결과" })).toHaveCount(0);
  await expect(page.getByRole("searchbox")).toHaveValue("");
  await expect(button(page, "내 위치로")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "예시 지도" })).toHaveCount(1);
  expect(new URL(page.url()).pathname).toBe("/map-shell-contracts");
});

test("아주 낮은 화면에서도 지도 출처가 목록 바로 위에 붙는다", async ({ page }) => {
  for (const [width, height] of [[390, 844], [320, 256]] as const) {
    await open(page, width, height);
    await expect.poll(async () => {
      const [list, credit] = [await box(page, ".kt-map-shell-list"), (await page.getByTestId("attribution").boundingBox())!];
      return Math.round(list.y - credit.y - credit.height);
    }).toBe(0);
  }
});

test("좁고 낮은 화면(400% 확대)에서도 목록과 상세를 쓸 수 있다", async ({ page }) => {
  await open(page, 320, 188);
  await button(page, "목록 크게 보기").click();
  await expect.poll(async () => Math.round((await box(page, ".kt-map-shell-list")).height)).toBe(188);
  // 가려져 있으면 click이 실패한다.
  await page.getByRole("button", { name: /^장소 13 / }).click();
  const detail = page.getByRole("dialog");
  await expect(detail).toBeFocused();
  expect((await detail.boundingBox())!.height).toBeCloseTo(188, 0);
  await button(page, "닫기").click();
  await expect(detail).toHaveCount(0);
  await button(page, "목록 줄이기").click();
  await expect(button(page, "목록 크게 보기")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});

for (const [name, width, height, panel] of [["PC", 1440, 900, 408], ["눕힌 휴대폰", 844, 390, 320]] as const) {
  test(`${name}는 왼쪽 패널에 목록과 상세를 둔다`, async ({ page }) => {
    await open(page, width, height);
    expect(await box(page, ".kt-map-shell-panel")).toMatchObject({ x: 0, y: 0, width: panel, height });
    expect(await box(page, ".kt-map-shell-map")).toMatchObject({ x: panel, width: width - panel });
    await expect(page.locator(".kt-map-shell-handle")).toBeHidden();
    await expect(page.locator(".kt-map-shell-list")).toHaveCSS("position", "absolute");
    await page.getByRole("button", { name: /^장소 1 ?1km/ }).click();
    const detail = page.getByRole("dialog", { name: "장소 1", exact: true });
    await expect(detail).toHaveAttribute("data-docked", "true");
    // 패널의 오른쪽 1px은 경계선이다.
    expect((await detail.boundingBox())!.width).toBe(panel - 1);
    await expect(button(page, "내 위치로")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(detail).toHaveCount(0);
    await page.getByRole("searchbox", { name: "장소 찾기" }).fill("시청");
    await expect(page.getByRole("region", { name: "검색 결과" })).toBeVisible();
    await expect(button(page, "내 위치로")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1, name: "예시 지도" })).toHaveCount(1);
  });
}

test("표식은 누르는 자리가 44px이고 긴 내용은 알약으로 늘어난다", async ({ page }) => {
  await open(page, 1440, 900);
  const mark = await box(page, "[data-testid=mark] .kt-map-mark");
  expect(mark.height).toBe(44);
  const shape = await box(page, "[data-testid=mark] .kt-map-mark-shape");
  expect(shape.height).toBe(30);
  expect(shape.width).toBeGreaterThan(40);
  expect(await box(page, "[data-testid=cluster] .kt-map-mark-shape")).toMatchObject({ width: 46, height: 46 });
});

test("시트가 바탕지도 안내를 가리지 않고 안내와 내 위치 단추가 모두 눌린다", async ({ page }) => {
  for (const [width, height] of [[320, 568], [390, 480], [390, 844], [768, 1024], [844, 390], [1440, 900]] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/map-shell-contracts?notice");
    const map = page.locator(".kt-map-shell-map");
    await expect(map).toHaveAttribute("data-ready", "true");
    const press = async (name: string, value: string) => {
      await button(page, name).click();
      await expect(map, `${width}x${height} ${name}`).toHaveAttribute("data-pressed", value);
    };
    await press("바탕지도 다시 불러오기", "다시");
    await press("내 위치로", "위치");
    await press("바탕지도 안내 닫기", "닫기");
    const notice = await box(page, "[data-slot=basemap-notice]");
    const locate = await box(page, ".kt-map-shell-locate");
    const across = Math.max(locate.x - (notice.x + notice.width), notice.x - (locate.x + locate.width));
    const down = Math.max(locate.y - (notice.y + notice.height), notice.y - (locate.y + locate.height));
    expect(Math.max(across, down), `${width}x${height} 간격`).toBeGreaterThanOrEqual(8);
    await page.getByRole("button", { name: /^장소 1 / }).click();
    await expect(page.locator(".kt-map-shell-detail")).toBeVisible();
    await page.locator(".kt-map-shell-detail").evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
    await press("바탕지도 다시 불러오기", "다시");
    await press("바탕지도 안내 닫기", "닫기");
  }
});

test("축척을 켜도 축척, 지도 출처, 내 위치 단추, 시트가 서로 겹치지 않는다", async ({ page }, info) => {
  const none = { top: 0, right: 0, bottom: 0, left: 0 };
  // 마지막 둘은 화면 끝에 손잡이와 카메라 자리가 있는 휴대폰을 세우고 눕힌 것이다.
  const screens = [[320, 568, none], [320, 256, none], [390, 844, none], [768, 1024, none], [844, 390, none], [1024, 768, none], [1440, 900, none],
    [390, 844, { ...none, top: 47, bottom: 34 }], [844, 390, { ...none, right: 47, bottom: 21, left: 47 }]] as const;
  const device = await page.context().newCDPSession(page);
  for (const [width, height, insets] of screens) {
    await page.setViewportSize({ width, height });
    await device.send("Emulation.setSafeAreaInsetsOverride", { insets });
    await page.goto("/map-shell-contracts?scale&notice");
    const map = page.locator(".kt-map-shell-map");
    await expect(map).toHaveAttribute("data-ready", "true");
    expect(await page.evaluate(() => { const probe = document.body.appendChild(document.createElement("i")); probe.style.cssText = "position:fixed;height:env(safe-area-inset-bottom, 0px)"; const { height } = probe.getBoundingClientRect(); probe.remove(); return height; })).toBe(insets.bottom);
    const apart = async (state: string, names: Record<string, string>) => {
      const boxes = await Promise.all(Object.entries(names).map(async ([name, selector]) => ({ name, ...(await box(page, selector)) })));
      for (const [index, one] of boxes.entries()) {
        const where = `${width}x${height} 안전영역 ${insets.bottom} ${state} ${one.name}`;
        expect(one.x, where).toBeGreaterThanOrEqual(0);
        expect(one.x + one.width, where).toBeLessThanOrEqual(width);
        expect(one.y + one.height, where).toBeLessThanOrEqual(height);
        for (const other of boxes.slice(index + 1)) {
          const gap = Math.max(one.x - other.x - other.width, other.x - one.x - one.width, one.y - other.y - other.height, other.y - one.y - one.height);
          expect(gap, `${where}, ${other.name}`).toBeGreaterThanOrEqual(0);
        }
      }
    };
    const controls = { 축척: ".maplibregl-ctrl-scale", 출처: ".maplibregl-ctrl-attrib" };
    const all = { ...controls, 내위치: ".kt-map-shell-locate", 목록: ".kt-map-shell-list", 안내: "[data-slot=basemap-notice]" };
    await expect(page.locator(".maplibregl-ctrl-scale")).toBeVisible();
    await page.locator(".kt-map-shell-list").evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
    await apart("출처 펼침", all);
    await info.attach(`${width}x${height}-${insets.bottom}`, { body: await page.screenshot(), contentType: "image/png" });
    await button(page, "지도 출처").click();
    await expect(page.locator(".maplibregl-ctrl-attrib-inner")).toHaveCount(0);
    await apart("출처 접힘", all);
    await button(page, "내 위치로").click();
    await expect(map).toHaveAttribute("data-pressed", "위치");
    await button(page, "지도 출처").click();
    const handle = button(page, "목록 크게 보기");
    if (await handle.isVisible()) {
      // 끝까지 펼친 시트는 지도 위의 표시를 모두 덮는다. 일부만 삐져나오지 않는다.
      await handle.click();
      const list = page.locator(".kt-map-shell-list");
      await list.evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
      const top = (await box(page, ".kt-map-shell-list")).y;
      for (const selector of [...Object.values(controls), ".kt-map-shell-locate"])
        expect((await box(page, selector)).y, `${width}x${height} 목록 펼침 ${selector}`).toBeGreaterThanOrEqual(top);
      await button(page, "목록 줄이기").click();
      await list.evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
    }
    await page.getByRole("button", { name: /^장소 1 / }).click();
    const detail = page.locator(".kt-map-shell-detail");
    await expect(detail).toBeVisible();
    await detail.evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
    if (height > 300) await apart("상세", { ...controls, 상세: ".kt-map-shell-detail" });
  }
});

test("시트를 끝까지 펼치면 뒤에 가린 바탕지도 안내에 초점이 가지 않는다", async ({ page }) => {
  for (const [width, height] of [[390, 844], [390, 480], [768, 1024]] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/map-shell-contracts?notice");
    await expect(page.locator(".kt-map-shell-map")).toHaveAttribute("data-ready", "true");
    const notice = page.locator("[data-slot=basemap-notice]");
    await expect(notice).toBeVisible();
    await button(page, "목록 크게 보기").click();
    await expect(notice).toBeHidden();
    await button(page, "목록 줄이기").click();
    await expect(notice).toBeVisible();
    await page.getByRole("button", { name: /^장소 1 / }).click();
    await expect(notice).toBeVisible();
    await page.locator(".kt-map-shell-detail").evaluate(sheet => Promise.all(sheet.getAnimations().map(animation => animation.finished)));
    await button(page, "상세 크게 보기").click();
    await expect(notice).toBeHidden();
  }
});

test("휴대폰에서 펼친 목록이 넓은 화면으로 바뀌어도 바탕지도 안내가 보인다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/map-shell-contracts?notice");
  await expect(page.locator(".kt-map-shell-map")).toHaveAttribute("data-ready", "true");
  await button(page, "목록 크게 보기").click();
  await expect(page.locator("[data-slot=basemap-notice]")).toBeHidden();
  for (const [width, height] of [[844, 390], [1440, 900]] as const) {
    await page.setViewportSize({ width, height });
    await expect(page.locator("[data-slot=basemap-notice]")).toBeVisible();
  }
});

test("낮은 휴대폰에서 상세를 열면 바탕지도 안내를 숨기고 닫으면 다시 보인다", async ({ page }) => {
  for (const [width, height] of [[320, 256], [390, 400]] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/map-shell-contracts?notice");
    await expect(page.locator(".kt-map-shell-map")).toHaveAttribute("data-ready", "true");
    const notice = page.locator("[data-slot=basemap-notice]");
    await expect(notice).toBeVisible();
    await button(page, "목록 크게 보기").click();
    await page.getByRole("button", { name: /^장소 1 / }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(notice).toBeHidden();
    await button(page, "닫기").click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await button(page, "목록 줄이기").click();
    await expect(notice).toBeVisible();
  }
});
