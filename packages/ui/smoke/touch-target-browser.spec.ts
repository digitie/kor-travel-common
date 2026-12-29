// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

// 공용 부품이 앱의 최소 높이(768px 미만 44px)를 덮지 않는지 잰다. 이 규칙은 앱의 CSS에 있고 특이도가 0이라, 부품에
// 더 작은 `min-h-*`가 하나만 있어도 진다. 앱의 규칙과 같은 것을 같은 layer에 넣는다.
const APP_RULE = `@layer components { @media (width < 48rem) {
  :where(a[href], button, select, summary, [role="button"], [role="tab"], input:not([type="checkbox"], [type="radio"], [type="hidden"], [type="range"], [type="file"])):where(:not([role="checkbox"], [role="switch"], [role="radio"], [role="slider"])) {
    min-height: 2.75rem; min-width: 2.75rem;
  }
} }`;

/** 44px보다 낮은 조작 요소. 문장 안의 링크는 뺀다. 체크박스와 스위치는 실제로 눌리는 높이를 잰다. */
async function small(page: Page) {
  // 창이 열리는 동안에는 크기가 줄어 보인다.
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished.catch(() => undefined))));
  return page.evaluate(() => {
    const controls = 'a[href], button, select, summary, textarea, input:not([type="hidden"]), [role="button"], [role="tab"], [role="checkbox"], [role="switch"], [role="radio"]';
    const layers = document.querySelectorAll('[role="dialog"], [role="alertdialog"]');
    return [...(layers[layers.length - 1] ?? document).querySelectorAll<HTMLElement>(controls)].flatMap((element) => {
      const rect = element.getBoundingClientRect();
      if (!element.checkVisibility({ visibilityProperty: true }) || rect.width < 2 || rect.height < 2) return [];
      if (element.matches("a") && getComputedStyle(element).display === "inline") return [];
      let height = rect.height;
      if (element.matches('[type="checkbox"], [type="radio"], [role="checkbox"], [role="switch"], [role="radio"]')) {
        element.scrollIntoView({ block: "center" });
        const now = element.getBoundingClientRect();
        const label = element.closest("label");
        height = 0;
        for (let y = Math.floor(now.top) - 60; y < now.bottom + 60; y += 1) {
          const hit = document.elementFromPoint(now.left + now.width / 2, y);
          if (hit && (element.contains(hit) || label?.contains(hit))) height += 1;
        }
      }
      if (height >= 43.5) return [];
      return [`${Math.round(height)}px ${element.dataset.slot ?? element.tagName.toLowerCase()} ${element.getAttribute("aria-label") ?? element.textContent?.trim().slice(0, 30)}`];
    });
  });
}

async function open(page: Page, path: string, width: number, height = 900) {
  await page.setViewportSize({ width, height });
  await page.goto(path);
  await page.addStyleTag({ content: APP_RULE });
}

const account = (username: string, extra = {}) => ({
  username, roles: ["operator"], state: "active", temporary_expires_at: null, last_login_at: 1_766_000_000, failures_24h: 0, self: false, first: false, ...extra,
});
async function accounts(page: Page) {
  await page.route("**/api/auth/**", (route) => route.fulfill({ json: route.request().url().endsWith("/password") ? { version: 1 } : {
    state: "ready", roles: ["admin", "operator"], events: [], accounts: [account("admin", { roles: ["admin", "operator"], self: true }), account("ops-kim")],
  } }));
}

for (const [width, wide] of [[700, false], [1024, true]] as const) {
  test(`계정 목록은 놓인 칸의 폭에 맞춘다 — 창 1440px, 칸 ${width}px`, async ({ page }) => {
    await accounts(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/touch-target-contracts");
    // 초기 렌더링이 끝나기 전 바꾼 폭은 계정 목록이 붙을 때 기본값으로 돌아갈 수 있다.
    const list = page.getByRole("list", { name: "관리자 계정 목록" });
    await expect(list).toBeVisible();
    const main = page.locator("main");
    await main.evaluate((element, width) => { element.style.maxWidth = `${width}px`; }, width);
    await expect(main).toHaveCSS("width", `${width}px`);
    await expect(page.getByText("실패(24시간)", { exact: true })).toBeVisible({ visible: wide });
    const [box, button] = [(await list.boundingBox())!, (await page.getByRole("button", { name: "ops-kim 관리" }).boundingBox())!];
    expect(button.x + button.width).toBeLessThanOrEqual(box.x + box.width + 1);
    expect(await list.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
    await page.getByRole("button", { name: "ops-kim 관리" }).click();
    await expect(page.getByRole("dialog", { name: "ops-kim" })).toBeVisible();
  });
}

for (const width of [320, 390]) {
  test(`공용 부품과 계정 — ${width}px에서 44px 이상`, async ({ page }) => {
    await accounts(page);
    await open(page, "/touch-target-contracts", width);
    const button = (name: string) => page.getByRole("button", { name, exact: true });
    await expect(button("ops-kim 관리")).toBeVisible();
    expect(await small(page)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    for (const name of ["계정 추가", "ops-kim 관리"]) {
      await button(name).click();
      await expect(page.getByRole("dialog")).toBeVisible();
      expect(await small(page), name).toEqual([]);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);
    }
  });

  test(`외부 키 — ${width}px에서 44px 이상`, async ({ page }) => {
    await open(page, "/external-keys-contracts", width);
    const button = (name: string) => page.getByRole("button", { name, exact: true });
    expect(await small(page)).toEqual([]);
    for (const name of ["키 발급", "여행 지도 키 바꾸기"]) {
      await button(name).click();
      await expect(page.getByRole("dialog")).toBeVisible();
      expect(await small(page), name).toEqual([]);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);
    }
    await button("일정 앱 키 사용량").click();
    await page.getByText("날짜별 숫자 보기").click();
    expect(await small(page), "사용량").toEqual([]);
    await button("일정 앱 키 폐기").click();
    await expect(page.getByRole("alertdialog")).toBeVisible();
    expect(await small(page), "폐기").toEqual([]);
  });

  for (const [name, path] of [
    ["외부 API 키 저장", "/provider-keys-contracts"], ["로그인", "/admin-login"], ["운영 요약", "/ops-dashboard"], ["셸", "/admin-shell-contracts"], ["로그", "/ops-dashboard?view=logs"],
  ] as const) {
    test(`${name} — ${width}px에서 44px 이상`, async ({ page }) => {
      await open(page, path, width);
      await expect(page.getByRole("heading").first()).toBeVisible();
      expect(await small(page)).toEqual([]);
    });
  }
}

test("768px부터는 촘촘한 높이 그대로다", async ({ page }) => {
  await accounts(page);
  for (const width of [768, 1440]) {
    await open(page, "/touch-target-contracts", width);
    const height = async (name: string, role: "button" | "link" = "button") => (await page.getByRole(role, { name, exact: true }).boundingBox())!.height;
    expect([await height("작은 버튼"), await height("보통 버튼"), await height("링크 버튼", "link")]).toEqual([28, 32, 28]);
  }
});

// 손가락으로 쓰는 화면은 폭과 상관없이 44px이다. 앱의 규칙은 768px 미만에만 있으므로 넣지 않고 부품만으로 잰다.
/** 일부러 작게 두는 것과 그 까닭. */
const SMALL_ON_PURPOSE: readonly { selector: string; reason: string }[] = [
  { selector: "p a, li p a", reason: "문장 안의 링크. 높이를 주면 줄 사이가 벌어진다." },
  { selector: "[data-small-on-purpose]", reason: "앱이 작게 두겠다고 적은 것. 그 방법이 통하는지는 아래에서 따로 잰다." },
  { selector: "main > button:not([class])", reason: "시험 화면이 표를 바꾸려고 둔 맨 단추. 공용 부품이 아니다." },
];
const SCREENS = [
  "/touch-controls-contracts", "/touch-controls-contracts?failed", "/touch-target-contracts", "/external-keys-contracts", "/provider-keys-contracts",
  "/admin-login", "/admin-login/password", "/admin-login/password?failed", "/ops-dashboard", "/ops-dashboard?view=logs", "/ops-dashboard?view=dagster",
  "/admin-shell-contracts", "/ops-collections-contracts", "/ops-collections-contracts?detail=hours", "/table-wrap-contracts", "/virtual-table-contracts", "/stat-strip-contracts",
];

/** 실제로 눌리는 높이가 44px보다 낮은 조작 요소. 인라인 링크도 넣는다. 아이콘 단추처럼 자리만 넓힌 것은 눌리는 높이를 센다. */
async function smallByTouch(page: Page) {
  await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished.catch(() => undefined))));
  return page.evaluate((skip) => {
    const controls = 'a[href], button, select, summary, textarea, input:not([type="hidden"]), [role="button"], [role="tab"], [role="checkbox"], [role="switch"], [role="radio"]';
    return [...document.querySelectorAll<HTMLElement>(controls)].flatMap((element) => {
      const rect = element.getBoundingClientRect();
      if (!element.checkVisibility({ visibilityProperty: true }) || rect.width < 2 || rect.height < 2 || rect.height >= 43.5) return [];
      if (skip && element.matches(skip)) return [];
      element.scrollIntoView({ block: "center", inline: "center" });
      const now = element.getBoundingClientRect();
      const label = element.closest("label");
      let height = 0;
      for (let y = now.top - 40; y < now.bottom + 40; y += 0.5) {
        const hit = document.elementFromPoint(now.left + now.width / 2, y);
        if (hit && (element.contains(hit) || label?.contains(hit))) height += 0.5;
      }
      if (height >= 43) return [];
      const part = element.closest("[data-part]")?.getAttribute("data-part") ?? "";
      return [`${Math.round(rect.height)}px(눌림 ${Math.round(height)}) ${element.tagName.toLowerCase()} ${element.dataset.slot ?? ""} ${part} ${(element.getAttribute("aria-label") ?? element.textContent ?? "").trim().slice(0, 30)}`];
    });
  }, SMALL_ON_PURPOSE.map(({ selector }) => selector).join(", "));
}

/** 보이는 상자 안을 눌렀는데 다른 조작 요소가 눌리는 곳. 누르는 자리를 의사요소로 넓힌 부품이 이웃을 가로채는지 본다. */
async function stolen(page: Page) {
  return page.evaluate(() => {
    const controls = 'a[href], button, select, summary, textarea, input:not([type="hidden"]), [role="checkbox"], [role="switch"], [role="radio"]';
    const name = (element: Element) => (element.getAttribute("aria-label") ?? element.textContent ?? "").trim().slice(0, 30);
    return [...document.querySelectorAll<HTMLElement>(controls)].flatMap((element) => {
      const size = element.getBoundingClientRect();
      if (!element.checkVisibility({ visibilityProperty: true }) || size.width < 2 || size.height < 2) return [];
      element.scrollIntoView({ block: "center", inline: "center" });
      const box = element.getBoundingClientRect();
      // 좌표는 정수로 반올림된다. 맞닿은 이웃을 잡지 않게 1.5px 안쪽부터 잰다.
      for (const x of [0, 0.25, 0.5, 0.75, 1]) for (const y of [0, 0.25, 0.5, 0.75, 1]) {
        const other = document.elementFromPoint(box.left + 1.5 + (box.width - 3) * x, box.top + 1.5 + (box.height - 3) * y)?.closest(controls);
        if (other && other !== element && !other.contains(element) && !element.contains(other)) return [`${name(element)} → ${name(other)}`];
      }
      return [];
    });
  });
}

for (const width of [390, 1100, 1440]) {
  test.describe(`터치 화면 ${width}px`, () => {
    test.use({ hasTouch: true, isMobile: true });
    test("모든 공용 화면의 단추, 링크, 입력 칸, 선택 상자가 44px 이상", async ({ page }) => {
      test.setTimeout(120_000);
      await accounts(page);
      await page.setViewportSize({ width, height: 900 });
      let failed = false;
      await page.route("**/api/auth/**", (route) => failed ? route.fulfill({ status: 500, json: {} }) : route.fallback());
      const found: Record<string, string[]> = {};
      const taken: Record<string, string[]> = {};
      for (const path of SCREENS) {
        failed = path.endsWith("?failed");
        await page.goto(path);
        expect(await page.evaluate(() => matchMedia("(pointer: coarse)").matches)).toBe(true);
        await expect(page.getByRole("heading").first()).toBeAttached();
        if (path === "/touch-controls-contracts") await expect(page.getByLabel("쪽 크기").first()).toBeVisible();
        if (failed) await expect(page.getByRole("button", { name: /^다시 (시도|확인)$/ }).first()).toBeVisible();
        const small = await smallByTouch(page);
        if (small.length) found[path] = small;
        const other = await stolen(page);
        if (other.length) taken[path] = other;
      }
      expect(found).toEqual({});
      expect(taken).toEqual({});
      await page.goto("/touch-controls-contracts");
      expect((await page.getByRole("button", { name: "작게 둔 단추" }).boundingBox())!.height).toBe(28);
    });

    test("여러 줄로 쌓인 칩의 ×는 어디를 눌러도 그 칩만 지운다", async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/touch-controls-contracts");
      const removes = page.getByRole("button", { name: / 제거$/ });
      await expect(removes).toHaveCount(8);
      const tops = new Set(await removes.evaluateAll((all) => all.map((one) => Math.round(one.getBoundingClientRect().top))));
      expect(tops.size).toBeGreaterThanOrEqual(2);
      // 보이는 ×의 네 귀퉁이를 차례로 누른다. 누를 때마다 그 칩 하나만 없어진다.
      for (const [index, [x, y]] of [[0.05, 0.95], [0.95, 0.95], [0.05, 0.05], [0.95, 0.05]].entries()) {
        const names = await removes.evaluateAll((all) => all.map((one) => one.getAttribute("aria-label")));
        const target = removes.nth(index % 2);
        await target.scrollIntoViewIfNeeded();
        const box = (await target.boundingBox())!;
        await page.touchscreen.tap(box.x + box.width * x!, box.y + box.height * y!);
        await expect(removes).toHaveCount(names.length - 1);
        expect(await removes.evaluateAll((all) => all.map((one) => one.getAttribute("aria-label")))).toEqual(names.filter((_, one) => one !== index % 2));
      }
    });
  });
}

test("마우스 화면은 넓은 폭에서 촘촘한 높이 그대로다", async ({ page }) => {
  await accounts(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/touch-controls-contracts");
  const heights = await page.getByLabel("쪽 크기").first().evaluate((select) => select.getBoundingClientRect().height);
  expect(heights).toBe(28);
  expect(await Promise.all(["높이를 넘긴 단추", "최소 높이를 넘긴 단추", "크기를 넘긴 단추"].map(async (name) => (await page.getByRole("button", { name, exact: true }).boundingBox())!.height))).toEqual([28, 36, 24]);
  await page.goto("/admin-login/password");
  await expect(page.locator('input[type="password"]').first()).toBeVisible();
  expect(await page.locator('input[type="password"]').evaluateAll((inputs) => inputs.map((input) => input.getBoundingClientRect().height))).toEqual([32, 32, 32]);
});

test("로그인과 첫 비밀번호 화면의 기본 바탕이 같다", async ({ page }) => {
  await accounts(page);
  const colors: string[] = [];
  for (const [path, slot] of [["/admin-login", "admin-login"], ["/admin-login/password", "admin-first-password"]]) {
    await page.goto(path);
    colors.push(await page.locator(`[data-slot="${slot}"]`).evaluate((element) => getComputedStyle(element).backgroundColor));
  }
  expect(colors[1]).toBe(colors[0]);
});

for (const width of [320, 375]) {
  test.describe(`${width}px 터치 화면의 상단 바`, () => {
    test.use({ viewport: { width, height: 812 }, hasTouch: true, isMobile: true });
    test("오른쪽 끝의 도움말과 복사 단추가 44px이고 페이지가 가로로 넘치지 않는다", async ({ page }) => {
      await page.goto("/admin-shell-contracts/edge");
      const last = page.locator('[data-slot="admin-shell-actions"] button');
      for (const name of [/도움말/, /복사/]) {
        await expect(last).toHaveAccessibleName(name);
        const area = await last.evaluate((element) => { const box = getComputedStyle(element, "::before"); return [parseFloat(box.width), parseFloat(box.height)]; });
        expect(Math.min(...area)).toBeGreaterThanOrEqual(44);
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
        await page.getByRole("button", { name: "복사 단추로 바꾸기" }).tap();
      }
    });
  });
}
