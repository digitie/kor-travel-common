// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

const widths = [320, 390, 406, 720, 1440];
for (const { width, largeText } of widths.flatMap(width => [{ width, largeText: false }, { width, largeText: true }])) {
  test(`요청 타임라인의 긴 경로·참조·배지를 자르지 않는다 (${width}px, ${largeText ? "큰 글줄" : "기본"})`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/timeline-contracts");
    // Transport처럼 text-xs의 줄 높이가 기본 배지보다 큰 구성도 검증한다.
    if (largeText) await page.addStyleTag({ content: ":root { --text-xs: 0.84375rem; --text-xs--line-height: 1.5; }" });
    const timeline = page.locator('[data-slot="ops-request-timeline"]');
    const summaries = timeline.locator('[data-slot="ops-timeline-summary"]');
    await expect(summaries).toHaveCount(3);
    await expect(summaries.filter({ hasText: "환승역별운행상세정보" })).toBeVisible();
    await expect(summaries.filter({ hasText: "upstream".repeat(32) })).toBeVisible();
    await expect(timeline.locator('[data-slot="ops-status-badge"]')).toHaveCount(5);
    const ref = "call_" + "transport".repeat(10);
    const link = timeline.getByRole("link", { name: ref, exact: true });
    await expect(link).toHaveAttribute("href", "/calls/" + ref);
    await link.focus();
    await expect(link).toBeFocused();
    await page.evaluate(() => document.fonts.ready.then(() => undefined));

    // 390px 화면의 실제 콘텐츠 폭은 342px이다. 문서 세로 스크롤은 허용한다.
    expect(await timeline.evaluate(root => root.clientWidth)).toBe(width - 48);
    expect(await timeline.evaluate(async root => {
      for (let frame = 0; frame < 60; frame++) {
        await new Promise(resolve => requestAnimationFrame(resolve));
        if (document.documentElement.scrollWidth > innerWidth + 1) return "document";
        if (root.scrollWidth > root.clientWidth + 1) return "timeline";
      }
      return null;
    })).toBeNull();

    // 배지와 링크가 자체 영역에서 잘리거나 긴 앱 이름이 요약 열을 밀어내도 실패한다.
    expect(await timeline.evaluate(root => {
      const bounds = root.getBoundingClientRect();
      return [...root.querySelectorAll("*")].filter(node => {
        if (!(node instanceof HTMLElement)) return false;
        const box = node.getBoundingClientRect();
        return box.left < bounds.left - 1 || box.right > bounds.right + 1 ||
          node.scrollWidth > node.clientWidth + 1 || node.scrollHeight > node.clientHeight + 1;
      }).map(node => node.dataset.slot ?? node.tagName);
    })).toEqual([]);

    const call = timeline.locator('[data-kind="call"]');
    await expect(call.locator('[data-slot="ops-timeline-app"]')).toHaveText("transport-operations-".repeat(6));
    const app = await call.locator('[data-slot="ops-timeline-app"]').boundingBox();
    const summary = await call.locator('[data-slot="ops-timeline-summary"]').boundingBox();
    expect(summary!.width).toBeGreaterThan(120);
    expect((await link.boundingBox())!.width).toBeGreaterThan(120);
    if (width < 720) expect(summary!.y).toBeGreaterThanOrEqual(app!.y + app!.height);
    else expect(summary!.x).toBeGreaterThanOrEqual(app!.x + app!.width);
  });
}
