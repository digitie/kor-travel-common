// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";
// jsdom 31.1부터 matchMedia가 창 폭(기본 1024px)을 따라 좁은 화면으로 판정한다. 늘 넓은 화면으로 답하게 하고, 좁은 화면은 시험이 직접 정한다.
beforeEach(() => {
  if (typeof window === "undefined") return;
  vi.stubGlobal("matchMedia", (media: string) =>
    Object.assign(new EventTarget(), { media, matches: /min-width/.test(media), onchange: null }));
});
afterEach(cleanup);
