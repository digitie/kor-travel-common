// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator, type Page } from "@playwright/test";

// ui 0.2.9: outline·ghost 버튼과 지도 종류 필터의 aria-pressed 켜짐(issue #103 — DagsterLogControls
// "오류 로그만 보기"가 켜져도 모양이 같았다).
// - 켜짐은 배경·테두리·글자가 꺼짐과 다르고, 색만이 아닌 굵기 단서(inset 1px → 테두리 2px)가 있다.
// - light·.dark·OS 설정 dark(dark-media.css)에서 켜짐 테두리/주변 3:1, 켜짐 글자/배경 4.5:1 이상.
// - hover하면 테두리·글자가 brand-hover로 바뀌고 켜짐 배경·굵기는 유지된다. 키보드 포커스 outline과 함께 보인다.
// - forced-colors에서 켜짐은 시스템 Highlight로 칠해져 꺼짐과 구분된다.
// 계산된 색(oklch·color-mix·시스템 색)은 canvas에 칠해 sRGB로 읽고 WCAG 상대 휘도로 비교한다.

type Rgba = [number, number, number, number];
/** inset: `<색> 0px 0px 0px 1px inset` 굵기 단서의 색(없으면 null). outline: 계산된 outline 색. */
type Look = { background: Rgba; border: Rgba; text: Rgba; surface: Rgba; shadow: string; inset: Rgba | null; outline: Rgba };

function look(target: Locator): Promise<Look> {
  return target.evaluate((element) => {
    const canvas = document.createElement("canvas");
    canvas.width = 1;
    canvas.height = 1;
    const context = canvas.getContext("2d", { willReadFrequently: true })!;
    const SENTINEL = "#010203";
    const rgba = (color: string, under?: string): [number, number, number, number] => {
      context.clearRect(0, 0, 1, 1);
      if (under) { context.fillStyle = under; context.fillRect(0, 0, 1, 1); }
      // canvas는 해석하지 못한 색 문자열을 조용히 무시한다 — 표식 색이 남으면 측정 실패로 본다.
      context.fillStyle = SENTINEL;
      context.fillStyle = color;
      if (context.fillStyle === SENTINEL) throw new Error("canvas가 해석하지 못한 색: " + color);
      context.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = context.getImageData(0, 0, 1, 1).data;
      return [r, g, b, a];
    };
    const style = getComputedStyle(element);
    const surface = getComputedStyle(element.closest("section")!).backgroundColor;
    // Tailwind v4 그림자는 여러 층(투명 0px 층 + 실제 층)이라 괄호 밖 쉼표로 나눠 inset 1px 층 하나를 찾는다.
    const layers = style.boxShadow === "none" ? [] : style.boxShadow.split(/,(?![^(]*\))/).map((layer) => layer.trim());
    const insets = layers.map((layer) => /^(.+?)\s+0px 0px 0px 1px inset$/.exec(layer)).filter((match) => match !== null);
    if (insets.length > 1) throw new Error("inset 1px 층이 여럿이다: " + style.boxShadow);
    const inset = insets[0] ?? null;
    return {
      background: rgba(style.backgroundColor, surface), border: rgba(style.borderTopColor, surface),
      text: rgba(style.color, surface), surface: rgba(surface), shadow: style.boxShadow,
      inset: inset ? rgba(inset[1], surface) : null, outline: rgba(style.outlineColor, surface),
    };
  });
}

/** 시스템 Highlight·HighlightText를 같은 표면 위에서 잰다(Chromium의 Highlight는 반투명일 수 있어 합성해 비교한다). */
async function systemLook(surface: Locator): Promise<Look> {
  await surface.evaluate((section) => {
    const probe = document.createElement("div");
    probe.dataset.testid = "highlight-probe";
    Object.assign(probe.style, { forcedColorAdjust: "none", background: "Highlight", color: "HighlightText", border: "1px solid Highlight", outline: "2px solid CanvasText" });
    probe.textContent = "probe";
    section.append(probe);
  });
  return look(surface.getByTestId("highlight-probe"));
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

/** 켜짐/꺼짐 구분: 색 차이 + 색이 아닌 굵기 단서 + 대비 기준. */
function expectDistinct(on: Look, off: Look) {
  expect(on.background).not.toEqual(off.background);
  expect(on.border).not.toEqual(off.border);
  expect(on.text).not.toEqual(off.text);
  // 굵기 단서: 테두리와 같은 색의 inset 1px(테두리가 2px로 보인다).
  expect(on.inset).toEqual(on.border);
  expect(off.inset).toBeNull();
  expect(contrast(on.border, on.surface)).toBeGreaterThanOrEqual(3);
  expect(contrast(on.text, on.background)).toBeGreaterThanOrEqual(4.5);
}

const SURFACES = [
  { scheme: "light", path: "/pressed-contracts", colorScheme: "light" },
  { scheme: "dark", path: "/pressed-contracts", colorScheme: "light" },
  { scheme: "media", path: "/pressed-media-contracts", colorScheme: "dark" },
] as const;

for (const { scheme, path, colorScheme } of SURFACES) {
  test.describe(`${scheme} 토글 눌림`, () => {
    test.use({ viewport: { width: 1024, height: 768 }, colorScheme });

    test("표면 색 구성이 의도대로다", async ({ page }) => {
      await page.goto(path);
      const { surface } = await look(page.getByTestId(scheme).getByTestId("outline-off"));
      // light는 밝은 페이지, .dark와 OS 설정 dark는 어두운 페이지여야 이 시험이 그 구성을 잰 것이다.
      expect(luminance(surface) > 0.5).toBe(scheme === "light");
    });

    for (const variant of ["outline", "ghost"] as const) {
      test(`${variant} 켜짐/꺼짐이 구분되고 hover·포커스에도 유지된다`, async ({ page }) => {
        await page.goto(path);
        await settle(page);
        const surface = page.getByTestId(scheme);
        const offButton = surface.getByTestId(`${variant}-off`);
        const onButton = surface.getByTestId(`${variant}-on`);
        const off = await look(offButton);
        const on = await look(onButton);
        expectDistinct(on, off);

        await onButton.hover();
        await settle(page);
        const hovered = await look(onButton);
        expect(hovered.background).toEqual(on.background);
        expect(hovered.inset).toEqual(hovered.border);
        expect(hovered.border).not.toEqual(on.border);
        expect(hovered.text).not.toEqual(on.text);
        expect(contrast(hovered.text, hovered.background)).toBeGreaterThanOrEqual(4.5);

        await page.mouse.move(0, 0);
        await offButton.focus();
        await page.keyboard.press("Tab");
        await expect(onButton).toBeFocused();
        await settle(page);
        const focus = await onButton.evaluate((element) => {
          const style = getComputedStyle(element);
          return { visible: element.matches(":focus-visible"), style: style.outlineStyle, width: style.outlineWidth };
        });
        expect(focus).toEqual({ visible: true, style: "solid", width: "2px" });
        const focused = await look(onButton);
        expect(focused.background).toEqual(on.background);
        expect(focused.border).toEqual(on.border);
        expect(focused.inset).toEqual(on.border);
      });
    }

    test("DagsterLogControls 오류 로그 토글이 눌림을 보인다", async ({ page }) => {
      await page.goto(path);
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
      await toggle.blur();
      await settle(page);
      const on = await look(toggle);
      expectDistinct(on, off);
      expect(on).toEqual(await look(surface.getByTestId("outline-on")));
    });

    test("지도 종류 필터 켜짐도 굵기 단서가 있다", async ({ page }) => {
      await page.goto(path);
      await settle(page);
      const kinds = page.getByTestId(scheme).getByTestId("kinds");
      const on = await look(kinds.getByRole("button", { name: "켜진 종류" }));
      const off = await look(kinds.getByRole("button", { name: "꺼진 종류" }));
      expectDistinct(on, off);
    });
  });
}

test.describe("forced-colors 토글 눌림", () => {
  test.use({ viewport: { width: 1024, height: 768 } });

  test("켜짐은 시스템 Highlight로 칠해 꺼짐과 구분된다", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await page.goto("/pressed-contracts");
    await settle(page);
    expect(await page.evaluate(() => matchMedia("(forced-colors: active)").matches)).toBe(true);
    const surface = page.getByTestId("light");
    const system = await systemLook(surface);
    const pairs: [Locator, Locator][] = [
      [surface.getByTestId("outline-on"), surface.getByTestId("outline-off")],
      [surface.getByTestId("ghost-on"), surface.getByTestId("ghost-off")],
      [surface.getByTestId("kinds").getByRole("button", { name: "켜진 종류" }), surface.getByTestId("kinds").getByRole("button", { name: "꺼진 종류" })],
    ];
    for (const [onButton, offButton] of pairs) {
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 같은 페이지의 버튼 쌍을 순서대로 잰다.
      const on = await look(onButton);
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 같은 페이지의 버튼 쌍을 순서대로 잰다.
      const off = await look(offButton);
      expect(on.background).toEqual(system.background);
      expect(on.border).toEqual(system.border);
      expect(on.text).toEqual(system.text);
      expect(on.background).not.toEqual(off.background);
    }
    // forced-color-adjust: none이 포커스 outline 색까지 고정하지 않는다 — 켜진 버튼의 키보드 포커스는 CanvasText다.
    const focusCases: [Locator, Locator, string][] = [
      [surface.getByTestId("outline-off"), surface.getByTestId("outline-on"), "Tab"],
      [surface.getByTestId("ghost-off"), surface.getByTestId("ghost-on"), "Tab"],
      [surface.getByTestId("kinds").getByRole("button", { name: "꺼진 종류" }), surface.getByTestId("kinds").getByRole("button", { name: "켜진 종류" }), "Shift+Tab"],
    ];
    for (const [from, pressedButton, key] of focusCases) {
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 포커스를 순서대로 옮긴다.
      await from.focus();
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 포커스를 순서대로 옮긴다.
      await page.keyboard.press(key);
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 포커스를 순서대로 옮긴다.
      await expect(pressedButton).toBeFocused();
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 포커스를 순서대로 옮긴다.
      const focused = await pressedButton.evaluate((element) => ({ visible: element.matches(":focus-visible"), style: getComputedStyle(element).outlineStyle }));
      expect(focused).toEqual({ visible: true, style: "solid" });
      // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 포커스를 순서대로 옮긴다.
      expect((await look(pressedButton)).outline).toEqual(system.outline);
    }
  });
});
