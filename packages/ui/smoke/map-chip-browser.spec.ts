// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Locator } from "@playwright/test";

// ui 0.2.9: 지도 필터 칩 해제 버튼은 보이는 24px을 유지하되, coarse 포인터 작업면에서는 터치 영역이
// 44×44px 이상이고 이웃 칩·입력과 겹치지 않는다. 데스크톱(fine)과 작업면 밖 기본값은 24px 그대로다.

type Area = { button: { width: number; height: number }; chipHeight: number; hitWidth: number; hitHeight: number;
  hitsNextChip: boolean; hitsInput: boolean };

/** 버튼 가운데를 지나는 가로·세로 줄에서 정수 좌표마다 elementFromPoint로 이 버튼이 맞는 픽셀 수를 센다. */
function area(button: Locator): Promise<Area> {
  return button.evaluate((element) => {
    const own = (x: number, y: number) => { const hit = document.elementFromPoint(x, y); return !!hit && (hit === element || element.contains(hit)); };
    const rect = element.getBoundingClientRect();
    const cx = Math.floor(rect.left + rect.width / 2);
    const cy = Math.floor(rect.top + rect.height / 2);
    let hitWidth = 0;
    let hitHeight = 0;
    for (let x = cx - 40; x <= cx + 40; x += 1) if (own(x, cy)) hitWidth += 1;
    for (let y = cy - 40; y <= cy + 40; y += 1) if (own(cx, y)) hitHeight += 1;
    const chip = element.closest('[data-slot="combobox-chip"]')!;
    const next = chip.nextElementSibling?.getBoundingClientRect();
    const input = chip.closest('[data-slot="combobox-chips"]')!.querySelector('[data-slot="combobox-chip-input"]')!.getBoundingClientRect();
    return {
      button: { width: rect.width, height: rect.height }, chipHeight: chip.getBoundingClientRect().height, hitWidth, hitHeight,
      hitsNextChip: next ? own(Math.ceil(next.left) + 1, cy) : false,
      hitsInput: own(Math.ceil(input.left) + 1, Math.floor(input.top + input.height / 2)),
    };
  });
}

for (const { width, height, hasTouch } of [{ width: 320, height: 640, hasTouch: true }, { width: 390, height: 844, hasTouch: true }, { width: 1440, height: 900, hasTouch: false }]) {
  test.describe(`${width}px ${hasTouch ? "coarse" : "fine"} 칩 해제`, () => {
    test.use({ viewport: { width, height }, hasTouch });

    test("작업면 칩 해제 버튼의 터치 영역", async ({ page }) => {
      await page.goto("/map-chip-contracts");
      const combobox = page.getByTestId("workspace-chips");
      const buttons = combobox.locator('[data-slot="combobox-chip-remove"]');
      await expect(buttons).toHaveCount(2);
      expect(await page.evaluate(() => matchMedia("(pointer: coarse)").matches)).toBe(hasTouch);
      expect(Math.round((await combobox.boundingBox())!.height)).toBe(hasTouch ? 44 : 30);
      const chips = combobox.locator(".kt-map-selected-chips");
      expect(await chips.evaluate((element) => element.scrollHeight <= element.clientHeight && element.scrollWidth <= element.clientWidth)).toBe(true);
      for (const index of [0, 1]) {
        // react-doctor-disable-next-line react-doctor/async-await-in-loop -- 같은 페이지의 칩을 순서대로 잰다.
        const measured = await area(buttons.nth(index));
        console.log(JSON.stringify({ width, hasTouch, index, measured }));
        expect(measured.button).toEqual({ width: 24, height: 24 });
        expect(measured.chipHeight).toBe(24);
        expect(measured.hitsNextChip).toBe(false);
        expect(measured.hitsInput).toBe(false);
        if (hasTouch) {
          expect(measured.hitWidth).toBeGreaterThanOrEqual(44);
          expect(measured.hitHeight).toBeGreaterThanOrEqual(44);
        } else {
          expect(measured.hitWidth).toBeLessThanOrEqual(25);
          expect(measured.hitHeight).toBeLessThanOrEqual(25);
        }
      }
      if (hasTouch) {
        // 보이는 버튼 밖(오른쪽 아래 18px) 탭이 그 칩만 지운다.
        const box = (await buttons.nth(1).boundingBox())!;
        await page.touchscreen.tap(box.x + box.width / 2 + 18, box.y + box.height / 2 + 18);
        await expect(combobox.locator('[data-slot="combobox-chip"]')).toHaveText(["철도×"]);
      }
    });

    test("작업면 밖 기존 combobox는 24px 기본값을 유지한다", async ({ page }) => {
      await page.goto("/map-chip-contracts");
      const legacy = page.getByTestId("legacy-chips");
      expect(Math.round((await legacy.boundingBox())!.height)).toBe(30);
      const measured = await area(legacy.locator('[data-slot="combobox-chip-remove"]').first());
      expect(measured.button).toEqual({ width: 24, height: 24 });
      expect(measured.hitWidth).toBeLessThanOrEqual(25);
      expect(measured.hitHeight).toBeLessThanOrEqual(25);
    });
  });
}
