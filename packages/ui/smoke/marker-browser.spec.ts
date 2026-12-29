// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

const click = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).click();
const both = "확대했습니다. 지점 1개와 묶음 1개가 보입니다.";
const onlyCluster = "확대했습니다. 묶음 1개가 보입니다.";
const frames = (page: Page) => page.evaluate(() => new Promise<void>(resolve =>
  requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))));

test.beforeEach(async ({page}) => {
  await page.goto("/marker-contracts");
  await expect(page.getByRole("button", {name: "바로 확대"})).toBeEnabled();
});

test("화면 안의 묶음은 한 개로 세고 다른 지도와 숨은 지점은 빼며 키보드 초점을 지킨다", async ({page}) => {
  const start = page.getByRole("button", {name: "바로 확대"});
  await start.focus();
  await page.keyboard.press("Enter");
  const status = page.getByRole("status");
  await expect(status).toHaveText(both);
  await expect(start).toBeFocused();
  await expect(status).toHaveAttribute("aria-atomic", "true");
  await click(page, "필터 변경");
  await expect(status).toBeEmpty();
});

for (const [reason, css] of [
  ["왼쪽 경계에만 닿음", "left:-20px"],
  ["아래쪽 화면 밖", "top:161px"],
  ["면적 없음", "transform:scale(0)"],
  ["투명", "opacity:0"],
  ["숨김", "visibility:hidden"],
] as const) test("표식 수에서 제외 — " + reason, async ({page}) => {
  const marker = page.getByTestId("map").locator("button").first();
  await marker.evaluate((el, style) => { el.style.cssText += ";" + style; }, css);
  await click(page, "바로 확대");
  await expect(page.getByRole("status")).toHaveText(onlyCluster);
});

test("경계에 1px 남은 지점은 포함하고 보이는 표식이 없는 정상 결과도 알린다", async ({page}) => {
  await page.getByTestId("map").locator("button").first().evaluate(el => { el.style.left = "239px"; });
  await click(page, "바로 확대");
  await expect(page.getByRole("status")).toHaveText(both);
  await page.getByTestId("map").locator("button").evaluateAll(nodes => nodes.forEach(n => { n.style.display = "none"; }));
  await click(page, "바로 확대");
  await expect(page.getByRole("status")).toHaveText("확대했습니다. 보이는 지점과 묶음이 없습니다.");
});

for (const action of ["필터 변경", "조회 실패", "지도 이동", "도착 실패"]) {
  test(action + " 뒤 늦은 응답은 무시하고 다음 조회는 알린다", async ({page}) => {
    const status = page.getByRole("status");
    await click(page, "조회 시작");
    await click(page, action);
    await click(page, "조회 완료");
    await frames(page);
    await expect(status).toBeEmpty();
    await click(page, "조회 시작");
    await click(page, "조회 완료");
    await expect(status).toHaveText(both);
  });
}

test("같은 범위의 연속 조회라도 최근 요청이 끝난 뒤의 표식만 센다", async ({page}) => {
  const status = page.getByRole("status");
  await click(page, "조회 시작");
  await click(page, "조회 시작");
  await click(page, "이전 응답");
  await frames(page);
  await expect(status).toBeEmpty();
  await page.getByTestId("map").locator("button").first().evaluate(el => el.remove());
  await click(page, "조회 완료");
  await expect(status).toHaveText(onlyCluster);
  await click(page, "이전 응답");
  await frames(page);
  await expect(status).toHaveText(onlyCluster);
});
