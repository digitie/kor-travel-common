// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator, type Page } from "@playwright/test";

// ui 0.2.9: outline·ghost 버튼의 aria-pressed 켜짐은 테두리·배경·글자가 꺼짐과 달라야 하고(issue #103 —
// DagsterLogControls "오류 로그만 보기"가 켜져도 모양이 같았다), light·dark 모두 켜짐 테두리가 주변 배경과
// 3:1 이상, 켜짐 글자가 켜짐 배경과 4.5:1 이상이다. hover해도 켜짐 표시가 유지된다.
// 계산된 색(oklch·color-mix)은 canvas에 칠해 sRGB로 읽고 WCAG 상대 휘도로 비교한다.

type Rgba = [number, number, number, number];
type Look = { background: Rgba; border: Rgba; text: Rgba; surface: Rgba };

function look(button: Locator): Promise<Look> {
  return button.evaluate((element) => {
    const canvas = document.createElement("canvas");
    canvas.width = 1;
    canvas.height = 1;
    const context = canvas.getContext("2d", { willReadFrequently: true })!;
    const rgba = (color: string, under?: string): [number, number, number, number] => {
      context.clearRect(0, 0, 1, 1);
      if (under) { context.fillStyle = under; context.fillRect(0, 0, 1, 1); }
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = context.getImageData(0, 0, 1, 1).data;
      return [r, g, b, a];
    };
    const style = getComputedStyle(element);
    const surface = getComputedStyle(element.closest("section")!).backgroundColor;
    return {
      background: rgba(style.backgroundColor, surface), border: rgba(style.borderTopColor, surface),
      text: rgba(style.color, surface), surface: rgba(surface),
    };
  });
}

/** 색 transition이 끝난 뒤에 잰다(버튼은 color·background-color·border-color를 transition한다). */
async function settle(page: Page) {
  await page.evaluate(() => new Promise<void>((resolve) => {
    const wait = () => document.getAnimations().every((animation) => animation.playState !== "running")
      ? requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
      : setTimeout(wait, 20);
    wait();
  }));
}

function luminance([r, g, b]: Rgba) {
  const channel = (value: number) => { const c = value / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}
function contrast(a: Rgba, b: Rgba) {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
}

for (const scheme of ["light", "dark"] as const) {
  test.describe(`${scheme} 토글 눌림`, () => {
    test.use({ viewport: { width: 1024, height: 768 } });

    for (const variant of ["outline", "ghost"] as const) {
      test(`${variant} 켜짐/꺼짐이 구분된다`, async ({ page }) => {
        await page.goto("/pressed-contracts");
        await settle(page);
        const surface = page.getByTestId(scheme);
        const off = await look(surface.getByTestId(`${variant}-off`));
        const onButton = surface.getByTestId(`${variant}-on`);
        const on = await look(onButton);
        console.log(JSON.stringify({ scheme, variant, off, on }));
        expect(on.background).not.toEqual(off.background);
        expect(on.border).not.toEqual(off.border);
        expect(on.text).not.toEqual(off.text);
        expect(contrast(on.border, on.surface)).toBeGreaterThanOrEqual(3);
        expect(contrast(on.text, on.background)).toBeGreaterThanOrEqual(4.5);
        await onButton.hover();
        await settle(page);
        const hovered = await look(onButton);
        expect(hovered.background).toEqual(on.background);
        expect(hovered.border).toEqual(on.border);
      });
    }

    test("DagsterLogControls 오류 로그 토글이 눌림을 보인다", async ({ page }) => {
      await page.goto("/pressed-contracts");
      const surface = page.getByTestId(scheme);
      const toggle = surface.getByRole("button", { name: "오류 로그만 보기" });
      await expect(toggle).toHaveAttribute("aria-pressed", "false");
      await page.mouse.move(0, 0);
      await settle(page);
      const off = await look(toggle);
      expect(off).toEqual(await look(surface.getByTestId("outline-off")));
      await toggle.click();
      await expect(toggle).toHaveAttribute("aria-pressed", "true");
      await page.mouse.move(0, 0);
      await settle(page);
      const on = await look(toggle);
      expect(on.background).not.toEqual(off.background);
      expect(on).toEqual(await look(surface.getByTestId("outline-on")));
    });
  });
}
