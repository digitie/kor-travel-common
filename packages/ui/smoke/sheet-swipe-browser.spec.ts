// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type ElementHandle, type Page } from "@playwright/test";

// 시트를 손가락으로 민다. Chromium은 진짜 터치 입력(CDP)이라 브라우저의 스크롤까지 본다.
// Playwright의 WebKit은 밀기를 보낼 수 없어 터치 이벤트를 만들어 보낸다. 훅의 판단만 보고 스크롤은 보지 못한다.
test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });

const sheet = (page: Page) => page.getByTestId("sheet");
const body = (page: Page) => page.getByTestId("body");
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const pageTop = (page: Page) => page.evaluate(() => Math.round(window.scrollY));
const top = (page: Page) => body(page).evaluate(el => Math.round(el.scrollTop));

type Point = { x: number; y: number };
async function finger(page: Page, browserName: string) {
  let at: Point = { x: 0, y: 0 };
  let send: (type: "touchStart" | "touchMove" | "touchEnd", point?: Point) => Promise<unknown>;
  if (browserName === "chromium") {
    const session = await page.context().newCDPSession(page);
    send = (type, point) => session.send("Input.dispatchTouchEvent", { type, touchPoints: point ? [point] : [] });
  } else {
    // 터치 이벤트는 처음 닿은 요소에 계속 전달된다. 그 요소가 화면에서 빠져도 같다.
    let touched: ElementHandle | null = null;
    send = async (type, point) => {
      const spot = point ?? at;
      if (type === "touchStart") touched = (await page.evaluateHandle(({ x, y }) => document.elementFromPoint(x, y), spot)).asElement();
      if (!touched) throw new Error(`(${spot.x}, ${spot.y})에 닿을 요소가 없습니다.`);
      const touch = [{ identifier: 1, clientX: spot.x, clientY: spot.y }];
      const live = point ? touch : [];
      await touched.dispatchEvent(type.toLowerCase(), { touches: live, targetTouches: live, changedTouches: touch });
    };
  }
  const down = (point: Point) => { at = point; return send("touchStart", at); };
  const move = async (to: Point, steps = 10) => {
    const from = at;
    for (let i = 1; i <= steps; i += 1) {
      at = { x: from.x + ((to.x - from.x) * i) / steps, y: from.y + ((to.y - from.y) * i) / steps };
      await send("touchMove", at);
      await page.waitForTimeout(16);
    }
  };
  const up = () => send("touchEnd");
  const swipe = async (from: Point, dx: number, dy: number, hold = 0) => { await down(from); await move({ x: from.x + dx, y: from.y + dy }); if (hold) await page.waitForTimeout(hold); await up(); };
  return { down, move, up, swipe };
}
async function middle(page: Page, id: string): Promise<Point> {
  const box = (await page.getByTestId(id).first().boundingBox())!;
  return { x: box.x + Math.min(box.width / 2, 120), y: box.y + Math.min(box.height / 2, 200) };
}
/** 시트가 다 움직여 멈춘 높이. */
async function height(page: Page) {
  let last = -1;
  await expect.poll(async () => { const now = Math.round((await sheet(page).boundingBox())?.height ?? 0); const still = now === last; last = now; return still; }).toBe(true);
  return last;
}
/** 시트가 다 올라올 때까지 기다린다. 올라오기 전에 재면 WebKit은 다 올라온 자리를 주고, 손가락은 시트가 아니라 뒤 페이지에 닿는다. */
async function risen(page: Page) {
  await expect(sheet(page)).toBeVisible();
  await sheet(page).evaluate(async el => {
    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
    await Promise.all(el.getAnimations().map(move => move.finished.catch(() => {})));
  });
}
async function open(page: Page, name: string) {
  await page.goto("/sheet-swipe-contracts");
  await button(page, name).click();
  await risen(page);
  return height(page);
}

for (const name of ["펼치는 시트", "상세 틀"]) {
  test.describe(name, () => {
    test("위로 밀면 펼치고, 펼친 채 아래로 한 번 밀면 닫는다", async ({ page, browserName }) => {
      const half = await open(page, name);
      const touch = await finger(page, browserName);
      await touch.swipe(await middle(page, "head"), 0, -200);
      await expect(button(page, name === "상세 틀" ? "상세 줄이기" : "목록 줄이기")).toBeVisible();
      expect(await height(page)).toBeGreaterThan(half + 200);
      await touch.swipe(await middle(page, "head"), 0, 320);
      await expect(sheet(page)).toHaveCount(0);
    });

    test("조금 밀면 제자리로 돌아오고 적어 둔 값이 남지 않는다", async ({ page, browserName }) => {
      const half = await open(page, name);
      const touch = await finger(page, browserName);
      for (const dy of [30, -30]) {
        await touch.swipe(await middle(page, "head"), 0, dy, 200);
        await expect.poll(() => sheet(page).evaluate(el => ["transform", "height", "transition-duration"].map(key => (el as HTMLElement).style.getPropertyValue(key)).join(""))).toBe("");
        expect(await height(page)).toBe(half);
      }
    });

    test("내용은 맨 위에 있을 때만 아래로 밀어 닫는다", async ({ page, browserName }) => {
      await open(page, name);
      const touch = await finger(page, browserName);
      await body(page).evaluate(el => { el.scrollTop = 400; });
      await touch.swipe(await middle(page, "body"), 0, 150, 200);
      await expect(sheet(page)).toBeVisible();
      await body(page).evaluate(el => { el.scrollTop = 0; });
      await touch.swipe(await middle(page, "body"), 0, 200);
      await expect(sheet(page)).toHaveCount(0);
    });
  });
}

test("위로 길게 밀면 다 펼친 뒤 남은 만큼 내용이 스크롤된다", async ({ page, browserName }) => {
  const half = await open(page, "펼치는 시트");
  const touch = await finger(page, browserName);
  const from = await middle(page, "body");
  const room = 844 - 64 - half;
  await touch.down(from);
  await touch.move({ x: from.x, y: from.y - room - 60 }, 20);
  await touch.up();
  expect(await height(page)).toBe(844 - 64);
  expect(Math.abs(await top(page) - 60)).toBeLessThanOrEqual(2);
});

test("스크롤한 내용 위에서 위로 밀어도 보던 자리를 잃지 않는다", async ({ page, browserName }) => {
  const half = await open(page, "펼치는 시트");
  const touch = await finger(page, browserName);
  await body(page).evaluate(el => { el.scrollTop = 150; });
  await touch.swipe(await middle(page, "body"), 0, -30, 200);
  expect(await height(page)).toBe(half);
  expect(await top(page)).toBe(150);
  await touch.swipe(await middle(page, "body"), 0, -120, 200);
  await expect(button(page, "목록 줄이기")).toBeVisible();
  await height(page);
  expect(await top(page)).toBe(150);
});

test("닫기만 하는 시트는 위로 밀어도 높이가 그대로고 아래로 밀면 닫힌다", async ({ page, browserName }) => {
  const half = await open(page, "닫기만 하는 시트");
  const touch = await finger(page, browserName);
  await touch.swipe(await middle(page, "body"), 0, -150, 200);
  expect(await height(page)).toBe(half);
  if (browserName === "chromium") expect(await top(page)).toBeGreaterThan(80); // 브라우저가 내용을 스크롤한다.
  await body(page).evaluate(el => { el.scrollTop = 0; });
  await touch.swipe(await middle(page, "head"), 0, 200);
  await expect(sheet(page)).toHaveCount(0);
});

test("앱이 뺀 손잡이, 가로로 미는 줄, 입력 칸, 열린 작은 창에서는 밀지 않는다", async ({ page, browserName }) => {
  await open(page, "펼치는 시트");
  const touch = await finger(page, browserName);
  await touch.swipe(await middle(page, "row-handle"), 0, 200);
  await touch.swipe(await middle(page, "chips"), -90, 20);
  await expect(sheet(page)).toBeVisible();
  if (browserName === "chromium") expect(await page.getByTestId("chips").evaluate(el => el.scrollLeft)).toBeGreaterThan(30);
  await page.getByLabel("메모").focus();
  await touch.swipe(await middle(page, "head"), 0, 200);
  await expect(sheet(page)).toBeVisible();
  await page.getByLabel("메모").blur();
  await button(page, "더 보기").click();
  await touch.swipe(await middle(page, "head"), 0, 200);
  await expect(sheet(page)).toBeVisible();
  await button(page, "더 보기").click();
  await touch.swipe(await middle(page, "head"), 0, 200);
  await expect(sheet(page)).toHaveCount(0); // 막던 것이 없어지면 같은 손짓으로 닫힌다.
});

test("단추와 키보드로도 펼치고 닫는다", async ({ page }) => {
  const half = await open(page, "펼치는 시트");
  await button(page, "목록 펼치기").focus();
  await page.keyboard.press("Enter");
  expect(await height(page)).toBeGreaterThan(half + 200);
  await button(page, "닫기").focus();
  await page.keyboard.press("Enter");
  await expect(sheet(page)).toHaveCount(0);
});

test("움직임 줄이기에서는 놓자마자 닫힌다", async ({ page, browserName }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page, "펼치는 시트");
  await sheet(page).evaluate(el => { const seen: string[] = []; (window as unknown as { seen: string[] }).seen = seen; new MutationObserver(() => seen.push((el as HTMLElement).style.transitionDuration)).observe(el, { attributes: true, attributeFilter: ["style"] }); });
  const touch = await finger(page, browserName);
  await touch.swipe(await middle(page, "head"), 0, 200);
  await expect(sheet(page)).toHaveCount(0);
  const seen = await page.evaluate(() => (window as unknown as { seen: string[] }).seen);
  expect(seen.length).toBeGreaterThan(0);
  expect(seen.filter(value => value && parseFloat(value) !== 0)).toEqual([]);
});

test("시트를 아래로 밀어도 뒤 페이지가 움직이지 않는다", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "만든 터치 이벤트로는 브라우저의 스크롤이 일어나지 않는다. 아이폰에서 확인한다.");
  const pull = async (name: string) => {
    await open(page, name);
    await page.evaluate(() => window.scrollTo(0, 100));
    await (await finger(page, browserName)).swipe(await middle(page, "head"), 0, 90, 200);
    return pageTop(page);
  };
  expect(await pull("밀기를 끈 시트")).toBeLessThan(100); // 훅이 없으면 페이지가 끌려 온다. 당겨서 새로고침도 이때 걸린다.
  expect(await pull("펼치는 시트")).toBe(100);
  expect(await pull("상세 틀")).toBe(100);
});

test("통째로 스크롤되는 낮은 화면의 상세는 맨 위에서만 아래로 밀어 닫는다", async ({ page, browserName }) => {
  await page.setViewportSize({ width: 390, height: 300 });
  await page.goto("/sheet-swipe-contracts/map");
  await button(page, "상세 열기").click();
  await risen(page);
  expect((await sheet(page).boundingBox())?.y).toBe(0);
  const scrolled = () => sheet(page).evaluate(el => Math.round(el.scrollTop));
  const touch = await finger(page, browserName);
  const from = { x: 120, y: 160 };
  // 펼치기 전의 첫 밀기도 상세를 스크롤한다.
  await touch.swipe(from, 0, -100, 200);
  expect(await scrolled()).toBeGreaterThan(60);
  await height(page);
  await sheet(page).evaluate(el => { el.scrollTop = 300; });
  await touch.swipe(from, 0, 100, 200);
  await page.waitForTimeout(400);
  await expect(sheet(page)).toBeVisible();
  if (browserName === "chromium") expect(await scrolled()).toBeLessThan(240);
  await sheet(page).evaluate(el => { el.scrollTop = 0; });
  await touch.swipe(from, 0, 130);
  await expect(sheet(page)).toHaveCount(0);
});

test("통째로 스크롤되는 낮은 화면에서 끝까지 내려도 이름과 닫기가 위에 남는다", async ({ page }) => {
  for (const [width, tall] of [[390, 300], [320, 256]] as const) for (const query of ["", "?labeled&long"]) {
    await page.setViewportSize({ width, height: tall });
    await page.goto(`/sheet-swipe-contracts/map${query}`);
    await button(page, "상세 열기").click();
    await risen(page);
    await sheet(page).evaluate(el => { el.scrollTop = el.scrollHeight; });
    const name = `${width}x${tall} ${query}`;
    const close = (await button(page, "닫기").boundingBox())!, last = (await page.getByText("장소 30").boundingBox())!, head = (await page.getByTestId("head").boundingBox())!;
    expect(close.y, name).toBeGreaterThanOrEqual(0);
    expect(close.y + close.height, name).toBeLessThanOrEqual(tall);
    expect(last.y, `${name} 본문`).toBeGreaterThanOrEqual(head.y + head.height);
    expect(head.height, `${name} 이름`).toBeLessThanOrEqual(tall / 2);
    await button(page, "닫기").click();
    await expect(sheet(page)).toHaveCount(0);
  }
  // 긴 이름을 펼치고 글자를 키워도 본문이 남는다.
  await page.setViewportSize({ width: 320, height: 300 });
  for (const size of [100, 150, 200]) {
    await page.goto("/sheet-swipe-contracts/map?labeled&long");
    await page.addStyleTag({ content: `:root { font-size: ${size}%; }` });
    await button(page, "상세 열기").click();
    await risen(page);
    await page.getByTestId("head").dispatchEvent("dblclick");
    await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
    await sheet(page).evaluate(el => { el.scrollTop = 200; });
    const head = (await page.getByTestId("head").boundingBox())!;
    expect(300 - head.y - head.height, `${size}%`).toBeGreaterThanOrEqual(120);
  }
});

test("스크롤되는 이름과 본문은 키보드로 가서 읽고, 넘치지 않으면 Tab 순서에 없다", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  for (const long of [false, true]) {
    await page.goto(`/sheet-swipe-contracts/map?labeled${long ? "&long" : ""}`);
    await page.addStyleTag({ content: ":root { font-size: 200%; }" });
    await button(page, "상세 열기").click();
    await risen(page);
    const title = page.locator(".kt-detail-sheet-title");
    await expect(title).not.toHaveAttribute("tabindex");
    await page.getByTestId("head").dispatchEvent("dblclick"); // 손짓 없이 펼친다.
    await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
    await height(page);
    const stops: string[] = [];
    for (let i = 0; i < 4; i++) {
      await page.keyboard.press("Tab");
      stops.push(await page.evaluate(() => document.activeElement?.getAttribute("data-slot") ?? ""));
    }
    expect(stops.slice(0, long ? 3 : 2)).toEqual([...(long ? ["detail-sheet-title"] : []), "detail-sheet-close", "detail-sheet-body"]);
    for (const part of long ? [title, body(page)] : [body(page)]) {
      await part.focus();
      await page.keyboard.press("PageDown");
      await expect.poll(() => part.evaluate(el => el.scrollTop)).toBeGreaterThan(0);
    }
  }
});

test("닫기 단추는 손가락이 조금 흔들려도 눌리고, 끌면 시트가 움직인다", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "WebKit에서는 만들어 보낸 터치가 클릭이 되지 않는다.");
  await page.goto("/sheet-swipe-contracts/map?labeled");
  const touch = await finger(page, browserName);
  const close = async () => {
    await button(page, "상세 열기").click();
    await risen(page);
    const box = (await button(page, "닫기").boundingBox())!;
    return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  };
  for (const distance of [0, 9, 12, -10, -12]) {
    await touch.swipe(await close(), 0, distance);
    await expect(sheet(page), `${distance}px`).toHaveCount(0);
  }
  await touch.swipe(await close(), 0, -200);
  await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
});

test("머리의 단추에서 밀어도 한 번에 움직인 거리와 상관없이 닫힌다", async ({ page, browserName }) => {
  const touch = await finger(page, browserName);
  // 15px을 막 넘긴 첫 움직임을 막지 않으면 Chromium이 뒤의 움직임을 넘겨주지 않는다.
  for (const step of [2, 7.6, 14.9, 15, 15.5, 15.9, 20]) {
    await open(page, "펼치는 시트");
    const box = (await page.getByTestId("head").getByRole("button").first().boundingBox())!;
    const from = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
    const steps = Math.ceil(220 / step);
    await touch.down(from);
    await touch.move({ x: from.x, y: from.y + step * steps }, steps);
    await touch.up();
    await expect(sheet(page), `${step}px씩`).toHaveCount(0);
  }
});

test("글자를 적은 닫기 단추는 두 상세에서 모양이 같고, 글자를 키워도 잘리지 않는다", async ({ page }) => {
  const shape = async (path: string, name: string) => {
    await page.goto(path);
    if (path.startsWith("/sheet")) { await button(page, "상세 열기").click(); await risen(page); }
    const close = button(page, name);
    await expect(close).toHaveText("닫기");
    const look = await close.evaluate(el => { const { width, height } = el.getBoundingClientRect(); const { font, color, backgroundColor, border, borderRadius, padding } = getComputedStyle(el); return { width, height, font, color, backgroundColor, border, borderRadius, padding }; });
    expect(Math.min(look.width, look.height)).toBeGreaterThanOrEqual(44);
    // 테두리가 상세의 끝에서 잘리지 않는다.
    expect(await close.evaluate(el => el.getBoundingClientRect().top - el.closest('[data-slot="detail-sheet"], [data-slot="map-detail-overlay"]')!.getBoundingClientRect().top)).toBeGreaterThanOrEqual(6);
    await page.addStyleTag({ content: ":root { font-size: 200%; }" });
    expect(await close.evaluate(el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight && el.getBoundingClientRect().right <= innerWidth)).toBe(true);
    return look;
  };
  for (const [width, height] of [[320, 844], [390, 844], [844, 390], [1440, 900]] as const) {
    await page.setViewportSize({ width, height });
    expect(await shape("/sheet-swipe-contracts/map?labeled", "닫기")).toEqual(await shape("/map-workspace?labeled", "상세 닫기"));
  }
});

test.describe("좁은 화면과 큰 글자에서 긴 이름, 닫기, 본문이 함께 보인다", () => {
  const measure = (page: Page, name: string) => button(page, name).evaluate(el => {
    const root = el.closest('[data-slot="detail-sheet"], [data-slot="map-detail-overlay"]')!;
    const [box, body, title, close] = [root, root.querySelector('[data-slot="detail-sheet-body"], [data-slot="map-detail-body"]')!, root.querySelector(".kt-detail-sheet-title, .kt-map-detail-heading")!, el].map(node => node.getBoundingClientRect());
    return { body: Math.min(box.bottom, body.bottom, innerHeight) - Math.max(box.top, body.top), title: title.width, close: Math.min(close.width, close.height), right: close.right };
  });
  for (const [width, tall] of [[320, 640], [360, 740], [390, 844]] as const) for (const size of [100, 150, 200]) test(`${width}px ${size}%`, async ({ page, browserName }) => {
    await page.setViewportSize({ width, height: tall });
    for (const path of ["/sheet-swipe-contracts/map?labeled&long", "/sheet-swipe-contracts/map?labeled&long&back", "/map-workspace?labeled&long"]) {
      const overlay = path.startsWith("/map-workspace"), name = overlay ? "상세 닫기" : "닫기";
      await page.goto(path);
      await page.addStyleTag({ content: `:root { font-size: ${size}%; }` });
      if (!overlay) { await button(page, "상세 열기").click(); await risen(page); }
      const seen = await measure(page, name);
      expect(seen.body, `${path} 본문`).toBeGreaterThanOrEqual(80);
      expect(seen.title, `${path} 이름`).toBeGreaterThanOrEqual(80);
      expect(seen.close, `${path} 닫기`).toBeGreaterThanOrEqual(44);
      expect(seen.right, `${path} 닫기`).toBeLessThanOrEqual(width);
      // 보통 크기에서는 글자가 보이고, 크게 키우면 X만 남는다.
      const word = await button(page, name).evaluate(el => (el as HTMLElement).innerText.trim());
      if (size === 100) expect(word, `${path} 글자`).toBe("닫기");
      if (size === 200) expect(word, `${path} 글자`).toBe("");
      if (overlay) continue;
      // 펼치면 이름을 끝까지 읽을 수 있고 본문도 남는다.
      await (await finger(page, browserName)).swipe(await middle(page, "head"), 0, -200);
      await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
      await height(page);
      const full = await measure(page, name);
      expect(full.body, `${path} 펼친 본문`).toBeGreaterThanOrEqual(150);
      const title = page.locator(".kt-detail-sheet-title");
      const hidden = () => title.evaluate(el => el.scrollHeight - el.clientHeight - el.scrollTop);
      if (await hidden() <= 1 || browserName !== "chromium") continue;
      // 이름만 스크롤되고 시트는 그대로다. 스크롤한 이름을 아래로 끌면 시트가 닫히지 않고 이름이 돌아온다.
      const at = await title.evaluate(el => { const box = el.getBoundingClientRect(); return { x: box.x + box.width / 2, y: box.bottom - 20 }; });
      for (let i = 0; i < 6 && await hidden() > 1; i++) await (await finger(page, browserName)).swipe(at, 0, -150);
      expect(await hidden(), `${path} 이름의 끝`).toBeLessThanOrEqual(1);
      const scrolled = await title.evaluate(el => el.scrollTop);
      const edge = await title.evaluate(el => el.getBoundingClientRect().top);
      for (const y of [at.y - 170, edge + 4, edge + 14]) {
        await title.evaluate((el, to) => { el.scrollTop = to; }, scrolled);
        await (await finger(page, browserName)).swipe({ x: at.x, y }, 0, 160, 300);
        await page.waitForTimeout(400);
        expect(await title.evaluate(el => el.scrollTop), `${path} ${Math.round(y - edge)}px에서 돌아온 이름`).toBeLessThan(scrolled);
        await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
      }
      // 이름이 맨 위로 돌아온 뒤에는 전처럼 한 번에 닫힌다.
      await title.evaluate(el => { el.scrollTop = 0; });
      await (await finger(page, browserName)).swipe({ x: at.x, y: at.y - 170 }, 0, 160);
      await expect(sheet(page)).toHaveCount(0);
    }
  });
});

test("보통 글자에서는 머리글의 여백이 커도 긴 이름을 자르지 않는다", async ({ page }) => {
  for (const [width, tall] of [[360, 740], [390, 844]] as const) {
    await page.setViewportSize({ width, height: tall });
    await page.goto("/sheet-swipe-contracts/map?labeled&long&padded");
    await button(page, "상세 열기").click();
    await risen(page);
    const seen = await sheet(page).evaluate(el => {
      const title = el.querySelector(".kt-detail-sheet-title")!, inner = el.querySelector('[data-slot="detail-sheet-body"]')!;
      return { cut: title.scrollHeight - title.clientHeight, body: Math.min(innerHeight, el.getBoundingClientRect().bottom) - inner.getBoundingClientRect().top };
    });
    expect(seen.cut, `${width}px 이름`).toBeLessThanOrEqual(1);
    expect(seen.body, `${width}px 본문`).toBeGreaterThanOrEqual(80);
  }
});

test("시트의 끌기만 쓸 때 넘치지 않는 이름을 잡아 내리면 시트가 줄어든다", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "브라우저가 손짓을 가져가는지는 진짜 터치 입력으로만 본다.");
  await page.setViewportSize({ width: 320, height: 640 });
  for (const long of [false, true]) {
    await page.goto(`/sheet-swipe-contracts/map?labeled&drag${long ? "&long" : ""}`);
    await page.addStyleTag({ content: ":root { font-size: 200%; }" });
    await button(page, "상세 열기").click();
    await risen(page);
    const title = page.locator(".kt-detail-sheet-title");
    const spot = () => title.evaluate(el => { const box = el.getBoundingClientRect(); return { x: box.x + box.width / 2, y: box.y + 20 }; });
    await (await finger(page, browserName)).swipe(await spot(), 0, -200);
    await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
    await height(page);
    if (long) {
      // 넘치는 이름은 끝까지 읽을 수 있고, 읽는 동안 시트는 그대로다.
      await expect(title).toHaveAttribute("data-scrolls");
      const from = await spot();
      await (await finger(page, browserName)).swipe({ x: from.x, y: from.y + 200 }, 0, -180, 300);
      expect(await title.evaluate(el => el.scrollTop)).toBeGreaterThan(0);
      await expect(sheet(page)).toHaveAttribute("data-expanded", "true");
    } else {
      await expect(title).not.toHaveAttribute("data-scrolls");
      await (await finger(page, browserName)).swipe(await spot(), 0, 160, 200);
      await expect(sheet(page)).toHaveAttribute("data-expanded", "false");
    }
  }
});

test("체크박스를 누른 뒤에도 시트를 민다", async ({ page, browserName }) => {
  await open(page, "펼치는 시트");
  const touch = await finger(page, browserName);
  await page.getByLabel("골라 보기").click();
  await page.getByLabel("골라 보기").focus();
  await touch.swipe(await middle(page, "head"), 0, 200);
  await expect(sheet(page)).toHaveCount(0);
});

test.describe("미는 도중 화면이 바뀐다", () => {
  /** 손을 뗀 뒤 시트가 밀린 자리에 멈추거나 훅이 적은 값이 남지 않는다. */
  async function settled(page: Page, expected: number) {
    await expect.soft.poll(async () => { const { left, full } = await sheet(page).evaluate(el => ({ left: ["transform", "height", "transition-duration"].filter(name => (el as HTMLElement).style.getPropertyValue(name)), full: Math.round(el.getBoundingClientRect().height) })); return [left.join(), full]; }).toEqual(["", expected]);
    const box = (await sheet(page).boundingBox())!;
    expect.soft(Math.round(box.y + box.height)).toBe(page.viewportSize()!.height);
  }
  async function closes(page: Page, act: (page: Page) => Promise<unknown>) {
    await act(page);
    await page.waitForTimeout(300);
    expect.soft(await page.evaluate(() => document.documentElement.dataset.refused), "닫기를 거절한 까닭").toBeUndefined();
    await expect(sheet(page)).toHaveCount(0);
  }
  const leave = { Escape: (page: Page) => page.keyboard.press("Escape"), "뒤로 가기": (page: Page) => page.goBack() };
  for (const [by, act] of Object.entries(leave)) {
    test(`처음 닿은 줄이 사라져도 손을 떼면 제자리로 가고 ${by}로 닫힌다`, async ({ page, browserName }) => {
      const half = await open(page, "상세 틀");
      const touch = await finger(page, browserName);
      const from = await middle(page, "body");
      await touch.down(from);
      await touch.move({ x: from.x, y: from.y + 30 });
      await page.getByRole("button", { name: "내용 바꾸기" }).evaluate((el: HTMLElement) => el.click());
      await touch.move({ x: from.x, y: from.y + 50 });
      await page.waitForTimeout(150);
      await touch.up();
      await settled(page, half);
      await closes(page, act);
    });

    test(`가로로 돌려 손짓이 꺼져도 손을 떼면 ${by}로 닫힌다`, async ({ page, browserName }) => {
      await open(page, "상세 틀");
      const touch = await finger(page, browserName);
      const from = await middle(page, "body");
      await touch.down(from);
      await touch.move({ x: from.x, y: from.y + 40 });
      await page.setViewportSize({ width: 844, height: 390 });
      await page.waitForTimeout(150);
      await touch.up();
      await settled(page, await height(page));
      await closes(page, act);
    });
  }

  test("처음 닿은 줄이 사라진 뒤에도 아래로 끝까지 밀면 닫힌다", async ({ page, browserName }) => {
    await open(page, "상세 틀");
    const touch = await finger(page, browserName);
    const from = await middle(page, "body");
    await touch.down(from);
    await touch.move({ x: from.x, y: from.y + 30 });
    await page.getByRole("button", { name: "내용 바꾸기" }).evaluate((el: HTMLElement) => el.click());
    await touch.move({ x: from.x, y: from.y + 170 });
    await touch.up();
    await expect(sheet(page)).toHaveCount(0);
  });
});
