// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// SPDX-License-Identifier: GPL-3.0-or-later
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/** 프로젝트에서 추가한 Tailwind 그룹을 보존하면서 동일한 조건·배열 처리를 쓴다. */
export function createClassMerger(merge: (names: string) => string) {
  return (...values: ClassValue[]) => merge(clsx(values));
}

export const cn = createClassMerger(twMerge);
