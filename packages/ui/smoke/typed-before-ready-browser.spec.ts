// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator, type Page } from "@playwright/test";

/** 스크립트를 붙잡아 둔 채 화면만 연다. 돌려주는 함수를 부르면 스크립트가 와서 React가 붙는다. */
async function early(page: Page, path: string, first: string) {
  let release = () => {};
  const gate = new Promise<void>(done => { release = done; });
  await page.route("**/*.js*", async route => { await gate; await route.continue(); });
  await page.goto(path, { waitUntil: "commit" });
  await expect(page.locator(first)).toBeVisible();
  const errors: string[] = [];
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  page.on("pageerror", error => errors.push(error.message));
  return { errors, async start() { release(); await expect(page.locator("[data-ready]").first()).toBeVisible(); } };
}
const state = async (page: Page) => JSON.parse((await page.getByTestId("state").textContent())!) as Record<string, unknown>;
const main = "/typed-before-ready-contracts";

test("스크립트가 오기 전에 적은 글자가 남고 상태에도 들어간다", async ({ page }) => {
  const { errors, start } = await early(page, main, "main");
  await page.getByLabel("이름").fill("부산");
  await page.getByLabel("메모").fill("고친 글");
  await page.getByLabel("검색").fill("시청");
  await page.getByLabel("안내").fill("그대로");
  await page.getByLabel("열쇠").fill("not-a-real-secret");
  await expect(page.locator("[data-ready]")).toHaveCount(0);
  await start();
  await expect.poll(() => state(page)).toEqual({ name: "부산", memo: "고친 글", town: "종로", found: "시청", masked: 0 });
  for (const [label, text] of [["이름", "부산"], ["메모", "고친 글"], ["검색", "시청"], ["안내", "그대로"]] as const) await expect(page.getByLabel(label)).toHaveValue(text);
  // 비밀번호는 상태로 옮기지 않는다.
  expect(await page.content()).not.toContain("not-a-real-secret");
  await page.getByLabel("이름").press("End");
  await page.getByLabel("이름").pressSequentially("역");
  await expect.poll(async () => (await state(page)).name).toBe("부산역");
  expect(errors).toEqual([]);
});

/** 문서를 다 받기 전의 WebKit은 Playwright의 click을 끝없이 기다리게 한다. 칸에서 바로 누른다. */
const press = (field: Locator) => field.evaluate((element: HTMLElement) => element.click());
const picks = "/typed-before-ready-contracts/choices";
test("스크립트가 오기 전에 고른 값과 고친 글이 남고 상태에도 들어간다", async ({ page }) => {
  const { errors, start } = await early(page, picks, "main");
  await page.getByLabel("설명").fill("고친 글");
  await page.getByLabel("처음 글").fill("다시 쓴 글");
  await page.getByLabel("지역").selectOption("busan");
  await page.getByLabel("정렬").selectOption("name");
  for (const name of ["알림", "공개", "버스"]) await press(page.getByLabel(name));
  await start();
  await expect.poll(() => state(page)).toEqual({ memo: "고친 글", region: "busan", sort: "name", alert: true, open: false, ride: "bus", calls: 6 });
  await expect(page.getByLabel("설명")).toHaveValue("고친 글");
  await expect(page.getByLabel("처음 글")).toHaveValue("다시 쓴 글");
  await expect(page.getByLabel("지역")).toHaveValue("busan");
  await expect(page.getByLabel("버스")).toBeChecked();
  await page.getByLabel("설명").press("End");
  await page.getByLabel("설명").pressSequentially("!");
  await page.getByLabel("알림").uncheck();
  await expect.poll(async () => { const { memo, alert } = await state(page); return [memo, alert]; }).toEqual(["고친 글!", false]);
  expect(errors).toEqual([]);
});

test("손대지 않은 칸은 알리지 않고, 준비되기 전에 누른 공용 체크박스는 바뀐 척하지 않는다", async ({ page }) => {
  const { errors, start } = await early(page, picks, "main");
  await press(page.getByRole("checkbox", { name: "공용" }));
  await expect(page.getByRole("checkbox", { name: "공용" })).not.toBeChecked();
  await start();
  await expect.poll(() => state(page)).toEqual({ memo: "처음 설명", region: "seoul", sort: "", alert: false, open: true, ride: "train", calls: 0 });
  await expect(page.getByRole("checkbox", { name: "공용" })).not.toBeChecked();
  expect(errors).toEqual([]);
});

test("적지 않았거나 지운 칸도 그대로다", async ({ page }) => {
  const { start } = await early(page, main, "main");
  await page.getByLabel("동네").fill("");
  await start();
  await expect.poll(() => state(page)).toEqual({ name: "", memo: "", town: "", found: "", masked: 0 });
});

test("로그인 칸은 스크립트가 오기 전에는 잠겨 있고, 브라우저가 채운 값으로 바로 로그인된다", async ({ page }) => {
  const { start } = await early(page, main, "main");
  const [username, password] = [page.locator("[data-slot=login-username]"), page.locator("[data-slot=login-password]")];
  await expect(username).toBeDisabled();
  await expect(password).toBeDisabled();
  await start();
  await expect(password).toBeEnabled();
  // 자동 채우기처럼 이벤트 없이 값만 넣는다.
  await username.evaluate((field: HTMLInputElement) => { field.value = "tester"; });
  await password.evaluate((field: HTMLInputElement) => { field.value = "not-a-real-secret"; });
  await page.locator("[data-slot=login-submit]").click();
  await expect(page.getByTestId("login")).toHaveText("tester 17자");
  expect(page.url()).not.toContain("secret");
  expect(await page.content()).not.toContain("not-a-real-secret");
});

for (const [label, key] of [["이름", "name"], ["검색", "found"]] as const) test(`${label} 칸에서 한글을 조합하는 중에 스크립트가 와도 글자가 겹치거나 빠지지 않는다`, async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "조합 입력은 Chromium에서만 흉내 낼 수 있다.");
  const { start } = await early(page, main, "main");
  const cdp = await page.context().newCDPSession(page);
  const compose = (text: string) => cdp.send("Input.imeSetComposition", { text, selectionStart: text.length, selectionEnd: text.length });
  await page.getByLabel(label).focus();
  await cdp.send("Input.insertText", { text: "시" });
  await compose("처");
  await start();
  await compose("청");
  await cdp.send("Input.insertText", { text: "청" });
  await expect(page.getByLabel(label)).toHaveValue("시청");
  await expect.poll(async () => (await state(page))[key]).toBe("시청");
});

test("지도 검색도 먼저 적은 글자로 찾는다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const { start } = await early(page, "/map-shell-contracts", ".kt-map-shell-map");
  await page.getByRole("searchbox").fill("시청");
  await start();
  await expect(page.getByRole("button", { name: /시청 결과/ })).toBeVisible();
  await expect(page.getByRole("searchbox")).toHaveValue("시청");
});
