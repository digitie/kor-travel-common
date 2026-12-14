// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, it } from "vitest";
import { cn, createClassMerger } from "../src/utils";
import { notificationProps } from "../src/notifications";

it("충돌 그룹을 바꿔도 배열·조건부 클래스의 처리 순서는 유지한다", () => {
  expect(cn("p-1", [false, "p-4"], { hidden: false })).toBe("p-4");
  const merge = createClassMerger(names => names.replace("local old", "new"));
  expect(merge(["local", null], { old: true })).toBe("new");
});

it("호출자가 지정한 알림 항목만 덮어쓰고 다음 알림으로 넘기지 않는다", () => {
  const next = notificationProps({ classNames: { title: "local" }, duration: 4500 });
  expect(next.toastOptions.classNames.title).toBe("local");
  expect(next.toastOptions.duration).toBe(4500);
  expect(next.toastOptions.classNames.closeButton).toContain("border-input");
  expect(notificationProps().toastOptions.classNames.title).not.toBe("local");
});
