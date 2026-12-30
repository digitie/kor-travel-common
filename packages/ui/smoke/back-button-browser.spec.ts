// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { execFileSync } from "node:child_process";
import { expect, test, type CDPSession, type Page } from "@playwright/test";

/**
 * 도구 막대의 뒤로 가기 버튼을 실제로 누른다. Chrome은 사용자 조작 없이 더한 기록을 이 버튼에서만 건너뛰고
 * page.goBack()이나 history.back()에서는 건너뛰지 않는다. Alt+←는 키 입력이 페이지의 조작으로 인정돼 드러나지 않는다.
 * locator와 page.evaluate도 사용자 조작으로 실행되므로 누르는 사이에는 조작 표시가 없는 look()으로만 읽는다.
 */
test.skip(({ browserName }) => browserName !== "chromium", "Chromium의 도구 막대를 누른다.");
test.skip(!process.env.DISPLAY && !process.env.CI, "화면이 필요하다. xvfb-run과 xdotool로 실행한다.");
test.use({ headless: false, viewport: { width: 1280, height: 800 } });

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const xdotool = (...args: string[]) => execFileSync("xdotool", args, { encoding: "utf8" }).trim();

async function start(page: Page, path: string) {
  // 앱이 이동을 가로채 바로 원래 자리로 복구해도 누른 사실은 구분한다.
  await page.addInitScript(() => {
    let moves = 0;
    window.addEventListener("popstate", () => {
      document.documentElement.dataset.toolbarMoves = String(++moves);
    }, true);
  });
  await page.goto("/radix-contracts");
  await page.goto(path);
  const cdp = await page.context().newCDPSession(page);
  const id = xdotool("search", "--onlyvisible", "--class", "chrom").split("\n").at(-1)!;
  return {
    async back() {
      // 앞선 이동이 끝난 뒤 누른다. 아래 조회도 이동이 끝난 뒤의 상태를 읽는다.
      await page.waitForTimeout(500);
      const before = page.url();
      const moves = await movement(cdp);
      xdotool("mousemove", "--window", id, "22", "60", "click", "1");
      await expect.poll(async () => page.url() !== before || await movement(cdp) !== moves, {
        timeout: 2000,
        message: "도구 막대 클릭 뒤 기록 이동이 없습니다. Chromium 창과 뒤로 가기 단추 좌표(22, 60)를 확인하세요.",
      }).toBe(true);
    },
    look: () => look(cdp),
  };
}
async function movement(cdp: CDPSession) {
  const { result } = await cdp.send("Runtime.evaluate", {
    returnByValue: true,
    expression: "document.documentElement.dataset.toolbarMoves ?? '0'",
  });
  return result.value as string;
}

async function look(cdp: CDPSession) {
  const { result } = await cdp.send("Runtime.evaluate", {
    returnByValue: true,
    expression: `({ path: location.pathname, open: [...document.querySelectorAll("[role=dialog], [role=alertdialog]")].map(node => node.getAttribute("role")) })`,
  });
  return result.value as { path: string; open: string[] };
}

for (const [name, path] of [["루트 있음", "/back-dismiss-contracts"], ["루트 없음", "/back-dismiss-rootless"]] as const) test.describe(name, () => {
  test("뒤로 가기만 거듭 눌러도 저장하지 않은 내용을 두고 페이지를 떠나지 않는다", async ({ page }) => {
    const { back, look } = await start(page, path);
    await button(page, "입력 창 열기").click();
    await page.getByRole("textbox", { name: "이름" }).pressSequentially("busan");
    for (let turn = 0; turn < 3; turn++) {
      await back();
      await expect.poll(look).toEqual({ path, open: ["dialog", "alertdialog"] });
      await back();
      await expect.poll(look).toEqual({ path, open: ["dialog"] });
    }
    await expect(page.getByRole("textbox", { name: "이름" })).toHaveValue("busan");
    await back();
    await button(page, "버리기").click();
    await back();
    await expect.poll(look).toEqual({ path: "/radix-contracts", open: [] });
  });

  test("단계를 하나씩 닫고 나간다", async ({ page }) => {
    const { back, look } = await start(page, path);
    await button(page, "첫 장소").click();
    await button(page, "날씨 보기").click();
    await back();
    await expect.poll(look).toEqual({ path, open: ["dialog"] });
    await back();
    await expect.poll(look).toEqual({ path, open: [] });
    await back();
    await expect.poll(look).toEqual({ path: "/radix-contracts", open: [] });
  });

  test("닫으면서 옮긴 페이지에서 지도로, 지도에서 이전 페이지로 간다", async ({ page }) => {
    const { back, look } = await start(page, path);
    await button(page, "첫 장소").click();
    await button(page, "닫고 이동").click();
    await expect(page.getByRole("heading", { name: "다음 페이지" })).toBeVisible();
    await back();
    await expect.poll(look).toEqual({ path, open: [] });
    await back();
    await expect.poll(look).toEqual({ path: "/radix-contracts", open: [] });
  });

  test("닫기 버튼으로 두 단계를 닫은 뒤 한 번에 나간다", async ({ page }) => {
    const { back, look } = await start(page, path);
    await button(page, "첫 장소").click();
    await button(page, "날씨 보기").click();
    await button(page, "닫기").click();
    await back();
    await expect.poll(look).toEqual({ path: "/radix-contracts", open: [] });
  });
});
