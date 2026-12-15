// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { describe, expect, it } from "vitest";
import {
  ADMIN_STATUS_LABELS,
  ADMIN_STATUS_TONES,
  adminHttpStatusTone,
  adminStatusLabel,
  adminStatusTone,
  normalizeAdminStatusKey,
} from "../src/admin-status";
import { httpStatusTone } from "../src/ops-status";

describe("관리자 상태 사전", () => {
  it("같은 라벨에는 한 가지 톤을 사용하고 모든 키를 정규화해 조회한다", () => {
    expect(Object.keys(ADMIN_STATUS_LABELS)).toHaveLength(134);
    expect(Object.keys(ADMIN_STATUS_TONES).sort()).toEqual(Object.keys(ADMIN_STATUS_LABELS).sort());
    const byLabel = new Map<string, string>();
    for (const [key, label] of Object.entries(ADMIN_STATUS_LABELS)) {
      const input = " " + key.toUpperCase().replaceAll("_", "-") + " ";
      expect(normalizeAdminStatusKey(input)).toBe(key);
      expect(adminStatusLabel(input)).toBe(label);
      const tone = adminStatusTone(input);
      expect(tone).toBe(ADMIN_STATUS_TONES[key]);
      if (byLabel.has(label)) expect(tone, label).toBe(byLabel.get(label));
      byLabel.set(label, tone);
    }
  });

  it.each([
    ["pending", "대기", "warning"],
    ["queued", "실행 대기", "info"],
    ["in_progress", "진행중", "info"],
    ["ongoing", "행사중", "success"],
    ["acknowledged", "확인됨", "info"],
    ["confirmed", "확인 완료", "success"],
    ["canceled", "취소됨", "neutral"],
    ["cancelled", "취소됨", "neutral"],
    ["cancel_failed", "취소 실패", "destructive"],
  ])("%s의 의미를 유지한다", (value, label, tone) => {
    expect(adminStatusLabel(value)).toBe(label);
    expect(adminStatusTone(value)).toBe(tone);
  });

  it("미등록 값은 원문을 보존하고 값이 없을 때만 빈 라벨을 쓴다", () => {
    for (const value of [null, undefined, "", "  ", " Future-Value ", "constructor", "__proto__"]) {
      expect(adminStatusLabel(value)).toBe(value ?? "");
      expect(adminStatusTone(value)).toBe("neutral");
    }
    expect(Object.isFrozen(ADMIN_STATUS_LABELS)).toBe(true);
    expect(Object.isFrozen(ADMIN_STATUS_TONES)).toBe(true);
  });

  it("관리자 HTTP 톤은 문자열과 600 이상을 처리하고 운영 콘솔의 숫자 규약을 유지한다", () => {
    for (const code of [null, undefined, "", "오류", NaN, Infinity, -Infinity, -1, 299]) {
      expect(adminHttpStatusTone(code)).toBe("neutral");
    }
    for (const code of [300, "399", 399.9]) expect(adminHttpStatusTone(code)).toBe("info");
    for (const code of [" 400 Bad Request", 499]) expect(adminHttpStatusTone(code)).toBe("warning");
    for (const code of [500, "599", 600, "700"]) expect(adminHttpStatusTone(code)).toBe("destructive");
    expect(httpStatusTone(600)).toBe("neutral");
    expect(httpStatusTone(399.9)).toBe("neutral");
  });
});
