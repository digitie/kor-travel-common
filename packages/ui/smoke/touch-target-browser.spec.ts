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
