// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const sheet = (page: Page) => page.locator('[data-slot="detail-sheet"]');

// Chromium은 window의 capture 등록을 앞세우지 않고 등록한 순서대로 부른다. 루트가 없거나 링크로 옮긴 뒤 연결되면 라우터가 popstate를 먼저 받는다.
for (const { name, path, previous, late, rooted } of [
  { name: "루트 있음", path: "/back-dismiss-contracts", previous: "/radix-contracts", late: false, rooted: true },
  { name: "루트 없음", path: "/back-dismiss-rootless", previous: "/radix-contracts", late: false, rooted: false },
  { name: "루트가 늦게 연결", path: "/back-dismiss-contracts", previous: "/back-dismiss-rootless/start", late: true, rooted: false },
]) test.describe(name, () => {
  /** 이전 페이지를 하나 두고 지도 화면으로 간다. */
  async function enter(page: Page) {
    await page.goto(previous);
    if (late) await page.getByRole("link", { name: "지도로" }).click();
    else await page.goto(path);
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
  }
  async function open(page: Page) {
    await enter(page);
    await button(page, "첫 장소").click();
    await expect(sheet(page)).toBeVisible();
    // 지도에서 고르면 초점이 상세로 온다.
    await expect(sheet(page)).toBeFocused();
  }
  /** 등장 효과와 높이 변화가 끝날 때까지 기다린다. */
  async function expectStill(page: Page) {
    await sheet(page).evaluate(node => Promise.all(node.getAnimations().map(animation => animation.finished)));
  }
  /** 문서를 새로 읽은 뒤에는 스크립트가 준비돼야 닫힌 창의 기록을 건너뛴다. 그전의 뒤로 가기는 그 기록에서 멈춘다. */
  const expectSettled = (page: Page) => expectSettledAt(page, 0);
  /**
   * 열린 단계의 수와 방문 기록의 수가 같아질 때까지 기다린다. 라우터가 popstate를 먼저 받는 화면은 닫힌 창의 기록을
   * 다음 이동까지 남겨 두므로 모자라지 않는지만 본다.
   */
  async function expectSettledAt(page: Page, count: number) {
    const above = () => page.evaluate(() => history.state?.ktBack?.above ?? 0);
    if (rooted || page.context().browser()!.browserType().name() !== "chromium") await expect.poll(above).toBe(count);
    else await expect.poll(above).toBeGreaterThanOrEqual(count);
  }
  /** 열린 창이 없고 뒤로 한 번이면 이전 페이지다. */
  async function expectNoTrace(page: Page) {
    await expect(sheet(page)).toHaveCount(0);
    await expect(page).toHaveURL(new RegExp(`${path}(\\?|$)`));
    // Playwright의 goBack은 한 칸 뒤가 아니라 미리 읽은 자리로 가므로 정리하는 이동과 겹치면 하나로 합쳐진다.
    await expectSettled(page);
    await page.goBack();
    await expect(page).toHaveURL(new RegExp(previous));
  }

  for (const { name, viewport, docked } of [
    { name: "좁은 화면", viewport: { width: 390, height: 844 }, docked: false },
    { name: "넓은 화면", viewport: { width: 1440, height: 900 }, docked: true },
  ]) {
    test.describe(name, () => {
      test.use({ viewport });

      test("뒤로 가기가 한 단계씩 닫고 스크롤을 유지한다", async ({ page }) => {
        const errors: string[] = [];
        page.on("pageerror", error => errors.push(error.message));
        await open(page);
        await expect(sheet(page)).toHaveAttribute("data-docked", String(docked));
        if (!docked) {
          await button(page, "상세 크게 보기").click();
          await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
        }
        await button(page, "날씨 보기").click();
        await page.evaluate(() => window.scrollTo(0, 400));
        await page.goBack();
        await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeVisible();
        if (!docked) {
          await page.goBack();
          await expect(sheet(page)).toHaveAttribute("data-expanded", "false");
        }
        await page.goBack();
        await expect(sheet(page)).toHaveCount(0);
        expect(await page.evaluate(() => window.scrollY)).toBe(400);
        await expectNoTrace(page);
        expect(errors).toEqual([]);
      });

      test("닫기 버튼과 Escape 뒤에도 기록이 남지 않고 연 곳으로 초점이 돌아간다", async ({ page }) => {
        await open(page);
        await page.goBack();
        await expect(sheet(page)).toHaveCount(0);
        // Safari는 마우스로 누른 버튼에 초점을 주지 않으므로 키보드로 연다.
        await button(page, "첫 장소").press("Enter");
        await expect(sheet(page)).toBeFocused();
        await button(page, "날씨 보기").click();
        await page.keyboard.press("Escape");
        await expect(page.getByRole("dialog", { name: "첫 장소" })).toBeVisible();
        await page.keyboard.press("Escape");
        await expect(sheet(page)).toHaveCount(0);
        await expect(button(page, "첫 장소")).toBeFocused();
        await button(page, "둘째 장소").press("Enter");
        await page.evaluate(() => window.scrollTo(0, 300));
        await page.getByRole("button", { name: "닫기", exact: true }).click();
        await expect(sheet(page)).toHaveCount(0);
        await expect(button(page, "둘째 장소")).toBeFocused();
        await expectNoTrace(page);
      });

      test("지도를 막지 않고 다른 장소를 누르면 내용만 바뀐다", async ({ page }) => {
        await open(page);
        await page.getByRole("button", { name: /^지도 \d/ }).click();
        await expect(page.getByRole("button", { name: "지도 1" })).toBeVisible();
        await button(page, "둘째 장소").click();
        await expect(page.getByRole("dialog", { name: "둘째 장소" })).toBeFocused();
        const search = page.getByRole("textbox", { name: "지도 검색" });
        await search.focus();
        await page.keyboard.press("Escape");
        await expect(sheet(page)).toBeVisible();
        await page.goBack();
        await expectNoTrace(page);
      });
    });
  }

  for (const close of ["닫기", "Escape"]) test(`내용 교체로 내부 버튼이 사라져도 ${close} 후 처음 연 곳으로 돌아간다`, async ({ page }) => {
    await enter(page);
    const opener = button(page, "첫 장소");
    await opener.press("Enter");
    const change = button(page, "상세에서 바꾸기");
    await change.press("Enter");
    await expect(change).toHaveCount(0);
    await expect(page.getByRole("dialog", { name: "둘째 장소" })).toBeFocused();
    if (close === "Escape") await page.keyboard.press("Escape");
    else await button(page, "닫기").click();
    await expect(opener).toBeFocused();
    await expectNoTrace(page);
  });

  test("빠르게 두 번 눌러도 두 단계만 닫는다", async ({ page, browserName }) => {
    await open(page);
    await button(page, "날씨 보기").click();
    // WebKit은 같은 차례에 부른 back()을 하나로 합치므로 짧은 간격을 둔다.
    await page.evaluate(gap => { history.back(); if (gap) setTimeout(() => history.back(), gap); else history.back(); }, browserName === "webkit" ? 30 : 0);
    await expectNoTrace(page);
  });

  for (const gap of [0, 10, 20, 30, 100]) test(`닫고 ${gap}ms 뒤에 누른 뒤로 가기는 이전 페이지로 간다`, async ({ page }) => {
    await open(page);
    await expectSettledAt(page, 1);
    await page.evaluate(wait => {
      document.querySelector<HTMLElement>('[data-slot="detail-sheet-close"]')!.click();
      setTimeout(() => history.back(), wait);
    }, gap);
    await expect(page).toHaveURL(new RegExp(previous));
  });

  test("일정 패널을 접고 펴도 상세는 그 옆에 붙고 스크롤과 초점을 지킨다", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await open(page);
    const left = async () => (await sheet(page).boundingBox())!.x - (await page.getByTestId("map").boundingBox())!.x;
    expect(await left()).toBe(0);
    await expect(page.getByTestId("covered")).toHaveText("360");
    const memo = page.getByRole("textbox", { name: "메모" });
    // WebKit의 fill은 입력칸까지 스크롤하지 않는다.
    await memo.scrollIntoViewIfNeeded();
    await memo.fill("창가 자리");
    const scroll = () => page.locator('[data-slot="detail-sheet-body"]').evaluate(node => node.scrollTop);
    const before = await scroll();
    expect(before).toBeGreaterThan(0);
    for (const [name, start] of [["일정 펼치기", 240], ["일정 접기", 0]] as const) {
      // 초점을 옮기지 않고 누른다. 앱이 단축키나 화면 폭에 따라 접는 경우와 같다.
      await button(page, name).evaluate((node: HTMLElement) => node.click());
      await expect.poll(left).toBe(start);
      await expect(page.getByTestId("covered")).toHaveText(String(start + 360));
      await expect(memo).toBeFocused();
      await expect(memo).toHaveValue("창가 자리");
      expect(await scroll()).toBe(before);
    }
    await page.goBack();
    await expectNoTrace(page);
  });

  for (const width of [390, 1440]) test(`본문 끝에 초점을 줘도 본문만 스크롤된다(${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await open(page);
    const outside = () => page.evaluate(() => {
      const all = [document.scrollingElement!, ...document.querySelectorAll('[data-testid="map"], [data-slot="detail-sheet"]')];
      return all.map(node => [node.scrollTop, node.scrollHeight - node.clientHeight]);
    });
    await expectStill(page);
    const before = await outside();
    const title = page.getByRole("heading", { name: "첫 장소" });
    const top = (await title.boundingBox())!.y;
    const scroller = page.locator('[data-slot="detail-sheet-body"]');
    for (const target of [page.getByRole("checkbox", { name: "알림 받기" }), page.getByRole("button", { name: /^맨 끝/ })]) {
      await scroller.evaluate(node => { node.scrollTop = 0; });
      await target.evaluate((node: HTMLElement) => node.focus());
      await expect(target).toBeFocused();
      expect(await scroller.evaluate(node => node.scrollTop)).toBeGreaterThan(0);
      expect(await outside()).toEqual(before);
      expect((await title.boundingBox())!.y).toBeCloseTo(top, 0);
    }
  });

  for (const width of [390, 1440]) test(`상세 안의 위치에서 요약 위치로, 그다음 닫힘으로 두 단계를 간다(${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await open(page);
    const spot = async () => {
      await button(page, "예보 위치로").click();
      await expect(page.getByRole("heading", { name: "예보" })).toBeInViewport();
    };
    const summary = async () => {
      await expect(button(page, "닫기")).toBeVisible();
      await expect(button(page, "예보 위치로")).toBeInViewport();
      await expectSettledAt(page, 1);
    };
    await spot();
    await button(page, "요약으로").click();
    await summary();
    await spot();
    await page.keyboard.press("Escape");
    await summary();
    await spot();
    await page.goBack();
    await summary();
    await page.goBack();
    await expectNoTrace(page);
  });

  test("닫자마자 이동해도 취소되지 않고, 돌아온 뒤 뒤로 한 번이면 나간다", async ({ page }) => {
    await open(page);
    await button(page, "닫고 이동").click();
    await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
    await page.waitForTimeout(300);
    await expect(page).toHaveURL(/\/next$/);
    await page.goBack();
    await expectNoTrace(page);
  });

  test("닫으면서 시작한 느린 이동을 기록 정리가 끊지 않는다", async ({ page }) => {
    await open(page);
    await button(page, "닫고 느린 화면으로").click();
    await expect(page.getByRole("heading", { name: "느린 페이지" })).toBeVisible();
    await page.goBack();
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
    await expectNoTrace(page);
  });

  for (let turn = 1; turn <= 4; turn++) test(`닫으면서 옮긴 페이지가 바로 주소를 바꿔도 지도 기록이 남는다(${turn}/4)`, async ({ page }) => {
    await open(page);
    await button(page, "닫고 날짜로 이동").click();
    await expect(page.getByText("1일차")).toBeVisible();
    await page.waitForTimeout(300);
    await expect(page).toHaveURL(/\/next\?day=1$/);
    await page.goBack();
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
    await expectNoTrace(page);
  });

  test("닫으면서 전화 링크를 눌러도 뒤로 한 번이면 나간다", async ({ page, browserName }) => {
    test.skip(browserName === "webkit", "WebKit은 tel: 링크와 같은 문서의 이동이 겹치면 다음 뒤로 가기에 페이지를 한 번 새로 읽는다. 훅이 없는 페이지에서도 같다.");
    await open(page);
    await page.getByRole("link", { name: "닫고 전화" }).click();
    await expect(sheet(page)).toHaveCount(0);
    await page.waitForTimeout(300);
    // 문서를 떠나는 이동이 evaluate를 끊지 않게 값을 돌려준 뒤 누른다.
    await page.evaluate(() => { setTimeout(() => history.back()); });
    await expect(page).toHaveURL(new RegExp(previous));
  });

  for (const wait of [0, 10, 20, 60]) test(`위 창을 닫고 ${wait}ms 뒤에 누른 뒤로 가기는 남은 창만 닫는다`, async ({ page }) => {
    await open(page);
    await button(page, "날씨 보기").click();
    await expectSettledAt(page, 2);
    await page.evaluate(gap => {
      [...document.querySelectorAll("button")].find(node => node.textContent === "상세로")!.click();
      setTimeout(() => history.back(), gap);
    }, wait);
    await page.waitForTimeout(500);
    await expect(page).toHaveURL(new RegExp(`${path}(\\?|$)`));
    await expectNoTrace(page);
  });

  test("다른 사이트에서 왔으면 창을 닫은 뒤 뒤로 한 번에 그 사이트로 돌아간다", async ({ page }) => {
    test.skip(late, "링크로 옮긴 화면의 앞은 늘 같은 사이트다.");
    await page.goto("http://localhost:13010/radix-contracts");
    await page.goto(path);
    await button(page, "첫 장소").click();
    await button(page, "닫기").click();
    await expect(sheet(page)).toHaveCount(0);
    await expectSettled(page);
    await page.goBack();
    await expect(page).toHaveURL(/localhost/);
  });

  test("창을 연 채 링크로 이동하면 돌아올 때 닫힌 창의 기록을 건너뛴다", async ({ page }) => {
    await open(page);
    await page.getByRole("link", { name: "다음 페이지로" }).click();
    await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
    await page.goBack();
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
    await expectSettled(page);
    await page.goForward();
    await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
    await page.goBack();
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
    await expectNoTrace(page);
  });

  for (const name of ["닫고 새 문서로", "닫고 조금 뒤 새 문서로"]) test(`${name} 가도 취소되지 않는다`, async ({ page }) => {
    // 서버가 늦게 답해도 그 사이의 기록 정리가 이동을 끊지 않는다.
    await page.route(/full=1/, async route => { await new Promise(resolve => setTimeout(resolve, 400)); await route.continue(); });
    await open(page);
    await button(page, name).click();
    await expect(page).toHaveURL(/full=1/);
    await page.goBack();
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
    await expectSettled(page);
    await expectNoTrace(page);
  });

  test("새로 고침 뒤 남은 기록이 헛돌지 않는다", async ({ page }) => {
    await open(page);
    await page.reload();
    await expect(page.getByRole("heading", { name: "뒤로 가기 계약" })).toBeVisible();
    await expectSettled(page);
    await expectNoTrace(page);
  });

  test("앞으로 가기는 닫은 창을 다시 열지 않고, 창이 열린 동안 바뀐 주소는 닫아도 유지한다", async ({ page }) => {
    await open(page);
    await button(page, "확대 9").click();
    await expect(page.getByTestId("zoom")).toHaveText("9");
    await page.goBack();
    await expect(sheet(page)).toHaveCount(0);
    await expect(page).toHaveURL(/zoom=9/);
    await page.evaluate(() => history.forward());
    await page.waitForTimeout(300);
    await expect(sheet(page)).toHaveCount(0);
    await expect(page.getByTestId("zoom")).toHaveText("9");
    await expectNoTrace(page);
  });

  for (const gap of [0, 30, 180]) test(`확인 창이 뜨고 ${gap}ms 뒤에 다시 뒤로 가도 쓰던 내용이 남는다`, async ({ page }) => {
    await enter(page);
    await button(page, "입력 창 열기").click();
    const input = page.getByRole("textbox", { name: "이름" });
    await input.fill("부산");
    await expectSettledAt(page, 1);
    // 두 입력 사이에 Playwright로 조회하거나 기록 복귀를 기다리면 연타를 재현할 수 없다.
    await page.evaluate(wait => new Promise<void>(resolve => {
      const observer = new MutationObserver(() => {
        if (!document.querySelector('[role="alertdialog"]')) return;
        observer.disconnect();
        setTimeout(() => {
          history.back();
          resolve();
        }, wait);
      });
      observer.observe(document.body, { childList: true, subtree: true });
      history.back();
    }), gap);
    await expect(page.getByRole("alertdialog")).toHaveCount(0);
    await expect(input).toHaveValue("부산");
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    await expectSettledAt(page, 1);
    await page.goBack();
    await expect(page.getByRole("alertdialog")).toBeVisible();
  });

  test("저장하지 않은 내용은 먼저 묻고, 계속 쓰면 기록이 원래대로다", async ({ page }) => {
    await enter(page);
    await button(page, "입력 창 열기").click();
    await page.getByRole("textbox", { name: "이름" }).fill("부산");
    await page.goBack();
    await expect(page.getByRole("alertdialog")).toBeVisible();
    // 되돌리는 이동과 겹친 뒤로 가기는 브라우저가 버린다. 입력 창의 기록이 돌아올 때까지 기다린다.
    await expectSettledAt(page, 1);
    await page.goBack();
    await expect(page.getByRole("alertdialog")).toHaveCount(0);
    await expect(page.getByRole("textbox", { name: "이름" })).toHaveValue("부산");
    await expectSettledAt(page, 1);
    await page.goBack();
    await button(page, "계속 쓰기").click();
    await expect(page.getByRole("alertdialog")).toHaveCount(0);
    await expectSettledAt(page, 1);
    await page.goBack();
    await button(page, "버리기").click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await page.waitForTimeout(300);
    await expectNoTrace(page);
  });

  test("입력 창을 그린 첫 차례에 배경을 눌러도 닫힌다", async ({ page }) => {
    await enter(page);
    // 마우스 명령을 보내는 동안 Radix의 타이머가 끝나지 않도록 삽입 직후에 누른다.
    await page.evaluate(() => {
      const observer = new MutationObserver(() => {
        const overlay = document.querySelector<HTMLElement>('[data-slot="dialog-overlay"]');
        if (!overlay) return;
        observer.disconnect();
        for (const type of ["pointerdown", "pointerup", "click"]) {
          overlay.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, button: 0 }));
        }
        document.body.dataset.overlayClicked = "yes";
      });
      observer.observe(document.body, { childList: true, subtree: true });
    });
    await button(page, "입력 창 열기").click();
    await expect(page.locator("body")).toHaveAttribute("data-overlay-clicked", "yes");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expectNoTrace(page);
  });

  test("바깥을 눌러 닫아도 기록이 남지 않는다", async ({ page }) => {
    await enter(page);
    await button(page, "입력 창 열기").click();
    // 일반 마우스로도 같은 경로가 동작하는지 확인한다.
    await expect(page.getByRole("textbox", { name: "이름" })).toBeFocused();
    await page.mouse.click(5, 5);
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expectNoTrace(page);
  });

  test.describe("끌기", () => {
    test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
    async function drag(page: Page, distance: number) {
      // 패널이 움직이는 중에 누르면 머리글이 아니라 본문의 이동 버튼이 눌릴 수 있다.
      await expectStill(page);
      const box = (await page.locator('[data-slot="detail-sheet-title"]').boundingBox())!;
      const x = box.x + 20;
      const y = box.y + box.height / 2;
      await page.mouse.move(x, y);
      await page.mouse.down();
      await page.mouse.move(x, y + distance / 2, { steps: 5 });
      await page.mouse.move(x, y + distance, { steps: 5 });
      await page.waitForTimeout(150);
      await page.mouse.up();
    }
    test("한 번에 한 단계만 바뀌고 조금 끌면 그대로다", async ({ page }) => {
      await open(page);
      const height = async () => (await sheet(page).boundingBox())!.height;
      const peek = Math.round(844 * 0.45);
      await expect.poll(height).toBeCloseTo(peek, 0);
      await drag(page, -30);
      await expect.poll(height).toBeCloseTo(peek, 0);
      await drag(page, -200);
      await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
      await expect.poll(height).toBe(844 - 56);
      await drag(page, 400);
      await expect(sheet(page)).toHaveAttribute("data-expanded", "false");
      await expect.poll(height).toBeCloseTo(peek, 0);
      await drag(page, 120);
      await expectNoTrace(page);
    });
  });
});
