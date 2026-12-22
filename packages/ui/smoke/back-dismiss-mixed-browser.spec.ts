// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

/** 무작위 시험의 씨앗. 9는 닫힌 창의 기록에서 바뀐 주소가 사라지던 결함을 찾는다. 릴리스 전에는 BACK_DISMISS_SEEDS로 개수를 늘려 돌린다. */
const more = Number(process.env.BACK_DISMISS_SEEDS ?? 0);
const seeds = more ? Array.from({ length: more }, (_, seed) => seed) : [9, 1];
const start = "/back-dismiss-mixed/start";
const press = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).click();
/** 기록을 정리하는 이동까지 끝난 뒤 다음 조작을 한다. */
const still = (page: Page) => page.waitForTimeout(350);
/** 문서를 떠나는 이동이 evaluate를 끊지 않게 값을 돌려준 뒤 누른다. */
const travel = (page: Page, delta: number) => page.evaluate(step => { setTimeout(() => history.go(step)); }, delta);
async function back(page: Page) {
  await travel(page, -1);
  await still(page);
}

for (const { name, mode, late, ordered } of [
  { name: "루트 있음", mode: "rooted", late: false, ordered: true },
  { name: "루트 없음", mode: "rootless", late: false, ordered: false },
  { name: "루트가 늦게 연결", mode: "rooted", late: true, ordered: false },
  // 루트가 있어도 hydration이 실패하면 화면을 다시 그려, 라우터보다 먼저 연결됐는지 알 수 없다.
  { name: "루트가 있고 첫 화면을 다시 그림", mode: "redrawn", late: false, ordered: true },
]) test.describe(name, () => {
  const path = `/back-dismiss-mixed/${mode}`;
  async function enter(page: Page) {
    await page.goto(start);
    if (late) await page.getByRole("link", { name: "지도로" }).click();
    else await page.goto(path);
    await expect(page.getByRole("heading", { name: "지도" })).toBeVisible();
    await still(page);
  }
  async function expectAt(page: Page, title: string, query = "", open: string[] = []) {
    await expect(page.locator("h1")).toHaveText(title);
    await expect(page).toHaveURL(url => url.search === (query && `?${query}`));
    if (title === "지도") await expect(page.locator("output")).toHaveText(query);
    await expect(page.getByRole("region").getByRole("button")).toHaveText(open.map(item => `${item} 닫기`));
  }

  for (const steps of [["A 열기", "주소 바꾸기", "A 닫기"], ["A 열기", "A 닫기", "주소 바꾸기"]]) {
    test(`바뀐 주소는 다른 화면에 다녀와도 남는다(${steps.join(" → ")})`, async ({ page }) => {
      await enter(page);
      for (const step of steps) {
        await press(page, step);
        await still(page);
      }
      await press(page, "다음으로");
      await expectAt(page, "다음");
      await back(page);
      await expectAt(page, "지도", "v=1");
      await back(page);
      await expectAt(page, "시작");
    });
  }

  test("주소로 연 창을 닫을 수 있다", async ({ page, browserName }) => {
    await enter(page);
    await press(page, "주소로 열기");
    await expectAt(page, "지도", "panel=1", ["주소 창"]);
    await still(page);
    await back(page);
    // 라우터가 popstate를 먼저 받으면 닫는 이동이 취소될 수 있다. 그때도 닫기 버튼은 닫는다.
    if (!ordered && browserName === "chromium" && await page.getByRole("region").count()) await press(page, "주소 창 닫기");
    await expectAt(page, "지도");
    if (ordered || browserName !== "chromium") {
      await back(page);
      await expectAt(page, "시작");
    }
  });

  for (const seed of seeds) test(`무작위로 섞어도 창, 주소, 페이지가 맞는다(씨앗 ${seed})`, async ({ page }) => {
    test.setTimeout(60_000);
    let value = seed * 7919 + 13;
    const random = () => (value = (value * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
    for (let skip = 0; skip < 5; skip++) random();
    await enter(page);
    // 브라우저의 방문 기록을 흉내 낸다. 창은 기록에 없고, 뒤로 가기는 창이 있으면 창을 먼저 닫는다.
    let pages = [{ title: "시작", query: "" }, { title: "지도", query: "" }];
    let at = 1;
    let view = 0;
    let open: string[] = [];
    /** 앞 페이지가 있는 자리에서 창을 열면 앞으로 가기가 남는지는 브라우저의 규칙에 달려 있다. */
    let unclear = false;
    const log: string[] = [];
    for (let step = 0; step < 14; step++) {
      const onMap = pages[at].title === "지도";
      const choices = onMap
        ? [...["A", "B", "C"].filter(item => !open.includes(item)).map(item => `${item} 열기`),
          ...(open.length ? ["닫기", "닫기", "모두 닫고 다음으로"] : []), "주소 바꾸기", "다음으로", "다음 링크", "주소 직접 바꾸기"]
        : ["지도로"];
      if (open.length || at > 1) choices.push("뒤로", "뒤로", "뒤로");
      if (!open.length && !unclear) choices.push("앞으로");
      let choice = choices[Math.floor(random() * choices.length)];
      if (choice === "닫기") choice = `${open[Math.floor(random() * open.length)]} 닫기`;
      log.push(choice);
      if (choice === "뒤로") {
        await travel(page, -1);
        if (open.length) open.pop();
        else { at--; view = 0; }
      } else if (choice === "앞으로") {
        await travel(page, 1);
        if (at < pages.length - 1) { at++; view = 0; }
      } else {
        if (choice === "다음 링크" || choice === "지도로") await page.getByRole("link", { name: choice }).click();
        else await press(page, choice);
        const target = choice.slice(0, 1);
        if (choice.endsWith(" 열기")) {
          open.push(target);
          if (at < pages.length - 1) unclear = true;
        } else if (choice.endsWith(" 닫기")) open = open.filter(item => item !== target);
        else if (choice.startsWith("주소")) pages[at].query = `v=${++view}`;
        else {
          pages = [...pages.slice(0, ++at), { title: choice === "지도로" ? "지도" : "다음", query: "" }];
          open = [];
          unclear = false;
          view = 0;
        }
      }
      await still(page);
      await test.step(log.join(" → "), () => expectAt(page, pages[at].title, pages[at].query, open));
    }
  });
});
