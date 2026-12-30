// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

for (const width of [320, 390, 1280]) {
  test(`외부 키 — ${width}px에서 발급, 바꾸기, 사용량, 폐기`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/external-keys-contracts");
    const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    const button = (name: string) => page.getByRole("button", { name, exact: true });
    const dialog = page.getByRole("dialog");
    const status = page.getByRole("status");
    await fits();

    await button("키 발급").click();
    await expect(dialog.getByLabel("이름", { exact: true })).toBeFocused();
    await dialog.getByLabel("이름", { exact: true }).fill("새 지도");
    await dialog.getByLabel("브라우저 지도").check();
    await expect(dialog.getByLabel("하루 한도(회)")).toHaveValue("20,000");
    await expect(button("발급")).toBeDisabled();
    await dialog.getByLabel("쓸 수 있는 사이트").fill("https://new.example");
    await dialog.getByLabel("쓸 수 있는 사이트").press("Enter");
    // 원문은 바깥을 눌러도 닫히지 않고, 닫으면 다시 볼 수 없다.
    await expect(page.locator('[data-slot="external-key-value"]')).toHaveText("Example-Only-aaaa09");
    await expect(button("키 복사")).toBeFocused();
    await page.mouse.click(2, 2);
    await expect(dialog).toBeVisible();
    await fits();
    await dialog.getByRole("button", { name: "닫기" }).first().click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByText("Example-Only-aaaa09")).toHaveCount(0);
    await expect(status).toHaveText("‘새 지도’ 키를 발급했습니다.");
    await expect(status).toBeFocused();

    await button("여행 지도 키 바꾸기").click();
    await expect(button("저장")).toBeDisabled();
    await dialog.getByLabel("하루 한도(회)").fill("5");
    await expect(dialog.getByRole("status")).toContainText("오늘 이미 12회");
    await dialog.getByLabel("하루 한도(회)").fill("30,000");
    await fits();
    await button("저장").click();
    await expect(status).toHaveText("‘여행 지도’ 키를 바꿨습니다. 몇 초 안에 적용됩니다.");
    await expect(page.getByText("/ 30,000회").filter({ visible: true })).toHaveCount(1);
    await expect(button("여행 지도 키 바꾸기")).toBeFocused();

    await button("일정 앱 키 사용량").click();
    await page.getByText("날짜별 숫자 보기").click();
    await expect(page.getByRole("table", { name: /날짜별 호출 수/ }).getByRole("row")).toHaveCount(31);
    await fits();
    await button("일정 앱 키 폐기").click();
    await page.getByRole("alertdialog").getByRole("button", { name: "폐기" }).click();
    await expect(status).toHaveText("‘일정 앱’ 키를 폐기했습니다.");
    await expect(status).toBeFocused();
    await expect(button("일정 앱 키 바꾸기")).toHaveCount(0);
  });
}

// 색을 제외한 실제 계산값과 누를 수 있는 영역을 비교한다. 포털은 목록 밖에 생긴다.
async function geometry(root: import("@playwright/test").Locator) {
  await expect(root).toBeVisible();
  return root.evaluate(async (node) => {
    await document.fonts.ready;
    await Promise.all(node.getAnimations().map((a) => a.finished.catch(() => undefined)));
    const controls = [node, ...node.querySelectorAll("button, input, select, label, summary, [data-slot]")];
    return controls.filter((el) => el.getClientRects().length > 0).map((el) => {
      const s = getComputedStyle(el);
      const { x, y, width, height } = el.getBoundingClientRect();
      const hit = el.matches("button, input, select, summary");
      return {
        tag: el.tagName, slot: el.getAttribute("data-slot"), hit, x, y, width, height,
        font: s.fontFamily, size: s.fontSize, weight: s.fontWeight, line: s.lineHeight, spacing: s.letterSpacing,
        padding: s.padding, gap: s.gap, radius: s.borderRadius,
      };
    });
  });
}

for (const width of [390, 1440]) {
  test("키 관리의 전역 스타일과 서버 전용 정책에 관계없이 같은 크기 · " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    const screen = page.locator('[data-slot="external-keys"]');
    const dialog = page.getByRole("dialog");
    const alert = page.getByRole("alertdialog");
    const button = (name: string) => page.getByRole("button", { name, exact: true });
    async function measure(profile: string) {
      await page.goto("/external-keys-contracts?profile=" + profile);
      // 앱이 제공하는 글자·반경·모바일 크기 규칙의 차이를 재현한다.
      if (profile === "concierge") await page.addStyleTag({ content: [
        "body { letter-spacing:-.012em; font-feature-settings:'tnum' 1; }",
        ":root { --radius-xl:12px; --text-xs:.8125rem; --text-sm--line-height:1.4; }",
        "@media(width < 48rem){:where(button,input,select,summary){min-height:2.75rem;min-width:2.75rem}",
        "[data-slot=dialog-content]:has(>[data-slot=dialog-close]) [data-slot=dialog-title]{padding-right:2.75rem}}",
      ].join("\n") });
      await expect(button("키 발급")).toBeVisible();
      const list = await geometry(screen);
      await button("키 발급").click();
      const place = dialog.getByRole("radio", { name: "브라우저 지도" });
      if (profile === "map") await expect(place).toBeDisabled();
      else await expect(place).toBeEnabled();
      const sites = dialog.getByLabel("쓸 수 있는 사이트");
      await expect(sites).toBeDisabled();
      await expect(sites).toHaveValue("해당 없음");
      const issue = await geometry(dialog);
      await button("취소").click();
      await button("일정 앱 키 바꾸기").click();
      await expect(sites).toBeDisabled();
      const change = await geometry(dialog);
      await button("취소").click();
      await button("일정 앱 키 폐기").click();
      const revoke = await geometry(alert);
      await expect(button("취소")).toBeFocused();
      for (const name of ["취소", "폐기"]) {
        const target = button(name);
        await expect(target).toBeInViewport({ ratio: 1 });
        await target.click({ trial: true });
      }
      await page.keyboard.press("Escape");
      await expect(button("일정 앱 키 폐기")).toBeFocused();
      await button("일정 앱 키 사용량").click();
      await expect(page.getByText("날짜별 숫자 보기")).toBeVisible();
      const usage = await geometry(screen);
      for (const control of [...list, ...issue, ...change, ...revoke, ...usage].filter((c) => c.hit)) {
        expect(control.width).toBeGreaterThanOrEqual(44);
        expect(control.height).toBeGreaterThanOrEqual(44);
        expect(control.x).toBeGreaterThanOrEqual(0);
        expect(control.x + control.width).toBeLessThanOrEqual(width);
      }
      return { list, issue, change, revoke, usage };
    }
    const map = await measure("map");
    expect(await measure("geo")).toEqual(map);
    expect(await measure("concierge")).toEqual(map);
  });
}

test("서버 전용 키는 작은 창에서도 키보드만으로 발급하고 초점을 되돌린다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 440 });
  await page.goto("/external-keys-contracts?profile=map");
  const dialog = page.getByRole("dialog");
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  await button("키 발급").press("Enter");
  const name = dialog.getByLabel("이름", { exact: true });
  await expect(name).toBeFocused();
  await name.fill("서버");
  await page.keyboard.press("Tab");
  const server = dialog.getByRole("radio", { name: "서버나 앱" });
  await expect(server).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(server).toBeChecked();
  for (const label of ["만료", "1분 한도(회)", "하루 한도(회)"]) {
    await page.keyboard.press("Tab");
    const control = dialog.getByLabel(label, { exact: true });
    await expect(control).toBeFocused();
    await expect(control).toBeInViewport({ ratio: 1 });
  }
  await page.keyboard.press("Tab");
  await expect(button("취소")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(button("발급")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(button("키 복사")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("status")).toBeFocused();
});
