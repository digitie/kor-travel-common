// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator, type Page } from "@playwright/test";

// 휴대폰 폭과 글자 200%에서 수집 목록, 설명, 주기 바꾸기 창의 글자가 화면 밖으로 나가거나 잘리지 않는지 실제 크기로 잰다.
// 목록은 이름 칸이 rem이라 글자를 키우면 값이 밀려났고, 창의 "지금"과 "바꾼 뒤"는 나란히 있어 좁았다.
const SIZES = [320, 390].flatMap((width) => [{ width, large: false }, { width, large: true }]);

/** 화면 밖으로 나가거나 제 칸에서 잘린 글자. 읽기 전용 문구와 일부러 줄이는(`truncate`) 이름은 뺀다. */
const cut = (root: Locator) => root.evaluate((element) => {
  const found: string[] = [];
  for (const node of [element, ...element.querySelectorAll<HTMLElement>("*")]) {
    const box = node.getBoundingClientRect();
    if (!box.width || node.closest("svg, .sr-only, .truncate, select, input, [aria-hidden=true]")) continue;
    if (box.left < -1 || box.right > document.documentElement.clientWidth + 1) found.push("밖: " + node.textContent?.slice(0, 40));
    else if (getComputedStyle(node).display !== "inline" && node.scrollWidth > node.clientWidth + 1) found.push("잘림: " + node.textContent?.slice(0, 40));
  }
  return found;
});

async function open(page: Page, { width, large }: (typeof SIZES)[number], query = "") {
  await page.setViewportSize({ width, height: 844 });
  await page.goto("/ops-collections-contracts" + query);
  if (large) await page.addStyleTag({ content: ":root { font-size: 200%; }" });
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
}

for (const size of [...SIZES, { width: 1440, large: false }]) test(`겹침을 세는 동안의 목록이 화면 밖으로 나가지 않는다 (${size.width}px${size.large ? ", 글자 200%" : ""})`, async ({ page }) => {
  await open(page, size, "?pending");
  await expect(page.getByText("겹침은 계산하고 있습니다.")).toBeVisible();
  await expect(page.getByText("계산 중", { exact: true }).filter({ visible: true })).toHaveCount(3);
  // 접은 시간표를 펴는 단추도 본다. 글자가 크면 두 줄이 되고, 앱이 주는 휴대폰의 최소 높이(44px, 특이도 0)는 그대로 듣는다.
  expect(await cut(page.locator('[data-slot="ops-collections"]'))).toEqual([]);
  if (size.large || size.width >= 768) return;
  await page.addStyleTag({ content: "@layer base { @media (max-width: 767px) { :where(button) { min-height: 2.75rem; } } }" });
  expect((await page.getByRole("button", { name: /수집별 시간표 보기/ }).boundingBox())!.height).toBe(44);
});

for (const size of SIZES) {
  const name = `${size.width}px${size.large ? ", 글자 200%" : ""}`;

  test(`수집 목록의 값이 화면 밖으로 나가지 않는다 (${name})`, async ({ page }) => {
    await open(page, size);
    const list = page.getByRole("list", { name: "수집", exact: true });
    await expect(list.getByRole("listitem")).toHaveCount(6);
    await expect(list.getByText("원천이 응답하지 않아 전에 받은 값을 그대로 두었습니다.")).toBeVisible();
    await expect(list.getByText("6시간~7일마다, 대상 24개")).toBeVisible();
    expect(await cut(list)).toEqual([]);
    if (!size.large) {
      // 짧은 이름 옆에 자리가 남으면 종류가 다음 줄로 꺾이지 않는다.
      const kind = list.getByRole("listitem").filter({ hasText: "여행 글" }).getByText("장소 정보", { exact: true });
      expect(await kind.evaluate((element) => element.getClientRects().length)).toBe(1);
    }
    // 시간표 아래의 시각끼리도 겹치지 않는다.
    const hours = await Promise.all((await page.getByText(/^(0|6|12|18|24)시$/).filter({ visible: true }).all()).map((one) => one.boundingBox()));
    expect(hours.length).toBeGreaterThanOrEqual(4);
    for (const [index, box] of hours.slice(1).entries()) expect(box!.x).toBeGreaterThanOrEqual(hours[index]!.x + hours[index]!.width);
  });

  test(`감지기 수집의 설명이 화면 밖으로 나가지 않는다 (${name})`, async ({ page }) => {
    await open(page, size, "?detail=post");
    await expect(page.getByText("기다리는 대상 2개")).toBeVisible();
    expect(await cut(page.locator('[data-slot="ops-collections"]'))).toEqual([]);
  });

  test(`앱 안에서 도는 수집의 설명과 시간표 줄이 화면 밖으로 나가지 않는다 (${name})`, async ({ page }) => {
    await open(page, size, "?detail=parking");
    await expect(page.getByText("오늘 쓴 호출")).toBeVisible();
    expect(await cut(page.locator('[data-slot="ops-collections"]'))).toEqual([]);
    await open(page, size);
    const more = page.getByRole("button", { name: /수집별 시간표 보기/ });
    if (size.width < 768) await more.click();
    const line = page.locator('[data-slot="collection-timeline-loop"]');
    await expect(line.getByText("5분마다")).toBeVisible();
    expect(await cut(line)).toEqual([]);
  });

  for (const [label, minute, title] of [
    ["장소 영업시간", "40", "사흘에 한 번쯤 다른 수집과 많이 겹칩니다"], ["장소 사진", "40", "얼마나 자주 겹칠지 아직 모릅니다"], ["행정구역", "40", "다른 수집과 많이 겹칩니다"],
    ["장소 영업시간", "50", "다른 수집이 늦어집니다"], ["장소 영업시간", "55", "다른 날에 많이 겹칩니다"],
  ] as const) {
    test(`주기 바꾸기 창은 전과 뒤를 위아래로 놓고 자르지 않는다 (${label}, ${minute}분, ${name})`, async ({ page }) => {
      await open(page, size);
      await page.getByRole("button", { name: `${label} 주기 바꾸기` }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("시작 분").selectOption(minute);
      await expect(dialog.getByText(title, { exact: true })).toBeVisible();
      await expect(dialog.getByText(title, { exact: true })).toHaveCSS("word-break", "keep-all");
      await expect(dialog.getByRole("table")).toHaveCount(0);
      const row = dialog.getByRole("list", { name: "바꾸기 전과 뒤" }).getByRole("listitem").first();
      const [before, after] = await Promise.all([0, 1].map((index) => row.locator("dd").nth(index).boundingBox()));
      expect(after!.x).toBe(before!.x);
      expect(after!.y).toBeGreaterThanOrEqual(before!.y + before!.height);
      expect(await cut(dialog)).toEqual([]);
    });
  }
}

test("하루가 끝날 무렵에도 지금 선이 시간표를 넘지 않는다", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2026-12-24T23:59:00+09:00"));
  await open(page, { width: 320, large: true });
  await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("시작 분").selectOption("40");
  await expect(dialog.locator('[data-slot="collection-timeline-now"]').first()).toBeAttached();
  expect(await cut(dialog)).toEqual([]);
});

for (const width of [1280, 1440]) {
  test(`옆 메뉴를 펼쳐도 수집 표가 가로로 넘치지 않는다 (${width}px)`, async ({ page }) => {
    await open(page, { width, large: false });
    const table = page.getByRole("table", { name: "수집", exact: true });
    await expect(table.getByText("대상마다 앱에서 정하는 간격").filter({ visible: true })).toHaveCount(2);
    expect(await table.evaluate((node) => node.parentElement!.scrollWidth - node.parentElement!.clientWidth)).toBeLessThanOrEqual(0);
  });
}

test("넓은 화면은 전과 뒤를 표로 나란히 놓는다", async ({ page }) => {
  await open(page, { width: 1440, large: false });
  await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("시작 분").selectOption("40");
  await expect(dialog.getByRole("table", { name: "바꾸기 전과 뒤" })).toBeVisible();
  await expect(dialog.getByRole("list", { name: "바꾸기 전과 뒤" })).toHaveCount(0);
});

for (const size of [{ width: 390, large: false }, { width: 390, large: true }, { width: 320, large: true }, { width: 1440, large: false }]) {
  test(`다시 확인하는 글이 다른 글과 단추를 가리지 않는다 (${size.width}px${size.large ? ", 글자 200%" : ""})`, async ({ page }) => {
    await open(page, size, "?slow");
    await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("바꾼 뒤").filter({ visible: true }).first()).toBeVisible();
    await dialog.getByLabel("시작 분").selectOption("40");
    const again = dialog.getByText("다시 확인하고 있습니다…", { exact: true });
    await expect(again).toBeVisible();
    await again.scrollIntoViewIfNeeded();
    expect(await again.evaluate((element) => {
      const box = element.getBoundingClientRect();
      const covered = [...element.closest('[role="dialog"]')!.querySelectorAll<HTMLElement>("p, h2, label, input, select, button, table, li, [data-slot=alert]")].filter((other) => {
        const one = other.getBoundingClientRect();
        // 휴대전화의 아래 단추 줄은 늘 떠 있어 내용이 그 밑을 지나간다.
        return other !== element && one.width > 1 && !other.closest('[data-slot="dialog-footer"]') && one.top < box.bottom - 0.5 && one.bottom > box.top + 0.5 && one.left < box.right && one.right > box.left;
      });
      return { covered: covered.map((other) => other.textContent), cut: element.scrollWidth > element.clientWidth };
    })).toEqual({ covered: [], cut: false });
    await page.evaluate(() => window.dispatchEvent(new Event("preview-done")));
    await expect(again).toHaveCount(0);
    await expect(dialog.getByText("사흘에 한 번쯤 다른 수집과 많이 겹칩니다", { exact: true })).toBeVisible();
  });
}

for (const [name, view] of [["390px", { width: 390, large: false }], ["390px, 글자 200%", { width: 390, large: true }], ["320px, 글자 200%", { width: 320, large: true }], ["768px", { width: 768, large: false }], ["1440px", { width: 1440, large: false }], ["1440px, 글자 200%", { width: 1440, large: true }]] as const) {
  for (const [end, minute, title, label] of [
    ["done", "40", "사흘에 한 번쯤 다른 수집과 많이 겹칩니다", "겹쳐도 저장"], ["done", "45", "다른 수집과 많이 겹치지 않습니다", "저장"], ["failed", "40", "겹침을 계산하지 못했습니다", "저장"],
  ] as const) {
    test(`겹침이 채워져도 저장 단추가 움직이지 않는다 (${title}, ${name})`, async ({ page }) => {
      await open(page, view, "?overlap=pending");
      await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("시작 분").selectOption(minute);
      await dialog.getByLabel("바꾸는 이유").fill("겹치는 시각을 피함");
      const save = dialog.getByRole("button", { name: "저장", exact: true });
      await expect(save).toBeEnabled();
      await expect(dialog.getByText("겹침은 아직 계산하고 있습니다", { exact: true })).toBeAttached();
      await expect(dialog.getByText("계산 중", { exact: true }).filter({ visible: true })).toHaveCount(2);
      await expect(save).toHaveAccessibleDescription("지금 저장하면 기록에 ‘겹침 계산 전’으로 남습니다.");
      await page.evaluate(() => Promise.all(document.getAnimations().filter((one) => one.effect?.getTiming().iterations !== Infinity).map((one) => one.finished.catch(() => undefined))));
      expect(await cut(dialog)).toEqual([]);
      const cancel = dialog.getByRole("button", { name: "취소" });
      const before = await Promise.all([save.boundingBox(), cancel.boundingBox()]);
      await page.evaluate((detail) => window.dispatchEvent(new CustomEvent("overlap-done", { detail })), end);
      await expect(dialog.getByText(title, { exact: true })).toBeAttached();
      const after = dialog.getByRole("button", { name: label, exact: true });
      await expect(after).toBeEnabled();
      expect(await Promise.all([after.boundingBox(), cancel.boundingBox()])).toEqual(before);
      expect(await cut(dialog)).toEqual([]);
    });
  }
}

test("주기 창의 스크롤하는 칸은 키보드로 끝까지 내려 본다", async ({ page }) => {
  await open(page, { width: 1440, large: false });
  await page.setViewportSize({ width: 1440, height: 500 });
  await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
  const body = page.getByRole("dialog").getByRole("group", { name: "주기와 겹침" });
  await expect(body).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(body).toBeFocused();
  expect(await body.evaluate((element) => getComputedStyle(element).outlineWidth)).toBe("2px");
  await page.keyboard.press("End");
  await expect.poll(() => body.evaluate((element) => Math.round(element.scrollHeight - element.clientHeight - element.scrollTop))).toBeLessThanOrEqual(1);
});

test("겹침을 다시 묻는 동안 낭독기가 같은 말을 되풀이하지 않고, 끝나면 더 묻지 않는다", async ({ page }) => {
  await open(page, { width: 1440, large: false }, "?overlap=pending");
  await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("시작 분").selectOption("40");
  await expect(dialog.getByLabel("시작 분")).toHaveValue("40");
  await expect(dialog.getByText("2시부터 6시간마다, 40분").filter({ visible: true }).first()).toBeVisible();
  await dialog.evaluate((root) => {
    const counter = window as unknown as { spoken: number; heard: number };
    counter.spoken = counter.heard = 0;
    for (const live of root.querySelectorAll("[role=status], [role=alert]")) new MutationObserver((list) => { counter.spoken += list.length; counter.heard += 1; }).observe(live, { subtree: true, childList: true, characterData: true, attributes: true });
  });
  const asked = () => page.evaluate(() => (window as unknown as { previews: number }).previews);
  const first = await asked();
  await expect.poll(asked).toBeGreaterThan(first + 2);
  expect(await page.evaluate(() => (window as unknown as { spoken: number }).spoken)).toBe(0);
  await page.evaluate(() => window.dispatchEvent(new CustomEvent("overlap-done", { detail: "done" })));
  await expect(dialog.getByText("사흘에 한 번쯤 다른 수집과 많이 겹칩니다", { exact: true })).toBeVisible();
  const last = await asked();
  await page.waitForTimeout(2500);
  expect(await asked()).toBe(last);
  // 다 세면 한 번만 읽는다. 알림 칸이 겹쳐 있으면 같은 글을 두 번 읽는다.
  expect(await page.evaluate(() => (window as unknown as { heard: number }).heard)).toBe(1);
  await expect(dialog.locator("[role=status] [role=alert]")).toHaveCount(0);
});

for (const width of [390, 1440]) test(`답이 2초 늦어도 화면과 창이 비지 않고, 답이 와도 단추가 움직이지 않는다 (${width}px)`, async ({ page }) => {
  await open(page, { width, large: false }, "?late&overlap=pending");
  await expect(page.getByText("불러오는 중", { exact: false }).filter({ visible: true })).toHaveCount(2, { timeout: 1000 });
  await expect(page.getByRole("heading", { name: "오늘 하루" })).toBeVisible();
  await page.getByRole("button", { name: "장소 영업시간 주기 바꾸기" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("heading", { name: "장소 영업시간 주기 바꾸기" })).toBeVisible({ timeout: 1000 });
  await expect(dialog.getByLabel("간격")).toBeEnabled();
  await expect(dialog.getByText("겹치는지 확인하고 있습니다…", { exact: true })).toBeVisible({ timeout: 1000 });
  await page.waitForTimeout(300);
  const save = dialog.getByRole("button", { name: "저장", exact: true });
  await expect(save).toBeDisabled();
  const before = await save.boundingBox();
  await expect(dialog.getByText("겹침은 아직 계산하고 있습니다", { exact: true })).toBeAttached();
  expect(await save.boundingBox()).toEqual(before);
});
