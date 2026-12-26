// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator, type Page } from "@playwright/test";

// 줄을 바꾸게 한 칸은 폭이 모자라면 한글을 글자마다 꺾었다. 공용 표를 한 화면에 모아 휴대폰 폭에서 낱말과 칸, 단추의 높이를 실제로 잰다.
const ADDRESSES = {
  total: 1200, due: 2, failed: 1, configured: true, auto_enabled: true, in_progress: true, manual_cycle: false, refresh_months: 6, last_resolved_at: "2026-12-20T18:30:00Z",
  items: [{ target_key: "sample", name: "종로 이야기 산책길 안내소", stale: true, status: "error", provider: "kakao", error_code: "kakao_failed", address: { full: "서울특별시 종로구 세종대로 209" },
    resolved_at: "2026-06-20T18:30:00Z", next_refresh_at: "2026-12-20T18:30:00Z" }],
};

/** 두 줄로 갈린 한글 낱말, 표의 칸이나 목록의 항목 밖으로 나가거나 잘린 내용. 일부러 줄이는(`truncate`) 글자와 긴 값(코드, 주소)은 뺀다. 넉넉한 칸보다 긴 낱말은 꺾는 것이 맞아 넘침만 본다. */
const broken = (page: Page) => page.evaluate(() => {
  const found = new Set<string>();
  for (const list of document.querySelectorAll<HTMLElement>("table, ul, ol")) {
    const name = (list.closest<HTMLElement>("[data-part]")?.dataset.part ?? "") + "/" + (list.getAttribute("aria-label") ?? list.querySelector("caption")?.textContent ?? list.dataset.slot ?? "목록");
    for (const cell of list.querySelectorAll<HTMLElement>(list.matches("table") ? "th, td" : ":scope > li")) {
      const edge = cell.getBoundingClientRect();
      if (!edge.width || cell.closest(".sr-only")) continue;
      const label = `${name} ${[...cell.parentElement!.children].indexOf(cell) + 1}번 칸`;
      const style = getComputedStyle(cell);
      const inner = cell.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const texts = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
      for (let node = texts.nextNode(); node; node = texts.nextNode()) {
        if (node.parentElement!.closest(".sr-only, .truncate, option, svg")) continue;
        for (const match of node.textContent!.matchAll(/\S*[가-힣]\S*/g)) {
          const range = document.createRange();
          range.setStart(node, match.index); range.setEnd(node, match.index + match[0].length);
          const boxes = [...range.getClientRects()].filter((box) => box.width > 0);
          const long = inner >= 96 && boxes.reduce((sum, box) => sum + box.width, 0) > inner;
          if (!long && new Set(boxes.map((box) => Math.round(box.top))).size > 1) found.add(`${label} 꺾임: ${match[0]}`);
          if (boxes.some((box) => box.right > edge.right + 1 || box.left < edge.left - 1 || box.top < edge.top - 1 || box.bottom > edge.bottom + 1)) found.add(`${label} 넘침: ${match[0]}`);
        }
      }
      for (const node of cell.querySelectorAll<HTMLElement>("*")) {
        if (node.closest(".sr-only, .truncate, select, input, svg") || getComputedStyle(node).display === "inline") continue;
        if (getComputedStyle(node).overflowX !== "visible" && node.scrollWidth > node.clientWidth + 1) found.add(`${label} 잘림: ${node.textContent?.slice(0, 30)}`);
      }
    }
  }
  return [...found];
});

/** 옆 칸의 자리까지 나간 내용. 높이를 고정한 표는 열 폭이 정해져 있어 긴 막대나 단추가 칸을 넘을 수 있다. */
const spilled = (page: Page) => page.evaluate(() => [...document.querySelectorAll<HTMLElement>("table :is(th, td)")].flatMap((cell) => {
  const edge = cell.getBoundingClientRect();
  if (!edge.width) return [];
  const right = Math.max(...[...cell.querySelectorAll<HTMLElement>("*")].filter((node) => !node.closest(".sr-only") && node.getClientRects().length).map((node) => node.getBoundingClientRect().right), 0);
  if (right <= edge.right + 1) return [];
  return [`${cell.closest<HTMLElement>("[data-part]")?.dataset.part ?? cell.closest("table")!.getAttribute("aria-label")} ${[...cell.parentElement!.children].indexOf(cell) + 1}번 칸 ${Math.round(right - edge.right)}px`];
}));

/** 부모 칸을 넘은 범위 칩과 값. 칩이 하나도 없으면 시험 자료가 빠진 것이다. */
const scopes = (page: Page) => page.evaluate(() => {
  const lists = [...document.querySelectorAll<HTMLElement>("[data-slot='work-item-dimensions'], [data-slot='dataset-detail-dimensions']")].filter((list) => list.getClientRects().length);
  return { lists: lists.length, over: lists.flatMap((list) => {
    const edge = Math.min(list.getBoundingClientRect().right, list.closest("dd, td, th, header")!.getBoundingClientRect().right);
    return [...list.querySelectorAll<HTMLElement>("*")].flatMap((node) => {
      const box = document.createRange(); box.selectNodeContents(node);
      const right = Math.max(node.getBoundingClientRect().right, box.getBoundingClientRect().right);
      return right > edge + 1 ? [`${node.closest<HTMLElement>("[data-part]")?.dataset.part} ${Math.round(right - edge)}px ${node.textContent}`] : [];
    });
  }) };
});

/** 목록과 표 안에서 44px보다 낮은 단추와 입력 칸. */
const low = (page: Page) => page.evaluate(() => [...document.querySelectorAll<HTMLElement>(":is(table, ul, ol, dl, [data-slot='ops-cursor-pager']) :is(button, select, textarea, input:not([type=checkbox], [type=radio], [type=hidden]), a[aria-label$='상세'])")].flatMap((control) => {
  const { width, height } = control.getBoundingClientRect();
  return width && height < 43.5 ? [`${Math.round(height)}px ${control.getAttribute("aria-label") ?? control.textContent}`] : [];
}));

// 767px은 44px 규칙이 걸리는 가장 넓은 폭이다.
for (const width of [320, 390, 1440]) {
  test(`띄어쓰기 없는 긴 범위는 칸 안에서 줄을 바꾼다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto("/table-wrap-contracts");
    const part = page.locator('[data-part="긴 범위(상세)"]');
    await expect(part.locator('[data-slot="dataset-detail-dimensions"]')).toBeVisible();
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    const { lists, over } = await scopes(page);
    expect(lists).toBeGreaterThanOrEqual(4);
    expect(over).toEqual([]);
    // 짧은 값은 한 줄 그대로다. 이 화면은 시각이 서버와 달라 React가 요소를 새로 만들 수 있어, 떨어져 나간 요소를 재면 다시 잰다.
    await expect.poll(() => part.locator('[data-slot="work-item-dimensions"] [data-key="provider"]').evaluate((chip) => { const range = document.createRange(); range.selectNodeContents(chip); return new Set([...range.getClientRects()].map((box) => Math.round(box.top))).size; })).toBe(1);
  });
}

for (const width of [320, 390, 767]) {
  test(`공용 표는 한글 낱말을 꺾거나 자르지 않는다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.route("**/*", (route) => route.request().resourceType() === "fetch" && /address/.test(route.request().url()) ? route.fulfill({ json: ADDRESSES }) : route.fallback());
    await page.goto("/table-wrap-contracts");
    await expect(page.getByRole("region", { name: "최근 주소 확인 결과" }).getByText("종로 이야기 산책길 안내소")).toBeVisible();
    await expect(page.locator('[data-part="로그"] table')).toContainText("원천이 요청을 거절해서");
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    expect(await page.locator("[data-part]").evaluateAll((parts) => parts.filter((part) => !part.querySelector("tbody tr")).map((part) => (part as HTMLElement).dataset.part))).toEqual([]);
    expect(await broken(page)).toEqual([]);
    expect(await spilled(page)).toEqual([]);
    expect(await low(page)).toEqual([]);
    // 표가 넓으면 표만 옆으로 움직인다.
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
  });

  test(`계정 목록도 같다 (${width}px)`, async ({ page }) => {
    const account = { username: "admin", roles: ["admin", "operator"], state: "active", temporary_expires_at: null, last_login_at: 1_766_000_000, failures_24h: 3, self: true, first: true };
    await page.route("**/api/auth/**", (route) => route.fulfill({ json: { state: "ready", roles: ["admin", "operator"], events: [],
      accounts: [account, { ...account, username: "operations-night-shift", roles: ["operator"], self: false, first: false }] } }));
    await page.setViewportSize({ width, height: 844 });
    await page.goto("/touch-target-contracts");
    await expect(page.getByText("operations-night-shift").first()).toBeVisible();
    expect(await broken(page)).toEqual([]);
    expect(await low(page)).toEqual([]);
  });

  for (const path of ["/ops-collections-contracts", "/external-keys-contracts", "/ops-dashboard?view=dagster"]) {
    test(`화면 시험 자료의 표와 목록도 같다 (${path}, ${width}px)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await page.goto(path);
      await expect(page.locator(":is(table, ul, ol):visible").first()).toBeVisible();
      expect(await broken(page)).toEqual([]);
      expect(await low(page)).toEqual([]);
    });
  }
}

// 표가 다 들어가지 않는 폭은 카드로 보여 옆으로 밀지 않고 "바꾸기"를 누른다. 1280px부터는 표다.
for (const width of [1024, 1100, 1279, 1280]) {
  test(`수집 목록은 옆 메뉴를 펼쳐도 바꾸기가 화면 안에 있다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/ops-collections-contracts");
    await expect(page.getByRole(width < 1280 ? "list" : "table", { name: "수집", exact: true })).toBeVisible();
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    const change = page.getByRole("button", { name: /주기 바꾸기$/ });
    await expect(change).toHaveCount(3);
    const list = page.getByRole(width < 1280 ? "list" : "table", { name: "수집", exact: true });
    const room = await list.evaluate((node) => { const box = node.parentElement!.getBoundingClientRect(); return { left: box.left, right: box.right, over: node.parentElement!.scrollWidth - node.parentElement!.clientWidth }; });
    expect(room.over).toBeLessThanOrEqual(0);
    expect(room.right).toBeLessThanOrEqual(width);
    for (const button of await change.all()) {
      const box = (await button.boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(room.left);
      expect(box.x + box.width).toBeLessThanOrEqual(room.right);
    }
    expect(await broken(page)).toEqual([]);
    expect(await spilled(page)).toEqual([]);
  });
}

for (const width of [1024, 1279]) {
  test(`수집 카드는 글자를 200%로 키워도 글이 잘리지 않는다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/ops-collections-contracts");
    await page.addStyleTag({ content: ":root { font-size: 200%; }" });
    const list = page.getByRole("list", { name: "수집", exact: true });
    await expect(list).toBeVisible();
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    // 카드의 오른쪽 끝을 넘은 글이 있으면 그 글을 보인다. 넘은 글은 밀어서 볼 수도 없다.
    const cut = await list.evaluate((node) => {
      const right = node.getBoundingClientRect().right + 1;
      return [...node.querySelectorAll("dd, dd span, button, a")].filter((part) => part.getBoundingClientRect().right > right).map((part) => part.textContent);
    });
    expect(cut).toEqual([]);
  });
}

test.describe("넓은 터치 화면", () => {
  test.use({ viewport: { width: 1024, height: 768 }, hasTouch: true, isMobile: true });
  test("호출 표와 로그 표의 단추와 상세 링크는 44px 이상이다", async ({ page }) => {
    await page.goto("/table-wrap-contracts");
    await expect(page.locator('[data-part="로그"] table')).toContainText("원천이 요청을 거절해서");
    expect(await page.evaluate(() => matchMedia("(pointer: coarse)").matches)).toBe(true);
    for (const part of ["나가는 호출", "나가는 호출(상세 링크)", "들어온 요청", "로그"]) {
      const heights = await page.locator(`[data-part="${part}"] tbody :is(button, a[aria-label$="상세"])`).evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect().height));
      expect(heights.length, part).toBeGreaterThan(0);
      expect(Math.min(...heights), part).toBeGreaterThanOrEqual(44);
    }
    expect(await broken(page)).toEqual([]);
    expect(await spilled(page)).toEqual([]);
  });

  test("수집 목록의 바꾸기 단추는 44px 이상이다", async ({ page }) => {
    await page.goto("/ops-collections-contracts");
    const change = page.getByRole("button", { name: /주기 바꾸기$/ });
    await expect(change).toHaveCount(3);
    for (const button of await change.all()) expect((await button.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  });
});

// 넓은 화면은 옆 메뉴를 펼친 폭에서 잰다. 1280px이 가장 좁다.
for (const width of [1280, 1440]) {
  test(`옆 메뉴를 펼친 넓은 화면의 공용 표도 같다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/*", (route) => route.request().resourceType() === "fetch" && /address/.test(route.request().url()) ? route.fulfill({ json: ADDRESSES }) : route.fallback());
    await page.goto("/table-wrap-contracts");
    await expect(page.locator('[data-part="로그"] table')).toContainText("원천이 요청을 거절해서");
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    expect.soft(await broken(page)).toEqual([]);
    expect.soft(await spilled(page)).toEqual([]);
    for (const part of ["실패", "실패(긴 job)"]) {
      expect.soft(await page.locator(`[data-part="${part}"] table`).evaluate((table) => table.parentElement!.scrollWidth - table.parentElement!.clientWidth), part).toBeLessThanOrEqual(0);
    }
    for (const part of ["나가는 호출", "나가는 호출(상세 링크)"]) {
      const heights = await page.locator(`[data-part="${part}"] tbody tr`).first().locator("td").last().locator("a, button").evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect().height));
      expect.soft(heights, part).toHaveLength(2);
      // 마우스로 쓰는 넓은 화면은 작은 단추 그대로다.
      expect.soft(heights, part).toEqual([24, 24]);
    }
  });

  test(`옆 메뉴를 펼친 넓은 화면의 수집 표도 같다 (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/ops-collections-contracts");
    await expect(page.getByRole("table", { name: "수집", exact: true })).toBeVisible();
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    expect(await broken(page)).toEqual([]);
    expect(await spilled(page)).toEqual([]);
  });
}

/** 동작 이력이 놓인 칸의 폭을 정한다. 이 화면은 시각이 서버와 달라 React가 요소를 새로 만들 수 있어, 요소가 아니라 CSS로 정하고 바뀐 뒤의 폭을 확인한다. */
const historyIn = async (page: Page, width: number) => {
  await page.goto("/table-wrap-contracts");
  await page.addStyleTag({ content: `[data-part="동작 이력"] { width: ${width}px }` });
  const part = page.locator('[data-part="동작 이력"]');
  await expect(part).toHaveCSS("width", `${width}px`);
  return part;
};

// 화면이 아니라 표가 놓인 칸의 폭으로 바뀐다. 마지막 줄은 이름과 ID가 길고 요청자 이름이 붙은 기록이다.
for (const [width, cell] of [[1440, 350], [390, 350], [320, 288]] as const) test(`동작 이력은 ${width}px 화면의 ${cell}px 칸에서 옆으로 밀지 않고 결과, 까닭, 동작, 시각이 보이고 확인 단추를 누른다`, async ({ page }) => {
  await page.setViewportSize({ width, height: 900 });
  const part = await historyIn(page, cell);
  await expect(part.getByRole("columnheader", { name: "시각" })).toHaveCount(0);
  await expect(part.getByRole("columnheader", { name: "처리" })).toHaveCount(0);
  const edge = (await part.boundingBox())!;
  expect(edge.width).toBe(cell);
  const rows = part.locator("tbody tr");
  expect(await rows.count()).toBe(3);
  for (const row of await rows.all()) {
    await expect(row.locator("time:visible")).toHaveCount(1);
    const targets = [row.locator("[data-value]"), row.getByText("대기 시간이 끝나지 않았습니다."), row.getByRole("rowheader"), row.locator('[data-slot="ops-action-history-id"]'), row.locator("time:visible")];
    for (const target of targets) {
      const right = await target.evaluate((element) => { const range = document.createRange(); range.selectNodeContents(element); return Math.max(element.getBoundingClientRect().right, range.getBoundingClientRect().right); });
      expect(right, await target.innerText()).toBeLessThanOrEqual(edge.x + edge.width + 1);
    }
  }
  const tree = await part.getByRole("table").ariaSnapshot();
  expect(tree.match(/\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/g)?.length).toBeGreaterThanOrEqual(3);
  expect(await part.getByRole("table").getByRole("cell").filter({ has: page.locator("time") }).count()).toBe(0);
  // 첫 줄은 이미 확인한 기록이어도 결과가 "결과 미확정"이면 단추가 있다. 줄마다 하나만 보이고, 옆으로 밀지 않고 누른다.
  const buttons = part.getByRole("button", { name: "결과 확인 처리" });
  await expect(buttons).toHaveCount(3);
  for (const button of await buttons.all()) {
    const box = (await button.boundingBox())!;
    expect(box.height).toBeGreaterThanOrEqual(44);
    expect(box.x).toBeGreaterThanOrEqual(edge.x);
    expect(box.x + box.width).toBeLessThanOrEqual(edge.x + edge.width);
  }
  const scrolled = () => part.locator('[data-slot="ops-action-history-table"]').evaluate((table) => { for (let at: Element | null = table; at; at = at.parentElement) if (at.scrollLeft) return at.scrollLeft; return 0; });
  await buttons.last().click();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  expect(await scrolled()).toBe(0);
  await page.keyboard.press("Escape");
  await expect(buttons.last()).toBeFocused();
});

// 초점이 맞아도 처리 열이 가로 스크롤 밖에 남을 수 있다. 스크롤을 일으키는 클릭 전에 양쪽 끝을 잰다.
async function expectExposed(button: Locator) {
  await expect(button).toBeFocused();
  await expect.poll(() => button.evaluate((node) => {
    const container = node.closest<HTMLElement>('[data-slot="table-container"]')!;
    const left = container.getBoundingClientRect().left + container.clientLeft;
    const box = node.getBoundingClientRect();
    return Math.max(0, left - box.left, box.right - left - container.clientWidth);
  }), "표 경계를 벗어난 거리(px)").toBeLessThanOrEqual(1);
  await expect(button).toBeInViewport({ ratio: 0.99 });
}

test("동작 이력을 확인하는 도중에 칸의 폭이 바뀌면 초점이 보이는 단추로 돌아간다", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const part = await historyIn(page, 350);
  const buttons = part.getByRole("button", { name: "결과 확인 처리" });
  // 같은 ID의 첫 행, 다른 요청자의 둘째 행, 긴 ID의 마지막 행을 각각 확인한다.
  for (const [index, width] of [[0, 500], [1, 350], [2, 900]] as const) {
    await buttons.nth(index).click();
    await expect(page.getByRole("alertdialog")).toBeVisible();
    await page.addStyleTag({ content: `[data-part="동작 이력"] { width: ${width}px }` });
    await expect(part).toHaveCSS("width", `${width}px`);
    await page.keyboard.press("Escape");
    await expect(buttons).toHaveCount(3);
    await expectExposed(buttons.nth(index));
  }
});

test("확정 요청 중에는 같은 이력 행의 보이는 단추로 초점을 옮기고 다른 곳의 초점은 지킨다", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const part = await historyIn(page, 350);
  const other = page.locator('[data-part="같은 동작의 다른 이력"]').getByRole("button", { name: "결과 확인 처리" });
  const row = part.locator("tbody tr").first();
  const anotherActor = part.locator("tbody tr").nth(1);
  const sameId = anotherActor.getByRole("button", { name: "결과 확인 처리" });
  const trigger = row.getByRole("button", { name: "결과 확인 처리" });
  const actionId = (await trigger.getAttribute("data-resolve-action"))!;
  await expect(other).toHaveAttribute("data-resolve-action", actionId);
  await expect(sameId).toHaveAttribute("data-resolve-action", actionId);
  await trigger.click();
  const dialog = page.getByRole("alertdialog");
  await dialog.getByLabel("확인 결과").selectOption("applied");
  await dialog.getByRole("textbox").fill("처리 결과를 확인했습니다.");
  await dialog.getByRole("button", { name: "기록하고 확정" }).click();
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
  const resize = async (width: number) => {
    await page.addStyleTag({ content: `[data-part="동작 이력"] { width: ${width}px }` });
    await expect(part).toHaveCSS("width", `${width}px`);
    await expect(trigger).toHaveAttribute("aria-busy", "true");
    await expect(other).not.toHaveAttribute("aria-busy", "true");
    await expect(sameId).not.toHaveAttribute("aria-busy", "true");
  };
  for (const width of [500, 350, 900, 350]) {
    await resize(width);
    await expectExposed(trigger);
  }
  await other.focus();
  await resize(900);
  await page.evaluate(() => window.dispatchEvent(new Event("finish-resolve")));
  await expect(row.getByText("확정했습니다.", { exact: true }).filter({ visible: true })).toHaveCount(1);
  await expect(trigger).not.toHaveAttribute("aria-busy", "true");
  await expect(anotherActor.getByText("확정했습니다.")).toHaveCount(0);
  await expect(other).toBeFocused();
});

test("동작 이력은 넓은 칸에서 결과, 동작, 시각 순서이고 시각은 한 번만 보인다", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const part = await historyIn(page, 1200);
  await expect(part.getByRole("columnheader")).toHaveText(["결과", "동작", "시각", "요청자", "사유", "확정", "처리"]);
  for (const row of await part.locator("tbody tr").all()) await expect(row.locator("time:visible")).toHaveCount(1);
  await expect(part.getByRole("button", { name: "결과 확인 처리" })).toHaveCount(3);
  await expect(part.getByRole("rowheader").getByRole("button")).toHaveCount(0);
});
