// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import {
  expectAdminDrawerClosed,
  expectAdminDrawerLeft,
  expectAdminShellHeader,
  expectAdminShellNavigation,
  expectAdminShellWidth,
} from "../src/admin-shell-browser-test";
import { captureLogSearchPosition, expectLogControls, expectMobileLogDetail } from "../src/ops-browser-test";
import { expect, test } from "@playwright/test";

for (const viewport of [{ width: 320, height: 568 }, { width: 390, height: 844 }]) {
  test.describe(`${viewport.width}px 모바일 셸`, () => {
    test.use({ viewport });
    test("한 줄 상단 바와 좌측 drawer·이동 시 닫힘", async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", error => errors.push(error.message));
      await page.goto("/admin-shell-contracts");
      const header = page.locator('[data-slot="admin-shell-header"]');
      const heading = page.getByRole("heading", { level: 1 });
      await expect(heading).toHaveText("검증 - 개요");
      // 메뉴·제목이 세로 공간을 차지하지 않는다: 상단 바 한 줄, rail 숨김, 본문은 바로 아래.
      const headerBox = await expectAdminShellHeader(header);
      const { menuButton: trigger } = await expectAdminShellNavigation(page, "mobile");
      const mainBox = (await page.getByRole("main").boundingBox())!;
      expect(mainBox.y).toBeLessThanOrEqual(headerBox.y + headerBox.height + 1);
      const description = page.locator('[data-slot="admin-shell-description"]');
      await expect(description).toHaveAttribute("title", /활성 위치 카탈로그 12곳/);
      await expect(description).toHaveCSS("text-overflow", "ellipsis");
      await expectAdminShellWidth(page);

      // 접근 가능한 이름은 닫힌 상태에서 역할 셀렉터로 확인한다. 모달 drawer가 열리면 Radix가
      // 바깥 형제(트리거 포함)에 aria-hidden을 걸어 역할 트리에서 빠지므로, 이후 상태 확인은
      // DOM 핸들로 같은 요소를 계속 잡는다.
      await expect(page.getByRole("button", { name: "메뉴 열기" })).toBeVisible();
      await expect(trigger).toHaveAccessibleName("메뉴 열기");
      await expect(trigger).toHaveAttribute("aria-expanded", "false");
      await trigger.click();
      const drawer = page.getByRole("dialog", { name: "메뉴" });
      await expect(drawer).toBeVisible();
      await expect(trigger).toHaveAttribute("aria-expanded", "true");
      // 모달 바깥은 보조기기에서 가려진다(배경 탐색 차단).
      await expect(page.getByRole("button", { name: "메뉴 열기" })).toHaveCount(0);
      await expectAdminDrawerLeft(drawer, Math.min(280, viewport.width * 0.84) + 1);
      // focus trap: Tab을 반복해도 drawer 밖으로 나가지 않는다.
      for (let index = 0; index < 6; index += 1) {
        await page.keyboard.press("Tab");
        expect(await drawer.evaluate(element => element.contains(document.activeElement))).toBe(true);
      }
      await page.keyboard.press("Escape");
      await expectAdminDrawerClosed(drawer, "hidden", trigger);

      await trigger.click();
      await page.getByRole("dialog", { name: "메뉴" }).getByRole("link", { name: "작업" }).click();
      await expect(page).toHaveURL(/\/admin-shell-contracts\/jobs$/);
      await expectAdminDrawerClosed(page.getByRole("dialog"), "hidden", page.getByRole("main"));
      await expect(heading).toHaveText("검증 - 작업");
      await expect(description).toHaveText("실행 중 3건");
      await expect(page.getByRole("button", { name: "새로고침" })).toBeVisible();
      expect(errors).toEqual([]);
    });
  });
}

test.describe("1280px 데스크톱 셸", () => {
  test.use({ viewport: { width: 1280, height: 720 } });
  test("좌측 rail을 아이콘으로 접고 새로고침 후에도 유지한다", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto("/admin-shell-contracts");
    const { rail } = await expectAdminShellNavigation(page, "desktop", page.getByRole("button", { name: "메뉴 열기" }));
    expect((await rail.boundingBox())!.width).toBe(256);
    const header = page.locator('[data-slot="admin-shell-header"]');
    await expectAdminShellHeader(header);
    await page.getByRole("button", { name: "메뉴 접기" }).click();
    await expect(rail).toHaveAttribute("data-collapsed", "true");
    expect((await rail.boundingBox())!.width).toBe(64);
    await expect(rail.getByRole("link", { name: "작업" })).toHaveAttribute("title", "작업");
    await page.reload();
    await expect(rail).toHaveAttribute("data-collapsed", "true");
    await rail.getByRole("link", { name: "작업" }).click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("검증 - 작업");
    await expect(rail.getByRole("link", { name: "작업" })).toHaveAttribute("aria-current", "page");
    expect(errors).toEqual([]);
  });
});

test("메뉴를 닫는 즉시 넓혀도 본문과 데스크톱 메뉴가 활성화된다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/admin-shell-contracts");
  await page.getByRole("button", { name: "메뉴 열기" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 1280, height: 720 });
  await expect(page.locator('[data-slot="admin-shell-drawer"]')).toHaveCount(0);
  await expect(page.getByRole("main")).toBeVisible();
  await page.getByRole("button", { name: "메뉴 접기" }).click();
  await expect(page.locator('[data-slot="admin-shell-rail"]')).toHaveAttribute("data-collapsed", "true");
});

test("운영 개요의 단일 앱 표시, 검색, 레일·서랍과 좁은 표", async ({ page }) => {
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 960 });
    await page.goto("/ops-dashboard");
    const nav = page.getByRole("navigation", { name: "운영 콘솔 메뉴" });
    const trigger = page.locator('[data-slot="admin-shell-menu-button"]');
    if (width < 1024) await trigger.click();
    await expect(nav.locator('a[aria-current="page"]')).toHaveText("운영 개요");
    await expect(nav.getByRole("link", { name: "실패 알림, 미확인 3건" })).toBeVisible();
    if (width < 1024) {
      await page.keyboard.press("Escape");
      await expect(trigger).toBeFocused();
    }
    await expect(page.getByRole("group", { name: "앱 범위" })).toHaveCount(0);
    const table = page.getByRole("table", { name: "지금 실행 중" });
    await expect(table.getByRole("row")).toHaveCount(2);
    const input = page.getByRole("searchbox");
    await input.fill("다른 작업");
    await input.press("Enter");
    await expect(table).toHaveCount(0);
    await input.fill("");
    await input.press("Enter");
    await expect(table).toBeVisible();
    expect(await page.evaluate(() => document.body.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  }
});

test("카탈로그의 긴 코드 위치는 모바일 카드 안에서 줄바꿈한다", async ({ page }) => {
  await page.goto("/ops-dashboard?view=dagster");
  const heading = page.getByRole("heading", { name: "example_location_".repeat(5), exact: true });
  await expect(heading).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  for (const width of [320, 390, 1440]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await heading.evaluate(element => {
      const card = element.closest("li")!;
      return element.scrollWidth <= element.clientWidth && card.getBoundingClientRect().right <= innerWidth
        && document.body.scrollWidth <= innerWidth;
    })).toBe(true);
  }
});

test("로그 목록과 타임라인의 선택·닫기·모바일 줄바꿈", async ({ page }) => {
  await page.goto("/ops-dashboard?view=logs");
  await expect(page.getByText("+3,024 ms")).toBeVisible();
  const fits = (element: Element) => element.scrollWidth <= element.clientWidth + 1;
  const dialog = page.getByRole("dialog");
  for (const width of [1440, 768, 414, 375, 320]) {
    await page.setViewportSize({ width, height: 850 });
    const row = page.locator('[data-slot="ops-log-row"]').nth(1);
    await row.click();
    await expect(page.getByText("로그 상세 JSON")).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    if (width < 1100) {
      await expectMobileLogDetail(page);
      await page.keyboard.press("Escape");
      await expect(dialog).toHaveCount(0);
      await expect(row).toBeFocused();
    }
  }
  await page.getByLabel("최소 로그 수준").selectOption("WARNING");
  await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(3);
  await page.getByLabel("로그 검색").fill("9f3a91c2-36bc-40ad-818f-2cd003be5a69");
  const direct = page.getByRole("button", { name: "요청 번호로 타임라인 열기" });
  expect(await direct.evaluate(fits)).toBeTruthy();
  await direct.click();
  expect(await dialog.getByRole("button", { name: "다시 조회" }).evaluate(fits)).toBeTruthy();
});

for (const width of [320, 360, 390, 1280]) {
  test(`로그 화면의 글자는 12px 이상이고 옆으로 넘치지 않는다 — ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    for (const example of ["", "&example=long-counts"]) {
      await page.goto("/ops-dashboard?view=logs" + example);
      const rows = page.locator('[data-slot="ops-log-row"]');
      await expect(rows).toHaveCount(9);
      await page.evaluate(() => document.fonts.ready);
      // 다른 날의 기록에는 날짜가 시각 앞에 붙는다.
      await rows.first().locator("time").evaluate((time) => time.prepend(Object.assign(document.createElement("small"), { textContent: "12-13 " })));
      const check = () => page.locator('[data-slot="ops-log-console"]').evaluate((root) => {
        const shown = [...root.querySelectorAll<HTMLElement>("*")].filter((element) => element.checkVisibility() && element.getBoundingClientRect().width > 1);
        const name = (element: Element) => `${element.tagName.toLowerCase()} ${element.textContent?.trim().slice(0, 30)}`;
        return {
          small: shown.filter((element) => [...element.childNodes].some((node) => node.nodeType === 3 && node.textContent?.trim()) && Number.parseFloat(getComputedStyle(element).fontSize) < 12).map(name),
          outside: shown.filter((element) => !element.closest("pre") && element.getBoundingClientRect().right > innerWidth + 0.5).map(name),
          overlap: [...root.querySelectorAll('[data-slot="ops-log-row"]')].filter((row) => {
            const boxes = [...row.querySelectorAll(".level, time, code")].map((part) => part.getBoundingClientRect()).filter((box) => box.width);
            return boxes.some((one, index) => boxes.slice(index + 1).some((other) => one.left < other.right - 0.5 && other.left < one.right - 0.5 && one.top < other.bottom - 0.5 && other.top < one.bottom - 0.5));
          }).map(name),
          page: document.documentElement.scrollWidth <= innerWidth,
        };
      });
      expect(await check(), "목록").toEqual({ small: [], outside: [], overlap: [], page: true });
      await rows.nth(1).click();
      await expect(page.getByText("로그 상세 JSON")).toBeVisible();
      expect(await check(), "상세").toEqual({ small: [], outside: [], overlap: [], page: true });
    }
  });
}

test("BackDismissRoot가 없는 앱에서도 뒤로 가기가 로그 상세만 닫는다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await page.goto("/radix-contracts");
  await page.goto("/ops-dashboard?view=logs");
  const row = page.locator('[data-slot="ops-log-row"]').nth(1);
  for (let turn = 0; turn < 2; turn++) {
    await row.click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect.poll(() => page.evaluate(() => history.state?.ktBack?.above)).toBe(1);
    await page.goBack();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page).toHaveURL(/view=logs/);
  }
  await page.goBack();
  await expect(page).toHaveURL(/radix-contracts/);
});

for (const example of ["no-counts", "long-counts"]) {
  test(`로그 원천과 검색 입력의 클릭 영역과 집계 표시 · ${example}`, async ({ page }) => {
    await page.goto("/ops-dashboard?view=logs&example=" + example);
    const sources = page.getByRole("group", { name: "로그 원천" });
    const buttons = sources.getByRole("button");
    const search = page.getByRole("textbox", { name: "로그 검색" });
    await expect(page.locator('[data-slot="ops-log-row"]').first()).toBeVisible();
    const badges = sources.locator("span");
    if (example === "long-counts") {
      await expect(badges).toHaveText(["9,007,199,254,740,988", ...Array(4).fill("2,251,799,813,685,247")]);
    } else {
      await expect(badges).toHaveCount(0);
    }
    for (const width of [320, 390, 414, 768, 1440]) {
      await page.setViewportSize({ width, height: 850 });
      await page.evaluate(() => document.fonts.ready);
      await expectLogControls(page);
      const fits = (element: Element) => element.scrollWidth <= element.clientWidth + 1 &&
        element.scrollHeight <= element.clientHeight + 1;
      expect(await sources.evaluate(fits)).toBe(true);
      for (const badge of await badges.all()) {
        await expect(badge).toBeVisible();
        expect(await badge.evaluate(fits)).toBe(true);
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      const run = sources.getByRole("button", { name: /^실행/ });
      await run.click({ position: { x: 3, y: 12 } });
      await expect(run).toHaveAttribute("aria-pressed", "true");
      await search.click({ position: { x: 12, y: 3 } });
      await expect(search).toBeFocused();
      await buttons.first().click();
      await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(9);
    }
  });
}

test.describe("로그 검색 중 터치 위치", () => {
  test.use({ hasTouch: true });

  for (const example of ["no-counts", "default", "long-counts"]) {
    test(`집계 전환 중에도 같은 좌표로 검색한다 · ${example}`, async ({ page }) => {
      const now = new Date("2026-12-14T01:42:00Z");
      await page.clock.install({ time: now });
      await page.goto("/ops-dashboard?view=logs&example=" + example);
      const input = page.getByRole("textbox", { name: "로그 검색" });
      const sources = page.getByRole("group", { name: "로그 원천" });
      const list = page.getByRole("region", { name: "로그 목록" });
      await expect(list).toHaveAttribute("aria-busy", "false");
      await page.evaluate(() => document.fonts.ready);
      await page.clock.pauseAt(new Date(now.getTime() + 60_000));

      const views = [320, 390, 414, 768, 1440].map(width => ({ width, scrollY: 0 }));
      views.push({ width: 390, scrollY: 100 });
      for (const { width, scrollY } of views) {
        await page.setViewportSize({ width, height: 850 });
        await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(9);
        const stable = await captureLogSearchPosition(page, scrollY);
        const total = sources.getByRole("button").first().locator("span");
        if (example === "default") await expect(total).toHaveText("9");
        const tap = async () => {
          await stable();
          await expect(sources.getByRole("button").first()).toHaveAttribute("aria-pressed", "true");
        };
        if (example === "no-counts") {
          const group = (await sources.boundingBox())!;
          const button = (await sources.getByRole("button").first().boundingBox())!;
          expect(group.height).toBeLessThanOrEqual(button.height + 1);
        }
        await input.fill("주소");
        await expect(list).toHaveAttribute("aria-busy", "true");
        await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(0);
        await tap();
        if (example === "long-counts") {
          await page.clock.runFor(300);
          await expect(list).toHaveAttribute("aria-busy", "true");
          await expect(sources.locator("span")).toHaveCount(0);
          await tap();
        }
        await page.clock.runFor(500);
        await expect(list).toHaveAttribute("aria-busy", "false");
        if (example === "long-counts") await expect(total).toHaveText("4,938,271,560");
        if (example === "default") await expect(total).toHaveText("4");
        if (example === "no-counts") await expect(sources.locator("span")).toHaveCount(0);
        await tap();
        await input.fill("");
        await page.clock.runFor(10);
        await expect(list).toHaveAttribute("aria-busy", "false");
        await tap();

        if (scrollY) {
          await input.fill("주소");
          await page.clock.runFor(500);
          await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(4);
          await page.getByRole("button", { name: "필터 초기화" }).tap();
          await expect(input).toHaveValue("");
          await expect(list).toHaveAttribute("aria-busy", "true");
          await tap();
          await page.clock.runFor(10);
          await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(9);
          await tap();
        }
      }
    });
  }
});

test.describe("관리자 셸 단언", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("슬롯과 별도 버튼 이름, 숨김과 제거, 포커스 대상을 구분한다", async ({ page }) => {
    await page.setContent([
      '<aside data-slot="admin-shell-rail" hidden></aside>',
      '<button>탐색 열기</button><main tabindex="-1">본문</main>',
      '<div role="dialog" style="position:fixed; left:0; width:280px">탐색</div>',
    ].join(""));
    const button = page.getByRole("button", { name: "탐색 열기" });
    const drawer = page.locator('[role="dialog"]');
    await expectAdminDrawerLeft(drawer);
    await expect(expectAdminDrawerLeft(drawer, 279)).rejects.toThrow(/좌측 메뉴 너비/);
    await drawer.evaluate(el => el.setAttribute("hidden", ""));
    await button.focus();
    await expectAdminDrawerClosed(drawer, "hidden", button);
    await expect(drawer).toHaveCount(1);
    const { rail } = await expectAdminShellNavigation(page, "mobile", button);
    await drawer.evaluate(el => el.remove());
    const main = page.getByRole("main");
    await main.focus();
    await expectAdminDrawerClosed(drawer, "absent", main);
    await button.evaluate(el => el.setAttribute("hidden", ""));
    await rail.evaluate(el => { el.removeAttribute("hidden"); el.textContent = "탐색"; });
    await expectAdminShellNavigation(page, "desktop", button);
  });

  test("상단 바 높이와 가로 넘침 허용값을 경계에서 검사한다", async ({ page }) => {
    await page.setContent('<body style="margin:0"><header style="height:56px;width:391px"></header></body>');
    const header = page.locator("header");
    expect((await expectAdminShellHeader(header)).height).toBe(56);
    await header.evaluate(el => { el.style.height = "57px"; });
    await expect(expectAdminShellHeader(header)).rejects.toThrow(/상단 바 높이/);
    await expect(expectAdminShellWidth(page)).rejects.toThrow(/문서 너비/);
    await expectAdminShellWidth(page, { width: "clientWidth", tolerance: 1 });
    await expectAdminShellWidth(page, { width: 391 });
    await expect(expectAdminShellWidth(page, { width: 389, tolerance: 1 })).rejects.toThrow(/문서 너비/);
  });
});

test("로그를 불러오지 못하면 문구, 요청 번호, 단추가 모두 가운데에 있다", async ({ page }) => {
  await page.goto("/ops-dashboard?view=logs&example=failed");
  const empty = page.locator('[data-slot="ops-log-console"] .empty').filter({ has: page.getByRole("button", { name: "다시 조회" }) });
  await expect(empty.getByRole("button", { name: "다시 조회" })).toBeVisible();
  for (const width of [320, 390, 1440]) for (const size of ["100%", "200%"]) {
    await page.setViewportSize({ width, height: 850 });
    await page.addStyleTag({ content: `:root { font-size: ${size}; }` });
    const rows = await empty.evaluate((root) => {
      const { left, width: whole } = root.getBoundingClientRect(), middle = left + whole / 2;
      const text = document.createRange();
      text.selectNodeContents(root.querySelector('[data-slot="error-text"]')!.firstChild!);
      const parts = [text, root.querySelector("code")!, root.querySelector(":scope > button")!].map((part) => part.getBoundingClientRect());
      return parts.map((box) => ({ off: Math.abs(box.left + box.width / 2 - middle), inside: box.left >= left - 1 && box.right <= left + whole + 1 }));
    });
    // 넓으면 번호는 이름표와 한 줄이라 줄 전체의 가운데를 맞춘다.
    for (const [index, row] of rows.entries()) {
      expect(row.inside, `${width}px ${size} ${index}`).toBe(true);
      if (index !== 1) expect(row.off, `${width}px ${size} ${index}`).toBeLessThanOrEqual(2);
    }
  }
});
