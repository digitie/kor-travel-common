// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { describe, expect, it } from "vitest";

import { NULL_GLYPH, formatCount, formatDateTime, shortId } from "../src/admin-format.js";
import { uniqueSorted, withOccurrenceKeys } from "../src/admin-lists.js";

describe("admin-format", () => {
  it("모르는 값과 읽는 중에는 가짜 0 대신 —", () => {
    expect(NULL_GLYPH).toBe("—");
    expect(formatCount(null)).toBe(NULL_GLYPH);
    expect(formatCount(Number.NaN)).toBe(NULL_GLYPH);
    expect(formatCount(12, { loading: true })).toBe(NULL_GLYPH);
    expect(formatCount(Number.POSITIVE_INFINITY)).toBe(NULL_GLYPH);
    expect(formatCount(0)).toBe("0");
    expect(formatCount(1234567)).toBe("1,234,567");
  });

  it("숫자는 epoch 초로 읽고 시간대를 지정할 수 있다", () => {
    const iso = formatDateTime("2026-01-01T00:00:00Z", { timeZone: "Asia/Seoul" });
    expect(formatDateTime(1_767_225_600, { timeZone: "Asia/Seoul" })).toBe(iso);
    expect(iso).toContain("9:00:00");
    expect(formatDateTime("2026-01-01T00:00:00Z")).toBe(iso);
    expect(formatDateTime(1_767_225_600_000)).toBe(NULL_GLYPH);
    expect(formatDateTime(1_767_225_600, { timeZone: "Mars/Olympus" })).toBe(NULL_GLYPH);
    expect(formatDateTime("not a date")).toBe(NULL_GLYPH);
    expect(formatDateTime(undefined)).toBe(NULL_GLYPH);
  });

  it("shortId는 ASCII 말줄임을 유지한다", () => {
    expect(shortId("0123456789abcdef")).toBe("0123456789ab...");
    expect(shortId("short")).toBe("short");
    expect(shortId("")).toBe(NULL_GLYPH);
  });
});

describe("admin-lists", () => {
  it("같은 값에도 서로 다른 key를 붙인다", () => {
    const keyed = withOccurrenceKeys(["a", "b", "a"], (value) => value);
    expect(new Set(keyed.map((item) => item.key)).size).toBe(3);
    expect(keyed.map((item) => item.value)).toEqual(["a", "b", "a"]);
  });

  it("공백·빈 값·중복을 빼고 정렬한다", () => {
    expect(uniqueSorted([" b", "a", "", "b ", "  "])).toEqual(["a", "b"]);
  });
});
