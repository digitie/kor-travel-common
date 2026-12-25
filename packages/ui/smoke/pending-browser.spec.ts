// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/pending-contracts");
  await expect(page.getByTestId("count")).toHaveText("0");
});

for (const name of ["저장", "실행", "지우기"]) test(`처리 중인 단추는 다시 눌러도 한 번만 실행하고 초점을 지킨다 (${name})`, async ({ page }) => {
  const button = page.getByRole("button", { name, exact: true });
  await button.focus();
  // 같은 순간에 두 번 누른다. 화면이 아직 진행 중으로 바뀌지 않았다.
  await button.evaluate((element: HTMLElement) => { element.click(); element.click(); });
  await expect(button).toHaveAttribute("aria-busy", "true");
  await page.keyboard.press("Enter");
  await page.keyboard.press("Space");
  await button.click({ force: true });
  await expect(button).toBeFocused();
  await expect(page.getByTestId("count")).toHaveAttribute("data-busy", "true");
  await expect(page.getByTestId("count")).toHaveText("1");
  await expect(button).not.toHaveAttribute("aria-busy", "true");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("count")).toHaveText("2");
});

test("처리 중에는 입력 칸의 Enter, requestSubmit, 고르는 칸, 켜고 끄는 칸도 통과하지 않는다", async ({ page }) => {
  await page.getByLabel("이름").press("Enter");
  await expect(page.getByTestId("count")).toHaveText("1");
  await page.getByLabel("이름").press("Enter");
  await page.evaluate(() => document.querySelector("form")!.requestSubmit());
  await page.getByRole("switch").click({ force: true });
  const native = page.getByLabel("간격");
  await native.focus();
  await page.keyboard.press("ArrowDown");
  await expect(native).toHaveValue("a");
  const trigger = page.getByRole("combobox", { name: "상태" });
  await trigger.click({ force: true });
  await expect(page.getByRole("listbox")).toHaveCount(0);
  await expect(page.getByTestId("count")).toHaveAttribute("data-busy", "true");
  await expect(page.getByTestId("count")).toHaveText("1");
  await expect(page.getByRole("switch")).not.toBeChecked();
  await expect(trigger).not.toHaveAttribute("aria-busy", "true");
  await trigger.click();
  await expect(page.getByRole("listbox")).toBeVisible();
});

test("움직임 줄이기에서도 진행 중 단추의 스피너는 돈다", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.getByRole("button", { name: "실행", exact: true }).click();
  const spinner = page.locator('[data-slot="button-spinner"] svg');
  await expect(spinner).toHaveCSS("animation-iteration-count", "infinite");
  await expect(spinner).toHaveCSS("animation-duration", "1.6s");
  await expect(spinner).not.toHaveCSS("animation-name", "none");
});
