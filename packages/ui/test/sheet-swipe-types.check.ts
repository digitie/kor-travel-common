// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { SheetSwipeOptions } from "../src/sheet-swipe.js";

const base = { sheet: null, scrollSelector: "main", enabled: true, onClose: () => {} };
export const closeOnly: SheetSwipeOptions = base;
export const expandable: SheetSwipeOptions = { ...base, expanded: false, fullHeight: () => 700, onExpand: () => {} };
// 펼치기 옵션은 셋을 함께 준다. 하나라도 빠지면 형 검사가 잡는다.
// @ts-expect-error fullHeight와 onExpand가 없다.
export const onlyExpanded: SheetSwipeOptions = { ...base, expanded: false };
// @ts-expect-error onExpand가 없다.
export const withoutExpand: SheetSwipeOptions = { ...base, expanded: false, fullHeight: () => 700 };
// @ts-expect-error fullHeight가 없다.
export const withoutHeight: SheetSwipeOptions = { ...base, expanded: false, onExpand: () => {} };
// @ts-expect-error expanded가 없다.
export const withoutExpanded: SheetSwipeOptions = { ...base, fullHeight: () => 700, onExpand: () => {} };
