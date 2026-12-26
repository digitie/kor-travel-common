// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { Page } from "@playwright/test";

/** 브라우저의 "글자만 키우기"를 흉내 낸다. rem으로 정한 높이는 그대로이고 글자와 줄 높이만 커진다. 먼저 다 읽어야 상속으로 두 번 커지지 않는다. */
export const doubleText = (page: Page) => page.evaluate(() => {
  const before = [...document.querySelectorAll<HTMLElement>("body, body *")].filter((element) => element instanceof HTMLElement)
    .map((element) => { const style = getComputedStyle(element); return [element, parseFloat(style.fontSize), parseFloat(style.lineHeight)] as const; });
  for (const [element, size, line] of before) {
    element.style.setProperty("font-size", `${size * 2}px`, "important");
    if (line) element.style.setProperty("line-height", `${line * 2}px`, "important");
  }
});
