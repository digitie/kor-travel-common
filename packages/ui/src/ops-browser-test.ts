// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Playwright 시험 전용 진입점. 앱의 경로·세션·응답 대기 방식은 호출자가 결정한다.
import { expect, type Page } from "@playwright/test";

export async function expectLogControls(page: Page) {
  const buttons = page.getByRole("group", { name: "로그 원천" }).getByRole("button");
  const search = page.getByRole("textbox", { name: "로그 검색" });
  await expect(buttons).toHaveCount(5);
  for (const control of [...await buttons.all(), search]) {
    const box = await control.boundingBox();
    expect(box?.width, "로그 조작 영역 너비").toBeGreaterThanOrEqual(24);
    expect(box?.height, "로그 조작 영역 높이").toBeGreaterThanOrEqual(24);
  }
}

export async function captureLogSearchPosition(page: Page, scrollY: number) {
  const field = page.getByRole("textbox", { name: "로그 검색" });
  await page.evaluate(y => window.scrollTo({ top: y, behavior: "instant" }), scrollY);
  expect(await page.evaluate(() => window.scrollY)).toBe(scrollY);
  const before = await field.boundingBox();
  if (!before) throw new Error("검색 입력이 보이지 않습니다.");
  expect(before.y).toBeGreaterThanOrEqual(0);
  return async function expectStableSearch(position?: { x: number; y: number }) {
    expect(await page.evaluate(() => window.scrollY)).toBe(scrollY);
    expect(await field.boundingBox(), "검색 입력 위치").toEqual(before);
    await field.blur();
    await page.touchscreen.tap(before.x + (position?.x ?? before.width / 2), before.y + (position?.y ?? before.height / 2));
    await expect(field).toBeFocused();
  };
}

// UI와 시험이 다른 workspace에 있으면 루트의 playwright-core와 호출자의 버전이 다를 수 있다.
// 반환한 Locator는 호출자의 expect가 인식하는 Page에서 추론한다.
type PageLocator<P extends Page> = ReturnType<P["getByRole"]>;

export function expectMobileLogDetail<P extends Page>(page: P): Promise<PageLocator<P>>;
export async function expectMobileLogDetail(page: Page) {
  const detail = page.getByRole("dialog", { name: "선택 로그 상세" });
  await expect(detail).toBeVisible();
  expect(await detail.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
  return detail;
}

/** 호출 목록 또는 JSON 대화상자가 현재 화면을 벗어나지 않는지 검사한다. */
export async function expectCallLayout(root: import("@playwright/test").Locator) {
  await expect(root).toBeVisible();
  await expect.poll(() => root.evaluate(element => {
    const rect = element.getBoundingClientRect();
    return rect.left >= -1 && rect.right <= innerWidth + 1 && element.scrollWidth <= element.clientWidth + 1
      && Array.from(element.querySelectorAll('[data-slot="table-container"]')).every(
        el => el.scrollWidth <= el.clientWidth + 1);
  })).toBe(true);
}

export async function expectCallJson(page: Page, button: import("@playwright/test").Locator,
  expected: string, forbidden: RegExp) {
  await button.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.locator('[data-slot="json-viewer"]')).toContainText(expected);
  await expectCallLayout(dialog);
  await expect(dialog).not.toContainText(forbidden);
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(button).toBeFocused();
}

type InboundCallOptions = {
  requestId: string;
  href: string;
  expected: string;
  forbidden: RegExp;
  root?: import("@playwright/test").Locator;
};

/** 한 요청 행의 링크와 JSON이 작은 화면에서도 같은 공개 요청을 가리키는지 확인한다. */
export function expectInboundCall<P extends Page>(page: P, options: InboundCallOptions): Promise<PageLocator<P>>;
export async function expectInboundCall(page: Page, options: InboundCallOptions) {
  const table = (options.root ?? page).getByRole("table", { name: "인바운드 요청", exact: true });
  const link = table.getByRole("link", { name: options.requestId, exact: true });
  const button = table.getByRole("button", { name: "요청 " + options.requestId + " JSON 보기", exact: true });
  await expect(link).toHaveAttribute("href", options.href);
  await expect(table).not.toContainText(options.forbidden);
  await expectCallLayout(table);
  await expect.poll(() => table.evaluate(el => {
    const parent = el.parentElement;
    return parent !== null && parent.scrollWidth <= parent.clientWidth + 1
      && document.documentElement.scrollWidth <= innerWidth + 1;
  })).toBe(true);
  for (const control of [link, button]) {
    await expect(control).toBeVisible();
    await expect.poll(() => control.evaluate(el => {
      const box = el.getBoundingClientRect();
      return box.left >= -1 && box.right <= innerWidth + 1 && Math.min(box.width, box.height) >= 24;
    })).toBe(true);
  }
  await expectCallJson(page, button, options.expected, options.forbidden);
  return link;
}

/** 실제 링크 이동 후 URL, 조회한 요청의 타임라인 내용과 가로 넘침을 함께 확인한다. */
export async function expectCallTimeline(page: Page, link: import("@playwright/test").Locator,
  href: string, item: string | RegExp) {
  const url = new URL(href, page.url());
  if (url.origin !== new URL(page.url()).origin) throw new Error("외부 타임라인 주소입니다.");
  await expect(link).toHaveAttribute("href", href);
  await link.click();
  await expect(page).toHaveURL(url.href);
  const timeline = page.locator('[data-slot="ops-request-timeline"]');
  await expect(timeline.locator('[data-slot="ops-timeline-items"]').getByText(item).first()).toBeVisible();
  await expectCallLayout(timeline);
}

export * from "./admin-shell-browser-test.js";
